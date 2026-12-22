"""Browser flow for the toast playground's browser-raised buttons."""

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.conftest import reverse_url

URLCONF = "freedom_ls.qa_helpers.tests.playwright.urls"


@pytest.mark.playwright
@pytest.mark.dev_tooling
@pytest.mark.fls_internal
@pytest.mark.urls(URLCONF)
@pytest.mark.django_db(transaction=True)
def test_each_browser_raised_button_shows_the_toast_it_names(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    """Pressing a browser-raised button used to show no toast at all."""
    page = logged_in_page
    page.goto(reverse_url(live_server, "qa_helpers:toasts_playground", urlconf=URLCONF))
    buttons = [
        # button name, message, severity, region, persistent
        ("success", "Raised success", "success", "polite", False),
        ("info", "Raised info", "info", "polite", False),
        ("warning", "Raised warning", "warning", "polite", False),
        ("error", "Raised error", "error", "assertive", False),
        ("debug", "Raised debug", "debug", "polite", False),
        ("persistent info", "Raised persistent info", "info", "polite", True),
        (
            "assertive warning",
            "Raised assertive warning",
            "warning",
            "assertive",
            False,
        ),
        ("<b> in text", "<b>bold?</b> shown as text", "info", "polite", False),
    ]

    for name, message, severity, region, persistent in buttons:
        page.get_by_role("button", name=name, exact=True).click()

        toast = page.locator(f"#toast-region-{region} [data-severity]").filter(
            has_text=message
        )
        expect(toast, f"{name}: toast").to_be_visible()
        expect(toast, f"{name}: severity").to_have_attribute("data-severity", severity)
        expect(
            toast.and_(page.locator("[data-persistent]")), f"{name}: persistent"
        ).to_have_count(int(persistent))
