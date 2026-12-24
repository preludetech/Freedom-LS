"""Browser flow for messaging a learner from the educator quick view.

The Django test client covers what the server renders. What only a browser
shows is covered here: the drawer staying open through a send, the Open
conversation link pointing at the learner page's Messages tab, the discard prompt for an
unsent draft, and the bottom sheet on a phone.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Locator, Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.db.models import QuerySet
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.comms.messaging_policy import MessagingDecision, MessagingPolicy
from freedom_ls.comms.models import Conversation
from freedom_ls.learner_management.factories import LearnerFactory
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PHONE = {"width": 375, "height": 812}


class OpenPolicy(MessagingPolicy):
    """Lets everyone on the site message everyone else."""

    def can_start(
        self, *, sender: User, recipient: User, site: Site
    ) -> MessagingDecision:
        return MessagingDecision.allow()

    def can_reply(
        self, *, sender: User, recipient: User, site: Site, conversation: Conversation
    ) -> MessagingDecision:
        return MessagingDecision.allow()

    def recipients_for(self, *, sender: User, site: Site) -> QuerySet[User]:
        return User.objects.filter(site=site).exclude(pk=sender.pk)


def _learners_url(live_server: LiveServer, organisation_slug: str) -> str:
    path = reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation_slug, "path_string": "learners"},
    )
    return f"{live_server.url}{path}"


def _is_hit_at_its_centre(page: Page, locator: Locator) -> bool:
    # elementFromPoint reports what a click at that point would land on, so it
    # sees an element painted over this one where visibility checks do not.
    return bool(
        locator.evaluate(
            """el => {
            const r = el.getBoundingClientRect();
            const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return hit !== null && el.contains(hit);
        }"""
        )
    )


def _tab_href(organisation_slug: str) -> re.Pattern[str]:
    """A pattern matching a learner's Messages tab address inside the organisation."""
    return re.compile(
        rf"/{re.escape(organisation_slug)}/learners/[0-9a-f-]{{36}}/__tabs/messages$"
    )


def test_quick_view_messaging_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    """Messaging a learner from the quick view:
    - a send keeps the drawer open, and the Open conversation link points at
      the learner's Messages tab;
    - an unsent draft asks before another learner opens or the drawer closes;
    - on a phone the drawer is a bottom sheet that sends and does not overflow
      sideways, and the drawer holding the box fits at every viewport.
    """
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.OpenPolicy"
    page = educator_logged_in_page
    page.set_viewport_size(QA_VIEWPORTS[2])
    organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    for first, last in (("Kai", "Ngata"), ("Mere", "Tane")):
        LearnerFactory(
            organisation=organisation,
            user=UserFactory(first_name=first, last_name=last),
        )
    quick_view = page.locator("#quick-view")
    box = quick_view.get_by_label("Message to Kai Ngata")
    prompt = page.locator("#quick-view [data-discard-prompt]")
    open_link = quick_view.get_by_role("link", name="Open conversation")

    page.goto(_learners_url(live_server, organisation.slug))
    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    expect(quick_view).to_be_visible()
    expect(quick_view.locator("#quick-view-title")).to_have_text("Kai Ngata")

    # The link to the Messages tab is there before any conversation exists.
    expect(open_link).to_have_attribute("href", _tab_href(organisation.slug))

    # The first send keeps the drawer open and shows the entry.
    box.fill("Welcome to the course")
    quick_view.get_by_role("button", name="Send").click()
    expect(quick_view.locator("#quick-view-message-box")).to_contain_text(
        "Welcome to the course"
    )
    expect(quick_view).to_be_visible()
    expect(box).to_have_value("")
    expect(open_link).to_have_attribute("href", _tab_href(organisation.slug))

    # The fresh composer after a send is not a draft: another learner opens
    # without a prompt.
    page.get_by_role("link", name="Quick view: Mere Tane", exact=True).first.click()
    expect(quick_view.locator("#quick-view-title")).to_have_text("Mere Tane")
    expect(prompt).to_be_hidden()

    # An unsent draft asks before the next learner opens.
    page.get_by_label("Message to Mere Tane").fill("Half a thought")
    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    expect(prompt).to_be_visible()
    prompt.get_by_role("button", name="Keep editing").click()
    expect(prompt).to_be_hidden()
    expect(page.get_by_label("Message to Mere Tane")).to_have_value("Half a thought")

    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    prompt.get_by_role("button", name="Discard").click()
    expect(quick_view.locator("#quick-view-title")).to_have_text("Kai Ngata")
    expect(prompt).to_be_hidden()
    expect(quick_view.get_by_text("Welcome to the course")).to_be_visible()

    # Discarding a draft while closing the drawer drops it: reopening the same
    # learner shows an empty box.
    box.fill("Closing draft")
    page.keyboard.press("Escape")
    expect(prompt).to_be_visible()
    prompt.get_by_role("button", name="Discard").click()
    expect(quick_view).to_be_hidden()
    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    expect(quick_view).to_be_visible()
    expect(box).to_have_value("")

    page.set_viewport_size(PHONE)
    page.goto(_learners_url(live_server, organisation.slug))
    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    expect(quick_view).to_be_visible()
    expect(quick_view).to_have_css("transform", "none")
    sheet = quick_view.bounding_box()
    assert sheet is not None
    assert sheet["x"] == 0, "bottom sheet not at the left edge at 375px"
    assert sheet["width"] == PHONE["width"], "bottom sheet not full width at 375px"
    assert sheet["y"] + sheet["height"] == PHONE["height"], (
        "bottom sheet not flush with the bottom edge at 375px"
    )

    box.fill("On my way")
    quick_view.get_by_role("button", name="Send").click()
    expect(quick_view.locator("#quick-view-message-box")).to_contain_text("On my way")
    expect(quick_view).to_be_visible()
    assert_no_horizontal_overflow(page)

    for viewport in QA_VIEWPORTS:
        width = viewport["width"]
        page.set_viewport_size(viewport)
        page.goto(_learners_url(live_server, organisation.slug))
        page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
        expect(box, f"message box hidden at {width}px").to_be_visible()
        assert_no_horizontal_overflow(page)


