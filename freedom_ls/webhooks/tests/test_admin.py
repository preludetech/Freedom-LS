import socket
from collections.abc import Iterator
from unittest.mock import patch

import httpx
import pytest

from django.contrib import messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.webhooks.admin import (
    WebhookDeliveryAdmin,
    WebhookEndpointAdmin,
    WebhookSecretAdmin,
)
from freedom_ls.webhooks.factories import (
    WebhookDeliveryFactory,
    WebhookEndpointFactory,
    WebhookSecretFactory,
)
from freedom_ls.webhooks.forms import WebhookSecretForm
from freedom_ls.webhooks.models import (
    WebhookDelivery,
    WebhookEndpoint,
    WebhookSecret,
)


@pytest.mark.django_db
class TestRetryDeliveries:
    def test_retry_resets_delivery_state(self, mock_site_context: object) -> None:
        """Issue #1: retry must reset attempt_count and status before re-attempting."""
        delivery = WebhookDeliveryFactory(
            attempt_count=6,
            status="dead_letter",
        )
        endpoint = delivery.endpoint

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        admin_instance = WebhookDeliveryAdmin(WebhookDelivery, None)
        queryset = WebhookDelivery.objects.filter(pk=delivery.pk)

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            admin_instance.retry_deliveries(request=None, queryset=queryset)

        delivery.refresh_from_db()
        assert delivery.status == "success"
        assert delivery.attempt_count == 1  # reset to 0, then incremented by attempt

    def test_retrying_a_batch_fetches_the_endpoints_in_one_query(
        self, mock_site_context: object
    ) -> None:
        """The action select_relates its endpoints rather than one lookup per row."""
        endpoint = WebhookEndpointFactory()
        deliveries = [
            WebhookDeliveryFactory(status="failed", endpoint=endpoint) for _ in range(3)
        ]

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        admin_instance = WebhookDeliveryAdmin(WebhookDelivery, None)
        queryset = WebhookDelivery.objects.filter(
            pk__in=[delivery.pk for delivery in deliveries]
        )

        with (
            patch(
                "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
            ),
            CaptureQueriesContext(connection) as captured,
        ):
            admin_instance.retry_deliveries(request=None, queryset=queryset)

        endpoint_reads = [
            query
            for query in captured.captured_queries
            if query["sql"].lstrip().upper().startswith("SELECT")
            and "webhookendpoint" in query["sql"].lower()
        ]
        assert len(endpoint_reads) <= 1


@pytest.mark.django_db
class TestRetryPermanentFailures:
    def test_retry_includes_permanent_failure_deliveries(
        self, mock_site_context: object
    ) -> None:
        delivery = WebhookDeliveryFactory(
            attempt_count=1,
            status="permanent_failure",
        )
        endpoint = delivery.endpoint

        mock_response = httpx.Response(
            status_code=200,
            content=b'{"ok": true}',
            request=httpx.Request("POST", endpoint.url),
        )

        admin_instance = WebhookDeliveryAdmin(WebhookDelivery, None)
        queryset = WebhookDelivery.objects.filter(pk=delivery.pk)

        with patch(
            "freedom_ls.webhooks.delivery.httpx.request", return_value=mock_response
        ):
            admin_instance.retry_deliveries(request=None, queryset=queryset)

        delivery.refresh_from_db()
        assert delivery.status == "success"
        assert delivery.attempt_count == 1  # reset to 0, then incremented by attempt


@pytest.mark.django_db
class TestRetryDeliveriesExcludesNullEndpoint:
    def test_a_delivery_whose_endpoint_is_gone_is_skipped(
        self, mock_site_context: object
    ) -> None:
        orphaned = WebhookDeliveryFactory(status="failed")
        orphaned.endpoint.delete()
        orphaned.refresh_from_db()

        admin_instance = WebhookDeliveryAdmin(WebhookDelivery, None)
        queryset = WebhookDelivery.objects.filter(pk=orphaned.pk)

        with patch("freedom_ls.webhooks.delivery.httpx.request") as mock_request:
            admin_instance.retry_deliveries(request=None, queryset=queryset)

        mock_request.assert_not_called()
        orphaned.refresh_from_db()
        assert orphaned.status == "failed"


def _post_endpoint_action(
    client: Client, action: str, *endpoints: WebhookEndpoint
) -> None:
    client.post(
        reverse("admin:freedom_ls_webhooks_webhookendpoint_changelist"),
        {"action": action, "_selected_action": [str(e.pk) for e in endpoints]},
    )


