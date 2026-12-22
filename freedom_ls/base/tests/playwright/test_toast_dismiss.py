"""E2E tests for toast dismissal and stack ordering.

Covers two toast defects:

- Clicking the close button must remove the toast root from the
  DOM (not just hide it). Previously `dismiss()` referenced `this.$el`,
  which Alpine binds to the close *button* when the handler fires from
  `x-on:click` on the button — leaving the toast root attached forever
  and silently breaking the stacking-cap accounting.
- The newest toast must render at the bottom of the stack
  (closest to the viewport edge) in the bottom-anchored
  layout. Previously the regions used `flex flex-col-reverse`, so
  the most recently appended DOM child (the newest toast) rendered at
  the top of the column.

The test injects toast markup directly into the live ARIA regions —
this isolates the Alpine `toast` component's behaviour from any
particular server flow and matches how a manual check would drive them.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.conftest import reverse_url


def _inject_toast(
    page: Page,
    region_id: str,
    toast_id: str,
    severity: str,
    persistent: bool = False,
) -> None:
    """Append a minimal Alpine-bound toast to one of the ARIA regions.

    Alpine.js 3's mutation observer picks up the new ``x-data`` node and
    instantiates the `toast` component naturally, so timers and event
    handlers wire up the same as a server-rendered toast.
    """
    page.evaluate(
        """
        ({ regionId, toastId, severity, persistent }) => {
            const region = document.getElementById(regionId);
            const div = document.createElement('div');
            div.innerHTML = `
                <div id="${toastId}"
                     x-data="toast"
                     data-severity="${severity}"
                     ${persistent ? "data-persistent" : ""}
                     aria-atomic="true"
                     x-show="show"
                     x-on:keydown.escape="onKeydown"
                     class="pointer-events-auto bg-surface rounded-lg p-4 w-96">
                    <p>Test ${toastId}</p>
                    <button x-on:click="dismiss"
                            type="button"
                            aria-label="Dismiss notification">X</button>
                </div>`.trim();
            region.appendChild(div.firstElementChild);
        }
        """,
        {
            "regionId": region_id,
            "toastId": toast_id,
            "severity": severity,
            "persistent": persistent,
        },
    )


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_toast_dismissal_and_stack_order(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    """Dismissing a toast removes its root from the DOM, then new toasts stack newest-lowest.

    The toast root used to stay attached after the close-button click (only the
    button itself was removed), which broke `_enforceCap`'s child-count
    accounting and leaked window blur/focus listeners. The newest toast must
    sit closest to the viewport edge: older toasts are pushed up, so the most
    recently inserted toast has the largest y-coordinate of the stack.
    """
    page = logged_in_page
    # A signed-in page starts on about:blank, which has no toast regions.
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    # An error toast is persistent: no auto-dismiss timer races the click.
    _inject_toast(
        page,
        region_id="toast-region-assertive",
        toast_id="toast-dismissed",
        severity="error",
    )
    toast = page.locator("#toast-dismissed")
    expect(toast).to_be_visible()

    toast.get_by_role("button", name="Dismiss notification").click()

    # `dismiss()` waits for the leave transition (~150ms) before removing
    # the element via setTimeout(..., 200). Playwright's auto-waiting
    # `to_have_count(0)` covers the timing.
    expect(toast).to_have_count(0)

    for i in (1, 2, 3):
        _inject_toast(
            page,
            region_id="toast-region-assertive",
            toast_id=f"toast-stack-{i}",
            severity="error",
        )
    for i in (1, 2, 3):
        expect(page.locator(f"#toast-stack-{i}")).to_be_visible()

    boxes = [page.locator(f"#toast-stack-{i}").bounding_box() for i in (1, 2, 3)]
    ys = []
    for box in boxes:
        assert box is not None
        ys.append(box["y"])
    assert ys[0] < ys[1] < ys[2], (
        f"Expected newest toast at bottom of stack; got y={ys}"
    )


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_persistent_warning_outlasts_the_warning_timeout_and_closes_on_demand(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    page = logged_in_page
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    _inject_toast(page, "toast-region-polite", "toast-persist", "warning", True)
    _inject_toast(page, "toast-region-polite", "toast-plain-warning", "warning")
    _inject_toast(page, "toast-region-polite", "toast-plain-success", "success")
    persistent = page.locator("#toast-persist")
    expect(persistent).to_be_visible()

    # Success closes at 5 s and a plain warning at 7 s; the persistent one stays.
    expect(page.locator("#toast-plain-success")).to_have_count(0, timeout=6500)
    expect(page.locator("#toast-plain-warning")).to_be_visible()
    expect(page.locator("#toast-plain-warning")).to_have_count(0, timeout=3500)
    page.wait_for_timeout(1000)
    expect(persistent).to_be_visible()

    persistent.get_by_role("button", name="Dismiss notification").click()
    expect(persistent).to_have_count(0)

    _inject_toast(page, "toast-region-polite", "toast-persist-escape", "warning", True)
    escaped = page.locator("#toast-persist-escape")
    expect(escaped).to_be_visible()
    escaped.get_by_role("button", name="Dismiss notification").focus()
    page.keyboard.press("Escape")
    expect(escaped).to_have_count(0)


def _raise_toast(page: Page, detail: dict[str, object]) -> None:
    page.evaluate(
        "(detail) => window.dispatchEvent(new CustomEvent('show-toast', {detail}))",
        detail,
    )


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_browser_raised_toast_is_routed_to_its_region_and_shows_text_literally(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    page = logged_in_page
    page.goto(reverse_url(live_server, "accounts:account_profile"))
    polite = page.locator("#toast-region-polite")
    assertive = page.locator("#toast-region-assertive")

    _raise_toast(page, {"message": "Plain warning", "severity": "warning"})
    _raise_toast(
        page, {"message": "Urgent warning", "severity": "warning", "assertive": True}
    )
    _raise_toast(page, {"message": "Broken", "severity": "error"})
    _raise_toast(page, {"message": "<b>x</b>", "severity": "info"})

    expect(polite.get_by_text("Plain warning")).to_be_visible()
    expect(assertive.get_by_text("Urgent warning")).to_be_visible()
    expect(assertive.get_by_text("Broken")).to_be_visible()
    expect(polite.get_by_text("<b>x</b>")).to_be_visible()
    assert polite.locator("b").count() == 0


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_persistent_browser_raised_toast_stays_until_closed(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    page = logged_in_page
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    _raise_toast(page, {"message": "Stays", "severity": "success", "persistent": True})
    _raise_toast(page, {"message": "Goes", "severity": "success"})
    stays = page.locator("#toast-region-polite").get_by_text("Stays")
    expect(stays).to_be_visible()

    expect(page.get_by_text("Goes")).to_have_count(0, timeout=6500)
    expect(stays).to_be_visible()

    page.locator("#toast-region-polite").get_by_role(
        "button", name="Dismiss notification"
    ).click()
    expect(stays).to_have_count(0)


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_an_assertive_browser_raised_warning_does_not_count_against_the_polite_cap(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    page = logged_in_page
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    for i in range(5):
        _raise_toast(
            page,
            {"message": f"Polite {i}", "severity": "info", "persistent": True},
        )
    _raise_toast(
        page,
        {
            "message": "Assertive warning",
            "severity": "warning",
            "assertive": True,
            "persistent": True,
        },
    )

    expect(
        page.locator("#toast-region-assertive").get_by_text("Assertive warning")
    ).to_be_visible()
    for i in range(5):
        expect(
            page.locator("#toast-region-polite").get_by_text(f"Polite {i}")
        ).to_be_visible()


def _toast_gaps(page: Page) -> list[float]:
    """Vertical space between each pair of neighbouring toasts, once all have settled."""
    page.wait_for_function(
        """() => [...document.querySelectorAll('#toast-container > div > [x-data]')]
            .every((toast) => !toast.matches('.transition'))"""
    )
    gaps: list[float] = page.evaluate(
        """() => {
            const boxes = [...document.querySelectorAll('#toast-container > div > [x-data]')]
                .map((toast) => toast.getBoundingClientRect());
            return boxes.slice(1).map((box, i) => box.top - boxes[i].bottom);
        }"""
    )
    return gaps


def _space_between_regions(page: Page) -> float:
    space: float = page.evaluate(
        """() => document.getElementById('toast-region-assertive').getBoundingClientRect().top
            - document.getElementById('toast-region-polite').getBoundingClientRect().bottom"""
    )
    return space


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_polite_and_assertive_toasts_are_spaced_like_neighbours_in_one_region(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    """The last polite toast and the first assertive toast used to touch."""
    page = logged_in_page
    page.goto(reverse_url(live_server, "accounts:account_profile"))
    polite = page.locator("#toast-region-polite")
    assertive = page.locator("#toast-region-assertive")

    for message in ("First", "Second"):
        _raise_toast(page, {"message": message, "severity": "info", "persistent": True})
    expect(polite.get_by_text("Second")).to_be_visible()
    assert _space_between_regions(page) == 0, "space added with only polite toasts"

    for message in ("Third", "Fourth"):
        _raise_toast(page, {"message": message, "severity": "error"})
    expect(assertive.get_by_text("Fourth")).to_be_visible()
    assert _toast_gaps(page) == [8, 8, 8], "uneven gaps between neighbouring toasts"

    dismiss = polite.get_by_role("button", name="Dismiss notification")
    dismiss.first.click()
    expect(polite.get_by_text("First")).to_have_count(0)
    dismiss.click()
    expect(polite.get_by_text("Second")).to_have_count(0)
    assert _space_between_regions(page) == 0, "space added with only assertive toasts"


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_browser_raised_toast_shows_where_random_uuid_is_missing(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    """Browsers offer crypto.randomUUID only on https and localhost, so on a site
    served over plain http raising a toast used to fail.
    """
    page = logged_in_page
    page.add_init_script("delete Crypto.prototype.randomUUID")
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    _raise_toast(page, {"message": "First", "severity": "warning"})
    _raise_toast(page, {"message": "Second", "severity": "warning"})

    toasts = page.locator("#toast-region-polite [data-severity]")
    expect(toasts).to_have_count(2)
    ids = toasts.evaluate_all("(cards) => cards.map((card) => card.id)")
    assert len(set(ids)) == 2, f"each toast has its own id: {ids}"
