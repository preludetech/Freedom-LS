"""The people an audit log entry names and the words of its Target."""

from __future__ import annotations

from typing import cast

import pytest
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.factories import AuditLogEntryFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.types import PersonSubject
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.educator_interface.panels.audit_log.targets import (
    DELETED_PERSON_NAMES,
    attach_person_subjects,
    link_person_subjects,
    target_parts,
)
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.organisations.factories import OrganisationFactory


def _entry(**fields: object) -> AuditLogEntry:
    return cast(AuditLogEntry, AuditLogEntryFactory(**fields))


def _malformed_key(model: type[Learner] | type[User], pk: str) -> str:
    return f"{model._meta.app_label}.{model._meta.model_name}:{pk}"


pytestmark = pytest.mark.usefixtures("_site_context")


@pytest.mark.django_db
def test_a_learner_subject_is_named_by_the_learners_display_name() -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation, user__first_name="Ada", user__last_name="Able"
    )
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), subject_key(learner)],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="Ada Able", user_pk=learner.user_id)
    ]


@pytest.mark.django_db
def test_a_person_target_has_no_person_subjects() -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    entry = _entry(
        target=learner,
        organisation=organisation,
        subjects=[subject_key(learner), subject_key(learner)],
    )
    entry.target_is_person = True

    attach_person_subjects([entry])

    assert entry.person_subjects == []


@pytest.mark.django_db
def test_an_entry_with_only_its_target_key_has_no_person_subjects(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    organisation = OrganisationFactory()
    entry = _entry(target=organisation)
    entry.target_is_person = False

    with django_assert_num_queries(0):
        attach_person_subjects([entry])

    assert entry.person_subjects == []


@pytest.mark.django_db
def test_target_parts_of_a_non_person_target_carries_the_people_and_counts_the_rest() -> (
    None
):
    organisation = OrganisationFactory()
    entry = _entry(target=organisation, target_label="Quiz")
    entry.target_is_person = False
    entry.person_subjects = [
        PersonSubject(name="Ada Able", user_pk=1),
        PersonSubject(name="Bo Baker", user_pk=2),
    ]

    parts = target_parts(entry)

    assert (parts.label, parts.connector, len(parts.people), parts.more) == (
        "Quiz",
        "for",
        2,
        1,
    )


@pytest.mark.django_db
def test_target_parts_of_a_person_target_names_no_one_besides_it() -> None:
    organisation = OrganisationFactory()
    entry = _entry(target=organisation, target_label="Ada Able")
    entry.target_is_person = True
    entry.person_subjects = [PersonSubject(name="Ada Able", user_pk=1)]

    parts = target_parts(entry)

    assert (parts.people, parts.more) == ([], 0)


@pytest.mark.django_db
def test_a_learner_subject_with_no_row_is_a_deleted_learner_with_no_user() -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), subject_key(learner)],
    )
    entry.target_is_person = False
    learner.delete()

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="a deleted learner", user_pk=None)
    ]


@pytest.mark.django_db
def test_a_learner_subject_key_with_a_malformed_pk_is_a_deleted_learner() -> None:
    organisation = OrganisationFactory()
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), _malformed_key(Learner, "None")],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="a deleted learner", user_pk=None)
    ]


@pytest.mark.django_db
def test_a_user_subject_key_with_a_malformed_pk_is_a_deleted_person() -> None:
    organisation = OrganisationFactory()
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), _malformed_key(User, "not-a-number")],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="a deleted person", user_pk=None)
    ]


@pytest.mark.django_db
def test_a_malformed_subject_key_leaves_the_real_subjects_beside_it_in_order() -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(
        organisation=organisation,
        user=UserFactory(first_name="Ada", last_name="Able"),
    )
    entry = _entry(
        target=organisation,
        subjects=[
            subject_key(organisation),
            _malformed_key(Learner, "None"),
            subject_key(learner),
        ],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="a deleted learner", user_pk=None),
        PersonSubject(name="Ada Able", user_pk=learner.user_id),
    ]


@pytest.mark.django_db
def test_a_user_subject_is_named_by_the_users_display_name() -> None:
    organisation = OrganisationFactory()
    user = UserFactory(first_name="Ada", last_name="Able")
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), subject_key(user)],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert entry.person_subjects == [PersonSubject(name="Ada Able", user_pk=user.pk)]


@pytest.mark.django_db
def test_a_user_subject_with_no_row_is_a_deleted_person_with_no_user() -> None:
    organisation = OrganisationFactory()
    user = UserFactory()
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), subject_key(user)],
    )
    entry.target_is_person = False
    user.delete()

    attach_person_subjects([entry])

    assert entry.person_subjects == [
        PersonSubject(name="a deleted person", user_pk=None)
    ]


@pytest.mark.django_db
def test_learner_and_user_subjects_keep_the_order_they_were_stored_in() -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    user = UserFactory()
    entry = _entry(
        target=organisation,
        subjects=[subject_key(organisation), subject_key(user), subject_key(learner)],
    )
    entry.target_is_person = False

    attach_person_subjects([entry])

    assert [subject.user_pk for subject in entry.person_subjects] == [
        user.pk,
        learner.user_id,
    ]


@pytest.mark.django_db
def test_the_deleted_words_are_kept_per_person_model() -> None:
    assert {
        Learner: "a deleted learner",
        User: "a deleted person",
    } == DELETED_PERSON_NAMES


@pytest.mark.django_db
def test_an_entry_with_no_organisation_never_links_its_person_subject(
    mock_site_context: Site,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    viewer = UserFactory(superuser=True)
    linked = _entry(
        target=organisation,
        organisation=organisation,
        subjects=[subject_key(organisation), subject_key(learner)],
    )
    unscoped = _entry(
        target=organisation,
        organisation=None,
        subjects=[subject_key(organisation), subject_key(learner)],
    )
    entries = [linked, unscoped]
    for entry in entries:
        entry.target_is_person = False
    attach_person_subjects(entries)

    link_person_subjects(entries, viewer, organisation)

    assert [
        [subject.url for subject in entry.person_subjects] for entry in entries
    ] == [[interface_path(organisation, f"learners/{learner.pk}")], [None]]
