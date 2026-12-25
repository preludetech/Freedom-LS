"""None"""

import re
import struct
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import lxml.html
import pytest

from django.template.loader import render_to_string
from django.utils import timezone

from freedom_ls.accounts import email_utils
from freedom_ls.accounts.email_utils import (
    EMAIL_LOGO_DISPLAY_HEIGHT,
    ColorResolveError,
    EmailThemeError,
    email_logo_dimensions,
    email_safe_font_stack,
    extract_button_radius,
    extract_font_family,
    get_email_theme,
    image_dimensions,
    parse_tailwind_tokens,
    resolve_color_token,
    resolve_css_color,
)
from freedom_ls.accounts.factories import UserFactory


@pytest.fixture(autouse=True)
def _clear_cached_email_lookups() -> Iterator[None]:
    """Clear process-lifetime caches so overrides in a test take effect and don't leak.

    ``get_email_theme`` and ``email_logo_dimensions`` are both ``functools.cache``d
    for the process lifetime; clearing both before and after every test means
    individual tests never need their own try/finally cache-clear dance.
    """
    get_email_theme.cache_clear()
    email_logo_dimensions.cache_clear()
    yield
    get_email_theme.cache_clear()
    email_logo_dimensions.cache_clear()


# ---------------------------------------------------------------------------
# parse_tailwind_tokens — Task 1.1
# ---------------------------------------------------------------------------


def test_parse_tailwind_tokens_returns_all_custom_properties(make_temp_file):
    """All --<name> tokens are returned keyed by full-name-minus-leading-dashes."""
    css_content = """
@theme {
    --color-primary: #2B6CB0;
    --fls-radius-md: 0.375rem;
    --fls-font-sans: Arial, sans-serif;
    --font-size-base: 16px;
}
"""
    css_file = make_temp_file(".css", css_content)
    result = parse_tailwind_tokens(str(css_file))

    assert result["color-primary"] == "#2B6CB0"
    assert result["fls-radius-md"] == "0.375rem"
    assert result["fls-font-sans"] == "Arial, sans-serif"
    assert result["font-size-base"] == "16px"


def test_parse_tailwind_tokens_captures_non_hex_color_values(make_temp_file):
    """Non-hex color values (rgb, hsl, oklch, color-mix, var, named) are captured raw."""
    css_content = """
@theme {
    --color-a: rgb(255, 0, 0);
    --color-b: hsl(120, 100%, 50%);
    --color-c: oklch(70% 0.15 180);
    --color-d: color-mix(in oklch, #ff0000 30%, #0000ff);
    --color-e: var(--color-a);
    --color-f: white;
}
"""
    css_file = make_temp_file(".css", css_content)
    result = parse_tailwind_tokens(str(css_file))

    assert result["color-a"] == "rgb(255, 0, 0)"
    assert result["color-b"] == "hsl(120, 100%, 50%)"
    assert result["color-c"] == "oklch(70% 0.15 180)"
    assert result["color-d"] == "color-mix(in oklch, #ff0000 30%, #0000ff)"
    assert result["color-e"] == "var(--color-a)"
    assert result["color-f"] == "white"


def test_parse_tailwind_tokens_missing_file_raises():
    """Missing file raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match=r"/nonexistent/path/to/file\.css"):
        parse_tailwind_tokens("/nonexistent/path/to/file.css")


def test_parse_tailwind_tokens_does_not_include_non_custom_properties(make_temp_file):
    """Standard (non-custom) properties are not included in the token map."""
    css_content = """
@theme {
    --color-primary: #2B6CB0;
    color: red;
    background: white;
}
"""
    css_file = make_temp_file(".css", css_content)
    result = parse_tailwind_tokens(str(css_file))

    assert "color-primary" in result
    assert "color" not in result
    assert "background" not in result


def test_parse_tailwind_tokens_collapses_multiline_value_whitespace(make_temp_file):
    """A value wrapped across lines collapses to a single-spaced string."""
    css_content = """
