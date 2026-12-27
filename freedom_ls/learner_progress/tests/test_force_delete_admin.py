"""The force delete confirmation page for users."""

from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import parse_qs

import lxml.html
import pytest

from django.contrib import messages
from django.contrib.auth.models import Permission
from django.contrib.sites.models import Site
from django.db import connection
from django.http import HttpResponse
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from freedom_ls.accounts import admin as accounts_admin
from freedom_ls.accounts.factories import LegalConsentFactory, UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import REASON_LENGTH, AuditLogEntry
from freedom_ls.base.page_links import page_link
from freedom_ls.form_engine.models import FormProgress
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_progress import force_delete_admin
from freedom_ls.learner_progress.factories import (
    CourseFormAttemptFactory,
    CourseProgressFactory,
)
from freedom_ls.learner_progress.force_delete_admin import LEARNER_TARGET
from freedom_ls.learner_progress.models import CourseFormAttempt, CourseProgress
from freedom_ls.learner_progress.tests.helpers import (
    offered_admin_actions,
    stub_unlinked,
)
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db

FORCE_DELETE = "admin:freedom_ls_accounts_user_force_delete"


def _url(*users: User) -> str:
    ids = ",".join(str(user.pk) for user in users)
    return f"{reverse(FORCE_DELETE)}?ids={ids}"


@pytest.fixture
def staff_with_every_user_permission(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> Client:
    user = UserFactory(staff=True)
    user.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label="freedom_ls_accounts",
            content_type__model="user",
        )
    )
    client: Client = logged_in_client(user)
    return client


def _force_delete_one_url(user: User) -> str:
    return reverse("admin:freedom_ls_accounts_user_force_delete_one", args=[user.pk])


def _by_testid(response: HttpResponse, testid: str) -> list[lxml.html.HtmlElement]:
    page = lxml.html.fromstring(response.content.decode())
    found: list[lxml.html.HtmlElement] = page.xpath(f"//*[@data-testid='{testid}']")
    return found


def _by_id(response: HttpResponse, element_id: str) -> list[lxml.html.HtmlElement]:
    page = lxml.html.fromstring(response.content.decode())
    found: list[lxml.html.HtmlElement] = page.xpath(f"//*[@id='{element_id}']")
    return found


def _text(element: lxml.html.HtmlElement) -> str:
    return " ".join(element.text_content().split())


def test_change_page_offers_force_delete_to_a_superuser(
    mock_site_context: Site, staff_client: Client
) -> None:
    user = UserFactory()

    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])
    )

    assert _force_delete_one_url(user) in response.content.decode()


def test_change_page_hides_force_delete_from_staff(
    staff_with_every_user_permission: Client,
) -> None:
    user = UserFactory()

    response = staff_with_every_user_permission.get(
        reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])
    )

    assert response.status_code == 200
    assert _force_delete_one_url(user) not in response.content.decode()


def test_detail_action_redirects_to_the_confirmation_page(
    mock_site_context: Site, staff_client: Client
) -> None:
    user = UserFactory()

    response = staff_client.get(
        reverse("admin:freedom_ls_accounts_user_force_delete_one", args=[user.pk])
    )

    assert response.status_code == 302
    assert response.url == _url(user)


@pytest.mark.parametrize("method", ["get", "post"])
def test_staff_without_superuser_get_403(
    staff_with_every_user_permission: Client, method: str
) -> None:
    user = UserFactory()

    response = getattr(staff_with_every_user_permission, method)(_url(user))

    assert response.status_code == 403
    assert User.objects.filter(pk=user.pk).exists()


