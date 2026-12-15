"""Tests for the on-screen reporting: badges, the Report tab, attention cards."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import uuid4

import lxml.html
import pytest
import time_machine
from panel_framework.context import PanelContext
from pytest_django.fixtures import DjangoAssertNumQueries, SettingsWrapper

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse
from django.test import Client, RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

import freedom_ls.educator_interface
from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.cohort.config import CohortConfig
from freedom_ls.educator_interface.panels.cohort.report_panels import (
    CohortReportBodyPanel,
)
from freedom_ls.educator_interface.panels.common.question_detail import (
    QUESTION_DETAIL_HIDDEN_NOTE,
    QUESTION_DETAIL_NEEDS_JAVASCRIPT_NOTE,
)
from freedom_ls.educator_interface.tests.helpers import (
    FAILED_QUIZ_REASON,
    IDLE_REASON,
    _cohort_page,
    _grant,
    _org_admin,
    _pdf_url,
    _ready_report,
    assert_plain_sentence,
    cohort_with_idle_and_failed_learners,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.factories import GeneratedReportFactory
from freedom_ls.reports.gather import gather_cohort_report_data
from freedom_ls.reports.models import GeneratedReport
from freedom_ls.reports.report_data import (
    MIN_RESPONDENTS_FOR_PERCENTAGE,
    CohortReportData,
    ConfusionBlock,
    CorrectOption,
    LearnerRow,
    QuizColumn,
    QuizConfusion,
    QuizResult,
    SummaryTable,
    over_limit_message,
)
from freedom_ls.reports.screen_cache import _cache_key
from freedom_ls.reports.tests.helpers import (
    topic_progress,
)
from freedom_ls.reports.tests.report_data_builders import (
    GENERATED_AT,
    cohort_report_data,
    course_section,
    summary_row,
)
from freedom_ls.reports.tests.test_views import (
    _role_config_granting_view_cohort_only,
)
from freedom_ls.role_based_permissions.utils import assign_object_role

# Every test here builds site-aware objects and assigns roles.
pytestmark = pytest.mark.usefixtures("mock_site_context")


def _visible_text(element: lxml.html.HtmlElement) -> str:
    """An element's text as a reader sees it: no <style> or aria-hidden content, whitespace collapsed."""
    return " ".join(
        "".join(
            element.xpath(
                ".//text()[not(ancestor::style)][not(ancestor::*[@aria-hidden='true'])]"
            )
        ).split()
    )


def _downloads_url(organisation_slug: str, cohort_pk: object) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation_slug,
            "path_string": f"cohorts/{cohort_pk}/__tabs/report/__panels/downloads",
        },
    )


def _region_id(client: Client, url: str) -> str:
    """The id of the downloads region, read from the panel's own page."""
    document = lxml.html.fromstring(client.get(url).content.decode())
    return str(
        document.cssselect("[data-panel='downloads'] div[id^='panel-']")[0].get("id")
    )


def _downloads_panel(
    client: Client, organisation_slug: str, cohort_pk: object
) -> lxml.html.HtmlElement:
    """The whole Downloads card, header included, as the Report tab renders it."""
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={
                "organisation_slug": organisation_slug,
                "path_string": f"cohorts/{cohort_pk}/__tabs/report",
            },
        )
    )
    assert response.status_code == 200
    document = lxml.html.fromstring(response.content.decode())
    (panel,) = document.cssselect("section[data-panel='downloads']")
    return panel


