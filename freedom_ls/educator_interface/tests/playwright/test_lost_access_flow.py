"""Browser flows for an educator whose access goes while a page is open: a
learner or cohort leaves their organisation, or their last role in it is
removed.

The server already answers every later request with a 404; test_views.py and
test_denied_experience.py cover that. What only a browser shows is what htmx
does with a bare 404: without help it drops it and the page sits unchanged.
Losing the role expects the page to land on the not-found page a fresh visit
would show, whether the request came from a navigation link or from the confirm
button of an open dialog. A thing that left the organisation expects the
"no longer available" dialog, and only after something the user did.
"""

from __future__ import annotations

import re
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import (
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import deactivate_object_role
from freedom_ls.tests.playwright_helpers import QA_VIEWPORTS

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]

_NOT_FOUND_HEADING = "We cannot find that page"
_UNAVAILABLE_HEADING = "This is no longer available"


def _organisation_run_by(educator_user: AbstractBaseUser) -> Organisation:
    """An organisation where `educator_user` holds organisation_admin and
    nothing else, so removing that one role removes all access."""
    organisation = cast(Organisation, OrganisationFactory(name="Org A"))
    grantor = UserFactory(superuser=True)
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    return organisation


def _quick_view_of_a_learner_who_left_says_unavailable(
    page: Page, live_server: LiveServer, organisation: Organisation, learner: Learner
) -> None:
    page.goto(interface_url(live_server, organisation.slug, "learners"))
    trigger = page.get_by_role("link", name="Quick view: Ada Lovelace", exact=True)
    expect(trigger, "learner left: no quick view link to click").to_be_visible()

    learner.organisation = OrganisationFactory(name="Org B")
    learner.save()
    trigger.click()

    modal = page.locator("#app-modal")
    expect(modal, "learner left: no dialog opened").to_be_visible()
    expect(
        modal.get_by_role("heading", name=_UNAVAILABLE_HEADING),
        "learner left: the dialog does not say it is unavailable",
    ).to_be_visible()
    expect(
        page.locator("#quick-view"), "learner left: the quick view opened"
    ).to_be_hidden()

    page.keyboard.press("Escape")

    expect(modal, "learner left: Escape left the dialog open").to_be_hidden()
    expect(trigger, "learner left: focus did not return").to_be_focused()


def _refetch_of_a_cohort_that_left_waits_for_the_user(
    page: Page, live_server: LiveServer, organisation: Organisation, cohort: Cohort
) -> None:
    page.goto(
        interface_url(
            live_server, organisation.slug, f"cohorts/{cohort.pk}/__tabs/learners"
        )
    )
    sort_link = page.locator("#main-content").get_by_role(
        "link", name="Learner", exact=True
    )
    expect(sort_link, "cohort left: no sort link on the table").to_be_visible()
    modal = page.locator("#app-modal")

    cohort.organisation = OrganisationFactory(name="Org C")
    cohort.save()
    # The refetch a domain event causes is not the user's doing, so its 404
    # must not open a dialog over a page they were not touching. htmx decides
    # what to do with a response before it reports the request finished.
    page.evaluate(
        """() => {
            const counts = (window.htmxCounts = { sent: 0, done: 0 });
            const sent = () => counts.sent++;
            const done = () => counts.done++;
            document.addEventListener("htmx:beforeRequest", sent);
            document.addEventListener("htmx:afterRequest", done);
            counts.stop = () => {
                document.removeEventListener("htmx:beforeRequest", sent);
                document.removeEventListener("htmx:afterRequest", done);
            };
            document.body.dispatchEvent(
                new CustomEvent("cohortChanged", { bubbles: true })
            );
        }"""
    )
    page.wait_for_function(
        "() => window.htmxCounts.sent > 0"
        " && window.htmxCounts.done === window.htmxCounts.sent"
    )
    page.evaluate("window.htmxCounts.stop()")
    expect(modal, "cohort left: the refetch opened a dialog").to_be_hidden()
    expect(sort_link, "cohort left: the refetch replaced the table").to_be_visible()

    sort_link.click()

    expect(modal, "cohort left: sorting opened no dialog").to_be_visible()
    expect(
        modal.get_by_role("heading", name=_UNAVAILABLE_HEADING),
        "cohort left: the dialog does not say it is unavailable",
    ).to_be_visible()
    page.keyboard.press("Escape")
    expect(sort_link, "cohort left: focus did not return").to_be_focused()


