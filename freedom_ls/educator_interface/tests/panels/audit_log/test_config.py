"""The audit log page's access rules and its CSV export."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from datetime import timedelta
from typing import cast
from uuid import uuid4

import pytest
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_url,
    _cohort_admin_with_history,
    _cohort_history_url,
    _export_audit_csv,
    _get_document,
    _history_export_url,
    _interface_url,
    _record_run,
    _visible_text,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.query_counts import (
    OBJECT_GRANT_TABLE,
    SITE_GRANT_TABLE,
    queries_reading,
)
from freedom_ls.tests.site_context import site_context, streamed_without_ambient_request


def _audit_log_export(
    client: Client, organisation: Organisation, **filters: str
) -> tuple[list[str], list[list[str]], str]:
    response = client.get(
        _audit_log_url(organisation),
        {"audit_log-export": "csv", **filters},
    )
    assert response.status_code == 200
    body = streamed_without_ambient_request(response)
    header, *rows = list(csv.reader(io.StringIO(body, newline="")))
    return header, rows, response["Content-Disposition"]


@pytest.mark.django_db
def test_an_admin_of_another_organisation_gets_a_404_on_the_audit_log(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    other_organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    admin = LearnerFactory(user__staff=True, organisation=other_organisation).user
    assign_role(grantor, admin, "organisation_admin", other_organisation)

    response = logged_in_client(admin).get(_audit_log_url(organisation))

    assert response.status_code == 404


@pytest.mark.django_db
def test_a_cohort_admin_gets_a_404_on_the_audit_log_and_no_menu_entry(
    mock_site_context, logged_in_client
):
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    client = logged_in_client(educator)

    page = _get_document(client, _interface_url(organisation.slug, "cohorts"))
    response = client.get(_audit_log_url(organisation))
    nested = client.get(_interface_url(organisation.slug, "audit-log/anything"))

    (nav,) = page.cssselect("#sidebar-nav")
    hrefs = [a.get("href") for a in nav.cssselect("a")]
    assert (
        _interface_url(organisation.slug, "audit-log") in hrefs,
        response.status_code,
        nested.status_code,
    ) == (False, 404, 404)


@pytest.mark.django_db
def test_the_audit_log_toolbar_offers_the_csv_export(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation)

    document = _audit_log_document(staff_client, organisation)

    assert document.cssselect("#main-content a[href*='audit_log-export=csv']")
    # An admin who may read the log is also given its menu entry.
    hrefs = [a.get("href") for a in document.cssselect("#sidebar-nav a")]
    assert _interface_url(organisation.slug, "audit-log") in hrefs


@pytest.mark.django_db
def test_the_audit_log_export_honours_the_who_filter(staff_client: Client):
    organisation = OrganisationFactory()
    ada = UserFactory(first_name="Ada", last_name="Admin")
    AuditLogEntryFactory(target=organisation, actor=ada, target_label="Match")
    AuditLogEntryFactory(target=organisation, actor=None, target_label="Other actor")

    _header, rows, _disposition = _audit_log_export(
        staff_client, organisation, **{"audit_log-who": str(ada.pk)}
    )

    assert [row[5] for row in rows] == ["Match"]


@pytest.mark.django_db
def test_the_audit_log_export_honours_the_what_filter(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(
        target=organisation, action="cohort.created", target_label="Match"
    )
    AuditLogEntryFactory(
        target=organisation, action="role.assigned", target_label="Other action"
    )

    _header, rows, _disposition = _audit_log_export(
        staff_client, organisation, **{"audit_log-what": "cohort.created"}
    )

    assert [row[5] for row in rows] == ["Match"]


@pytest.mark.django_db
def test_the_audit_log_export_honours_the_when_filter(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Recent")
    AuditLogEntryFactory(
        target=organisation,
        target_label="Old",
        created_at=timezone.now() - timedelta(days=10),
    )

    _header, rows, _disposition = _audit_log_export(
        staff_client, organisation, **{"audit_log-when": "today"}
    )

    assert [row[5] for row in rows] == ["Recent"]


@pytest.mark.django_db
def test_the_audit_log_export_is_named_for_the_organisation(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation)

    _header, _rows, disposition = _audit_log_export(staff_client, organisation)

    assert disposition == (
        f'attachment; filename="audit_log-{organisation.slug}-{timezone.localdate():%Y-%m-%d}.csv"'
    )


@pytest.mark.django_db
def test_the_audit_log_export_holds_a_runs_summary_and_every_per_object_entry(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learners = [LearnerFactory(organisation=organisation) for _ in range(3)]
    run_id = uuid4()
    _record_run(organisation, learners, run_id)

    _header, rows, _disposition = _audit_log_export(staff_client, organisation)

    assert (len(rows), {row[8] for row in rows}) == (4, {str(run_id)})


@pytest.mark.django_db
def test_a_what_filter_on_the_per_object_action_drops_the_runs_summary(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learners = [LearnerFactory(organisation=organisation) for _ in range(3)]
    _record_run(organisation, learners, uuid4())

    _header, rows, _disposition = _audit_log_export(
        staff_client, organisation, **{"audit_log-what": "learner.deactivated"}
    )

    assert [row[3] for row in rows] == ["Learner deactivated"] * 3


@pytest.mark.django_db
def test_the_audit_log_export_leaves_out_another_organisations_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    AuditLogEntryFactory(target=OrganisationFactory(), target_label="Theirs")

    _header, rows, _disposition = _audit_log_export(staff_client, organisation)

    assert [row[5] for row in rows] == ["Ours"]


@pytest.mark.django_db
def test_the_audit_log_export_leaves_out_another_sites_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    with site_context(SiteFactory()):
        AuditLogEntryFactory(target=organisation, target_label="Other site")

    _header, rows, _disposition = _audit_log_export(staff_client, organisation)

    assert [row[5] for row in rows] == ["Ours"]


@pytest.mark.django_db
def test_the_audit_log_export_records_its_scope_and_applied_filters(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    orla = UserFactory(first_name="Orla", last_name="Admin")
    AuditLogEntryFactory(target=organisation, actor=orla, action="learner.deactivated")

    _audit_log_export(
        staff_client,
        organisation,
        **{"audit_log-who": str(orla.pk), "audit_log-what": "learner.deactivated"},
    )

    entry = AuditLogEntry.objects.get(action="audit_log.exported")
    assert entry.details == {
        "scope": "organisation",
        "scope_label": "",
        "count": 1,
        "filters": "Who: Orla Admin, What: Learner deactivated",
    }


@pytest.mark.django_db
def test_the_audit_log_export_omits_its_own_entry_and_a_second_export_holds_it(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")

    _header, first_rows, _disposition = _audit_log_export(staff_client, organisation)
    _header, second_rows, _disposition = _audit_log_export(staff_client, organisation)

    assert (
        [row[4] for row in first_rows if "exported" in row[4]],
        len([row for row in second_rows if "exported" in row[4]]),
    ) == ([], 1)


@pytest.mark.django_db
def test_a_cohort_admin_gets_no_organisation_audit_log(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_admin", cohort)

    response = logged_in_client(educator).get(
        _interface_url(organisation.slug, "audit-log")
    )

    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "target"),
    [
        ("cohort_admin", "audit_log"),
        ("cohort_viewer", "cohort_history"),
        ("cohort_viewer", "audit_log"),
    ],
)
def test_a_cohort_role_gets_a_404_on_the_exports_it_may_not_read(
    mock_site_context: Site,
    logged_in_client: Callable[[User], Client],
    role: str,
    target: str,
) -> None:
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, role, cohort)
    url, key = (
        (_cohort_history_url(cohort), "history-export")
        if target == "cohort_history"
        else (_audit_log_url(organisation), "audit_log-export")
    )

    response = logged_in_client(educator).get(url, {key: "csv"})

    assert response.status_code == 404


TARGET_COLUMN = 5
#: Queries of the organisation export of 3 entries, which 30 entries must not exceed.
BUDGET = 11
#: Queries of the learner History export of one entry.
HISTORY_BUDGET = 15
#: Ceiling for a cohort admin's learner History tab. A grants load per can()
#: call, in place of one per read request, costs 54.
COHORT_ADMIN_HISTORY_TAB_BUDGET = 43
#: Ceiling for a cohort admin's learner History export, view and stream.
#: A grants load per can() call, in place of one per read request, costs 44.
COHORT_ADMIN_HISTORY_EXPORT_BUDGET = 31
#: Reads of each grant table in the learner History export: one load for
#: can(), and four from the queryset helpers in learner_management/queries.py,
#: which query the grant tables themselves.
EXPORT_GRANT_READS = 5


def _entry_naming(
    organisation: Organisation, *subjects: object, **fields: object
) -> AuditLogEntry:
    """An entry whose target is the organisation and whose subjects follow the target's key."""
    return cast(
        AuditLogEntry,
        AuditLogEntryFactory(
            target=organisation,
            organisation=organisation,
            subjects=[subject_key(organisation), *(subject_key(s) for s in subjects)],
            **fields,
        ),
    )