@theme {
    --fls-font-sans: ui-sans-serif,
        "Helvetica Neue",
        Arial,
        sans-serif;
}
"""
    css_file = make_temp_file(".css", css_content)
    result = parse_tailwind_tokens(str(css_file))

    assert result["fls-font-sans"] == (
        'ui-sans-serif, "Helvetica Neue", Arial, sans-serif'
    )


# ---------------------------------------------------------------------------
# resolve_css_color — Task 1.2
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("#2B6CB0", "#2b6cb0"),
        ("#FFAA00FF", "#ffaa00"),  # 8-digit hex, alpha dropped to srgb
        # Theme tokens are oklch, a space that needs converting.
        ("oklch(50% 0.15 240)", "#006a9d"),
    ],
)
def test_resolve_css_color_returns_hex(raw: str, expected: str) -> None:
    assert resolve_css_color(raw, {}) == expected


def test_resolve_css_color_var_two_pass_resolution():
    """var(--x) references are substituted from the token map."""
    token_map = {
        "color-primary": "#2B6CB0",
        "color-alias": "var(--color-primary)",
    }
    result = resolve_css_color("var(--color-alias)", token_map)
    assert result == "#2b6cb0"


def test_resolve_css_color_unknown_var_raises():
    """A var() pointing to a missing token raises ColorResolveError."""
    with pytest.raises(ColorResolveError):
        resolve_css_color("var(--color-nonexistent)", {})


def test_resolve_css_color_cyclic_var_raises_not_infinite_loop():
    """A cyclic var() chain raises ColorResolveError without hanging."""
    token_map = {
        "color-a": "var(--color-b)",
        "color-b": "var(--color-a)",
    }
    with pytest.raises(ColorResolveError):
        resolve_css_color("var(--color-a)", token_map)


def test_resolve_css_color_mix_returns_intermediate_hex():
    """color-mix(in oklch, A p%, B) returns a hex value between A and B."""

    result = resolve_css_color("color-mix(in oklch, #ff0000 30%, #0000ff)", {})
    assert re.match(r"^#[0-9a-f]{6}$", result)
    # The result must differ from both endpoints
    assert result != "#ff0000"
    assert result != "#0000ff"


def test_resolve_css_color_same_var_used_twice_is_not_a_cycle():
    """The same var() in two sibling positions resolves; it is not a cycle."""

    token_map = {"color-primary": "#2B6CB0"}
    raw = "color-mix(in oklch, var(--color-primary), var(--color-primary) 12%)"
    result = resolve_css_color(raw, token_map)
    assert re.match(r"^#[0-9a-f]{6}$", result)


def test_resolve_css_color_mix_with_var_references():
    """color-mix resolves var() references within its arguments."""

    token_map = {
        "color-primary": "#2B6CB0",
        "fls-hover-mix-color": "white",
        "fls-hover-mix-amount": "12%",
    }
    raw = "color-mix(in oklch, var(--color-primary), var(--fls-hover-mix-color) 12%)"
    result = resolve_css_color(raw, token_map)
    assert re.match(r"^#[0-9a-f]{6}$", result)
    assert result != "#2b6cb0"
    assert result != "#ffffff"


def test_resolve_css_color_mix_both_percentages_are_normalised():
    """Two percentages that don't sum to 100 are normalised (20/60 == 25/75)."""
    unnormalised = resolve_css_color("color-mix(in srgb, #000000 20%, #ffffff 60%)", {})
    normalised = resolve_css_color("color-mix(in srgb, #000000 25%, #ffffff 75%)", {})
    assert unnormalised == normalised


def test_resolve_css_color_mix_both_percentages_zero_raises():
    """Two zero percentages have no valid normalisation and raise."""
    with pytest.raises(ColorResolveError):
        resolve_css_color("color-mix(in srgb, #000000 0%, #ffffff 0%)", {})


# ---------------------------------------------------------------------------
# resolve_color_token — Task 1.3
# ---------------------------------------------------------------------------


def test_resolve_color_token_missing_token_raises():
    """A missing --color-<token> raises ColorResolveError (no silent fallback)."""
    token_map: dict[str, str] = {}
    with pytest.raises(ColorResolveError, match="--color-primary"):
        resolve_color_token(token_map, "primary")


def test_resolve_color_token_unparseable_value_raises():
    """An unparseable raw value raises ColorResolveError."""
    token_map = {"color-primary": "not-a-real-color-value!!##"}
    with pytest.raises(ColorResolveError):
        resolve_color_token(token_map, "primary")


def test_resolve_color_token_cyclic_var_raises():
    """A cyclic var() chain raises ColorResolveError rather than looping."""
    token_map = {"color-primary": "var(--color-primary)"}
    with pytest.raises(ColorResolveError, match="--color-primary"):
        resolve_color_token(token_map, "primary")


def test_resolve_color_token_valid_hex_returns_resolved_hex():
    """A valid hex token returns the resolved #rrggbb string."""
    token_map = {"color-primary": "#2B6CB0"}
    result = resolve_color_token(token_map, "primary")
    assert result == "#2b6cb0"


