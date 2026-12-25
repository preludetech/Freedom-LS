import json
from datetime import timedelta
from unittest.mock import patch

import httpx
import pytest

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.tests.factories import SiteFactory
from freedom_ls.webhooks.delivery import (
    MAX_ATTEMPTS,
    _increment_failure_count_and_check_breaker,
    attempt_delivery,
    build_standard_request,
    build_transformed_request,
    build_webhook_headers,
    build_webhook_payload,
    calculate_next_retry,
    check_circuit_breaker,
)
from freedom_ls.webhooks.events import dispatch_event
from freedom_ls.webhooks.factories import (
    WebhookDeliveryFactory,
    WebhookEndpointFactory,
    WebhookEventFactory,
    WebhookSecretFactory,
)
from freedom_ls.webhooks.models import WebhookDelivery
from freedom_ls.webhooks.presets import WEBHOOK_PRESETS
from freedom_ls.webhooks.rendering import build_template_context


class TestBuildWebhookPayload:
    @pytest.mark.django_db
    def test_envelope_values(self, mock_site_context: object) -> None:
        event = WebhookEventFactory(
            event_type="course.completed",
            payload={"course_id": "xyz-789"},
        )
        result = build_webhook_payload(event)
        parsed = json.loads(result)
        assert parsed["type"] == "course.completed"
        assert parsed["data"] == {"course_id": "xyz-789"}
        assert parsed["id"] == str(event.pk)
        assert isinstance(parsed["timestamp"], str)
        # Should be ISO 8601 format ending with Z
        assert parsed["timestamp"].endswith("Z")


