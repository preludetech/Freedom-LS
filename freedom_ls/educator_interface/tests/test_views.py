"""The educator interface shell: navigation, breadcrumbs, the interface root, the routes it no longer serves, the browser-tab title, the organisation switcher and the sidebar."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import lxml.html
import pytest

from django.contrib.auth.models import AbstractBaseUser
from django.contrib.messages import get_messages
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sites.models import Site
from django.core.handlers.wsgi import WSGIRequest
from django.test import Client, RequestFactory
from django.urls import NoReverseMatch, resolve, reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.scoping import EDUCATOR_SCOPE
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _interface_url,
    _msg_conversation,
    _msg_educator,
    _msg_learner,
    _msg_url,
    messages_section,
)
from freedom_ls.educator_interface.views import interface
from freedom_ls.form_engine.factories import FormFactory
from freedom_ls.form_engine.models import FormStrategy
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_progress.factories import CourseFormAttemptFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse


@pytest.mark.django_db
def test_an_instance_page_marks_its_section_current_and_links_back_to_the_list(
    mock_site_context: Site,
    staff_client: Client,
):
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation, name="Evening group")

    document = _get_document(
        staff_client, _interface_url(organisation.slug, f"cohorts/{cohort.pk}")
    )

    (nav,) = document.cssselect("#sidebar-nav")
    (current,) = nav.cssselect("a[aria-current]")
    assert current.get("href") == _interface_url(organisation.slug, "cohorts")
    assert current.get("aria-current") == "true"
    assert "Evening group" not in nav.text_content()
    (back,) = document.cssselect("#breadcrumbs a")
    assert back.get("href") == _interface_url(organisation.slug, "cohorts")
    assert len(document.cssselect("#main-content #breadcrumbs a")) == 1


@pytest.mark.django_db
def test_a_list_page_has_the_navigation_toggle_in_its_heading_row_and_no_breadcrumb(
    mock_site_context: Site,
    staff_client: Client,
):
    organisation = OrganisationFactory()

    document = _get_document(staff_client, _interface_url(organisation.slug, "cohorts"))

    assert not document.cssselect("#breadcrumbs a")
    assert not document.cssselect("#breadcrumbs nav")
    (toggle,) = document.cssselect("button[aria-label='Open navigation panel']")
    (icon,) = toggle.cssselect("svg")
    assert icon.get("data-icon") == "menu"
    # On a phone the toggle takes no row of its own above the page heading.
    (heading,) = document.cssselect("#main-content h1")
    assert toggle.getparent() is heading.getparent().getparent()


@pytest.mark.django_db
def test_organisation_root_page_still_offers_the_navigation_toggle(
    mock_site_context: Site,
    staff_client: Client,
):
    """The organisation root used to render a page with no heading of its
    own, leaving a phone with no way to open the navigation. It now sends the
    visitor to a section, and the page they land on offers the toggle."""
    organisation = OrganisationFactory()

    response = staff_client.get(_interface_url(organisation.slug, ""), follow=True)
    assert response.status_code == 200
    document = lxml.html.fromstring(response.content.decode())

    (toggle,) = document.cssselect(
        "#main-content button[aria-label='Open navigation panel']"
    )
    assert toggle.cssselect("svg[data-icon]")


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["cohort_admin", "cohort_viewer"])
def test_a_cohort_role_holder_sees_no_administration_group(role_holder_client, role):
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    client = role_holder_client(cohort, role)

    document = _get_document(client, _interface_url(organisation.slug, "cohorts"))

    hrefs = {a.get("href") for a in document.cssselect("#sidebar-nav a")}
    assert _interface_url(organisation.slug, "cohorts") in hrefs
    assert not hrefs & {
        _interface_url(organisation.slug, section)
        for section in ("staff", "audit-log", "organisation-settings")
    }


@pytest.mark.django_db
def test_a_cohort_admin_still_sees_the_dashboard(role_holder_client):
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    client = role_holder_client(cohort, "cohort_admin")

    response = client.get(_interface_url(organisation.slug, ""))

    assert response.status_code == 302
    assert response["Location"] == _interface_url(organisation.slug, "dashboard")


# The educator interface has no Messages section: the conversation with a
# learner lives on the learner page.


@pytest.mark.django_db
@messages_section
def test_the_messages_section_paths_are_404s(msg_client_for):
    organisation = OrganisationFactory()
    educator = _msg_educator(organisation)
    learner = _msg_learner(organisation)
    conversation = _msg_conversation(educator, learner.user)
    client = msg_client_for(educator)

    assert client.get(_msg_url(organisation, "messages")).status_code == 404
    assert (
        client.get(_msg_url(organisation, f"messages/{conversation.pk}")).status_code
        == 404
    )


def test_the_unread_count_route_no_longer_exists():
    with pytest.raises(NoReverseMatch):
        reverse(
            "educator_interface:messages_unread_count",
            kwargs={"organisation_slug": "any"},
        )


@pytest.fixture
def cohorts_page(
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> tuple[Client, str, Organisation]:
    """An educator logged in against one organisation, plus its cohorts URL."""
    organisation = cast(Organisation, OrganisationFactory(name="Northside Academy"))
    educator = UserFactory(staff=True)
    assign_object_role(educator, organisation, "organisation_admin")
    url = reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
    )
    return logged_in_client(educator), url, organisation


def _title_text(html: str) -> str:
    """The text inside the response's <title> element, whitespace stripped."""
    return html.split("<title>")[1].split("</title>")[0].strip()


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_a_full_load_and_an_htmx_navigation_title_the_tab_alike(
    cohorts_page: tuple[Client, str, Organisation], mock_site_context: Site
) -> None:
    """The base template's head block and the out-of-band navigation fragment
    are two separate code paths that must agree."""
    client, url, organisation = cohorts_page

    response = client.get(url)
    navigation = client.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="main-content")

    assert response.status_code == 200
    document = lxml.html.fromstring(response.content)
    (heading,) = document.cssselect("#main-content h1")
    title = _title_text(response.content.decode())
    assert title == (
        f"{heading.text_content().strip()} — {organisation.name} — "
        f"{mock_site_context.name}"
    )
    assert _title_text(navigation.content.decode()) == title


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
def test_instance_page_title_names_the_cohort(
    cohorts_page: tuple[Client, str, Organisation], mock_site_context: Site
) -> None:
    """A cohort's page used to title the tab with only the organisation and
    site, because the instance label never reached the document title."""
    client, _url, organisation = cohorts_page
    cohort = CohortFactory(name="Tab Title Cohort", organisation=organisation)
    url = reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"cohorts/{cohort.pk}",
        },
    )

    full_page = client.get(url)
    navigation = client.get(url, HTTP_HX_REQUEST="true", HTTP_HX_TARGET="main-content")

    expected = f"Tab Title Cohort — {organisation.name} — {mock_site_context.name}"
    assert _title_text(full_page.content.decode()) == expected
    assert _title_text(navigation.content.decode()) == expected


