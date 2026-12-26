import pytest

from django.test import Client, RequestFactory, override_settings
from django.urls import ResolverMatch, resolve, reverse

from freedom_ls.deployment.context_processors import analytics_enabled, posthog_config
from freedom_ls.tests.app_guards import app_not_installed


class TestPosthogConfig:
    @override_settings(
        POSTHOG_API_KEY="phc_test123",  # pragma: allowlist secret
        POSTHOG_API_HOST="https://override.example.test",
    )
    def test_returns_the_configured_key_and_host(self) -> None:
        factory = RequestFactory()
        request = factory.get("/")

        result = posthog_config(request)

        assert result["posthog_api_key"] == "phc_test123"  # pragma: allowlist secret
        assert result["posthog_api_host"] == "https://override.example.test"


class TestAnalyticsEnabled:
    def test_true_for_an_ordinary_url_name(self) -> None:
        factory = RequestFactory()
        request = factory.get("/")
        request.resolver_match = resolve("/")

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is True

    def test_false_for_account_confirm_email(self) -> None:
        factory = RequestFactory()
        path = reverse("account_confirm_email", args=["some-key"])
        request = factory.get(path)
        request.resolver_match = resolve(path)

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is False

    def test_false_for_account_reset_password_from_key(self) -> None:
        factory = RequestFactory()
        path = reverse("account_reset_password_from_key", args=["some-uid", "some-key"])
        request = factory.get(path)
        request.resolver_match = resolve(path)

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is False

    def test_false_for_the_application_claim_link(self) -> None:
        factory = RequestFactory()
        request = factory.get("/applications/claim/some-token/")
        # Built by hand: the gate must hold whether or not course_applications
        # is installed, and the view name is what it keys on.
        request.resolver_match = ResolverMatch(
            lambda r: None,
            (),
            {},
            url_name="claim",
            app_names=["course_applications"],
            namespaces=["course_applications"],
        )

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is False

    @pytest.mark.skipif(
        app_not_installed("freedom_ls.public_profiles"),
        reason="freedom_ls.public_profiles not installed",
    )
    def test_false_for_a_page_with_a_name_in_its_address(self) -> None:
        factory = RequestFactory()
        path = reverse("public_profiles:profile", kwargs={"handle": "jane-smith"})
        request = factory.get(path)
        request.resolver_match = resolve(path)

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is False

    @pytest.mark.skipif(
        app_not_installed("freedom_ls.public_profiles"),
        reason="freedom_ls.public_profiles not installed",
    )
    def test_false_for_a_page_with_a_name_in_its_title(self) -> None:
        factory = RequestFactory()
        path = reverse("public_profiles:preview")
        request = factory.get(path)
        request.resolver_match = resolve(path)

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is False

    def test_true_for_an_unrelated_route_named_claim(self) -> None:
        factory = RequestFactory()
        request = factory.get("/claim/")
        request.resolver_match = ResolverMatch(
            lambda r: None, (), {}, url_name="claim", namespaces=["other"]
        )

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is True

    def test_true_when_resolver_match_is_none(self) -> None:
        factory = RequestFactory()
        request = factory.get("/some-unresolved-path/")

        result = analytics_enabled(request)

        assert result["analytics_enabled"] is True


@pytest.mark.django_db
class TestPosthogSnippetRendering:
    @override_settings(
        POSTHOG_API_KEY="phc_test",  # pragma: allowlist secret
        POSTHOG_API_HOST="https://example.test",
        POSTHOG_UI_HOST="https://ui.example.test",
    )
    def test_snippet_renders_with_the_configured_key_and_hosts(
        self, client: Client, mock_site_context: object
    ) -> None:
        response = client.get("/")

        content = response.content.decode()
        assert "posthog.init(" in content
        assert "https://example.test" in content
        assert "ui_host: 'https://ui.example.test'" in content

    @override_settings(POSTHOG_API_KEY=None)
    def test_snippet_absent_when_key_unset(
        self, client: Client, mock_site_context: object
    ) -> None:
        response = client.get("/")

        content = response.content.decode()
        assert "posthog.init(" not in content

    @override_settings(POSTHOG_API_KEY="phc_test")  # pragma: allowlist secret
    def test_snippet_absent_on_a_token_bearing_page(
        self, client: Client, mock_site_context: object
    ) -> None:
        response = client.get(reverse("account_confirm_email", args=["some-key"]))

        content = response.content.decode()
        assert "posthog.init(" not in content