# ---------------------------------------------------------------------------
# email_safe_font_stack — Task 2.2
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Mixed stack: keywords + custom + allowlisted + generic
        # ui-sans-serif, system-ui, -apple-system dropped; Segoe UI, Roboto, Noto Sans dropped;
        # "Helvetica Neue" and Arial kept; sans-serif kept as generic.
        (
            'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif',
            '"Helvetica Neue", Arial, sans-serif',
        ),
        # Multi-word allowlisted name is re-quoted
        ("Helvetica Neue, sans-serif", '"Helvetica Neue", sans-serif'),
        # No generic present: one is appended
        ("Arial, Helvetica", "Arial, Helvetica, sans-serif"),
        # Serif generic kept
        ("Georgia, serif", "Georgia, serif"),
        # Case-insensitive allowlist match
        ("ARIAL, sans-serif", "ARIAL, sans-serif"),
    ],
)
def test_email_safe_font_stack_returns_expected_stack(raw: str, expected: str) -> None:
    """email_safe_font_stack filters the CSS font stack to email-safe names."""
    assert email_safe_font_stack(raw) == expected


def test_email_safe_font_stack_custom_only_keeps_the_generic_and_warns() -> None:
    with pytest.warns(UserWarning, match="email-safe allowlist"):
        result = email_safe_font_stack('"DM Sans", system-ui, sans-serif')

    assert result == "sans-serif"


# ---------------------------------------------------------------------------
# extract_font_family — Task 2.2 (settings-level derivation)
# ---------------------------------------------------------------------------


def test_extract_font_family_missing_token_raises() -> None:
    """When fls-font-sans is absent, EmailThemeError is raised (no silent fallback)."""
    token_map: dict[str, str] = {}
    with pytest.raises(EmailThemeError, match="--fls-font-sans"):
        extract_font_family(token_map)


def test_extract_font_family_present_token_delegates_to_email_safe_font_stack() -> None:
    """When fls-font-sans is present, the email-safe stack is returned."""
    token_map = {"fls-font-sans": "Arial, sans-serif"}
    result = extract_font_family(token_map)
    assert result == "Arial, sans-serif"


# ---------------------------------------------------------------------------
# extract_button_radius — Task 2.3
# ---------------------------------------------------------------------------


def test_extract_button_radius_missing_token_raises() -> None:
    """When fls-radius-md is absent, EmailThemeError is raised (no silent fallback)."""
    token_map: dict[str, str] = {}
    with pytest.raises(EmailThemeError, match="--fls-radius-md"):
        extract_button_radius(token_map)


@pytest.mark.parametrize(
    "raw",
    [
        "6px",
        "0.375rem",
        "0.5em",
        "0",
        "50%",
        "  8px  ",
    ],
)
def test_extract_button_radius_accepts_length_literals(raw: str) -> None:
    """Bare CSS length literals are returned (stripped)."""
    token_map = {"fls-radius-md": raw}
    result = extract_button_radius(token_map)
    assert result == raw.strip()


@pytest.mark.parametrize(
    "raw",
    [
        "0} body{display:none",
        "6px; color: red",
        "calc(1rem + 2px)",
        "red",
        "6",
        "",
    ],
)
def test_extract_button_radius_rejects_non_length_and_raises(raw: str) -> None:
    """A value that is not a plain length raises (no CSS injection, no fallback)."""
    token_map = {"fls-radius-md": raw}
    with pytest.raises(EmailThemeError, match=re.escape(repr(raw.strip()))):
        extract_button_radius(token_map)


# ---------------------------------------------------------------------------
# image_dimensions / email_logo_dimensions
# ---------------------------------------------------------------------------

_LOGO_STATIC_PATH = "images/first_class_logo.png"


def test_image_dimensions_reads_png_intrinsic_size(tmp_path: Path) -> None:
    """image_dimensions reads a PNG's intrinsic (width, height) from its header."""
    w, h = 320, 200
    png = tmp_path / "probe.png"
    png.write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + struct.pack(">II", w, h)
    )
    assert image_dimensions(str(png)) == (w, h)


def test_image_dimensions_returns_none_for_non_image(make_temp_file) -> None:
    """A non-image file yields None rather than raising."""
    not_an_image = make_temp_file(".css", "--color-primary: #2B6CB0;")
    assert image_dimensions(str(not_an_image)) is None


def test_image_dimensions_returns_none_for_missing_file(tmp_path) -> None:
    """A path that does not exist yields None."""
    assert image_dimensions(str(tmp_path / "nope.png")) is None


