"""Audit hooks for Django admin classes.

`AuditedAdminMixin` goes before `ModelAdmin` in a class's bases, so every add,
change and single delete through the admin writes an audit entry beside
Django's own `LogEntry`. It imports no admin module, which keeps
`site_aware_models.admin` free to import it.

A bulk run (delete selected, a `list_editable` save, a row-changing admin
action) writes one entry per changed object under a shared `run_id`, then one
`bulk_action.completed` summary per organisation, all in one transaction.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from functools import wraps
from typing import cast

from django.contrib.admin import ModelAdmin
from django.contrib.admin.models import LogEntry
from django.contrib.sites.models import Site
from django.core.exceptions import FieldDoesNotExist
from django.db import transaction
from django.db.models import Field, Model, QuerySet
from django.forms import ModelForm
from django.http import HttpRequest, HttpResponse

from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import RunSummaries, acting_user, record_entry
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of
from freedom_ls.site_aware_models.models import get_cached_site

#: `details["via"]` on an entry written by an admin hook.
VIA_DJANGO_ADMIN = "django_admin"


#: An admin action as `get_actions` returns it: function, name, description.
#: The signature matches the one `ForceDeleteAdminMixin` overrides it with.
ActionEntry = tuple[Callable[..., str], str, str]

#: A "delete selected" action as Django calls it.
DeleteAction = Callable[[ModelAdmin, HttpRequest, QuerySet[Model]], HttpResponse | None]

STASH_ATTR = "_audit_stash"

#: The request attribute holding the bulk run in progress, if any.
RUN_ATTR = "_audit_run"


@dataclass
class AuditStash:
    """What `save_model` saw, kept on the object until `log_addition` runs:
    the form is not passed to the log hooks."""

    changed: list[str]
    old: dict[str, JSONValue] = field(default_factory=dict)
    new: dict[str, JSONValue] = field(default_factory=dict)


def _display_value(obj: Model, name: str) -> JSONValue:
    """How one field of `obj` reads in an entry: a choice as its label, a foreign
    key as the related object's text, a boolean or number as stored, None as
    None. Anything else is its text, so the entry stays JSON."""
    model_field = obj._meta.get_field(name)
    if isinstance(model_field, Field) and model_field.choices:
        display: str = getattr(obj, f"get_{name}_display")()
        return str(display)
    value = getattr(obj, name)
    if value is None or isinstance(value, bool | int | str):
        return value
    return str(value)


def _display_values(obj: Model, names: list[str]) -> dict[str, JSONValue]:
    """The display values of the named fields. Only names the admin allowlists
    are passed in; no other field is read."""
    return {name: _display_value(obj, name) for name in names}


def _inline_changes(message: str | list[object]) -> list[JSONValue]:
    """The inline rows a change message says were added, changed or deleted.
    The message is a string for an admin that wrote its own; that names none."""
    if isinstance(message, str):
        return []
    inlines: list[JSONValue] = []
    for item in message:
        if not isinstance(item, dict):
            continue
        for change in ("added", "changed", "deleted"):
            body = item.get(change)
            if isinstance(body, dict) and "name" in body and "object" in body:
                inlines.append(
                    {
                        "model": str(body["name"]),
                        "change": change,
                        "label": str(body["object"]),
                    }
                )
    return inlines


def _run_of(request: HttpRequest) -> RunSummaries | None:
    run: RunSummaries | None = getattr(request, RUN_ATTR, None)
    return run


@contextmanager
def _audit_run(request: HttpRequest) -> Iterator[RunSummaries]:
    """Entries written through the request while this is open share one
    `run_id`, and the summaries are written last, in the same transaction, so
    a run that raises leaves neither."""
    site = get_cached_site(request)
    if not isinstance(site, Site):
        raise TypeError("an admin bulk run needs a stored Site to record against")
    run = RunSummaries(site)
    setattr(request, RUN_ATTR, run)
    try:
        with transaction.atomic():
            yield run
            run.write(actor=acting_user(request))
    finally:
        delattr(request, RUN_ATTR)


def _stash_of(obj: Model) -> AuditStash:
    """An admin whose `save_model` never reaches this mixin leaves no stash;
    its entry then names no fields."""
    stash: AuditStash = getattr(obj, STASH_ATTR, AuditStash(changed=[]))
    return stash


def _field_label(obj: Model, name: str) -> str:
    label = name.replace("_", " ")
    try:
        field = obj._meta.get_field(name)
    except FieldDoesNotExist:
        pass
    else:
        if isinstance(field, Field):
            label = str(field.verbose_name)
    return label[:1].upper() + label[1:]


def _field_entry(
    obj: Model, name: str, action: str, stash: AuditStash
) -> dict[str, JSONValue]:
    entry: dict[str, JSONValue] = {"field": name, "label": _field_label(obj, name)}
    if name in stash.new:
        if action == "record.created":
            entry["value"] = stash.new[name]
        else:
            entry["old"] = stash.old[name]
            entry["new"] = stash.new[name]
    return entry


class AuditedAdminMixin[ModelT: Model]:
    """Writes an audit entry for each add, change and single delete made through
    the admin.

    Fields named in `audit_value_fields` store their old and new display values
    in the entry; every other changed field stores its name only. List only
    fields whose values are safe to keep in an audit entry."""

    audit_value_fields: tuple[str, ...] = ()

    def audit_organisation(self, obj: ModelT) -> Organisation | None:
        """The organisation the entry belongs to."""
        return organisation_of(obj)

    def audit_subjects(self, obj: ModelT) -> Sequence[Model]:
        """Further objects the entry should show up under, besides `obj`."""
        return ()

    def audit_site(self, obj: ModelT) -> Site | None:
        """The entry's site. None lets `record_entry` take it from a
        site-aware target."""
        return None

    def audit_skip_generic(
        self, request: HttpRequest, obj: ModelT, change: bool
    ) -> bool:
        """True when the admin writes its own, more specific entry instead."""
        return False

    def audit_changed_fields(self, obj: ModelT, changed: list[str]) -> list[str]:
        """The changed field names an add or change entry should name. An
        admin whose own entry already records some of them drops those here."""
        return changed

    def audit_target_label(self, obj: ModelT) -> str:
        """How the entry names `obj`. Override it where the object's text
        holds personal data."""
        return str(obj)

    def get_actions(self, request: HttpRequest) -> dict[str, ActionEntry | None]:
        actions: dict[str, ActionEntry | None] = dict(
            cast(ModelAdmin, super()).get_actions(request)
        )
        entry = actions.get("delete_selected")
        if entry is not None:
            func, name, description = entry
            # Django's stubs type an action as returning `str`; it returns a
            # response or None.
            actions["delete_selected"] = cast(
                ActionEntry,
                (_audited_delete(cast(DeleteAction, func)), name, description),
            )
        return actions

    def changelist_view(
        self, request: HttpRequest, extra_context: dict[str, object] | None = None
    ) -> HttpResponse:
        # A `list_editable` save posts `_save`; Django calls `save_model` and
        # `log_change` for each changed row.
        if (
            cast(ModelAdmin, self).list_editable
            and request.method == "POST"
            and "_save" in request.POST
        ):
            with _audit_run(request):
                response: HttpResponse = cast(ModelAdmin, super()).changelist_view(
                    request, extra_context
                )
            return response
        response = cast(ModelAdmin, super()).changelist_view(request, extra_context)
        return response

    def save_model(
        self, request: HttpRequest, obj: ModelT, form: ModelForm[ModelT], change: bool
    ) -> None:
        changed = list(form.changed_data)
        kept = [name for name in changed if name in self.audit_value_fields]
        # obj already carries the form's values, so the old ones come from the
        # stored row.
        old = (
            _display_values(type(obj)._base_manager.get(pk=obj.pk), kept)
            if change and kept
            else {}
        )
        cast(ModelAdmin, super()).save_model(request, obj, form, change)
        setattr(
            obj,
            STASH_ATTR,
            AuditStash(changed=changed, old=old, new=_display_values(obj, kept)),
        )

    def log_addition(
        self, request: HttpRequest, obj: ModelT, message: str | list[object]
    ) -> LogEntry:
        result = cast(ModelAdmin, super()).log_addition(request, obj, message)
        if not self.audit_skip_generic(request, obj, change=False):
            self._write(request, obj, "record.created", stash=self._audit_stash(obj))
        return result

    def log_change(
        self, request: HttpRequest, obj: ModelT, message: str | list[object]
    ) -> LogEntry:
        result = cast(ModelAdmin, super()).log_change(request, obj, message)
        stash = self._audit_stash(obj)
        changed = stash.changed
        inlines = _inline_changes(message)
        if (changed or inlines) and not self.audit_skip_generic(
            request, obj, change=True
        ):
            self._write(request, obj, "record.changed", stash=stash, inlines=inlines)
        return result

    def log_deletions(
        self, request: HttpRequest, queryset: Iterable[ModelT]
    ) -> list[LogEntry]:
        # Read before the delete, while the rows still exist: a lazy queryset
        # would find none afterwards. Django's own delete view passes a list.
        objects = list(queryset)
        result: list[LogEntry] = cast(ModelAdmin, super()).log_deletions(
            request, cast(QuerySet[ModelT], objects)
        )
        for obj in objects:
            self._write(request, obj, "record.deleted", stash=AuditStash(changed=[]))
        return result

    def _audit_stash(self, obj: ModelT) -> AuditStash:
        stash = _stash_of(obj)
        return replace(
            stash, changed=self.audit_changed_fields(obj, list(stash.changed))
        )

    def _write(
        self,
        request: HttpRequest,
        obj: ModelT,
        action: str,
        *,
        stash: AuditStash,
        inlines: list[JSONValue] | None = None,
    ) -> None:
        fields: list[JSONValue] = [
            _field_entry(obj, name, action, stash) for name in stash.changed
        ]
        details: dict[str, JSONValue] = {
            "via": VIA_DJANGO_ADMIN,
            "model": str(obj._meta.verbose_name),
        }
        if action != "record.deleted":
            details["fields"] = fields
        if inlines is not None:
            details["inlines"] = inlines
        run = _run_of(request)
        organisation = self.audit_organisation(obj)
        record_entry(
            action=action,
            actor=acting_user(request),
            target=obj,
            target_label=self.audit_target_label(obj),
            organisation=organisation,
            subjects=self.audit_subjects(obj),
            details=details,
            run_id=run.run_id if run else None,
            site=self.audit_site(obj),
        )
        if run:
            run.count(action, organisation)


def _audited_delete(func: DeleteAction) -> DeleteAction:
    """The admin's "delete selected", Django's or its own, run as one audited
    bulk run. Django's confirmation page deletes nothing, so it writes nothing."""

    @wraps(func)
    def audited(
        modeladmin: ModelAdmin, request: HttpRequest, queryset: QuerySet[Model]
    ) -> HttpResponse | None:
        with _audit_run(request):
            return func(modeladmin, request, queryset)

    return audited