def _open_kais_quick_view(page: Page) -> None:
    page.get_by_role("link", name="Quick view: Kai Ngata", exact=True).first.click()
    expect(page.locator("#quick-view"), "the quick view did not open").to_be_visible()


def _escape_closes_only_the_header_menu(page: Page) -> None:
    quick_view = page.locator("#quick-view")
    messages_button = page.locator("#messages-button")
    messages_panel = page.locator("[x-data=messagesPanel] [popover]")
    messages_button.click()
    expect(messages_panel, "Escape: Messages did not open").to_be_visible()

    page.keyboard.press("Escape")
    expect(
        messages_button, "Escape: Messages button still says expanded"
    ).to_have_attribute("aria-expanded", "false")
    expect(messages_panel, "Escape: Messages stayed open").to_be_hidden()
    assert not messages_panel.evaluate("el => el.matches(':popover-open')"), (
        "Escape: the Messages popover is still open"
    )
    expect(messages_button, "Escape: focus did not return to Messages").to_be_focused()
    expect(quick_view, "Escape: the quick view closed with Messages").to_be_visible()

    account_trigger = page.get_by_role("button", name=re.compile("Open user menu"))
    account_trigger.focus()
    page.keyboard.press("Enter")
    expect(
        page.get_by_role("menuitem", name="Account"),
        "Escape: the account menu did not take focus",
    ).to_be_focused()
    page.keyboard.press("Escape")
    expect(account_trigger, "Escape: the account menu stayed open").to_have_attribute(
        "aria-expanded", "false"
    )
    expect(account_trigger, "Escape: focus did not return to account").to_be_focused()
    expect(quick_view, "Escape: the quick view closed with the menu").to_be_visible()


def _header_panels_paint_above_the_quick_view(
    page: Page, live_server: LiveServer
) -> None:
    quick_view = page.locator("#quick-view")

    page.locator("#notification-bell").click()
    see_all = page.locator("#notification-panel").get_by_role("link", name="See all")
    expect(see_all, "bell: no See all link").to_be_visible()
    assert _is_hit_at_its_centre(page, see_all), "bell: the panel is painted under"
    expect(quick_view, "bell: the quick view closed").to_be_visible()
    page.locator("#notification-bell").click()

    account_trigger = page.get_by_role("button", name=re.compile("Open user menu"))
    account_trigger.click()
    sign_out = page.get_by_role("menuitem", name="Sign Out")
    expect(sign_out, "account menu: no Sign Out").to_be_visible()
    # The account menu opens in the top layer too.
    assert _is_hit_at_its_centre(page, sign_out), "account menu: painted under"
    expect(quick_view, "account menu: the quick view closed").to_be_visible()
    account_trigger.click()
    expect(sign_out, "account menu: it did not close").to_be_hidden()

    page.locator("#messages-button").click()
    see_all_messages = page.locator("#messages-panel").get_by_role(
        "link", name="See all messages"
    )
    expect(see_all_messages, "Messages: no See all messages").to_be_visible()
    assert _is_hit_at_its_centre(page, see_all_messages), "Messages: painted under"
    expect(quick_view, "Messages: the quick view closed").to_be_visible()
    see_all_messages.click()
    expect(page, "Messages: the link did not open the inbox").to_have_url(
        f"{live_server.url}{reverse('conversations:inbox')}"
    )