def _navigation_click_lands_on_not_found(
    page: Page,
    staff_url: str,
    educator_user: User,
    organisation: Organisation,
) -> None:
    page.goto(staff_url)
    # The link's name also carries the section's count, so no exact match.
    cohorts_link = page.locator("#sidebar-nav").get_by_role("link", name="Cohorts")
    expect(cohorts_link, "navigation: no Cohorts link").to_be_visible()

    deactivate_object_role(educator_user, organisation, "organisation_admin")
    cohorts_link.click()

    expect(
        page.get_by_role("heading", name=_NOT_FOUND_HEADING),
        "navigation: not on the not-found page",
    ).to_be_visible()


def _dialog_confirm_lands_on_not_found(
    page: Page,
    staff_url: str,
    educator_user: User,
    organisation: Organisation,
) -> None:
    page.goto(staff_url)
    row = page.locator("#main-content").get_by_role("row").filter(has_text="Vee Viewer")
    row.get_by_role("link", name="Deactivate Vee Viewer", exact=True).click()
    modal = page.locator("#app-modal")
    expect(
        modal.get_by_text("They keep their roles"), "dialog: it did not open"
    ).to_be_visible()

    deactivate_object_role(educator_user, organisation, "organisation_admin")
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    expect(
        page.get_by_role("heading", name=_NOT_FOUND_HEADING),
        "dialog: not on the not-found page",
    ).to_be_visible()


def _unticking_your_own_last_role_lands_on_the_home_page(
    page: Page,
    live_server: LiveServer,
    staff_url: str,
    educator_user: User,
) -> None:
    page.goto(staff_url)
    row = (
        page.locator("#main-content")
        .get_by_role("row")
        .filter(has_text=educator_user.display_name)
    )
    row.get_by_role(
        "link", name=f"Edit roles for {educator_user.display_name}"
    ).locator("visible=true").first.click()
    modal = page.locator("#app-modal")
    modal.locator("input[value=organisation_admin]").uncheck()
    modal.get_by_role("button", name="Review changes").click()

    modal.get_by_role("button", name="Save changes").click()

    expect(page, "own role: not on the home page").to_have_url(
        re.compile(rf"^{re.escape(live_server.url)}/$")
    )
    expect(
        page.get_by_text("You no longer have staff access."),
        "own role: no message",
    ).to_be_visible()


def test_things_that_leave_scope_while_open_say_so(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
) -> None:
    page = educator_logged_in_page
    organisation = _organisation_run_by(educator_user)
    learner = LearnerFactory(
        organisation=organisation,
        user=UserFactory(first_name="Ada", last_name="Lovelace"),
    )
    cohort = CohortFactory(organisation=organisation, name="Alpha Cohort")
    CohortMembershipFactory(
        cohort=cohort,
        learner=LearnerFactory(
            organisation=organisation,
            user=UserFactory(first_name="Grace", last_name="Hopper"),
        ),
    )

    _quick_view_of_a_learner_who_left_says_unavailable(
        page, live_server, organisation, learner
    )
    _refetch_of_a_cohort_that_left_waits_for_the_user(
        page, live_server, organisation, cohort
    )


def test_losing_your_last_role_takes_you_off_the_page(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
) -> None:
    page = educator_logged_in_page
    organisation = _organisation_run_by(educator_user)
    grantor = UserFactory(superuser=True)
    # A second admin, so the educator may remove their own role.
    assign_role(
        grantor,
        UserFactory(first_name="Other", last_name="Admin"),
        "organisation_admin",
        organisation,
    )
    cohort = CohortFactory(organisation=organisation, name="Alpha Cohort")
    viewer = UserFactory(
        email="viewer@example.com", first_name="Vee", last_name="Viewer"
    )
    assign_role(grantor, viewer, "cohort_viewer", cohort)
    staff_url = interface_url(live_server, organisation.slug, "staff")
    # Wide enough that the sidebar docks as a column instead of a sheet.
    page.set_viewport_size(QA_VIEWPORTS[2])

    _navigation_click_lands_on_not_found(page, staff_url, educator_user, organisation)
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    _dialog_confirm_lands_on_not_found(page, staff_url, educator_user, organisation)
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    _unticking_your_own_last_role_lands_on_the_home_page(
        page, live_server, staff_url, educator_user
    )