def test_email_logo_dimensions_scales_to_display_height(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The logo is scaled to the fixed display height with width preserving ratio."""
    from django.contrib.staticfiles import finders

    # No dependency on any shipped asset: stub the finder to resolve, and feed a
    # controlled native size unrelated to the shipped 512x248 logo.
    monkeypatch.setattr(finders, "find", lambda path: "/nonexistent/logo.png")
    monkeypatch.setattr(email_utils, "image_dimensions", lambda _path: (300, 100))
    # Independent oracle: 300 wide at native height 100, scaled to height 48 -> 144.
    assert email_logo_dimensions(_LOGO_STATIC_PATH) == (144, EMAIL_LOGO_DISPLAY_HEIGHT)


def test_email_logo_dimensions_returns_none_for_unfound_static() -> None:
    """An unresolvable static path yields None (template falls back to height-only)."""
    assert email_logo_dimensions("images/does_not_exist_logo.png") is None


# ---------------------------------------------------------------------------
# get_email_theme
# ---------------------------------------------------------------------------


# A complete, self-contained theme written with sentinel values, so these tests
# exercise get_email_theme's parse/merge/resolve logic without coupling to what
# the real shipped themes happen to be configured with.
_SENTINEL_DEFAULT_CSS = """
@theme {
    --color-primary: #abc123;
    --color-on-primary: #ffffff;
    --color-on-surface: #111111;
    --color-muted: #666666;
    --color-surface: #fefefe;
    --color-surface-2: #eeeeee;
    --color-border: #cccccc;
    --color-header: #abc124;
    --color-on-header: #222222;
    --fls-font-sans: "DM Sans", Arial, sans-serif;
    --fls-radius-md: 0.5rem;
}
"""


def test_get_email_theme_falls_back_to_default_theme_when_active_css_missing(
    tmp_path,
) -> None:
    """A missing *active* theme.css resolves entirely from the default theme."""
    default_css = tmp_path / "default.css"
    default_css.write_text(_SENTINEL_DEFAULT_CSS)
    absent_active = str(tmp_path / "nope" / "theme.css")
    with (
        patch(
            "freedom_ls.accounts.email_utils.default_theme_css_path",
            return_value=str(default_css),
        ),
        patch(
            "freedom_ls.accounts.email_utils.active_theme_css_path",
            return_value=absent_active,
        ),
    ):
        theme = get_email_theme()
    assert theme.color_primary == "#abc123"
    assert theme.color_header == "#abc124"
    assert theme.button_radius == "0.5rem"
    # "DM Sans" is not email-safe and is dropped; Arial survives.
    assert theme.font_family == "Arial, sans-serif"


def test_get_email_theme_overlays_active_theme_over_default(tmp_path) -> None:
    """Tokens in the active theme override the default; absent ones fall through."""
    default_css = tmp_path / "default.css"
    default_css.write_text(_SENTINEL_DEFAULT_CSS)
    active_css = tmp_path / "active.css"
    active_css.write_text("@theme { --color-primary: #def456; }")
    with (
        patch(
            "freedom_ls.accounts.email_utils.default_theme_css_path",
            return_value=str(default_css),
        ),
        patch(
            "freedom_ls.accounts.email_utils.active_theme_css_path",
            return_value=str(active_css),
        ),
    ):
        theme = get_email_theme()
    # Active overrides primary; header (absent from active) stays the default.
    assert theme.color_primary == "#def456"
    assert theme.color_header == "#abc124"


def test_get_email_theme_raises_when_default_theme_css_missing(tmp_path) -> None:
    """A missing *default* theme.css fails loud rather than rendering wrong colours."""
    absent = str(tmp_path / "nope" / "theme.css")
    with (
        patch(
            "freedom_ls.accounts.email_utils.default_theme_css_path",
            return_value=absent,
        ),
        pytest.raises(FileNotFoundError),
    ):
        get_email_theme()


# Integration tests for email templates.
#
# Tests that all email templates render correctly with appropriate context,
# contain expected content, and meet size constraints.


# Fixed sentinel theme values, one per EmailTheme field. These stand in for what
# AccountAdapter.send_mail injects via asdict(get_email_theme()); using fixed
# values (rather than reading the live theme) keeps these template tests from
# breaking whenever a theme is re-skinned. color_primary and color_header are
# deliberately distinct, and font_family keeps a quoted multi-word name so the
# premailer autoescape regression test stays meaningful.
EMAIL_THEME_CONTEXT: dict[str, str] = {
    "color_primary": "#abc123",
    "color_on_primary": "#ffffff",
    "color_foreground": "#111111",
    "color_muted": "#666666",
    "color_surface": "#fefefe",
    "color_surface_2": "#eeeeee",
    "color_border": "#cccccc",
    "color_header": "#abc124",
    "color_on_header": "#222222",
    "font_family": '"Helvetica Neue", Arial, sans-serif',
    "button_radius": "0.375rem",
}


# Base context shared by all email templates; email_label is the branding label.
EMAIL_SETTINGS_CONTEXT: dict[str, str | None] = {
    **EMAIL_THEME_CONTEXT,
    "email_label": "TestSite",
}


# Security context for notification emails
SECURITY_CONTEXT: dict[str, str] = {
    "ip": "192.168.1.100",
    "user_agent": "Mozilla/5.0 TestBrowser",
    "timestamp": "2026-03-01 12:00:00 UTC",
}


# Max allowed size for rendered HTML emails
MAX_EMAIL_SIZE_BYTES = 102_400  # 100KB


@pytest.fixture
def base_context(mock_site_context: object) -> dict[str, object]:
    """Provide base context for rendering email templates."""
    return {
        **EMAIL_SETTINGS_CONTEXT,
        "current_site": mock_site_context,
    }


# ---------------------------------------------------------------------------
# 1. Base template rendering tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestBaseEmailTemplate:
    """Tests for emails/base_email.html base template."""

    def test_base_email_carries_label_colours_and_font_within_the_size_limit(
        self, base_context: dict[str, object]
    ) -> None:
        """color_primary is inlined only onto buttons and links, which the bare
        base template has none of, so the header pair is the brand colour check.

        Quoted family names like "Helvetica Neue" were once escaped to &quot;
        inside the <style> block, which cssutils could not parse, so premailer
        dropped the whole font-family property.
        """
        html = render_to_string("emails/base_email.html", base_context)

        assert "TestSite" in html
        assert EMAIL_THEME_CONTEXT["color_header"] in html
        assert EMAIL_THEME_CONTEXT["color_on_header"] in html
        assert "font-family" in html
        assert "Helvetica Neue" in html or "Arial" in html
        assert len(html.encode("utf-8")) < MAX_EMAIL_SIZE_BYTES


# ---------------------------------------------------------------------------
# 2. Notification template rendering tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestNotificationBaseTemplate:
    """Tests for emails/base_notification_email.html."""

    def test_notification_contains_the_security_details(
        self, base_context: dict[str, object]
    ) -> None:
        context = {**base_context, **SECURITY_CONTEXT}

        html = render_to_string("emails/base_notification_email.html", context)

        assert [value for value in SECURITY_CONTEXT.values() if value not in html] == []


# ---------------------------------------------------------------------------
# 3. Allauth email type rendering tests (parametrized)
# ---------------------------------------------------------------------------

# Each tuple: (template_name, extra_context, values the message must carry)
ALLAUTH_EMAIL_TYPES: list[tuple[str, dict[str, str], list[str]]] = [
    (
        "email_confirmation",
        {
            "activate_url": "https://testsite/confirm/abc123",
            "key": "abc123",  # pragma: allowlist secret
        },
        ["https://testsite/confirm/abc123"],
    ),
    (
        "email_confirmation_signup",
        {
            "activate_url": "https://testsite/confirm/signup456",
            "key": "signup456",  # pragma: allowlist secret
        },
        ["https://testsite/confirm/signup456"],
    ),
    (
        "password_reset_key",
        {
            "password_reset_url": "https://testsite/reset/key789",  # pragma: allowlist secret
        },
        ["https://testsite/reset/key789"],
    ),
    (
        "unknown_account",
        {
            "email": "unknown@example.com",
            "signup_url": "https://testsite/signup",
        },
        ["unknown@example.com", "https://testsite/signup"],
    ),
    (
        "login_code",
        {
            "code": "847293",
            "email": "user@example.com",
        },
        ["847293"],
    ),
    (
        "account_already_exists",
        {
            "email": "existing@example.com",
            "password_reset_url": "https://testsite/reset",  # pragma: allowlist secret
            "signup_url": "https://testsite/signup",
        },
        ["existing@example.com", "https://testsite/reset"],
    ),
]


NOTIFICATION_EMAIL_TYPES: list[tuple[str, dict[str, str], list[str]]] = [
    ("password_changed", {}, []),
    ("password_set", {}, []),
    ("password_reset", {}, ["TestSite"]),
    (
        "email_changed",
        {
            "from_email": "old@example.com",
            "to_email": "new@example.com",
        },
        ["old@example.com", "new@example.com"],
    ),
    ("email_confirm", {}, []),
    (
        "email_deleted",
        {
            "deleted_email": "removed@example.com",
        },
        ["removed@example.com"],
    ),
]


@pytest.mark.django_db
class TestAllauthMessageEmails:
    """Tests for allauth message-type email templates (non-notification)."""

    @pytest.mark.parametrize("suffix", ["html", "txt"])
    @pytest.mark.parametrize(
        ("template_name", "extra_context", "values"),
        ALLAUTH_EMAIL_TYPES,
        ids=[t[0] for t in ALLAUTH_EMAIL_TYPES],
    )
    def test_message_carries_its_values(
        self,
        base_context: dict[str, object],
        template_name: str,
        extra_context: dict[str, str],
        values: list[str],
        suffix: str,
    ) -> None:
        user = UserFactory(first_name="Alice", last_name="Smith")
        context = {**base_context, "user": user, **extra_context}

        rendered = render_to_string(
            f"account/email/{template_name}_message.{suffix}", context
        )

        assert rendered.strip()
        assert [value for value in values if value not in rendered] == []


@pytest.mark.django_db
class TestAllauthNotificationEmails:
    """Tests for allauth notification-type email templates (with security info)."""

    @pytest.mark.parametrize("suffix", ["html", "txt"])
    @pytest.mark.parametrize(
        ("template_name", "extra_context", "values"),
        NOTIFICATION_EMAIL_TYPES,
        ids=[t[0] for t in NOTIFICATION_EMAIL_TYPES],
    )
    def test_notification_carries_its_values_and_the_security_details(
        self,
        base_context: dict[str, object],
        template_name: str,
        extra_context: dict[str, str],
        values: list[str],
        suffix: str,
    ) -> None:
        user = UserFactory(first_name="Alice", last_name="Smith")
        context = {**base_context, "user": user, **SECURITY_CONTEXT, **extra_context}

        rendered = render_to_string(
            f"account/email/{template_name}_message.{suffix}", context
        )

        expected = [*values, *SECURITY_CONTEXT.values()]
        assert [value for value in expected if value not in rendered] == []


# ---------------------------------------------------------------------------
# 4. Header logo / label tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHeaderLogo:
    """Tests for logo vs text rendering in the email header, driven by email_logo_url."""

    def test_logo_without_dimensions_is_an_img_with_its_url_label_and_height_only(
        self, base_context: dict[str, object]
    ) -> None:
        logo_url = "https://example.com/static/images/logo.png"
        context = {**base_context, "email_logo_url": logo_url, "email_label": "MyBrand"}

        html = render_to_string("emails/base_email.html", context)

        (img,) = lxml.html.fromstring(html).cssselect("img")
        assert (img.get("src"), img.get("alt")) == (logo_url, "MyBrand")
        assert (img.get("height"), img.get("width")) == ("48", None)

    def test_header_shows_h1_text_label_when_logo_url_is_none(
        self, base_context: dict[str, object]
    ) -> None:
        """When email_logo_url is None, header shows the email_label in an h1 and no img."""
        context = {**base_context, "email_logo_url": None, "email_label": "MyBrand"}
        html = render_to_string("emails/base_email.html", context)
        assert "MyBrand" in html
        assert "<img" not in html

    def test_header_text_fallback_uses_current_site_name_when_no_email_label(
        self, base_context: dict[str, object]
    ) -> None:
        """Back-compat: without email_label in context, the site name from current_site is shown."""
        context = {k: v for k, v in base_context.items() if k != "email_label"}
        context["email_logo_url"] = None
        html = render_to_string("emails/base_email.html", context)
        assert "TestSite" in html

    def test_plain_text_contains_email_label_and_no_static_url(
        self, base_context: dict[str, object]
    ) -> None:
        """Plain-text base template contains email_label and no /static/ URL."""
        context = {**base_context, "email_label": "BrandName"}
        txt = render_to_string("emails/base_email.txt", context)
        assert "BrandName" in txt
        assert "/static/" not in txt

    def test_plain_text_falls_back_to_site_name_without_email_label(
        self, base_context: dict[str, object]
    ) -> None:
        """Back-compat: plain text shows current_site.name when email_label not in context."""
        context = {k: v for k, v in base_context.items() if k != "email_label"}
        txt = render_to_string("emails/base_email.txt", context)
        assert "TestSite" in txt

    def test_logo_img_uses_computed_width_and_height_when_provided(
        self, base_context: dict[str, object]
    ) -> None:
        """Given logo dimensions, the img carries matching width/height and no max-height."""
        context = {
            **base_context,
            "email_logo_url": "https://example.com/static/images/logo.png",
            "email_logo_width": 99,
            "email_logo_height": 48,
        }
        html = render_to_string("emails/base_email.html", context)
        assert 'width="99"' in html
        assert 'height="48"' in html


# ---------------------------------------------------------------------------
# 4b. Adapter-level tests for send_mail context composition
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAdapterSendMailContext:
    """Tests that AccountAdapter.send_mail injects email_logo_url and email_label."""

    @staticmethod
    def _capture_send_mail_context(mock_site_context) -> dict:
        """Run AccountAdapter.send_mail with no request and return the rendered context.

        render_mail is patched to capture the context dict the adapter composes,
        and the allauth request context is forced to None (mail sent outside a
        web request). FORCE_SITE_NAME is pinned to the fixture's site because it
        is the only thing that names a tenant without a request -- unpinned, the
        adapter refuses to send rather than guess which tenant it is branding.
        """
        from unittest.mock import MagicMock, patch

        from django.test import override_settings

        from freedom_ls.accounts.allauth_account_adapter import AccountAdapter

        captured: dict = {}
        adapter = AccountAdapter(request=None)

        with (
            override_settings(FORCE_SITE_NAME=mock_site_context.name),
            patch.object(adapter, "render_mail") as mock_render_mail,
            patch(
                "freedom_ls.accounts.allauth_account_adapter.allauth_context"
            ) as mock_ctx,
        ):
            mock_ctx.request = None

            def capture_ctx(template_prefix, email, ctx):
                captured.update(ctx)
                m = MagicMock()
                m.send = MagicMock()
                return m

            mock_render_mail.side_effect = capture_ctx
            adapter.send_mail("account/email/login_code", "user@example.com", {})

        return captured

    def test_send_mail_injects_absolute_logo_url_when_logo_path_set(
        self, mock_site_context, settings
    ) -> None:
        """send_mail should compose an absolute http(s)://domain/static/path URL for email_logo_url."""
        settings.EMAIL_LOGO_STATIC_PATH = "images/test_logo.png"
        settings.HEADER_LOGO_STATIC_PATH = None
        settings.HEADER_TITLE = ""
        settings.ACCOUNT_DEFAULT_HTTP_PROTOCOL = "http"

        captured = self._capture_send_mail_context(mock_site_context)

        assert "email_logo_url" in captured
        logo_url = captured["email_logo_url"]
        assert logo_url is not None
        # Must be absolute: starts with http:// or https://
        assert logo_url.startswith("http://") or logo_url.startswith("https://")
        # Must contain the static path
        assert "images/test_logo.png" in logo_url

    def test_send_mail_email_label_uses_header_title_when_set(
        self, mock_site_context, settings
    ) -> None:
        """send_mail sets email_label to HEADER_TITLE when it is configured."""
        settings.HEADER_TITLE = "MyProduct"
        settings.EMAIL_LOGO_STATIC_PATH = None
        settings.HEADER_LOGO_STATIC_PATH = None

        captured = self._capture_send_mail_context(mock_site_context)

        assert captured.get("email_label") == "MyProduct"

    def test_send_mail_with_no_branding_settings_uses_the_site_name_and_no_logo(
        self, mock_site_context, settings
    ) -> None:
        settings.HEADER_TITLE = ""
        settings.EMAIL_LOGO_STATIC_PATH = None
        settings.HEADER_LOGO_STATIC_PATH = None

        captured = self._capture_send_mail_context(mock_site_context)

        assert captured.get("email_label") == "TestSite"
        assert captured.get("email_logo_url") is None

    def test_send_mail_uses_header_logo_path_when_email_logo_path_unset(
        self, mock_site_context, settings
    ) -> None:
        """send_mail falls back to HEADER_LOGO_STATIC_PATH when EMAIL_LOGO_STATIC_PATH is None."""
        settings.EMAIL_LOGO_STATIC_PATH = None
        settings.HEADER_LOGO_STATIC_PATH = "images/header_logo.png"
        settings.HEADER_TITLE = ""
        settings.ACCOUNT_DEFAULT_HTTP_PROTOCOL = "http"

        captured = self._capture_send_mail_context(mock_site_context)

        logo_url = captured.get("email_logo_url")
        assert logo_url is not None
        assert "images/header_logo.png" in logo_url


# ---------------------------------------------------------------------------
# 5. Greeting personalization test
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCtaButtonRadius:
    """CTA buttons must use the theme-driven radius, not a hardcoded value."""

    CTA_TEMPLATES: list[tuple[str, dict[str, str]]] = [
        (
            "email_confirmation",
            {"activate_url": "https://testsite/confirm", "key": "k"},
        ),
        (
            "password_reset_key",
            {
                "password_reset_url": "https://testsite/reset",  # pragma: allowlist secret
            },
        ),
        (
            "account_already_exists",
            {
                "email": "e@example.com",
                "password_reset_url": "https://testsite/reset",  # pragma: allowlist secret
                "signup_url": "https://testsite/signup",
            },
        ),
        (
            "unknown_account",
            {"email": "e@example.com", "signup_url": "https://testsite/signup"},
        ),
    ]

    def test_cta_uses_button_radius_not_hardcoded(
        self, base_context: dict[str, object]
    ) -> None:
        user = UserFactory(first_name="Alice", last_name="Smith")
        context = {
            **base_context,
            "user": user,
            "button_radius": "13px",  # distinctive sentinel
        }

        without_radius = [
            name
            for name, extra_context in self.CTA_TEMPLATES
            if "border-radius: 13px"
            not in render_to_string(
                f"account/email/{name}_message.html", {**context, **extra_context}
            )
        ]

        assert without_radius == []


@pytest.mark.django_db
class TestBodyBrandLabel:
    """Message bodies should refer to the brand label, not the raw site name."""

    @pytest.mark.parametrize(
        ("template_name", "extra_context"),
        [
            (
                "password_reset_key",
                {
                    "password_reset_url": "https://testsite/reset/k",  # pragma: allowlist secret
                },
            ),
            (
                "account_already_exists",
                {
                    "email": "e@example.com",
                    "password_reset_url": "https://testsite/reset",  # pragma: allowlist secret
                    "signup_url": "https://testsite/signup",
                },
            ),
            (
                "unknown_account",
                {"email": "e@example.com", "signup_url": "https://testsite/signup"},
            ),
        ],
    )
    def test_body_uses_email_label_over_site_name(
        self,
        base_context: dict[str, object],
        template_name: str,
        extra_context: dict[str, str],
    ) -> None:
        """The body shows email_label (brand) even when it differs from the site name."""
        user = UserFactory(first_name="Alice", last_name="Smith")
        context = {
            **base_context,
            "user": user,
            "email_label": "BrandCo",
            **extra_context,
        }
        html = render_to_string(f"account/email/{template_name}_message.html", context)
        # mock_site_context name is "TestSite"; the body must use the brand label.
        assert "BrandCo" in html
        assert "TestSite" not in html


@pytest.mark.django_db
class TestGreetingPersonalization:
    """Tests for personalized greeting in emails."""

    @pytest.mark.parametrize("first_name", ["Alice", ""])
    def test_greeting_names_the_user_by_first_name_only(
        self, base_context: dict[str, object], first_name: str
    ) -> None:
        user = UserFactory(
            first_name=first_name, last_name="Smith", email="learner@example.com"
        )

        html = render_to_string(
            "emails/base_email.html", {**base_context, "user": user}
        )

        assert (first_name in html, "Smith" in html, "learner@example.com" in html) == (
            True,
            False,
            False,
        )


@pytest.mark.django_db
@pytest.mark.parametrize("suffix", ["message.html", "message.txt", "subject.txt"])
def test_password_reset_email_says_reset_for_a_user_who_has_logged_in_before(
    base_context: dict[str, object], suffix: str
) -> None:
    returning = UserFactory(first_name="Alice", last_login=timezone.now())
    new = UserFactory(first_name="Alice", last_login=None)

    words = [
        set(
            re.findall(
                r"\b(?:set|reset)\b",
                render_to_string(
                    f"account/email/password_reset_{suffix}",
                    {**base_context, "user": user, **SECURITY_CONTEXT},
                ),
            )
        )
        for user in (returning, new)
    ]

    # "reset" is also in the advice both versions give, so "set" tells them apart.
    assert ["set" in found for found in words] == [False, True]
    assert "reset" in words[0]


# ---------------------------------------------------------------------------
# 6. Size test for all HTML emails
# ---------------------------------------------------------------------------

ALL_HTML_TEMPLATES: list[tuple[str, dict[str, str]]] = [
    (
        "account/email/email_confirmation_message.html",
        {
            "activate_url": "https://example.com/confirm",
            "key": "abc",  # pragma: allowlist secret
        },
    ),
    (
        "account/email/email_confirmation_signup_message.html",
        {
            "activate_url": "https://example.com/confirm",
            "key": "abc",  # pragma: allowlist secret
        },
    ),
    (
        "account/email/password_reset_key_message.html",
        {"password_reset_url": "https://example.com/reset"},
    ),
    ("account/email/password_reset_message.html", {}),
    (
        "account/email/unknown_account_message.html",
        {"email": "test@example.com", "signup_url": "https://example.com/signup"},
    ),
    (
        "account/email/login_code_message.html",
        {"code": "123456", "email": "test@example.com"},
    ),
    (
        "account/email/account_already_exists_message.html",
        {
            "email": "test@example.com",
            "password_reset_url": "https://example.com/reset",
            "signup_url": "https://example.com/signup",
        },
    ),
    ("account/email/password_changed_message.html", {**SECURITY_CONTEXT}),
    ("account/email/password_set_message.html", {**SECURITY_CONTEXT}),
    (
        "account/email/email_changed_message.html",
        {
            "from_email": "old@example.com",
            "to_email": "new@example.com",
            **SECURITY_CONTEXT,
        },
    ),
    ("account/email/email_confirm_message.html", {**SECURITY_CONTEXT}),
    (
        "account/email/email_deleted_message.html",
        {"deleted_email": "removed@example.com", **SECURITY_CONTEXT},
    ),
]


@pytest.mark.django_db
class TestEmailSizeConstraints:
    """Tests that all rendered HTML emails stay under the 100KB limit."""

    def test_every_html_email_is_under_100kb(
        self, base_context: dict[str, object]
    ) -> None:
        user = UserFactory(first_name="Alice", last_name="Smith")
        context = {**base_context, "user": user}

        oversized = [
            path
            for path, extra_context in ALL_HTML_TEMPLATES
            if len(render_to_string(path, {**context, **extra_context}).encode("utf-8"))
            >= MAX_EMAIL_SIZE_BYTES
        ]

        assert oversized == []