def _export_targets(client: Client, organisation: Organisation) -> list[str]:
    _header, rows, _disposition = _audit_log_export(client, organisation)
    return [row[TARGET_COLUMN] for row in rows]


@pytest.mark.django_db
def test_the_export_target_reads_as_the_cells_label_and_the_learners_name(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Able"
    )
    _entry_naming(organisation, learner, target_label="Capped quiz, extra attempts")

    document = _audit_log_document(staff_client, organisation)

    (cell,) = [
        _visible_text(row.cssselect("td")[4])
        for row in document.cssselect("tbody tr:not([data-row-detail])")
    ]
    # The cell's chip begins with the avatar initials, which the CSV has no use for.
    assert " ".join(cell.split()) == "Capped quiz, extra attempts for AA Ada Able"
    assert _export_targets(staff_client, organisation) == [
        "Capped quiz, extra attempts for Ada Able"
    ]


@pytest.mark.django_db
def test_the_export_target_joins_several_names_with_semicolons(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    first = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Able"
    )
    second = LearnerFactory(
        organisation=organisation, user__first_name="Bo", user__last_name="Baker"
    )
    _entry_naming(organisation, first, second, target_label="Swap")

    assert _export_targets(staff_client, organisation) == [
        "Swap for Ada Able; Bo Baker"
    ]


