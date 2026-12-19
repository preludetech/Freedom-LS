"""Seed the browser-QA data set for direct messaging.

Organisations, cohorts and personas: Your Brand (Spring Intake with
l1/l2/l3 registered for the seeded Warehouse Induction course, Evening Class with b1, and
gus.herrera@yourbrand.test whose Your Brand Learner row is inactive and who is no longer in Spring
Intake), Northwind Logistics (Depot Drivers with s1), and the educator accounts edu, edu2, viewer,
south.admin and org.admin. Every persona's password is its own email address,
with a verified primary EmailAddress.

The seed clears every role assignment and StaffMember row the personas
hold, then grants: edu cohort_admin on Spring Intake, edu2 cohort_admin on Evening Class,
viewer cohort_viewer on Spring Intake, south.admin organisation_admin on
Northwind Logistics and org.admin organisation_admin on Your Brand. It also deletes the
personas' notifications, and resets the seeded site / Your Brand / Northwind Logistics
messaging configuration to the defaults.

Conversations (times relative to the run), written directly by factories:
  edu  <-> l1    35 messages alternating, 3 days ago .. 10 min ago (newest
                 from l1); unread for edu, read for l1
  edu  <-> l2    2 messages from edu yesterday; l2 never opened it
  edu  <-> gone  2 messages last week; read for both
  edu  <-> edu2  1 message from edu2 an hour ago; read for both
  edu  <-> (deleted user)  2 messages, then the other account deleted
  south.admin <-> s1  1 message from south.admin
  viewer <-> l1  1 message from viewer; unread for l1
Any other conversation a persona takes part in is deleted.

Messages raise no notifications, so the seed writes none.

Idempotent: users, organisations, cohorts, conversations and messages are
reused (messages are keyed by a deterministic client_key); message times and
read markers are re-aimed at "now" on every run.

Usage:
    uv run python manage.py qa_create_direct_messaging_scenario
    uv run python manage.py qa_create_direct_messaging_scenario --site-name DemoDev

With no --site-name the site is FORCE_SITE_NAME, else DemoDev.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress
from guardian.models import UserObjectPermission

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db.models import Q, QuerySet
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import (
    ConversationFactory,
    MessageFactory,
)
from freedom_ls.comms.messaging import inbox_for, pair_key_for
from freedom_ls.comms.models import (
    Conversation,
    ConversationParticipant,
    Message,
    Notification,
)
from freedom_ls.dev_tools.demo_organisations import ensure_northwind_logistics
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import (
    Cohort,
    CohortMembership,
    Learner,
    StaffMember,
)
from freedom_ls.messaging_policy.models import (
    CohortCourseRegistrationMessagingConfig,
    CohortMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    LearnerMessagingConfig,
    OrganisationMessagingConfig,
    SiteMessagingConfig,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
    _ensure_cohort_registration,
    _ensure_member,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.seeded_courses import ensure_warehouse_induction_course
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.models import (
    ObjectRoleAssignment,
    SiteRoleAssignment,
    SystemRoleAssignment,
)
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.site_aware_models.models import SiteAwareModelBase

DELETED_EMAIL = "dana.pillay@yourbrand.test"
ORG_ADMIN_EMAIL = "oliver.grant@yourbrand.test"
KEY_NAMESPACE = uuid.UUID("6f1b8a52-3c1e-4d55-9a0e-0d6c1f4e2b11")

PERSONAS: dict[str, tuple[str, str]] = {
    "lerato.molefe@yourbrand.test": ("Lerato", "Molefe"),
    "luis.ferreira@yourbrand.test": ("Luis", "Ferreira"),
    "lara.petersen@yourbrand.test": ("Lara", "Petersen"),
    "bea.nkosi@yourbrand.test": ("Bea", "Nkosi"),
    "sam.dube@yourbrand.test": ("Sam", "Dube"),
    "gus.herrera@yourbrand.test": ("Gus", "Herrera"),
    "elena.rossi@yourbrand.test": ("Elena", "Rossi"),
    "eli.thompson@yourbrand.test": ("Eli", "Thompson"),
    "victor.ahmed@yourbrand.test": ("Victor", "Ahmed"),
    "sidra.patel@yourbrand.test": ("Sidra", "Patel"),
    ORG_ADMIN_EMAIL: ("Oliver", "Grant"),
}


@dataclass(frozen=True)
class _Msg:
    sender: str  # persona email
    ago: timedelta
    body: str


def _ensure_user(site: Site, email: str, first_name: str, last_name: str) -> User:
    user: User | None = User._base_manager.filter(site=site, email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                site=site, email=email, first_name=first_name, last_name=last_name
            ),
        )
    else:
        user.first_name = first_name
        user.last_name = last_name
        user.is_active = True
        user.set_password(email)
        user.save(update_fields=["first_name", "last_name", "is_active", "password"])
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def _client_key(conversation_key: str, index: int) -> uuid.UUID:
    return uuid.uuid5(KEY_NAMESPACE, f"{conversation_key}:{index}")


def _write_messages(
    site: Site,
    conversation: Conversation,
    conversation_key: str,
    messages: list[_Msg],
    users: dict[str, User],
    now: datetime,
) -> list[datetime]:
    """Create (or re-time) each message; return their created_at values."""
    times: list[datetime] = []
    for index, spec in enumerate(messages):
        key = _client_key(conversation_key, index)
        sender = users[spec.sender]
        message: Message | None = Message._base_manager.filter(
            conversation=conversation, client_key=key
        ).first()
        if message is None:
            message = cast(
                Message,
                MessageFactory(
                    site=site,
                    conversation=conversation,
                    sender=sender,
                    body=spec.body,
                    client_key=key,
                ),
            )
        created_at = now - spec.ago
        Message._base_manager.filter(pk=message.pk).update(
            created_at=created_at, body=spec.body, sender=sender
        )
        times.append(created_at)
    planned = [_client_key(conversation_key, i) for i in range(len(messages))]
    Message._base_manager.filter(conversation=conversation).exclude(
        client_key__in=planned
    ).delete()
    Conversation._base_manager.filter(pk=conversation.pk).update(
        last_message_at=max(times)
    )
    return times


def _set_read(conversation: Conversation, user: User, at: datetime | None) -> None:
    ConversationParticipant._base_manager.filter(
        conversation=conversation, user=user
    ).update(last_read_at=at)


def _ensure_conversation(site: Site, user_a: User, user_b: User) -> Conversation:
    existing: Conversation | None = Conversation._base_manager.filter(
        site=site, pair_key=pair_key_for(user_a, user_b)
    ).first()
    if existing is not None:
        return existing
    return cast(Conversation, ConversationFactory(site=site, between=(user_a, user_b)))


def _pair(
    site: Site,
    users: dict[str, User],
    key: str,
    a: str,
    b: str,
    messages: list[_Msg],
    read: dict[str, int | None],
    now: datetime,
) -> Conversation:
    """``read`` maps a persona email to the index of the last message it has
    read (None for never opened)."""
    conversation = _ensure_conversation(site, users[a], users[b])
    times = _write_messages(site, conversation, key, messages, users, now)
    for email, index in read.items():
        _set_read(conversation, users[email], None if index is None else times[index])
    conversation.refresh_from_db()
    return conversation


def _deleted_partner_conversation(
    site: Site, users: dict[str, User], now: datetime
) -> Conversation:
    key = "edu-deleted"
    edu = users["elena.rossi@yourbrand.test"]
    first = Message._base_manager.filter(
        site=site,
        client_key=_client_key(key, 0),
        conversation__participants__user=edu,
    ).first()
    if first is not None:
        conversation = cast(Conversation, first.conversation)
    else:
        partner = _ensure_user(site, DELETED_EMAIL, "Dana", "Pillay")
        users[DELETED_EMAIL] = partner
        conversation = _ensure_conversation(site, edu, partner)
        _write_messages(
            site,
            conversation,
            key,
            [
                _Msg(DELETED_EMAIL, timedelta(days=4, hours=2), "Hi Elena, quick one."),
                _Msg(
                    "elena.rossi@yourbrand.test", timedelta(days=4), "Sure, go ahead."
                ),
            ],
            users,
            now,
        )
        click.echo(f"Deleting user pk={partner.pk} {partner.email}")
        click.echo(f"  cascade: {partner.delete()}")
        del users[DELETED_EMAIL]
    times = [
        now - timedelta(days=4, hours=2),
        now - timedelta(days=4),
    ]
    for index, at in enumerate(times):
        Message._base_manager.filter(
            conversation=conversation, client_key=_client_key(key, index)
        ).update(created_at=at)
    Conversation._base_manager.filter(pk=conversation.pk).update(
        last_message_at=times[-1]
    )
    _set_read(conversation, edu, times[-1])
    conversation.refresh_from_db()
    return conversation


# Alternating, Lerato first: even indices are the learner's, odd the educator's.
_EDU_L1_BODIES: tuple[str, ...] = (
    "Hi Elena, I have started the induction course. Is there a set order for the parts?",
    "Hi Lerato, yes. Work through them top to bottom; each part builds on the last.",
    "Thanks. How long should the first part take me?",
    "About forty minutes, with the short quiz at the end.",
    "I finished it this morning. The quiz asked about pallet labels, which I had not read yet.",
    "Those are in the second topic. Read it again and retake the quiz when you are ready.",
    "Done, and I passed this time. Can I move on to manual handling?",
    "Well done. Yes, manual handling is next.",
    "The lifting video would not play on my phone. Is there another way to watch it?",
    "Try it on the depot computer. I will ask for a transcript to be added.",
    "It played on the depot computer. Do I need to practise the lifts before the quiz?",
    "No, the quiz covers the theory only. We practise the lifts in Thursday's session.",
    "Good to know. What should I bring on Thursday?",
    "Safety boots and your hi-vis jacket. Gloves are provided.",
    "I do not have boots yet. Who do I ask?",
    "Ask at the stores desk. They issue boots to new starters.",
    "Collected them, thank you. The delivery schedule course has appeared on my dashboard too.",
    "That one is for next week. Finish the induction first.",
    "Will do. In the receiving part, what counts as a short delivery?",
    "Any delivery with fewer items than the delivery note lists. You record it on the note.",
    "And if the boxes are damaged but the count is right?",
    "Record the damage, take a photo and tell the shift lead before you sign.",
    "That makes sense. Is the shift lead the same person every day?",
    "No, check the rota by the loading bay door each morning.",
    "Found it. I am halfway through the stock count part now.",
    "Good progress. The practice count at the end is worth doing twice.",
    "I got a different total the second time. Is that normal?",
    "It happens. Count each bay on its own and compare the two sheets.",
    "That fixed it. The totals match now.",
    "Great. You have two parts left before the final assessment.",
    "How many attempts do I get at the final assessment?",
    "Two. If you need a third, message me and I will look at it with you.",
    "Thanks. Does it have a time limit?",
    "Thirty minutes. Most people finish in twenty.",
    "I will be ready for it this week. Which day does it open?",
)


def _edu_l1_messages() -> list[_Msg]:
    """35 messages alternating, oldest 3 days ago, newest 10 minutes ago from
    l1. Even indices are l1's, so index 0 and index 34 are both l1's."""
    count = len(_EDU_L1_BODIES)
    oldest = timedelta(days=3)
    newest = timedelta(minutes=10)
    step = (oldest - newest) / (count - 1)
    senders = ("lerato.molefe@yourbrand.test", "elena.rossi@yourbrand.test")
    return [
        _Msg(senders[index % 2], oldest - step * index, body)
        for index, body in enumerate(_EDU_L1_BODIES)
    ]


def _echo_delete(label: str, queryset: QuerySet) -> None:
    rows = list(queryset)
    if not rows:
        return
    click.echo(f"Deleting {len(rows)} {label}:")
    for row in rows:
        click.echo(f"  pk={row.pk} {row}")
    click.echo(f"  cascade: {queryset.delete()}")


def _strip_roles(
    site: Site,
    users: list[User],
    keep: Sequence[tuple[User, SiteAwareModelBase, str]] = (),
) -> None:
    """Remove every grant an earlier run left on the personas, so the grants
    below are the only ones they hold.

    A grant in `keep` stays: assigning it again would add an audit entry, and
    the audit log is append-only. Their users keep their StaffMember rows, which
    the grants need."""
    kept = Q(pk__in=[])
    for user, target, role in keep:
        kept |= Q(
            user=user,
            content_type=ContentType.objects.get_for_model(target),
            object_id=str(target.pk),
            role=role,
        )
    _echo_delete(
        "object role assignment(s)",
        ObjectRoleAssignment._base_manager.filter(user__in=users).exclude(kept),
    )
    _echo_delete(
        "site role assignment(s)",
        SiteRoleAssignment._base_manager.filter(user__in=users),
    )
    _echo_delete(
        "system role assignment(s)",
        SystemRoleAssignment.objects.filter(user__in=users),
    )
    _echo_delete(
        "StaffMember row(s)",
        StaffMember._base_manager.filter(user__in=users).exclude(
            user__in=[user for user, _, _ in keep]
        ),
    )
    # The guardian rows a grant syncs; deleting the assignment rows above in
    # bulk leaves them behind, still granting view_cohort and friends.
    _echo_delete(
        "guardian object permission(s)",
        UserObjectPermission.objects.filter(user__in=users),
    )


def _reset_messaging_config(
    site: Site, organisations: list[Organisation], cohorts: list[Cohort]
) -> None:
    """Back to the defaults: learner-started messaging closed."""
    _echo_delete(
        "organisation messaging config(s)",
        OrganisationMessagingConfig._base_manager.filter(
            organisation__in=organisations
        ),
    )
    _echo_delete(
        "cohort messaging config(s)",
        CohortMessagingConfig._base_manager.filter(
            cohort__organisation__in=organisations
        ),
    )
    _echo_delete(
        "learner messaging config(s)",
        LearnerMessagingConfig._base_manager.filter(
            learner__organisation__in=organisations
        ),
    )
    _echo_delete(
        "learner registration messaging config(s)",
        LearnerCourseRegistrationMessagingConfig._base_manager.filter(
            registration__learner__organisation__in=organisations
        ),
    )
    _echo_delete(
        "cohort registration messaging config(s)",
        CohortCourseRegistrationMessagingConfig._base_manager.filter(
            registration__cohort__in=cohorts
        ),
    )
    _echo_delete(
        "site messaging config(s)",
        SiteMessagingConfig._base_manager.filter(site=site),
    )


def _prune_conversations(users: list[User], keep: list[Conversation]) -> None:
    """Delete every conversation a persona is in that the plan does not name."""
    _echo_delete(
        "stray conversation(s)",
        Conversation._base_manager.filter(participants__user__in=users)
        .exclude(pk__in=[c.pk for c in keep])
        .distinct(),
    )


def _seed(site: Site) -> None:
    course = ensure_warehouse_induction_course(site)
    north = ensure_your_brand_organisation(site)
    south = ensure_northwind_logistics(site)
    cohort_a = _ensure_cohort(site, north, "Spring Intake")
    cohort_b = _ensure_cohort(site, north, "Evening Class")
    cohort_s = _ensure_cohort(site, south, "Depot Drivers")

    users = {
        email: _ensure_user(site, email, first, last)
        for email, (first, last) in PERSONAS.items()
    }
    personas = list(users.values())
    grants = [
        (users["elena.rossi@yourbrand.test"], cohort_a, "cohort_admin"),
        (users["eli.thompson@yourbrand.test"], cohort_b, "cohort_admin"),
        (users["victor.ahmed@yourbrand.test"], cohort_a, "cohort_viewer"),
        (users["sidra.patel@yourbrand.test"], south, "organisation_admin"),
        (users[ORG_ADMIN_EMAIL], north, "organisation_admin"),
    ]
    _strip_roles(site, personas, keep=grants)
    _echo_delete(
        "notification(s)", Notification._base_manager.filter(user__in=personas)
    )
    for user, target, role in grants:
        assign_object_role(user, target, role)

    for email in (
        "lerato.molefe@yourbrand.test",
        "luis.ferreira@yourbrand.test",
        "lara.petersen@yourbrand.test",
    ):
        _ensure_member(site, cohort_a, users[email])
    _ensure_member(site, cohort_b, users["bea.nkosi@yourbrand.test"])
    _ensure_member(site, cohort_s, users["sam.dube@yourbrand.test"])
    _ensure_cohort_registration(site, cohort_a, course)
    Learner._base_manager.filter(user__in=personas).exclude(
        user=users["gus.herrera@yourbrand.test"]
    ).update(is_active=True)
    # gus.herrera was in Spring Intake: no membership now, and the Learner row is inactive.
    gone = users["gus.herrera@yourbrand.test"]
    _echo_delete(
        "gus.herrera cohort membership(s)",
        CohortMembership._base_manager.filter(learner__user=gone),
    )
    if not Learner._base_manager.filter(user=gone, organisation=north).exists():
        LearnerFactory(site=site, user=gone, organisation=north)
    Learner._base_manager.filter(user=gone, organisation=north).update(is_active=False)
    _reset_messaging_config(site, [north, south], [cohort_a, cohort_b, cohort_s])

    now = timezone.now()
    edu, edu2, l1, l2 = (
        "elena.rossi@yourbrand.test",
        "eli.thompson@yourbrand.test",
        "lerato.molefe@yourbrand.test",
        "luis.ferreira@yourbrand.test",
    )
    conversations: dict[str, Conversation] = {
        "edu <-> l1": _pair(
            site, users, "edu-l1", edu, l1, _edu_l1_messages(), {l1: 34, edu: 33}, now
        ),
        "edu <-> l2": _pair(
            site,
            users,
            "edu-l2",
            edu,
            l2,
            [
                _Msg(
                    edu, timedelta(hours=26), "Hi Luis, welcome to the Spring Intake."
                ),
                _Msg(edu, timedelta(hours=25), "Start with the first part."),
            ],
            {edu: 1, l2: None},
            now,
        ),
        "edu <-> gone": _pair(
            site,
            users,
            "edu-gone",
            edu,
            "gus.herrera@yourbrand.test",
            [
                _Msg(edu, timedelta(days=8), "Hi Gus, are you still with us?"),
                _Msg(
                    "gus.herrera@yourbrand.test",
                    timedelta(days=7),
                    "Leaving the programme.",
                ),
            ],
            {edu: 1, "gus.herrera@yourbrand.test": 1},
            now,
        ),
        "edu <-> edu2": _pair(
            site,
            users,
            "edu-edu2",
            edu,
            edu2,
            [_Msg(edu2, timedelta(hours=1), "Elena, can you cover my Friday session?")],
            {edu2: 0, edu: 0},
            now,
        ),
        "edu <-> deleted user": _deleted_partner_conversation(site, users, now),
        "south.admin <-> s1": _pair(
            site,
            users,
            "south-s1",
            "sidra.patel@yourbrand.test",
            "sam.dube@yourbrand.test",
            [_Msg("sidra.patel@yourbrand.test", timedelta(days=2), "Welcome, Sam.")],
            {"sidra.patel@yourbrand.test": 0, "sam.dube@yourbrand.test": None},
            now,
        ),
        "viewer <-> l1": _pair(
            site,
            users,
            "viewer-l1",
            "victor.ahmed@yourbrand.test",
            l1,
            [
                _Msg(
                    "victor.ahmed@yourbrand.test",
                    timedelta(hours=2),
                    "Hi Lerato, I'm Victor.",
                )
            ],
            {"victor.ahmed@yourbrand.test": 0, l1: None},
            now,
        ),
    }
    _prune_conversations(personas, list(conversations.values()))

    click.secho("--- Direct messaging QA data ---", fg="cyan", bold=True)
    click.echo(f"SITE {site.name} pk={site.pk}; COURSE {course.slug} pk={course.pk}")
    for org in (north, south):
        click.echo(f"ORG {org.name} pk={org.pk} slug={org.slug}")
    for cohort in (cohort_a, cohort_b, cohort_s):
        members = sorted(
            CohortMembership._base_manager.filter(cohort=cohort).values_list(
                "learner__user__email", flat=True
            )
        )
        click.echo(
            f"COHORT {cohort.name} pk={cohort.pk} active={cohort.is_active} "
            f"members={members}"
        )
    for email, user in users.items():
        click.echo(f"USER pk={user.pk} {email} ({user.first_name} {user.last_name})")
    for label, conversation in conversations.items():
        click.echo(
            f"CONVERSATION {label}: pk={conversation.pk} "
            f"messages={Message._base_manager.filter(conversation=conversation).count()} "
            f"last_message_at={conversation.last_message_at:%Y-%m-%d %H:%M:%S%z}"
        )
    for email in (edu, l1, l2):
        person = users[email]
        unread = inbox_for(person).filter(Q(is_unread=True)).count()
        click.echo(f"INBOX {email}: rows={inbox_for(person).count()} unread={unread}")


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed organisations, personas and conversations for direct messaging QA."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        raise click.ClickException(f"Site '{site_name}' not found.") from e
    _pin_current_site(site)
    with _site_context(site):
        _seed(site)
