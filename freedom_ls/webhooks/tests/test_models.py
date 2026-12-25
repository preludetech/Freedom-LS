from unittest.mock import patch

import pytest

from django.core.exceptions import ValidationError
from django.db import IntegrityError

from freedom_ls.webhooks.factories import (
    WebhookDeliveryFactory,
    WebhookEndpointFactory,
    WebhookSecretFactory,
)


def _refusal_codes(error: ValidationError) -> dict[str, list[str]]:
    """The fields a validation error refuses, each with its error codes."""
    return {
        field: [item.code for item in errors]
        for field, errors in error.error_dict.items()
    }


@pytest.mark.django_db
class TestWebhookEndpoint:
    def test_secret_auto_generated_on_save(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory()
        assert endpoint.secret
        # Secret should not change on subsequent saves
        original_secret = endpoint.secret
        endpoint.save()
        assert endpoint.secret == original_secret

    def test_clean_https_not_enforced_in_debug(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(url="http://example.com/webhook")
        # Should not raise
        endpoint.clean()

    def test_clean_http_url_rejected_in_production(
        self, mock_site_context: object, settings: object
    ) -> None:
        """HTTP URLs are rejected in production — HTTPS is required."""
        settings.DEBUG = False
        endpoint = WebhookEndpointFactory(url="http://example.com/webhook")
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"url": ["https_required"]}

    def test_secret_longer_than_64_chars_stored_without_truncation(
        self, mock_site_context: object
    ) -> None:
        """Issue #9: secrets up to 65 chars should be stored without truncation."""
        long_secret = "a" * 65
        with patch(
            "freedom_ls.webhooks.models.secrets.token_urlsafe", return_value=long_secret
        ):
            endpoint = WebhookEndpointFactory()
        endpoint.refresh_from_db()
        assert endpoint.secret == long_secret

    def test_clean_empty_event_types_passes(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(event_types=[])
        # Should not raise
        endpoint.clean()

    # --- Step 3a: has_transformation property ---

    def test_has_transformation_false_when_body_template_is_none(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(body_template="")
        assert endpoint.has_transformation is False

    def test_has_transformation_false_when_body_template_is_empty(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(body_template="")
        assert endpoint.has_transformation is False

    def test_has_transformation_true_when_body_template_is_set(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(body_template='{"key": "{{ event.type }}"}')
        assert endpoint.has_transformation is True

    # --- Step 3b: Validation ---

    def test_clean_transformation_fields_without_body_template_raises(
        self, mock_site_context: object, settings: object
    ) -> None:
        """If any transformation field is set but body_template is empty, raise ValidationError."""
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            http_method="POST",
            body_template="",
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {
            "body_template": ["body_template_required"]
        }

    def test_clean_transformation_fields_with_headers_but_no_body_raises(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            headers_template='{"X-Custom": "value"}',
            body_template="",
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {
            "body_template": ["body_template_required"]
        }

    def test_clean_valid_jinja2_syntax_passes(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }}"}',
        )
        # Should not raise
        endpoint.clean()

    def test_clean_invalid_jinja2_syntax_fails(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }"}',
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"body_template": ["jinja_syntax"]}

    def test_clean_invalid_jinja2_syntax_in_headers_fails(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }}"}',
            headers_template='{"X-Custom": "{{ secrets.key }"}',
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"headers_template": ["jinja_syntax"]}

    def test_clean_json_content_type_validates_rendered_output(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            content_type="application/json",
            body_template="this is not json {{ event.type }}",
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"body_template": ["invalid_json"]}

    def test_clean_json_content_type_valid_json_passes(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            content_type="application/json",
            body_template='{"event": "{{ event.type }}"}',
        )
        # Should not raise
        endpoint.clean()

    def test_clean_headers_template_must_be_json_object(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }}"}',
            headers_template='"not an object"',
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {
            "headers_template": ["not_a_json_object"]
        }

    def test_clean_headers_template_valid_json_object_passes(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"event": "{{ event.type }}"}',
            headers_template='{"X-Custom": "value"}',
        )
        # Should not raise
        endpoint.clean()

    # --- Step 3b: SSRF protection ---

    @pytest.mark.parametrize(
        "url",
        [
            "https://localhost/webhook",
            "https://127.0.0.1/webhook",
            "https://[::1]/webhook",
            "https://10.0.0.1/webhook",
            "https://172.16.0.1/webhook",
            "https://192.168.1.1/webhook",
            "https://169.254.169.254/webhook",
        ],
    )
    def test_clean_ssrf_private_ips_rejected_in_production(
        self, mock_site_context: object, settings: object, url: str, mocker: object
    ) -> None:
        settings.DEBUG = False
        # Mock getaddrinfo to return the IP from the URL for hostname resolution
        import ipaddress
        import socket
        from urllib.parse import urlparse

        parsed = urlparse(url)
        hostname = parsed.hostname
        # For IP addresses, mock getaddrinfo to return the IP itself
        try:
            addr = ipaddress.ip_address(hostname)
            family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
            mocker.patch(
                "freedom_ls.base.private_hosts.socket.getaddrinfo",
                return_value=[(family, socket.SOCK_STREAM, 0, "", (str(addr), 80))],
            )
        except ValueError:
            # hostname like "localhost"
            mocker.patch(
                "freedom_ls.base.private_hosts.socket.getaddrinfo",
                return_value=[
                    (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 80))
                ],
            )

        endpoint = WebhookEndpointFactory(url=url)
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"url": ["private_address"]}

    def test_clean_ssrf_public_ip_allowed_in_production(
        self, mock_site_context: object, settings: object, mocker: object
    ) -> None:
        settings.DEBUG = False
        import socket

        mocker.patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443))
            ],
        )
        endpoint = WebhookEndpointFactory(url="https://example.com/webhook")
        # Should not raise
        endpoint.clean()

    def test_clean_ssrf_skipped_in_debug_mode(
        self, mock_site_context: object, settings: object
    ) -> None:
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(url="http://localhost/webhook")
        # Should not raise — SSRF checks skipped in debug
        endpoint.clean()

    @pytest.mark.parametrize("url", ["ftp://example.com/webhook", "file:///etc/passwd"])
    def test_clean_rejects_non_https_scheme(
        self, mock_site_context: object, settings: object, url: str
    ) -> None:
        settings.DEBUG = False
        endpoint = WebhookEndpointFactory(url=url)
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"url": ["https_required"]}

    # --- Secret validation ---

    def test_clean_rejects_template_with_missing_secrets(
        self, mock_site_context: object, settings: object
    ) -> None:
        """Templates referencing secrets that don't exist should fail validation."""
        settings.DEBUG = True
        endpoint = WebhookEndpointFactory(
            body_template='{"key": "{{ secrets.nonexistent_key }}"}',
            content_type="application/json",
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"body_template": ["missing_secrets"]}
        assert "nonexistent_key" in excinfo.value.message_dict["body_template"][0]

    def test_clean_passes_when_referenced_secrets_exist(
        self, mock_site_context: object, settings: object
    ) -> None:
        """Templates referencing existing secrets should pass validation."""
        settings.DEBUG = True
        WebhookSecretFactory(name="my_api_key")
        endpoint = WebhookEndpointFactory(
            body_template='{"key": "{{ secrets.my_api_key }}"}',
            content_type="application/json",
        )
        # Should not raise
        endpoint.clean()

    def test_clean_checks_secrets_in_both_body_and_headers(
        self, mock_site_context: object, settings: object
    ) -> None:
        """Missing secrets in headers_template should also fail."""
        settings.DEBUG = True
        WebhookSecretFactory(name="body_key")
        endpoint = WebhookEndpointFactory(
            body_template='{"key": "{{ secrets.body_key }}"}',
            headers_template='{"Authorization": "Bearer {{ secrets.header_key }}"}',
        )
        with pytest.raises(ValidationError) as excinfo:
            endpoint.clean()
        assert _refusal_codes(excinfo.value) == {"body_template": ["missing_secrets"]}
        assert "header_key" in excinfo.value.message_dict["body_template"][0]

    def test_clean_json_validation_works_with_secrets(
        self, mock_site_context: object, settings: object
    ) -> None:
        """JSON validation should use actual secret values, not debug placeholders."""
        settings.DEBUG = True
        WebhookSecretFactory(name="api_key", encrypted_value="real-key-value")
        endpoint = WebhookEndpointFactory(
            body_template='{"key": "{{ secrets.api_key }}"}',
            content_type="application/json",
        )
        # Should not raise - actual secret value produces valid JSON
        endpoint.clean()


