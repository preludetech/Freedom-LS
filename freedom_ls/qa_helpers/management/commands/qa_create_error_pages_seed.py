"""Seed the DemoDev accounts and the message thread a whole-site QA pass needs.

Run after ``create_demo_data --yes`` and ``content_save demo_content DemoDev``,
which build the DemoDev site, its demo content and the ``demodev@email.com``
superuser. This command makes the remaining state login-ready:

* ``demodev@email.com``: active superuser and staff, named, with a verified
  primary EmailAddress and organisation_admin on the site's default
  organisation (the grant the messaging policy needs to reach its learners).
  Its password is reset to its own email address.
* ``qa.learner@email.com``: a plain learner (no staff, no superuser, no role
  grant), named, verified, a Learner of the site's default organisation and a
  member of the site's first demo cohort. Password is its own email address.
* One conversation between the two, with two messages (newest from the
  learner, unread by demodev), so demodev opens it at ``/messages/`` and can
  reply through the composer.

It also checks the application-gated demo course is on the site and prints its
apply path.

Idempotent: users are reused and reset, the conversation is reused and its
messages are keyed by a deterministic client_key and re-timed on each run.

Usage:
    uv run python manage.py qa_create_error_pages_seed
    uv run python manage.py qa_create_error_pages_seed --site-name DemoDev
"""

import uuid
from datetime import timedelta
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.messaging import conversation_between, reply_decision
from freedom_ls.comms.models import Conversation, ConversationParticipant, Message
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Cohort, CohortMembership, Learner
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.role_based_permissions.utils import assign_object_role

ADMIN_EMAIL = "demodev@email.com"
LEARNER_EMAIL = "qa.learner@email.com"
APPLICATION_COURSE_SLUG = "functionality-demo-application-gated-course"
KEY_NAMESPACE = uuid.UUID("0d3f6a7e-2b4c-4e8f-9a11-5c7d2e9b4f60")

# (sender is the admin, minutes ago, body)
THREAD: list[tuple[bool, int, str]] = [
    (True, 90, "Hi Quinn, how are you finding the course so far?"),
    (False, 15, "Going well, thanks. I have a question about the second topic."),
]


def _ensure_user(
    site: Site,
    email: str,
    first_name: str,
    last_name: str,
    *,
    superuser: bool,
) -> User:
    """Create or reset a login-ready user whose password is its own email."""
    user: User | None = User._base_manager.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                site=site,
                email=email,
                first_name=first_name,
                last_name=last_name,
                is_staff=superuser,
                is_superuser=superuser,
            ),
        )
    else:
        user.first_name = first_name
        user.last_name = last_name
        user.is_active = True
        user.is_staff = superuser
        user.is_superuser = superuser
        user.set_password(email)
        user.save(
            update_fields=[
                "first_name",
                "last_name",
                "is_active",
                "is_staff",
                "is_superuser",
                "password",
            ]
        )
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    return user


def _ensure_thread(site: Site, admin: User, learner: User) -> Conversation:
    conversation = conversation_between(admin, learner, site)
    if conversation is None:
        conversation = cast(
            Conversation, ConversationFactory(site=site, between=(admin, learner))
        )
    now = timezone.now()
    keys: list[uuid.UUID] = []
    for index, (from_admin, minutes_ago, body) in enumerate(THREAD):
        key = uuid.uuid5(KEY_NAMESPACE, f"{conversation.pk}:{index}")
        keys.append(key)
        sender = admin if from_admin else learner
        message = Message._base_manager.filter(
            conversation=conversation, client_key=key
        ).first()
        if message is None:
            message = cast(
                Message,
                MessageFactory(
                    site=site,
                    conversation=conversation,
                    sender=sender,
                    body=body,
                    client_key=key,
                ),
            )
        Message._base_manager.filter(pk=message.pk).update(
            created_at=now - timedelta(minutes=minutes_ago), body=body, sender=sender
        )
    Message._base_manager.filter(conversation=conversation).exclude(
        client_key__in=keys
    ).delete()
    newest = now - timedelta(minutes=min(m for _, m, _ in THREAD))
    Conversation._base_manager.filter(pk=conversation.pk).update(last_message_at=newest)
    # The learner has read everything; the admin has not seen the reply yet.
    ConversationParticipant._base_manager.filter(
        conversation=conversation, user=learner
    ).update(last_read_at=newest)
    ConversationParticipant._base_manager.filter(
        conversation=conversation, user=admin
    ).update(last_read_at=now - timedelta(minutes=60))
    return conversation


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed the QA admin, a learner and a message thread between them."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        available = list(Site.objects.values_list("name", flat=True))
        raise click.ClickException(
            f"Site '{site_name}' not found. Run create_demo_data --yes first. "
            f"Available: {available}"
        ) from e

    admin = _ensure_user(site, ADMIN_EMAIL, "Demo", "Admin", superuser=True)
    learner = _ensure_user(site, LEARNER_EMAIL, "Quinn", "Learner", superuser=False)

    organisation = get_default_organisation(site)
    # assign_object_role needs the site pinned and published on the thread
    # local: it loads the site's role config and writes a site-aware row.
    _pin_current_site(site)
    with _site_context(site):
        assign_object_role(admin, organisation, "organisation_admin")
    learner_row = cast(
        Learner,
        LearnerFactory(user=learner, organisation=organisation, site=organisation.site),
    )
    cohort = (
        Cohort._base_manager.filter(site=site, organisation=organisation)
        .order_by("name")
        .first()
    )
    if cohort is not None:
        CohortMembership._base_manager.get_or_create(
            learner=learner_row, cohort=cohort, site=site
        )

    conversation = _ensure_thread(site, admin, learner)
    decision = reply_decision(viewer=admin, conversation=conversation)

    course = (
        Course._base_manager.filter(site=site, slug=APPLICATION_COURSE_SLUG)
        .only("title", "slug")
        .first()
    )

    click.secho(f"--- QA seed on {site.name} ({site.domain}) ---", fg="cyan")
    click.echo(f"Admin   : {admin.email} / password {admin.email}")
    click.echo(f"Learner : {learner.email} / password {learner.email}")
    click.echo(f"Org     : {organisation.name} (demodev is organisation_admin)")
    click.echo(f"Cohort  : {cohort.name if cohort else '(none)'}")
    click.echo(f"Thread  : /messages/{conversation.pk}/")
    click.echo(f"Admin can reply: {decision}")
    if course is None:
        click.secho(
            f"Course '{APPLICATION_COURSE_SLUG}' missing: run "
            f"content_save demo_content {site.name}",
            fg="red",
        )
    else:
        click.echo(f"Apply   : {course.title} -> /applications/apply/{course.slug}/")
