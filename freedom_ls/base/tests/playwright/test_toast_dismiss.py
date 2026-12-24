"""The `toast` Alpine component, on toasts put into the live ARIA regions.

Toasts are injected as markup or raised with a `show-toast` event, so no server
flow is needed to produce them.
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


def _raise_toast(page: Page, detail: dict[str, object]) -> None:
    page.evaluate(
        "(detail) => window.dispatchEvent(new CustomEvent('show-toast', {detail}))",
        detail,
    )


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


def _empty_toast_regions(page: Page) -> None:
    page.evaluate(
        """() => document
            .querySelectorAll('#toast-region-polite > *, #toast-region-assertive > *')
            .forEach((toast) => toast.remove())"""
    )


def _check_timed_toasts_close_and_persistent_ones_wait(page: Page) -> None:
    """Must run before any click: a pointer resting on a toast pauses its timer."""
    _inject_toast(page, "toast-region-polite", "toast-persist", "warning", True)
    _inject_toast(page, "toast-region-polite", "toast-plain-warning", "warning")
    _inject_toast(page, "toast-region-polite", "toast-plain-success", "success")
    _raise_toast(page, {"message": "Stays", "severity": "success", "persistent": True})
    _raise_toast(page, {"message": "Goes", "severity": "success"})
    persistent = page.locator("#toast-persist")
    plain_warning = page.locator("#toast-plain-warning")
    stays = page.locator("#toast-region-polite [data-severity]", has_text="Stays")
    expect(persistent, "persistent warning is shown").to_be_visible()
    expect(stays, "persistent raised toast is shown").to_be_visible()

    # Success closes at 5 s and a plain warning at 7 s; a persistent toast stays.
    page.clock.run_for(5_500)
    expect(
        page.locator("#toast-plain-success"), "success toast closes by itself"
    ).to_have_count(0)
    expect(
        page.get_by_text("Goes"), "raised success toast closes by itself"
    ).to_have_count(0)
    expect(plain_warning, "a warning outlasts a success toast").to_be_visible()

    page.clock.run_for(2_000)
    expect(plain_warning, "warning closes by itself").to_have_count(0)

    page.clock.run_for(60_000)
    expect(persistent, "persistent warning stays open").to_be_visible()
    expect(stays, "persistent raised toast stays open").to_be_visible()

    persistent.get_by_role("button", name="Dismiss notification").click()
    expect(persistent, "persistent warning closes on demand").to_have_count(0)
    stays.get_by_role("button", name="Dismiss notification").click()
    expect(stays, "persistent raised toast closes on demand").to_have_count(0)

    _inject_toast(page, "toast-region-polite", "toast-persist-escape", "warning", True)
    escaped = page.locator("#toast-persist-escape")
    expect(escaped, "toast to close with Escape is shown").to_be_visible()
    escaped.get_by_role("button", name="Dismiss notification").focus()
    page.keyboard.press("Escape")
    expect(escaped, "Escape closes the focused toast").to_have_count(0)


def _check_raised_toasts_reach_their_region_as_literal_text(page: Page) -> None:
    polite = page.locator("#toast-region-polite")
    assertive = page.locator("#toast-region-assertive")

    _raise_toast(page, {"message": "Plain warning", "severity": "warning"})
    _raise_toast(
        page, {"message": "Urgent warning", "severity": "warning", "assertive": True}
    )
    _raise_toast(page, {"message": "Broken", "severity": "error"})
    _raise_toast(page, {"message": "<b>x</b>", "severity": "info"})

    expect(polite.get_by_text("Plain warning"), "warning is polite").to_be_visible()
    expect(
        assertive.get_by_text("Urgent warning"), "assertive warning is assertive"
    ).to_be_visible()
    expect(assertive.get_by_text("Broken"), "error is assertive").to_be_visible()
    expect(polite.get_by_text("<b>x</b>"), "markup is shown as text").to_be_visible()
    assert polite.locator("b").count() == 0, "toast text was read as HTML"


def _check_raised_toasts_have_their_own_ids(page: Page) -> None:
    """Browsers offer crypto.randomUUID only on https and localhost, and a site
    served over plain http must still raise toasts.
    """
    _raise_toast(page, {"message": "First", "severity": "warning"})
    _raise_toast(page, {"message": "Second", "severity": "warning"})

    toasts = page.locator("#toast-region-polite [data-severity]")
    expect(toasts, "toasts raised without randomUUID").to_have_count(2)
    ids = toasts.evaluate_all("(cards) => cards.map((card) => card.id)")
    assert len(set(ids)) == 2, f"each toast has its own id: {ids}"


def _check_assertive_warning_is_outside_the_polite_cap(page: Page) -> None:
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
        page.locator("#toast-region-assertive").get_by_text("Assertive warning"),
        "assertive warning is shown beside five polite toasts",
    ).to_be_visible()
    for i in range(5):
        expect(
            page.locator("#toast-region-polite").get_by_text(f"Polite {i}"),
            f"polite toast {i} survives an assertive warning",
        ).to_be_visible()


def _check_regions_are_spaced_like_neighbouring_toasts(page: Page) -> None:
    polite = page.locator("#toast-region-polite")
    assertive = page.locator("#toast-region-assertive")

    for message in ("First", "Second"):
        _raise_toast(page, {"message": message, "severity": "info", "persistent": True})
    expect(polite.get_by_text("Second"), "polite toasts are shown").to_be_visible()
    assert _space_between_regions(page) == 0, "space added with only polite toasts"

    for message in ("Third", "Fourth"):
        _raise_toast(page, {"message": message, "severity": "error"})
    expect(assertive.get_by_text("Fourth"), "error toasts are shown").to_be_visible()
    assert _toast_gaps(page) == [8, 8, 8], "uneven gaps between neighbouring toasts"

    dismiss = polite.get_by_role("button", name="Dismiss notification")
    dismiss.first.click()
    expect(polite.get_by_text("First"), "first polite toast closes").to_have_count(0)
    dismiss.click()
    expect(polite.get_by_text("Second"), "second polite toast closes").to_have_count(0)
    assert _space_between_regions(page) == 0, "space added with only assertive toasts"


def _check_dismissal_removes_the_toast_and_newest_is_lowest(page: Page) -> None:
    """A toast left attached after closing would still count towards the cap. The
    newest toast sits closest to the viewport edge, so it has the largest y.
    """
    # An error toast is persistent: no auto-dismiss timer races the click.
    _inject_toast(page, "toast-region-assertive", "toast-dismissed", "error")
    toast = page.locator("#toast-dismissed")
    expect(toast, "error toast is shown").to_be_visible()

    toast.get_by_role("button", name="Dismiss notification").click()
    expect(toast, "a closed toast leaves the DOM").to_have_count(0)

    for i in (1, 2, 3):
        _inject_toast(page, "toast-region-assertive", f"toast-stack-{i}", "error")
    for i in (1, 2, 3):
        expect(
            page.locator(f"#toast-stack-{i}"), f"stacked toast {i} is shown"
        ).to_be_visible()

    ys = []
    for i in (1, 2, 3):
        box = page.locator(f"#toast-stack-{i}").bounding_box()
        assert box is not None, f"stacked toast {i} has no box"
        ys.append(box["y"])
    assert ys[0] < ys[1] < ys[2], f"newest toast is not at the bottom: y={ys}"


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_a_learner_reads_waits_out_and_closes_toasts(
    logged_in_page: Page, live_server: LiveServer
) -> None:
    page = logged_in_page
    page.clock.install()
    page.add_init_script("delete Crypto.prototype.randomUUID")
    # A signed-in page starts on about:blank, which has no toast regions.
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    _check_timed_toasts_close_and_persistent_ones_wait(page)
    _empty_toast_regions(page)
    _check_raised_toasts_reach_their_region_as_literal_text(page)
    _empty_toast_regions(page)
    _check_raised_toasts_have_their_own_ids(page)
    _empty_toast_regions(page)
    _check_assertive_warning_is_outside_the_polite_cap(page)
    _empty_toast_regions(page)
    _check_regions_are_spaced_like_neighbouring_toasts(page)
    _empty_toast_regions(page)
    _check_dismissal_removes_the_toast_and_newest_is_lowest(page)