@pytest.mark.django_db
class TestDisableEndpoints:
    def test_disable_clears_circuit_breaker_state(self, staff_client: Client) -> None:
        """Disabling should clear circuit breaker state (disabled_at, failure_count)."""
        endpoint = WebhookEndpointFactory(
            is_active=True,
            disabled_at=timezone.now(),
            failure_count=5,
        )

        _post_endpoint_action(staff_client, "disable_endpoints", endpoint)

        endpoint.refresh_from_db()
        assert endpoint.is_active is False
        assert endpoint.disabled_at is None
        assert endpoint.failure_count == 0


@pytest.mark.django_db
class TestEnableEndpoints:
    def test_enable_clears_circuit_breaker_state(self, staff_client: Client) -> None:
        """Issue #6: enable_endpoints must clear disabled_at and failure_count."""
        endpoint = WebhookEndpointFactory(
            is_active=False,
            disabled_at=timezone.now(),
            failure_count=5,
        )

        _post_endpoint_action(staff_client, "enable_endpoints", endpoint)

        endpoint.refresh_from_db()
        assert endpoint.is_active is True
        assert endpoint.disabled_at is None
        assert endpoint.failure_count == 0


@pytest.mark.django_db
class TestEndpointBulkActionAudit:
    def test_enabling_names_the_fields_it_changed_without_values(
        self, staff_client: Client
    ) -> None:
        endpoint = WebhookEndpointFactory(
            is_active=False, disabled_at=timezone.now(), failure_count=5
        )

        _post_endpoint_action(staff_client, "enable_endpoints", endpoint)

        [entry] = AuditLogEntry.objects.filter(action="record.changed")
        assert entry.details["fields"] == [
            {"field": "is_active", "label": "Is active"},
            {"field": "disabled_at", "label": "Disabled at"},
            {"field": "failure_count", "label": "Failure count"},
        ]

    def test_only_the_endpoints_the_action_changed_get_an_entry(
        self, staff_client: Client
    ) -> None:
        changed = WebhookEndpointFactory(is_active=False, failure_count=0)
        unchanged = WebhookEndpointFactory(
            is_active=True, disabled_at=None, failure_count=0
        )

        _post_endpoint_action(staff_client, "enable_endpoints", changed, unchanged)

        [entry] = AuditLogEntry.objects.filter(action="record.changed")
        [summary] = AuditLogEntry.objects.filter(action="bulk_action.completed")
        assert (entry.target_object_id, entry.run_id, summary.run_id) == (
            str(changed.pk),
            summary.run_id,
            entry.run_id,
        )
        assert summary.details["counts"]["changed"] == 1

    def test_a_second_run_on_the_same_endpoints_writes_nothing(
        self, staff_client: Client
    ) -> None:
        endpoint = WebhookEndpointFactory(is_active=True, failure_count=3)
        _post_endpoint_action(staff_client, "disable_endpoints", endpoint)
        written = AuditLogEntry.objects.count()

        _post_endpoint_action(staff_client, "disable_endpoints", endpoint)

        assert AuditLogEntry.objects.count() == written


@pytest.mark.django_db
class TestWebhookSecretAdmin:
    def test_masked_value_shows_last_four_chars(
        self, mock_site_context: object
    ) -> None:
        """masked_value should show bullets followed by last 4 characters."""
        secret = WebhookSecretFactory(encrypted_value="my-secret-api-key-1234")
        admin_instance = WebhookSecretAdmin(WebhookSecret, None)
        assert admin_instance.masked_value(secret) == "••••••••1234"

    def test_edit_page_does_not_opt_in_to_the_show_hide_button(
        self, staff_client: Client
    ) -> None:
        secret = WebhookSecretFactory()

        response = staff_client.get(
            reverse("admin:freedom_ls_webhooks_webhooksecret_change", args=[secret.pk])
        )
        html = response.content.decode()

        assert 'name="encrypted_value"' in html
        assert 'x-data="showHidePassword"' not in html
        assert "Show password" not in html

    def test_editing_secret_without_value_preserves_existing(
        self, mock_site_context: object
    ) -> None:
        """Submitting the edit form with empty encrypted_value keeps the old value."""
        secret = WebhookSecretFactory(
            name="keep_me", encrypted_value="original-secret-value"
        )
        # Simulate an edit where encrypted_value is left blank
        form = WebhookSecretForm(
            data={"name": "keep_me", "description": "", "encrypted_value": ""},
            instance=secret,
        )
        assert form.is_valid(), form.errors
        saved = form.save()
        saved.refresh_from_db()
        assert saved.encrypted_value == "original-secret-value"

    def test_duplicate_name_shows_form_error(self, mock_site_context: object) -> None:
        """A duplicate name is reported on the Name field, not as a crash."""
        WebhookSecretFactory(name="duplicate_key")
        form = WebhookSecretForm(
            data={
                "name": "duplicate_key",
                "description": "Another secret",
                "encrypted_value": "some-value",
            },
        )
        assert not form.is_valid()
        assert "name" in form.errors
        assert NON_FIELD_ERRORS not in form.errors

    def test_creating_secret_stores_value(self, mock_site_context: object) -> None:
        """Creating a new secret via the form stores the encrypted value."""
        form = WebhookSecretForm(
            data={
                "name": "new_secret",
                "description": "A test secret",
                "encrypted_value": "brand-new-value",
            },
        )
        assert form.is_valid(), form.errors
        saved = form.save()
        saved.refresh_from_db()
        assert saved.encrypted_value == "brand-new-value"


