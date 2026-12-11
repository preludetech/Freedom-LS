"""Saving an organisation's messaging flags."""

from __future__ import annotations

from typing import cast

import pytest

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.messaging_policy.editing import save_messaging_settings
from freedom_ls.messaging_policy.factories import (
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.inherited import inherited_values
from freedom_ls.messaging_policy.models import (
    FLAG_NAMES,
    CohortMessagingConfig,
    LearnerMessagingConfig,
    OrganisationMessagingConfig,
)
from freedom_ls.organisations.factories import OrganisationFactory

ALL_INHERIT = dict.fromkeys(FLAG_NAMES, "inherit")


def _entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="messaging_config.changed"))


@pytest.fixture
def actor(mock_site_context: Site) -> User:
    return cast(User, UserFactory(superuser=True))


@pytest.mark.django_db
def test_overriding_a_flag_creates_the_row_on_the_owners_site(actor: User) -> None:
    organisation = OrganisationFactory()

    save_messaging_settings(
        organisation, {**ALL_INHERIT, "learner_to_educator": "closed"}, actor
    )

    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert row.learner_to_educator == "closed"
    assert row.learner_to_cohort_peer == "inherit"
    assert row.site_id == organisation.site_id


@pytest.mark.django_db
def test_use_default_stores_inherit_and_keeps_the_row(actor: User) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_educator="open"
    )

    save_messaging_settings(organisation, ALL_INHERIT, actor)

    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert row.learner_to_educator == "inherit"


@pytest.mark.django_db
def test_a_later_site_change_reaches_an_owner_set_to_use_default(
    actor: User,
) -> None:
    organisation = OrganisationFactory()
    save_messaging_settings(
        organisation, {**ALL_INHERIT, "learner_to_cohort_peer": "open"}, actor
    )
    save_messaging_settings(organisation, ALL_INHERIT, actor)
    SiteMessagingConfigFactory(learner_to_cohort_peer="open")

    (inherited,) = inherited_values(organisation, "learner_to_cohort_peer")

    assert (inherited.value, inherited.source) == ("open", "site")


@pytest.mark.django_db
def test_a_save_that_changes_nothing_writes_no_row_and_no_entry(actor: User) -> None:
    organisation = OrganisationFactory()

    save_messaging_settings(organisation, ALL_INHERIT, actor)

    assert not OrganisationMessagingConfig.objects.filter(
        organisation=organisation
    ).exists()
    assert _entries() == []


@pytest.mark.django_db
def test_an_unchanged_save_against_an_existing_row_writes_no_entry(actor: User) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_educator="open"
    )

    save_messaging_settings(
        organisation, {**ALL_INHERIT, "learner_to_educator": "open"}, actor
    )

    assert _entries() == []


@pytest.mark.django_db
def test_several_changed_flags_are_one_write_and_one_entry(actor: User) -> None:
    organisation = OrganisationFactory()

    save_messaging_settings(
        organisation,
        {
            "learner_to_educator": "open",
            "learner_to_cohort_peer": "closed",
            "learner_to_course_peer": "inherit",
        },
        actor,
    )

    (entry,) = _entries()
    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert (row.learner_to_educator, row.learner_to_cohort_peer) == ("open", "closed")
    assert [item["flag"] for item in cast(dict, entry.details)["flags"]] == [
        "learner_to_educator",
        "learner_to_cohort_peer",
    ]


@pytest.mark.django_db
def test_the_entry_records_its_code_and_details_and_names_no_subject_but_its_target(
    actor: User,
) -> None:
    organisation = OrganisationFactory()

    save_messaging_settings(
        organisation, {**ALL_INHERIT, "learner_to_educator": "open"}, actor
    )

    (entry,) = _entries()
    assert entry.organisation == organisation
    assert entry.target_label == f"Messaging settings of {organisation.name}"
    assert entry.details == {
        "owner": "organisation",
        "flags": [
            {
                "flag": "learner_to_educator",
                "label": "Learners can message their educators",
                "old": "inherit",
                "new": "open",
            }
        ],
    }
    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert entry.subjects == [subject_key(row)]


@pytest.mark.django_db
def test_a_cohort_change_names_the_cohort_as_a_subject_of_its_entry(
    actor: User,
) -> None:
    cohort = CohortFactory()

    save_messaging_settings(
        cohort, {**ALL_INHERIT, "learner_to_course_peer": "closed"}, actor
    )

    (entry,) = _entries()
    row = CohortMessagingConfig.objects.get(cohort=cohort)
    assert entry.details["owner"] == "cohort"
    assert entry.organisation == cohort.organisation
    assert entry.target_label == f"Messaging settings of {cohort.name}"
    assert entry.subjects == [subject_key(row), subject_key(cohort)]


@pytest.mark.django_db
def test_a_learner_change_names_the_learner_as_a_subject_of_its_entry(
    actor: User,
) -> None:
    learner = LearnerFactory()

    save_messaging_settings(
        learner, {**ALL_INHERIT, "learner_to_educator": "closed"}, actor
    )

    (entry,) = _entries()
    row = LearnerMessagingConfig.objects.get(learner=learner)
    assert entry.details["owner"] == "learner"
    assert entry.organisation == learner.organisation
    assert entry.target_label == f"Messaging settings of {learner.user.display_name}"
    assert entry.subjects == [subject_key(row), subject_key(learner)]


@pytest.mark.django_db
def test_a_cohort_registration_change_names_the_cohort_as_a_subject(
    actor: User,
) -> None:
    registration = CohortCourseRegistrationFactory(course__title="Algebra")

    save_messaging_settings(registration, {"learner_to_course_peer": "open"}, actor)

    (entry,) = _entries()
    assert entry.details["owner"] == "registration"
    assert entry.organisation == registration.cohort.organisation
    assert entry.subjects[-1] == subject_key(registration.cohort)
    assert "Algebra" in entry.target_label


@pytest.mark.django_db
def test_a_learner_registration_change_names_the_learner_as_a_subject(
    actor: User,
) -> None:
    registration = LearnerCourseRegistrationFactory()

    save_messaging_settings(registration, {"learner_to_course_peer": "closed"}, actor)

    (entry,) = _entries()
    assert entry.organisation == registration.learner.organisation
    assert entry.subjects[-1] == subject_key(registration.learner)
