"""The educator dashboard: a base view with no instance and no table."""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable
from datetime import timedelta
from typing import cast

import lxml.html
import pytest
from panel_framework.errors import PanelBodyTooLargeError
from pytest_django.fixtures import DjangoAssertNumQueries

from django.contrib.auth.models import AbstractBaseUser
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponse
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import CourseFactory, TopicFactory
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.dashboard.panels import gathered_figures
from freedom_ls.educator_interface.tests.helpers import (
    cohort_with_idle_and_failed_learners,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management import capabilities
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
)
from freedom_ls.learner_management.models import Cohort, CohortMembership, Learner
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import topic_progress
from freedom_ls.role_based_permissions.loader import get_role_config
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.factories import SiteFactory


@pytest.fixture(autouse=True)
def _empty_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def educator(mock_site_context: Site) -> tuple[Organisation, AbstractBaseUser]:
    organisation: Organisation = OrganisationFactory(name="Northside Academy")
    user: AbstractBaseUser = UserFactory(staff=True)
    assign_object_role(user, organisation, "organisation_admin")
    return organisation, user


def _dashboard_url(organisation: Organisation) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": "dashboard"},
    )


def _region_id(organisation: Organisation) -> str:
    return "panel-" + re.sub(r"[^\w-]+", "-", _dashboard_url(organisation)).strip("-")


def _load_region(
    client: Client, organisation: Organisation, **params: str
) -> HttpResponse:
    """The fetch the skeleton fires: the dashboard's own region with loaded=1.
    A page link of the Needs attention list sends the same fetch with its
    page number in `params`."""
    return cast(
        HttpResponse,
        client.get(
            _dashboard_url(organisation),
            {"loaded": "1", **params},
            HTTP_HX_REQUEST="true",
            HTTP_HX_TARGET=_region_id(organisation),
        ),
    )


def _tiles(response: HttpResponse) -> dict[str, str]:
    """Each stat tile's hook mapped to its value text."""
    document = lxml.html.fromstring(response.content.decode())
    return {
        tile.get("data-testid"): tile.xpath("string(.//dd[1])").strip()
        for tile in document.cssselect("[data-testid$='-tile']")
    }


def _members(cohort: Cohort, last_names: list[str]) -> list:
    return [
        CohortMembershipFactory(
            cohort=cohort,
            learner__user=UserFactory(first_name="Learner", last_name=last_name),
        ).learner
        for last_name in last_names
    ]


def _finish_topic(course, learner, days_ago: int = 0) -> None:
    topic = course.items.get().child
    record = course_progress_record(course, learner.user)
    topic_progress(
        record, topic, complete_time=timezone.now() - timedelta(days=days_ago)
    )


def _course_with_topic(**kwargs):
    course = CourseFactory(**kwargs)
    course.items.create(child=TopicFactory(), order=0)
    return course


def _registered_cohort(organisation: Organisation, **kwargs) -> Cohort:
    """A cohort registered for a one-topic course, so its idle members are flagged."""
    cohort: Cohort = CohortFactory(organisation=organisation, **kwargs)
    CohortCourseRegistrationFactory(cohort=cohort, course=_course_with_topic())
    return cohort


def _grant(user: AbstractBaseUser, role: str, target) -> AbstractBaseUser:
    assign_object_role(user, target, role)
    return user


@pytest.fixture
def scoped_organisation(mock_site_context: Site):
    """Cohort A (2 learners) and cohort B (3), plus a cohort of another site (4)."""
    organisation: Organisation = OrganisationFactory()
    cohort_a = _registered_cohort(organisation, name="Visible A")
    cohort_b = _registered_cohort(organisation, name="Hidden B")
    _members(cohort_a, ["Alpha", "Bravo"])
    _members(cohort_b, ["Charlie", "Delta", "Echo"])
    other_site = SiteFactory()
    other_cohort = CohortFactory(site=other_site, name="Other site")
    CohortMembershipFactory.create_batch(4, cohort=other_cohort, site=other_site)
    return organisation, cohort_a


