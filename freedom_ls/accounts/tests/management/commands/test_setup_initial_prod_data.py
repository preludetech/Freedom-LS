"""Tests for the setup_initial_prod_data bootstrap command."""

from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO

import pytest
from allauth.account.models import EmailAddress
from click import ClickException

from django.contrib.sites.models import Site
from django.core.management import CommandError, call_command
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.organisations.models import Organisation


@pytest.mark.django_db
def test_first_run_creates_the_site_its_organisation_and_an_administrator(
    mock_site_context: Site,
) -> None:
    out = _call_setup(
        "admin@example.org", "--domain", "example.org", "--site-name", "Example"
    )

    site = Site.objects.get(domain="example.org")
    user = User._base_manager.get(email="admin@example.org")
    email_address = EmailAddress.objects.get(user=user, email=user.email)
    generated_password = out.rsplit("password: ", 1)[1].splitlines()[0]
    assert site.name == "Example"
    # Created by the Site's post_save receiver.
    assert Organisation._base_manager.filter(site=site, is_default=True).exists()
    assert (user.is_staff, user.is_superuser, user.is_active) == (True, True, True)
    assert user.site == site
    assert (email_address.verified, email_address.primary) == (True, True)
    assert user.check_password(generated_password)


@pytest.mark.django_db
def test_second_run_keeps_the_password_and_prints_no_credential(
    mock_site_context: Site,
) -> None:
    first_out = _call_setup("admin@example.org", "--domain", "example.org")
    generated_password = first_out.rsplit("password: ", 1)[1].splitlines()[0]
    original_hash = User._base_manager.get(email="admin@example.org").password

    second_out = _call_setup("admin@example.org", "--domain", "example.org")

    assert User._base_manager.get(email="admin@example.org").password == original_hash
    assert generated_password not in second_out


@pytest.mark.django_db
def test_a_domain_that_has_a_site_keeps_its_name_and_serves_the_auth_pages(
    mock_site_context: Site,
) -> None:
    """The Site is looked up by domain, so a --site-name mismatch never touches
    the existing row."""
    _call_setup(
        "admin@example.org",
        "--domain",
        mock_site_context.domain,
        "--site-name",
        "New Name",
    )

    site = Site.objects.get(domain=mock_site_context.domain)
    assert site.name == mock_site_context.name
    assert site.domain == mock_site_context.domain
    client = Client()
    assert client.get(reverse("account_login")).status_code == 200
    assert client.get(reverse("account_signup")).status_code == 200
    assert client.get(reverse("account_reset_password")).status_code == 200


@pytest.mark.django_db
def test_missing_site_name_refuses_rather_than_naming_the_site_after_its_domain(
    mock_site_context: Site,
) -> None:
    """Without --site-name the Site would be named after its own domain.

    The display name is what allauth's email subject prefix, the site header and
    the cohort reports all show, so a deployment that skipped the flag branded
    itself "learn.example.com" everywhere the product's name belonged.
    """
    with pytest.raises((ClickException, CommandError, SystemExit)):
        call_command(
            "setup_initial_prod_data", "admin@example.org", "--domain", "example.org"
        )

    assert not Site.objects.filter(domain="example.org").exists()


def test_missing_domain_under_settings_with_no_host_domain_raises_click_exception() -> (
    None
):
    """With no --domain and no HOST_DOMAIN on the active settings module, the command refuses."""
    with pytest.raises(ClickException):
        _call_setup("admin@example.org")


@pytest.mark.django_db
def test_address_held_by_an_ordinary_account_refuses_and_stays_unverified(
    mock_site_context: Site,
) -> None:
    """An address that belongs to a learner is a failure, not a silent no-op:
    reporting success would leave the deployment with no administrator."""
    UserFactory(email="learner@example.org")

    with pytest.raises(ClickException):
        _call_setup("learner@example.org", "--domain", "example.org")

    assert not EmailAddress.objects.filter(email="learner@example.org").exists()


@pytest.mark.django_db
def test_inactive_administrator_refuses(mock_site_context: Site) -> None:
    """Staff and superuser are not enough on their own; a disabled account cannot log in."""
    UserFactory(email="admin@example.org", superuser=True, is_active=False)

    with pytest.raises(ClickException):
        _call_setup("admin@example.org", "--domain", "example.org")


@pytest.mark.django_db
def test_mixed_case_address_is_stored_normalized(mock_site_context: Site) -> None:
    """normalize_email lowercases the domain part before the row is written."""
    _call_setup("Admin@Example.ORG", "--domain", "example.org")

    assert User._base_manager.get(email="Admin@example.org")


@pytest.mark.django_db
def test_second_run_in_different_case_creates_no_second_row(
    mock_site_context: Site,
) -> None:
    """The column is case-sensitive in Postgres, so the lookup must not be."""
    _call_setup("admin@example.org", "--domain", "example.org")

    _call_setup("ADMIN@example.org", "--domain", "example.org")

    assert User._base_manager.filter(email__iexact="admin@example.org").count() == 1


def _call_setup(*args: str) -> str:
    """Call setup_initial_prod_data and return stdout.

    --site-name is required by the command, so a caller that does not care about
    the display name gets a placeholder rather than repeating the flag.
    """
    if "--site-name" not in args:
        args = (*args, "--site-name", "Test Site")
    out = StringIO()
    with redirect_stdout(out):
        call_command("setup_initial_prod_data", *args)
    return out.getvalue()


@pytest.mark.django_db
def test_an_existing_admins_unverified_address_is_verified_and_made_primary(
    mock_site_context: Site,
) -> None:
    """An administrator promoted from an ordinary account can actually log in.

    get_or_create applies its defaults only on the create branch, so an address
    that already existed kept verified=False. With mandatory email verification
    that left the command reporting success while the operator was locked out.
    """
    user = UserFactory(
        email="admin@example.org", is_staff=True, is_superuser=True, is_active=True
    )
    EmailAddress.objects.create(
        user=user, email=user.email, verified=False, primary=False
    )

    _call_setup("admin@example.org", "--domain", "example.org")

    email_address = EmailAddress.objects.get(user=user, email=user.email)
    assert (email_address.verified, email_address.primary) == (True, True)


@pytest.mark.django_db
def test_second_run_leaves_an_already_verified_primary_address_alone(
    mock_site_context: Site,
) -> None:
    # Arrange
    user = UserFactory(
        email="admin@example.org", is_staff=True, is_superuser=True, is_active=True
    )
    original = EmailAddress.objects.create(
        user=user, email=user.email, verified=True, primary=True
    )

    # Act
    _call_setup("admin@example.org", "--domain", "example.org")

    # Assert
    original.refresh_from_db()
    assert (original.verified, original.primary) == (True, True)


@pytest.mark.django_db
def test_second_run_does_not_take_primacy_from_another_address(
    mock_site_context: Site,
) -> None:
    """EmailAddress constrains (user, primary) among primary rows.

    A bare primary=True write would raise IntegrityError here. Verification is
    the half that matters anyway: allauth authenticates against any verified
    address, not only the primary one.
    """
    # Arrange
    user = UserFactory(
        email="admin@example.org", is_staff=True, is_superuser=True, is_active=True
    )
    other = EmailAddress.objects.create(
        user=user, email="other@example.org", verified=True, primary=True
    )
    EmailAddress.objects.create(
        user=user, email=user.email, verified=False, primary=False
    )

    # Act
    _call_setup("admin@example.org", "--domain", "example.org")

    # Assert
    other.refresh_from_db()
    admin_address = EmailAddress.objects.get(user=user, email=user.email)
    assert (other.primary, admin_address.verified) == (True, True)
