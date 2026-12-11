"""Create two learners for QA of the password show/hide button.

Learner A has a usable password and gets a fresh password-reset-from-key link,
as allauth's reset email would carry it. Learner B has an unusable password, so
the "set password" page is what they see; they sign in through a session cookie
printed by ``qa_login_session``.

Both have a verified, primary allauth EmailAddress. Idempotent: re-running
reuses the users, re-activates them and resets the passwords. Every run prints a
new reset link and a new session cookie. The passwords are dev-only.

Usage:
    uv run python manage.py qa_create_password_toggle_learners
    uv run python manage.py qa_create_password_toggle_learners --site-name DemoDev
"""

from typing import cast

import djclick as click
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.urls import reverse

from freedom_ls.accounts.factories import EmailAddressFactory, UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option

LEARNER_A_EMAIL = "qa-learner-a@example.com"
# A dev-only password the tester types into the sign-in form.
LEARNER_A_PASSWORD = "QaLearnerA-pass-2026"  # noqa: S105  # pragma: allowlist secret
LEARNER_B_EMAIL = "qa-learner-b@example.com"


def _get_or_create_learner(site: Site, email: str, last_name: str) -> User:
    """Reuse the user with this email (email is globally unique), or create one."""
    existing: User | None = User._base_manager.filter(email=email).first()
    if existing is not None:
        existing.is_active = True
        existing.save(update_fields=["is_active"])
        return existing
    return cast(
        User,
        UserFactory(email=email, first_name="QA", last_name=last_name, site=site),
    )


def _ensure_verified_email(user: User) -> None:
    """A verified, primary EmailAddress, as a completed signup leaves behind."""
    address = EmailAddress.objects.filter(user=user, email=user.email).first()
    if address is None:
        EmailAddressFactory(user=user)
        return
    address.verified = True
    address.primary = True
    address.save(update_fields=["verified", "primary"])


def _reset_path(user: User) -> str:
    """The path allauth's password-reset email links to."""
    return reverse(
        "account_reset_password_from_key",
        kwargs={
            "uidb36": user_pk_to_url_str(user),
            "key": default_token_generator.make_token(user),
        },
    )


@click.command()
@seed_site_name_option(help="Site to create the learners on.")
def command(site_name: str) -> None:
    """Create Learner A (password + reset link) and Learner B (unusable password)."""
    try:
        site = Site.objects.get(name=site_name)
    except Site.DoesNotExist as e:
        available = list(Site.objects.values_list("name", flat=True))
        raise click.ClickException(
            f"Site '{site_name}' not found. Available: {available}"
        ) from e

    learner_a = _get_or_create_learner(site, LEARNER_A_EMAIL, "Learner A")
    learner_a.set_password(LEARNER_A_PASSWORD)
    learner_a.save(update_fields=["password"])
    _ensure_verified_email(learner_a)

    learner_b = _get_or_create_learner(site, LEARNER_B_EMAIL, "Learner B")
    learner_b.set_unusable_password()
    learner_b.save(update_fields=["password"])
    _ensure_verified_email(learner_b)

    click.secho("--- Password show/hide QA learners ---", fg="cyan", bold=True)
    click.echo(f"Learner A: {learner_a.email} (pk {learner_a.pk}) on {learner_a.site}")
    click.echo(f"  Password  : {LEARNER_A_PASSWORD}")
    click.echo(f"  Reset path: {_reset_path(learner_a)}")
    click.echo(f"Learner B: {learner_b.email} (pk {learner_b.pk}) on {learner_b.site}")
    click.echo(f"  Usable password: {learner_b.has_usable_password()}")
    call_command("qa_login_session", "--email", LEARNER_B_EMAIL)
