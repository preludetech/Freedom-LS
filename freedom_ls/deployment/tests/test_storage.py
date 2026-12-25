from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from botocore.config import Config

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db.models import FileField
from django.utils.module_loading import import_string

from freedom_ls.content_engine.factories import FileFactory
from freedom_ls.deployment.storage import (
    _alias_entry,
    bucket_name_for,
    build_s3_media_storage,
    build_storages,
    media_csp_sources,
)
from freedom_ls.deployment.tests.helpers import EXPECTED_ALIASES
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.reports.factories import GeneratedReportFactory


def _build_options(**overrides: object) -> dict[str, object]:
    """The OPTIONS build_s3_media_storage emits, with only the argument under
    test spelled out at the call site."""
    result = build_s3_media_storage(
        **{
            "bucket_name": "fls-media",
            "access_key": "AKIA_TEST",
            "secret_key": "secret",  # pragma: allowlist secret
            "endpoint_url": "https://accountid.r2.cloudflarestorage.com",
            "region_name": None,
            "custom_domain": None,
            "querystring_auth": True,
            "querystring_expire": 3600,
            **overrides,
        }
    )
    options = result["OPTIONS"]
    assert isinstance(options, dict)
    return options


def test_default_options_are_private_signed_and_never_overwrite() -> None:
    options = _build_options()

    assert options["querystring_auth"] is True
    assert "custom_domain" not in options
    assert "default_acl" not in options
    assert options["region_name"] == "auto"
    client_config = options["client_config"]
    assert isinstance(client_config, Config)
    assert client_config.request_checksum_calculation == "when_required"
    assert client_config.response_checksum_validation == "when_required"
    # Never left to the django-storages default: whether a write at an existing
    # key replaces or renames is a decision this project makes per alias.
    assert options["file_overwrite"] is False
    assert "object_parameters" not in options


def test_public_opt_in_sets_custom_domain_and_disables_querystring_auth() -> None:
    options = _build_options(custom_domain="cdn.example.test", querystring_auth=False)

    assert options["custom_domain"] == "cdn.example.test"
    assert options["querystring_auth"] is False


def test_explicit_region_is_passed_through_unchanged() -> None:
    options = _build_options(region_name="weur")

    assert options["region_name"] == "weur"


def test_file_overwrite_opt_in_is_passed_through() -> None:
    options = _build_options(file_overwrite=True)

    assert options["file_overwrite"] is True


def test_given_object_parameters_land_in_options_unchanged() -> None:
    object_parameters = {"CacheControl": "public, max-age=86400"}

    options = _build_options(object_parameters=object_parameters)

    assert options["object_parameters"] == object_parameters


def _options_of(entry: dict[str, object]) -> dict[str, object]:
    options = entry["OPTIONS"]
    assert isinstance(options, dict)
    return options


FILESYSTEM_ENTRY = {"BACKEND": "django.core.files.storage.FileSystemStorage"}

_BUCKET_ALIASES = sorted(EXPECTED_ALIASES - {"staticfiles"})


def test_no_bucket_name_set_falls_back_to_filesystem_storage() -> None:
    result = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert result == {
        **dict.fromkeys(_BUCKET_ALIASES, FILESYSTEM_ENTRY),
        "staticfiles": {"BACKEND": "some.backend"},
    }


def test_shared_bucket_name_alone_puts_every_alias_on_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")

    result = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert set(result) == EXPECTED_ALIASES
    public_options = _options_of(result["public"])
    default_options = _options_of(result["default"])
    assert default_options["bucket_name"] == "fls-shared"
    # An alias that matches `default` is what E001 reports.
    assert public_options["bucket_name"] == default_options["bucket_name"]
    assert public_options["endpoint_url"] == default_options["endpoint_url"]
    assert public_options["access_key"] == default_options["access_key"]
    assert public_options["object_parameters"] == {
        "CacheControl": "public, max-age=86400"
    }
    with_object_parameters = [
        alias
        for alias in ("course_media", "user_uploads", "profile_pictures", "reports")
        if "object_parameters" in _options_of(result[alias])
    ]
    assert with_object_parameters == []
    overwriting = [
        alias
        for alias in _BUCKET_ALIASES
        if _options_of(result[alias])["file_overwrite"] is not False
    ]
    assert overwriting == []


def test_per_bucket_name_wins_over_shared_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv("AWS_S3_PUBLIC_BUCKET_NAME", "fls-public-only")
    monkeypatch.setenv("AWS_S3_DEFAULT_BUCKET_NAME", "fls-default-only")

    result = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert _options_of(result["public"])["bucket_name"] == "fls-public-only"
    assert _options_of(result["default"])["bucket_name"] == "fls-default-only"


