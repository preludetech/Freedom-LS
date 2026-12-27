"""The course interest views: express, remove, and the deferred sign-in landing."""

from __future__ import annotations

import datetime
from typing import cast
from urllib.parse import urlparse

import pytest
import time_machine
from allauth.account.models import EmailAddress, EmailConfirmationHMAC

from django.db import DatabaseError
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import SiteSignupPolicyFactory, UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests._auth_page_helpers import _next_param
from freedom_ls.base.page_links import page_link
from freedom_ls.base.tests.analytics_fixtures import emitted_events
from freedom_ls.content_engine.factories import CourseFactory
from freedom_ls.content_engine.models import Course, CourseVisibility
from freedom_ls.course_interest.factories import CourseInterestFactory
from freedom_ls.course_interest.models import CourseInterest
from freedom_ls.learner_management.factories import LearnerCourseRegistrationFactory
from freedom_ls.referral_tracking.models import Conversion, ConversionKind
from freedom_ls.tests.retire import retire


def _express_interest_url(course_slug: str) -> str:
    return reverse(
        "course_interest:express_interest", kwargs={"course_slug": course_slug}
    )


def _remove_interest_url(course_slug: str) -> str:
    return reverse(
        "course_interest:remove_interest", kwargs={"course_slug": course_slug}
    )