@contextmanager
def audited_bulk_change(
    admin: AuditedAdminMixin,
    request: HttpRequest,
    queryset: QuerySet[Model],
    fields: Sequence[str],
) -> Iterator[None]:
    """Wrap an admin action that changes `fields` of the selected rows with
    `QuerySet.update`, which calls no save hook. Each row whose values differ
    afterwards gets a `record.changed` entry under one run, then the run's
    summaries. Only fields on the admin's `audit_value_fields` keep their old
    and new values."""
    model = queryset.model
    with _audit_run(request):
        before = {obj.pk: obj for obj in queryset}
        yield
        kept = [name for name in fields if name in admin.audit_value_fields]
        for obj in model._base_manager.filter(pk__in=before):
            previous = before[obj.pk]
            changed = [
                name
                for name in fields
                if _raw_value(previous, name) != _raw_value(obj, name)
            ]
            if not changed:
                continue
            stash = AuditStash(
                changed=changed,
                old=_display_values(previous, [n for n in changed if n in kept]),
                new=_display_values(obj, [n for n in changed if n in kept]),
            )
            admin._write(request, obj, "record.changed", stash=stash, inlines=[])


def _raw_value(obj: Model, name: str) -> object:
    return cast(Field, obj._meta.get_field(name)).value_from_object(obj)
