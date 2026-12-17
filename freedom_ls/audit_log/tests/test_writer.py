import uuid

import pytest

from django.contrib.auth.models import AnonymousUser
from django.contrib.sites.models import Site
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.audit_log.writer import (
    RUN_LABEL_LENGTH,
    RUN_ROWS_KEPT,
    RunSummaries,
    acting_user,
    record_entry,
    record_run_summary,
    subject_key,
    subject_keys_for,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import drop_ambient_request


def _record(target, **overrides):
    arguments = {
        "action": "cohort.created",
        "actor": None,
        "target": target,
        "target_label": target.name,
        "organisation": target,
    }
    return record_entry(**{**arguments, **overrides})


@pytest.mark.django_db
def test_an_unknown_action_raises_and_writes_nothing(mock_site_context):
    organisation = OrganisationFactory()

    with pytest.raises(ValueError, match="widget\\.exploded"):
        _record(organisation, action="widget.exploded")

    assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
def test_the_site_is_the_targets_when_there_is_no_request(mock_site_context):
    organisation = OrganisationFactory()
    drop_ambient_request()

    entry = _record(organisation)

    assert entry.site == organisation.site


@pytest.mark.django_db
def test_an_explicit_site_wins_over_the_targets(mock_site_context):
    organisation = OrganisationFactory()
    other_site = SiteFactory()

    entry = _record(organisation, site=other_site)

    assert entry.site == other_site


@pytest.mark.django_db
def test_a_null_actor_leaves_the_actor_label_empty(mock_site_context):
    entry = _record(OrganisationFactory(), actor=None)

    assert (entry.actor, entry.actor_label) == (None, "")


@pytest.mark.django_db
def test_the_actor_label_is_the_actors_display_name(mock_site_context):
    actor = UserFactory()

    entry = _record(OrganisationFactory(), actor=actor)

    assert (entry.actor, entry.actor_label) == (actor, actor.display_name)


@pytest.mark.django_db
def test_the_labels_hold_the_longest_display_name(mock_site_context):
    """A display name runs to 401 characters: two 200-character names and
    a space."""
    actor = UserFactory(first_name="a" * 200, last_name="b" * 200)

    entry = _record(OrganisationFactory(), actor=actor, target_label=actor.display_name)

    entry.refresh_from_db()
    assert len(entry.actor_label) == len(entry.target_label) == 401


@pytest.mark.django_db
def test_labels_survive_deleting_the_actor_and_the_target(mock_site_context):
    actor = UserFactory()
    site = Site.objects.get_current()
    organisation = OrganisationFactory(name="Doomed")
    entry = _record(organisation, actor=actor, site=site, organisation=None)
    actor_label = entry.actor_label

    actor.delete()
    organisation.delete()

    entry = AuditLogEntry.unscoped.get(pk=entry.pk)
    assert (entry.actor, entry.actor_label, entry.target_label) == (
        None,
        actor_label,
        "Doomed",
    )


@pytest.mark.django_db
def test_subjects_hold_the_targets_key_then_the_extra_keys(mock_site_context):
    organisation = OrganisationFactory()
    extra = OrganisationFactory()

    entry = _record(organisation, subjects=[extra])

    assert entry.subjects == [subject_key(organisation), subject_key(extra)]


@pytest.mark.django_db
def test_the_reason_is_stripped(mock_site_context):
    entry = _record(OrganisationFactory(), reason="  left the company \n")

    assert entry.reason == "left the company"


@pytest.mark.django_db
def test_a_reason_at_the_length_limit_is_stored(mock_site_context):
    entry = _record(OrganisationFactory(), reason="x" * REASON_LENGTH)

    assert len(entry.reason) == REASON_LENGTH


@pytest.mark.django_db
def test_a_reason_over_the_length_limit_raises_and_writes_nothing(mock_site_context):
    with pytest.raises(ValueError, match="longer than"):
        _record(OrganisationFactory(), reason="x" * (REASON_LENGTH + 1))

    assert AuditLogEntry.unscoped.count() == 0


def _summary(organisation, **overrides):
    arguments = {
        "action": "bulk_action.completed",
        "run_id": uuid.uuid4(),
        "organisation": organisation,
        "actor": None,
        "counts": {"changed": 3, "skipped": 1, "failed": 0},
    }
    return record_run_summary(**{**arguments, **overrides})


@pytest.mark.django_db
def test_a_run_summary_targets_the_organisation_and_carries_the_run_id(
    mock_site_context,
):
    organisation = OrganisationFactory()
    run_id = uuid.uuid4()

    entry = _summary(organisation, run_id=run_id)

    assert (
        entry.run_id,
        entry.organisation,
        entry.target_object_id,
        entry.target_label,
        entry.subjects,
    ) == (
        run_id,
        organisation,
        str(organisation.pk),
        organisation.name,
        [subject_key(organisation)],
    )


@pytest.mark.django_db
def test_a_run_summary_cuts_rows_and_labels_and_flags_truncation(mock_site_context):
    rows = [("x" * (RUN_LABEL_LENGTH + 10), "skipped")] * (RUN_ROWS_KEPT + 1)

    entry = _summary(OrganisationFactory(), rows=rows)

    assert (
        len(entry.details["rows"]),
        len(entry.details["rows"][0]["label"]),
        entry.details["truncated"],
    ) == (RUN_ROWS_KEPT, RUN_LABEL_LENGTH, True)


@pytest.mark.django_db
def test_a_run_summary_within_the_row_limit_is_not_truncated(mock_site_context):
    entry = _summary(OrganisationFactory(), rows=[("Row 2", "invalid email")])

    assert (entry.details["rows"], entry.details["truncated"]) == (
        [{"label": "Row 2", "outcome": "invalid email"}],
        False,
    )


@pytest.mark.django_db
def test_a_run_summary_stores_the_bulk_action_only_when_given(mock_site_context):
    organisation = OrganisationFactory()

    with_action = _summary(organisation, bulk_action="learner.deactivated")
    without = _summary(organisation)

    assert (with_action.details["bulk_action"], set(without.details)) == (
        "learner.deactivated",
        {"counts", "rows", "truncated"},
    )


@pytest.mark.django_db
def test_a_run_summary_keeps_only_the_three_counts(mock_site_context):
    entry = _summary(
        OrganisationFactory(),
        counts={"changed": 1, "skipped": 2, "failed": 3, "raw_cell": 4},
    )

    assert entry.details["counts"] == {"changed": 1, "skipped": 2, "failed": 3}


@pytest.mark.django_db
def test_a_run_summary_with_a_non_summary_action_raises(mock_site_context):
    with pytest.raises(ValueError, match="cohort\\.created"):
        _summary(OrganisationFactory(), action="cohort.created")

    assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
def test_a_run_summary_without_an_organisation_targets_the_site(mock_site_context):
    site = Site.objects.get_current()

    entry = _summary(None, site=site)

    assert (
        entry.organisation,
        entry.site,
        entry.target_object_id,
        entry.target_label,
        entry.subjects,
    ) == (None, site, str(site.pk), site.name, [subject_key(site)])


@pytest.mark.django_db
def test_a_run_summary_without_an_organisation_or_site_raises(mock_site_context):
    with pytest.raises(ValueError, match="site"):
        _summary(None)

    assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
def test_run_summaries_write_one_summary_per_organisation_and_one_for_the_site(
    mock_site_context,
):
    site = Site.objects.get_current()
    first, second = OrganisationFactory(), OrganisationFactory()
    summaries = RunSummaries(site)
    for organisation in (first, first, second, None):
        summaries.count("record.deleted", organisation)

    summaries.write(actor=None)

    entries = AuditLogEntry.unscoped.filter(action="bulk_action.completed")
    assert {
        (entry.organisation, entry.details["counts"]["changed"], entry.run_id)
        for entry in entries
    } == {
        (first, 2, summaries.run_id),
        (second, 1, summaries.run_id),
        (None, 1, summaries.run_id),
    }


@pytest.mark.django_db
def test_run_summaries_with_nothing_counted_write_nothing(mock_site_context):
    RunSummaries(Site.objects.get_current()).write(actor=None)

    assert AuditLogEntry.unscoped.count() == 0


@pytest.mark.django_db
def test_acting_user_is_the_signed_in_user(mock_site_context: Site) -> None:
    user = UserFactory()
    request = RequestFactory().get("/")
    request.user = user

    assert acting_user(request) == user


def test_acting_user_refuses_an_anonymous_request() -> None:
    request = RequestFactory().get("/")
    request.user = AnonymousUser()

    with pytest.raises(PermissionDenied):
        acting_user(request)


@pytest.mark.django_db
def test_subject_keys_for_returns_the_keys_of_the_given_models_in_stored_order(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    first, second = UserFactory(), UserFactory()
    subjects = [
        subject_key(organisation),
        subject_key(second),
        subject_key(organisation),
        subject_key(first),
    ]

    found = subject_keys_for(subjects, [User])

    assert found == [(User, str(second.pk)), (User, str(first.pk))]


@pytest.mark.django_db
def test_subject_keys_for_skips_the_first_key_even_when_it_names_a_given_model(
    mock_site_context: Site,
) -> None:
    user, other = UserFactory(), UserFactory()

    found = subject_keys_for([subject_key(user), subject_key(other)], [User])

    assert found == [(User, str(other.pk))]


@pytest.mark.django_db
def test_subject_keys_for_ignores_keys_for_other_models(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory()

    found = subject_keys_for([subject_key(user), subject_key(organisation)], [User])

    assert found == []


@pytest.mark.django_db
def test_subject_keys_for_an_entry_with_only_its_target_key_is_empty(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()

    found = subject_keys_for([subject_key(organisation)], [User, Organisation])

    assert found == []
