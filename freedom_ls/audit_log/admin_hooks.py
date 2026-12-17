"""Audit hooks for Django admin classes.

`AuditedAdminMixin` goes before `ModelAdmin` in a class's bases, so every add,
change and single delete through the admin writes an audit entry beside
Django's own `LogEntry`. It imports no admin module, which keeps
`site_aware_models.admin` free to import it.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import cast

from django.contrib.admin import ModelAdmin
from django.contrib.admin.models import LogEntry
from django.contrib.sites.models import Site
from django.core.exceptions import FieldDoesNotExist
from django.db.models import Field, Model, QuerySet
from django.forms import ModelForm
from django.http import HttpRequest

from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import acting_user, record_entry
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of

#: `details["via"]` on an entry written by an admin hook.
VIA_DJANGO_ADMIN = "django_admin"


_STASH_ATTR = "_audit_stash"


@dataclass
class _AuditStash:
    """What `save_model` saw, kept on the object until `log_addition` runs:
    the form is not passed to the log hooks."""

    changed: list[str]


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


def _stash_of(obj: Model) -> _AuditStash:
    """An admin whose `save_model` never reaches this mixin leaves no stash;
    its entry then names no fields."""
    stash: _AuditStash = getattr(obj, _STASH_ATTR, _AuditStash(changed=[]))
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


class AuditedAdminMixin[ModelT: Model]:
    """Writes an audit entry for each add, change and single delete made through
    the admin."""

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

    def save_model(
        self, request: HttpRequest, obj: ModelT, form: ModelForm[ModelT], change: bool
    ) -> None:
        cast(ModelAdmin, super()).save_model(request, obj, form, change)
        setattr(obj, _STASH_ATTR, _AuditStash(changed=list(form.changed_data)))

    def log_addition(
        self, request: HttpRequest, obj: ModelT, message: str | list[object]
    ) -> LogEntry:
        result = cast(ModelAdmin, super()).log_addition(request, obj, message)
        if not self.audit_skip_generic(request, obj, change=False):
            self._write(request, obj, "record.created", changed=_stash_of(obj).changed)
        return result

    def log_change(
        self, request: HttpRequest, obj: ModelT, message: str | list[object]
    ) -> LogEntry:
        result = cast(ModelAdmin, super()).log_change(request, obj, message)
        changed = _stash_of(obj).changed
        inlines = _inline_changes(message)
        if (changed or inlines) and not self.audit_skip_generic(
            request, obj, change=True
        ):
            self._write(
                request, obj, "record.changed", changed=changed, inlines=inlines
            )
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
            self._write(request, obj, "record.deleted", changed=[])
        return result

    def _write(
        self,
        request: HttpRequest,
        obj: ModelT,
        action: str,
        *,
        changed: list[str],
        inlines: list[JSONValue] | None = None,
    ) -> None:
        fields: list[JSONValue] = [
            {"field": name, "label": _field_label(obj, name)} for name in changed
        ]
        details: dict[str, JSONValue] = {
            "via": VIA_DJANGO_ADMIN,
            "model": str(obj._meta.verbose_name),
        }
        if action != "record.deleted":
            details["fields"] = fields
        if inlines is not None:
            details["inlines"] = inlines
        record_entry(
            action=action,
            actor=acting_user(request),
            target=obj,
            target_label=str(obj),
            organisation=self.audit_organisation(obj),
            subjects=self.audit_subjects(obj),
            details=details,
            site=self.audit_site(obj),
        )