@pytest.mark.django_db
class TestWebhookEndpointFormTransformation:
    """Tests for transformation fields in WebhookEndpointForm."""

    @pytest.fixture(autouse=True)
    def _resolve_to_public_address(self) -> Iterator[None]:
        """Resolve every hostname to a public address, so URL validation runs
        its SSRF check without a real DNS lookup."""
        with patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443))
            ],
        ):
            yield

    def test_form_includes_transformation_fields(
        self, mock_site_context: object
    ) -> None:
        """Form should include all transformation fields."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm()
        assert "http_method" in form.fields
        assert "content_type" in form.fields
        assert "headers_template" in form.fields
        assert "body_template" in form.fields
        assert "auth_type" in form.fields
        assert "preset_slug" in form.fields

    def test_form_includes_preset_slug_as_non_model_field(
        self, mock_site_context: object
    ) -> None:
        """preset_slug on the form should be a non-model ChoiceField (not saved directly)."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm()
        field = form.fields["preset_slug"]
        assert not field.required

    def test_template_fields_use_ace_widget(self, mock_site_context: object) -> None:
        """headers_template and body_template should use AceWidget."""
        from django_ace import AceWidget

        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm()
        assert isinstance(form.fields["headers_template"].widget, AceWidget)
        assert isinstance(form.fields["body_template"].widget, AceWidget)

    def test_template_fields_have_help_text(self, mock_site_context: object) -> None:
        """Template fields should list available variables in help_text."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm()
        for field_name in ("headers_template", "body_template"):
            help_text = str(form.fields[field_name].help_text)
            assert "event.id" in help_text
            assert "event.type" in help_text
            assert "event.timestamp" in help_text
            assert "event.data.*" in help_text
            assert "secrets.*" in help_text

    def test_saving_endpoint_with_transformation_fields(
        self, mock_site_context: object
    ) -> None:
        """Saving an endpoint with transformation fields should persist them."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm(
            data={
                "url": "https://example.com/webhook",
                "description": "Test endpoint",
                "event_types": ["user.signed_up"],
                "is_active": True,
                "http_method": "POST",
                "content_type": "application/json",
                "auth_type": "none",
                "headers_template": '{"X-Custom": "value"}',
                "body_template": '{"event": "{{ event.type }}"}',
                "preset_slug": "",
            },
        )
        assert form.is_valid(), form.errors
        saved = form.save()
        saved.refresh_from_db()
        assert saved.http_method == "POST"
        assert saved.content_type == "application/json"
        assert saved.auth_type == "none"
        assert saved.headers_template == '{"X-Custom": "value"}'
        assert saved.body_template == '{"event": "{{ event.type }}"}'

    def test_form_validation_errors_for_invalid_template(
        self, mock_site_context: object
    ) -> None:
        """Form should show validation errors for invalid Jinja2 templates."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm(
            data={
                "url": "https://example.com/webhook",
                "description": "Test endpoint",
                "event_types": ["user.signed_up"],
                "is_active": True,
                "http_method": "POST",
                "content_type": "application/json",
                "auth_type": "signing",
                "headers_template": "",
                "body_template": "{{ unclosed",
                "preset_slug": "",
            },
        )
        assert not form.is_valid()
        assert "body_template" in form.errors

    def test_preset_slug_not_saved_to_model_directly(
        self, mock_site_context: object
    ) -> None:
        """The preset_slug form field value should not interfere with saving."""
        from freedom_ls.webhooks.forms import WebhookEndpointForm

        form = WebhookEndpointForm(
            data={
                "url": "https://api.brevo.com/v3/events",
                "description": "Brevo endpoint",
                "event_types": ["user.signed_up"],
                "is_active": True,
                "http_method": "POST",
                "content_type": "application/json",
                "auth_type": "none",
                "headers_template": '{"api-key": "test"}',
                "body_template": '{"event": "{{ event.type }}"}',
                "preset_slug": "brevo-create-contact",
            },
        )
        assert form.is_valid(), form.errors
        saved = form.save()
        saved.refresh_from_db()
        # preset_slug is a model field, so it can be saved
        assert saved.preset_slug == "brevo-create-contact"


@pytest.mark.django_db
class TestWebhookEndpointAdminFieldsets:
    """Tests for WebhookEndpointAdmin fieldset configuration."""

    def test_admin_has_transformation_fieldset(self, mock_site_context: object) -> None:
        """Admin should have a 'Transformation' fieldset with the right fields."""
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)
        fieldsets = admin_instance.fieldsets
        assert fieldsets is not None

        fieldset_names = [name for name, _ in fieldsets]
        assert "Transformation" in fieldset_names

        # Find the Transformation fieldset
        transformation_fieldset = None
        for name, options in fieldsets:
            if name == "Transformation":
                transformation_fieldset = options
                break

        assert transformation_fieldset is not None
        fields = transformation_fieldset["fields"]
        assert "preset_slug" in fields
        assert "http_method" in fields
        assert "content_type" in fields
        assert "auth_type" in fields
        assert "headers_template" in fields
        assert "body_template" in fields

    def test_get_fieldsets_excludes_secret_on_create(
        self, mock_site_context: object
    ) -> None:
        """On create (obj=None), secret should not appear in fieldsets."""
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)
        from django.test import RequestFactory

        request = RequestFactory().get("/admin/webhooks/webhookendpoint/add/")
        fieldsets = admin_instance.get_fieldsets(request, obj=None)
        all_fields: list[str] = []
        for _name, options in fieldsets:
            all_fields.extend(options["fields"])
        assert "secret" not in all_fields

    def test_get_fieldsets_includes_secret_on_edit(
        self, mock_site_context: object
    ) -> None:
        """On edit (obj exists), secret should still appear in fieldsets."""
        endpoint = WebhookEndpointFactory()
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)
        from django.test import RequestFactory

        request = RequestFactory().get(
            f"/admin/webhooks/webhookendpoint/{endpoint.pk}/change/"
        )
        fieldsets = admin_instance.get_fieldsets(request, obj=endpoint)
        status_fields: list[str] = []
        for name, options in fieldsets:
            if name == "Status":
                status_fields = list(options["fields"])
        assert "secret" in status_fields

    def test_admin_has_status_fieldset(self, mock_site_context: object) -> None:
        """Admin should have a 'Status' fieldset."""
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)
        fieldsets = admin_instance.fieldsets
        fieldset_names = [name for name, _ in fieldsets]
        assert "Status" in fieldset_names


@pytest.mark.django_db
class TestSaveModelUnknownVariableWarning:
    """Tests for save_model warning on unknown template variables."""

    def _make_request(self) -> object:
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.contrib.sessions.backends.db import SessionStore

        request = RequestFactory().post("/admin/webhooks/webhookendpoint/add/")
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return request

    def test_warns_when_unknown_variables_present(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"x": "{{ foobar }}"}',
        )
        request = self._make_request()
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)

        with patch.object(admin_instance.__class__.__mro__[1], "save_model"):
            admin_instance.save_model(request, endpoint, form=None, change=False)

        stored_messages = list(messages.get_messages(request))
        assert len(stored_messages) == 1
        assert "foobar" in stored_messages[0].message
        assert stored_messages[0].level == messages.WARNING

    def test_no_warning_for_known_variables_only(
        self, mock_site_context: object
    ) -> None:
        endpoint = WebhookEndpointFactory(
            body_template='{"type": "{{ event.type }}"}',
        )
        request = self._make_request()
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)

        with patch.object(admin_instance.__class__.__mro__[1], "save_model"):
            admin_instance.save_model(request, endpoint, form=None, change=False)

        stored_messages = list(messages.get_messages(request))
        assert len(stored_messages) == 0

    def test_no_warning_when_no_templates_set(self, mock_site_context: object) -> None:
        endpoint = WebhookEndpointFactory(
            body_template="",
            headers_template="",
        )
        request = self._make_request()
        admin_instance = WebhookEndpointAdmin(WebhookEndpoint, None)

        with patch.object(admin_instance.__class__.__mro__[1], "save_model"):
            admin_instance.save_model(request, endpoint, form=None, change=False)

        stored_messages = list(messages.get_messages(request))
        assert len(stored_messages) == 0
