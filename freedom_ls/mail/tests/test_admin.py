"""Tests for the read-only OutboundEmail admin."""

from __future__ import annotations

from datetime import timedelta

import pytest
import time_machine

from django.contrib import admin, messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.messages import get_messages
from django.contrib.sites.models import Site
from django.core.mail import EmailMessage
from django.test import Client, RequestFactory
from django.urls import reverse
from django.utils import timezone

from freedom_ls.mail.admin import OutboundEmailAdmin, resend_blocker
from freedom_ls.mail.factories import OutboundEmailFactory
from freedom_ls.mail.models import OutboundEmail
from freedom_ls.mail.serialisation import SerialisedMessage, serialise_message
from freedom_ls.tests.users import create_user_on

BODY_MARKER = "zebra-crossing-body-marker"
BODY_REMOVED_HOOK = 'data-testid="mail-body-removed"'

Status = OutboundEmail.Status

pytestmark = pytest.mark.django_db


def changelist_url() -> str:
    return reverse("admin:freedom_ls_mail_outboundemail_changelist")


def detail_url(email: OutboundEmail) -> str:
    return reverse("admin:freedom_ls_mail_outboundemail_change", args=[email.pk])


def body_marker_payload() -> SerialisedMessage:
    message = EmailMessage(
        subject="Welcome aboard",
        body=BODY_MARKER,
        from_email="noreply@example.test",
        to=["learner@example.test"],
    )
    return serialise_message(message)


@pytest.fixture
def superuser_client(current_site: Site) -> Client:
    client = Client()
    client.force_login(create_user_on(current_site, is_staff=True, is_superuser=True))
    return client


@pytest.fixture
def staff_client(current_site: Site) -> Client:
    client = Client()
    client.force_login(create_user_on(current_site, is_staff=True))
    return client


def test_staff_user_gets_403_from_changelist(staff_client: Client) -> None:
    response = staff_client.get(changelist_url())

    assert response.status_code == 403


def test_staff_user_gets_403_from_detail_page(staff_client: Client) -> None:
    email = OutboundEmailFactory()

    response = staff_client.get(detail_url(email))

    assert response.status_code == 403


def test_admin_index_hides_module_from_staff_user(staff_client: Client) -> None:
    response = staff_client.get(reverse("admin:index"))

    assert changelist_url() not in response.content.decode()


def test_changelist_lists_a_row_without_its_body(superuser_client: Client) -> None:
    OutboundEmailFactory(
        subject="Listed subject line",
        recipients=["listed@example.test"],
        payload=body_marker_payload(),
    )

    response = superuser_client.get(changelist_url())

    content = response.content.decode()
    assert "Listed subject line" in content
    assert "listed@example.test" in content
    assert BODY_MARKER not in content


def test_detail_page_of_a_pending_row_is_read_only_and_hides_the_body(
    superuser_client: Client,
) -> None:
    email = OutboundEmailFactory(
        subject="Read only subject",
        recipients=["a@example.test", "b@example.test"],
        payload=body_marker_payload(),
    )

    response = superuser_client.get(detail_url(email))

    content = response.content.decode()
    assert "Read only subject" in content
    assert 'name="subject"' not in content
    assert 'name="_save"' not in content
    # Recipients read as comma-joined addresses, not a raw JSON array.
    assert "a@example.test, b@example.test" in content
    assert "&quot;a@example.test&quot;" not in content
    assert '"a@example.test"' not in content
    assert BODY_MARKER not in content
    assert BODY_REMOVED_HOOK not in content


@pytest.mark.parametrize(
    "term",
    ["findme@example.test", "Distinctive subject line", "<findme-id@example.test>"],
    ids=["recipient", "subject", "message_id"],
)
def test_search_finds_row(superuser_client: Client, term: str) -> None:
    OutboundEmailFactory(
        recipients=["findme@example.test"],
        subject="Distinctive subject line",
        message_id="<findme-id@example.test>",
    )
    OutboundEmailFactory(subject="Other")

    response = superuser_client.get(changelist_url(), {"q": term})

    assert [row.subject for row in response.context["cl"].result_list] == [
        "Distinctive subject line"
    ]


def test_add_url_is_refused_for_superuser(superuser_client: Client) -> None:
    response = superuser_client.get(reverse("admin:freedom_ls_mail_outboundemail_add"))

    assert response.status_code == 403


def test_delete_post_is_refused_for_superuser(superuser_client: Client) -> None:
    email = OutboundEmailFactory()

    response = superuser_client.post(
        reverse("admin:freedom_ls_mail_outboundemail_delete", args=[email.pk]),
        {"post": "yes"},
    )

    assert response.status_code == 403
    assert OutboundEmail.objects.filter(pk=email.pk).exists()


def resend_selected(client: Client, *emails: OutboundEmail) -> object:
    return client.post(
        changelist_url(),
        {
            "action": "resend_selected",
            "_selected_action": [str(email.pk) for email in emails],
        },
        follow=True,
    )


def messages_of(response: object) -> list[tuple[int, str]]:
    return [
        (message.level, message.message)
        for message in get_messages(response.wsgi_request)
    ]


