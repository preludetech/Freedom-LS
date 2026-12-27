import copy

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site
from django.template import engines
from django.test import Client, override_settings
from django.urls import reverse
from django.utils.html import escapejs

from freedom_ls.base.analytics_events import AnalyticsEventPayload
from freedom_ls.base.tests.stand_in_renders import (
    render_course_layout_page,
    render_page,
    request_with_session,
)
from freedom_ls.google_tag.context_processors import google_tag_config
from freedom_ls.tests.users import create_user_on

_PENDING_SIGN_UP: AnalyticsEventPayload = {
    "name": "sign_up",
    "params": {"method": "email"},
}
_SIGN_UP_SCRIPT = """gtag('event', 'sign_up', {"method": "email"})"""
_SIGN_UP_CONVERSION_SCRIPT = (
    f"{_SIGN_UP_SCRIPT}; gtag('event', 'conversion', "
    f"{{send_to: '{escapejs('AW-TEST/QAsignup')}'}});"
)


class TestGoogleTagConfig:
    @override_settings(
        GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST", GOOGLE_ADS_CONVERSION_ID="AW-TEST"
    )
    def test_configured_ids_and_denied_regions_reach_the_context(self) -> None:
        request = request_with_session()

        result = google_tag_config(request)

        assert result["google_analytics_measurement_id"] == "G-TEST"
        assert result["google_ads_conversion_id"] == "AW-TEST"
        # The snippet test below checks which codes the page carries.
        assert isinstance(result["consent_mode_denied_regions"], list)

    @override_settings(
        GOOGLE_ANALYTICS_MEASUREMENT_ID=None, GOOGLE_ADS_CONVERSION_ID=None
    )
    def test_unset_ids_reach_the_context_as_none(self) -> None:
        request = request_with_session()

        result = google_tag_config(request)

        assert result["google_analytics_measurement_id"] is None
        assert result["google_ads_conversion_id"] is None


@pytest.mark.django_db
class TestGoogleTagSnippetRendering:
    @override_settings(
        GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST", GOOGLE_ADS_CONVERSION_ID=None
    )
    def test_the_analytics_tag_loads_with_consent_denied_for_the_listed_regions(
        self, current_site: Site
    ) -> None:
        content = render_page(request_with_session())

        assert "googletagmanager.com/gtag/js?id=G-TEST" in content
        # The template escapes the ID for use inside a JS string literal, so a
        # hyphen in the ID (every real GA4 ID has one) is not literal here.
        assert f"gtag('config', '{escapejs('G-TEST')}'" in content
        assert "user_id" not in content
        assert "AW-" not in content
        start = content.index("gtag('consent', 'default', {")
        consent_call = content[start : content.index(");", start)]
        for storage in (
            "ad_storage",
            "ad_user_data",
            "ad_personalization",
            "analytics_storage",
        ):
            assert f"{storage}: 'denied'" in consent_call
        assert '"DE"' in consent_call
        assert '"ZA"' not in consent_call

    @override_settings(
        GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST", GOOGLE_ADS_CONVERSION_ID="AW-TEST"
    )
    def test_consent_default_then_the_analytics_and_ads_config_calls_render(
        self, current_site: Site
    ) -> None:
        content = render_page(request_with_session())

        consent_default = content.index("gtag('consent', 'default', {")
        analytics_config = content.index(f"gtag('config', '{escapejs('G-TEST')}'")
        ads_config = content.index(f"gtag('config', '{escapejs('AW-TEST')}');")
        assert consent_default < analytics_config < ads_config

    @override_settings(
        GOOGLE_ANALYTICS_MEASUREMENT_ID=None, GOOGLE_ADS_CONVERSION_ID="AW-TEST"
    )
    def test_nothing_renders_without_a_measurement_id(self, current_site: Site) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        # The Ads tag rides on the GA4 loader; alone it loads nothing.
        content = render_page(request)

        assert "googletagmanager.com" not in content
        assert "AW-" not in content
        assert "gtag('consent'" not in content
        assert "gtag('event'" not in content

    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_user_id_is_the_pk_for_a_logged_in_user(self, current_site: Site) -> None:
        user = create_user_on(current_site)
        request = request_with_session()
        request.user = user

        content = render_page(request)

        assert f"user_id: '{user.pk}'" in content
        script_start = content.index("gtag('config'")
        script_end = content.index("</script>", script_start)
        assert user.get_username() not in content[script_start:script_end]

    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_nothing_renders_and_event_stays_on_a_token_bearing_page(
        self, client: Client, current_site: Site
    ) -> None:
        session = client.session
        session["google_analytics_events"] = [_PENDING_SIGN_UP]
        session.save()

        response = client.get(reverse("account_confirm_email", args=["some-key"]))

        content = response.content.decode()
        assert "googletagmanager.com" not in content
        assert "gtag('event'" not in content
        assert client.session["google_analytics_events"] == [_PENDING_SIGN_UP]


_ADS_SETTINGS = {
    "GOOGLE_ANALYTICS_MEASUREMENT_ID": "G-TEST",
    "GOOGLE_ADS_CONVERSION_ID": "AW-TEST",
    "GOOGLE_ADS_CONVERSION_LABELS": {"sign_up": "QAsignup"},
}