def test_per_bucket_endpoint_overrides_the_shared_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv("AWS_S3_ENDPOINT_URL", "https://shared.example.test")
    monkeypatch.setenv("AWS_S3_PUBLIC_ENDPOINT_URL", "https://public.example.test")

    options = _options_of(
        build_storages(staticfiles={"BACKEND": "some.backend"})["public"]
    )

    assert options["bucket_name"] == "fls-shared"
    assert options["endpoint_url"] == "https://public.example.test"


def test_production_env_separates_private_files_from_default_and_public(
    production_env: None,
) -> None:
    result = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert set(result) == EXPECTED_ALIASES
    same_as_default = [
        alias
        for alias in _BUCKET_ALIASES
        if alias != "default" and result[alias] == result["default"]
    ]
    assert same_as_default == []
    public_options = _options_of(result["public"])
    certificates_options = _options_of(result["certificates"])
    assert public_options["bucket_name"] == certificates_options["bucket_name"]
    assert (
        public_options["object_parameters"] != certificates_options["object_parameters"]
    )
    reports_options = _options_of(result["reports"])
    user_uploads_options = _options_of(result["user_uploads"])
    assert reports_options["bucket_name"] == user_uploads_options["bucket_name"]
    assert reports_options["access_key"] == user_uploads_options["access_key"]
    assert reports_options["secret_key"] == user_uploads_options["secret_key"]
    assert "custom_domain" not in reports_options
    pictures_options = _options_of(result["profile_pictures"])
    assert pictures_options["bucket_name"] == "fls-prod-user-data"
    assert pictures_options["file_overwrite"] is False
    assert pictures_options["querystring_auth"] is True
    assert "object_parameters" not in pictures_options