def test_page_for_one_user_links_deactivate_and_cancel_to_the_change_page(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    user = UserFactory()

    response = staff_client.get(_url(user))

    change_url = reverse("admin:freedom_ls_accounts_user_change", args=[user.pk])
    [link] = _by_testid(response, "force-delete-deactivate-link")
    assert link.get("href") == change_url
    assert response.context["cancel_url"] == change_url


def test_page_counts_each_model_once_and_lists_it_in_a_labelled_scrollable_region(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    user = UserFactory()
    LegalConsentFactory(user=user)
    LegalConsentFactory(user=user, document_type="privacy")

    response = staff_client.get(_url(user))

    plan = response.context["plan"]
    assert plan.counts()["legal consents"] == 2
    assert plan.counts()["users"] == 1
    body = response.content.decode()
    assert 'aria-label="Legal consents"' in body
    assert 'role="region"' in body
    assert 'data-icon="dropdown"' in body


@pytest.mark.parametrize(
    ("reason", "code"),
    [("   ", "required"), ("x" * (REASON_LENGTH + 1), "max_length")],
    ids=["blank", "long"],
)
def test_invalid_reason_rerenders_with_422_and_deletes_nothing(
    mock_site_context: Site, staff_client: Client, reason: str, code: str
) -> None:
    user = UserFactory()

    response = staff_client.post(_url(user), {"ids": str(user.pk), "reason": reason})

    assert response.status_code == 422
    assert response.context["form"].has_error("reason", code=code)
    assert User.objects.filter(pk=user.pk).exists()


def test_blocking_model_is_named_and_no_form_is_offered(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = UserFactory()
    LegalConsentFactory(user=user)
    monkeypatch.setattr(accounts_admin, "USER_ERASURE_CASCADE_MODELS", set())

    response = staff_client.get(_url(user))

    assert "legal consent" in response.context["plan"].blocking_models
    [blocked] = _by_id(response, "blocked")
    assert "legal consent" in _text(blocked)
    assert 'name="reason"' not in response.content.decode()


def test_blocked_post_deletes_nothing(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = UserFactory()
    LegalConsentFactory(user=user)
    monkeypatch.setattr(accounts_admin, "USER_ERASURE_CASCADE_MODELS", set())

    response = staff_client.post(_url(user), {"ids": str(user.pk), "reason": "Why"})

    assert response.status_code == 422
    assert response.context["plan"].blocking_models == ("legal consent",)
    assert User.objects.filter(pk=user.pk).exists()


def test_another_sites_user_is_a_404_on_get(
    mock_site_context: Site, staff_client: Client
) -> None:
    with site_context(SiteFactory()):
        other = UserFactory()

    response = staff_client.get(_url(other))

    assert response.status_code == 404


def test_another_sites_user_is_a_404_on_post_and_survives(
    mock_site_context: Site, staff_client: Client
) -> None:
    with site_context(SiteFactory()):
        other = UserFactory()

    response = staff_client.post(_url(other), {"ids": str(other.pk), "reason": "Why"})

    assert response.status_code == 404
    assert User._base_manager.filter(pk=other.pk).exists()


def test_malformed_id_is_a_404(mock_site_context: Site, staff_client: Client) -> None:
    response = staff_client.get(f"{reverse(FORCE_DELETE)}?ids=not-a-number")

    assert response.status_code == 404


def test_post_deletes_the_user_and_records_the_reason(
    mock_site_context: Site, staff_client: Client
) -> None:
    user = UserFactory()
    user_pk = user.pk

    response = staff_client.post(
        _url(user), {"ids": str(user.pk), "reason": "Erasure requested"}
    )

    entry = AuditLogEntry.unscoped.get()
    assert response.status_code == 302
    assert response.url == reverse("admin:freedom_ls_accounts_user_changelist")
    assert not User._base_manager.filter(pk=user_pk).exists()
    assert entry.action == "user.deleted"
    assert entry.reason == "Erasure requested"
    assert entry.organisation is None


def test_changelist_action_redirects_to_the_confirmation_page_with_the_ids(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    first, second = UserFactory(), UserFactory()

    response = staff_client.post(
        reverse("admin:freedom_ls_accounts_user_changelist"),
        {
            "action": "force_delete_selected",
            "_selected_action": [first.pk, second.pk],
        },
    )

    assert response.status_code == 302
    path, query = response.url.split("?")
    assert path == reverse(FORCE_DELETE)
    assert set(parse_qs(query)["ids"][0].split(",")) == {str(first.pk), str(second.pk)}


def test_changelist_offers_force_delete_and_export_to_a_superuser(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    response = staff_client.get(reverse("admin:freedom_ls_accounts_user_changelist"))

    assert {"force_delete_selected", "export_admin_action"} <= offered_admin_actions(
        response
    )


def test_changelist_hides_force_delete_from_staff(
    staff_with_every_user_permission: Client,
) -> None:
    response = staff_with_every_user_permission.get(
        reverse("admin:freedom_ls_accounts_user_changelist")
    )

    assert response.status_code == 200
    assert "force_delete_selected" not in offered_admin_actions(response)


def test_cancel_returns_to_the_changelist_for_several_users(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    first, second = UserFactory(), UserFactory()

    response = staff_client.get(_url(first, second))

    assert response.context["cancel_url"] == reverse(
        "admin:freedom_ls_accounts_user_changelist"
    )


def test_several_users_each_get_an_entry_with_the_same_reason(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    first, second = UserFactory(), UserFactory()

    response = staff_client.post(
        _url(first, second),
        {"ids": f"{first.pk},{second.pk}", "reason": "Erasure requested"},
    )

    entries = AuditLogEntry.unscoped.filter(action="user.deleted")
    assert response.status_code == 302
    assert entries.count() == 2
    assert set(entries.values_list("reason", flat=True)) == {"Erasure requested"}
    assert not User._base_manager.filter(pk__in=[first.pk, second.pk]).exists()


def test_another_superuser_can_be_force_deleted(
    mock_site_context: Site, staff_client: Client
) -> None:
    other = UserFactory(superuser=True)

    response = staff_client.post(
        _url(other), {"ids": str(other.pk), "reason": "Left the team"}
    )

    assert response.status_code == 302
    assert not User._base_manager.filter(pk=other.pk).exists()


def test_page_warns_in_the_second_person_only_when_the_actor_is_a_target(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    actor = UserFactory(superuser=True)
    other = UserFactory()
    client = logged_in_client(actor)

    own = client.get(_url(actor, other))
    others = client.get(_url(other))

    assert own.context["acting_on_self"] is True
    assert len(_by_id(own, "acting-on-self")) == 1
    assert others.context["acting_on_self"] is False
    assert _by_id(others, "acting-on-self") == []


def test_a_superuser_force_deleting_their_own_account_gets_a_redirect(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> None:
    actor = UserFactory(superuser=True)
    client = logged_in_client(actor)

    response = client.post(_url(actor), {"ids": str(actor.pk), "reason": "Leaving"})

    entry = AuditLogEntry.unscoped.get(action="user.deleted")
    assert response.status_code == 302
    assert response.url == reverse("admin:freedom_ls_accounts_user_changelist")
    assert not User._base_manager.filter(pk=actor.pk).exists()
    assert entry.actor_label == actor.display_name


def test_page_counts_a_course_form_attempt_once_and_post_deletes_it(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    attempt = CourseFormAttemptFactory()
    user = attempt.course_progress.learner.user

    page = staff_client.get(_url(user))
    response = staff_client.post(_url(user), {"ids": str(user.pk), "reason": "Asked"})

    counts = page.context["plan"].counts()
    assert counts[str(CourseFormAttempt._meta.verbose_name_plural)] == 1
    assert counts[str(FormProgress._meta.verbose_name_plural)] == 1
    assert response.status_code == 302
    assert not CourseFormAttempt._base_manager.filter(pk=attempt.pk).exists()
    assert not User.objects.filter(pk=user.pk).exists()


def test_page_lists_unlinked_rows_with_their_count(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = UserFactory()
    calls = stub_unlinked(monkeypatch, 4)

    response = staff_client.get(_url(user))

    assert calls[0] == [user]
    assert response.context["plan"].unlinked_counts() == {"learners": 4}
    [found] = _by_id(response, "found-by-email")
    [row] = found.xpath(".//li")
    assert _text(row) == "Learners (4)"


def test_page_does_not_list_an_unlinked_model_with_a_zero_count(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = UserFactory()
    stub_unlinked(monkeypatch, 0)

    response = staff_client.get(_url(user))

    assert _by_id(response, "found-by-email") == []


def test_post_records_the_unlinked_counts_in_the_entry(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = UserFactory()
    stub_unlinked(monkeypatch, 4)

    staff_client.post(_url(user), {"ids": str(user.pk), "reason": "Why"})

    assert AuditLogEntry.unscoped.get().details["unlinked"] == {"learners": 4}


LEARNER_FORCE_DELETE = "admin:freedom_ls_learner_management_learner_force_delete"


def _learner_url(*learners: Learner) -> str:
    ids = ",".join(str(learner.pk) for learner in learners)
    return f"{reverse(LEARNER_FORCE_DELETE)}?ids={ids}"


@pytest.fixture
def staff_with_every_learner_permission(
    mock_site_context: Site, logged_in_client: Callable[[User], Client]
) -> Client:
    user = UserFactory(staff=True)
    user.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label="freedom_ls_learner_management",
            content_type__model="learner",
        )
    )
    client: Client = logged_in_client(user)
    return client


def test_learner_page_says_what_stays_and_links_to_the_learner_and_change_pages(
    mock_site_context: Site,
    staff_client: Client,
    stand_in_pages: None,
) -> None:
    learner = LearnerFactory()

    response = staff_client.get(_learner_url(learner))

    learner_page = page_link(
        "educator_page",
        organisation_slug=learner.organisation.slug,
        path_string=f"learners/{learner.pk}",
    )
    assert response.status_code == 200
    assert response.context["noun"] == "learner"
    [link] = _by_testid(response, "force-delete-deactivate-link")
    assert link.get("href") == learner_page
    [note] = _by_testid(response, "force-delete-deactivate-note")
    assert _text(note) == LEARNER_TARGET.deactivate_note
    [stays] = _by_id(response, "stays")
    assert _text(stays) == LEARNER_TARGET.stays
    assert response.context["cancel_url"] == reverse(
        "admin:freedom_ls_learner_management_learner_change", args=[learner.pk]
    )


def test_learner_page_counts_the_learners_course_progress(
    mock_site_context: Site, staff_client: Client
) -> None:
    learner = LearnerFactory()
    CourseProgressFactory(learner=learner)

    response = staff_client.get(_learner_url(learner))

    counts = response.context["plan"].counts()
    assert counts[str(CourseProgress._meta.verbose_name_plural)] == 1
    assert counts[str(Learner._meta.verbose_name_plural)] == 1


@pytest.mark.parametrize("method", ["get", "post"])
def test_staff_without_superuser_get_403_on_the_learner_view(
    staff_with_every_learner_permission: Client, method: str
) -> None:
    learner = LearnerFactory()

    response = getattr(staff_with_every_learner_permission, method)(
        _learner_url(learner)
    )

    assert response.status_code == 403
    assert Learner._base_manager.filter(pk=learner.pk).exists()


def test_another_sites_learner_is_a_404_and_survives(
    mock_site_context: Site, staff_client: Client
) -> None:
    with site_context(SiteFactory()):
        other = LearnerFactory()

    response = staff_client.post(
        _learner_url(other), {"ids": str(other.pk), "reason": "Why"}
    )

    assert response.status_code == 404
    assert Learner._base_manager.filter(pk=other.pk).exists()


def test_learner_post_removes_the_learner_and_keeps_the_user(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    learner = LearnerFactory()
    other = LearnerFactory(user=learner.user)

    response = staff_client.post(
        _learner_url(learner), {"ids": str(learner.pk), "reason": "Left"}
    )

    entry = AuditLogEntry.unscoped.get()
    assert response.status_code == 302
    assert response.url == reverse(
        "admin:freedom_ls_learner_management_learner_changelist"
    )
    assert not Learner._base_manager.filter(pk=learner.pk).exists()
    assert Learner._base_manager.filter(pk=other.pk).exists()
    assert User.objects.filter(pk=learner.user_id).exists()
    assert entry.action == "learner.removed"
    assert entry.reason == "Left"
    assert entry.organisation_id == learner.organisation_id


def test_learner_invalid_reason_is_422_and_deletes_nothing(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    learner = LearnerFactory()

    response = staff_client.post(
        _learner_url(learner), {"ids": str(learner.pk), "reason": " "}
    )

    assert response.status_code == 422
    assert response.context["form"].has_error("reason", code="required")
    assert Learner._base_manager.filter(pk=learner.pk).exists()


def test_model_rows_read_in_sentence_case_and_sort_regardless_of_case(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    """Rows used to show the raw lower case model name and sort capitals first."""
    user = UserFactory()
    LegalConsentFactory(user=user)
    CourseFormAttemptFactory(
        course_progress__learner=LearnerFactory(user=user),
    )

    body = staff_client.get(_url(user)).content.decode()

    assert "Users (1)" in body
    assert "Legal consents (1)" in body
    assert "users (1)" not in body
    names = re.findall(r"<span>([^<(]+) \(\d+\)</span>", body)
    assert names == sorted(names, key=str.casefold)
    assert "Form progress records" in names


def test_learner_page_queries_do_not_grow_with_the_selection(
    mock_site_context: Site,
    staff_client: Client,
) -> None:
    one = [LearnerFactory()]
    five = [LearnerFactory() for _ in range(5)]

    with CaptureQueriesContext(connection) as for_one:
        staff_client.get(_learner_url(*one))
    with CaptureQueriesContext(connection) as for_five:
        staff_client.get(_learner_url(*five))

    assert len(for_five) == len(for_one)


def test_changelist_action_refuses_a_selection_over_the_cap(
    mock_site_context: Site, staff_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(force_delete_admin, "FORCE_DELETE_MAX_SELECTION", 2)
    users = [UserFactory() for _ in range(3)]

    response = staff_client.post(
        reverse("admin:freedom_ls_accounts_user_changelist"),
        {
            "action": "force_delete_selected",
            "_selected_action": [user.pk for user in users],
        },
        follow=True,
    )

    assert response.redirect_chain[-1][0] == reverse(
        "admin:freedom_ls_accounts_user_changelist"
    )
    [refusal] = response.context["messages"]
    assert refusal.level == messages.ERROR
    assert {"2", "users"} <= set(refusal.message.split())
    assert User.objects.filter(pk__in=[user.pk for user in users]).count() == 3