def _refresh(client: Client, url: str) -> lxml.html.HtmlElement:
    """The downloads region as an htmx refresh of it returns it."""
    response = client.get(
        url, HTTP_HX_REQUEST="true", HTTP_HX_TARGET=_region_id(client, url)
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _generate(client: Client, url: str) -> HttpResponse:
    return cast(
        HttpResponse,
        client.post(
            f"{url}/__actions/generate_report",
            HTTP_HX_REQUEST="true",
            HTTP_HX_TARGET=_region_id(client, url),
        ),
    )


def _course_with_topic() -> Course:
    course = cast(Course, CourseFactory())
    ContentCollectionItemFactory(
        collection_object=course, child_object=TopicFactory(), order=0
    )
    return course


@pytest.mark.django_db
def test_the_over_limit_message_names_the_cohort_its_size_and_the_limit() -> None:
    assert over_limit_message("Big", 3, 2) == (
        "Big has 3 learners, over the report's learner limit of 2, "
        "so it is not included."
    )


@pytest.mark.django_db
class TestReportTab:
    def test_the_report_tab_sits_between_courses_and_settings(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))

        response = client.get(
            reverse(
                "educator_interface:interface",
                kwargs={
                    "organisation_slug": cohort.organisation.slug,
                    "path_string": f"cohorts/{cohort.pk}",
                },
            )
        )

        document = lxml.html.fromstring(response.content.decode())
        (nav,) = document.cssselect("nav[aria-label='Cohort sections']")
        assert [a.get("href").rsplit("/", 1)[-1] for a in nav.cssselect("a")] == [
            "overview",
            "learners",
            "courses",
            "report",
            "settings",
            "history",
        ]

    def test_a_viewer_without_the_download_capability_gets_the_body_and_no_downloads_panel(
        self,
        logged_in_client: Callable[[AbstractBaseUser], Client],
        mock_site_context: Site,
    ) -> None:
        cohort = CohortFactory()
        viewer = UserFactory(staff=True)
        with _role_config_granting_view_cohort_only(mock_site_context.name):
            assign_object_role(viewer, cohort, "cohort_viewer")
            client = logged_in_client(viewer)
            tab = client.get(
                reverse(
                    "educator_interface:interface",
                    kwargs={
                        "organisation_slug": cohort.organisation.slug,
                        "path_string": f"cohorts/{cohort.pk}/__tabs/report",
                    },
                )
            )
            downloads = client.get(_downloads_url(cohort.organisation.slug, cohort.pk))

        document = lxml.html.fromstring(tab.content.decode())
        assert document.cssselect("[data-panel='body']")
        assert not document.cssselect("[data-panel='downloads']")
        assert downloads.status_code == 404

    def test_the_generate_button_sits_in_the_card_header_and_shows_a_loading_label_while_posting(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))

        panel = _downloads_panel(client, cohort.organisation.slug, cohort.pk)

        (header,) = panel.cssselect("header")
        (form,) = header.cssselect("form[hx-post]")
        (button,) = form.cssselect("button[type='submit']")
        assert form.get("hx-disabled-elt") is None
        assert form.get("hx-sync") == "this:drop"
        assert "btn-sm" in button.get("class").split()
        assert button.get("disabled") is None
        labels = [" ".join(span.text_content().split()) for span in button]
        assert labels == ["Generate report", "Generating…"]
        assert "[.htmx-request_&]:hidden" in button[0].get("class")
        assert "hidden" in button[1].get("class").split()
        assert "No reports yet." in panel.text_content()

    def test_posting_the_action_creates_a_report_and_returns_the_in_flight_region(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _downloads_url(cohort.organisation.slug, cohort.pk)

        response = _generate(client, url)

        region = lxml.html.fromstring(response.content.decode())
        assert response.status_code == 200
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 1
        assert "Generating…" in region.text_content()

    def test_a_get_of_the_action_is_not_allowed(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _downloads_url(cohort.organisation.slug, cohort.pk)

        response = client.get(f"{url}/__actions/generate_report")

        assert response.status_code == 405
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 0

    def test_posting_again_while_one_is_in_flight_returns_the_same_region_without_a_second_report(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _downloads_url(cohort.organisation.slug, cohort.pk)
        _generate(client, url)

        response = _generate(client, url)

        assert response.status_code == 200
        assert "Generating…" in response.content.decode()
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 1

    def test_an_in_flight_region_polls_every_three_seconds(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_RUNNING)

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        assert region.cssselect("[hx-trigger='every 3s']")

    def test_an_in_flight_region_older_than_ten_minutes_stops_polling_and_offers_a_recheck(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        report = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_PENDING
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _downloads_url(cohort.organisation.slug, cohort.pk)

        with time_machine.travel(report.requested_at + timedelta(minutes=11)):
            region = _refresh(client, url)

        assert not region.cssselect("[hx-trigger]")
        assert "Taking longer than expected." in region.text_content()
        (recheck,) = region.cssselect("a[hx-get]")
        assert recheck.text_content().strip() == "Check again"
        assert "Try again" not in region.text_content()

    def test_generating_after_a_stall_fails_the_stuck_report_and_starts_another(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        stalled = GeneratedReportFactory(
            cohort=cohort, status=GeneratedReport.STATUS_RUNNING
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _downloads_url(cohort.organisation.slug, cohort.pk)

        with time_machine.travel(stalled.requested_at + timedelta(minutes=11)):
            response = _generate(client, url)

        stalled.refresh_from_db()
        region = lxml.html.fromstring(response.content.decode())
        assert stalled.status == GeneratedReport.STATUS_FAILED
        assert GeneratedReport.objects.filter(cohort=cohort).count() == 2
        assert "Generating…" in region.text_content()
        assert region.cssselect("[hx-trigger]")

    def test_a_ready_region_links_to_the_download_and_does_not_poll(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        report = _ready_report(cohort)

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        (link,) = region.cssselect(
            f"a[href='{_pdf_url(cohort.organisation.slug, cohort.pk, report.pk)}']"
        )
        assert "btn-sm" in link.get("class").split()
        assert link.cssselect("svg[data-icon='download']")
        assert link.get("hx-boost") == "false"
        assert not region.cssselect("[hx-trigger]")

    def test_a_failed_region_shows_the_reason_as_a_row_and_the_header_keeps_generate(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        GeneratedReportFactory(
            cohort=cohort,
            status=GeneratedReport.STATUS_FAILED,
            error_message="The cohort is too large to report on.",
        )
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _refresh(client, _downloads_url(cohort.organisation.slug, cohort.pk))
        panel = _downloads_panel(client, cohort.organisation.slug, cohort.pk)

        assert not region.cssselect("[hx-trigger]")
        (badge,) = region.cssselect("[data-tone='error']")
        assert badge.text_content().strip() == "Failed"
        (reason,) = region.cssselect("[data-report-error]")
        assert reason.text_content().strip() == "The cohort is too large to report on."
        assert "Try again" not in region.text_content()
        (button,) = panel.cssselect("header button[type='submit']")
        assert button.get("disabled") is None

    def test_the_downloads_table_lists_the_last_five_ready_reports_newest_first(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        reports = [
            _ready_report(cohort, finished_at=datetime(2026, 3, day, 9, 0, tzinfo=UTC))
            for day in range(1, 8)
        ]

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        (table,) = region.cssselect("table")
        assert table.cssselect("caption")[0].text_content() == "Generated reports"
        # The first cell also carries the requester, shown under the date on a phone.
        dates = [
            row.cssselect("td")[0].text_content().strip().splitlines()[0].strip()
            for row in table.cssselect("tbody tr")
        ]
        assert dates == [f"{day} Mar 2026, 09:00" for day in (7, 6, 5, 4, 3)]
        assert all(
            row.cssselect("td [data-report-by]") for row in table.cssselect("tbody tr")
        )
        hrefs = [a.get("href") for a in table.cssselect("tbody a")]
        assert f"/{reports[-1].pk}/" in hrefs[0]

    def test_an_in_flight_row_sits_above_the_ready_rows(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _ready_report(cohort)
        GeneratedReportFactory(cohort=cohort, status=GeneratedReport.STATUS_RUNNING)

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        rows = region.cssselect("tbody tr")
        assert len(rows) == 2
        assert "Generating…" in rows[0].text_content()
        assert rows[1].cssselect("a[href]")

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_an_over_limit_cohorts_downloads_region_does_not_repeat_the_warning_and_offers_no_generate(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory(name="Big")
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        text = " ".join(region.text_content().split())
        # The report body carries the warning as a callout; the downloads
        # region used to repeat it as a bare muted line.
        assert "over the report's learner limit" not in text
        assert not region.cssselect("form")
        assert not region.cssselect("[data-report-error]")
        assert "Try again" not in text

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_an_over_limit_cohorts_generate_button_is_disabled(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory(name="Big")
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        panel = _downloads_panel(
            logged_in_client(_org_admin(cohort.organisation)),
            cohort.organisation.slug,
            cohort.pk,
        )

        (button,) = panel.cssselect("header button[type='submit']")
        assert button.get("disabled") is not None
        assert button.get("aria-describedby") is None
        assert "over the report's learner limit" not in panel.text_content()

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_an_over_limit_cohorts_failed_report_is_not_shown_as_an_error(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory(name="Big")
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        GeneratedReportFactory(
            cohort=cohort,
            status=GeneratedReport.STATUS_FAILED,
            error_message="Big has 2 learners, over the report's learner limit of 1, so it is not included.",
        )

        region = _refresh(
            logged_in_client(_org_admin(cohort.organisation)),
            _downloads_url(cohort.organisation.slug, cohort.pk),
        )

        text = " ".join(region.text_content().split())
        assert "over the report's learner limit" not in text
        assert not region.cssselect("[data-report-error]")
        assert "Try again" not in text

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_posting_generate_for_an_over_limit_cohort_is_refused_without_a_report(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory(name="Big")
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        client = logged_in_client(_org_admin(cohort.organisation))

        response = _generate(
            client, _downloads_url(cohort.organisation.slug, cohort.pk)
        )

        region = lxml.html.fromstring(response.content.decode())
        assert response.status_code == 422
        assert not GeneratedReport.objects.filter(cohort=cohort).exists()
        assert not region.cssselect("form")


def _attention_url(organisation_slug: str, cohort_pk: object) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation_slug,
            "path_string": f"cohorts/{cohort_pk}/__tabs/overview/__panels/attention",
        },
    )


def _attention_region(
    client: Client, url: str, *, loaded: bool = True
) -> lxml.html.HtmlElement:
    """The attention region as the htmx fetch the skeleton makes returns it."""
    page = lxml.html.fromstring(client.get(url).content.decode())
    region_id = page.cssselect("[data-panel='attention'] div[id^='panel-']")[0].get(
        "id"
    )
    response = client.get(
        f"{url}?loaded=1" if loaded else url,
        HTTP_HX_REQUEST="true",
        HTTP_HX_TARGET=region_id,
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


@pytest.mark.django_db
class TestNeedsAttentionCard:
    def test_the_first_render_is_a_busy_skeleton_with_a_load_trigger(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client,
            _attention_url(cohort.organisation.slug, cohort.pk),
            loaded=False,
        )

        assert region.get("aria-busy") == "true"
        assert len(region.cssselect("[hx-trigger='load']")) == 1

    def test_the_loaded_region_lists_a_flagged_learner_with_badges_reason_and_link(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=_course_with_topic())
        membership = CohortMembershipFactory(
            cohort=cohort,
            learner__user=UserFactory(first_name="Cy", last_name="Cook"),
        )
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        (row,) = region.cssselect("li")
        assert [_visible_text(a) for a in row.cssselect("a")] == ["Cy Cook"]
        assert (
            row.cssselect("a")[0]
            .get("href")
            .endswith(f"/learners/{membership.learner_id}")
        )
        text = " ".join(row.text_content().split())
        assert "Not started" in text
        # "Not started" already says it: the flag's badge is left out.
        assert "No recorded activity" not in text
        assert "Has not started any course item." not in text
        assert region.get("aria-busy") is None

    def test_the_attention_list_shows_no_list_markers(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """The theme bullets and indents bare lists, so the rows sat 24px in."""
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=_course_with_topic())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        (attention_list,) = region.cssselect("ul")
        assert "list-none" in attention_list.get("class").split()

    def test_a_cohort_with_nobody_flagged_says_so(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        assert "Nobody needs attention right now" in region.text_content()

    def test_members_of_a_cohort_registered_for_no_course_are_not_flagged(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        assert region.cssselect("li") == []
        assert "Nobody needs attention right now" in region.text_content()

    def test_a_removed_learner_is_not_listed(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        CohortMembershipFactory(
            cohort=cohort,
            learner=LearnerFactory(organisation=cohort.organisation, is_active=False),
        )
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        assert region.cssselect("li") == []

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_a_cohort_over_the_limit_shows_the_error_message(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        text = " ".join(region.text_content().split())
        assert (
            f"{cohort.name} has 2 learners, over the report's learner limit of 1, "
            "so it is not included." in text
        )
        assert "REPORTS_MAX_LEARNERS" not in text


def _flagged_membership(cohort: Cohort, **user_fields: object) -> CohortMembership:
    return cast(
        CohortMembership,
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(**user_fields)
        ),
    )


def _flag_cohort() -> Cohort:
    """A cohort registered for a course, so its members are flagged as not started."""
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=_course_with_topic())
    return cast(Cohort, cohort)


def _attention_pictures(client: Client, cohort: Cohort) -> list[str]:
    region = _attention_region(
        client, _attention_url(cohort.organisation.slug, cohort.pk)
    )
    return [image.get("src") for image in region.cssselect("img[data-profile-picture]")]


def _avatar_slot(element: lxml.html.HtmlElement) -> str:
    (chip,) = element.cssselect("span[class*='panel-avatar-']")
    (slot,) = [
        name for name in chip.get("class").split() if name.startswith("panel-avatar-")
    ]
    return str(slot)


@pytest.mark.django_db
class TestNeedsAttentionPictures:
    def test_a_flagged_learner_with_a_picture_shows_it(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort = _flag_cohort()
        user = UserFactory(with_profile_picture=True)
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        client = logged_in_client(_org_admin(cohort.organisation))

        sources = _attention_pictures(client, cohort)

        assert sources == [user.profile_picture_url]

    def test_a_flagged_learner_without_a_picture_shows_initials_alone(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort = _flag_cohort()
        _flagged_membership(cohort)
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        assert region.cssselect("img") == []
        assert 'src="None"' not in lxml.html.tostring(region).decode()

    def test_a_row_whose_learner_cannot_be_resolved_shows_initials(
        self,
        logged_in_client: Callable[[User], Client],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A membership row cannot outlive its Learner, so the missing avatar is forced."""
        cohort = _flag_cohort()
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.cohort.report_panels.learner_avatars",
            lambda learner_ids: {},
        )

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        assert region.cssselect("img") == []
        assert len(region.cssselect("span[class*='panel-avatar-']")) == 1

    def test_the_picture_shows_on_a_warm_cached_load(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort = _flag_cohort()
        user = UserFactory(with_profile_picture=True)
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        client = logged_in_client(_org_admin(cohort.organisation))
        _attention_pictures(client, cohort)

        sources = _attention_pictures(client, cohort)

        assert sources == [user.profile_picture_url]

    def test_more_flagged_learners_with_pictures_cost_no_more_queries(
        self,
        logged_in_client: Callable[[User], Client],
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        cohort = _flag_cohort()
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _attention_url(cohort.organisation.slug, cohort.pk)
        with CaptureQueriesContext(connection) as one_row:
            _attention_region(client, url)
        for _ in range(5):
            CohortMembershipFactory(
                cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
            )
        cache.clear()

        with django_assert_max_num_queries(len(one_row.captured_queries)):
            sources = _attention_pictures(client, cohort)

        assert len(sources) == 6

    @pytest.mark.parametrize("use_thousand_separator", [False, True])
    def test_an_attention_row_and_the_learners_table_row_share_a_colour_slot(
        self,
        logged_in_client: Callable[[User], Client],
        settings: SettingsWrapper,
        use_thousand_separator: bool,
    ) -> None:
        settings.USE_THOUSAND_SEPARATOR = use_thousand_separator
        cohort = _flag_cohort()
        membership = _flagged_membership(
            cohort, pk=1234, first_name="Zed", last_name="Zebra"
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )
        table = lxml.html.fromstring(
            client.get(
                reverse(
                    "educator_interface:interface",
                    kwargs={
                        "organisation_slug": cohort.organisation.slug,
                        "path_string": f"cohorts/{cohort.pk}/__tabs/learners",
                    },
                )
            ).content.decode()
        )

        (row,) = region.cssselect("li")
        (table_row,) = [
            candidate
            for candidate in table.cssselect("tr")
            if f"/learners/{membership.learner_id}"
            in lxml.html.tostring(candidate).decode()
        ]

        assert _avatar_slot(row) == _avatar_slot(table_row)


def _question_holder(organisation: Organisation) -> User:
    """A staff member of `organisation` who may see question detail."""
    holder = _org_admin(organisation)
    _grant(holder, "question_bank_viewer", organisation)
    return holder


def _question_views() -> list[AuditLogEntry]:
    return list(AuditLogEntry.unscoped.filter(action="question.viewed"))


def _body_url(organisation_slug: str, cohort_pk: object) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation_slug,
            "path_string": f"cohorts/{cohort_pk}/__tabs/report/__panels/body",
        },
    )


def _body_region(
    client: Client, url: str, *, query: str = "loaded=1"
) -> lxml.html.HtmlElement:
    """The report body region as the htmx fetch the skeleton makes returns it."""
    page = lxml.html.fromstring(client.get(url).content.decode())
    region_id = page.cssselect("[data-panel='body'] div[id^='panel-']")[0].get("id")
    response = client.get(
        f"{url}?{query}", HTTP_HX_REQUEST="true", HTTP_HX_TARGET=region_id
    )
    assert response.status_code == 200
    return lxml.html.fromstring(response.content.decode())


def _seeded_report_cohort() -> Cohort:
    """Two members: Ada finished the only topic, Bo has not started."""
    course = CourseFactory()
    topic = TopicFactory()
    ContentCollectionItemFactory(collection_object=course, child_object=topic, order=0)
    cohort: Cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    for first_name, last_name in (("Ada", "Able"), ("Bo", "Baker")):
        user = UserFactory(first_name=first_name, last_name=last_name)
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        record = course_progress_record(course, user)
        if first_name == "Ada":
            topic_progress(record, topic, complete_time=timezone.now())
    return cohort


def _at_a_glance(region: lxml.html.HtmlElement) -> dict[str, str]:
    return {
        dl.cssselect("dt")[0].text_content().strip(): dl.cssselect("dd")[0]
        .text_content()
        .strip()
        for dl in region.cssselect("dl")
    }


_LEARNER_SCORE = 9
_LEARNER_PERCENTAGE = 90


def _seed_report_cache(cohort: Cohort, quiz_confusion: QuizConfusion) -> None:
    quiz = QuizColumn(
        form_id=uuid4(), title="Orbit Quiz", abbreviation="OQ", pass_percentage=50
    )
    block = ConfusionBlock(questions=[quiz_confusion], shown=1, total=1)
    result = QuizResult(
        form_id=quiz.form_id,
        title=quiz.title,
        latest_score=_LEARNER_SCORE,
        latest_max_score=10,
        latest_percentage=_LEARNER_PERCENTAGE,
        passed=True,
        attempt_count=1,
        completed_at=GENERATED_AT,
        pass_percentage=None,
        attempts=[],
    )
    row = LearnerRow(
        learner_id=uuid4(),
        full_name="Ada Able",
        completion_percentage=50,
        has_any_progress=True,
        completed_item_count=1,
        total_item_count=2,
        last_completed_title=None,
        last_completed_at=None,
        quiz_cells={quiz.form_id: result},
    )
    section = course_section(
        title="Astronomy",
        quizzes=[quiz],
        learner_rows=[row],
        summary_tables=[
            SummaryTable(
                quizzes=[quiz], rows=[summary_row(row, [quiz])], continued=False
            )
        ],
        confusions_by_quiz={quiz.form_id: block},
    )
    cache.set(
        _cache_key(cohort.site_id, cohort.pk, "report"),
        cohort_report_data(courses=[section]),
    )


def _seed_quizzes_by_course(
    cohort: Cohort, quiz_titles_by_course: dict[str, str]
) -> None:
    sections = []
    for course_title, quiz_title in quiz_titles_by_course.items():
        quiz = QuizColumn(
            form_id=uuid4(),
            title=quiz_title,
            abbreviation=quiz_title[:2],
            pass_percentage=50,
        )
        block = ConfusionBlock(questions=[_confusion()], shown=1, total=1)
        sections.append(
            course_section(
                title=course_title,
                quizzes=[quiz],
                summary_tables=[SummaryTable(quizzes=[quiz], rows=[], continued=False)],
                confusions_by_quiz={quiz.form_id: block},
            )
        )
    cache.set(
        _cache_key(cohort.site_id, cohort.pk, "report"),
        cohort_report_data(courses=sections),
    )


def _confusion_headings(region: lxml.html.HtmlElement) -> list[str]:
    (section,) = region.cssselect("section[aria-labelledby='report-confusions-title']")
    return [heading.text_content().strip() for heading in section.cssselect("h4")]


def _confusion(**overrides: object) -> QuizConfusion:
    defaults: dict[str, object] = {
        "question_number": 1,
        "question_text": "What is an orbit?",
        "respondent_count": 12,
        "wrong_count": 8,
        "show_percentage": True,
        "wrong_percentage": 67,
        "distractors": [("A straight line", 5, False)],
        "correct_options": [CorrectOption("A closed path around a body")],
    }
    defaults.update(overrides)
    return QuizConfusion(**defaults)


@pytest.mark.django_db
class TestCohortReportBody:
    @pytest.fixture(autouse=True)
    def _empty_cache(self) -> Iterator[None]:
        cache.clear()
        yield
        cache.clear()

    def test_every_table_has_a_caption_and_scrolls_in_a_named_focusable_region(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        quiz = QuizColumn(
            form_id=uuid4(), title="Orbit Quiz", abbreviation="OQ", pass_percentage=50
        )
        row = LearnerRow(
            learner_id=uuid4(),
            full_name="Ada Able",
            completion_percentage=50,
            has_any_progress=True,
            completed_item_count=1,
            total_item_count=2,
            last_completed_title=None,
            last_completed_at=None,
            quiz_cells={quiz.form_id: None},
        )
        section = course_section(
            title="Astronomy",
            quizzes=[quiz],
            learner_rows=[row],
            summary_tables=[
                SummaryTable(quizzes=[], rows=[summary_row(row, [])], continued=False),
                SummaryTable(
                    quizzes=[quiz], rows=[summary_row(row, [quiz])], continued=True
                ),
            ],
            confusions_by_quiz={
                quiz.form_id: ConfusionBlock(questions=[_confusion()], shown=1, total=1)
            },
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[section]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        tables = region.cssselect("table")
        assert len(tables) == 3
        captions = []
        for table in tables:
            (caption,) = table.cssselect("caption")
            scroll_region = table.getparent()
            assert scroll_region.get("role") == "region"
            assert scroll_region.get("tabindex") == "0"
            assert scroll_region.get("aria-label") == caption.text_content().strip()
            captions.append(caption.text_content().strip())
        assert captions == ["Astronomy", "Astronomy (continued)", "Orbit Quiz"]

    def test_a_moderated_cell_shows_the_effective_result_and_the_system_score(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        quiz = QuizColumn(
            form_id=uuid4(), title="Orbit Quiz", abbreviation="OQ", pass_percentage=60
        )
        cell = QuizResult(
            form_id=quiz.form_id,
            title=quiz.title,
            latest_score=7,
            latest_max_score=10,
            latest_percentage=70,
            passed=True,
            attempt_count=1,
            completed_at=GENERATED_AT,
            pass_percentage=60,
            attempts=[],
            moderated=True,
            system_score=6,
            system_max_score=10,
            system_percentage=60,
            system_passed=False,
        )
        row = LearnerRow(
            learner_id=uuid4(),
            full_name="Ada Able",
            completion_percentage=50,
            has_any_progress=True,
            completed_item_count=1,
            total_item_count=2,
            last_completed_title=None,
            last_completed_at=None,
            quiz_cells={quiz.form_id: cell},
        )
        section = course_section(
            title="Astronomy",
            quizzes=[quiz],
            learner_rows=[row],
            summary_tables=[
                SummaryTable(
                    quizzes=[quiz], rows=[summary_row(row, [quiz])], continued=False
                )
            ],
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[section]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert "70%" in text
        assert "Moderated" in text
        assert "7/10 (system 6/10)" in text

    def test_a_learner_whose_run_staff_restarted_is_labelled_in_the_summary_table(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """The on-screen summary table left the restarted learner unlabelled.

        The downloadable report shows "Staff restart" beside their name.
        """
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        rows = [
            LearnerRow(
                learner_id=uuid4(),
                full_name=name,
                completion_percentage=50,
                has_any_progress=True,
                completed_item_count=1,
                total_item_count=2,
                last_completed_title=None,
                last_completed_at=None,
                quiz_cells={},
                restarted=restarted,
            )
            for name, restarted in (("Ada Able", True), ("Ben Best", False))
        ]
        section = course_section(
            title="Astronomy",
            learner_rows=rows,
            summary_tables=[
                SummaryTable(
                    quizzes=[],
                    rows=[
                        dataclasses.replace(
                            summary_row(row, []), restarted=row.restarted
                        )
                        for row in rows
                    ],
                    continued=False,
                )
            ],
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[section]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        labelled = {
            name: any(
                name in tr.text_content() and "Staff restart" in tr.text_content()
                for tr in region.cssselect("tbody tr")
            )
            for name in ("Ada Able", "Ben Best")
        }
        assert labelled == {"Ada Able": True, "Ben Best": False}

    def test_the_first_render_is_a_busy_skeleton_with_a_load_trigger(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(
            client, _body_url(cohort.organisation.slug, cohort.pk), query="x=1"
        )

        assert region.get("aria-busy") == "true"
        assert len(region.cssselect("[hx-trigger='load']")) == 1

    @time_machine.travel(datetime(2026, 3, 15, 10, 30, tzinfo=UTC), tick=False)
    def test_the_at_a_glance_figures_equal_the_gather_and_the_seeded_literals(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        gathered = gather_cohort_report_data(str(cohort.pk), cohort.site_id)
        assert _at_a_glance(region) == {
            "Learners in cohort": str(gathered.cohort_size),
            "Median completion": f"{gathered.median_completion}%",
            "Not started": str(gathered.not_started_count),
            "Completed everything": str(gathered.complete_count),
        }
        assert _at_a_glance(region) == {
            "Learners in cohort": "2",
            "Median completion": "50%",
            "Not started": "1",
            "Completed everything": "1",
        }
        assert "Figures as of 15 Mar 2026, 10:30" in region.text_content()

    def test_each_course_and_quiz_is_a_plain_section_not_a_card_inside_the_panel(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """Course summaries and quiz confusions were bordered cards inside the panel."""
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(cohort, _confusion())

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert not region.cssselect(".panel-surface")
        headings = [
            h.text_content().strip() for h in region.cssselect("h4.panel-heading")
        ]
        assert "Astronomy" in headings
        assert "Orbit Quiz" in headings

    def test_a_retired_quiz_column_and_question_carry_a_retired_badge(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        quiz = QuizColumn(
            form_id=uuid4(),
            title="Orbit Quiz",
            abbreviation="OQ",
            pass_percentage=50,
            retired=True,
        )
        row = LearnerRow(
            learner_id=uuid4(),
            full_name="Ada Able",
            completion_percentage=50,
            has_any_progress=True,
            completed_item_count=1,
            total_item_count=2,
            last_completed_title=None,
            last_completed_at=None,
            quiz_cells={quiz.form_id: None},
        )
        section = course_section(
            title="Astronomy",
            quizzes=[quiz],
            learner_rows=[row],
            summary_tables=[
                SummaryTable(
                    quizzes=[quiz], rows=[summary_row(row, [quiz])], continued=False
                )
            ],
            confusions_by_quiz={
                quiz.form_id: ConfusionBlock(
                    questions=[_confusion(question_retired=True)], shown=1, total=1
                )
            },
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[section]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (column_badge,) = region.cssselect(
            "section[aria-labelledby='report-summary-title'] thead [data-testid='retired-badge']"
        )
        assert column_badge.text_content().strip() == "Retired"
        (question_badge,) = region.cssselect(
            "section[aria-labelledby='report-confusions-title'] tbody [data-testid='retired-badge']"
        )
        assert question_badge.text_content().strip() == "Retired"

    def test_a_retired_option_in_the_confusions_carries_a_retired_badge(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """A retired incorrect answer used to be listed in the confusions like a live one."""
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(
            cohort,
            _confusion(
                distractors=[("A straight line", 5, True), ("A circle", 2, False)],
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        chips = region.cssselect(
            "section[aria-labelledby='report-confusions-title'] tbody td:nth-child(3) .flex > *"
        )
        assert [
            bool(chip.cssselect("[data-testid='retired-badge']")) for chip in chips
        ] == [
            True,
            False,
        ]

    def test_a_retired_correct_option_in_the_confusions_carries_a_retired_badge(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """A retired correct option used to be listed like a live one."""
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(
            cohort,
            _confusion(
                correct_options=[
                    CorrectOption("A closed path", retired=True),
                    CorrectOption("An ellipse"),
                ],
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        chips = region.cssselect(
            "section[aria-labelledby='report-confusions-title'] tbody td:nth-child(2) .flex > *"
        )
        assert [
            bool(chip.cssselect("[data-testid='retired-badge']")) for chip in chips
        ] == [
            True,
            False,
        ]

    def test_a_retired_course_heading_carries_a_retired_badge(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """The summary heading named a retired course with no Retired badge."""
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(
                courses=[course_section(title="Astronomy", retired=True)]
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (badge,) = region.cssselect(
            "section[aria-labelledby='report-summary-title'] h4 [data-testid='retired-badge']"
        )
        assert badge.text_content().strip() == "Retired"

    def test_a_retired_course_section_states_the_date_its_progress_is_as_of(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(
                courses=[
                    course_section(
                        title="Astronomy",
                        retired=True,
                        retired_at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC),
                    )
                ]
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        section = region.cssselect("section[aria-labelledby='report-course-1-title']")[
            0
        ]
        assert "Progress as of 8 Dec 2026" in _visible_text(section)

    @pytest.mark.parametrize("has_quiz", [True, False])
    def test_the_quiz_footnote_shows_only_under_a_course_with_quiz_columns(
        self,
        logged_in_client: Callable[[AbstractBaseUser], Client],
        has_quiz: bool,
    ) -> None:
        """A retired course with no quiz columns still printed the quiz footnote."""
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        quizzes = (
            [
                QuizColumn(
                    form_id=uuid4(),
                    title="Quiz A",
                    abbreviation="QA",
                    pass_percentage=None,
                )
            ]
            if has_quiz
            else []
        )
        row = LearnerRow(
            learner_id=uuid4(),
            full_name="Ada Able",
            completion_percentage=50,
            has_any_progress=True,
            completed_item_count=1,
            total_item_count=2,
            last_completed_title=None,
            last_completed_at=None,
            quiz_cells={quiz.form_id: None for quiz in quizzes},
        )
        section = course_section(
            title="Astronomy",
            retired=True,
            quizzes=quizzes,
            learner_rows=[row],
            summary_tables=[
                SummaryTable(
                    quizzes=quizzes,
                    rows=[summary_row(row, quizzes)],
                    continued=False,
                )
            ],
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[section]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert ("quiz columns follow course order" in _visible_text(region)) is has_quiz

    def test_a_learner_who_finished_every_counted_item_of_a_retired_course_reads_complete(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        row = LearnerRow(
            learner_id=uuid4(),
            full_name="Ada Able",
            completion_percentage=100,
            has_any_progress=True,
            completed_item_count=4,
            total_item_count=4,
            last_completed_title=None,
            last_completed_at=None,
            quiz_cells={},
        )
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(
                courses=[
                    course_section(
                        title="Astronomy",
                        retired=True,
                        retired_at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC),
                        item_count=4,
                        learner_rows=[row],
                        summary_tables=[
                            SummaryTable(
                                quizzes=[], rows=[summary_row(row, [])], continued=False
                            )
                        ],
                    )
                ]
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        row_text = " ".join(region.cssselect("tbody tr")[0].text_content().split())
        assert "Complete" in row_text
        assert "4 of 4 items" in row_text

    def test_a_live_course_section_has_no_progress_as_of_line(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(courses=[course_section(title="Astronomy")]),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert "Progress as of" not in _visible_text(region)

    def test_a_live_quiz_column_carries_no_retired_badge(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_org_admin(cohort.organisation))
        _seed_report_cache(cohort, _confusion())

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert region.cssselect("[data-testid='retired-badge']") == []

    def test_a_learner_name_in_a_summary_row_links_to_the_learner_page(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        membership = CohortMembership.objects.get(
            cohort=cohort, learner__user__first_name="Ada"
        )
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (link,) = region.cssselect("tbody a")[:1]
        # The person link's visible text is the initials then the name.
        (name,) = link.xpath(".//span[not(@aria-hidden)]/span[1]")
        assert name.text_content().strip() == "Ada Able"
        assert "no-underline" in link.get("class").split()
        assert link.get("href").endswith(f"/learners/{membership.learner_id}")

    def test_the_summary_rows_carry_status_completion_and_the_items_count(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        first_row = " ".join(region.cssselect("tbody tr")[0].text_content().split())
        assert "Ada Able" in first_row
        assert "Complete" in first_row
        assert "1 of 1 item" in first_row
        assert "1 of 1 items" not in first_row

    def test_refresh_replaces_a_stale_cache_entry_with_fresh_figures(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))
        url = _body_url(cohort.organisation.slug, cohort.pk)
        cache.set(
            _cache_key(cohort.site_id, cohort.pk, "report"),
            cohort_report_data(cohort_size=0, median_completion=99),
        )

        stale = _body_region(client, url)
        fresh = _body_region(client, url, query="loaded=1&refresh=1")

        assert _at_a_glance(stale)["Median completion"] == "99%"
        assert _at_a_glance(fresh)["Median completion"] == "50%"

    def test_the_refresh_control_asks_for_a_regather_into_the_same_region(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (button,) = region.cssselect("button[hx-get]")
        assert button.get("hx-get").endswith("?loaded=1&refresh=1")
        assert button.get("hx-target") == f"#{region.get('id')}"
        assert button.get("hx-swap") == "outerHTML"

    def test_a_quiz_with_enough_respondents_shows_a_percentage(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(cohort, _confusion())

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert "67% of 12 learners" in text
        assert "A straight line \u00d75" in text
        assert "A closed path around a body" in text

    def test_a_quiz_with_few_respondents_shows_counts_not_a_percentage(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(
            cohort,
            _confusion(
                respondent_count=MIN_RESPONDENTS_FOR_PERCENTAGE - 1,
                wrong_count=3,
                show_percentage=False,
                wrong_percentage=None,
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert "3 of 9 learners" in text
        assert "%" not in text.split("Got it wrong")[-1]

    def test_a_quiz_with_one_respondent_says_learner_not_learners(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_report_cache(
            cohort,
            _confusion(
                respondent_count=1,
                wrong_count=1,
                show_percentage=False,
                wrong_percentage=None,
            ),
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert "1 of 1 learner" in text
        assert "1 of 1 learners" not in text

    def test_a_cohort_without_incorrect_answers_says_so(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert (
            "No quiz in this report has any incorrect answers to analyse."
            in region.text_content()
        )

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_a_cohort_over_the_limit_shows_the_message_and_no_tables(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert f"{cohort.name} has " in text
        assert "over the report's learner limit of 1, so it is not included." in text
        assert "REPORTS_MAX_LEARNERS" not in text
        assert region.cssselect("table") == []

    def test_quizzes_sharing_a_title_across_courses_are_headed_with_their_course(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_quizzes_by_course(
            cohort, {"Algebra": "Checkpoint", "Geometry": "Checkpoint"}
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert _confusion_headings(region) == [
            "Checkpoint (Algebra)",
            "Checkpoint (Geometry)",
        ]

    def test_a_quiz_with_a_unique_title_is_headed_by_the_title_alone(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        client = logged_in_client(_question_holder(cohort.organisation))
        _seed_quizzes_by_course(
            cohort, {"Algebra": "Algebra Checkpoint", "Geometry": "Geometry Checkpoint"}
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert _confusion_headings(region) == [
            "Algebra Checkpoint",
            "Geometry Checkpoint",
        ]

    def test_the_body_never_shows_wrong_answer_text(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert "Wrong answers" not in region.text_content()


_QUESTION_TEXT = "What is an orbit?"
_OPTION_TEXTS = ("A closed path around a body", "A straight line")


def _seed_quiz_with_a_wrong_answer(cohort: Cohort) -> QuizColumn:
    """Cache a report whose one quiz has a wrong answer, so a load needs no gather."""
    _seed_report_cache(cohort, _confusion())
    cached = cache.get(_cache_key(cohort.site_id, cohort.pk, "report"))
    (quiz,) = cached.courses[0].quizzes
    return cast(QuizColumn, quiz)


def _assert_no_question_text(text: str) -> None:
    assert _QUESTION_TEXT not in text
    assert all(option not in text for option in _OPTION_TEXTS)


@pytest.mark.django_db
class TestCohortReportQuestionDetail:
    @pytest.fixture(autouse=True)
    def _empty_cache(self) -> Iterator[None]:
        cache.clear()
        yield
        cache.clear()

    def test_a_holders_load_shows_the_confusions_and_writes_one_entry(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        quiz = _seed_quiz_with_a_wrong_answer(cohort)
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (entry,) = _question_views()
        assert _QUESTION_TEXT in region.text_content()
        assert (
            entry.target,
            entry.organisation,
            entry.details,
        ) == (
            cohort,
            cohort.organisation,
            {
                "surface": "cohort_report",
                "forms": [{"id": str(quiz.form_id), "title": "Orbit Quiz"}],
            },
        )

    def test_a_quiz_placed_in_two_courses_is_named_once_in_the_entry(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        quiz = _seed_quiz_with_a_wrong_answer(cohort)
        key = _cache_key(cohort.site_id, cohort.pk, "report")
        cached = cache.get(key)
        (section,) = cached.courses
        cache.set(
            key,
            dataclasses.replace(
                cached,
                courses=[section, dataclasses.replace(section, title="Navigation")],
            ),
        )
        client = logged_in_client(_question_holder(cohort.organisation))

        _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        (entry,) = _question_views()
        assert entry.details["forms"] == [
            {"id": str(quiz.form_id), "title": "Orbit Quiz"}
        ]

    def test_a_second_load_by_a_holder_writes_a_second_entry(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        client = logged_in_client(_question_holder(cohort.organisation))
        url = _body_url(cohort.organisation.slug, cohort.pk)
        _body_region(client, url)

        _body_region(client, url)

        assert len(_question_views()) == 2

    def test_a_refresh_by_a_holder_writes_an_entry(
        self,
        logged_in_client: Callable[[AbstractBaseUser], Client],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        cached = cache.get(_cache_key(cohort.site_id, cohort.pk, "report"))
        # A refresh regathers from the database, which holds no quiz here.
        monkeypatch.setattr(
            "freedom_ls.reports.screen_cache.gather_cohort_report_data",
            lambda *args, **kwargs: cached,
        )
        client = logged_in_client(_question_holder(cohort.organisation))
        url = _body_url(cohort.organisation.slug, cohort.pk)
        _body_region(client, url)

        _body_region(client, url, query="loaded=1&refresh=1")

        assert len(_question_views()) == 2

    def test_a_holders_load_of_a_cohort_without_incorrect_answers_writes_no_entry(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = _seeded_report_cohort()
        client = logged_in_client(_question_holder(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert (
            "No quiz in this report has any incorrect answers to analyse."
            in region.text_content()
        )
        assert _question_views() == []

    def test_a_non_holder_sees_the_hidden_note_and_the_scores_but_no_question_text(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert_plain_sentence(region, QUESTION_DETAIL_HIDDEN_NOTE)
        _assert_no_question_text(text)
        assert "Ada Able" in text
        assert f"{_LEARNER_PERCENTAGE}%" in text
        assert _question_views() == []

    def test_a_holders_plain_request_gets_the_javascript_note_and_no_entry(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        client = logged_in_client(_question_holder(cohort.organisation))

        response = client.get(
            f"{_body_url(cohort.organisation.slug, cohort.pk)}?loaded=1"
        )

        text = " ".join(response.content.decode().split())
        assert QUESTION_DETAIL_NEEDS_JAVASCRIPT_NOTE in text
        _assert_no_question_text(text)
        assert _question_views() == []

    def test_a_non_holder_after_a_holders_load_gets_no_question_text_from_the_cache(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        url = _body_url(cohort.organisation.slug, cohort.pk)
        holder_region = _body_region(
            logged_in_client(_question_holder(cohort.organisation)), url
        )

        region = _body_region(logged_in_client(_org_admin(cohort.organisation)), url)

        assert _QUESTION_TEXT in holder_region.text_content()
        _assert_no_question_text(region.text_content())

    def test_the_loaded_context_of_a_non_holder_has_no_confusions_in_any_section(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        request = RequestFactory().get("/x?loaded=1", HTTP_HX_REQUEST="true")
        request.user = _org_admin(cohort.organisation)
        panel = CohortReportBodyPanel(
            PanelContext(
                request=request,
                instance=cohort,
                base_url="/x",
                name="body",
                config=CohortConfig,
            )
        )

        data = cast(CohortReportData, panel.get_loaded_context()["data"])

        assert [section.confusions_by_quiz for section in data.courses] == [{}]

    def test_a_cohort_of_another_organisation_does_not_open_under_this_one(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        other = OrganisationFactory()
        client = logged_in_client(_question_holder(other))

        response = client.get(
            f"{_body_url(other.slug, cohort.pk)}?loaded=1", HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 404
        assert _question_views() == []

    def test_a_cohort_admin_role_alone_does_not_show_question_detail(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort = CohortFactory()
        _seed_quiz_with_a_wrong_answer(cohort)
        user = cast(User, UserFactory(staff=True))
        _grant(user, "cohort_admin", cohort)
        client = logged_in_client(user)

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert QUESTION_DETAIL_HIDDEN_NOTE in " ".join(region.text_content().split())
        assert _question_views() == []


_NEW_REPORTING_FILES = [
    "panels/cohort/report_panels.py",
    "panels/cohort/panels.py",
    "panels/dashboard/panels.py",
    "panels/learner/panels.py",
    "templates/educator_interface/panels/dashboard.html",
    "templates/educator_interface/panels/dashboard_region.html",
    "templates/educator_interface/panels/cohort_needs_attention_region.html",
    "templates/educator_interface/panels/cohort_report_downloads.html",
    "templates/educator_interface/panels/cohort_report_downloads_region.html",
    "templates/educator_interface/panels/cohort_report_body_region.html",
    "templates/educator_interface/panels/learner_courses.html",
    "templates/educator_interface/partials/learner_badges.html",
]


@pytest.mark.django_db
@pytest.mark.parametrize("relative_path", _NEW_REPORTING_FILES)
def test_reporting_surfaces_never_read_the_stored_progress_percentage(
    relative_path: str,
) -> None:
    """Figures are recomputed from progress rows, never read from the stored column."""
    source = (
        Path(freedom_ls.educator_interface.__file__).parent / relative_path
    ).read_text()

    assert "progress_percentage" not in source


@pytest.mark.django_db
def test_the_attention_card_names_a_nameless_learner_by_their_email(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    cohort = CohortFactory()
    CohortCourseRegistrationFactory(cohort=cohort, course=_course_with_topic())
    CohortMembershipFactory(
        cohort=cohort,
        learner__user=UserFactory(
            first_name="", last_name="", email="nameless@example.com"
        ),
    )
    client = logged_in_client(_org_admin(cohort.organisation))

    region = _attention_region(
        client, _attention_url(cohort.organisation.slug, cohort.pk)
    )

    (row,) = region.cssselect("li")
    assert [_visible_text(a) for a in row.cssselect("a")] == ["nameless@example.com"]


def _report_body_pictures(client: Client, cohort: Cohort) -> list[str]:
    region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))
    return [image.get("src") for image in region.cssselect("img[data-profile-picture]")]


@pytest.mark.django_db
class TestCohortReportBodyPictures:
    def test_the_attention_list_and_the_summary_table_show_the_learners_picture(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort = _flag_cohort()
        user = UserFactory(with_profile_picture=True)
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        client = logged_in_client(_org_admin(cohort.organisation))

        sources = _report_body_pictures(client, cohort)

        assert sources == [user.profile_picture_url] * 2

    def test_a_learner_without_a_picture_shows_initials_alone_in_both_places(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        cohort = _flag_cohort()
        _flagged_membership(cohort)
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert region.cssselect("img") == []
        assert len(region.cssselect("span[class*='panel-avatar-']")) == 2
        assert 'src="None"' not in lxml.html.tostring(region).decode()

    def test_a_row_whose_learner_cannot_be_resolved_shows_initials(
        self,
        logged_in_client: Callable[[User], Client],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A membership row cannot outlive its Learner, so the missing avatar is forced."""
        cohort = _flag_cohort()
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        monkeypatch.setattr(
            "freedom_ls.educator_interface.panels.cohort.report_panels.learner_avatars",
            lambda learner_ids: {},
        )

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        assert region.cssselect("img") == []
        assert len(region.cssselect("span[class*='panel-avatar-']")) == 2

    def test_more_learners_with_pictures_cost_no_more_queries(
        self,
        logged_in_client: Callable[[User], Client],
        django_assert_max_num_queries: DjangoAssertNumQueries,
    ) -> None:
        cohort = _flag_cohort()
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
        )
        client = logged_in_client(_org_admin(cohort.organisation))
        url = _body_url(cohort.organisation.slug, cohort.pk)
        with CaptureQueriesContext(connection) as one_row:
            _body_region(client, url)
        for _ in range(5):
            CohortMembershipFactory(
                cohort=cohort, learner__user=UserFactory(with_profile_picture=True)
            )
        cache.clear()

        with django_assert_max_num_queries(len(one_row.captured_queries)):
            sources = _report_body_pictures(client, cohort)

        assert len(sources) == 12


@pytest.mark.django_db
def test_needs_attention_card_renders_a_skeleton_that_fetches_its_body(
    staff_client: Client,
) -> None:
    cohort = CohortFactory(organisation=OrganisationFactory())

    document = _cohort_page(staff_client, cohort)

    (card,) = document.cssselect("section[data-panel='attention']")
    (region,) = card.cssselect("div[aria-busy='true']")
    (fetch,) = region.cssselect("[hx-trigger='load']")
    assert fetch.get("hx-get").endswith("/__panels/attention?loaded=1")


@pytest.mark.django_db
class TestFlagReasonsOnCohortSurfaces:
    def test_the_needs_attention_list_badges_each_flag_once_with_no_sentence(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort, _idle, _failed = cohort_with_idle_and_failed_learners()
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _attention_region(
            client, _attention_url(cohort.organisation.slug, cohort.pk)
        )

        text = " ".join(region.text_content().split())
        assert "Not started" in text
        assert "No recorded activity" not in text
        assert IDLE_REASON not in text
        assert "Failed most recent quiz" in text
        assert FAILED_QUIZ_REASON not in text

    def test_the_report_body_badges_each_flag_once_with_no_sentence(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        cohort, _idle, _failed = cohort_with_idle_and_failed_learners()
        client = logged_in_client(_org_admin(cohort.organisation))

        region = _body_region(client, _body_url(cohort.organisation.slug, cohort.pk))

        text = " ".join(region.text_content().split())
        assert "Not started" in text
        assert "No recorded activity" not in text
        assert IDLE_REASON not in text
        assert "Failed most recent quiz" in text
        assert FAILED_QUIZ_REASON not in text