def test_per_bucket_access_key_reaches_only_its_own_alias(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv("AWS_S3_ACCESS_KEY_ID", "shared-key")
    monkeypatch.setenv(
        "AWS_S3_SECRET_ACCESS_KEY", "shared-secret"
    )  # pragma: allowlist secret
    monkeypatch.setenv("AWS_S3_PUBLIC_ACCESS_KEY_ID", "public-only-key")
    monkeypatch.setenv(
        "AWS_S3_PUBLIC_SECRET_ACCESS_KEY", "public-only-secret"
    )  # pragma: allowlist secret

    result = build_storages(staticfiles={"BACKEND": "some.backend"})

    credentials = {
        alias: (
            _options_of(result[alias])["access_key"],
            _options_of(result[alias])["secret_key"],
        )
        for alias in _BUCKET_ALIASES
    }
    assert credentials == {
        **dict.fromkeys(_BUCKET_ALIASES, ("shared-key", "shared-secret")),
        "public": ("public-only-key", "public-only-secret"),
    }


# An access key and its secret always come from the same source. A
# per-purpose key id paired with the shared secret signs every request with a
# key the secret does not match, and nothing downstream can see the mismatch.


def test_per_purpose_key_id_without_its_secret_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv("AWS_S3_ACCESS_KEY_ID", "shared-key")
    monkeypatch.setenv(
        "AWS_S3_SECRET_ACCESS_KEY", "shared-secret"
    )  # pragma: allowlist secret
    monkeypatch.setenv("AWS_S3_USER_UPLOADS_ACCESS_KEY_ID", "user-data-key")

    with pytest.raises(ImproperlyConfigured) as excinfo:
        build_storages(staticfiles={"BACKEND": "some.backend"})

    message = str(excinfo.value)
    assert "AWS_S3_USER_UPLOADS_ACCESS_KEY_ID" in message
    assert "AWS_S3_USER_UPLOADS_SECRET_ACCESS_KEY" in message


def test_per_purpose_secret_without_its_key_id_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv(
        "AWS_S3_USER_UPLOADS_SECRET_ACCESS_KEY", "user-data-secret"
    )  # pragma: allowlist secret

    with pytest.raises(ImproperlyConfigured) as excinfo:
        build_storages(staticfiles={"BACKEND": "some.backend"})

    message = str(excinfo.value)
    assert "AWS_S3_USER_UPLOADS_SECRET_ACCESS_KEY" in message
    assert "AWS_S3_USER_UPLOADS_ACCESS_KEY_ID" in message


# Which variable a bucket name came from. E003 needs to tell an alias
# that named its own bucket from one that inherited the shared name.


def test_bucket_name_for_reports_its_own_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")
    monkeypatch.setenv("AWS_S3_GENERATED_BUCKET_NAME", "fls-user-data")

    assert bucket_name_for("GENERATED") == ("fls-user-data", False)


def test_bucket_name_for_reports_the_shared_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")

    assert bucket_name_for("GENERATED") == ("fls-shared", True)


def test_bucket_name_for_reports_no_bucket_at_all() -> None:
    assert bucket_name_for("GENERATED") == (None, True)


def test_custom_logo_and_content_media_aliases_emit_under_their_own_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_STORAGE_BUCKET_NAME", "fls-shared")

    result = build_storages(
        staticfiles={"BACKEND": "some.backend"},
        logo_alias="branding",
        content_media_alias="courseware",
        reports_alias="generated_reports",
    )

    assert {"branding", "courseware", "generated_reports"} <= set(result)
    assert {"public", "course_media", "reports"}.isdisjoint(result)


def test_renamed_logo_alias_keeps_the_public_purpose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_S3_PUBLIC_BUCKET_NAME", "fls-prod-public")

    result = build_storages(
        staticfiles={"BACKEND": "some.backend"}, logo_alias="branding"
    )
    options = _options_of(result["branding"])

    assert options["bucket_name"] == "fls-prod-public"
    assert options["object_parameters"] == {"CacheControl": "public, max-age=86400"}


# No FileField or ImageField on a freedom_ls model may resolve to the
# default storage alias — each one belongs to a dedicated media alias, and a
# field that fell back to `default` would put learner uploads or reports in
# the general-purpose bucket instead of the alias meant for them.


def _freedom_ls_file_fields() -> list[tuple[str, FileField]]:
    """Every FileField and ImageField declared on a freedom_ls model."""
    fields: list[tuple[str, FileField]] = []
    for model in apps.get_models():
        if not model._meta.app_config.name.startswith("freedom_ls."):
            continue
        for field in model._meta.get_fields():
            if isinstance(field, FileField):
                label = f"{model._meta.app_label}.{model.__name__}.{field.name}"
                fields.append((label, field))
    return fields


def test_no_file_field_resolves_to_default_storage() -> None:
    fields = _freedom_ls_file_fields()

    # Not an assertion about how many file fields there are: it only stops the
    # one below passing vacuously if the discovery above ever finds nothing.
    assert fields

    on_default = [
        label for label, field in fields if field.storage is storages["default"]
    ]
    assert on_default == []


# Every FileSystemStorage-backed alias must follow MEDIA_ROOT into the
# per-test tmp dir.
#
# _isolate_media_root (freedom_ls/conftest.py) redirects MEDIA_ROOT for every
# test, and each alias in settings.STORAGES tracks MEDIA_ROOT because it
# declares no OPTIONS["location"]. These tests exercise the three model
# fields that actually write through that mechanism.


@pytest.mark.django_db
def test_content_engine_file_saves_under_tmp_media_root(
    tmp_path: Path, mock_site_context: object
) -> None:
    file_obj = FileFactory()

    saved_path = Path(file_obj.file.path)

    assert saved_path.is_relative_to(tmp_path)


@pytest.mark.django_db
def test_organisation_logo_saves_under_tmp_media_root(
    tmp_path: Path, mock_site_context: object
) -> None:
    organisation = OrganisationFactory()
    organisation.logo.save("logo.png", ContentFile(b"fake-logo-bytes"), save=True)

    saved_path = Path(organisation.logo.path)

    assert saved_path.is_relative_to(tmp_path)


@pytest.mark.django_db
def test_generated_report_file_saves_under_tmp_media_root(
    tmp_path: Path, mock_site_context: object
) -> None:
    report = GeneratedReportFactory()
    report.file.save("cohort-report.pdf", ContentFile(b"%PDF-1.4"), save=True)

    saved_path = Path(report.file.path)

    assert saved_path.is_relative_to(tmp_path)


#: Every alias that writes to disk uses the stock backend; the one that overwrites
#: differs only in an OPTIONS flag, so the location invariant below covers it too.
FILESYSTEM_BACKENDS = {"django.core.files.storage.FileSystemStorage"}


def _filesystem_alias_locations() -> dict[str, object]:
    """Every FileSystemStorage-backed alias mapped to its declared OPTIONS location."""
    locations: dict[str, object] = {}
    for alias, entry in settings.STORAGES.items():
        if entry["BACKEND"] not in FILESYSTEM_BACKENDS:
            continue
        options = entry.get("OPTIONS")
        locations[alias] = (
            options.get("location") if isinstance(options, dict) else None
        )
    return locations


def test_no_filesystem_backed_alias_pins_a_location() -> None:
    locations = _filesystem_alias_locations()

    assert locations
    assert set(locations.values()) == {None}


_SHARED_S3_VARIABLES = (
    "AWS_STORAGE_BUCKET_NAME",
    "AWS_S3_CUSTOM_DOMAIN",
    "AWS_S3_ENDPOINT_URL",
    "AWS_S3_PROFILE_PICTURES_CUSTOM_DOMAIN",
    "AWS_S3_PROFILE_PICTURES_ENDPOINT_URL",
    "AWS_S3_REGION_NAME",
    "AWS_S3_PROFILE_PICTURES_REGION_NAME",
)


@pytest.fixture
def clean_s3_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in _SHARED_S3_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_S3_PROFILE_PICTURES_BUCKET_NAME", "fls-pictures")
    return monkeypatch


def test_csp_sources_are_empty_without_a_bucket(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.delenv("AWS_S3_PROFILE_PICTURES_BUCKET_NAME")

    assert media_csp_sources("PROFILE_PICTURES") == []


def test_csp_sources_name_the_purposes_own_custom_domain(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.setenv(
        "AWS_S3_PROFILE_PICTURES_CUSTOM_DOMAIN", "pictures.example.test"
    )

    assert media_csp_sources("PROFILE_PICTURES") == ["https://pictures.example.test"]


def test_csp_sources_ignore_the_shared_custom_domain_for_a_signed_purpose(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.setenv("AWS_S3_CUSTOM_DOMAIN", "cdn.example.test")
    clean_s3_env.setenv("AWS_S3_ENDPOINT_URL", "https://acct.r2.example.test")

    assert "https://cdn.example.test" not in media_csp_sources("PROFILE_PICTURES")


def test_csp_sources_name_the_endpoint_and_bucket_subdomain_in_the_endpoints_scheme(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.setenv("AWS_S3_ENDPOINT_URL", "http://localhost:9000")

    assert media_csp_sources("PROFILE_PICTURES") == [
        "http://localhost:9000",
        "http://fls-pictures.localhost:9000",
    ]


def test_csp_sources_name_the_aws_bucket_host_with_no_endpoint_or_domain(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.delenv("AWS_S3_REGION_NAME", raising=False)
    clean_s3_env.delenv("AWS_S3_PROFILE_PICTURES_REGION_NAME", raising=False)

    assert media_csp_sources("PROFILE_PICTURES") == [
        "https://fls-pictures.s3.amazonaws.com"
    ]


def test_csp_sources_add_the_regional_aws_host_when_a_region_is_set(
    clean_s3_env: pytest.MonkeyPatch,
) -> None:
    clean_s3_env.setenv("AWS_S3_REGION_NAME", "eu-west-1")

    assert media_csp_sources("PROFILE_PICTURES") == [
        "https://fls-pictures.s3.amazonaws.com",
        "https://fls-pictures.s3.eu-west-1.amazonaws.com",
    ]


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("AWS_S3_PROFILE_PICTURES_CUSTOM_DOMAIN", "pictures.example.test"),
        ("AWS_S3_ENDPOINT_URL", "https://acct.r2.example.test"),
        ("AWS_S3_REGION_NAME", "eu-west-1"),
    ],
)
def test_minted_url_origin_is_one_of_the_csp_sources(
    clean_s3_env: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    clean_s3_env.setenv(variable, value)
    clean_s3_env.setenv("AWS_S3_ACCESS_KEY_ID", "AKIA_TEST")
    clean_s3_env.setenv(
        "AWS_S3_SECRET_ACCESS_KEY", "secret"
    )  # pragma: allowlist secret
    entry = _alias_entry("PROFILE_PICTURES")
    backend = import_string(str(entry["BACKEND"]))(**_options_of(entry))

    url = backend.url("profile_pictures/1/a.webp")

    parts = urlsplit(url)
    assert f"{parts.scheme}://{parts.netloc}" in media_csp_sources("PROFILE_PICTURES")


def test_shared_custom_domain_reaches_every_purpose_but_profile_pictures(
    production_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A custom domain makes django-storages mint unsigned URLs, so the shared
    one, set for the public logos, must not reach the profile pictures."""
    # The public purpose's own domain would win over the shared one.
    monkeypatch.delenv("AWS_S3_PUBLIC_CUSTOM_DOMAIN")
    monkeypatch.setenv("AWS_S3_CUSTOM_DOMAIN", "cdn.example.test")

    storages = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert "custom_domain" not in _options_of(storages["profile_pictures"])
    domains = {
        alias: _options_of(storages[alias]).get("custom_domain")
        for alias in ("public", "course_media", "user_uploads", "reports")
    }
    assert domains == dict.fromkeys(domains, "cdn.example.test")


def test_a_signed_alias_takes_its_own_custom_domain(
    production_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AWS_S3_PROFILE_PICTURES_CUSTOM_DOMAIN", "pictures.example.test")

    storages = build_storages(staticfiles={"BACKEND": "some.backend"})

    assert (
        _options_of(storages["profile_pictures"])["custom_domain"]
        == "pictures.example.test"
    )
