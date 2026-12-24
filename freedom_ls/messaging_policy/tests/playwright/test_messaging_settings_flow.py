"""Messaging settings on the organisation, cohort and course registration.

Proves: an organisation admin sets a flag to Closed with its Current setting
select, saves and finds it after a reload, then sets it back to Inherit,
saves and finds the default, with no horizontal overflow and nothing on the
canvas outside a card, at each viewport. A course registration's settings are
saved from a dialog that then closes."""

from __future__ import annotations

from uuid import UUID

import pytest
from playwright.sync_api import Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.educator_interface.tests.playwright.helpers import interface_url
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.messaging_policy.forms import CHOICE_LABELS
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    CohortMessagingConfig,
    MessagingFlag,
    OrganisationMessagingConfig,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

LABEL = FLAG_LABELS["learner_to_cohort_peer"]


def _override_then_reset(
    page: Page,
    live_server: LiveServer,
    organisation_slug: str,
    path: str,
    form_id: str,
    step: str,
) -> None:
    """Set the cohort-peer flag to Closed, save and reload, then back to
    Inherit, save and reload, at each viewport."""
    save = page.locator(f"button[form={form_id}]")
    row = page.locator("[data-messaging-flag=learner_to_cohort_peer]")
    select = row.get_by_label(f"Current setting for {LABEL}")

    for viewport in QA_VIEWPORTS:
        where = f"{step} at {viewport['width']}"
        OrganisationMessagingConfig.objects.all().delete()
        CohortMessagingConfig.objects.all().delete()
        page.set_viewport_size(viewport)
        url = interface_url(live_server, organisation_slug, path)
        page.goto(url)
        expect(
            row.locator("[data-default]"), f"{where}: default shown"
        ).to_contain_text(CHOICE_LABELS[MessagingFlag.CLOSED])
        expect(select, f"{where}: starts on the default").to_have_value("inherit")
        expect(row.get_by_role("button"), f"{where}: no row buttons").to_have_count(0)

        select.select_option("closed")
        save.click()
        expect(
            page.get_by_text("Messaging settings saved"), f"{where}: override saved"
        ).to_be_visible()

        page.goto(url)
        expect(select, f"{where}: override kept").to_have_value("closed")

        select.select_option("inherit")
        save.click()
        expect(
            page.get_by_text("Messaging settings saved").last,
            f"{where}: default saved",
        ).to_be_visible()

        page.goto(url)
        expect(select, f"{where}: default kept").to_have_value("inherit")
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)


def _save_registration_messaging_and_see_the_dialog_close(
    page: Page, live_server: LiveServer, organisation_slug: str, cohort_pk: UUID
) -> None:
    """Saving the messaging settings of a cohort's course registration shows the
    toast and closes the dialog. The dialog used to stay open."""
    page.set_viewport_size({"width": 1280, "height": 720})
    page.goto(
        interface_url(
            live_server, organisation_slug, f"cohorts/{cohort_pk}/__tabs/courses"
        )
    )
    # The panel also holds a phone-card copy of each row, hidden at this width.
    deactivate = page.get_by_label("Deactivate the Algebra registration").filter(
        visible=True
    )
    settings_link = page.get_by_role("link", name="Messaging settings for Algebra")
    expect(settings_link, "registration row: settings link shown").to_be_visible()
    first = deactivate.bounding_box()
    second = settings_link.bounding_box()
    assert first, "registration row: Deactivate has a box"
    assert second, "registration row: settings link has a box"
    # The buttons may stack or sit side by side; take the axis that separates them.
    gap = max(
        second["x"] - (first["x"] + first["width"]),
        second["y"] - (first["y"] + first["height"]),
    )
    assert gap == pytest.approx(8, abs=0.5), "row buttons on a registration row"

    settings_link.click()
    dialog = page.locator("#app-modal")
    expect(dialog, "registration dialog: opens").to_be_visible()
    dialog.get_by_label(
        f"Current setting for {FLAG_LABELS['learner_to_course_peer']}"
    ).select_option("closed")
    dialog.get_by_role("button", name="Save").click()

    expect(
        page.get_by_text("Messaging settings saved"), "registration dialog: saved"
    ).to_be_visible()
    expect(dialog, "registration dialog: closes after save").to_be_hidden()


def test_an_admin_sets_messaging_settings_at_every_level(
    educator_logged_in_page: Page,
    live_server: LiveServer,
    educator_user: AbstractBaseUser,
    settings: SettingsWrapper,
) -> None:
    settings.MESSAGING_ENABLED = True
    organisation = OrganisationFactory(name="Org A")
    cohort = CohortFactory(organisation=organisation, name="Cohort A")
    CohortCourseRegistrationFactory(cohort=cohort, course__title="Algebra")
    grantor = LearnerFactory(user__superuser=True, user__email="demodev@email.com").user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page = educator_logged_in_page

    _override_then_reset(
        page,
        live_server,
        organisation.slug,
        "organisation-settings/__tabs/settings",
        "organisation-messaging-form",
        "organisation settings",
    )
    _override_then_reset(
        page,
        live_server,
        organisation.slug,
        f"cohorts/{cohort.pk}/__tabs/settings",
        "cohort-messaging-form",
        "cohort settings",
    )
    _save_registration_messaging_and_see_the_dialog_close(
        page, live_server, organisation.slug, cohort.pk
    )