@pytest.mark.django_db
def test_the_export_target_names_a_deleted_learner_and_a_deleted_applicant(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    gone_learner = LearnerFactory(organisation=organisation)
    gone_user = UserFactory()
    _entry_naming(organisation, gone_learner, target_label="Learner thing")
    _entry_naming(organisation, gone_user, target_label="Applicant thing")
    gone_learner.delete()
    gone_user.delete()

    assert sorted(_export_targets(staff_client, organisation)) == [
        "Applicant thing for a deleted person",
        "Learner thing for a deleted learner",
    ]


@pytest.mark.django_db
def test_the_export_target_neutralises_a_formula_in_the_label_and_keeps_the_name(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="=HYPERLINK",
        user__last_name="Able",
    )
    _entry_naming(organisation, learner, target_label="=SUM(A1)")

    assert _export_targets(staff_client, organisation) == [
        "'=SUM(A1) for =HYPERLINK Able"
    ]


@pytest.mark.django_db
def test_the_export_target_never_names_a_learner_of_another_site(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    with site_context(SiteFactory()):
        outsider = LearnerFactory(user__first_name="Out", user__last_name="Sider")
    _entry_naming(organisation, outsider, target_label="Thing")

    targets = _export_targets(staff_client, organisation)

    assert targets == ["Thing for a deleted learner"]


def _export_with_entries(client: Client, organisation: Organisation, count: int) -> int:
    """Rows in the Target column of an export of `count` entries, each naming its own learner."""
    for index in range(count):
        learner = LearnerFactory(organisation=organisation)
        _entry_naming(organisation, learner, target_label=f"Thing {index}")
    return len(_export_targets(client, organisation))


@pytest.mark.django_db
def test_the_export_target_costs_the_same_queries_for_3_entries_as_for_30(
    staff_client: Client, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """One chunk of rows resolves its people with one `Learner` lookup
    (selecting the user) and one `User` lookup, whatever the row count. A
    request before the measured block warms the per-process caches."""
    organisation = OrganisationFactory()
    _export_with_entries(staff_client, organisation, 3)
    with django_assert_max_num_queries(BUDGET):
        _audit_log_export(staff_client, organisation)
    _export_with_entries(staff_client, organisation, 27)
    with django_assert_max_num_queries(BUDGET):
        _header, rows, _disposition = _audit_log_export(staff_client, organisation)
    assert len(rows) >= 30


@pytest.mark.django_db
def test_the_learner_history_export_target_is_the_stored_label(
    staff_client: Client, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """The learner History table does not name people, so its export holds
    the stored target label even for an entry with a learner subject."""
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=learner,
        organisation=organisation,
        target_label="Stored label",
        subjects=[subject_key(learner), subject_key(learner)],
    )
    url = _history_export_url(learner)
    _export_audit_csv(staff_client, url)

    with django_assert_max_num_queries(HISTORY_BUDGET):
        _header, (row,), _disposition = _export_audit_csv(staff_client, url)

    assert row[TARGET_COLUMN] == "Stored label"


def _entries_about(learner: Learner, cohort: Cohort, count: int) -> None:
    for _ in range(count):
        AuditLogEntryFactory(
            target=learner,
            organisation=learner.organisation,
            subjects=[subject_key(learner), subject_key(cohort)],
        )


@pytest.mark.django_db
def test_the_learner_history_export_costs_a_cohort_admin_the_same_queries_for_3_entries_as_for_25(
    mock_site_context,
    logged_in_client,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    """The cohort admin's permission and cohort lookups cost a fixed number
    of queries, whatever the row count. A request before each measured block
    warms the per-process caches."""
    organisation = OrganisationFactory()
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    learner = LearnerFactory(organisation=organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    grantor = LearnerFactory(user__superuser=True).user
    educator = LearnerFactory(user__staff=True, organisation=organisation).user
    assign_role(grantor, educator, "cohort_admin", cohort)
    client = logged_in_client(educator)
    url = _history_export_url(learner)
    _entries_about(learner, cohort, 3)
    _export_audit_csv(client, url)
    with CaptureQueriesContext(connection) as small:
        _export_audit_csv(client, url)
    small_count = len(small)
    _entries_about(learner, cohort, 22)
    _export_audit_csv(client, url)

    with django_assert_max_num_queries(small_count):
        _header, rows, _disposition = _export_audit_csv(client, url)

    assert len(rows) >= 25


@pytest.mark.django_db
def test_a_cohort_admins_learner_history_tab_stays_within_budget(
    mock_site_context,
    logged_in_client,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    client, _organisation, _cohort, learner = _cohort_admin_with_history(
        logged_in_client
    )
    url = _history_export_url(learner)
    client.get(url)

    with django_assert_max_num_queries(COHORT_ADMIN_HISTORY_TAB_BUDGET):
        response = client.get(url)

    assert response.status_code == 200


@pytest.mark.django_db
def test_a_cohort_admins_learner_history_export_stays_within_budget(
    mock_site_context,
    logged_in_client,
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    client, _organisation, _cohort, learner = _cohort_admin_with_history(
        logged_in_client
    )
    url = _history_export_url(learner)
    _export_audit_csv(client, url)

    with django_assert_max_num_queries(COHORT_ADMIN_HISTORY_EXPORT_BUDGET):
        _header, rows, _disposition = _export_audit_csv(client, url)

    assert len(rows) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("table", [SITE_GRANT_TABLE, OBJECT_GRANT_TABLE])
def test_the_learner_history_export_loads_a_cohort_admins_grants_once_for_can(
    mock_site_context, logged_in_client, table: str
) -> None:
    client, _organisation, _cohort, learner = _cohort_admin_with_history(
        logged_in_client
    )
    url = _history_export_url(learner)
    _export_audit_csv(client, url)

    with CaptureQueriesContext(connection) as captured:
        _header, rows, _disposition = _export_audit_csv(client, url)

    assert len(rows) == 1
    assert queries_reading(table, captured) <= EXPORT_GRANT_READS
