import pytest

from django.test import Client


def _report_only_directives(client: Client) -> dict[str, str]:
    """The home page's report-only CSP, keyed by directive name."""
    response = client.get("/")
    header = response.get("Content-Security-Policy-Report-Only", "")
    return dict(
        directive.strip().split(" ", 1)
        for directive in header.split(";")
        if directive.strip()
    )


@pytest.mark.django_db
def test_csp_report_only_header_allows_what_the_pages_load(
    client: Client, mock_site_context: None
) -> None:
    directives = _report_only_directives(client)

    assert "'self'" in directives["default-src"]
    # Audio is served from the site itself.
    assert "'self'" in directives["media-src"]
    # htmx, Alpine and Chart.js
    assert "https://cdn.jsdelivr.net" in directives["script-src"]

    # GA4 and PostHog
    assert "https://www.googletagmanager.com" in directives["script-src"]
    assert "https://*.i.posthog.com" in directives["script-src"]
    assert "https://*.google-analytics.com" in directives["img-src"]
    assert "https://www.googletagmanager.com" in directives["img-src"]
    assert "https://*.google-analytics.com" in directives["connect-src"]
    assert "https://*.analytics.google.com" in directives["connect-src"]
    assert "https://www.googletagmanager.com" in directives["connect-src"]
    assert "https://*.i.posthog.com" in directives["connect-src"]

    # Google Ads conversion tracking
    assert "https://www.googleadservices.com" in directives["script-src"]
    assert "https://www.google.com" in directives["script-src"]
    assert "https://googleads.g.doubleclick.net" in directives["script-src"]
    assert "https://pagead2.googlesyndication.com" in directives["script-src"]
    assert "https://www.google.co.za" in directives["script-src"]
    assert "https://www.googleadservices.com" in directives["img-src"]
    assert "https://googleads.g.doubleclick.net" in directives["img-src"]
    assert "https://pagead2.googlesyndication.com" in directives["img-src"]
    assert "https://www.google.com" in directives["img-src"]
    assert "https://www.google.co.za" in directives["img-src"]
    assert "https://www.googleadservices.com" in directives["connect-src"]
    assert "https://googleads.g.doubleclick.net" in directives["connect-src"]
    assert "https://pagead2.googlesyndication.com" in directives["connect-src"]
    assert "https://www.google.com" in directives["connect-src"]
    assert "https://www.google.co.za" in directives["connect-src"]
    assert "https://ad.doubleclick.net" in directives["connect-src"]
    assert "https://www.googletagmanager.com" in directives["frame-src"]
    assert "https://googleads.g.doubleclick.net" in directives["frame-src"]

    # Meta pixel
    assert "https://connect.facebook.net" in directives["script-src"]
    assert "https://www.facebook.com" in directives["img-src"]
    assert "https://www.facebook.com" in directives["connect-src"]
    assert "https://connect.facebook.net" in directives["connect-src"]

    # TikTok pixel
    assert "https://analytics.tiktok.com" in directives["script-src"]
    assert "https://analytics.tiktok.com" in directives["connect-src"]
    assert "https://analytics-ipv6.tiktokw.us" in directives["connect-src"]