@pytest.mark.parametrize(
    ("traits", "expected"),
    [
        ({}, "in flight"),
        ({"sending": True}, "in flight"),
        ({"failed": True}, "in flight"),
        ({"sent": True}, "already sent"),
        ({"permanent_failure": True}, None),
        ({"dead_letter": True}, None),
        ({"dead_letter": True, "scrubbed": True}, "body removed"),
    ],
    ids=[
        "pending",
        "sending",
        "failed",
        "sent",
        "permanent_failure",
        "dead_letter",
        "scrubbed_dead_letter",
    ],
)
def test_resend_blocker_reason_per_row_state(
    traits: dict[str, bool], expected: str | None
) -> None:
    email = OutboundEmailFactory.build(**traits)

    assert resend_blocker(email) == expected


def test_resend_requeues_each_failed_row_with_a_fresh_ladder(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    permanent = OutboundEmailFactory(permanent_failure=True)
    dead = OutboundEmailFactory(dead_letter=True)

    with django_capture_on_commit_callbacks(execute=True):
        response = resend_selected(superuser_client, permanent, dead)

    permanent.refresh_from_db()
    dead.refresh_from_db()
    assert [permanent.status, dead.status] == [Status.PENDING, Status.PENDING]
    assert [permanent.attempt_count, dead.attempt_count] == [0, 0]
    assert permanent.next_attempt_at > permanent.last_attempt_at
    queued = [row.args_kwargs for row in DBTaskResult.objects.all()]
    assert sorted(queued, key=str) == sorted(
        [
            {"args": [str(permanent.pk)], "kwargs": {}},
            {"args": [str(dead.pk)], "kwargs": {}},
        ],
        key=str,
    )
    entries = LogEntry.objects.filter(action_flag=CHANGE)
    assert sorted(entry.object_id for entry in entries) == sorted(
        [str(permanent.pk), str(dead.pk)]
    )
    [(level, text)] = messages_of(response)
    assert level == messages.SUCCESS
    assert text.startswith("2 emails ")


def test_resend_skips_rows_that_cannot_be_resent_and_says_why(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    sent = OutboundEmailFactory(sent=True)
    sending = OutboundEmailFactory(sending=True)
    scrubbed = OutboundEmailFactory(dead_letter=True, scrubbed=True)

    with django_capture_on_commit_callbacks(execute=True):
        response = resend_selected(superuser_client, sent, sending, scrubbed)

    assert DBTaskResult.objects.count() == 0
    [(level, text)] = messages_of(response)
    assert level == messages.WARNING
    assert text.startswith("3 emails ")
    assert f"1 {resend_blocker(sent)}" in text
    assert f"1 {resend_blocker(sending)}" in text
    assert f"1 {resend_blocker(scrubbed)}" in text


def test_resend_of_mixed_selection_queues_only_resendable_row(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    dead = OutboundEmailFactory(dead_letter=True)
    sent = OutboundEmailFactory(sent=True)

    with django_capture_on_commit_callbacks(execute=True):
        response = resend_selected(superuser_client, dead, sent)

    assert [row.args_kwargs for row in DBTaskResult.objects.all()] == [
        {"args": [str(dead.pk)], "kwargs": {}}
    ]
    [(queued_level, queued_text), (skipped_level, skipped_text)] = messages_of(response)
    assert (queued_level, skipped_level) == (messages.SUCCESS, messages.WARNING)
    assert queued_text.startswith("1 email ")
    assert skipped_text.startswith("1 email ")
    assert f"1 {resend_blocker(sent)}" in skipped_text


def test_resend_post_by_non_superuser_changes_nothing(
    staff_client: Client, database_task_backend: None
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)

    resend_selected(staff_client, dead)

    dead.refresh_from_db()
    assert dead.status == Status.DEAD_LETTER


def test_resend_action_not_offered_to_staff_user_without_superuser(
    current_site: Site,
) -> None:
    request = RequestFactory().get(changelist_url())
    request.user = create_user_on(current_site, is_staff=True)
    model_admin = OutboundEmailAdmin(OutboundEmail, admin.site)

    assert "resend_selected" not in model_admin.get_actions(request)


def test_resend_post_without_csrf_token_is_refused(
    superuser_client: Client, current_site: Site, database_task_backend: None
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)
    client = Client(enforce_csrf_checks=True)
    client.force_login(create_user_on(current_site, is_staff=True, is_superuser=True))

    response = client.post(
        changelist_url(),
        {"action": "resend_selected", "_selected_action": [str(dead.pk)]},
    )

    dead.refresh_from_db()
    assert response.status_code == 403
    assert dead.status == Status.DEAD_LETTER


def resend_action_url(email: OutboundEmail) -> str:
    return reverse("admin:freedom_ls_mail_outboundemail_resend_email", args=[email.pk])


def test_detail_page_of_dead_letter_row_shows_resend_button(
    superuser_client: Client,
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)

    response = superuser_client.get(detail_url(dead))

    assert resend_action_url(dead) in response.content.decode()


def resend_confirm_url(email: OutboundEmail | str) -> str:
    key = email.pk if isinstance(email, OutboundEmail) else email
    return reverse("admin:freedom_ls_mail_outboundemail_resend", args=[key])


def test_detail_page_of_sent_row_says_the_body_is_gone_and_offers_no_resend(
    superuser_client: Client,
) -> None:
    sent = OutboundEmailFactory(sent=True)

    response = superuser_client.get(detail_url(sent))

    content = response.content.decode()
    assert BODY_REMOVED_HOOK in content
    assert resend_action_url(sent) not in content
    assert response.context["actions_detail"] == []


def test_resend_confirmation_page_hides_the_body_and_changes_nothing(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    dead = OutboundEmailFactory(
        dead_letter=True, subject="Welcome aboard", payload=body_marker_payload()
    )

    with django_capture_on_commit_callbacks(execute=True):
        response = superuser_client.get(resend_confirm_url(dead))

    dead.refresh_from_db()
    content = response.content.decode()
    assert "Welcome aboard" in content
    assert BODY_MARKER not in content
    assert dead.status == Status.DEAD_LETTER
    assert not DBTaskResult.objects.exists()
    assert not LogEntry.objects.exists()


def test_resend_confirmation_post_requeues_row_and_redirects_to_detail(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    dead = OutboundEmailFactory(dead_letter=True)

    with django_capture_on_commit_callbacks(execute=True):
        response = superuser_client.post(resend_confirm_url(dead))

    dead.refresh_from_db()
    assert response.status_code == 302
    assert response.url == detail_url(dead)
    assert (dead.status, dead.attempt_count) == (Status.PENDING, 0)
    assert [row.args_kwargs for row in DBTaskResult.objects.all()] == [
        {"args": [str(dead.pk)], "kwargs": {}}
    ]
    assert LogEntry.objects.filter(action_flag=CHANGE).count() == 1


def test_resend_confirmation_page_of_sent_row_shows_reason_and_no_form(
    superuser_client: Client,
) -> None:
    sent = OutboundEmailFactory(sent=True)

    response = superuser_client.get(resend_confirm_url(sent))

    content = response.content.decode()
    assert "already sent" in content
    assert 'id="resend-form"' not in content


def test_resend_confirmation_post_of_sent_row_queues_nothing_and_warns(
    superuser_client: Client,
    database_task_backend: None,
    django_capture_on_commit_callbacks,
) -> None:
    from django_tasks_db.models import DBTaskResult

    sent = OutboundEmailFactory(sent=True)

    with django_capture_on_commit_callbacks(execute=True):
        response = superuser_client.post(resend_confirm_url(sent), follow=True)

    sent.refresh_from_db()
    assert sent.status == Status.SENT
    assert not DBTaskResult.objects.exists()
    assert [m.level_tag for m in get_messages(response.wsgi_request)] == ["warning"]


@pytest.mark.parametrize("method", ["get", "post"])
def test_resend_confirmation_refused_for_staff_user_without_superuser(
    staff_client: Client, method: str
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)

    response = getattr(staff_client, method)(resend_confirm_url(dead))

    dead.refresh_from_db()
    assert response.status_code == 403
    assert dead.status == Status.DEAD_LETTER


def test_resend_confirmation_redirects_anonymous_user_to_login(
    current_site: Site,
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)

    response = Client().get(resend_confirm_url(dead))

    assert response.status_code == 302
    assert reverse("admin:login") in response.url


def test_resend_confirmation_post_without_csrf_token_is_refused(
    current_site: Site,
) -> None:
    dead = OutboundEmailFactory(dead_letter=True)
    client = Client(enforce_csrf_checks=True)
    client.force_login(create_user_on(current_site, is_staff=True, is_superuser=True))

    response = client.post(resend_confirm_url(dead))

    dead.refresh_from_db()
    assert response.status_code == 403
    assert dead.status == Status.DEAD_LETTER


@pytest.mark.parametrize(
    "object_id", ["not-a-uuid", "00000000-0000-0000-0000-000000000000"]
)
def test_resend_confirmation_gives_404_for_malformed_or_unknown_id(
    superuser_client: Client, object_id: str
) -> None:
    response = superuser_client.get(resend_confirm_url(object_id))

    assert response.status_code == 404


def test_admin_queryset_does_not_load_the_body(current_site: Site) -> None:
    OutboundEmailFactory()
    request = RequestFactory().get(changelist_url())
    request.user = create_user_on(current_site, is_staff=True, is_superuser=True)
    model_admin = OutboundEmailAdmin(OutboundEmail, admin.site)

    email = model_admin.get_queryset(request).get()

    assert "payload" in email.get_deferred_fields()


def test_changelist_lists_newest_email_first(superuser_client: Client) -> None:
    """The changelist used to follow the random UUID primary key, not creation time."""
    emails = []
    for days_ago in (1, 3, 0, 2):
        with time_machine.travel(timezone.now() - timedelta(days=days_ago), tick=False):
            emails.append(OutboundEmailFactory())

    response = superuser_client.get(changelist_url())

    newest_first = [emails[2], emails[0], emails[3], emails[1]]
    assert list(response.context["cl"].result_list) == newest_first
