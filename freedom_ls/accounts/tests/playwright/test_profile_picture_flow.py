"""Browser flow for the account area: the Personal details page and its sidebar.

The Django test client covers what the server renders. What only a browser
shows is covered here: the name and picture saving inline with their toasts,
the picture removed through its confirmation, the sidebar leading to allauth's
pages, and the layout at each viewport.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Browser, Page, expect
from pytest_django.live_server_helper import LiveServer

from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.profile_picture_samples import jpeg_bytes
from freedom_ls.accounts.validators import WRONG_TYPE
from freedom_ls.conftest import reverse_url
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_csrf_failure_keeps_the_form,
    assert_csrf_refusal_recovers,
    assert_no_horizontal_overflow,
    assert_no_space_below_field_row,
    assert_short_page_footer_at_viewport_bottom,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

PICTURE_SRC = re.compile(r"profile_pictures/\d+/[0-9a-f]{32}\.webp")
PICTURE_LABEL = re.compile(r"^Profile picture")
NO_RELOAD_MARKER = "accountFlowMarker"


def _personal_details_url(live_server: LiveServer) -> str:
    return reverse_url(
        live_server,
        "accounts:account_profile",
        kwargs={"path_string": "personal-details"},
    )


def _choose_picture(page: Page) -> None:
    page.get_by_label(PICTURE_LABEL).set_input_files(
        {"name": "me.jpg", "mimeType": "image/jpeg", "buffer": jpeg_bytes()}
    )


def _check_the_name_and_picture_save_without_javascript(
    page: Page, live_server: LiveServer, user: User
) -> None:
    personal_details = _personal_details_url(live_server)
    page.goto(personal_details)

    page.get_by_label("First name").fill("Grace")
    page.get_by_label("Last name").fill("Hopper")
    page.get_by_role("button", name="Save", exact=True).click()

    expect(page, "name save: left Personal details").to_have_url(personal_details)
    expect(page.get_by_text("Name saved"), "name save: no toast").to_be_visible()
    expect(
        page.get_by_label("First name"), "name save: field not updated"
    ).to_have_value("Grace")

    _choose_picture(page)
    page.get_by_role("button", name="Save picture").click()

    expect(page, "picture save: left Personal details").to_have_url(personal_details)
    expect(
        page.get_by_text("Profile picture saved"), "picture save: no toast"
    ).to_be_visible()
    expect(
        page.locator("main img[data-profile-picture]"), "picture save: no picture"
    ).to_have_attribute("src", PICTURE_SRC)
    stored = User._base_manager.get(pk=user.pk)
    assert stored.first_name == "Grace", "name save: not stored"


def _check_the_picture_is_removed_through_its_dialog_page(
    page: Page, live_server: LiveServer, user: User
) -> None:
    personal_details = _personal_details_url(live_server)
    picture = page.locator("main img[data-profile-picture]")
    dialog = page.get_by_role("dialog", name="Remove your profile picture?")
    page.get_by_role("link", name="Remove picture").click()
    expect(dialog, "cancel: no dialog").to_be_visible()
    dialog.get_by_role("link", name="Cancel").click()

    expect(page, "cancel: not back on Personal details").to_have_url(personal_details)
    expect(dialog, "cancel: dialog still there").to_have_count(0)
    expect(picture, "cancel: picture gone").to_have_count(1)

    page.get_by_role("link", name="Remove picture").click()
    expect(dialog, "remove: no dialog").to_be_visible()
    dialog.get_by_role("button", name="Remove", exact=True).click()

    expect(page, "remove: not back on Personal details").to_have_url(personal_details)
    expect(
        page.get_by_text("Profile picture removed"), "remove: no toast"
    ).to_be_visible()
    expect(picture, "remove: picture still shown").to_have_count(0)
    assert not User._base_manager.get(pk=user.pk).profile_picture, (
        "remove: picture still stored"
    )
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)


def test_the_personal_details_forms_work_with_javascript_off(
    live_server: LiveServer,
    browser: Browser,
    logged_in_page: Page,
    logged_in_user: User,
) -> None:
    # Tall enough that the footer buttons sit above the bottom-right toast,
    # which nothing dismisses with JavaScript off.
    context = browser.new_context(
        java_script_enabled=False,
        storage_state=logged_in_page.context.storage_state(),
        viewport={"width": 1280, "height": 1400},
    )
    page = context.new_page()

    _check_the_name_and_picture_save_without_javascript(
        page, live_server, logged_in_user
    )
    _check_the_picture_is_removed_through_its_dialog_page(
        page, live_server, logged_in_user
    )
    context.close()


def assert_header_avatar(
    page: Page, *, name: str, initials: str, picture: bool
) -> None:
    """The header avatar shows the given state, and the page was not reloaded."""
    avatar = page.locator("#header-avatar")
    expect(avatar, "header avatar: wrong initials").to_contain_text(initials)
    expect(
        avatar.locator("img[data-profile-picture]"), "header avatar: wrong picture"
    ).to_have_count(1 if picture else 0)
    expect(
        page.get_by_role("button", name=f"Open user menu for {name}"),
        "header avatar: wrong name",
    ).to_be_visible()
    assert page.evaluate(f"window.{NO_RELOAD_MARKER}") is True, (
        "header avatar: the page was reloaded"
    )


def _check_a_name_save_keeps_the_unsaved_picture(page: Page) -> None:
    _choose_picture(page)
    page.get_by_label("First name").fill("Grace")
    page.get_by_label("Last name").fill("Hopper")
    page.get_by_role("button", name="Save", exact=True).click()

    expect(page.get_by_text("Name saved"), "unsaved picture: no toast").to_be_visible()
    expect(
        page.locator("#account-picture-preview"), "unsaved picture: no initials"
    ).to_contain_text("GH")
    assert (
        page.get_by_label(PICTURE_LABEL).evaluate("input => input.files.length") == 1
    ), "name save dropped the chosen picture from the file input"


def _check_the_sign_out_page(page: Page, live_server: LiveServer) -> None:
    """A short account page ends with the footer at the viewport's bottom. The
    shell wrapper used to be a full viewport tall below the header, which pushed
    the footer just below the fold so the page scrolled."""
    page.goto(reverse_url(live_server, "account_logout"))
    expect(
        page.get_by_text("Are you sure you want to sign out?"), "sign out: no question"
    ).to_be_visible()
    assert_canvas_holds_only_boxes(page)
    viewport = page.viewport_size
    assert viewport is not None, "sign out: the page has no viewport"
    page.set_viewport_size({"width": 1920, "height": 1080})
    assert_short_page_footer_at_viewport_bottom(page)
    page.set_viewport_size(viewport)


def _check_the_forms_and_the_canvas(page: Page, live_server: LiveServer) -> None:
    # A fresh load, so the next steps start without the earlier toast or file.
    page.goto(reverse_url(live_server, "accounts:account_profile"))

    assert_no_space_below_field_row(page.locator("#account-name-form"))
    assert_no_space_below_field_row(page.locator("#account-picture-form"))
    assert_canvas_holds_only_boxes(page)
    _check_the_sign_out_page(page, live_server)
    page.go_back()


def _check_a_name_save_updates_the_page_in_place(page: Page, user: User) -> None:
    page.evaluate(f"window.{NO_RELOAD_MARKER} = true")
    page.get_by_label("First name").fill("Ada")
    page.get_by_label("Last name").fill("Lovelace")
    page.get_by_role("button", name="Save", exact=True).click()

    expect(page.get_by_text("Name saved"), "name save: no toast").to_be_visible()
    expect(
        page.get_by_label("First name"), "name save: first name field"
    ).to_have_value("Ada")
    expect(page.get_by_label("Last name"), "name save: last name field").to_have_value(
        "Lovelace"
    )
    assert_header_avatar(page, name="Ada Lovelace", initials="AL", picture=False)
    stored = User._base_manager.get(pk=user.pk)
    assert (stored.first_name, stored.last_name) == ("Ada", "Lovelace"), (
        "name save: not stored"
    )


def _check_a_picture_save_updates_the_page_in_place(page: Page) -> None:
    _choose_picture(page)
    page.get_by_role("button", name="Save picture").click()

    expect(
        page.get_by_text("Profile picture saved"), "picture save: no toast"
    ).to_be_visible()
    preview = page.locator("main img[data-profile-picture]")
    expect(preview, "picture save: no picture").to_have_attribute("src", PICTURE_SRC)
    assert_header_avatar(page, name="Ada Lovelace", initials="AL", picture=True)


def _check_a_wrong_file_type_keeps_the_saved_picture(page: Page) -> None:
    preview = page.locator("main img[data-profile-picture]")
    saved_src = preview.get_attribute("src")
    assert saved_src is not None, "wrong file type: no saved picture"
    page.get_by_label(PICTURE_LABEL).set_input_files(
        {"name": "notes.png", "mimeType": "image/png", "buffer": b"just some text"}
    )
    page.get_by_role("button", name="Save picture").click()

    error = page.get_by_text(WRONG_TYPE)
    expect(error, "wrong file type: no error").to_be_visible()
    label = page.locator("label[for='id_profile_picture']")
    error_box = error.bounding_box()
    label_box = label.bounding_box()
    assert error_box is not None, "wrong file type: the error has no box"
    assert label_box is not None, "wrong file type: the label has no box"
    assert error_box["x"] == pytest.approx(label_box["x"], abs=1), (
        "wrong file type: the error is not lined up with the label"
    )
    expect(preview, "wrong file type: saved picture replaced").to_have_attribute(
        "src", saved_src
    )


def _check_the_picture_is_removed_through_its_dialog(page: Page, user: User) -> None:
    page.get_by_role("link", name="Remove picture").click()

    dialog = page.get_by_role("dialog", name="Remove your profile picture?")
    expect(dialog, "remove picture: no dialog").to_be_visible()
    dialog.get_by_role("button", name="Remove", exact=True).click()

    expect(
        page.locator("#app-modal"), "remove picture: dialog still open"
    ).not_to_have_attribute("open", "")
    expect(
        page.get_by_text("Profile picture removed"), "remove picture: no toast"
    ).to_be_visible()
    preview = page.locator("main img[data-profile-picture]")
    expect(preview, "remove picture: picture still shown").to_have_count(0)
    expect(
        page.get_by_role("link", name="Remove picture"),
        "remove picture: still offered",
    ).to_have_count(0)
    # The refresh removed the button the closing dialog had refocused; focus
    # must land somewhere in the panel, not fall back to <body>.
    expect(
        page.locator('[data-panel="profile-picture"]:focus-within'),
        "focus fell out of the profile picture panel after the refresh",
    ).to_have_count(1)
    assert_header_avatar(page, name="Ada Lovelace", initials="AL", picture=False)
    assert User._base_manager.get(pk=user.pk).profile_picture.name == "", (
        "remove picture: still stored"
    )


def _check_submits_sit_in_the_card_footers(page: Page) -> None:
    for panel in ("name", "profile-picture", "password"):
        assert_submit_in_card_footer(page, panel)


def _check_an_email_address_adds_and_removes(page: Page) -> None:
    emails = page.locator('[data-panel="email-addresses"]')
    emails.get_by_role("link", name="Add email").click()
    dialog = page.get_by_role("dialog", name="Add an email address")
    dialog.get_by_label("Email").fill("second@example.com")
    dialog.get_by_role("button", name="Add email").click()

    row = emails.locator('[data-testid="email-address-row"]').filter(
        has_text="second@example.com"
    )
    expect(row, "add email: no unverified row").to_contain_text("Unverified")
    row_box = row.bounding_box()
    remove = row.get_by_role("link", name="Remove second@example.com")
    remove_box = remove.bounding_box()
    assert row_box is not None, "add email: the row has no box"
    assert remove_box is not None, "add email: the remove link has no box"
    # The row's own actions sit on the row's line, not under the list.
    assert row_box["y"] <= remove_box["y"] <= row_box["y"] + row_box["height"], (
        "add email: the row's actions are not on its line"
    )

    remove.click()
    dialog = page.get_by_role("dialog", name="Remove second@example.com?")
    dialog.get_by_role("button", name="Remove", exact=True).click()
    expect(row, "remove email: row still there").to_have_count(0)


def _check_a_wrong_current_password_shows_an_alert(page: Page) -> None:
    password = page.locator('[data-panel="password"]')
    password.get_by_label("Current password").fill("not-the-password")
    password.get_by_label(re.compile(r"^New password:?$")).fill(
        "a-new-long-passphrase-2"
    )
    password.get_by_label("New password (again)").fill("a-new-long-passphrase-2")
    password.get_by_role("button", name="Change password").click()
    expect(
        password.get_by_text("Please type your current password."),
        "wrong password: no alert",
    ).to_be_visible()
    current_toggle = password.locator('[x-data="showHidePassword"] button').first
    current_input = password.locator("#id_oldpassword")
    current_toggle.click()
    expect(current_input, "wrong password: not shown").to_have_attribute("type", "text")
    current_toggle.click()
    expect(current_input, "wrong password: not masked").to_have_attribute(
        "type", "password"
    )


def _check_csrf_refusals_on_the_name_form(page: Page, user: User) -> None:
    # An out-of-date token is fixed by one retry with a fresh one.
    name_form = page.locator("#account-name-form")
    first_name = page.get_by_label("First name")
    save_name = page.get_by_role("button", name="Save", exact=True)
    first_name.fill("Ida")
    assert_csrf_refusal_recovers(page, save_name, "**/personal-details/**")
    assert User._base_manager.get(pk=user.pk).first_name == "Ida", (
        "stale token: the retry did not save"
    )

    # Last of the posts, because it leaves the CSRF cookie cleared. A CSRF
    # refusal puts one callout in front of the name form and keeps the typed
    # value; the panel's own request error stays hidden.
    first_name.fill("Augusta")
    assert_csrf_failure_keeps_the_form(
        page,
        name_form,
        first_name,
        save_name,
        "**/personal-details/**",
    )
    expect(
        name_form.locator("[data-request-error]"),
        "lost cookie: the panel's request error shows too",
    ).to_be_hidden()
    assert_canvas_holds_only_boxes(page)
    assert User._base_manager.get(pk=user.pk).first_name == "Ida", (
        "lost cookie: the refused name was saved"
    )


def _check_the_layout_at_each_viewport(page: Page) -> None:
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        assert_no_horizontal_overflow(page)
        if viewport["width"] < 1024:
            assert_toggle_in_heading_row(page)


def assert_submit_in_card_footer(page: Page, panel: str) -> None:
    """A panel form's submit sits in the card footer, under the fields."""
    section = page.locator(f'[data-panel="{panel}"]')
    submit = section.locator("footer button[type=submit]")
    expect(submit, f"{panel}: no submit in the footer").to_have_count(1)
    form = section.locator("form")
    form_box = form.first.bounding_box()
    submit_box = submit.bounding_box()
    assert form_box is not None, f"{panel}: the form has no box"
    assert submit_box is not None, f"{panel}: the submit has no box"
    assert submit_box["y"] >= form_box["y"] + form_box["height"], (
        f"{panel}: the submit is not under the fields"
    )