@pytest.mark.django_db
class TestGoogleAdsConversionRendering:
    @override_settings(**_ADS_SETTINGS)
    def test_a_mapped_event_sends_the_conversion_in_the_same_script(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        content = render_page(request)

        assert _SIGN_UP_CONVERSION_SCRIPT in content

    @override_settings(**_ADS_SETTINGS)
    def test_an_unmapped_event_sends_no_conversion(self, current_site: Site) -> None:
        request = request_with_session(
            events=[{"name": "course_started", "params": {"course_slug": "algebra"}}]
        )

        content = render_page(request)

        assert (
            """gtag('event', 'course_started', {"course_slug": "algebra"})""" in content
        )
        assert "'conversion'" not in content

    @override_settings(**{**_ADS_SETTINGS, "GOOGLE_ADS_CONVERSION_ID": None})
    def test_without_a_conversion_id_the_event_is_sent_alone_and_leaves_the_session(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        content = render_page(request)

        assert _SIGN_UP_SCRIPT in content
        assert "'conversion'" not in content
        assert "google_analytics_events" not in request.session

    @override_settings(**_ADS_SETTINGS)
    def test_the_event_and_conversion_render_once_on_a_course_layout_page(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        content = render_course_layout_page(request)

        assert content.count(_SIGN_UP_SCRIPT) == 1
        assert content.count(_SIGN_UP_CONVERSION_SCRIPT) == 1

    @override_settings(**_ADS_SETTINGS)
    def test_a_course_layout_page_keeps_the_conversion_inside_interface_main(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        content = render_course_layout_page(request)

        assert content.index('id="interface-main"') < content.index(
            _SIGN_UP_CONVERSION_SCRIPT
        )

    @override_settings(
        **{**_ADS_SETTINGS, "GOOGLE_ADS_CONVERSION_LABELS": {"sign_up": "</script><b>"}}
    )
    def test_a_label_that_would_close_the_script_element_is_escaped(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[_PENDING_SIGN_UP])

        content = render_page(request)

        assert "</script><b>" not in content[content.index("gtag('event'") :]
        assert f"send_to: '{escapejs('AW-TEST/</script><b>')}'" in content


@pytest.mark.django_db
class TestGtagEventParameters:
    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_an_event_with_no_params_renders_an_empty_object(
        self, current_site: Site
    ) -> None:
        request = request_with_session(events=[{"name": "sign_up", "params": {}}])

        content = render_page(request)

        assert "gtag('event', 'sign_up', {})" in content

    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_a_value_that_would_close_the_script_element_is_escaped(
        self, current_site: Site
    ) -> None:
        request = request_with_session(
            events=[{"name": "generate_lead", "params": {"lead_form": "</script><b>"}}]
        )

        content = render_page(request)

        assert (
            """gtag('event', 'generate_lead', {"lead_form": """
            '"\\u003C/script\\u003E\\u003Cb\\u003E"})'
        ) in content


@pytest.mark.django_db
class TestGoogleAnalyticsContentGroup:
    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_a_page_passing_a_content_group_adds_it_to_the_config_call(
        self, current_site: Site
    ) -> None:
        landing_page = engines["django"].from_string(
            "{% extends '_base.html' %}"
            "{% block google_analytics %}"
            "{% include 'partials/google_analytics.html' "
            "with content_group='landing_page' %}"
            "{% endblock %}"
        )

        content = landing_page.render(
            {"analytics_enabled": True}, request_with_session()
        )

        assert (
            f"gtag('config', '{escapejs('G-TEST')}', {{ content_group: 'landing_page' }});"
            in content
        )

    @override_settings(GOOGLE_ANALYTICS_MEASUREMENT_ID="G-TEST")
    def test_the_content_group_sits_beside_user_id_for_a_logged_in_user(
        self, current_site: Site
    ) -> None:
        user = create_user_on(current_site)
        request = request_with_session()
        request.user = user
        landing_page = engines["django"].from_string(
            "{% extends '_base.html' %}"
            "{% block google_analytics %}"
            "{% include 'partials/google_analytics.html' "
            "with content_group='landing_page' %}"
            "{% endblock %}"
        )

        content = landing_page.render({"analytics_enabled": True}, request)

        assert f"{{ user_id: '{user.pk}', content_group: 'landing_page' }}" in content


@pytest.mark.django_db
class TestPagesWithoutGoogleTagInstalled:
    def test_pages_render_without_google_tag_installed(
        self, settings: SettingsWrapper, current_site: Site
    ) -> None:
        settings.INSTALLED_APPS = [
            app for app in settings.INSTALLED_APPS if app != "freedom_ls.google_tag"
        ]
        templates = copy.deepcopy(settings.TEMPLATES)
        templates[0]["OPTIONS"]["context_processors"] = [
            processor
            for processor in templates[0]["OPTIONS"]["context_processors"]
            if processor != "freedom_ls.google_tag.context_processors.google_tag_config"
        ]
        settings.TEMPLATES = templates
        settings.GOOGLE_ANALYTICS_MEASUREMENT_ID = "G-TEST"

        page = render_page(request_with_session(events=[_PENDING_SIGN_UP]))
        course_layout_page = render_course_layout_page(
            request_with_session(events=[_PENDING_SIGN_UP])
        )

        assert "gtag(" not in page
        assert "gtag(" not in course_layout_page
