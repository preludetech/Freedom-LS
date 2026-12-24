"""The admin recorder that writes audit entries.

`site_aware_models.audited_admin` calls the registered recorder for every
change made through the admin. `AuditLogAppConfig.ready()` registers
`AuditAdminRecorder`, which writes `AuditLogEntry` rows.

A bulk run writes one entry per changed object under a shared `run_id`, then
one `bulk_action.completed` summary per organisation, all in one transaction.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import cast

from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import Model
from django.http import HttpRequest

from freedom_ls.audit_log.writer import RunSummaries, acting_user, record_entry
from freedom_ls.base.json_types import JSONValue
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import organisation_of
from freedom_ls.site_aware_models.models import get_cached_site

#: `details["via"]` on an entry written by an admin hook.
VIA_DJANGO_ADMIN = "django_admin"

#: The request attribute holding the bulk run in progress, if any.
RUN_ATTR = "_audit_run"


def _run_of(request: HttpRequest) -> RunSummaries | None:
    run: RunSummaries | None = getattr(request, RUN_ATTR, None)
    return run


class AuditAdminRecorder:
    """Writes the audit entry for each thing done through the admin."""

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
        details: dict[str, JSONValue] = {
            "via": VIA_DJANGO_ADMIN,
            "model": str(obj._meta.verbose_name),
        }
        if fields is not None:
            details["fields"] = fields
        if inlines is not None:
            details["inlines"] = inlines
        run = _run_of(request)
        # An admin's `audit_organisation` is typed loosely below this app.
        owner = cast(Organisation | None, organisation)
        record_entry(
            action=action,
            actor=acting_user(request),
            target=obj,
            target_label=label,
            organisation=owner,
            subjects=subjects,
            details=details,
            run_id=run.run_id if run else None,
            site=site,
        )
        if run:
            run.count(action, owner)

    @contextmanager
    def bulk_run(self, request: HttpRequest) -> Iterator[None]:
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
                yield
                run.write(actor=acting_user(request))
        finally:
            delattr(request, RUN_ATTR)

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
        record_entry(
            action="record.exported",
            actor=acting_user(request),
            target=site,
            target_label=site.name,
            organisation=None,
            details={
                "via": VIA_DJANGO_ADMIN,
                "model": str(model._meta.verbose_name),
                "count": count,
                "filters": filters,
                "filter_labels": filter_labels,
                "search": search,
            },
        )

    def default_organisation(self, obj: Model) -> Organisation | None:
        return organisation_of(obj)
