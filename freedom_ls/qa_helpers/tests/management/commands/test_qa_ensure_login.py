"""qa_ensure_login leaves the QA login user able to sign in on the QA site."""

from __future__ import annotations

from typing import cast

import pytest
from allauth.account.models import EmailAddress

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.qa_helpers.management.commands.qa_ensure_login import QA_LOGIN_EMAIL
from freedom_ls.tests.factories import SiteFactory

pytestmark = [pytest.mark.dev_tooling, pytest.mark.django_db]


@pytest.fixture
def qa_site() -> Site:
    return cast(Site, SiteFactory(name="QA Login Site", domain="qa-login.test"))


def test_qa_login_user_with_drifted_password_flags_and_site_is_restored(
    mock_site_context: Site, qa_site: Site
) -> None:
    user = UserFactory(
        email=QA_LOGIN_EMAIL,
        is_active=False,
        is_staff=False,
        is_superuser=False,
    )
    user.set_password("changed")
    user.save()

    call_command("qa_ensure_login", "--site-name", qa_site.name)

    user = User._base_manager.get(email=QA_LOGIN_EMAIL)
    assert user.site == qa_site
    assert user.check_password(QA_LOGIN_EMAIL)
    assert user.is_active
    assert user.is_staff
    assert user.is_superuser
    assert EmailAddress.objects.get(user=user, email=QA_LOGIN_EMAIL).verified


def test_qa_login_user_is_created_on_an_empty_database(qa_site: Site) -> None:
    call_command("qa_ensure_login", "--site-name", qa_site.name)

    user = User._base_manager.get(email=QA_LOGIN_EMAIL)
    assert user.site == qa_site
    assert user.check_password(QA_LOGIN_EMAIL)