def assert_toggle_in_heading_row(page: Page) -> None:
    """The navigation toggle sits at the left of the page heading, centred
    on its line."""
    toggle = page.get_by_role("button", name="Open navigation panel")
    heading = page.locator("#interface-main h1").first
    toggle_box = toggle.bounding_box()
    heading_box = heading.bounding_box()
    assert toggle_box is not None, "navigation toggle: no box"
    assert heading_box is not None, "navigation toggle: the heading has no box"
    assert toggle_box["x"] + toggle_box["width"] <= heading_box["x"], (
        "navigation toggle: not left of the heading"
    )
    toggle_middle = toggle_box["y"] + toggle_box["height"] / 2
    heading_middle = heading_box["y"] + heading_box["height"] / 2
    assert toggle_middle == pytest.approx(heading_middle, abs=6), (
        "navigation toggle: not centred on the heading"
    )


def test_personal_details_flow(
    live_server: LiveServer, logged_in_page: Page, logged_in_user: User
) -> None:
    """The Personal details page end to end.

    Proves: a name save leaves a chosen-but-unsaved picture in the file input
    and shows its initials; the forms' fields sit flush; the sign-out page, a
    short one, ends at the viewport's bottom; name and picture save inline with
    toasts and without a reload, updating the header avatar; a wrong file type
    shows its error beside the label and keeps the saved picture; the remove
    dialog deletes the picture and keeps focus in the panel; submits sit in the
    card footers; an email address adds and removes; a wrong current password
    shows an alert whose show/hide button reveals and masks the input; and the
    layout holds at each viewport.
    """
    page = logged_in_page
    page.goto(_personal_details_url(live_server))

    _check_a_name_save_keeps_the_unsaved_picture(page)
    _check_the_forms_and_the_canvas(page, live_server)
    _check_a_name_save_updates_the_page_in_place(page, logged_in_user)
    _check_a_picture_save_updates_the_page_in_place(page)
    _check_a_wrong_file_type_keeps_the_saved_picture(page)
    _check_the_picture_is_removed_through_its_dialog(page, logged_in_user)
    _check_submits_sit_in_the_card_footers(page)
    _check_an_email_address_adds_and_removes(page)
    _check_a_wrong_current_password_shows_an_alert(page)
    _check_csrf_refusals_on_the_name_form(page, logged_in_user)
    assert page.evaluate(f"window.{NO_RELOAD_MARKER} === true"), (
        "the page was reloaded after the first in-place save"
    )
    _check_the_layout_at_each_viewport(page)
