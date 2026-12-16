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


def test_require_secret_key_missing_env_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(ImproperlyConfigured):
        settings_defaults.require_secret_key()


def test_require_secret_key_empty_string_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", "")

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


def test_require_webhook_encryption_salt_empty_string_raises_improperly_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "")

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


def test_database_ssl_options_prefer() -> None:
    assert settings_defaults.database_ssl_options("prefer") == {"sslmode": "prefer"}


def test_database_ssl_options_disable() -> None:
    assert settings_defaults.database_ssl_options("disable") == {"sslmode": "disable"}


def test_database_ssl_options_require() -> None:
    assert settings_defaults.database_ssl_options("require") == {"sslmode": "require"}


def test_build_logging_config_no_log_dir_has_console_handler() -> None:
    config = settings_defaults.build_logging_config()

    assert config["handlers"]["console"]["class"] == "logging.StreamHandler"


def test_build_logging_config_no_log_dir_has_no_file_handlers() -> None:
    config = settings_defaults.build_logging_config()

    file_handlers = [
        name
        for name, handler in config["handlers"].items()
        if handler["class"] == "logging.handlers.RotatingFileHandler"
    ]
    assert file_handlers == []


@pytest.mark.parametrize(
    "logger_name",
    ["django", "django.request", "django.security", "django.db.backends", "freedom_ls"],
)
def test_build_logging_config_no_log_dir_includes_expected_logger(
    logger_name: str,
) -> None:
    config = settings_defaults.build_logging_config()

    assert logger_name in config["loggers"]


def test_build_logging_config_with_log_dir_file_handler_under_log_dir(
    tmp_path: Path,
) -> None:
    config = settings_defaults.build_logging_config(log_dir=tmp_path)

    filename = Path(config["handlers"]["file"]["filename"])
    assert filename.is_relative_to(tmp_path)


def test_build_logging_config_with_log_dir_still_has_console_handler(
    tmp_path: Path,
) -> None:
    config = settings_defaults.build_logging_config(log_dir=tmp_path)

    assert config["handlers"]["console"]["class"] == "logging.StreamHandler"


def test_build_logging_config_with_log_dir_has_dedicated_security_file_handler(
    tmp_path: Path,
) -> None:
    config = settings_defaults.build_logging_config(log_dir=tmp_path)

    security_file = Path(config["handlers"]["security_file"]["filename"])
    assert security_file.name == "security.log"
    assert security_file.is_relative_to(tmp_path)


def test_build_logging_config_with_log_dir_security_logger_uses_security_file(
    tmp_path: Path,
) -> None:
    config = settings_defaults.build_logging_config(log_dir=tmp_path)

    assert "security_file" in config["loggers"]["django.security"]["handlers"]


def test_secure_proxy_ssl_header_constant() -> None:
    assert settings_defaults.SECURE_PROXY_SSL_HEADER == (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )


def test_secure_redirect_exempt_constant() -> None:
    assert settings_defaults.SECURE_REDIRECT_EXEMPT == [r"^health/"]


def test_trusted_client_ip_header_constant() -> None:
    # A header the edge sets rather than appends, so it carries one address. The
    # default names the one cloudflared sets, matching the edge prod assumes.
    assert settings_defaults.TRUSTED_CLIENT_IP_HEADER == "CF-Connecting-IP"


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


def test_conn_health_checks_constant_is_true() -> None:
    assert settings_defaults.CONN_HEALTH_CHECKS is True


def test_conn_max_age_constant_is_positive_int_in_recommended_range() -> None:
    assert isinstance(settings_defaults.CONN_MAX_AGE, int)
    assert 60 <= settings_defaults.CONN_MAX_AGE <= 300


def test_database_tasks_default_backend_path_is_importable() -> None:
    from django.utils.module_loading import import_string

    backend_path = settings_defaults.DATABASE_TASKS["default"]["BACKEND"]

    assert import_string(backend_path) is not None


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_uses_database_task_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    assert prod.TASKS["default"]["BACKEND"] == "django_tasks_db.DatabaseBackend"


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_logging_has_no_rotating_file_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    handler_classes = [
        handler["class"] for handler in prod.LOGGING["handlers"].values()
    ]
    assert "logging.handlers.RotatingFileHandler" not in handler_classes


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

    assert prod.TRUSTED_PROXY_IP_HEADER == "CF-Connecting-IP"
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


def test_database_caches_location_and_max_entries_are_fixed() -> None:
    default_cache = settings_defaults.DATABASE_CACHES["default"]

    assert default_cache["LOCATION"] == "django_cache_table"
    # Headroom, not a working size: DatabaseCache culls by cache_key order rather
    # than by age, so a limit near allauth's rate-limit working set lets a spray
    # evict the counters tracking it.
    assert default_cache["OPTIONS"] == {"MAX_ENTRIES": 50000}


# In a concrete project `config` is the project's own package, so this would
# check the project's settings_prod instead of FLS's.
@pytest.mark.fls_internal
def test_prod_settings_uses_database_cache_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HOST_DOMAIN", "example.test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("WEBHOOK_ENCRYPTION_SALT", "test-webhook-salt")

    prod = importlib.reload(importlib.import_module("config.settings_prod"))

    assert prod.CACHES == settings_defaults.DATABASE_CACHES


@pytest.mark.django_db
def test_production_task_default_raises_no_task_backend_warning() -> None:
    # Act
    with override_settings(DEBUG=False, TASKS=settings_defaults.DATABASE_TASKS):
        message_ids = [message.id for message in run_checks()]

    # Assert
    assert "panel_framework.W001" not in message_ids
