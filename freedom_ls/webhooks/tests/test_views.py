import json
from unittest.mock import patch

import httpx
import pytest
from lxml import html

from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.tests.users import create_user_on
from freedom_ls.webhooks.factories import WebhookEndpointFactory, WebhookSecretFactory
from freedom_ls.webhooks.models import WebhookDelivery, WebhookEvent


@pytest.fixture
def admin_user(mock_site_context: Site) -> object:
    """Create a superuser for admin access."""
    return create_user_on(mock_site_context, is_staff=True, is_superuser=True)


@pytest.fixture
def regular_user(mock_site_context: Site) -> object:
    """Create a non-staff user."""
    return create_user_on(mock_site_context)


def _send_test_form_url(endpoint_pk: object) -> str:
    return reverse(
        "admin:freedom_ls_webhooks_webhookendpoint_send_test_form",
        args=[endpoint_pk],
    )


def _send_test_result_url(endpoint_pk: object) -> str:
    return reverse(
        "admin:freedom_ls_webhooks_webhookendpoint_send_test_result",
        args=[endpoint_pk],
    )


@pytest.mark.django_db
class TestSendTestFormView:
    def test_renders_the_form_offering_every_event_type_in_the_admin_shell(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        endpoint = WebhookEndpointFactory(event_types=["user.signed_up"])
        client.force_login(admin_user)

        response = client.get(_send_test_form_url(endpoint.pk))

        assert response.status_code == 200
        assert response.context["endpoint"] == endpoint
        # Every event type is offered, not only the subscribed one.
        choice_codes = [
            code for code, _ in response.context["form"].fields["event_type"].choices
        ]
        assert "course.completed" in choice_codes
        assert "registration.added" in choice_codes
        content = response.content.decode()
        assert "user.signed_up" in content
        assert "course.completed" in content
        assert "registration.added" in content
        assert response.context["is_nav_sidebar_enabled"] is True
        assert 'id="nav-sidebar"' in content
        # The admin header already emits the page's h1; a second one in the
        # content block reads as the title printed twice. Unfold's hidden
        # shortcuts dialog carries its own h1, which is not page content.
        page_h1s = html.fromstring(response.content).xpath(
            "//h1[not(ancestor::*[@x-show='shortcutsOpen'])]"
        )
        assert len(page_h1s) == 1

    def test_non_admin_cannot_access(
        self, regular_user: object, mock_site_context: object, client: object
    ) -> None:
        """Non-admin users should be redirected (permission denied)."""
        endpoint = WebhookEndpointFactory()
        client.force_login(regular_user)
        response = client.get(_send_test_form_url(endpoint.pk))
        assert response.status_code == 302  # Redirect to login
        # Sharpen: the redirect should target an admin login URL, not some
        # other view. Using "/login" keeps this implementation-agnostic
        # across LOGIN_URL changes while still catching mis-targeted redirects.
        assert "/login" in response.url

    def test_anonymous_user_cannot_access(
        self, mock_site_context: object, client: object
    ) -> None:
        """Anonymous users should be redirected."""
        endpoint = WebhookEndpointFactory()
        response = client.get(_send_test_form_url(endpoint.pk))
        assert response.status_code == 302
        assert "/login" in response.url


@pytest.mark.django_db
class TestSendTestResultView:
    def test_sends_a_sample_event_and_shows_the_request_and_response(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            event_types=["user.signed_up"],
            body_template="",
        )
        client.force_login(admin_user)

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ):
            response = client.post(
                _send_test_result_url(endpoint.pk),
                data={"event_type": "user.signed_up"},
            )

        assert response.status_code == 200

        event = WebhookEvent.objects.get()
        assert event.site_id == endpoint.site_id
        assert event.payload["_test"] is True
        assert event.payload["user_id"] == "sample-uuid-1234"
        assert event.payload["user_email"] == "test@example.com"

        delivery = WebhookDelivery.objects.get()
        assert delivery.endpoint_url == endpoint.url
        assert response.context["delivery"].pk == delivery.pk
        assert response.context["delivery"].last_status_code == 200

        content = response.content.decode()
        assert endpoint.url in content
        assert "webhook-id" in content
        assert "webhook-signature" in content
        assert response.context["is_nav_sidebar_enabled"] is True
        assert 'id="nav-sidebar"' in content
        # The admin header already emits the page's h1; a second one in the
        # content block reads as the title printed twice. Unfold's hidden
        # shortcuts dialog carries its own h1, which is not page content.
        page_h1s = html.fromstring(response.content).xpath(
            "//h1[not(ancestor::*[@x-show='shortcutsOpen'])]"
        )
        assert len(page_h1s) == 1

    def test_transformed_endpoint_shows_rendered_preview(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        """Transformed endpoints should show a rendered request preview."""
        endpoint = WebhookEndpointFactory(
            event_types=["user.signed_up"],
            http_method="POST",
            content_type="application/json",
            body_template='{"user": "{{ event.data.user_email }}"}',
            auth_type="none",
        )
        client.force_login(admin_user)

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ):
            response = client.post(
                _send_test_result_url(endpoint.pk),
                data={"event_type": "user.signed_up"},
            )

        body = json.loads(response.context["request_preview"]["body"])
        assert body == {"user": "test@example.com"}
        assert endpoint.url in response.content.decode()

    def test_transformed_endpoint_masks_secrets_in_preview(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        """Secrets in rendered headers should be masked in the preview."""
        WebhookSecretFactory(
            name="api_key",
            encrypted_value="super-secret-key-1234",
        )
        endpoint = WebhookEndpointFactory(
            event_types=["user.signed_up"],
            http_method="POST",
            content_type="application/json",
            headers_template='{"Authorization": "Bearer {{ secrets.api_key }}"}',
            body_template='{"user": "{{ event.data.user_email }}"}',
            auth_type="none",
        )
        client.force_login(admin_user)

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ):
            response = client.post(
                _send_test_result_url(endpoint.pk),
                data={"event_type": "user.signed_up"},
            )

        content = response.content.decode()
        # The actual secret value should NOT appear
        assert "super-secret-key-1234" not in content
        # The masked version should appear
        assert "1234" in content

    def test_transformed_endpoint_masks_secrets_in_body(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        """Secrets embedded in the rendered body should be masked in the preview."""
        WebhookSecretFactory(
            name="api_key",
            encrypted_value="super-secret-key-1234",
        )
        endpoint = WebhookEndpointFactory(
            event_types=["user.signed_up"],
            http_method="POST",
            content_type="application/json",
            body_template='{"token": "{{ secrets.api_key }}"}',
            auth_type="none",
        )
        client.force_login(admin_user)

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ):
            response = client.post(
                _send_test_result_url(endpoint.pk),
                data={"event_type": "user.signed_up"},
            )

        content = response.content.decode()
        # The actual secret value should NOT appear in the body
        assert "super-secret-key-1234" not in content
        # The masked version should appear
        assert "1234" in content

    def test_non_admin_cannot_access(
        self, regular_user: object, mock_site_context: object, client: object
    ) -> None:
        """Non-admin users should be denied access to the result view."""
        endpoint = WebhookEndpointFactory()
        client.force_login(regular_user)
        response = client.post(
            _send_test_result_url(endpoint.pk),
            data={"event_type": "user.signed_up"},
        )
        assert response.status_code == 302
        assert "/login" in response.url
        # Rejection must happen before any event/delivery is recorded.
        assert WebhookEvent.objects.count() == 0
        assert WebhookDelivery.objects.count() == 0

    def test_invalid_event_type_returns_400(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        """Unknown event_type should be rejected by validate_event_type."""
        endpoint = WebhookEndpointFactory(event_types=["user.signed_up"])
        client.force_login(admin_user)
        response = client.post(
            _send_test_result_url(endpoint.pk),
            data={"event_type": "definitely.not.a.real.event"},
        )
        assert response.status_code == 400
        # No event/delivery should be created on rejection.
        assert WebhookEvent.objects.count() == 0
        assert WebhookDelivery.objects.count() == 0

    def test_get_request_not_allowed(
        self, admin_user: object, mock_site_context: object, client: object
    ) -> None:
        """Result view should only accept POST requests."""
        endpoint = WebhookEndpointFactory()
        client.force_login(admin_user)

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            response = client.get(_send_test_result_url(endpoint.pk))

        assert response.status_code == 405
        mock_request.assert_not_called()
        assert WebhookEvent.objects.count() == 0
        assert WebhookDelivery.objects.count() == 0