def _remember(client: Client, organisation_slug: str) -> None:
    session = client.session
    session[EDUCATOR_SCOPE.session_key] = organisation_slug
    session.save()


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestInterfaceRoot:
    def test_no_accessible_organisations_404s(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(staff=True))

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 404

    @pytest.mark.parametrize(
        "role", ["organisation_staff_viewer", "organisation_staff_roles_viewer"]
    )
    def test_someone_who_sees_staff_alone_is_sent_to_the_staff_section(
        self, logged_in_client: Callable[[AbstractBaseUser], Client], role: str
    ) -> None:
        user = UserFactory(staff=True)
        organisation = OrganisationFactory()
        assign_object_role(user, organisation, role)
        client = logged_in_client(user)

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 302
        assert response["Location"] == _interface_url(organisation.slug, "staff")

    def test_falls_back_to_first_accessible_when_nothing_remembered(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        user = UserFactory(staff=True)
        organisation_a = OrganisationFactory(name="Alpha")
        organisation_b = OrganisationFactory(name="Beta")
        assign_object_role(user, organisation_a, "organisation_admin")
        assign_object_role(user, organisation_b, "organisation_admin")
        client = logged_in_client(user)

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 302
        assert response["Location"] == _interface_url(organisation_a.slug, "dashboard")

    def test_remembered_organisation_is_ignored_if_no_longer_accessible(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """The session value is only ever a hint — it is re-checked against
        what the user can currently access, never trusted on its own."""
        user = UserFactory(staff=True)
        accessible = OrganisationFactory(name="Accessible")
        inaccessible = OrganisationFactory(name="Inaccessible")
        assign_object_role(user, accessible, "organisation_admin")
        client = logged_in_client(user)
        _remember(client, inaccessible.slug)

        response = client.get(reverse("educator_interface:root"))

        assert response["Location"] == _interface_url(accessible.slug, "dashboard")


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestBareOrganisationUrl:
    """/educator/organisations/<slug>/ names no section, so it sends the
    visitor to the first one their roles show."""

    @pytest.mark.parametrize(
        ("role", "section"),
        [("organisation_staff_viewer", "staff"), ("organisation_admin", "dashboard")],
    )
    def test_sends_the_visitor_to_the_first_section_they_can_see(
        self,
        logged_in_client: Callable[[AbstractBaseUser], Client],
        role: str,
        section: str,
    ) -> None:
        user = UserFactory(staff=True)
        organisation = OrganisationFactory()
        assign_object_role(user, organisation, role)
        client = logged_in_client(user)

        response = client.get(_interface_url(organisation.slug, ""))

        assert response.status_code == 302
        assert response["Location"] == _interface_url(organisation.slug, section)


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestInterfaceResolvesAndAuthorisesOnce:
    def test_unknown_slug_404s(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(staff=True))

        response = client.get(_interface_url("no-such-slug", "cohorts"))

        assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestSessionWrite:
    """These two go through RequestFactory rather than the test client
    because they assert on request.session.modified, which the client does
    not expose."""

    def _request(self, user: AbstractBaseUser, organisation_slug: str) -> WSGIRequest:
        request = RequestFactory().get(
            _interface_url(organisation_slug, "cohorts"),
        )
        request.user = user
        request.session = SessionStore()
        # The view reads the slug off the match the URL resolver sets.
        request.resolver_match = resolve(request.path)
        return request

    def test_session_write_is_skipped_when_the_value_is_unchanged(self) -> None:
        """An unconditional session write would mark the store dirty on
        every educator page load; the guard must only fire on a real change."""
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")
        request = self._request(user, organisation.slug)
        request.session[EDUCATOR_SCOPE.session_key] = organisation.slug
        request.session.save()
        request.session.modified = False

        interface(request, organisation_slug=organisation.slug, path_string="cohorts")

        assert request.session.modified is False

    def test_session_is_updated_when_the_organisation_changes(self) -> None:
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")
        request = self._request(user, organisation.slug)

        interface(request, organisation_slug=organisation.slug, path_string="cohorts")

        assert request.session[EDUCATOR_SCOPE.session_key] == organisation.slug


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestDetailSegmentThatIsNotAUuid:
    """A segment where a detail view expects a pk is whatever the visitor
    typed, so a guessed URL such as cohorts/create has to come back as a
    plain 404 rather than an error page."""

    @pytest.fixture
    def organisation_and_client(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> tuple[Organisation, Client]:
        organisation = cast(Organisation, OrganisationFactory())
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")
        return organisation, logged_in_client(user)

    @pytest.mark.parametrize("segment", ["create", "__create"])
    def test_non_uuid_segment_404s(
        self, organisation_and_client: tuple[Organisation, Client], segment: str
    ) -> None:
        organisation, client = organisation_and_client

        response = client.get(_interface_url(organisation.slug, f"cohorts/{segment}"))

        assert response.status_code == 404

    def test_well_formed_uuid_for_a_missing_cohort_404s(
        self, organisation_and_client: tuple[Organisation, Client]
    ) -> None:
        organisation, client = organisation_and_client

        response = client.get(_interface_url(organisation.slug, f"cohorts/{uuid4()}"))

        assert response.status_code == 404

    def test_real_cohort_id_still_resolves(
        self, organisation_and_client: tuple[Organisation, Client]
    ) -> None:
        organisation, client = organisation_and_client
        cohort = CohortFactory(organisation=organisation, name="Resolvable Cohort")

        response = client.get(_interface_url(organisation.slug, f"cohorts/{cohort.pk}"))

        assert response.status_code == 200
        assert "Resolvable Cohort" in response.content.decode()


def _switch(client: Client, url: str) -> _MonkeyPatchedWSGIResponse:
    return client.get(
        url,
        HTTP_HX_REQUEST="true",
        HTTP_HX_TARGET="main-content",
        HTTP_X_SCOPE_SWITCH="true",
    )


def _switcher(response: _MonkeyPatchedWSGIResponse) -> str:
    """The rendered #scope-switcher element.

    Selected from the parsed document rather than sliced out of the raw
    response, so the assertions do not depend on what happens to render
    after the switcher.
    """
    document = lxml.html.fromstring(response.content)
    elements = document.cssselect("#scope-switcher")
    assert elements, "no #scope-switcher in the response"
    return str(lxml.html.tostring(elements[0], encoding="unicode"))


def _two_organisation_educator() -> tuple[Organisation, Organisation, Cohort, User]:
    """An educator with organisation_admin on two organisations, plus a
    cohort that lives only in the first."""
    organisation_a = cast(Organisation, OrganisationFactory(name="Org A"))
    organisation_b = cast(Organisation, OrganisationFactory(name="Org B"))
    cohort_a = cast(
        Cohort, CohortFactory(organisation=organisation_a, name="Cohort A Only")
    )
    educator = cast(User, UserFactory(staff=True))
    assign_object_role(educator, organisation_a, "organisation_admin")
    assign_object_role(educator, organisation_b, "organisation_admin")
    return organisation_a, organisation_b, cohort_a, educator


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestSwitchOnAListPage:
    def test_a_switch_shows_the_other_organisations_list_and_names_it(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        _organisation_a, organisation_b, _cohort_a, educator = (
            _two_organisation_educator()
        )
        CohortFactory(organisation=organisation_b, name="Cohort B Only")
        client = logged_in_client(educator)

        response = _switch(client, _interface_url(organisation_b.slug, "cohorts"))

        assert response.status_code == 200
        assert b"Cohort B Only" in response.content
        (announcement,) = [
            element
            for element in lxml.html.fragments_fromstring(response.content.decode())
            if isinstance(element, lxml.html.HtmlElement)
            and element.get("hx-swap-oob") == "innerHTML:#scope-announcer"
        ]
        assert "Org B" in announcement.text_content()
        assert "Org B" in _switcher(response)

    def test_switching_to_an_organisation_without_the_section_lands_on_one_it_shows(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation_a = OrganisationFactory(name="Org A")
        organisation_b = OrganisationFactory(name="Org B")
        educator = UserFactory(staff=True)
        assign_object_role(educator, organisation_a, "organisation_admin")
        assign_object_role(educator, organisation_b, "organisation_staff_viewer")
        client = logged_in_client(educator)

        response = _switch(client, _interface_url(organisation_b.slug, "cohorts"))

        assert response.status_code == 200
        assert response["HX-Push-Url"] == _interface_url(organisation_b.slug, "staff")

    def test_a_hidden_section_is_still_a_404_without_a_switch(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory()
        educator = UserFactory(staff=True)
        assign_object_role(educator, organisation, "organisation_staff_viewer")
        client = logged_in_client(educator)

        response = client.get(_interface_url(organisation.slug, "cohorts"))

        assert response.status_code == 404

    def test_switcher_links_keep_the_visitor_on_the_same_section(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """Switching from the learners list must land on the other organisation's
        learners list, not bounce the visitor back to cohorts."""
        organisation_a, organisation_b, _cohort_a, educator = (
            _two_organisation_educator()
        )
        client = logged_in_client(educator)

        response = client.get(_interface_url(organisation_a.slug, "learners"))

        assert _interface_url(organisation_b.slug, "learners") in _switcher(response)


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestSwitchOnAForeignDetailPage:
    """Switching while sitting on a detail page belonging to the organisation
    being left: the detail row does not exist in the new organisation, so the
    switch softens to that organisation's list rather than 404ing."""

    def test_a_switch_lands_on_the_new_organisations_list_with_a_toast(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        _organisation_a, organisation_b, cohort_a, educator = (
            _two_organisation_educator()
        )
        CohortFactory(organisation=organisation_b, name="Cohort B Only")
        client = logged_in_client(educator)

        response = _switch(
            client, _interface_url(organisation_b.slug, f"cohorts/{cohort_a.pk}")
        )

        assert response.status_code == 200
        content = response.content.decode()
        assert "Cohort B Only" in content
        assert "Cohort A Only" not in content
        # The list's own URLs hang off the list, not the foreign detail.
        assert f"cohorts/{cohort_a.pk}/cohorts" not in content
        assert response["HX-Push-Url"] == _interface_url(organisation_b.slug, "cohorts")
        (toast,) = [
            toast
            for fragment in lxml.html.fragments_fromstring(content)
            if isinstance(fragment, lxml.html.HtmlElement)
            for toast in fragment.xpath(
                'descendant-or-self::div[@hx-swap-oob="beforeend:#toast-region-polite"]'
                '/div[@x-data="toast"][@data-severity="info"]'
            )
        ]
        text = toast.text_content()
        assert "Org B" in text
        assert "cohort" in text
        # Nothing is left queued for the next page load.
        assert list(get_messages(response.wsgi_request)) == []

    def test_foreign_detail_without_the_switch_header_still_404s(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        _organisation_a, organisation_b, cohort_a, educator = (
            _two_organisation_educator()
        )
        client = logged_in_client(educator)

        response = client.get(
            _interface_url(organisation_b.slug, f"cohorts/{cohort_a.pk}"),
            HTTP_HX_REQUEST="true",
            HTTP_HX_TARGET="main-content",
        )

        assert response.status_code == 404

    def test_switch_to_a_genuinely_nonexistent_path_segment_still_404s(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        """Pins the narrow wrong-organisation catch: an unknown path
        segment is a different failure than "wrong organisation" and must
        not be relabelled into the softened redirect, switch header or not.
        """
        _organisation_a, organisation_b, _cohort_a, educator = (
            _two_organisation_educator()
        )
        client = logged_in_client(educator)

        response = _switch(
            client, _interface_url(organisation_b.slug, "no-such-section")
        )

        assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestSwitcherRendering:
    def test_two_organisations_give_a_menu_of_radio_options_with_the_current_checked(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation_a, _organisation_b, _cohort_a, educator = (
            _two_organisation_educator()
        )
        client = logged_in_client(educator)

        response = client.get(_interface_url(organisation_a.slug, "cohorts"))

        switcher = lxml.html.fromstring(_switcher(response))
        (trigger,) = switcher.cssselect("button[aria-haspopup='menu']")
        assert trigger.get("aria-label") == "Switch organisation"
        (trigger_tile,) = trigger.cssselect("[data-scope-initials]")
        assert trigger_tile.text_content().strip() == "OA"
        assert trigger_tile.get("aria-hidden") == "true"
        (menu,) = switcher.cssselect("[role='menu']")
        assert menu.get("aria-label") == "Switch organisation"
        options = menu.cssselect("[role='menuitemradio']")
        assert [
            (" ".join(option.text_content().split()), option.get("aria-checked"))
            for option in options
        ] == [("OA Org A", "true"), ("OB Org B", "false")]
        assert [
            option.cssselect("[data-scope-initials]")[0].text_content().strip()
            for option in options
        ] == ["OA", "OB"]
        # Only a superuser is offered the item that creates an organisation.
        assert switcher.cssselect("[role='menuitem']") == []
        assert switcher.cssselect("[role='separator']") == []

    def test_the_tiles_draw_the_letters_the_organisation_mark_draws(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        northside = OrganisationFactory(name="Northside")
        acme = OrganisationFactory(name="Acme Corp Ltd")
        educator = UserFactory(staff=True)
        assign_object_role(educator, northside, "organisation_admin")
        assign_object_role(educator, acme, "organisation_admin")
        client = logged_in_client(educator)

        response = client.get(_interface_url(northside.slug, "cohorts"))

        switcher = lxml.html.fromstring(_switcher(response))
        (trigger,) = switcher.cssselect("button[aria-haspopup='menu']")
        (trigger_tile,) = trigger.cssselect("[data-scope-initials]")
        assert trigger_tile.text_content().strip() == "NO"
        options = switcher.cssselect("[role='menuitemradio']")
        assert {" ".join(option.text_content().split()) for option in options} == {
            "AC Acme Corp Ltd",
            "NO Northside",
        }

    def test_an_organisation_whose_name_has_no_letters_draws_the_unknown_icon(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        digits = OrganisationFactory(name="123")
        other = OrganisationFactory(name="Org B")
        educator = UserFactory(staff=True)
        assign_object_role(educator, digits, "organisation_admin")
        assign_object_role(educator, other, "organisation_admin")
        client = logged_in_client(educator)

        response = client.get(_interface_url(digits.slug, "cohorts"))

        switcher = lxml.html.fromstring(_switcher(response))
        (trigger,) = switcher.cssselect("button[aria-haspopup='menu']")
        assert trigger.cssselect("[data-scope-icon] svg[data-icon='unknown']")
        (digits_option,) = [
            option
            for option in switcher.cssselect("[role='menuitemradio']")
            if option.get("aria-checked") == "true"
        ]
        assert digits_option.cssselect("[data-scope-icon] svg[data-icon='unknown']")
        assert digits_option.cssselect("[data-scope-initials]") == []

    def test_the_single_organisation_shell_draws_the_unknown_icon_for_no_letters(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory(name="123")
        educator = UserFactory(staff=True)
        assign_object_role(educator, organisation, "organisation_admin")
        client = logged_in_client(educator)

        response = client.get(_interface_url(organisation.slug, "cohorts"))

        switcher = lxml.html.fromstring(_switcher(response))
        assert switcher.cssselect("[data-scope-icon] svg[data-icon='unknown']")
        assert switcher.cssselect("[data-scope-initials]") == []

    def test_a_single_organisation_renders_its_tile_and_name_and_no_dropdown(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory(name="Solo Org")
        educator = UserFactory(staff=True)
        assign_object_role(educator, organisation, "organisation_admin")
        client = logged_in_client(educator)

        response = client.get(_interface_url(organisation.slug, "cohorts"))

        markup = _switcher(response)
        assert "Solo Org" in markup
        assert 'role="menuitemradio"' not in markup
        switcher = lxml.html.fromstring(markup)
        (tile,) = switcher.cssselect("[data-scope-initials]")
        assert tile.text_content().strip() == "SO"
        assert not switcher.cssselect("button")
        assert not switcher.cssselect("svg")


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestSwitchFromAnAttemptReview:
    """A sitting belongs to one organisation's learner and its section has no
    list, so a switch lands on the other organisation's first visible section."""

    def test_lands_on_the_new_organisations_first_visible_section(
        self, logged_in_client: Callable[[User], Client]
    ) -> None:
        organisation_a, organisation_b, _cohort_a, educator = (
            _two_organisation_educator()
        )
        attempt = CourseFormAttemptFactory(
            form=FormFactory(strategy=FormStrategy.QUIZ),
            course_progress__learner=LearnerFactory(organisation=organisation_a),
        )
        client = logged_in_client(educator)

        response = _switch(
            client,
            _interface_url(
                organisation_b.slug, f"quiz-attempts/{attempt.form_progress.pk}"
            ),
        )

        assert response.status_code == 200
        assert response["HX-Push-Url"] == _interface_url(
            organisation_b.slug, "dashboard"
        )


@pytest.mark.django_db
@pytest.mark.usefixtures("_messaging_on")
def test_the_sidebar_lists_the_sections_above_the_signed_in_users_block(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory(
        staff=True, first_name="Ada", last_name="Lovelace", email="ada@example.com"
    )
    assign_object_role(user, organisation, "organisation_admin")

    response = logged_in_client(user).get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
        )
    )

    page = response.content.decode()
    (nav,) = lxml.html.fromstring(page).cssselect("#sidebar-nav")
    links = nav.cssselect("a[href^='/educator/']")
    assert sorted(
        link.get("href").rstrip("/").rsplit("/", 1)[-1] for link in links
    ) == [
        "audit-log",
        "cohorts",
        "courses",
        "dashboard",
        "learners",
        "organisation-settings",
        "staff",
    ]
    assert all(link.cssselect("svg") for link in links)
    # Each link is named by its label alone.
    icons = nav.cssselect("ul > li > a svg")
    assert icons
    assert all(icon.get("aria-hidden") == "true" for icon in icons)
    assert not any(icon.get("aria-label") for icon in icons)
    dialog = nav.xpath("ancestor::dialog[@aria-label='Navigation']")[0]
    # The sheet closes by a backdrop tap or Esc, with no close control.
    assert not dialog.xpath(".//button[@aria-label='Close navigation']")
    (user_block,) = dialog.cssselect("#sidebar-user")
    assert user_block.getparent() is nav.getparent()
    assert nav in user_block.itersiblings(preceding=True)
    (avatar,) = user_block.cssselect("span[aria-hidden='true']")
    assert avatar.text_content().strip() == "AL"
    assert "Ada Lovelace" in user_block.text_content()
    assert "ada@example.com" in user_block.text_content()
    (settings_link,) = user_block.cssselect("a[aria-label='Account settings']")
    assert settings_link.get("href") == reverse("accounts:account_profile")
    assert settings_link.cssselect("svg")
    # A user without a picture gets initials alone.
    assert not user_block.cssselect("img")
    assert 'src="None"' not in page


@pytest.mark.django_db
def test_a_user_with_no_name_shows_their_email_once(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory(
        staff=True, first_name="", last_name="", email="nameless@example.com"
    )
    assign_object_role(user, organisation, "organisation_admin")
    response = logged_in_client(user).get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation.slug, "path_string": "cohorts"},
        )
    )

    (user_block,) = lxml.html.fromstring(response.content).cssselect("#sidebar-user")

    assert user_block.text_content().count("nameless@example.com") == 1
    (avatar,) = user_block.cssselect("span[aria-hidden='true']")
    assert avatar.text_content().strip() == "NA"


def _sidebar_user_blocks(
    client: Client, organisation_slug: str
) -> tuple[list[lxml.html.HtmlElement], str]:
    response = client.get(
        reverse(
            "educator_interface:interface",
            kwargs={"organisation_slug": organisation_slug, "path_string": "cohorts"},
        )
    )
    page = response.content.decode()
    return lxml.html.fromstring(page).cssselect("#sidebar-user"), page


@pytest.mark.django_db
def test_the_user_block_shows_a_users_picture_with_its_fallback_script(
    mock_site_context: Site, logged_in_client: Callable[[AbstractBaseUser], Client]
) -> None:
    organisation = OrganisationFactory()
    user = UserFactory(staff=True, with_profile_picture=True)
    assign_object_role(user, organisation, "organisation_admin")

    blocks, page = _sidebar_user_blocks(logged_in_client(user), organisation.slug)

    sources = [
        image.get("src")
        for block in blocks
        for image in block.cssselect("img[data-profile-picture]")
    ]
    assert blocks
    assert sources == [user.profile_picture_url] * len(blocks)
    scripts = lxml.html.fromstring(page).cssselect(
        "head script[src$='base/js/profile-picture-fallback.js']"
    )
    assert len(scripts) == 1
    assert scripts[0].get("defer") is None


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestCreateOrganisationInTheSwitcher:
    def test_a_superuser_is_offered_the_create_item_with_one_organisation(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory()
        client = logged_in_client(UserFactory(superuser=True))

        response = client.get(_interface_url(organisation.slug, "dashboard"))

        switcher = _switcher(response)
        (create_item,) = lxml.html.fromstring(switcher).cssselect("[role='menuitem']")
        assert create_item.get("hx-get") == reverse("educator_interface:scope_create")


@pytest.mark.django_db
@pytest.mark.usefixtures("_site_context")
class TestScopeCreate:
    url_name = "educator_interface:scope_create"

    def test_an_organisation_admin_is_refused_a_get(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")
        client = logged_in_client(user)

        response = client.get(reverse(self.url_name))

        assert response.status_code == 403

    def test_an_organisation_admin_is_refused_a_post(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        organisation = OrganisationFactory()
        user = UserFactory(staff=True)
        assign_object_role(user, organisation, "organisation_admin")
        client = logged_in_client(user)

        response = client.post(reverse(self.url_name), {"name": "Sneaky"})

        assert response.status_code == 403
        assert not Organisation.objects.filter(name="Sneaky").exists()

    def test_an_anonymous_htmx_post_reloads_into_login(self) -> None:
        response = Client().post(
            reverse(self.url_name), {"name": "Sneaky"}, HTTP_HX_REQUEST="true"
        )

        assert response.status_code == 204
        assert "login" in response["HX-Redirect"]
        assert not Organisation.objects.filter(name="Sneaky").exists()

    def test_an_anonymous_htmx_get_reloads_into_login(self) -> None:
        response = Client().get(reverse(self.url_name), HTTP_HX_REQUEST="true")

        assert response.status_code == 204
        assert "login" in response["HX-Redirect"]

    def test_after_login_an_anonymous_post_returns_to_the_interface(self) -> None:
        response = Client().post(reverse(self.url_name), {"name": "Sneaky"})

        assert response.status_code == 302
        assert response["Location"].endswith(
            f"?next={reverse('educator_interface:root')}"
        )

    def test_a_superuser_gets_the_dialog_form(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(superuser=True))

        response = client.get(reverse(self.url_name))

        assert response.status_code == 200
        assert 'name="name"' in response.content.decode()

    def test_a_valid_post_creates_the_organisation_and_navigates_into_it(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        OrganisationFactory()
        client = logged_in_client(UserFactory(superuser=True))

        response = client.post(reverse(self.url_name), {"name": "Brand New"})

        assert response.status_code == 204
        organisation = Organisation.objects.get(name="Brand New")
        assert json.loads(response["HX-Location"]) == {
            "path": _interface_url(organisation.slug, "dashboard"),
            "target": "#main-content",
            "swap": "outerHTML",
        }
        assert "closeModal" in response["HX-Trigger"]
        assert client.session[EDUCATOR_SCOPE.session_key] == organisation.slug

    def test_a_duplicate_name_answers_422_with_the_error_on_the_field(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        OrganisationFactory(name="Taken")
        client = logged_in_client(UserFactory(superuser=True))

        response = client.post(reverse(self.url_name), {"name": "Taken"})

        assert response.status_code == 422
        assert response.context["form"].has_error("name", code="unique")
        assert Organisation.objects.filter(name="Taken").count() == 1


@pytest.fixture
def _no_organisations(mock_site_context: Site) -> None:
    """A site with no organisations: a new Site gets a default one."""
    Organisation.objects.all().delete()


@pytest.mark.django_db
@pytest.mark.usefixtures("_no_organisations")
class TestLandingWithNoOrganisations:
    def test_a_superuser_sees_a_create_button_and_no_switcher(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(superuser=True))

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 200
        document = lxml.html.fromstring(response.content)
        create_url = reverse("educator_interface:scope_create")
        assert document.cssselect(f"[hx-get^='{create_url}']")
        assert document.cssselect("#scope-switcher") == []

    def test_a_staff_user_gets_a_404(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(staff=True))

        response = client.get(reverse("educator_interface:root"))

        assert response.status_code == 404

    def test_a_valid_post_from_the_landing_redirects_the_whole_page(
        self, logged_in_client: Callable[[AbstractBaseUser], Client]
    ) -> None:
        client = logged_in_client(UserFactory(superuser=True))

        response = client.post(
            reverse("educator_interface:scope_create"), {"name": "First One"}
        )

        organisation = Organisation.objects.get(name="First One")
        assert response.status_code == 204
        assert response["HX-Redirect"] == _interface_url(organisation.slug, "dashboard")
