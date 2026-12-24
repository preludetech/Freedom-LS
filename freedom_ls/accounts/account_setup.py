"""Account setup state for users created by staff."""

from __future__ import annotations

from allauth.account import app_settings as allauth_account_settings
from allauth.account.adapter import get_adapter
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str

from django.conf import settings
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse

from freedom_ls.accounts.config import config
from freedom_ls.accounts.models import User


class EmailInUseOnAnotherSite(Exception):  # noqa: N818
    """The address belongs to a user on a different site."""


class AccountAlreadySetUp(Exception):  # noqa: N818
    """The user has already logged in or set a password."""


class SetupEmailRecentlySent(Exception):  # noqa: N818
    """A setup email went out inside the resend window."""


class EmailAddressTaken(Exception):  # noqa: N818
    """Another account already holds the address."""


def pending_user_q(prefix: str = "") -> Q:
    """Q matching users who have never logged in and cannot: staff-created
    accounts whose setup link is still the only way in."""
    return Q(
        **{
            f"{prefix}last_login__isnull": True,
            f"{prefix}password__startswith": UNUSABLE_PASSWORD_PREFIX,
        }
    )


def is_pending(user: User) -> bool:
    return user.last_login is None and not user.has_usable_password()


def normalise_address(email: str) -> str:
    """The form an address is stored and looked up in. All lower case, because
    allauth lowercases what a person types and then matches it exactly."""
    return email.strip().lower()


def lookup_user(site: Site, email: str) -> User | None:
    """The user for an address, or None.

    The lookup spans every site on purpose: an address is unique across the
    installation, so a match on another site is refused rather than treated
    as free. The exception carries only the address, never the other account.
    """
    address = normalise_address(email)
    existing = User._base_manager.filter(email__iexact=address).first()
    if existing is not None and existing.site_id != site.pk:
        raise EmailInUseOnAnotherSite(address)
    return existing


def match_or_create_user(
    site: Site, email: str, first_name: str = "", last_name: str = ""
) -> tuple[User, bool]:
    """Find the user for an address, or make a pending one on `site`.

    Names are only used for a new user; an existing user keeps their own.
    """
    existing = lookup_user(site, email)
    if existing is not None:
        return existing, False
    address = normalise_address(email)
    user = User(site=site, email=address, first_name=first_name, last_name=last_name)
    user.set_unusable_password()
    user.save()
    EmailAddress.objects.create(user=user, email=address, verified=True, primary=True)
    return user, True


def lock_pending_user(user: User) -> User:
    """The user's row, locked until the transaction ends; raises
    AccountAlreadySetUp. A new staff record or role takes a key-share lock on
    the user, so it waits for this transaction."""
    # _base_manager: an account is not limited to the request's site.
    locked = User._base_manager.select_for_update().get(pk=user.pk)
    if not is_pending(locked):
        raise AccountAlreadySetUp(locked.email)
    return locked


def change_pending_email(user: User, new_email: str) -> User:
    """Move a pending account to `new_email`, leaving it as the account's only
    address. Returns the freshly read user; `user` is left as it was.

    Raises AccountAlreadySetUp, or EmailAddressTaken when another account on
    any site holds the address.
    """
    with transaction.atomic():
        locked = lock_pending_user(user)
        address = normalise_address(new_email)
        if (
            User._base_manager.filter(email__iexact=address)
            .exclude(pk=locked.pk)
            .exists()
            or EmailAddress.objects.filter(email__iexact=address)
            .exclude(user=locked)
            .exists()
        ):
            raise EmailAddressTaken(address)
        try:
            # A savepoint, so a clash that only the database catches leaves
            # the caller's transaction usable.
            with transaction.atomic():
                locked.email = address
                locked.save(update_fields=["email", "updated_at"])
                # The old address must neither sign in nor reset the password.
                EmailAddress.objects.filter(user=locked).delete()
                EmailAddress.objects.create(
                    user=locked, email=address, verified=True, primary=True
                )
        except IntegrityError as error:
            raise EmailAddressTaken(address) from error
    return locked


def _guard_key(user: User) -> str:
    return f"account-setup-email:{user.pk}"


def _send(user: User, organisation_name: str) -> None:
    timeout = settings.PASSWORD_RESET_TIMEOUT
    path = reverse(
        "account_reset_password_from_key",
        kwargs={
            "uidb36": user_pk_to_url_str(user),
            "key": default_token_generator.make_token(user),
        },
    )
    context = {
        "user": user,
        "organisation_name": organisation_name,
        "setup_url": f"{allauth_account_settings.DEFAULT_HTTP_PROTOCOL}://{user.site.domain}{path}",
        "expires_in_days": max(1, timeout // 86400),
    }
    transaction.on_commit(
        lambda: get_adapter().send_mail(
            "account/email/account_setup", user.email, context
        )
    )


def send_account_setup_email(user: User, organisation_name: str) -> None:
    """Email a pending user a link that sets their password and logs them in.

    Sent on commit, with no request in scope. Starts the resend window on
    commit too, so a rolled-back send never blocks a resend.
    """
    if not is_pending(user):
        raise AccountAlreadySetUp(user.email)
    transaction.on_commit(
        lambda: cache.set(_guard_key(user), 1, config.SETUP_EMAIL_RESEND_SECONDS)
    )
    _send(user, organisation_name)


def resend_account_setup_email(user: User, organisation_name: str) -> None:
    """Send the setup email again, unless one went out inside the resend window."""
    if not is_pending(user):
        raise AccountAlreadySetUp(user.email)
    if not cache.add(_guard_key(user), 1, config.SETUP_EMAIL_RESEND_SECONDS):
        raise SetupEmailRecentlySent(user.email)
    _send(user, organisation_name)