def _phone_messages_sheet_covers_the_quick_view(page: Page, learners_url: str) -> None:
    quick_view = page.locator("#quick-view")
    messages_button = page.locator("#messages-button")
    messages_panel = page.locator("[x-data=messagesPanel] [popover]")

    # A panel opened at desktop width leaves its placement behind; the phone
    # layout below must not inherit it.
    page.goto(learners_url)
    messages_button.click()
    expect(messages_panel, "phone: Messages did not open").to_be_visible()
    messages_button.click()
    expect(messages_panel, "phone: Messages did not close").to_be_hidden()

    page.set_viewport_size({"width": 390, "height": 844})
    _open_kais_quick_view(page)
    messages_button.click()
    expect(messages_panel, "phone: Messages did not reopen").to_be_visible()
    box = messages_panel.bounding_box()
    assert box is not None, "phone: the Messages panel has no box"
    assert (box["x"], box["y"], box["width"], box["height"]) == (0, 0, 390, 844), (
        "phone: the Messages panel does not fill the screen"
    )
    # The sheet slides in from below the viewport, where its centre hits nothing.
    page.wait_for_function(
        """() => {
            const r = document.querySelector("#quick-view").getBoundingClientRect();
            const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return hit !== null && hit.closest("#messages-panel") !== null;
        }"""
    )
    for property_name in ("top", "left", "max-height"):
        assert (
            messages_panel.evaluate(
                f"el => el.style.getPropertyValue('{property_name}')"
            )
            == ""
        ), f"phone: the desktop {property_name} was inherited"

    page.get_by_role("button", name="Close messages").click()
    expect(messages_panel, "phone: Close did not close Messages").to_be_hidden()
    expect(quick_view, "phone: the quick view closed").to_be_visible()
    expect(
        quick_view.locator("#quick-view-title"), "phone: the quick view changed"
    ).to_have_text("Kai Ngata")


def _resizing_to_desktop_anchors_the_open_panel(page: Page) -> None:
    """A resize across the breakpoint with the panel open lands in the desktop
    layout, anchored to the trigger."""
    messages_button = page.locator("#messages-button")
    messages_panel = page.locator("[x-data=messagesPanel] [popover]")
    messages_button.click()
    expect(messages_panel, "resize: Messages did not open").to_be_visible()
    page.set_viewport_size({"width": 1280, "height": 800})
    page.wait_for_function(
        "() => document.querySelector('[x-data=messagesPanel] [popover]').getBoundingClientRect().width < 500"
    )
    panel_box = messages_panel.bounding_box()
    trigger_box = messages_button.bounding_box()
    assert panel_box is not None, "resize: the panel has no box"
    assert trigger_box is not None, "resize: the trigger has no box"
    assert (
        abs(
            (panel_box["x"] + panel_box["width"])
            - (trigger_box["x"] + trigger_box["width"])
        )
        <= 1
    ), "resize: the panel is not anchored to its trigger"


def _escape_closes_the_panel_and_then_the_quick_view(page: Page) -> None:
    quick_view = page.locator("#quick-view")
    page.keyboard.press("Escape")
    expect(
        page.locator("[x-data=messagesPanel] [popover]"),
        "last Escape: Messages stayed open",
    ).to_be_hidden()
    expect(quick_view, "last Escape: the quick view closed too early").to_be_visible()
    page.keyboard.press("Escape")
    expect(quick_view, "last Escape: the quick view stayed open").to_be_hidden()


def test_header_menus_layer_over_an_open_quick_view(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
    mock_site_context: Site,
    settings: SettingsWrapper,
) -> None:
    """With a learner's quick view open, one Escape closes the open header menu
    and returns focus to its button. At desktop width the header panels paint
    above the drawer and their links are what a click lands on; on a phone the
    Messages sheet covers it.
    """
    settings.MESSAGING_ENABLED = True
    settings.MESSAGING_POLICY = f"{__name__}.OpenPolicy"
    page = educator_logged_in_page
    page.set_viewport_size({"width": 1280, "height": 800})
    organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    kai = UserFactory(first_name="Kai", last_name="Ngata")
    LearnerFactory(organisation=organisation, user=kai)
    MessageFactory(
        conversation=ConversationFactory(between=(educator_user, kai)),
        sender=kai,
        body="Welcome to the course",
    )
    learners_url = _learners_url(live_server, organisation.slug)

    page.goto(learners_url)
    _open_kais_quick_view(page)
    _escape_closes_only_the_header_menu(page)
    _header_panels_paint_above_the_quick_view(page, live_server)
    _phone_messages_sheet_covers_the_quick_view(page, learners_url)
    _resizing_to_desktop_anchors_the_open_panel(page)
    _escape_closes_the_panel_and_then_the_quick_view(page)
