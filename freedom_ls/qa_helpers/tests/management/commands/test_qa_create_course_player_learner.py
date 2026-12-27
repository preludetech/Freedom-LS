"""The course-player seed takes its site from the argument, else the project's pinned site."""

import djclick as click
import pytest

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.test import override_settings

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.qa_helpers.management.commands.qa_create_course_player_learner import (
    LEARNER_EMAIL,
    NO_PROGRESS_COURSE_SLUG,
    NOT_ENROLLED_COURSE_SLUG,
    RESUME_INDEX,
    WITH_PROGRESS_COURSE_SLUG,
)
from freedom_ls.site_aware_models.tests.site_context import site_context
from freedom_ls.tests.factories import SiteFactory

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture(autouse=True)
def _skip_resume_progress(monkeypatch: pytest.MonkeyPatch) -> None:
    """Course content is not under test: the seed's resume progress needs real registrations and progress rows."""
    monkeypatch.setattr(
        "freedom_ls.qa_helpers.management.commands.qa_create_course_player_learner._set_resume_progress",
        lambda *args, **kwargs: None,
    )


def _courses_on(site: Site) -> None:
    for slug in (
        NO_PROGRESS_COURSE_SLUG,
        WITH_PROGRESS_COURSE_SLUG,
        NOT_ENROLLED_COURSE_SLUG,
    ):
        course = CourseFactory(slug=slug, site=site)
        for order in range(RESUME_INDEX):
            ContentCollectionItemFactory(
                collection_object=course,
                child_object=TopicFactory(site=site),
                order=order,
                site=site,
            )


def _learner_sites() -> list[str]:
    return [
        user.site.name
        for user in User._base_manager.filter(email=LEARNER_EMAIL).select_related(
            "site"
        )
    ]


def test_forced_site_is_seeded_when_no_argument_is_given(mock_site_context) -> None:
    pinned = SiteFactory(name="Pinned")
    _courses_on(pinned)
    with site_context(pinned), override_settings(FORCE_SITE_NAME="Pinned"):
        call_command("qa_create_course_player_learner")
    assert _learner_sites() == ["Pinned"]


def test_demodev_is_seeded_when_no_site_is_forced(mock_site_context) -> None:
    demodev = SiteFactory(name="DemoDev")
    _courses_on(demodev)
    with site_context(demodev), override_settings(FORCE_SITE_NAME=None):
        call_command("qa_create_course_player_learner")
    assert _learner_sites() == ["DemoDev"]


def test_explicit_argument_wins_over_the_forced_site(mock_site_context) -> None:
    SiteFactory(name="Pinned")
    chosen = SiteFactory(name="Chosen")
    _courses_on(chosen)
    with site_context(chosen), override_settings(FORCE_SITE_NAME="Pinned"):
        call_command("qa_create_course_player_learner", "Chosen")
    assert _learner_sites() == ["Chosen"]


def test_forced_site_that_does_not_exist_is_reported(mock_site_context) -> None:
    with (
        override_settings(FORCE_SITE_NAME="Missing"),
        pytest.raises(click.ClickException, match="'Missing'"),
    ):
        call_command("qa_create_course_player_learner")
