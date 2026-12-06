"""The shipped presence-rule demo course resolves the intended rule per placement.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.models import ContentCollectionItem, Course, CoursePart
from freedom_ls.content_engine.models.courses import live_collection_items
from freedom_ls.form_engine.enums import Disturbance
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_interface.presence import (
    PresenceRule,
    resolve_presence_rule,
)

pytestmark = pytest.mark.fls_internal

COURSE_TITLE = "Functionality Demo - presence rule"


def _rules_by_title(course: Course) -> dict[str, PresenceRule | None]:
    placements: list[ContentCollectionItem] = []
    for top in live_collection_items(course):
        placements.append(top)
        if isinstance(top.child, CoursePart):
            placements.extend(live_collection_items(top.child))
    rules: dict[str, PresenceRule | None] = {}
    for placement in placements:
        assert placement.child is not None
        rules[placement.child.title] = resolve_presence_rule(course, placement)
    return rules


@pytest.mark.django_db
def test_demo_course_gives_each_placement_its_intended_rule(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    course = Course.objects.get(title=COURSE_TITLE, site=site)

    rules = _rules_by_title(course)

    part_rule = PresenceRule(150, 60, PresenceExit.DASHBOARD)
    assert rules == {
        "Start here": PresenceRule(45, 20, PresenceExit.LOGOUT),
        "Enforced part": part_rule,
        "Inherits the part rule": part_rule,
        "Rule switched off": None,
        "Presence quiz": part_rule,
        "Disturbance quiz": part_rule,
        "No rule here": None,
    }


@pytest.mark.django_db
def test_demo_course_has_a_quiz_that_fails_a_disturbed_sitting(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    form = Form.objects.get(title="Disturbance quiz", site=site)

    assert form.disturbance == Disturbance.AUTO_FAIL


@pytest.mark.django_db
def test_disturbance_quiz_last_page_marks_yes_correct(
    site: Site,
    loaded_demo_content: Site,
    mock_site_context: object,
) -> None:
    """The last-page question marked 'No' correct, so a truthful 'Yes' was scored wrong."""
    form = Form.objects.get(title="Disturbance quiz", site=site)
    last_page = form.pages.order_by("order").last()
    assert last_page is not None
    question = last_page.questions.get()

    correct = [option.text for option in question.options.filter(correct=True)]

    assert correct == ["Yes"]
