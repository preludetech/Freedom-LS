from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from django.core.checks import run_checks
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.middleware.security import SecurityMiddleware
from django.test import RequestFactory, override_settings

from freedom_ls.deployment import settings_defaults
from freedom_ls.mail import settings_defaults as mail_settings_defaults


def test_require_secret_key_missing_env_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(ImproperlyConfigured):
        settings_defaults.require_secret_key()


def test_require_secret_key_whitespace_only_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", " ")

    with pytest.raises(ImproperlyConfigured):
        settings_defaults.require_secret_key()


def test_require_secret_key_returns_value_when_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", "a-real-secret")

    assert settings_defaults.require_secret_key() == "a-real-secret"


def test_require_webhook_encryption_salt_missing_env_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WEBHOOK_ENCRYPTION_SALT", raising=False)

    with pytest.raises(ImproperlyConfigured):
        settings_defaults.require_webhook_encryption_salt()


def test_require_webhook_encryption_salt_whitespace_only_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", " ")

    with pytest.raises(ImproperlyConfigured):
        settings_defaults.require_webhook_encryption_salt()


def test_require_webhook_encryption_salt_returns_value_when_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "a-real-salt")

    assert settings_defaults.require_webhook_encryption_salt() == "a-real-salt"


def test_database_ssl_options_carry_the_given_sslmode() -> None:
    assert settings_defaults.database_ssl_options("require") == {"sslmode": "require"}


def test_build_logging_config_without_log_dir_logs_to_the_console_only() -> None:
    config = settings_defaults.build_logging_config()

    assert config["handlers"]["console"]["class"] == "logging.StreamHandler"
    file_handlers = [
        name
        for name, handler in config["handlers"].items()
        if handler["class"] == "logging.handlers.RotatingFileHandler"
    ]
    assert file_handlers == []
    missing_loggers = [
        name
        for name in (
            "django",
            "django.request",
            "django.security",
            "django.db.backends",
            "freedom_ls",
        )
        if name not in config["loggers"]
    ]
    assert missing_loggers == []


def test_build_logging_config_with_log_dir_adds_file_handlers_under_it(
    tmp_path: Path,
) -> None:
    config = settings_defaults.build_logging_config(log_dir=tmp_path)

    assert config["handlers"]["console"]["class"] == "logging.StreamHandler"
    filename = Path(config["handlers"]["file"]["filename"])
    assert filename.is_relative_to(tmp_path)
    security_file = Path(config["handlers"]["security_file"]["filename"])
    assert security_file.name == "security.log"
    assert security_file.is_relative_to(tmp_path)
    assert "security_file" in config["loggers"]["django.security"]["handlers"]


@override_settings(
    SECURE_SSL_REDIRECT=True,
    SECURE_REDIRECT_EXEMPT=settings_defaults.SECURE_REDIRECT_EXEMPT,
)
def test_health_path_exempt_from_ssl_redirect() -> None:
    middleware = SecurityMiddleware(lambda request: HttpResponse())

    response = middleware.process_request(RequestFactory().get("/health/"))

    assert response is None


@override_settings(
    SECURE_SSL_REDIRECT=True,
    SECURE_REDIRECT_EXEMPT=settings_defaults.SECURE_REDIRECT_EXEMPT,
)
def test_non_health_path_still_redirected_to_https() -> None:
    middleware = SecurityMiddleware(lambda request: HttpResponse())

    response = middleware.process_request(RequestFactory().get("/dashboard/"))

    assert response is not None
    assert response.status_code == 301


def test_database_tasks_default_backend_path_is_importable() -> None:
    from django.utils.module_loading import import_string

    backend_path = settings_defaults.DATABASE_TASKS["default"]["BACKEND"]

    assert import_string(backend_path) is not None


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_load_raises_when_webhook_salt_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The require_webhook_encryption_salt() unit tests cover the primitive; this
    # asserts settings_prod actually wires SALT_KEY to it, so removing that line
    # would fail a test rather than silently ship the insecure dev-fallback salt.
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.delenv("WEBHOOK_ENCRYPTION_SALT", raising=False)

    with pytest.raises(ImproperlyConfigured):
        importlib.reload(importlib.import_module("config.settings_prod"))


@override_settings(SECURE_PROXY_SSL_HEADER=settings_defaults.SECURE_PROXY_SSL_HEADER)
def test_forwarded_https_header_makes_request_secure() -> None:
    request = RequestFactory().get("/", HTTP_X_FORWARDED_PROTO="https")

    assert request.is_secure() is True


@override_settings(SECURE_PROXY_SSL_HEADER=settings_defaults.SECURE_PROXY_SSL_HEADER)
def test_missing_forwarded_header_leaves_request_insecure() -> None:
    request = RequestFactory().get("/")

    assert request.is_secure() is False


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_sets_trusted_proxy_ip_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    assert prod.TRUSTED_PROXY_IP_HEADER
    assert prod.ALLAUTH_TRUSTED_CLIENT_IP_HEADER == prod.TRUSTED_PROXY_IP_HEADER


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_trusted_proxy_ip_header_is_overridable_by_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The header belongs to whichever edge is in front of the deployment, so an
    # edge that sets a different one must not need a code change: naming the wrong
    # header removes allauth's REMOTE_ADDR fallback and 403s every login.
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")
    monkeypatch.setenv("TRUSTED_CLIENT_IP_HEADER", "X-Real-IP")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    assert prod.TRUSTED_PROXY_IP_HEADER == "X-Real-IP"
    assert prod.ALLAUTH_TRUSTED_CLIENT_IP_HEADER == "X-Real-IP"


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_blank_trusted_client_ip_header_env_falls_back_to_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")
    monkeypatch.setenv("TRUSTED_CLIENT_IP_HEADER", "   ")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    assert prod.TRUSTED_PROXY_IP_HEADER == settings_defaults.TRUSTED_CLIENT_IP_HEADER


def test_database_caches_default_backend_path_is_importable() -> None:
    from django.utils.module_loading import import_string

    backend_path = settings_defaults.DATABASE_CACHES["default"]["BACKEND"]

    assert import_string(backend_path) is not None


@pytest.mark.django_db
def test_production_task_default_raises_no_task_backend_warning() -> None:
    # Act
    with override_settings(DEBUG=False, TASKS=settings_defaults.DATABASE_TASKS):
        message_ids = [message.id for message in run_checks()]

    # Assert
    assert "panel_framework.W001" not in message_ids


def test_email_timeout_is_well_inside_the_worker_task_ceiling() -> None:
    # A hung SMTP socket holds the single worker for this long. Anywhere near
    # WORKER_MAX_TASK_SECONDS and one wedged mail host stalls the whole queue.
    from freedom_ls.deployment.config import config

    assert (
        mail_settings_defaults.EMAIL_TIMEOUT_SECONDS
        < config.WORKER_MAX_TASK_SECONDS / 10
    )
