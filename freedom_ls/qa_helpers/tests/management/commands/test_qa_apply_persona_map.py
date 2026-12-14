"""The persona map renames the users it names, safely on a re-run."""

from __future__ import annotations

from pathlib import Path

import pytest
from allauth.account.models import EmailAddress
from click import ClickException

from django.conf import settings
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User

pytestmark = pytest.mark.dev_tooling

MAP = (
    "# Personas\n\n"
    "- qa-old@example.com | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan"
    "  # pragma: allowlist secret\n"
    "- keep@email.com | keep@email.com | keep@email.com | Amara Okafor\n"
)


@pytest.fixture
def persona_map(tmp_path: Path) -> Path:
    path = tmp_path / "personas.md"
    path.write_text(MAP)
    return path


def _user(email: str) -> User:
    return User._base_manager.get(email=email)


@pytest.mark.django_db
def test_renames_the_user_and_its_email_address(mock_site_context, persona_map):
    user = UserFactory(email="qa-old@example.com", first_name="QA", last_name="Old")
    EmailAddress.objects.create(
        user=user, email="qa-old@example.com", verified=True, primary=True
    )

    call_command("qa_apply_persona_map", str(persona_map))

    renamed = _user("nadia.hassan@yourbrand.test")
    assert renamed.pk == user.pk
    assert (renamed.first_name, renamed.last_name) == ("Nadia", "Hassan")
    assert renamed.check_password("manual-pass-2026")
    addresses = list(
        EmailAddress.objects.filter(user=renamed).values_list(
            "email", "verified", "primary"
        )
    )
    assert addresses == [("nadia.hassan@yourbrand.test", True, True)]


@pytest.mark.django_db
def test_a_kept_email_changes_only_the_name(mock_site_context, persona_map):
    UserFactory(email="keep@email.com", first_name="DemoDev", last_name="Admin")

    call_command("qa_apply_persona_map", str(persona_map))

    kept = _user("keep@email.com")
    assert (kept.first_name, kept.last_name) == ("Amara", "Okafor")
    assert kept.check_password("keep@email.com")


@pytest.mark.django_db
def test_a_re_run_after_a_fresh_seed_replaces_the_earlier_copy(
    mock_site_context, persona_map
):
    UserFactory(email="qa-old@example.com")
    call_command("qa_apply_persona_map", str(persona_map))
    earlier = _user("nadia.hassan@yourbrand.test")
    fresh = UserFactory(email="qa-old@example.com")

    call_command("qa_apply_persona_map", str(persona_map))

    assert _user("nadia.hassan@yourbrand.test").pk == fresh.pk
    assert not User._base_manager.filter(pk=earlier.pk).exists()


@pytest.mark.django_db
def test_a_re_run_with_nothing_to_rename_changes_nothing(
    mock_site_context, persona_map
):
    UserFactory(email="qa-old@example.com")
    call_command("qa_apply_persona_map", str(persona_map))

    call_command("qa_apply_persona_map", str(persona_map))

    assert User._base_manager.filter(email="nadia.hassan@yourbrand.test").count() == 1


@pytest.mark.django_db
def test_an_account_outside_the_map_is_never_deleted(mock_site_context, tmp_path):
    bystander = UserFactory(email="someone@yourbrand.test")
    UserFactory(email="qa-x@example.com")
    path = tmp_path / "personas.md"
    path.write_text("- qa-x@example.com | qa-x@example.com | pw-123456 | Lena Molefe\n")

    call_command("qa_apply_persona_map", str(path))

    assert User._base_manager.filter(pk=bystander.pk).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "text",
    [
        "- a@example.com | b@example.com | pw\n",
        "- a@example.com | b@example.com | pw | A B\n- a@example.com | c@example.com | pw | C D\n",
    ],
)
def test_a_malformed_map_is_refused(mock_site_context, tmp_path, text):
    path = tmp_path / "personas.md"
    path.write_text(text)

    with pytest.raises(ClickException):
        call_command("qa_apply_persona_map", str(path))


@pytest.mark.django_db
def test_a_line_from_an_email_to_itself_renames_and_sets_the_password(
    mock_site_context, tmp_path
):
    user = UserFactory(
        email="elena.rossi@yourbrand.test", first_name="Eve", last_name="Educator"
    )
    bystander = UserFactory(email="someone@yourbrand.test")
    path = tmp_path / "personas.md"
    path.write_text(
        "- elena.rossi@yourbrand.test | elena.rossi@yourbrand.test | manual-pass-2026 "
        "| Elena Rossi  # pragma: allowlist secret\n"
    )

    call_command("qa_apply_persona_map", str(path))

    kept = _user("elena.rossi@yourbrand.test")
    assert kept.pk == user.pk
    assert (kept.first_name, kept.last_name) == ("Elena", "Rossi")
    assert kept.check_password("manual-pass-2026")
    assert User._base_manager.filter(pk=bystander.pk).exists()
    assert User._base_manager.filter(email__iendswith="@yourbrand.test").count() == 2
