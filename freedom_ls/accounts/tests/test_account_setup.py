"""Tests for accounts.account_setup."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import cast
from unittest.mock import patch
from urllib.parse import urlparse

import pytest
import time_machine
from allauth.account.models import EmailAddress
from allauth.account.utils import filter_users_by_email
from pytest_mock import MockerFixture

from django.contrib.sites.models import Site
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.account_setup import (
    AccountAlreadySetUp,
    EmailAddressTaken,
    EmailInUseOnAnotherSite,
    SetupEmailRecentlySent,
    change_pending_email,
    is_pending,
    lookup_user,
    match_or_create_user,
    pending_user_q,
    resend_account_setup_email,
    send_account_setup_email,
)
from freedom_ls.accounts.allauth_account_adapter import AccountAdapter
from freedom_ls.accounts.config import config
from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.forms import AccountResetPasswordKeyForm
from freedom_ls.accounts.models import User
from freedom_ls.tests.factories import SiteFactory


def _pending_user() -> User:
    user = cast(User, UserFactory())
    user.set_unusable_password()
    user.save(update_fields=["password"])
    return user


def _self_signup_never_logged_in() -> User:
    return cast(User, UserFactory(last_login=None))


def _admin_made_with_typed_password() -> User:
    return cast(
        User,
        UserFactory(
            password="typed-password-1",  # pragma: allowlist secret
            last_login=None,
        ),
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("make_user", "expected"),
    [
        (_pending_user, True),
        (_self_signup_never_logged_in, False),
        (_admin_made_with_typed_password, False),
    ],
)
def test_is_pending_and_pending_user_q_agree(
    mock_site_context, make_user, expected: bool
) -> None:
    user = make_user()

    assert is_pending(user) is expected
    assert User.objects.filter(pending_user_q(), pk=user.pk).exists() is expected


@pytest.mark.django_db
def test_a_user_who_has_logged_in_is_not_pending(mock_site_context) -> None:
    user = _pending_user()
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    assert is_pending(user) is False
    assert not User.objects.filter(pending_user_q(), pk=user.pk).exists()


@pytest.fixture(autouse=True)
def _clear_resend_guard():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.django_db
def test_lookup_user_matches_case_insensitively_with_whitespace(
    mock_site_context: Site,
) -> None:
    existing = UserFactory(email="Learner@Example.com")

    assert lookup_user(mock_site_context, "  learner@example.COM ") == existing


@pytest.mark.django_db
def test_lookup_user_returns_none_for_an_unknown_address_and_creates_nothing(
    mock_site_context: Site,
) -> None:
    before = User._base_manager.count()

    found = lookup_user(mock_site_context, "nobody@example.com")

    assert (found, User._base_manager.count()) == (None, before)


@pytest.mark.django_db
def test_lookup_user_raises_for_another_sites_user_carrying_only_the_address(
    mock_site_context: Site,
) -> None:
    other_site = SiteFactory()
    User._base_manager.create(
        site=other_site, email="away@example.com", first_name="Away"
    )

    with pytest.raises(EmailInUseOnAnotherSite) as raised:
        lookup_user(mock_site_context, " away@Example.com ")

    assert raised.value.args == ("away@example.com",)


@pytest.mark.django_db
def test_match_or_create_user_returns_a_new_user_flagged_created(
    mock_site_context: Site,
) -> None:
    user, created = match_or_create_user(mock_site_context, "new@example.com")

    assert (user.email, created) == ("new@example.com", True)


@pytest.mark.django_db
def test_match_or_create_user_matches_case_insensitively_with_whitespace(
    mock_site_context: Site,
) -> None:
    existing = UserFactory(email="Learner@Example.com")

    user, created = match_or_create_user(mock_site_context, "  learner@example.COM ")

    assert (user.pk, created) == (existing.pk, False)


@pytest.mark.django_db
def test_match_or_create_user_leaves_existing_names_alone(
    mock_site_context: Site,
) -> None:
    existing = UserFactory(email="named@example.com", first_name="Ada", last_name="L")

    user, _ = match_or_create_user(
        mock_site_context, "named@example.com", "Other", "Person"
    )

    assert (user.first_name, user.last_name) == (existing.first_name, "L")


@pytest.mark.django_db
def test_match_or_create_user_raises_for_an_address_on_another_site(
    mock_site_context: Site,
) -> None:
    other_site = SiteFactory()
    User._base_manager.create(site=other_site, email="away@example.com")

    with pytest.raises(EmailInUseOnAnotherSite):
        match_or_create_user(mock_site_context, "away@example.com")


@pytest.mark.django_db
def test_match_or_create_user_creates_on_the_passed_site_under_another_sites_request(
    mock_site_context: Site, site_aware_request
) -> None:
    other_site = SiteFactory()
    request = site_aware_request.get("/")
    request.site = other_site

    user, created = match_or_create_user(other_site, "fresh@example.com", "Fay", "B")

    assert (created, user.site_id, user.first_name) == (True, other_site.pk, "Fay")


@pytest.mark.django_db
def test_match_or_create_user_gives_a_new_user_an_unusable_password(
    mock_site_context: Site,
) -> None:
    user, _ = match_or_create_user(mock_site_context, "new@example.com")

    assert is_pending(user)


@pytest.mark.django_db
def test_match_or_create_user_gives_a_new_user_a_verified_primary_address(
    mock_site_context: Site,
) -> None:
    user, _ = match_or_create_user(mock_site_context, "new@example.com")

    address = EmailAddress.objects.get(user=user)
    assert (address.email, address.verified, address.primary) == (
        "new@example.com",
        True,
        True,
    )


def _setup_link() -> str:
    match = re.search(r"https?://\S+/reset/key/\S+", mail.outbox[0].body)
    assert match is not None
    return match.group(0)


def _pending(site: Site, email: str = "setup@example.com") -> User:
    user, _ = match_or_create_user(site, email, "Sam", "Q")
    return user


@pytest.mark.django_db
def test_send_account_setup_email_sends_one_message_after_commit(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)

    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_send_account_setup_email_uses_the_site_subject_prefix(
    mock_site_context: Site, django_capture_on_commit_callbacks, settings
) -> None:
    settings.HEADER_TITLE = ""
    user = _pending(mock_site_context)

    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")

    assert mail.outbox[0].subject.startswith(f"[{mock_site_context.name}] ")


@pytest.mark.django_db
def test_send_account_setup_email_links_on_the_users_site_domain(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)

    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")

    assert urlparse(_setup_link()).netloc == mock_site_context.domain


@pytest.mark.django_db
def test_send_account_setup_email_names_the_organisation_and_expiry(
    mock_site_context: Site, django_capture_on_commit_callbacks, settings
) -> None:
    settings.PASSWORD_RESET_TIMEOUT = 3 * 86400
    user = _pending(mock_site_context)

    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")

    body = mail.outbox[0].body
    assert ("Acme Academy" in body, "3 days" in body) == (True, True)


class _RollBack(Exception):  # noqa: N818
    pass


def _send_then_roll_back(user: User) -> None:
    with transaction.atomic():
        send_account_setup_email(user, "Acme Academy")
        raise _RollBack


@pytest.mark.django_db(transaction=True)
def test_send_account_setup_email_sends_nothing_when_the_transaction_rolls_back(
    mock_site_context: Site,
) -> None:
    user = _pending(mock_site_context)

    with pytest.raises(_RollBack):
        _send_then_roll_back(user)

    assert mail.outbox == []


@pytest.mark.django_db(transaction=True)
def test_a_rolled_back_send_leaves_resending_open(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)
    with pytest.raises(_RollBack):
        _send_then_roll_back(user)

    with django_capture_on_commit_callbacks(execute=True):
        resend_account_setup_email(user, "Acme Academy")

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_send_account_setup_email_raises_for_a_user_who_is_not_pending(
    mock_site_context: Site,
) -> None:
    user = UserFactory()

    with pytest.raises(AccountAlreadySetUp):
        send_account_setup_email(user, "Acme Academy")


@pytest.mark.django_db
def test_resend_inside_the_window_raises_and_sends_nothing(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")
    mail.outbox.clear()

    with pytest.raises(SetupEmailRecentlySent):
        resend_account_setup_email(user, "Acme Academy")

    assert mail.outbox == []


@pytest.mark.django_db
def test_resend_after_the_window_sends(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")
    mail.outbox.clear()

    with (
        time_machine.travel(
            timezone.now() + timedelta(seconds=config.SETUP_EMAIL_RESEND_SECONDS + 1)
        ),
        django_capture_on_commit_callbacks(execute=True),
    ):
        resend_account_setup_email(user, "Acme Academy")

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_resend_raises_for_a_user_who_is_not_pending(mock_site_context: Site) -> None:
    user = UserFactory()

    with pytest.raises(AccountAlreadySetUp):
        resend_account_setup_email(user, "Acme Academy")


@pytest.mark.django_db
def test_following_the_setup_link_sets_a_password_and_logs_the_user_in(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context)
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")
    link = _setup_link()
    client = Client()

    page = client.get(urlparse(link).path, follow=True)
    new_password = "a-long-fresh-passphrase-9"  # pragma: allowlist secret  # noqa: S105
    client.post(
        page.request["PATH_INFO"],
        {"password1": new_password, "password2": new_password},
    )

    user.refresh_from_db()
    assert (
        client.session.get("_auth_user_id") == str(user.pk),
        is_pending(user),
    ) == (True, False)


@pytest.mark.django_db
def test_setting_a_first_password_sends_a_branded_confirmation_email(
    mock_site_context: Site, django_capture_on_commit_callbacks, settings
) -> None:
    settings.HEADER_TITLE = ""
    user = _pending(mock_site_context)
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")
    link = _setup_link()
    client = Client()
    page = client.get(urlparse(link).path, follow=True)
    new_password = "a-long-fresh-passphrase-9"  # pragma: allowlist secret  # noqa: S105

    with patch.object(
        AccountAdapter,
        "render_mail",
        autospec=True,
        side_effect=AccountAdapter.render_mail,
    ) as render_mail:
        client.post(
            page.request["PATH_INFO"],
            {"password1": new_password, "password2": new_password},
        )

    assert render_mail.call_args.args[1] == "account/email/password_reset"
    assert len(mail.outbox) == 2
    message = mail.outbox[1]
    assert isinstance(message, EmailMultiAlternatives)
    html, mimetype = message.alternatives[0]
    assert isinstance(html, str)
    assert message.to == [user.email]
    assert message.subject.startswith(f"[{mock_site_context.name}] ")
    assert "Sam" in message.body
    assert (mimetype, "Sam" in html) == ("text/html", True)


@pytest.mark.django_db
def test_forgot_password_form_sends_a_reset_link_to_a_pending_user(
    mock_site_context: Site, site_aware_request
) -> None:
    _pending(mock_site_context, "forgot@example.com")
    client = Client()

    client.post(reverse("account_reset_password"), {"email": "forgot@example.com"})

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_change_pending_email_leaves_one_verified_primary_address(
    mock_site_context: Site,
) -> None:
    user = _pending(mock_site_context, "typo@example.com")
    EmailAddress.objects.create(user=user, email="spare@example.com")

    changed = change_pending_email(user, "  Right@EXAMPLE.com ")

    addresses = list(
        EmailAddress.objects.filter(user=user).values_list(
            "email", "verified", "primary"
        )
    )
    user.refresh_from_db()
    assert (changed.email, user.email, addresses) == (
        "right@example.com",
        "right@example.com",
        [("right@example.com", True, True)],
    )


@pytest.mark.django_db
def test_an_address_typed_with_capitals_finds_its_new_account(
    mock_site_context: Site,
) -> None:
    """Sign-in and password reset both look accounts up this way."""
    user, _ = match_or_create_user(mock_site_context, "Ada.Lovelace@Example.com")

    assert filter_users_by_email("Ada.Lovelace@Example.com", prefer_verified=True) == [
        user
    ]


@pytest.mark.django_db
def test_a_password_sent_from_the_old_setup_link_is_refused_after_a_change(
    mock_site_context: Site,
) -> None:
    """The link was still good when the request read the account."""
    user = _pending(mock_site_context, "typo@example.com")
    new_password = "a-long-fresh-passphrase-9"  # pragma: allowlist secret  # noqa: S105
    form = AccountResetPasswordKeyForm(
        data={"password1": new_password, "password2": new_password},
        user=user,
    )
    assert form.is_valid()
    change_pending_email(user, "right@example.com")

    with pytest.raises(PermissionDenied):
        form.save()

    stored = User.objects.get(pk=user.pk)
    assert (stored.email, is_pending(stored)) == ("right@example.com", True)


@pytest.mark.django_db
def test_the_old_address_finds_no_account_after_a_change(
    mock_site_context: Site,
) -> None:
    """Sign-in and password reset both look accounts up this way."""
    user = _pending(mock_site_context, "typo@example.com")

    change_pending_email(user, "right@example.com")

    assert (
        filter_users_by_email("typo@example.com", prefer_verified=True),
        filter_users_by_email("right@example.com", prefer_verified=True),
    ) == ([], [user])


@pytest.mark.django_db
def test_a_change_of_email_breaks_the_old_setup_link(
    mock_site_context: Site, django_capture_on_commit_callbacks
) -> None:
    user = _pending(mock_site_context, "typo@example.com")
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(user, "Acme Academy")
    old_link = _setup_link()
    mail.outbox.clear()

    changed = change_pending_email(user, "right@example.com")
    with django_capture_on_commit_callbacks(execute=True):
        send_account_setup_email(changed, "Acme Academy")

    old_page = Client().get(urlparse(old_link).path, follow=True)
    new_page = Client().get(urlparse(_setup_link()).path, follow=True)
    assert (
        old_page.context.get("token_fail", False),
        new_page.context.get("token_fail", False),
    ) == (True, False)


def _another_user(site: Site) -> None:
    UserFactory(email="taken@example.com")


def _another_users_secondary_address(site: Site) -> None:
    EmailAddress.objects.create(user=UserFactory(), email="taken@example.com")


def _a_user_on_another_site(site: Site) -> None:
    User._base_manager.create(site=SiteFactory(), email="taken@example.com")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "holder",
    [_another_user, _another_users_secondary_address, _a_user_on_another_site],
)
@pytest.mark.parametrize("new_email", ["taken@example.com", "TAKEN@Example.com"])
def test_change_pending_email_refuses_a_taken_address(
    mock_site_context: Site, holder, new_email: str
) -> None:
    holder(mock_site_context)
    user = _pending(mock_site_context, "typo@example.com")

    with pytest.raises(EmailAddressTaken):
        change_pending_email(user, new_email)

    user.refresh_from_db()
    assert user.email == "typo@example.com"


@pytest.mark.django_db
def test_a_clash_only_the_database_catches_is_the_same_refusal(
    mock_site_context: Site, mocker: MockerFixture
) -> None:
    user = _pending(mock_site_context, "typo@example.com")
    mocker.patch.object(EmailAddress.objects, "create", side_effect=IntegrityError)

    with pytest.raises(EmailAddressTaken):
        change_pending_email(user, "right@example.com")

    user.refresh_from_db()
    addresses = list(
        EmailAddress.objects.filter(user=user).values_list("email", flat=True)
    )
    assert (user.email, addresses) == ("typo@example.com", ["typo@example.com"])


@pytest.mark.django_db
def test_change_pending_email_refuses_an_account_that_is_set_up(
    mock_site_context: Site,
) -> None:
    user = cast(User, UserFactory(email="done@example.com"))

    with pytest.raises(AccountAlreadySetUp):
        change_pending_email(user, "right@example.com")

    user.refresh_from_db()
    assert user.email == "done@example.com"
