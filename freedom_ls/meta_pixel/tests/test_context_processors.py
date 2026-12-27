from __future__ import annotations

import copy

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site
from django.test import RequestFactory, override_settings
from django.utils.html import escapejs

from freedom_ls.base.page_parts import use_page_parts
from freedom_ls.base.tests.analytics_fixtures import (
    STAND_IN_EVENTS_PART,
    emitted_events,
)
from freedom_ls.base.tests.stand_in_renders import (
    render_course_layout_page,
    render_page,
    request_with_session,
)
from freedom_ls.meta_pixel.context_processors import meta_pixel_config

_VISITOR_COUNTRY_SETTINGS = {
    "META_PIXEL_ID": "123",
    "VISITOR_COUNTRY_HEADER": "X-Visitor-Country",
}


class TestMetaPixelConfig:
    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_returns_the_configured_id_where_ad_pixels_are_allowed(self) -> None:
        request = RequestFactory().get("/", HTTP_X_VISITOR_COUNTRY="ZA")

        assert meta_pixel_config(request)["meta_pixel_id"] == "123"

    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_returns_none_where_ad_pixels_are_refused(self) -> None:
        request = RequestFactory().get("/", HTTP_X_VISITOR_COUNTRY="DE")

        assert meta_pixel_config(request)["meta_pixel_id"] is None

    @override_settings(META_PIXEL_ID=None, VISITOR_COUNTRY_HEADER="X-Visitor-Country")
    def test_returns_none_with_the_id_unset(self) -> None:
        request = RequestFactory().get("/", HTTP_X_VISITOR_COUNTRY="ZA")

        assert meta_pixel_config(request)["meta_pixel_id"] is None


@pytest.mark.django_db
class TestMetaPixelSnippetRendering:
    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_loader_renders_with_autoconfig_set_before_init_for_a_south_african_visitor(
        self, current_site: Site
    ) -> None:
        content = render_page(request_with_session(headers={"X-Visitor-Country": "ZA"}))

        assert "connect.facebook.net/en_US/fbevents.js" in content
        assert f"fbq('init', '{escapejs('123')}');" in content
        assert content.index("fbq('set', 'autoConfig'") < content.index("fbq('init'")

    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_nothing_renders_for_a_german_visitor(self, current_site: Site) -> None:
        content = render_page(request_with_session(headers={"X-Visitor-Country": "DE"}))

        assert "connect.facebook.net" not in content

    @override_settings(META_PIXEL_ID=None, VISITOR_COUNTRY_HEADER="X-Visitor-Country")
    def test_nothing_renders_with_the_id_unset(self, current_site: Site) -> None:
        content = render_page(request_with_session(headers={"X-Visitor-Country": "ZA"}))

        assert "connect.facebook.net" not in content


@pytest.mark.django_db
class TestMetaPixelEventsPartial:
    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_a_mapped_event_renders_its_meta_call(self, current_site: Site) -> None:
        request = request_with_session(
            events=[
                {"name": "course_registered", "params": {"course_slug": "algebra"}}
            ],
            headers={"X-Visitor-Country": "ZA"},
        )

        content = render_page(request)

        assert (
            """fbq('track', 'CompleteRegistration', {"course_slug": "algebra"}); """
            "document.currentScript.remove();"
        ) in content

    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_an_interest_registration_renders_no_meta_call(
        self, current_site: Site
    ) -> None:
        request = request_with_session(
            events=[
                {
                    "name": "course_access_requested",
                    "params": {"request_kind": "interest"},
                }
            ],
            headers={"X-Visitor-Country": "ZA"},
        )

        content = render_page(request)

        assert "SubmitApplication" not in content

    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_a_parameter_value_that_would_close_the_script_element_is_escaped(
        self, current_site: Site
    ) -> None:
        request = request_with_session(
            events=[{"name": "generate_lead", "params": {"lead_form": "</script><b>"}}],
            headers={"X-Visitor-Country": "ZA"},
        )

        content = render_page(request)

        assert (
            """fbq('track', 'Lead', {"lead_form": """
            '"\\u003C/script\\u003E\\u003Cb\\u003E"});'
        ) in content

    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_the_event_renders_once_on_a_course_layout_page(
        self, current_site: Site
    ) -> None:
        request = request_with_session(
            events=[{"name": "sign_up", "params": {"method": "email"}}],
            headers={"X-Visitor-Country": "ZA"},
        )

        content = render_course_layout_page(request)

        assert content.count("fbq('trackCustom', 'SignUp'") == 1


@pytest.mark.django_db
class TestPagesWithoutMetaPixelInstalled:
    @override_settings(**_VISITOR_COUNTRY_SETTINGS)
    def test_the_other_platforms_still_emit(
        self,
        settings: SettingsWrapper,
        current_site: Site,
        stand_in_analytics: None,
    ) -> None:
        settings.INSTALLED_APPS = [
            app for app in settings.INSTALLED_APPS if app != "freedom_ls.meta_pixel"
        ]
        templates = copy.deepcopy(settings.TEMPLATES)
        templates[0]["OPTIONS"]["context_processors"] = [
            processor
            for processor in templates[0]["OPTIONS"]["context_processors"]
            if processor != "freedom_ls.meta_pixel.context_processors.meta_pixel_config"
        ]
        settings.TEMPLATES = templates
        own_events = (
            "meta_pixel/partials/shell_analytics_events.html",
            "freedom_ls.meta_pixel",
        )
        own_head = (
            "meta_pixel/partials/shell_head_pixels.html",
            "freedom_ls.meta_pixel",
        )
        request = request_with_session(
            events=[{"name": "sign_up", "params": {"method": "email"}}],
            headers={"X-Visitor-Country": "ZA"},
        )

        with (
            use_page_parts("analytics_events", [own_events, STAND_IN_EVENTS_PART]),
            use_page_parts("head_pixels", [own_head]),
        ):
            content = render_page(request)

        assert "fbq(" not in content
        assert emitted_events(content) == [
            {"name": "sign_up", "params": {"method": "email"}}
        ]
