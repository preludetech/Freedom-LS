"""Site-level audit entries (no organisation) in each organisation's Audit log."""

from __future__ import annotations

from typing import cast
from uuid import uuid4

import pytest

from django.contrib.sites.models import Site
from django.http import HttpRequest
from django.test import Client, RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.panels.audit_log.scope import organisation_entries
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_rows,
    _audit_log_url,
    _export_audit_csv,
    _get_document,
    _history_rows,
    _interface_url,
    _learner_page,
    organisation_admin_viewer,
)
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

pytestmark = pytest.mark.usefixtures("_site_context")

SITE_NOTE = "Site-wide entries show in every organisation's log."


def _site_level_entry(label: str = "Site thing", **overrides: object):
    return AuditLogEntryFactory(
        organisation=None, target_label=label, action="cohort.created", **overrides
    )


SEEDED_LABELS = {"Ours", "Site thing", "Elsewhere"}


def _targets(document) -> list[str]:
    """The seeded targets in the log, leaving out entries a viewer's own role
    grant writes."""
    return [
        label
        for row in _audit_log_rows(document)
        for label in SEEDED_LABELS
        if len(row) > 3 and label in row[3]
    ]


def _client_for(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _site_admin(mock_site_context: Site) -> User:
    user = cast(User, UserFactory(staff=True))
    assign_role(UserFactory(superuser=True), user, "site_admin", mock_site_context)
    return user


@pytest.mark.django_db
def test_a_superuser_sees_a_site_level_entry_in_two_organisations_logs(
    staff_client: Client,
):
    first = OrganisationFactory()
    second = OrganisationFactory()
    _site_level_entry("Site thing")

    first_targets = _targets(_audit_log_document(staff_client, first))
    second_targets = _targets(_audit_log_document(staff_client, second))

    assert (first_targets, second_targets) == (["Site thing"], ["Site thing"])


@pytest.mark.django_db
def test_a_site_admin_sees_a_site_level_entry_in_two_organisations_logs(
    mock_site_context: Site,
):
    first = OrganisationFactory()
    second = OrganisationFactory()
    _site_level_entry("Site thing")
    client = _client_for(_site_admin(mock_site_context))

    first_targets = _targets(_audit_log_document(client, first))
    second_targets = _targets(_audit_log_document(client, second))

    assert (first_targets, second_targets) == (["Site thing"], ["Site thing"])


@pytest.mark.django_db
def test_an_organisation_admin_sees_no_site_level_entry_in_rows_filter_or_csv():
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    actor = UserFactory(first_name="Sitewide", last_name="Actor")
    _site_level_entry("Site thing", actor=actor)
    client = _client_for(organisation_admin_viewer(organisation))

    document = _audit_log_document(client, organisation)
    _, csv_rows, _ = _export_audit_csv(
        client, _audit_log_url(organisation), table_key="audit_log"
    )

    who_options = [o.text_content() for o in document.cssselect("option")]
    assert (
        _targets(document),
        any("Sitewide Actor" in option for option in who_options),
        any("Site thing" in " ".join(row) for row in csv_rows),
    ) == (["Ours"], False, False)


@pytest.mark.django_db
def test_a_site_level_admin_finds_a_site_level_actor_in_the_who_filter(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    _site_level_entry(actor=UserFactory(first_name="Sitewide", last_name="Actor"))

    document = _audit_log_document(staff_client, organisation)

    who_options = [o.text_content() for o in document.cssselect("option")]
    assert any("Sitewide Actor" in option for option in who_options)


@pytest.mark.django_db
def test_a_site_level_admins_csv_includes_the_site_level_entry(staff_client: Client):
    organisation = OrganisationFactory()
    _site_level_entry("Site thing")

    _, rows, _ = _export_audit_csv(
        staff_client, _audit_log_url(organisation), table_key="audit_log"
    )

    assert any("Site thing" in " ".join(row) for row in rows)


@pytest.mark.django_db
def test_no_history_tab_shows_a_site_level_entry_even_to_a_site_level_admin(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    cohort = CohortFactory(organisation=organisation)
    AuditLogEntryFactory(
        target=learner, organisation=None, target_label="Learner site thing"
    )
    AuditLogEntryFactory(
        target=cohort, organisation=None, target_label="Cohort site thing"
    )

    learner_rows = _history_rows(_learner_page(staff_client, learner, "history"))
    cohort_rows = _history_rows(
        _get_document(
            staff_client,
            _interface_url(organisation.slug, f"cohorts/{cohort.pk}/__tabs/history"),
        )
    )

    shown = " ".join(" ".join(row) for row in learner_rows + cohort_rows)
    assert "site thing" not in shown


@pytest.mark.django_db
def test_another_sites_site_level_entry_never_shows(staff_client: Client):
    organisation = OrganisationFactory()
    other_site = Site.objects.create(domain="other.example.com", name="Other")
    _site_level_entry("Elsewhere", site=other_site)

    assert _targets(_audit_log_document(staff_client, organisation)) == []


def _export_details(client: Client, organisation: Organisation, who: str = ""):
    """The details of the entry an export of the log, narrowed to `who`, writes."""
    response = client.get(
        _audit_log_url(organisation),
        {"audit_log-export": "csv", "audit_log-who": who},
    )
    assert response.status_code == 200
    return AuditLogEntry.objects.get(action="audit_log.exported").details


@pytest.mark.django_db
def test_an_export_entry_counts_only_the_organisations_own_rows(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    _site_level_entry()

    assert _export_details(staff_client, organisation)["count"] == 1


@pytest.mark.django_db
def test_an_export_entry_leaves_out_a_who_filter_matching_only_site_level_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    actor = UserFactory(first_name="Sitewide", last_name="Actor")
    _site_level_entry(actor=actor)

    details = _export_details(staff_client, organisation, who=str(actor.pk))

    assert (details["count"], details["filters"]) == (0, "")


@pytest.mark.django_db
def test_an_export_entry_names_a_who_filter_the_organisations_own_rows_match(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    actor = UserFactory(first_name="Both", last_name="Sides")
    AuditLogEntryFactory(target=organisation, actor=actor)
    _site_level_entry(actor=actor)

    details = _export_details(staff_client, organisation, who=str(actor.pk))

    assert (details["count"], details["filters"]) == (1, "Who: Both Sides")


@pytest.mark.django_db
def test_a_run_summary_lists_and_counts_only_its_own_organisations_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    run_id = uuid4()
    for scope, count in ((organisation, 1), (other, 2), (None, 3)):
        for _ in range(count):
            AuditLogEntryFactory(
                target=other,
                organisation=scope,
                action="learner.deactivated",
                run_id=run_id,
            )
    AuditLogEntryFactory(
        target=organisation,
        action="bulk_action.completed",
        run_id=run_id,
        details={"counts": {"changed": 1, "skipped": 0, "failed": 0}},
    )

    document = _audit_log_document(staff_client, organisation)

    (detail,) = document.cssselect("tbody tr[data-row-detail]")
    assert len(detail.cssselect("li")) == 1


@pytest.mark.django_db
def test_each_summary_of_a_run_lists_only_the_entries_of_its_own_action(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    run_id = uuid4()
    for action, count in (("registration.added", 3), ("registration.deactivated", 2)):
        for _ in range(count):
            AuditLogEntryFactory(
                target=organisation,
                organisation=organisation,
                action=action,
                run_id=run_id,
            )
        AuditLogEntryFactory(
            target=organisation,
            action="bulk_action.completed",
            run_id=run_id,
            details={
                "counts": {"changed": count, "skipped": 0, "failed": 0},
                "bulk_action": action,
            },
        )

    document = _audit_log_document(staff_client, organisation)

    details = document.cssselect("tbody tr[data-row-detail]")
    assert sorted(len(detail.cssselect("li")) for detail in details) == [2, 3]


@pytest.mark.django_db
def test_a_site_level_run_summary_lists_only_site_level_run_entries(
    staff_client: Client,
):
    organisation = OrganisationFactory()
    run_id = uuid4()
    for scope, count in ((organisation, 2), (None, 3)):
        for _ in range(count):
            AuditLogEntryFactory(
                target=organisation,
                organisation=scope,
                action="learner.deactivated",
                run_id=run_id,
            )
    AuditLogEntryFactory(
        target=organisation,
        organisation=None,
        action="bulk_action.completed",
        run_id=run_id,
        details={"counts": {"changed": 3, "skipped": 0, "failed": 0}},
    )

    document = _audit_log_document(staff_client, organisation)

    (detail,) = document.cssselect("tbody tr[data-row-detail]")
    assert len(detail.cssselect("li")) == 3


@pytest.mark.django_db
def test_the_site_wide_note_shows_only_to_a_site_level_admin(staff_client: Client):
    organisation = OrganisationFactory()

    admin_note = _audit_log_document(staff_client, organisation).cssselect(
        '[data-testid="audit-site-wide-note"]'
    )
    org_admin_note = _audit_log_document(
        _client_for(organisation_admin_viewer(organisation)), organisation
    ).cssselect('[data-testid="audit-site-wide-note"]')

    assert (
        [n.text_content().strip() for n in admin_note],
        org_admin_note,
    ) == ([SITE_NOTE], [])


@pytest.mark.django_db
def test_the_site_wide_label_renders_on_a_site_level_row_only(staff_client: Client):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation, target_label="Ours")
    _site_level_entry("Site thing")

    document = _audit_log_document(staff_client, organisation)

    labelled = [
        row.text_content()
        for row in document.cssselect("tbody tr:not([data-row-detail])")
        if row.cssselect('[data-testid="audit-site-wide"]')
    ]
    assert (len(labelled), "Site thing" in labelled[0]) == (1, True)


@pytest.mark.django_db
def test_the_entries_an_organisation_admin_counts_leave_out_site_level_ones(
    site_aware_request: RequestFactory,
):
    organisation = OrganisationFactory()
    AuditLogEntryFactory(target=organisation)
    _site_level_entry()
    request = site_aware_request.get("/")
    request.user = organisation_admin_viewer(organisation)
    request.organisation = organisation

    assert not organisation_entries(request).filter(organisation__isnull=True).exists()


@pytest.mark.django_db
def test_the_entries_a_site_level_admin_counts_include_site_level_ones(
    audit_request: tuple[HttpRequest, Organisation],
):
    request, organisation = audit_request
    AuditLogEntryFactory(target=organisation)
    _site_level_entry()

    assert organisation_entries(request).count() == 2