@pytest.mark.django_db
class TestGetUnknownTemplateVariables:
    def test_returns_unknown_variables(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"x": "{{ foobar }}", "y": "{{ baz }}"}',
        )
        assert endpoint.get_unknown_template_variables() == {"foobar", "baz"}

    def test_returns_empty_for_known_variables_only(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"type": "{{ event.type }}", "key": "{{ secrets.api_key }}"}',
        )
        assert endpoint.get_unknown_template_variables() == set()

    def test_checks_both_body_and_headers_templates(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"x": "{{ foobar }}"}',
            headers_template='{"h": "{{ bazvar }}"}',
        )
        assert endpoint.get_unknown_template_variables() == {"foobar", "bazvar"}

    def test_skips_templates_with_syntax_errors(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template="{{ unclosed",
        )
        assert endpoint.get_unknown_template_variables() == set()

    def test_returns_empty_when_no_templates_set(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template="",
            headers_template="",
        )
        assert endpoint.get_unknown_template_variables() == set()


@pytest.mark.django_db
class TestWebhookSecret:
    def test_encrypted_value_stored_and_retrieved(
        self, mock_site_context: object
    ) -> None:
        """Encrypted value should be retrievable after save."""
        secret = WebhookSecretFactory(encrypted_value="my-secret-api-key")
        secret.refresh_from_db()
        assert secret.encrypted_value == "my-secret-api-key"

    @pytest.mark.parametrize(
        "invalid_name",
        ["123bad", "has-dash", "has space", "has.dot", ""],
    )
    def test_name_validation_rejects_invalid_names(
        self, mock_site_context: object, invalid_name: str
    ) -> None:
        """Names must match ^[a-zA-Z_][a-zA-Z0-9_]*$."""
        secret = WebhookSecretFactory(name=invalid_name)
        with pytest.raises(ValidationError):
            secret.full_clean()

    @pytest.mark.parametrize(
        "valid_name",
        ["brevo_api_key", "_private", "A", "myKey123", "UPPER_CASE"],
    )
    def test_name_validation_accepts_valid_names(
        self, mock_site_context: object, valid_name: str
    ) -> None:
        """Valid identifier-style names should pass validation."""
        secret = WebhookSecretFactory(name=valid_name)
        # Should not raise
        secret.full_clean()

    def test_unique_secret_name_per_site(self, mock_site_context: object) -> None:
        """Two secrets with the same name on the same site should fail."""
        WebhookSecretFactory(name="duplicate_key")
        with pytest.raises(IntegrityError):
            WebhookSecretFactory(name="duplicate_key")


@pytest.mark.django_db
class TestWebhookDelivery:
    def test_short_response_body_not_truncated(self, mock_site_context: object) -> None:
        short_body = "x" * 100
        delivery = WebhookDeliveryFactory(last_response_body=short_body)
        assert delivery.last_response_body == short_body

    def test_delivery_linked_to_event_and_endpoint(
        self, mock_site_context: object
    ) -> None:
        delivery = WebhookDeliveryFactory()
        assert delivery.event is not None
        assert delivery.endpoint is not None
        assert delivery.event.deliveries.count() == 1
        assert delivery.endpoint.deliveries.count() == 1

    def test_deleting_the_endpoint_leaves_the_delivery_naming_its_target(
        self, mock_site_context: object
    ) -> None:
        delivery = WebhookDeliveryFactory()
        endpoint_url = delivery.endpoint.url

        delivery.endpoint.delete()

        delivery.refresh_from_db()
        assert delivery.endpoint is None
        assert delivery.endpoint_url == endpoint_url
