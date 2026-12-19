"""The direct-messaging seeder deletes data: only what belongs to its personas.

qa_helpers is otherwise untested developer tooling. This seeder is the
exception because it deletes a User row to leave a "Deleted user"
conversation behind, and strips the personas' role grants, member rows and
unplanned conversations; a wrong lookup would delete someone else's.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

import djclick as click
import pytest
from guardian.models import UserObjectPermission
from guardian.shortcuts import assign_perm

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.models import Conversation, ConversationParticipant, Message
from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.learner_management.factories import CohortFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    StaffMember,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_direct_messaging_scenario import (
    DELETED_EMAIL,
    PERSONAS,
    _client_key,
    _deleted_partner_conversation,
    _prune_conversations,
    _strip_roles,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.role_based_permissions.factories import ObjectRoleAssignmentFactory
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.tests.factories import SiteFactory

EDU_EMAIL = "elena.rossi@yourbrand.test"

pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]

NOW = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)


@pytest.mark.django_db
def test_the_deleted_partner_is_the_only_user_removed(mock_site_context) -> None:
    edu = cast(User, UserFactory(email=EDU_EMAIL))
    bystander = UserFactory(email="bystander@yourbrand.test")

    conversation = _deleted_partner_conversation(
        mock_site_context, {EDU_EMAIL: edu}, NOW
    )

    assert not User._base_manager.filter(email=DELETED_EMAIL).exists()
    assert User._base_manager.filter(pk__in=[edu.pk, bystander.pk]).count() == 2
    assert list(
        ConversationParticipant._base_manager.filter(
            conversation=conversation
        ).values_list("user_id", flat=True)
    ) == [edu.pk]
    assert sorted(
        Message._base_manager.filter(conversation=conversation).values_list(
            "sender_id", flat=True
        ),
        key=str,
    ) == sorted([None, edu.pk], key=str)


@pytest.mark.django_db
def test_a_rerun_reuses_the_conversation_and_deletes_nothing(
    mock_site_context,
) -> None:
    edu = cast(User, UserFactory(email=EDU_EMAIL))
    first = _deleted_partner_conversation(mock_site_context, {EDU_EMAIL: edu}, NOW)
    users_before = User._base_manager.count()

    second = _deleted_partner_conversation(mock_site_context, {EDU_EMAIL: edu}, NOW)

    assert second.pk == first.pk
    assert Conversation._base_manager.count() == 1
    assert User._base_manager.count() == users_before
    assert second.last_message_at == NOW.replace(day=8)


@pytest.mark.django_db
def test_an_earlier_seeds_conversation_under_the_same_key_is_not_reused(
    mock_site_context,
) -> None:
    old_educator = UserFactory(email="old.educator@yourbrand.test")
    MessageFactory(
        conversation=ConversationFactory(between=(old_educator, UserFactory())),
        client_key=_client_key("edu-deleted", 0),
    )
    edu = cast(User, UserFactory(email=EDU_EMAIL))

    conversation = _deleted_partner_conversation(
        mock_site_context, {EDU_EMAIL: edu}, NOW
    )

    assert list(
        ConversationParticipant._base_manager.filter(
            conversation=conversation
        ).values_list("user_id", flat=True)
    ) == [edu.pk]


@pytest.mark.django_db
def test_strip_roles_leaves_other_users_grants(mock_site_context) -> None:
    persona = cast(User, UserFactory(site=mock_site_context))
    bystander = cast(User, UserFactory(site=mock_site_context))
    cohort = CohortFactory()
    for user in (persona, bystander):
        # The role factory also writes the StaffMember gate row.
        ObjectRoleAssignmentFactory(user=user, target_object=cohort)

    _strip_roles(mock_site_context, [persona])

    assert list(
        ObjectRoleAssignment._base_manager.values_list("user_id", flat=True)
    ) == [bystander.pk]
    assert list(StaffMember._base_manager.values_list("user_id", flat=True)) == [
        bystander.pk
    ]


@pytest.mark.django_db
def test_strip_roles_keeps_the_grants_the_seed_is_about_to_make(
    mock_site_context,
) -> None:
    persona = cast(User, UserFactory(site=mock_site_context))
    cohort = cast(Cohort, CohortFactory())
    other_cohort = CohortFactory()
    kept = cast(
        ObjectRoleAssignment,
        ObjectRoleAssignmentFactory(user=persona, target_object=cohort),
    )
    ObjectRoleAssignmentFactory(user=persona, target_object=other_cohort)

    _strip_roles(mock_site_context, [persona], keep=[(persona, cohort, kept.role)])

    assert list(ObjectRoleAssignment._base_manager.values_list("pk", flat=True)) == [
        kept.pk
    ]


@pytest.mark.django_db
def test_a_rerun_writes_no_audit_entries(mock_site_context) -> None:
    _site_named("DemoDev")
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_direct_messaging_scenario")
        entries = AuditLogEntry._base_manager.count()

        call_command("qa_create_direct_messaging_scenario")

    assert AuditLogEntry._base_manager.count() == entries


@pytest.mark.django_db
def test_strip_roles_takes_the_personas_guardian_rows(mock_site_context) -> None:
    # Bulk-deleting role assignments leaves their synced guardian rows behind,
    # still granting view_cohort.
    persona = cast(User, UserFactory(site=mock_site_context))
    bystander = cast(User, UserFactory(site=mock_site_context))
    cohort = CohortFactory()
    for user in (persona, bystander):
        assign_perm("view_cohort", user, cohort)

    _strip_roles(mock_site_context, [persona])

    assert list(UserObjectPermission.objects.values_list("user_id", flat=True)) == [
        bystander.pk
    ]


@pytest.mark.django_db
def test_prune_keeps_planned_and_unrelated_conversations(mock_site_context) -> None:
    persona, other, bystander = (
        cast(User, UserFactory(site=mock_site_context)) for _ in range(3)
    )
    planned = cast(Conversation, ConversationFactory(between=(persona, other)))
    stray = cast(Conversation, ConversationFactory(between=(persona, bystander)))
    unrelated = cast(Conversation, ConversationFactory(between=(other, bystander)))

    _prune_conversations([persona], [planned])

    remaining = set(Conversation._base_manager.values_list("pk", flat=True))
    assert remaining == {planned.pk, unrelated.pk}
    assert stray.pk not in remaining


def _site_named(name: str) -> None:
    SiteFactory(name=name)


def _seeded_persona_sites() -> list[str]:
    return [
        user.site.name
        for user in User._base_manager.filter(email=EDU_EMAIL).select_related("site")
    ]


@pytest.mark.django_db
def test_forced_site_is_seeded_when_no_site_name_is_given(mock_site_context) -> None:
    _site_named("Pinned")
    with override_settings(FORCE_SITE_NAME="Pinned"):
        call_command("qa_create_direct_messaging_scenario")
    assert _seeded_persona_sites() == ["Pinned"]


@pytest.mark.django_db
def test_demodev_is_seeded_when_no_site_is_forced(mock_site_context) -> None:
    _site_named("DemoDev")
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_direct_messaging_scenario")
    assert _seeded_persona_sites() == ["DemoDev"]


@pytest.mark.django_db
def test_explicit_site_name_wins_over_the_forced_site(mock_site_context) -> None:
    SiteFactory(name="Pinned")
    _site_named("Chosen")
    with override_settings(FORCE_SITE_NAME="Pinned"):
        call_command("qa_create_direct_messaging_scenario", "--site-name", "Chosen")
    assert _seeded_persona_sites() == ["Chosen"]


@pytest.mark.django_db
def test_forced_site_that_does_not_exist_is_reported(mock_site_context) -> None:
    with (
        override_settings(FORCE_SITE_NAME="Missing"),
        pytest.raises(click.ClickException, match="Site 'Missing' not found"),
    ):
        call_command("qa_create_direct_messaging_scenario")


@pytest.fixture
def seeded_site(mock_site_context):
    _site_named("DemoDev")
    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_direct_messaging_scenario")
        call_command("qa_create_direct_messaging_scenario")
    return Site.objects.get(name="DemoDev")


@pytest.mark.django_db
def test_a_double_run_makes_one_row_per_person_and_cohort(seeded_site) -> None:
    assert User._base_manager.filter(email__in=PERSONAS).count() == len(PERSONAS)
    assert (
        Cohort._base_manager.filter(
            name__in=["Spring Intake", "Evening Class", "Depot Drivers"]
        ).count()
        == 3
    )
    assert Conversation._base_manager.filter(site=seeded_site).count() == 7


@pytest.mark.django_db
def test_the_data_is_in_your_brand_and_northwind_logistics(seeded_site) -> None:
    organisations = {
        cohort.name: cohort.organisation.name
        for cohort in Cohort._base_manager.select_related("organisation").all()
    }
    assert organisations == {
        "Spring Intake": "Your Brand",
        "Evening Class": "Your Brand",
        "Depot Drivers": "Northwind Logistics",
    }


@pytest.mark.django_db
def test_the_persona_map_people_are_created_as_named(seeded_site) -> None:
    elena = User._base_manager.get(email=EDU_EMAIL)
    assert (elena.first_name, elena.last_name) == ("Elena", "Rossi")
    lerato = User._base_manager.get(email="lerato.molefe@yourbrand.test")
    assert (lerato.first_name, lerato.last_name) == ("Lerato", "Molefe")
    oliver = User._base_manager.get(email="oliver.grant@yourbrand.test")
    assert (oliver.first_name, oliver.last_name) == ("Oliver", "Grant")


@pytest.mark.django_db
def test_nothing_the_seed_created_reads_as_test_data(seeded_site) -> None:
    users = User._base_manager.filter(email__in=PERSONAS)
    cohorts = Cohort._base_manager.filter(
        name__in=["Spring Intake", "Evening Class", "Depot Drivers"]
    )
    organisations = Organisation._base_manager.filter(
        name__in=["Your Brand", "Northwind Logistics"]
    )
    assert identities_that_read_as_test_data(users, cohorts, organisations) == []


@pytest.mark.django_db
def test_spring_intake_is_registered_for_the_seeded_induction_course(
    seeded_site,
) -> None:
    registration = CohortCourseRegistration._base_manager.get(
        cohort__name="Spring Intake"
    )
    assert registration.course.slug == "warehouse-induction"


@pytest.mark.django_db
def test_a_second_run_adds_no_courses_course_parts_or_collection_items(
    seeded_site,
) -> None:
    counts = (
        Course._base_manager.count(),
        CoursePart._base_manager.count(),
        ContentCollectionItem._base_manager.count(),
    )

    with override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_direct_messaging_scenario")

    assert counts == (
        Course._base_manager.count(),
        CoursePart._base_manager.count(),
        ContentCollectionItem._base_manager.count(),
    )
    assert Course._base_manager.filter(slug="warehouse-induction").count() == 1