@pytest.mark.django_db
def test_the_page_renders_four_tiles_two_of_them_skeletons(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha"])

    response = logged_in_client(user).get(_dashboard_url(organisation))

    document = lxml.html.fromstring(response.content.decode())
    assert list(_tiles(response)) == [
        "learners-tile",
        "cohorts-tile",
        "average-progress-tile",
        "attention-tile",
    ]
    assert len(document.xpath("//dl//div[@data-skeleton-line]")) == 2


@pytest.mark.django_db
def test_the_cohorts_tile_link_is_named_by_what_it_counts(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha"])
    CohortFactory(organisation=organisation)

    response = logged_in_client(user).get(_dashboard_url(organisation))

    document = lxml.html.fromstring(response.content.decode())
    (link,) = document.cssselect("a[data-testid='cohorts-tile']")
    assert link.get("aria-label") == "2 cohorts"


@pytest.mark.django_db
def test_the_loaded_fetch_fills_the_two_lazy_tiles(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha", "Bravo"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    assert _tiles(response)["attention-tile"] == "2"
    assert len(document.xpath("//dl//div[@data-skeleton-line]")) == 0
    assert document.cssselect("[data-panel-box] header time")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("role", "learners", "cohorts"),
    [
        ("organisation_admin", "5", "2"),
        ("cohort_admin", "2", "1"),
        ("cohort_viewer", "2", "1"),
    ],
)
def test_every_figure_covers_only_the_cohorts_the_role_can_see(
    scoped_organisation, logged_in_client, role: str, learners: str, cohorts: str
) -> None:
    organisation, cohort_a = scoped_organisation
    target = organisation if role == "organisation_admin" else cohort_a
    user = _grant(UserFactory(staff=True), role, target)
    client = logged_in_client(user)

    inline = _tiles(client.get(_dashboard_url(organisation)))
    loaded = _tiles(_load_region(client, organisation))

    assert (inline["learners-tile"], inline["cohorts-tile"]) == (learners, cohorts)
    assert loaded["attention-tile"] == learners


@pytest.mark.django_db
def test_the_attention_tile_counts_every_flagged_learner_beyond_the_first_page(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    cohort = _registered_cohort(organisation)
    _members(cohort, [f"Learner{n:02d}" for n in range(15)])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    assert _tiles(response)["attention-tile"] == "15"
    assert len(_attention_learner_triggers(document)) == 12
    (count,) = _needs_attention(document).cssselect("[data-entry-count]")
    assert re.findall(r"\d+", count.text_content()) == ["1", "12", "15"]


def _needs_attention(document: lxml.html.HtmlElement) -> lxml.html.HtmlElement:
    (card,) = document.cssselect("[data-testid='needs-attention-card']")
    return card


def _cohort_progress(document: lxml.html.HtmlElement) -> lxml.html.HtmlElement:
    (card,) = document.cssselect("[data-testid='cohort-progress-card']")
    return card


def _attention_learner_triggers(
    document: lxml.html.HtmlElement,
) -> list[lxml.html.HtmlElement]:
    """The learner quick view trigger of each Needs attention row."""
    return list(document.cssselect("li > div > div > a[aria-controls='quick-view']"))


@pytest.mark.django_db
def test_the_needs_attention_list_is_paged_and_a_page_link_refetches_the_region(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """The list used to stop at "Showing 12 of 15", with no way to the rest."""
    organisation, user = educator
    cohort = _registered_cohort(organisation)
    _members(cohort, [f"Learner{n:02d}" for n in range(15)])
    client = logged_in_client(user)

    first = lxml.html.fromstring(_load_region(client, organisation).content.decode())
    (next_link,) = {
        link.get("hx-get")
        for link in _needs_attention(first).cssselect("a[hx-get*='attention-page=2']")
    }
    second_response = _load_region(client, organisation, **{"attention-page": "2"})
    second = lxml.html.fromstring(second_response.content.decode())

    # The link keeps loaded=1, so it fetches the loaded region, and names page 2.
    assert next_link.startswith(_dashboard_url(organisation) + "?")
    assert "loaded=1" in next_link
    assert "attention-page=2" in next_link
    (target,) = {
        link.get("hx-target")
        for link in _needs_attention(first).cssselect("a[hx-get*='attention-page=2']")
    }
    assert target == f"#{_region_id(organisation)}"
    assert len(_attention_learner_triggers(second)) == 3
    (count,) = _needs_attention(second).cssselect("[data-entry-count]")
    assert re.findall(r"\d+", count.text_content()) == ["13", "15", "15"]
    # The tile still counts every flagged learner.
    assert _tiles(second_response)["attention-tile"] == "15"


@pytest.mark.django_db
def test_a_needs_attention_list_that_fits_one_page_shows_no_pager(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha", "Beta"])

    response = _load_region(logged_in_client(user), organisation)

    card = _needs_attention(lxml.html.fromstring(response.content.decode()))
    (count,) = card.cssselect("[data-entry-count]")
    assert re.findall(r"\d+", count.text_content()) == ["2"]
    assert card.cssselect("a[hx-get*='attention-page=']") == []


@pytest.fixture
def shared_learner(mock_site_context: Site):
    """One learner in two cohorts: 50% but inactive for 10 days in one, 0% in the other."""
    organisation: Organisation = OrganisationFactory()
    course_a, course_b = _course_with_topic(), _course_with_topic()
    cohort_a = CohortFactory(organisation=organisation, name="First")
    cohort_b = CohortFactory(organisation=organisation, name="Second")
    CohortCourseRegistrationFactory(cohort=cohort_a, course=course_a)
    CohortCourseRegistrationFactory(cohort=cohort_b, course=course_b)
    (learner,) = _members(cohort_a, ["Shared"])
    CohortMembershipFactory(cohort=cohort_b, learner=learner)
    _finish_topic(course_a, learner, days_ago=10)
    # A second topic keeps the learner short of complete, so the lapse still counts.
    course_a.items.create(child=TopicFactory(), order=1)
    return organisation, [cohort_a, cohort_b]


@pytest.mark.django_db
def test_a_learner_in_two_cohorts_counts_once_at_the_mean_of_their_completions(
    shared_learner,
) -> None:
    _organisation, cohorts = shared_learner

    figures = gathered_figures(cohorts)

    assert figures.average_progress == 25
    assert figures.attention_count == 1
    assert [len(row.cohorts) for row in figures.attention_page] == [2]
    assert figures.attention_page[0].lowest_completion == 0


@pytest.mark.django_db
def test_attention_rows_order_by_lowest_completion_then_sort_key(
    mock_site_context: Site,
) -> None:
    course = _course_with_topic()
    cohort = cast(Cohort, CohortFactory())
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    zero_progress = _members(cohort, ["Baker", "Able"])
    (finished,) = _members(cohort, ["Aaron"])
    _finish_topic(course, finished, days_ago=10)
    course.items.create(child=TopicFactory(), order=1)

    figures = gathered_figures([cohort])

    assert len(zero_progress) == 2
    assert [row.full_name for row in figures.attention_page] == [
        "Learner Able",
        "Learner Baker",
        "Learner Aaron",
    ]


@pytest.mark.django_db
def test_cohort_rows_order_by_lowest_mean_then_name_with_an_empty_cohort_last(
    mock_site_context: Site,
) -> None:
    organisation: Organisation = OrganisationFactory()
    course = _course_with_topic()
    zulu = CohortFactory(organisation=organisation, name="Zulu")
    CohortCourseRegistrationFactory(cohort=zulu, course=course)
    (finisher,) = _members(zulu, ["Done"])
    _finish_topic(course, finisher)
    cohorts = [
        zulu,
        CohortFactory(organisation=organisation, name="Empty"),
        _registered_cohort(organisation, name="Bravo"),
        _registered_cohort(organisation, name="Alpha"),
    ]
    _members(cohorts[2], ["One"])
    _members(cohorts[3], ["Two"])

    figures = gathered_figures(cohorts)

    assert [row.cohort.name for row in figures.cohort_rows] == [
        "Alpha",
        "Bravo",
        "Zulu",
        "Empty",
    ]
    assert [row.mean_completion for row in figures.cohort_rows] == [0, 0, 100, None]


@pytest.mark.django_db
@override_settings(REPORTS_MAX_LEARNERS=2)
def test_an_over_limit_cohort_is_counted_inline_and_listed_as_a_row(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation, name="Big"), ["A", "B", "C"])
    _members(_registered_cohort(organisation, name="Small"), ["D"])
    client = logged_in_client(user)

    inline = _tiles(client.get(_dashboard_url(organisation)))
    loaded = _load_region(client, organisation)

    assert (inline["learners-tile"], inline["cohorts-tile"]) == ("4", "2")
    assert _tiles(loaded)["attention-tile"] == "1"
    document = lxml.html.fromstring(loaded.content.decode())
    rows = {
        row.xpath("string(.//a[not(@aria-controls)])").strip(): row
        for row in _cohort_progress(document).cssselect("ul > li")
    }
    # Both cohorts are rows of the one list; none is a notice above it.
    assert list(rows) == ["Small", "Big"]
    # The warning takes the progress bar's place.
    (badge,) = rows["Big"].cssselect("[data-over-limit]")
    assert badge.get("data-tone") == "warning"
    assert re.findall(r"\d+", badge.text_content()) == ["2"]
    assert re.findall(r"\d+", rows["Big"].text_content()) == ["3", "2"]
    assert rows["Big"].cssselect("progress") == []
    assert rows["Small"].cssselect("progress")


@pytest.mark.django_db
@override_settings(REPORTS_MAX_LEARNERS=2)
def test_the_over_limit_warning_and_the_figures_date_sit_inside_the_cards(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """Both used to sit between the tiles and the cards, on the bare canvas."""
    organisation, user = educator
    _members(_registered_cohort(organisation, name="Big"), ["A", "B", "C"])
    _members(_registered_cohort(organisation, name="Small"), ["D"])

    loaded = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(loaded.content.decode())
    progress = _cohort_progress(document)
    (warning,) = document.cssselect("[data-over-limit]")
    assert warning in progress.cssselect("ul > li [data-over-limit]")
    for card in (_needs_attention(document), progress):
        assert card.cssselect("header p time[x-data='localTime']")
    loose = [
        element
        for element in document.cssselect("time")
        if not element.xpath("ancestor::*[@data-panel-box]")
    ]
    assert loose == []


@pytest.mark.django_db
def test_the_no_cohorts_message_sits_inside_a_card(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator

    response = logged_in_client(user).get(_dashboard_url(organisation))

    document = lxml.html.fromstring(response.content.decode())
    (message,) = document.cssselect("[data-testid='no-active-cohorts']")
    assert message.xpath("ancestor::*[@data-panel-box]")


@pytest.mark.django_db
@override_settings(REPORTS_MAX_LEARNERS=1)
def test_no_figures_date_is_shown_when_every_cohort_is_over_the_limit(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation, name="Big"), ["A", "B"])

    loaded = _load_region(logged_in_client(user), organisation).content.decode()

    document = lxml.html.fromstring(loaded)
    assert document.cssselect("time") == []
    assert document.cssselect("[data-over-limit]")


def _loaded_query_count(client: Client, organisation: Organisation) -> int:
    with CaptureQueriesContext(connection) as queries:
        _load_region(client, organisation)
    return len(queries.captured_queries)


@pytest.mark.django_db
def test_a_warm_load_costs_the_same_queries_however_many_cohorts_there_are(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    client = logged_in_client(user)
    _members(_registered_cohort(organisation, name="Alpha"), ["A"])
    _load_region(client, organisation)
    with_one = _loaded_query_count(client, organisation)

    for name in ("Bravo", "Charlie", "Delta"):
        _members(_registered_cohort(organisation, name=name), ["A"])
    _load_region(client, organisation)

    assert _loaded_query_count(client, organisation) == with_one


def _by_testid(response: HttpResponse, testid: str) -> list[lxml.html.HtmlElement]:
    document = lxml.html.fromstring(response.content.decode())
    return list(document.cssselect(f"[data-testid='{testid}']"))


def _create_cohort_url(organisation: Organisation) -> str:
    return f"{_dashboard_url(organisation)}/__actions/create_cohort"


def _create_cohort_triggers(
    response: HttpResponse,
) -> list[lxml.html.HtmlElement]:
    document = lxml.html.fromstring(response.content.decode())
    return cast(
        "list[lxml.html.HtmlElement]",
        document.cssselect("[data-panel-box] a[hx-get*='/__actions/create_cohort']"),
    )


@pytest.mark.django_db
@pytest.mark.parametrize("inactive_cohorts", [0, 2])
def test_an_organisation_admin_with_no_active_cohort_is_offered_create_cohort(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    inactive_cohorts: int,
) -> None:
    organisation, user = educator
    CohortFactory.create_batch(
        inactive_cohorts, organisation=organisation, is_active=False
    )

    response = logged_in_client(user).get(_dashboard_url(organisation))

    assert _by_testid(response, "no-active-cohorts")
    assert _by_testid(response, "attention-tile") == []
    (trigger,) = _create_cohort_triggers(response)
    assert trigger.get("hx-get").split("?")[0] == _create_cohort_url(organisation)


@pytest.mark.django_db
def test_a_cohort_role_with_no_active_cohort_is_told_none_are_assigned(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, _admin = educator
    inactive = CohortFactory(organisation=organisation, is_active=False)
    user = _grant(UserFactory(staff=True), "cohort_viewer", inactive)

    response = logged_in_client(user).get(_dashboard_url(organisation))

    assert _by_testid(response, "no-assigned-cohorts")
    assert _create_cohort_triggers(response) == []


@pytest.mark.django_db
def test_a_role_that_may_change_but_not_add_cohorts_is_offered_no_button(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    organisation, user = educator
    roles = dict(get_role_config(organisation.site.name))
    roles["organisation_admin"] = dataclasses.replace(
        roles["organisation_admin"],
        permissions=roles["organisation_admin"].permissions
        - {"freedom_ls_learner_management.add_cohort"},
    )
    monkeypatch.setattr(capabilities, "get_role_config", lambda site_name: roles)

    response = logged_in_client(user).get(_dashboard_url(organisation))

    assert _by_testid(response, "no-active-cohorts")
    assert _create_cohort_triggers(response) == []


@pytest.mark.django_db
def test_a_dashboard_with_an_active_cohort_offers_no_create_cohort_button(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    CohortFactory(organisation=organisation)
    client = logged_in_client(user)

    inline = client.get(_dashboard_url(organisation))
    loaded = _load_region(client, organisation)

    assert _create_cohort_triggers(inline) == []
    assert _create_cohort_triggers(loaded) == []


@pytest.mark.django_db
def test_the_dashboard_create_cohort_dialog_offers_add_alone(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator

    response = logged_in_client(user).get(
        _create_cohort_url(organisation), HTTP_HX_REQUEST="true"
    )

    document = lxml.html.fromstring(response.content.decode())
    (submit,) = document.cssselect("footer button[type='submit']")
    assert submit.get("value") != "add_another"


@pytest.mark.django_db
def test_creating_a_cohort_from_the_dashboard_navigates_to_it(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator

    response = logged_in_client(user).post(
        _create_cohort_url(organisation),
        {"name": "First intake"},
        HTTP_HX_REQUEST="true",
    )

    cohort = Cohort.objects.get(organisation=organisation, name="First intake")
    assert json.loads(response["HX-Location"])["path"] == _interface_path(
        organisation, f"cohorts/{cohort.pk}"
    )


def _attention_tile_links(response: HttpResponse) -> list[lxml.html.HtmlElement]:
    return [tile for tile in _by_testid(response, "attention-tile") if tile.tag == "a"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("last_names", "accessible_name"),
    [
        ([], "0 learners needing attention"),
        (["Alpha"], "1 learner needing attention"),
        (["Alpha", "Bravo", "Charlie"], "3 learners needing attention"),
    ],
)
def test_the_loaded_attention_tile_links_to_the_needs_attention_heading(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    last_names: list[str],
    accessible_name: str,
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), last_names)

    response = _load_region(logged_in_client(user), organisation)

    (link,) = _attention_tile_links(response)
    assert link.get("href") == "#needs-attention-title"
    assert link.get("aria-label") == accessible_name
    document = lxml.html.fromstring(response.content.decode())
    assert len(document.cssselect("#needs-attention-title")) == 1


@pytest.mark.django_db
def test_the_attention_tile_is_not_a_link_while_the_figures_load(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha"])

    response = logged_in_client(user).get(_dashboard_url(organisation))

    assert _by_testid(response, "attention-tile")
    assert _attention_tile_links(response) == []


@pytest.mark.django_db
def test_the_attention_tile_is_not_a_link_when_the_figures_are_too_large_to_show(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha"])

    def refuse(cohorts: list[Cohort], attention_page: str | None = None) -> None:
        raise PanelBodyTooLargeError("Too many learners to show.")

    monkeypatch.setattr(
        "freedom_ls.educator_interface.panels.dashboard.panels.gathered_figures",
        refuse,
    )

    response = _load_region(logged_in_client(user), organisation)

    assert "Too many learners to show." in response.content.decode()
    assert _by_testid(response, "attention-tile")
    assert _attention_tile_links(response) == []


@pytest.mark.django_db
def test_an_empty_cohort_loads_with_a_dash_for_average_progress(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    CohortFactory(organisation=organisation)

    response = _load_region(logged_in_client(user), organisation)

    assert response.status_code == 200
    assert _tiles(response)["average-progress-tile"] == "\u2014"
    assert _by_testid(response, "nobody-flagged")


@pytest.mark.django_db
def test_members_of_a_cohort_registered_for_no_course_are_not_flagged(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """With nothing to start, no activity is not a sign of risk."""
    organisation, user = educator
    _members(CohortFactory(organisation=organisation), ["Idle", "Waiting"])

    response = _load_region(logged_in_client(user), organisation)

    assert _tiles(response)["attention-tile"] == "0"
    assert _by_testid(response, "nobody-flagged")


@pytest.mark.django_db
def test_an_attention_row_has_one_learner_link_and_a_named_quick_view_trigger(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    (learner,) = _members(_registered_cohort(organisation), ["Alpha"])
    learner_path = reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": organisation.slug,
            "path_string": f"learners/{learner.pk}",
        },
    )

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (button,) = document.xpath(
        "//li//a[@aria-controls='quick-view'][@aria-label='Quick view: Learner Alpha']"
    )
    (row,) = button.xpath("ancestor::li[1]")
    assert len(row.xpath(f".//a[@href='{learner_path}'][not(@aria-controls)]")) == 1
    assert button.get("hx-get") == f"{learner_path}/__quick-view"


@pytest.mark.django_db
def test_an_attention_rows_learner_quick_view_trigger_sits_beside_the_name(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """The learner's trigger used to be the row's last child, at the far right
    of the row, while the cohort's sat beside its name. It now follows the
    learner's name block directly."""
    organisation, user = educator
    (learner,) = _members(_registered_cohort(organisation), ["Alpha"])
    learner_path = _interface_path(organisation, f"learners/{learner.pk}")

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (button,) = document.xpath(
        "//li//a[@aria-controls='quick-view'][@aria-label='Quick view: Learner Alpha']"
    )
    (row,) = button.xpath("ancestor::li[1]")
    assert button.getparent() is not row
    name_block = button.getprevious()
    assert name_block is not None
    assert len(name_block.xpath(f".//a[@href='{learner_path}']")) == 1


@pytest.mark.django_db
def test_an_attention_row_names_each_flagged_cohorts_active_courses(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """The row says what the learner was meant to be doing: the cohort as a
    row link, then its courses."""
    organisation, user = educator
    cohort = CohortFactory(organisation=organisation, name="Night class")
    CohortCourseRegistrationFactory(
        cohort=cohort, course=_course_with_topic(title="Hydrology")
    )
    CohortCourseRegistrationFactory(
        cohort=cohort, course=_course_with_topic(title="Old syllabus"), is_active=False
    )
    _members(cohort, ["Alpha"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (row,) = document.xpath("//li[./div/div/a[@aria-controls='quick-view']]")
    (cohort_item,) = row.xpath(".//li[span/a[contains(., 'Night class')]]")
    (cohort_link,) = cohort_item.xpath("./span/a[not(@aria-controls)]")
    assert cohort_link.text_content().strip() == "Night class"
    (courses,) = cohort_item.xpath(".//dd")
    assert courses.text_content().strip() == "Hydrology"


@pytest.mark.django_db
def test_the_bare_root_redirects_to_the_dashboard(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator

    response = logged_in_client(user).get(reverse("educator_interface:root"))

    assert response["Location"] == reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": "dashboard"},
    )


def _flagged_learner(cohort: Cohort, **user_fields: object) -> Learner:
    membership = cast(
        CohortMembership,
        CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(**user_fields)
        ),
    )
    return membership.learner


def _dashboard_pictures(response: HttpResponse) -> list[str]:
    document = lxml.html.fromstring(response.content.decode())
    return [
        image.get("src") for image in document.cssselect("img[data-profile-picture]")
    ]


@pytest.mark.django_db
def test_a_flagged_learner_with_a_picture_shows_it_on_the_dashboard(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    pictured = UserFactory(with_profile_picture=True)
    CohortMembershipFactory(
        cohort=_registered_cohort(organisation), learner__user=pictured
    )

    response = _load_region(logged_in_client(user), organisation)

    assert _dashboard_pictures(response) == [pictured.profile_picture_url]


@pytest.mark.django_db
def test_a_flagged_learner_without_a_picture_shows_initials_alone_on_the_dashboard(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _flagged_learner(_registered_cohort(organisation))

    response = _load_region(logged_in_client(user), organisation)

    assert _dashboard_pictures(response) == []
    assert 'src="None"' not in response.content.decode()


@pytest.mark.django_db
def test_a_dashboard_row_whose_learner_cannot_be_resolved_shows_initials(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deleting a Learner also drops the row from the cached figures, so the missing avatar is forced."""
    organisation, user = educator
    CohortMembershipFactory(
        cohort=_registered_cohort(organisation),
        learner__user=UserFactory(
            with_profile_picture=True, first_name="Ada", last_name="Lovelace"
        ),
    )
    monkeypatch.setattr(
        "freedom_ls.educator_interface.panels.dashboard.panels.learner_avatars",
        lambda learner_ids: {},
    )

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    assert _dashboard_pictures(response) == []
    hidden = [
        span.text_content().strip()
        for span in document.cssselect("li span[aria-hidden='true']")
    ]
    assert hidden.count("AL") == 1


@pytest.mark.django_db
def test_more_flagged_learners_with_pictures_cost_no_more_queries_on_the_dashboard(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    django_assert_max_num_queries: DjangoAssertNumQueries,
) -> None:
    """Stays under the attention list cap, so every learner renders."""
    organisation, user = educator
    client = logged_in_client(user)
    cohort = _registered_cohort(organisation)
    _flagged_learner(cohort, with_profile_picture=True)
    one_learner = _loaded_query_count(client, organisation)
    for _ in range(5):
        _flagged_learner(cohort, with_profile_picture=True)
    cache.clear()

    with django_assert_max_num_queries(one_learner):
        response = _load_region(client, organisation)

    assert len(_dashboard_pictures(response)) == 6


@pytest.mark.django_db
def test_the_dashboard_badges_each_flag_once_with_no_sentence_restating_it(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    cohort_with_idle_and_failed_learners(organisation)

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    badges = [flag.get("data-flag") for flag in document.cssselect("[data-flag]")]
    # "Not started" already says there is no recorded activity.
    assert badges == ["failed_latest_quiz"]
    assert _by_testid(response, "flag-reason") == []
    tones = [
        status.get("data-tone") for status in _by_testid(response, "progress-status")
    ]
    assert sorted(tones) == ["info", "muted"]


def _interface_path(organisation: Organisation, path_string: str) -> str:
    return reverse(
        "educator_interface:interface",
        kwargs={"organisation_slug": organisation.slug, "path_string": path_string},
    )


@pytest.mark.django_db
def test_the_learners_tile_link_is_named_by_what_it_counts(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _members(_registered_cohort(organisation), ["Alpha", "Bravo"])

    response = logged_in_client(user).get(_dashboard_url(organisation))

    document = lxml.html.fromstring(response.content.decode())
    (link,) = document.xpath("//a[.//dl[dt='Learners']]")
    assert link.get("aria-label") == "2 learners"
    assert link.get("href") == _interface_path(organisation, "learners")


@pytest.mark.django_db
def test_an_attention_rows_cohort_name_is_followed_by_a_quick_view_trigger(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    cohort = _registered_cohort(organisation, name="Night class")
    _members(cohort, ["Alpha"])
    cohort_path = _interface_path(organisation, f"cohorts/{cohort.pk}")

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (name_link,) = document.xpath(
        f"//*[@data-testid='needs-attention-card']//a[@href='{cohort_path}'][not(@aria-controls)]"
    )
    (trigger,) = name_link.xpath("following-sibling::a[@aria-controls='quick-view']")
    assert trigger.get("hx-get") == f"{cohort_path}/__quick-view"
    assert trigger.get("aria-label") == "Quick view: Night class"


@pytest.mark.django_db
def test_a_cohort_progress_rows_quick_view_trigger_sits_beside_the_name(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    """The eye used to sit at the row's far end, beside the progress bar."""
    organisation, user = educator
    cohort = _registered_cohort(organisation, name="Night class")
    _members(cohort, ["Alpha"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    card = _cohort_progress(document)
    (name_link,) = card.xpath(".//a[normalize-space()='Night class']")
    (trigger,) = card.xpath(".//a[@aria-controls='quick-view']")
    # The trigger follows the name inside the name's own block, ahead of the
    # detail line and well before the bar at the row's end.
    (holder,) = name_link.xpath("following-sibling::*[@data-row-trigger]")
    assert trigger.getparent() is holder
    (bar,) = card.cssselect("progress")
    assert not any(ancestor is holder.getparent() for ancestor in bar.iterancestors())


@pytest.mark.django_db
def test_a_cohort_progress_row_has_a_quick_view_trigger_for_its_cohort(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    cohort = _registered_cohort(organisation, name="Night class")
    _members(cohort, ["Alpha"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    card = _cohort_progress(document)
    (trigger,) = card.xpath(".//a[@aria-controls='quick-view']")
    assert trigger.get("hx-get") == (
        f"{_interface_path(organisation, f'cohorts/{cohort.pk}')}/__quick-view"
    )


@pytest.mark.django_db
def test_a_course_visible_to_the_viewer_is_a_link_to_its_page(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    course = _course_with_topic(title="Hydrology")
    cohort = CohortFactory(organisation=organisation)
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    _members(cohort, ["Alpha"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (link,) = document.xpath("//ul//dd/a")
    assert link.text_content().strip() == "Hydrology"
    assert link.get("href") == _interface_path(organisation, f"courses/{course.pk}")


@pytest.mark.django_db
def test_a_course_outside_courses_visible_to_is_plain_text(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A registration always makes its course visible, so the stand-in
    is the only way to put a course outside the set the course page checks."""
    organisation, user = educator
    cohort = CohortFactory(organisation=organisation)
    CohortCourseRegistrationFactory(
        cohort=cohort, course=_course_with_topic(title="Hydrology")
    )
    _members(cohort, ["Alpha"])
    monkeypatch.setattr(
        "freedom_ls.educator_interface.panels.dashboard.panels.courses_visible_to",
        lambda user, organisation: Course.objects.none(),
    )

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    (courses,) = document.xpath("//ul//dd")
    assert courses.text_content().strip() == "Hydrology"
    assert courses.xpath(".//a") == []


@pytest.mark.django_db
@override_settings(REPORTS_MAX_LEARNERS=2)
def test_an_over_limit_row_links_the_cohort_and_offers_its_quick_view(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    cohort = _registered_cohort(organisation, name="Big")
    _members(cohort, ["A", "B", "C"])

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    cohort_path = _interface_path(organisation, f"cohorts/{cohort.pk}")
    (link,) = document.xpath("//a[normalize-space()='Big'][not(@aria-controls)]")
    assert link.get("href") == cohort_path
    (trigger,) = document.xpath("//a[@aria-label='Quick view: Big']")
    assert trigger.get("hx-get") == f"{cohort_path}/__quick-view"


@pytest.mark.django_db
def test_a_learner_whose_only_activity_is_a_spent_failed_quiz_reads_in_progress(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _cohort, _idle, failed = cohort_with_idle_and_failed_learners(organisation)
    Form.objects.filter(title="Unit quiz").update(max_attempts=1)
    row = _flagged_row(logged_in_client(user), organisation, failed)

    (status,) = row.cssselect("[data-testid='progress-status']")
    assert status.get("data-tone") == "info"
    flags = {flag.get("data-flag"): flag for flag in row.cssselect("[data-flag]")}
    assert set(flags) == {"failed_latest_quiz", "no_attempts_left"}
    assert "Unit quiz" in flags["no_attempts_left"].text_content()


@pytest.mark.django_db
def test_a_learner_with_no_records_reads_not_started_without_a_no_activity_badge(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    _cohort, idle, _failed = cohort_with_idle_and_failed_learners(organisation)

    row = _flagged_row(logged_in_client(user), organisation, idle)

    (status,) = row.cssselect("[data-testid='progress-status']")
    assert status.get("data-tone") == "muted"
    assert row.cssselect("[data-flag]") == []


def _flagged_row(
    client: Client, organisation: Organisation, learner: Learner
) -> lxml.html.HtmlElement:
    """The Needs attention row that links to `learner`."""
    document = lxml.html.fromstring(_load_region(client, organisation).content.decode())
    links = document.xpath(f"//li//a[contains(@href, 'learners/{learner.pk}')]")
    assert links, "the learner has no Needs attention row"
    return links[0].xpath("ancestor::li[1]")[0]


@pytest.mark.django_db
def test_the_dashboard_recomputes_completion_whatever_percentage_is_stored(
    educator: tuple[Organisation, AbstractBaseUser],
    logged_in_client: Callable[[AbstractBaseUser], Client],
) -> None:
    organisation, user = educator
    course = _course_with_topic()
    course.items.create(child=TopicFactory(), order=1)
    cohort = CohortFactory(organisation=organisation)
    CohortCourseRegistrationFactory(cohort=cohort, course=course)
    (learner,) = _members(cohort, ["Alpha"])
    record = course_progress_record(course, learner.user, progress_percentage=90)
    topic_progress(
        record, course.items.get(order=0).child, complete_time=timezone.now()
    )

    response = _load_region(logged_in_client(user), organisation)

    document = lxml.html.fromstring(response.content.decode())
    bars = document.cssselect(
        "[data-testid='average-progress-tile'] progress, "
        "[data-testid='cohort-progress-card'] progress"
    )
    assert [bar.get("value") for bar in bars] == ["50", "50"]
