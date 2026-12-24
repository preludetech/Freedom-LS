"""What an admin class needs so that its changes are recorded.

`AuditedAdminMixin` goes before `ModelAdmin` in a class's bases, so every add,
change and single delete through the admin is handed to the registered
`AdminRecorder`, beside Django's own `LogEntry`. A bulk run (delete selected, a
`list_editable` save, a row-changing admin action) is wrapped in the recorder's
`bulk_run`.

Where the records go is the business of whoever registers the recorder. The
recorder is looked up as each request is handled, because admin modules load
before the app that registers it is ready. With none registered the lookup
raises: a silent gap in the record would be worse than an error.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from functools import wraps
from typing import TYPE_CHECKING, Protocol, cast

from django.contrib.admin import ModelAdmin
from django.contrib.sites.models import Site
from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db.models import Field, Model, QuerySet
from django.forms import ModelForm
from django.http import HttpRequest, HttpResponse

from freedom_ls.base.json_types import JSONValue

if TYPE_CHECKING:
    from django.contrib.admin.models import LogEntry


#: An admin action as `get_actions` returns it: function, name, description.
#: The signature matches the one `ForceDeleteAdminMixin` overrides it with.
ActionEntry = tuple[Callable[..., str], str, str]

#: A "delete selected" action as Django calls it.
DeleteAction = Callable[[ModelAdmin, HttpRequest, QuerySet[Model]], HttpResponse | None]

STASH_ATTR = "_audit_stash"


class AdminRecorder(Protocol):
    """Records what is done through the admin."""

    def record_object(
        self,
        *,
        request: HttpRequest,
        action: str,
        obj: Model,
        label: str,
        organisation: Model | None,
        subjects: Sequence[Model],
        site: Site | None,
        fields: list[JSONValue] | None,
        inlines: list[JSONValue] | None,
    ) -> None:
        """One created, changed or deleted object. `fields` is None for a
        deletion, which names no fields. `inlines` is None where the change
        cannot have touched inline rows."""

    def bulk_run(self, request: HttpRequest) -> AbstractContextManager[None]:
        """Entries recorded through `request` while this is open share one run,
        and roll back together."""

    def record_export(
        self,
        *,
        request: HttpRequest,
        site: Site,
        model: type[Model],
        count: int,
        filters: dict[str, JSONValue],
        filter_labels: list[JSONValue],
        search: bool,
    ) -> None:
        """A download of `count` rows of `model`."""

    def default_organisation(self, obj: Model) -> Model | None:
        """The organisation `obj` belongs to, unless its admin says otherwise."""


_recorder: AdminRecorder | None = None


def register_admin_recorder(recorder: AdminRecorder) -> None:
    """Make `recorder` the one every admin change goes to, replacing any other."""
    global _recorder
    _recorder = recorder


def has_admin_recorder() -> bool:
    return _recorder is not None


def admin_recorder() -> AdminRecorder:
    if _recorder is None:
        raise ImproperlyConfigured(
            "no admin recorder is registered, so this admin change cannot be recorded"
        )
    return _recorder


@contextmanager
def use_admin_recorder(recorder: AdminRecorder | None) -> Iterator[None]:
    """Swap the registered recorder, or remove it with None, and restore it
    afterwards."""
    global _recorder
    previous = _recorder
    _recorder = recorder
    try:
        yield
    finally:
        _recorder = previous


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

    def audit_organisation(self, obj: ModelT) -> Model | None:
        """The organisation the entry belongs to."""
        return admin_recorder().default_organisation(obj)

    def audit_subjects(self, obj: ModelT) -> Sequence[Model]:
        """Further objects the entry should show up under, besides `obj`."""
        return ()

    def audit_site(self, obj: ModelT) -> Site | None:
        """The entry's site. None lets the recorder take it from a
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
            with admin_recorder().bulk_run(request):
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
        fields: list[JSONValue] | None = None
        if action != "record.deleted":
            fields = [_field_entry(obj, name, action, stash) for name in stash.changed]
        admin_recorder().record_object(
            request=request,
            action=action,
            obj=obj,
            label=self.audit_target_label(obj),
            organisation=self.audit_organisation(obj),
            subjects=self.audit_subjects(obj),
            site=self.audit_site(obj),
            fields=fields,
            inlines=inlines,
        )


def _audited_delete(func: DeleteAction) -> DeleteAction:
    """The admin's "delete selected", Django's or its own, run as one audited
    bulk run. Django's confirmation page deletes nothing, so it writes nothing."""

    @wraps(func)
    def audited(
        modeladmin: ModelAdmin, request: HttpRequest, queryset: QuerySet[Model]
    ) -> HttpResponse | None:
        with admin_recorder().bulk_run(request):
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
    with admin_recorder().bulk_run(request):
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