@pytest.mark.django_db
class TestExpressInterestCreatesRow:
    def test_a_first_click_records_the_interest_and_swaps_in_the_interested_state(
        self, client, mock_site_context, stand_in_analytics
    ):
        """The partial carries the analytics script, so the event fires at the
        swap and does not wait in the session for the next full page."""
        user = UserFactory()
        course = CourseFactory(
            slug="coming-soon-course",
            visibility=CourseVisibility.COMING_SOON,
            access_config={"access_type": "free"},
        )
        client.force_login(user)

        response = client.post(
            _express_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        content = response.content.decode()
        assert response.status_code == 200
        assert _remove_interest_url(course.slug) in content
        assert _express_interest_url(course.slug) not in content
        interest = CourseInterest.objects.get(user=user, course=course)
        conversion = Conversion._base_manager.get(user=user)
        assert conversion.kind == ConversionKind.COURSE_INTEREST
        assert conversion.target == interest
        assert conversion.occurred_at == interest.created_at
        assert conversion.target_label == course.title
        assert emitted_events(content) == [
            {
                "name": "course_access_requested",
                "params": {
                    "course_slug": course.slug,
                    "course_id": str(course.id),
                    "access_type": "free",
                    "request_kind": "interest",
                },
            }
        ]
        assert "google_analytics_events" not in client.session

    def test_a_click_on_an_existing_interest_sends_nothing(
        self, client, mock_site_context, stand_in_analytics
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        CourseInterestFactory(user=user, course=course)
        client.force_login(user)

        response = client.post(
            _express_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        assert emitted_events(response.content.decode()) == []
        assert not Conversion._base_manager.exists()

    def test_second_post_is_no_op(self, client, mock_site_context):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)

        client.post(_express_interest_url(course.slug), HTTP_HX_REQUEST="true")
        client.post(_express_interest_url(course.slug), HTTP_HX_REQUEST="true")

        assert CourseInterest.objects.filter(user=user, course=course).count() == 1


@pytest.mark.django_db
class TestExpressInterestOnPublishedCourse:
    def test_a_published_course_is_a_422_that_records_nothing(
        self, client, mock_site_context
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.PUBLISHED)
        client.force_login(user)

        response = client.post(
            _express_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 422
        assert not CourseInterest.objects.filter(user=user, course=course).exists()
        assert "google_analytics_events" not in client.session


@pytest.mark.django_db
class TestExpressInterestOnHiddenCourse:
    """POST express_interest on a hidden course 404s for unregistered users.

    A hidden course must never confirm its existence, so it returns
    404, not the distinguishable 422 a published course returns.
    """

    def test_post_hidden_unregistered_returns_404(self, client, mock_site_context):
        """POST express_interest on a hidden course by an unregistered user returns 404."""
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.HIDDEN)
        client.force_login(user)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 404
        assert CourseInterest.objects.filter(user=user, course=course).count() == 0

    def test_post_retired_course_returns_404_and_records_no_interest(
        self, client: Client, mock_site_context: object
    ) -> None:
        user = UserFactory()
        course = retire(
            cast("Course", CourseFactory(visibility=CourseVisibility.COMING_SOON))
        )
        client.force_login(user)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 404
        assert CourseInterest.objects.filter(user=user, course=course).count() == 0

    def test_post_hidden_registered_returns_422(self, client, mock_site_context):
        """A registered learner on a hidden (non-coming-soon) course gets the 422 no-op."""
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.HIDDEN)
        LearnerCourseRegistrationFactory(
            learner__user=user, course=course, is_active=True
        )
        client.force_login(user)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 422
        assert not CourseInterest.objects.filter(user=user, course=course).exists()


@pytest.mark.django_db
class TestRemoveInterest:
    def test_remove_interest_deletes_the_row_and_renders_not_interested(
        self, client, mock_site_context, stand_in_analytics
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        CourseInterestFactory(user=user, course=course)
        client.force_login(user)

        response = client.post(
            _remove_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        content = response.content.decode()
        assert response.status_code == 200
        assert _express_interest_url(course.slug) in content
        assert _remove_interest_url(course.slug) not in content
        assert not CourseInterest.objects.filter(user=user, course=course).exists()
        assert emitted_events(content) == []

    def test_remove_interest_no_op_when_absent(self, client, mock_site_context):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)

        response = client.post(
            _remove_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 200
        assert _express_interest_url(course.slug) in response.content.decode()
        assert not CourseInterest.objects.filter(user=user, course=course).exists()


@pytest.mark.django_db
class TestRemoveInterestOnHiddenCourse:
    """POST remove_interest on a hidden course 404s for unregistered users.

    Mirrors express_interest: a hidden course must never confirm its existence —
    so it returns 404, not the 200 CTA partial a coming-soon course returns, which
    would be a distinguishable existence oracle.
    """

    def test_post_hidden_unregistered_returns_404(self, client, mock_site_context):
        """POST remove_interest on a hidden course by an unregistered user returns 404."""
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.HIDDEN)
        client.force_login(user)

        url = reverse(
            "course_interest:remove_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 404

    def test_a_registered_learner_can_still_remove_interest(
        self, client, mock_site_context
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.HIDDEN)
        LearnerCourseRegistrationFactory(
            learner__user=user, course=course, is_active=True
        )
        CourseInterestFactory(user=user, course=course)
        client.force_login(user)

        response = client.post(
            _remove_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 200
        assert _express_interest_url(course.slug) in response.content.decode()
        assert not CourseInterest.objects.filter(user=user, course=course).exists()


@pytest.mark.django_db
class TestExpressInterestGetRejected:
    def test_get_express_interest_rejected(self, client, mock_site_context):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)

        response = client.get(
            _express_interest_url(course.slug), HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 405
        assert not CourseInterest.objects.filter(user=user, course=course).exists()

    def test_get_remove_interest_rejected(self, client, mock_site_context):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        CourseInterestFactory(user=user, course=course)
        client.force_login(user)

        response = client.get(_remove_interest_url(course.slug), HTTP_HX_REQUEST="true")

        assert response.status_code == 405
        assert CourseInterest.objects.filter(user=user, course=course).exists()


# ---------------------------------------------------------------------------
# Anonymous user redirected through login
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestExpressInterestAnonymousRedirect:
    """Anonymous users expressing interest go to signup; removing interest goes to login.

    Expressing interest is an acquisition call to action, so it sends an
    anonymous visitor to signup (or login, once signups are closed).
    Removing interest is not acquiring anything, so it always goes to login.
    An htmx request gets 204 + HX-Redirect, since htmx would otherwise follow
    a 302 inside its own XHR and swap the auth page into the CTA. A
    non-htmx request gets a plain 302 the browser navigates on its own.
    """

    def test_anonymous_express_interest_htmx_gets_hx_redirect_to_signup(
        self, client, mock_site_context
    ):
        """Anonymous htmx POST to express_interest gets 204 + HX-Redirect to signup."""
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 204
        assert urlparse(response["HX-Redirect"]).path == reverse("account_signup")
        deferred_url = reverse(
            "course_interest:deferred_express_interest",
            kwargs={"course_slug": course.slug},
        )
        assert _next_param(response["HX-Redirect"]) == deferred_url

    def test_anonymous_express_interest_non_htmx_gets_plain_redirect_to_signup(
        self, client, mock_site_context
    ):
        """Anonymous non-htmx POST to express_interest gets a plain 302 to signup."""
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url)

        assert response.status_code == 302
        assert urlparse(response["Location"]).path == reverse("account_signup")
        deferred_url = reverse(
            "course_interest:deferred_express_interest",
            kwargs={"course_slug": course.slug},
        )
        assert _next_param(response["Location"]) == deferred_url

    def test_anonymous_express_interest_with_signups_closed_goes_to_login(
        self, client, mock_site_context
    ):
        """Signups closed on the site falls express_interest back to login."""
        SiteSignupPolicyFactory(allow_signups=False)
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        url = reverse(
            "course_interest:express_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url)

        assert response.status_code == 302
        assert urlparse(response["Location"]).path == reverse("account_login")
        deferred_url = reverse(
            "course_interest:deferred_express_interest",
            kwargs={"course_slug": course.slug},
        )
        assert _next_param(response["Location"]) == deferred_url

    @pytest.mark.usefixtures("stand_in_pages")
    def test_anonymous_remove_interest_htmx_gets_hx_redirect_to_login(
        self, client, mock_site_context
    ):
        """Anonymous htmx POST to remove_interest gets 204 + HX-Redirect to login."""
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        url = reverse(
            "course_interest:remove_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url, HTTP_HX_REQUEST="true")

        assert response.status_code == 204
        assert urlparse(response["HX-Redirect"]).path == reverse("account_login")
        detail_url = page_link("course_detail", course_slug=course.slug)
        assert _next_param(response["HX-Redirect"]) == detail_url

    @pytest.mark.usefixtures("stand_in_pages")
    def test_anonymous_remove_interest_non_htmx_gets_plain_redirect_to_login(
        self, client, mock_site_context
    ):
        """Anonymous non-htmx POST to remove_interest gets a plain 302 to login."""
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)

        url = reverse(
            "course_interest:remove_interest", kwargs={"course_slug": course.slug}
        )
        response = client.post(url)

        assert response.status_code == 302
        assert urlparse(response["Location"]).path == reverse("account_login")
        detail_url = page_link("course_detail", course_slug=course.slug)
        assert _next_param(response["Location"]) == detail_url


@pytest.mark.django_db
class TestDeferredExpressInterest:
    @pytest.mark.usefixtures("stand_in_pages")
    def test_a_get_without_a_pending_click_records_nothing(
        self, client, mock_site_context
    ):
        """Guards against a forged `<img src>` or a link prefetch of this URL
        creating interest rows for a signed-in visitor."""
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)

        response = client.get(
            reverse(
                "course_interest:deferred_express_interest",
                kwargs={"course_slug": course.slug},
            )
        )

        assert response.status_code == 302
        assert response["Location"] == page_link(
            "course_detail", course_slug=course.slug
        )
        assert not CourseInterest.objects.filter(user=user, course=course).exists()
        assert "google_analytics_events" not in client.session


def _signup_payload(email: str, next_url: str) -> dict[str, str]:
    """Return a signup form payload that passes validation, carrying `next_url`."""
    return {
        "email": email,
        "password1": "TestPass123!xyz",  # pragma: allowlist secret
        "password2": "TestPass123!xyz",  # pragma: allowlist secret
        "first_name": "Signup",
        "last_name": "Arm",
        "accept_terms": "on",
        "accept_privacy": "on",
        "next": next_url,
    }


def _confirm_url_for(email: str) -> str:
    """Return the email-confirmation URL allauth would have emailed to `email`."""
    token = EmailConfirmationHMAC(EmailAddress.objects.get(email=email))
    return reverse("account_confirm_email", args=[token.key])


@pytest.mark.usefixtures("stand_in_pages")
@pytest.mark.django_db
def test_deferred_login_express_interest_round_trip(mock_site_context, client):
    """An anonymous express-interest click survives sign-in: following `next`
    records the interest and lands on the course page, where the analytics
    event the redirect left in the session is sent."""
    course = CourseFactory(
        visibility=CourseVisibility.COMING_SOON,
        access_config={"access_type": "free"},
    )
    user = UserFactory()

    response = client.post(_express_interest_url(course.slug))
    next_url = _next_param(response["Location"])

    client.force_login(user)
    followed = client.get(next_url)

    assert followed.status_code == 302
    assert followed["Location"] == page_link("course_detail", course_slug=course.slug)
    assert CourseInterest.objects.filter(user=user, course=course).exists()
    assert client.session["google_analytics_events"] == [
        {
            "name": "course_access_requested",
            "params": {
                "course_slug": course.slug,
                "course_id": str(course.id),
                "access_type": "free",
                "request_kind": "interest",
            },
        }
    ]


@pytest.mark.django_db
def test_deferred_login_express_interest_repeat_visits_stay_idempotent(
    mock_site_context, client
):
    """Landing on the deferred-express-interest URL twice records one CourseInterest."""
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    user = UserFactory()

    express_interest_url = reverse(
        "course_interest:express_interest", kwargs={"course_slug": course.slug}
    )
    response = client.post(express_interest_url)
    deferred_url = _next_param(response["Location"])

    client.force_login(user)
    client.get(deferred_url)
    client.get(deferred_url)

    assert CourseInterest.objects.filter(user=user, course=course).count() == 1


@pytest.mark.django_db
def test_signup_arm_express_interest_round_trip(mock_site_context):
    """An anonymous express-interest click survives signing *up*, not just in.

    The sign-in page offers a signup link, so the intent has to cross account
    creation and email verification as well as login. The deferred view writes
    only for the slug stashed in the session on the way out, so this also pins
    that the stash survives the session-key cycling signup and confirmation
    each perform, and that no other coming-soon course gets a row.
    """
    clicked = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    other = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    client = Client()

    response = client.post(_express_interest_url(clicked.slug))
    next_url = _next_param(response["Location"])

    email = "signup-arm@example.com"
    client.post(
        reverse("account_signup"),
        _signup_payload(email, next_url),
    )

    confirmed = client.post(_confirm_url_for(email), follow=True)

    assert confirmed.status_code == 200
    assert all(status != 405 for _, status in confirmed.redirect_chain)

    user = User.objects.get(email=email)
    assert CourseInterest.objects.filter(user=user, course=clicked).exists()
    assert not CourseInterest.objects.filter(user=user, course=other).exists()


@pytest.mark.django_db
class TestExpressInterestConversion:
    def _post(self, client, course):
        return client.post(_express_interest_url(course.slug), HTTP_HX_REQUEST="true")

    def test_tracked_landing_before_the_click_freezes_its_code(
        self, client, mock_site_context
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)
        client.get("/robots.txt", {"ref": "A"})

        self._post(client, course)

        conversion = Conversion._base_manager.get(user=user)
        assert (conversion.first_referral_code, conversion.last_referral_code) == (
            "A",
            "A",
        )

    def test_failed_conversion_write_leaves_the_interest_and_a_success(
        self, client, mock_site_context, mocker
    ):
        user = UserFactory()
        course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
        client.force_login(user)
        mocker.patch.object(
            Conversion._base_manager,
            "get_or_create",
            side_effect=DatabaseError("boom"),
        )
        mocker.patch("freedom_ls.referral_tracking.best_effort.sentry_sdk")

        response = self._post(client, course)

        assert response.status_code == 200
        assert CourseInterest.objects.filter(user=user, course=course).exists()


@pytest.mark.django_db
def test_an_existing_accounts_interest_names_the_touch_its_cookie_flushed_at_login(
    mock_site_context,
) -> None:
    user = UserFactory()
    EmailAddress.objects.create(
        user=user, email=user.email, verified=True, primary=True
    )
    course = CourseFactory(visibility=CourseVisibility.COMING_SOON)
    client = Client()
    landing = datetime.datetime(2026, 3, 1, 12, 0, tzinfo=datetime.UTC)
    with time_machine.travel(landing, tick=False):
        client.get("/robots.txt", {"ref": "A"})

    with time_machine.travel(landing + datetime.timedelta(days=2), tick=False):
        client.post(
            reverse("account_login"), {"login": user.email, "password": user.email}
        )
        client.post(
            reverse(
                "course_interest:express_interest",
                kwargs={"course_slug": course.slug},
            ),
            HTTP_HX_REQUEST="true",
        )

    conversion = Conversion._base_manager.get(kind=ConversionKind.COURSE_INTEREST)
    assert conversion.first_referral_code == "A"