class TestBuildWebhookHeaders:
    @pytest.mark.django_db
    def test_builds_the_standard_webhook_headers(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory()
        event = WebhookEventFactory()
        body = build_webhook_payload(event)

        headers = build_webhook_headers(body, endpoint, event)

        assert headers["webhook-id"] == str(event.pk)
        assert headers["webhook-timestamp"].isdigit()
        assert headers["webhook-signature"].startswith("v1,")
        assert headers["Content-Type"] == "application/json"


class TestCalculateNextRetry:
    @pytest.mark.parametrize(
        ("attempt_count", "base_delay_seconds", "max_delay_seconds"),
        [
            (1, 60, 72),
            (2, 300, 360),
            (3, 1800, 2160),
            (4, 7200, 8640),
            (5, 43200, 51840),
        ],
        ids=[
            "attempt_1_uses_60s_base",
            "attempt_2_uses_300s_base",
            "attempt_3_uses_1800s_base",
            "attempt_4_uses_7200s_base",
            "attempt_5_uses_43200s_base",
        ],
    )
    def test_retry_delay_window(
        self,
        attempt_count: int,
        base_delay_seconds: int,
        max_delay_seconds: int,
    ) -> None:
        # Hard-coded oracle: 20% jitter on each documented retry delay.
        # Do NOT import RETRY_DELAYS here — re-deriving the bound from the
        # production constant re-introduces the tautology this test removed.
        result = calculate_next_retry(attempt_count)
        now = timezone.now()
        min_expected = now + timedelta(seconds=base_delay_seconds)
        max_expected = now + timedelta(seconds=max_delay_seconds)
        # 2-second slop for clock drift between calculate_next_retry() and
        # the timezone.now() above.
        assert (
            min_expected - timedelta(seconds=2)
            <= result
            <= max_expected + timedelta(seconds=2)
        )

    def test_jitter_adds_variability(self) -> None:
        # Run multiple times and check we don't always get the exact same result
        results = set()
        for _ in range(20):
            result = calculate_next_retry(1)
            # Round to seconds to detect meaningful variation
            results.add(int(result.timestamp()))
        # With 20% jitter on 60s, we should see at least some variation
        assert len(results) > 1


@pytest.mark.django_db
class TestCheckCircuitBreaker:
    def test_active_endpoint_proceeds(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(is_active=True)
        assert check_circuit_breaker(endpoint) is True

    def test_manually_disabled_endpoint_skips(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(is_active=False, disabled_at=None)
        assert check_circuit_breaker(endpoint) is False

    def test_circuit_broken_endpoint_skips_during_cooldown(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            is_active=True,
            disabled_at=timezone.now() - timedelta(minutes=30),
        )
        assert check_circuit_breaker(endpoint) is False

    def test_circuit_broken_endpoint_probes_after_cooldown(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            is_active=True,
            disabled_at=timezone.now() - timedelta(hours=1, minutes=1),
        )
        assert check_circuit_breaker(endpoint) is True

    def test_user_disabled_with_expired_cooldown_still_returns_false(
        self, mock_site_context: object
    ) -> None:
        """User-disabled endpoints stay disabled even if cooldown has expired."""
        endpoint = WebhookEndpointFactory(
            is_active=False,
            disabled_at=timezone.now() - timedelta(hours=2),
        )
        assert check_circuit_breaker(endpoint) is False


@pytest.mark.django_db
class TestIncrementFailureCountAndCheckBreaker:
    def test_does_not_trip_below_threshold(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(failure_count=3, is_active=True)
        _increment_failure_count_and_check_breaker(endpoint)
        endpoint.refresh_from_db()
        assert endpoint.failure_count == 4
        assert endpoint.is_active is True
        assert endpoint.disabled_at is None

    def test_trips_at_threshold(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(failure_count=4, is_active=True)
        _increment_failure_count_and_check_breaker(endpoint)
        endpoint.refresh_from_db()
        assert endpoint.failure_count == 5
        assert endpoint.is_active is True
        assert endpoint.disabled_at is not None


@pytest.mark.django_db
class TestAttemptDelivery:
    def test_success_records_the_response_and_resets_the_circuit_breaker(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            failure_count=4,
            disabled_at=timezone.now() - timedelta(hours=2),
            is_active=True,
        )
        delivery = WebhookDeliveryFactory(endpoint=endpoint)

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        mock_request.assert_called_once()
        assert mock_request.call_args.kwargs["method"] == "POST"
        headers = mock_request.call_args.kwargs["headers"]
        assert headers["Content-Type"] == "application/json"

        delivery.refresh_from_db()
        assert delivery.status == "success"
        assert delivery.attempt_count == 1
        assert delivery.last_status_code == 200
        assert delivery.last_attempt_at is not None
        assert delivery.last_latency_ms is not None

        endpoint.refresh_from_db()
        assert endpoint.failure_count == 0
        assert endpoint.disabled_at is None
        assert endpoint.is_active is True

    def test_4xx_fails_permanently_and_counts_against_the_endpoint(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(failure_count=4)
        delivery = WebhookDeliveryFactory(endpoint=endpoint)

        mock_response = httpx.Response(
            status_code=400,
            content=b"Bad Request",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "permanent_failure"
        assert delivery.attempt_count == 1
        assert delivery.last_status_code == 400

        endpoint.refresh_from_db()
        assert endpoint.failure_count == 5
        assert endpoint.is_active is True
        assert endpoint.disabled_at is not None

    def test_429_schedules_a_retry_after_the_delay_the_response_names(
        self, mock_site_context: object
    ) -> None:
        delivery = WebhookDeliveryFactory()

        mock_response = httpx.Response(
            status_code=429,
            content=b"Too Many Requests",
            headers={"Retry-After": "120"},
            request=httpx.Request("POST", delivery.endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "failed"
        assert delivery.attempt_count == 1
        assert delivery.last_status_code == 429
        now = timezone.now()
        expected_min = now + timedelta(seconds=118)
        expected_max = now + timedelta(seconds=122)
        assert expected_min <= delivery.next_retry_at <= expected_max

    def test_5xx_schedules_a_retry_and_counts_against_the_endpoint(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(failure_count=4)
        delivery = WebhookDeliveryFactory(endpoint=endpoint)

        mock_response = httpx.Response(
            status_code=500,
            content=b"Internal Server Error",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "failed"
        assert delivery.attempt_count == 1
        assert delivery.next_retry_at is not None

        endpoint.refresh_from_db()
        assert endpoint.failure_count == 5
        assert endpoint.is_active is True
        assert endpoint.disabled_at is not None

    def test_timeout_schedules_retry(self, mock_site_context: object) -> None:
        delivery = WebhookDeliveryFactory()

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            side_effect=httpx.TimeoutException("timed out"),
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "failed"
        assert delivery.attempt_count == 1
        assert delivery.next_retry_at is not None
        assert delivery.last_status_code is None

        delivery.endpoint.refresh_from_db()
        assert delivery.endpoint.failure_count == 1

    def test_connection_error_schedules_retry(self, mock_site_context: object) -> None:
        delivery = WebhookDeliveryFactory()

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            side_effect=httpx.ConnectError("connection refused"),
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "failed"
        assert delivery.attempt_count == 1
        assert delivery.next_retry_at is not None

    def test_max_attempts_marks_dead_letter(self, mock_site_context: object) -> None:
        delivery = WebhookDeliveryFactory(attempt_count=MAX_ATTEMPTS - 1)

        mock_response = httpx.Response(
            status_code=500,
            content=b"Internal Server Error",
            request=httpx.Request("POST", delivery.endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "dead_letter"
        assert delivery.attempt_count == MAX_ATTEMPTS
        assert delivery.next_retry_at is None

    def test_success_does_not_reenable_user_disabled_endpoint(
        self, mock_site_context: object
    ) -> None:
        """Success on a user-disabled endpoint should not re-enable it."""
        endpoint = WebhookEndpointFactory(
            failure_count=3,
            disabled_at=None,
            is_active=False,
        )
        delivery = WebhookDeliveryFactory(endpoint=endpoint)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            attempt_delivery(delivery)

        endpoint.refresh_from_db()
        assert endpoint.failure_count == 0
        assert endpoint.disabled_at is None
        assert endpoint.is_active is False


@pytest.mark.django_db
class TestAttemptDeliveryWithTransformation:
    """Tests for attempt_delivery with transformed endpoints."""

    def test_sends_the_endpoints_method_content_type_and_rendered_body(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"custom": "{{ event.type }}"}',
            content_type="application/xml",
            http_method="PUT",
            auth_type="none",
        )
        event = WebhookEventFactory(event_type="user.signed_up")
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("PUT", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        delivery.refresh_from_db()
        assert delivery.status == "success"
        sent = mock_request.call_args.kwargs
        assert sent["method"] == "PUT"
        assert sent["headers"]["Content-Type"] == "application/xml"
        assert json.loads(sent["content"]) == {"custom": "user.signed_up"}

    def test_rendered_headers_are_added_and_override_the_defaults(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template="body content",
            headers_template='{"X-Custom": "my-value", "Content-Type": "text/html"}',
            content_type="text/plain",
            http_method="POST",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        headers = mock_request.call_args.kwargs["headers"]
        assert headers["X-Custom"] == "my-value"
        assert headers["Content-Type"] == "text/html"

    def test_body_template_render_failure_marks_delivery_failed(
        self, mock_site_context: object
    ) -> None:
        """Template rendering failure marks delivery as failed with error message."""
        endpoint = WebhookEndpointFactory(
            body_template="{{ undefined_variable }}",
            content_type="application/json",
            http_method="POST",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            attempt_delivery(delivery)
            # No HTTP request should have been made
            mock_request.assert_not_called()

        delivery.refresh_from_db()
        assert delivery.status == "permanent_failure"
        assert delivery.last_response_error_message != ""
        assert "undefined_variable" in delivery.last_response_error_message.lower()

    def test_headers_template_render_failure_marks_delivery_failed(
        self, mock_site_context: object
    ) -> None:
        """Headers template rendering failure marks delivery as failed."""
        endpoint = WebhookEndpointFactory(
            body_template="valid body",
            headers_template="{{ undefined_header_var }}",
            content_type="text/plain",
            http_method="POST",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            attempt_delivery(delivery)
            mock_request.assert_not_called()

        delivery.refresh_from_db()
        assert delivery.status == "permanent_failure"
        assert delivery.last_response_error_message != ""

    def test_headers_template_invalid_json_marks_delivery_failed(
        self, mock_site_context: object
    ) -> None:
        """Headers template that renders to invalid JSON marks delivery as failed."""
        endpoint = WebhookEndpointFactory(
            body_template="valid body",
            headers_template="not json at all",
            content_type="text/plain",
            http_method="POST",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            attempt_delivery(delivery)
            mock_request.assert_not_called()

        delivery.refresh_from_db()
        assert delivery.status == "permanent_failure"
        assert delivery.last_response_error_message != ""

    def test_auth_type_signing_includes_hmac_headers(
        self, mock_site_context: object
    ) -> None:
        """auth_type=signing adds HMAC signature headers even with transformation."""
        endpoint = WebhookEndpointFactory(
            body_template='{"data": "test"}',
            http_method="POST",
            content_type="application/json",
            auth_type="signing",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        headers = mock_request.call_args.kwargs["headers"]
        assert "webhook-id" in headers
        assert "webhook-timestamp" in headers
        assert "webhook-signature" in headers

    def test_auth_type_none_excludes_hmac_headers(
        self, mock_site_context: object
    ) -> None:
        """auth_type=none does not add HMAC signature headers."""
        endpoint = WebhookEndpointFactory(
            body_template='{"data": "test"}',
            http_method="POST",
            content_type="application/json",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        headers = mock_request.call_args.kwargs["headers"]
        assert "webhook-id" not in headers
        assert "webhook-timestamp" not in headers
        assert "webhook-signature" not in headers

    def test_json_content_type_with_invalid_json_body_still_proceeds(
        self, mock_site_context: object
    ) -> None:
        """Delivery proceeds even if body is not valid JSON despite json content type."""
        endpoint = WebhookEndpointFactory(
            body_template="not valid json {{ event.type }}",
            http_method="POST",
            content_type="application/json",
            auth_type="none",
        )
        event = WebhookEventFactory(event_type="user.signed_up")
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        # Request was made despite invalid JSON body
        mock_request.assert_called_once()
        delivery.refresh_from_db()
        assert delivery.status == "success"

    def test_transformation_with_secrets_in_headers(
        self, mock_site_context: object
    ) -> None:
        """Transformed endpoint can use secrets in headers_template."""
        site = mock_site_context
        WebhookSecretFactory(name="api_key", encrypted_value="secret-123", site=site)

        endpoint = WebhookEndpointFactory(
            body_template='{"msg": "hello"}',
            headers_template='{"Authorization": "Bearer {{ secrets.api_key }}"}',
            content_type="application/json",
            http_method="POST",
            auth_type="none",
        )
        event = WebhookEventFactory()
        delivery = WebhookDeliveryFactory(endpoint=endpoint, event=event)

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ) as mock_request:
            attempt_delivery(delivery)

        headers = mock_request.call_args.kwargs["headers"]
        assert headers["Authorization"] == "Bearer secret-123"


@pytest.mark.django_db
class TestBuildStandardRequest:
    """Tests for build_standard_request helper."""

    def test_posts_the_json_envelope(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory()
        event = WebhookEventFactory(event_type="test.event")

        method, body, headers = build_standard_request(endpoint, event)

        assert method == "POST"
        assert headers["Content-Type"] == "application/json"
        assert json.loads(body)["type"] == "test.event"


@pytest.mark.django_db
class TestBuildTransformedRequest:
    """Tests for build_transformed_request helper."""

    def test_uses_the_endpoints_method_and_renders_its_body(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }}"}',
            http_method="PATCH",
            content_type="application/json",
            auth_type="none",
        )
        event = WebhookEventFactory(event_type="course.completed")

        method, body, _headers = build_transformed_request(endpoint, event)

        assert method == "PATCH"
        assert json.loads(body)["event"] == "course.completed"

    def test_unset_method_and_content_type_default_to_a_json_post(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template="body",
            http_method="",
            content_type="",
            auth_type="none",
        )
        event = WebhookEventFactory()

        method, _body, headers = build_transformed_request(endpoint, event)

        assert method == "POST"
        assert headers["Content-Type"] == "application/json"


@pytest.mark.django_db
class TestBrevoPresetIntegration:
    """Full flow: Brevo preset endpoint fires event, delivery uses transformed format."""

    def test_brevo_preset_delivery_sends_transformed_payload(
        self, mock_site_context: Site
    ) -> None:
        site = mock_site_context
        preset = WEBHOOK_PRESETS["brevo-create-contact"]

        # Create the secrets that Brevo create-contact template references
        WebhookSecretFactory(
            name="brevo_api_key",
            encrypted_value="xkeysib-test-api-key-123",
            site=site,
        )
        WebhookSecretFactory(
            name="brevo_list_id",
            encrypted_value="6",
            site=site,
        )

        # Create endpoint configured with the Brevo preset
        endpoint = WebhookEndpointFactory(
            url=preset.default_url,
            event_types=["user.signed_up"],
            http_method=preset.http_method,
            content_type=preset.content_type,
            headers_template=preset.headers_template,
            body_template=preset.body_template,
            preset_slug=preset.slug,
            auth_type="none",
        )

        # Create the event
        event = WebhookEventFactory(
            event_type="user.signed_up",
            payload={
                "user_id": "abc-123",
                "user_email": "learner@example.com",
                "first_name": "Jane",
                "last_name": "Doe",
            },
        )

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"id": 1}',
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ) as mock_request:
            dispatch_event(str(event.pk), site.pk)

        # Verify a delivery was created and succeeded
        assert WebhookDelivery.objects.count() == 1
        delivery = WebhookDelivery.objects.first()
        assert delivery is not None
        assert delivery.status == "success"

        # Verify the HTTP request used the Brevo-transformed format
        mock_request.assert_called_once()
        call_kwargs = mock_request.call_args.kwargs

        # Method should be POST (Brevo preset)
        assert call_kwargs["method"] == "POST"

        # URL should be the Brevo API endpoint
        assert call_kwargs["url"] == preset.default_url

        # Headers should include the Brevo API key from secrets
        headers = call_kwargs["headers"]
        assert headers["api-key"] == "xkeysib-test-api-key-123"
        assert headers["accept"] == "application/json"
        assert headers["Content-Type"] == "application/json"

        # Body should be the Brevo-transformed payload
        body = json.loads(call_kwargs["content"])
        assert body["email"] == "learner@example.com"
        assert body["attributes"]["FNAME"] == "Jane"
        assert body["attributes"]["LNAME"] == "Doe"
        assert body["listIds"] == [6]
        assert body["updateEnabled"] is True

        # auth_type=none means no HMAC headers
        assert "webhook-signature" not in headers

    def test_brevo_preset_delivery_missing_secret_fails(
        self, mock_site_context: Site
    ) -> None:
        """When the required secrets are missing, template rendering fails."""
        site = mock_site_context
        preset = WEBHOOK_PRESETS["brevo-create-contact"]

        # No secrets created -- template will fail on rendering
        WebhookEndpointFactory(
            url=preset.default_url,
            event_types=["user.signed_up"],
            http_method=preset.http_method,
            content_type=preset.content_type,
            headers_template=preset.headers_template,
            body_template=preset.body_template,
            preset_slug=preset.slug,
            auth_type="none",
        )

        event = WebhookEventFactory(
            event_type="user.signed_up",
            payload={
                "user_id": "abc-123",
                "user_email": "test@example.com",
                "first_name": "Jane",
                "last_name": "Doe",
            },
        )

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            dispatch_event(str(event.pk), site.pk)
            # No HTTP request should be made -- template rendering fails
            mock_request.assert_not_called()

        delivery = WebhookDelivery.objects.first()
        assert delivery is not None
        assert delivery.status == "permanent_failure"
        assert (
            "template rendering failed" in delivery.last_response_error_message.lower()
        )


@pytest.mark.django_db
class TestStandardWebhookIntegration:
    """Full flow: standard endpoint fires event, delivery uses standard webhook format."""

    def test_standard_endpoint_delivers_with_hmac_envelope(
        self, mock_site_context: Site
    ) -> None:
        site = mock_site_context

        # Regular endpoint -- no transformation fields
        endpoint = WebhookEndpointFactory(
            event_types=["user.signed_up"],
            is_active=True,
        )

        event = WebhookEventFactory(
            event_type="user.signed_up",
            payload={"user_id": "abc-123"},
        )

        mock_response = httpx.Response(
            status_code=200,
            content=b"OK",
            request=httpx.Request("POST", endpoint.url),
        )

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request",
            return_value=mock_response,
        ) as mock_request:
            dispatch_event(str(event.pk), site.pk)

        # Verify delivery created and succeeded
        assert WebhookDelivery.objects.count() == 1
        delivery = WebhookDelivery.objects.first()
        assert delivery is not None
        assert delivery.status == "success"

        # Verify the standard format
        mock_request.assert_called_once()
        call_kwargs = mock_request.call_args.kwargs

        assert call_kwargs["method"] == "POST"
        assert call_kwargs["headers"]["Content-Type"] == "application/json"

        # Standard envelope body
        body = json.loads(call_kwargs["content"])
        assert body["type"] == "user.signed_up"
        assert body["data"] == {"user_id": "abc-123"}
        assert body["id"] == str(event.pk)
        assert "timestamp" in body

        # HMAC signing headers present
        headers = call_kwargs["headers"]
        assert "webhook-id" in headers
        assert "webhook-timestamp" in headers
        assert "webhook-signature" in headers
        assert headers["webhook-signature"].startswith("v1,")


@pytest.mark.django_db
class TestSiteIsolation:
    """Secrets from site A must not be accessible by endpoints from site B."""

    def test_build_template_context_returns_only_own_site_secrets(
        self, mock_site_context: Site
    ) -> None:
        """build_template_context filters secrets by site_id.

        In production, this runs in a background task without a request context.
        We simulate that by clearing thread locals before calling it.
        """
        from freedom_ls.site_aware_models.models import _thread_locals

        site_a = mock_site_context

        # Create a secret for site A
        WebhookSecretFactory(
            name="site_a_key",
            encrypted_value="secret-a-value",
            site=site_a,
        )

        # Create a different site and a secret for it
        site_b = SiteFactory(name="SiteB", domain="siteb.example.com")
        WebhookSecretFactory(
            name="site_b_key",
            encrypted_value="secret-b-value",
            site=site_b,
        )

        event = WebhookEventFactory(event_type="user.signed_up")

        # Clear request context to simulate background task environment
        old_request = getattr(_thread_locals, "request", None)
        delattr(_thread_locals, "request")
        try:
            # Build context for site A -- should only see site A's secrets
            context_a = build_template_context(event, site_a.pk)
            secrets_a = context_a["secrets"]
            assert isinstance(secrets_a, dict)
            assert "site_a_key" in secrets_a
            assert "site_b_key" not in secrets_a

            # Build context for site B -- should only see site B's secrets
            context_b = build_template_context(event, site_b.pk)
            secrets_b = context_b["secrets"]
            assert isinstance(secrets_b, dict)
            assert "site_b_key" in secrets_b
            assert "site_a_key" not in secrets_b
        finally:
            _thread_locals.request = old_request
