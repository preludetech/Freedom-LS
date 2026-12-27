"""The audit log's tables, the row and export helpers they share and the export record."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

from panel_framework.filters import PeriodFilter, TableFilter
from panel_framework.tables import (
    Column,
    DataTable,
    ExportColumn,
    TableQuery,
)

from django.contrib.contenttypes.models import ContentType
from django.core.paginator import Page
from django.db.models import (
    Case,
    CharField,
    Count,
    F,
    Min,
    Model,
    Q,
    QuerySet,
    Value,
    When,
    Window,
)
from django.db.models.functions import Concat, RowNumber, Trim
from django.http import HttpRequest
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.actions import SUMMARY_ACTIONS
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.queries import with_site_zone
from freedom_ls.audit_log.writer import RUN_ROWS_KEPT, record_entry
from freedom_ls.base.date_display import display_date
from freedom_ls.educator_interface.avatars import user_picture_urls
from freedom_ls.educator_interface.panels.audit_log.filters import (
    AuditActionFilter,
    AuditActorFilter,
)
from freedom_ls.educator_interface.panels.audit_log.scope import organisation_entries
from freedom_ls.educator_interface.panels.audit_log.targets import (
    attach_person_subjects,
    link_person_subjects,
    target_text,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.learner_management.models import Learner, StaffMember

__all__ = [
    "_PERSON_TARGETS",
    "AuditLogEntryTable",
    "OrganisationAuditLogTable",
    "TargetedAuditLogEntryTable",
    "_attach_people",
    "_export_run_id",
    "_export_when",
    "_export_who",
    "_record_export",
    "actor_name",
]


#: Target models that are a person: the user pk is the target itself, or the row's user.
_PERSON_TARGETS: tuple[type[User] | type[Learner] | type[StaffMember], ...] = (
    User,
    Learner,
    StaffMember,
)


def _mark_person_targets(
    entries: Sequence[AuditLogEntry],
) -> dict[type[User] | type[Learner] | type[StaffMember], list[AuditLogEntry]]:
    """Set `target_is_person` and a blank `target_user_pk` on every entry.

    Runs no query: it compares stored content type ids against the
    registry's. Returns the person-target entries grouped by model, which
    the target lookup reads.
    """
    person_models_by_type_id = {
        ContentType.objects.get_for_model(model).pk: model for model in _PERSON_TARGETS
    }
    by_model: dict[
        type[User] | type[Learner] | type[StaffMember], list[AuditLogEntry]
    ] = {}
    for entry in entries:
        model = person_models_by_type_id.get(entry.target_content_type_id)
        entry.target_is_person = model is not None
        entry.target_user_pk = None
        if model is not None:
            by_model.setdefault(model, []).append(entry)
    return by_model


def actor_name(entry: AuditLogEntry) -> str:
    """The actor's current name while the account exists; the name stored with the
    entry once it is gone. Entries are append-only, so a rename never rewrites them."""
    if entry.actor is not None:
        return entry.actor.display_name
    return entry.actor_label


def _with_actor_sort_name(
    entries: QuerySet[AuditLogEntry],
) -> QuerySet[AuditLogEntry]:
    """`entries` annotated with `actor_sort_name`: `actor_name` in SQL, so the
    Who column sorts on the name its cells show."""
    first = Trim("actor__first_name")
    last = Trim("actor__last_name")
    return entries.annotate(
        actor_sort_name=Case(
            When(actor__isnull=True, then=F("actor_label")),
            When(
                ~Q(actor__first_name__regex=r"^\s*$")
                & ~Q(actor__last_name__regex=r"^\s*$"),
                then=Concat(first, Value(" "), last),
            ),
            When(~Q(actor__first_name__regex=r"^\s*$"), then=first),
            When(~Q(actor__last_name__regex=r"^\s*$"), then=last),
            default=F("actor__email"),
            output_field=CharField(),
        )
    )


def _attach_people(
    request: HttpRequest, entries: Sequence[AuditLogEntry], *, person_subjects: bool
) -> None:
    """Set `target_is_person`, `target_user_pk` and the who and target pictures on every entry.

    A person target gets the live user's pk (None once the row is gone, so
    the template shows the neutral circle beside the stored label); any
    other target is not a person and renders as plain text. Keyed on the
    stored content type id against the registry's ids, so no entry's
    `target_content_type` relation is read, and one lookup per model type
    regardless of the page size. The picture URLs follow the live user, so a
    removed picture stops showing; both are None when there is no picture. No
    `is_active` filter: an inactive user keeps their avatar.

    With `person_subjects`, the people each entry names besides its target are
    resolved too and their pictures come from the same lookup; otherwise
    every entry's `person_subjects` is empty and no query is run for them.
    """
    by_model = _mark_person_targets(entries)
    for model, typed in by_model.items():
        user_field = "pk" if model is User else "user_id"
        rows = model.objects.filter(pk__in={entry.target_object_id for entry in typed})
        found: dict[str, int] = {
            str(pk): user_pk for pk, user_pk in rows.values_list("pk", user_field)
        }
        for entry in typed:
            entry.target_user_pk = found.get(entry.target_object_id)
    if person_subjects:
        attach_person_subjects(entries)
        link_person_subjects(
            entries,
            request.user,
            cast(OrganisationScopedRequest, request).organisation,
        )
    else:
        for entry in entries:
            entry.person_subjects = []
    urls = user_picture_urls(
        pk
        for entry in entries
        for pk in (
            entry.actor_id,
            entry.target_user_pk,
            *(subject.user_pk for subject in entry.person_subjects),
        )
        if pk is not None
    )
    for entry in entries:
        entry.actor_name = actor_name(entry)
        entry.actor_picture_url = (
            None if entry.actor_id is None else urls.get(entry.actor_id)
        )
        entry.target_picture_url = (
            None if entry.target_user_pk is None else urls.get(entry.target_user_pk)
        )
        for subject in entry.person_subjects:
            subject.picture_url = (
                None if subject.user_pk is None else urls.get(subject.user_pk)
            )


def _export_when(row: Model) -> str:
    return timezone.localtime(cast(AuditLogEntry, row).created_at).isoformat()


def _export_who(row: Model) -> str:
    return actor_name(cast(AuditLogEntry, row)) or "System"


def _export_target(row: Model) -> str:
    return target_text(cast(AuditLogEntry, row))


def _export_run_id(row: Model) -> str:
    run_id = cast(AuditLogEntry, row).run_id
    return "" if run_id is None else str(run_id)


#: The When filter's presets: URL value to (label, days back, today included).
_WHEN_PRESETS: dict[str, tuple[str, int]] = {
    "today": ("Today", 1),
    "7d": ("Last 7 days", 7),
    "30d": ("Last 30 days", 30),
    "90d": ("Last 90 days", 90),
    "12m": ("Last 12 months", 365),
}


def _audit_filters(actor_filter: AuditActorFilter) -> list[TableFilter]:
    """Who, what and when, in toolbar order."""
    return [
        actor_filter,
        AuditActionFilter(),
        PeriodFilter("when", "When", "created_at", _WHEN_PRESETS),
    ]


def _when_filter_start(query: TableQuery) -> datetime | None:
    """Where the When filter's period begins, or None when no period is chosen.
    Counts days the way PeriodFilter does: from local midnight, today included."""
    values = query.filters.get("when", [])
    days = [_WHEN_PRESETS[value][1] for value in values if value in _WHEN_PRESETS]
    if not days:
        return None
    midnight = timezone.localtime(timezone.now()).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return midnight - timedelta(days=days[0] - 1)


class AuditLogEntryTable(DataTable):
    """A log: sortable on when, who and what, and filterable on the same
    three, wherever it appears (the organisation's Audit log and every
    History tab alike). The model's own ordering is newest first, which
    default_sort names so the When header reads as sorted that way."""

    page_size = 25
    card_template_name = "educator_interface/partials/audit_log_card.html"
    cards_when_narrow = True
    default_sort = "-created_at"
    #: Whether the table's Target column names the people an entry is about.
    names_person_subjects = False
    noun = "entries"
    noun_singular = "entry"
    empty_message = "Nothing has been recorded yet."
    empty_no_results = "No entries match these filters."

    row_detail_template_name = "educator_interface/partials/audit_row_detail.html"

    @staticmethod
    def get_row_label(row: object) -> str:
        entry = cast(AuditLogEntry, row)
        return f"{entry.label}: {entry.target_label}"

    @staticmethod
    def has_row_detail(row: object) -> bool:
        entry = cast(AuditLogEntry, row)
        return bool(
            entry.description or entry.reason or getattr(entry, "run_entries", [])
        )

    @staticmethod
    def get_queryset(request: HttpRequest) -> QuerySet:
        return with_site_zone(organisation_entries(request)).select_related("actor")

    @classmethod
    def filter_queryset(
        cls,
        request: HttpRequest,
        queryset: QuerySet,
        query: TableQuery,
        filters: list[TableFilter] | None = None,
    ) -> QuerySet:
        return super().filter_queryset(
            request, _with_actor_sort_name(queryset), query, filters
        )

    @classmethod
    def get_rows(
        cls,
        request: HttpRequest,
        queryset: QuerySet | Sequence[object],
        query: TableQuery,
    ) -> Page:
        page_obj = super().get_rows(request, queryset, query)
        _attach_people(
            request,
            list(page_obj.object_list),
            person_subjects=cls.names_person_subjects,
        )
        return page_obj

    @classmethod
    def get_end_note(
        cls, request: HttpRequest, query: TableQuery, page_obj: Page
    ) -> str:
        """ "History starts on <date>." on the last page, dated by the site's
        oldest entry in the viewer's time zone, not the organisation's or the
        subject's. An empty page shows it only when the When filter's period
        starts before that entry: the log then has no history that early, as
        opposed to the filters matching nothing within it."""
        if page_obj.has_next():
            return ""
        oldest = AuditLogEntry.objects.aggregate(first=Min("created_at"))["first"]
        if oldest is None:
            return ""
        line = f"History starts on {display_date(oldest)}."
        if page_obj.paginator.count:
            return line
        start = _when_filter_start(query)
        return line if start is not None and start < oldest else ""

    @staticmethod
    def get_filters() -> list[TableFilter]:
        return _audit_filters(AuditActorFilter())

    @classmethod
    def scoped_to(
        cls, entries: Callable[[HttpRequest], QuerySet]
    ) -> type[AuditLogEntryTable]:
        """This table with a Who filter naming only the actors in `entries`."""

        def get_filters() -> list[TableFilter]:
            return _audit_filters(AuditActorFilter(entries))

        return type(cls.__name__, (cls,), {"get_filters": staticmethod(get_filters)})

    @classmethod
    def target_export_column(cls) -> ExportColumn:
        return ExportColumn("Target", "target_label")

    @classmethod
    def get_export_columns(cls) -> list[ExportColumn]:
        # The screen names a column once; a column only the CSV carries is
        # named for the field it holds. `actor.email` reads the actor the
        # export queryset select_relates, and is empty once the actor is gone.
        return [
            ExportColumn("When", _export_when),
            ExportColumn("Who", _export_who),
            ExportColumn("Actor email", "actor.email"),
            ExportColumn("What", "label"),
            ExportColumn("Action", "action"),
            cls.target_export_column(),
            ExportColumn("Description", "description"),
            ExportColumn("Reason", "reason"),
            ExportColumn("Run ID", _export_run_id),
        ]

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="When",
                template_name="cotton/data-table-cells/datetime.html",
                attr="created_at",
                sortable=True,
                cell_class="whitespace-nowrap py-2",
            ),
            Column(
                header="Who",
                template_name="educator_interface/data-table-cells/audit_who.html",
                sortable=True,
                sort_field="actor_sort_name",
                # A person's name keeps a readable width when a long What
                # cell would otherwise squeeze the column.
                cell_class="min-w-48 py-2",
            ),
            Column(
                header="What",
                template_name="educator_interface/data-table-cells/audit_what.html",
                card="primary",
                sortable=True,
                sort_field="action",
                # The description is clipped inside this width rather than
                # widening the table past its wrapper.
                cell_class="max-w-md py-2",
            ),
        ]


class TargetedAuditLogEntryTable(AuditLogEntryTable):
    """Audit log entries that may be about different objects, so each row names its target."""

    card_template_name = "educator_interface/partials/audit_log_card_targeted.html"
    names_person_subjects = True

    @classmethod
    def target_export_column(cls) -> ExportColumn:
        return ExportColumn("Target", _export_target)

    @classmethod
    def prepare_export_rows(cls, request: HttpRequest, rows: list[Model]) -> None:
        entries = cast(list[AuditLogEntry], rows)
        if not entries:
            return
        _mark_person_targets(entries)
        # The CSV streams after the request's site is cleared, so the
        # managers no longer filter by site; every row shares one site.
        attach_person_subjects(entries, site_id=entries[0].site_id)

    @staticmethod
    def get_columns() -> list[Column]:
        when, who, what = AuditLogEntryTable.get_columns()
        # Four columns fit the card at 1280px only with a narrower What cell;
        # the row's details hold the whole description.
        what = replace(what, cell_class="max-w-xs py-2")
        target = Column(
            header="Target",
            template_name="educator_interface/data-table-cells/audit_target.html",
            sortable=True,
            sort_field="target_label",
            # A label with no spaces, such as a domain, breaks rather than
            # widening the table past its wrapper.
            cell_class="min-w-48 wrap-anywhere py-2",
        )
        return [when, who, what, target]


def _record_export(
    request: HttpRequest,
    rows: QuerySet,
    *,
    table: type[AuditLogEntryTable],
    table_key: str,
    scope: str,
    scope_label: str,
) -> QuerySet:
    """Write the entry for an audit log export and return the rows without it.

    The count is taken now, at request time, so the entry describes what the
    person asked for even if rows are written while the CSV streams. The
    entry targets the organisation, so it appears on the organisation's
    Audit log and on neither History tab. Excluding its pk keeps a CSV from
    containing a record of its own download.

    Organisation admins read the entry, so it describes only the
    organisation's own rows: site-level rows in the file are not counted, nor
    is a person named who acted only in those.
    """
    scoped = cast(OrganisationScopedRequest, request)
    query = table.parse_query(request, table_key)
    who = AuditActorFilter()
    own_entries = AuditLogEntry.objects.filter(organisation=scoped.organisation)
    if (chosen := query.filters.get(who.key)) and not who.apply(
        request, own_entries, chosen
    ).exists():
        query = replace(
            query,
            filters={k: v for k, v in query.filters.items() if k != who.key},
        )
    entry = record_entry(
        action="audit_log.exported",
        actor=cast(User, request.user),
        target=scoped.organisation,
        target_label=scoped.organisation.name,
        organisation=scoped.organisation,
        details={
            "scope": scope,
            "scope_label": scope_label,
            "count": rows.filter(organisation=scoped.organisation).count(),
            "filters": ", ".join(table.applied_filter_text(request, query)),
        },
    )
    return rows.exclude(pk=entry.pk)


_RunKey = tuple[UUID, UUID | None, str | None]


def _summary_key(row: AuditLogEntry) -> _RunKey:
    """The run, organisation and, when the summary names one, bulk action
    whose per-object entries a summary row lists."""
    bulk_action = row.details.get("bulk_action")
    return (
        cast(UUID, row.run_id),
        row.organisation_id,
        bulk_action if isinstance(bulk_action, str) else None,
    )


class OrganisationAuditLogTable(TargetedAuditLogEntryTable):
    empty_message = "Nothing has been recorded for this organisation yet."

    @staticmethod
    def get_queryset(request: HttpRequest) -> QuerySet:
        # A bulk run's per-object entries show on the learner and cohort History
        # tabs; here only its summary row stands for the run.
        return AuditLogEntryTable.get_queryset(request).exclude(
            Q(run_id__isnull=False) & ~Q(action__in=SUMMARY_ACTIONS)
        )

    @classmethod
    def get_rows(
        cls,
        request: HttpRequest,
        queryset: QuerySet | Sequence[object],
        query: TableQuery,
    ) -> Page:
        # Skips AuditLogEntryTable.get_rows: the page's entries and the run
        # entries attached below take one target lookup together.
        page_obj = super(AuditLogEntryTable, cls).get_rows(request, queryset, query)
        summaries = [row for row in page_obj.object_list if row.run_id is not None]
        if not summaries:
            _attach_people(
                request,
                list(page_obj.object_list),
                person_subjects=cls.names_person_subjects,
            )
            return page_obj
        # A run's entries belong to its summary's own organisation (none, for
        # a site-level summary), so a run that spans organisations never mixes
        # them. A summary naming its bulk action lists only that action's
        # entries: one rule run writes a summary per action it took.
        in_runs = Q()
        for run_id, organisation_id, action in {_summary_key(row) for row in summaries}:
            in_run = Q(run_id=run_id, organisation_id=organisation_id)
            in_runs |= in_run if action is None else in_run & Q(action=action)
        per_object = (
            with_site_zone(AuditLogEntry.objects.filter(in_runs))
            .select_related("actor")
            .exclude(action__in=SUMMARY_ACTIONS)
        )
        entries_by_run: dict[_RunKey, list[AuditLogEntry]] = {}
        for entry in per_object.annotate(
            position=Window(
                RowNumber(),
                partition_by=[F("run_id"), F("organisation_id"), F("action")],
                order_by=[F("created_at").desc(), F("id").desc()],
            )
        ).filter(position__lte=RUN_ROWS_KEPT):
            key = (cast(UUID, entry.run_id), entry.organisation_id, entry.action)
            entries_by_run.setdefault(key, []).append(entry)
        totals: dict[_RunKey, int] = {
            (run_id, organisation_id, action): total
            for run_id, organisation_id, action, total in per_object.values_list(
                "run_id", "organisation_id", "action"
            ).annotate(total=Count("pk"))
        }
        for row in summaries:
            run_id, organisation_id, action = _summary_key(row)
            keys = [
                key
                for key in totals
                if key[:2] == (run_id, organisation_id)
                and (action is None or key[2] == action)
            ]
            entries = sorted(
                (entry for key in keys for entry in entries_by_run.get(key, [])),
                key=lambda entry: (entry.created_at, entry.id),
                reverse=True,
            )
            row.run_entries = entries[:RUN_ROWS_KEPT]
            row.run_entry_total = sum(totals[key] for key in keys)
            row.run_entries_more = row.run_entry_total - len(row.run_entries)
        _attach_people(
            request,
            [*page_obj.object_list, *(e for row in summaries for e in row.run_entries)],
            person_subjects=cls.names_person_subjects,
        )
        return page_obj
