"""Three warehouse-training courses a retire seed owns, and the retirement they share.

The courses are built from factories, not loaded from demo content, so a seed can
retire rows without touching anything a content save or another flow relies on. Every
uuid is fixed, so a seed finds its rows after the first run and never edits them: once
a question has a question version its options refuse changes.

Primary keys are unique across every site, so the courses live on one site only: a
seed run on a second site is refused, naming the site that holds them.

A seed runs outside a request, so there is no site context, and the rows it looks up
may already be retired, which the default managers hide. Every lookup here goes
through ``_base_manager`` and is scoped by pk and by the seed's site.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID, uuid5

import djclick as click

from django.contrib.sites.models import Site
from django.db import transaction

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    save_question_version,
)
from freedom_ls.qa_helpers.retirement import (
    RetirementSet,
    course_rows,
    option_rows,
    question_rows,
    retire,
    topic_rows,
)

_NAMESPACE = UUID("5d0c8a52-7b3e-4f0e-9c52-4c1b1d3a6f10")


def _id(name: str) -> UUID:
    """A fixed uuid for a row, derived from its name so it never changes between runs."""
    return uuid5(_NAMESPACE, name)


COURSE_ONE_ID = _id("course/forklift-operator-induction")
COURSE_TWO_ID = _id("course/stock-handling")
COURSE_THREE_ID = _id("course/cold-store-procedures")

# Course one topics, in order.
BEFORE_YOU_DRIVE_ID = _id("topic/before-you-drive")
LOAD_LIMITS_ID = _id("topic/load-limits")
CHARGING_THE_BATTERY_ID = _id("topic/charging-the-battery")
PARKING_UP_ID = _id("topic/parking-up")
TOPIC_TO_RETIRE_ID = CHARGING_THE_BATTERY_ID

# Course two.
RECEIVING_DELIVERIES_ID = _id("topic/receiving-deliveries")
STOCK_QUIZ_ID = _id("form/stock-handling-quiz")
DAMAGED_GOODS_QUESTION_ID = _id("question/damaged-goods")
QUESTION_TO_RETIRE_ID = DAMAGED_GOODS_QUESTION_ID
STACK_HEIGHT_QUESTION_ID = _id("question/stack-height")
HIGH_AS_RACKING_OPTION_ID = _id("option/stack-height/as-high-as-the-racking-allows")
OPTION_TO_RETIRE_ID = HIGH_AS_RACKING_OPTION_ID

# Course three topics, in order.
COLD_STORE_TOPIC_IDS = tuple(
    _id(f"topic/cold-store/{slug}")
    for slug in (
        "entering-the-cold-store",
        "protective-clothing",
        "temperature-checks",
        "stock-rotation",
        "spills-and-ice",
        "leaving-the-cold-store",
    )
)

SEED_FILE_ROOT = "warehouse_induction"


@dataclass(frozen=True)
class OptionSpec:
    text: str
    correct: bool = False
    id: UUID | None = None


@dataclass(frozen=True)
class QuestionSpec:
    id: UUID
    text: str
    options: tuple[OptionSpec, ...]


@dataclass(frozen=True)
class QuizSpec:
    id: UUID
    title: str
    slug: str
    questions: tuple[QuestionSpec, ...]


@dataclass(frozen=True)
class TopicSpec:
    id: UUID
    title: str


@dataclass(frozen=True)
class CourseSpec:
    id: UUID
    title: str
    slug: str
    description: str
    topics: tuple[TopicSpec, ...]
    quiz: QuizSpec


def _topics(*pairs: tuple[UUID, str]) -> tuple[TopicSpec, ...]:
    return tuple(TopicSpec(topic_id, title) for topic_id, title in pairs)


def _question(
    slug: str,
    text: str,
    right: str,
    *wrong: str,
    question_id: UUID | None = None,
    option_ids: dict[str, UUID] | None = None,
) -> QuestionSpec:
    ids = option_ids or {}
    return QuestionSpec(
        id=question_id or _id(f"question/{slug}"),
        text=text,
        options=(
            OptionSpec(right, True, ids.get(right)),
            *(OptionSpec(text_, False, ids.get(text_)) for text_ in wrong),
        ),
    )


COURSE_ONE = CourseSpec(
    id=COURSE_ONE_ID,
    title="Forklift Operator Induction",
    slug="forklift-operator-induction",
    description="What every new driver checks before the forks leave the ground.",
    topics=_topics(
        (BEFORE_YOU_DRIVE_ID, "Before You Drive"),
        (LOAD_LIMITS_ID, "Load Limits"),
        (CHARGING_THE_BATTERY_ID, "Charging the Battery"),
        (PARKING_UP_ID, "Parking Up"),
    ),
    quiz=QuizSpec(
        id=_id("form/forklift-safety-check"),
        title="Forklift Safety Check",
        slug="forklift-safety-check",
        questions=(
            _question(
                "forklift-pre-start",
                "What do you check first at the start of a shift?",
                "The pre-start checklist",
                "The radio",
                "The fuel receipt",
            ),
            _question(
                "forklift-load-plate",
                "Where is the rated capacity of a forklift shown?",
                "On the load plate",
                "On the seat",
            ),
        ),
    ),
)

COURSE_TWO = CourseSpec(
    id=COURSE_TWO_ID,
    title="Stock Handling",
    slug="stock-handling",
    description="Receiving, storing and signing for stock in the main warehouse.",
    topics=_topics((RECEIVING_DELIVERIES_ID, "Receiving Deliveries")),
    quiz=QuizSpec(
        id=STOCK_QUIZ_ID,
        title="Stock Handling Quiz",
        slug="stock-handling-quiz",
        questions=(
            _question(
                "damaged-goods",
                "Where do damaged goods go?",
                "The quarantine bay",
                "Back on the shelf",
                "The dispatch dock",
                question_id=DAMAGED_GOODS_QUESTION_ID,
            ),
            _question(
                "stack-height",
                "How many pallets high may you stack in aisle C?",
                "Three",
                "Five",
                "As high as the racking allows",
                question_id=STACK_HEIGHT_QUESTION_ID,
                option_ids={"As high as the racking allows": HIGH_AS_RACKING_OPTION_ID},
            ),
            _question(
                "delivery-signature",
                "Who signs for a delivery?",
                "The receiving clerk",
                "The driver",
            ),
        ),
    ),
)

COURSE_THREE = CourseSpec(
    id=COURSE_THREE_ID,
    title="Cold Store Procedures",
    slug="cold-store-procedures",
    description="Working safely and keeping stock in condition below freezing.",
    topics=_topics(
        *zip(
            COLD_STORE_TOPIC_IDS,
            (
                "Entering the Cold Store",
                "Protective Clothing",
                "Temperature Checks",
                "Stock Rotation",
                "Spills and Ice",
                "Leaving the Cold Store",
            ),
            strict=True,
        )
    ),
    quiz=QuizSpec(
        id=_id("form/cold-store-sign-off"),
        title="Cold Store Sign-off",
        slug="cold-store-sign-off",
        questions=(
            _question(
                "cold-store-door",
                "What do you do before you let the cold store door close behind you?",
                "Check the inside release works",
                "Prop it open with a pallet",
            ),
        ),
    ),
)


@dataclass(frozen=True)
class SeedOwnedContent:
    course_one: Course
    course_two: Course
    course_three: Course

    @property
    def courses(self) -> tuple[Course, Course, Course]:
        return (self.course_one, self.course_two, self.course_three)


def _path(*parts: str) -> str:
    return "/".join([SEED_FILE_ROOT, *parts])


def _build_course(spec: CourseSpec, site: Site) -> None:
    course = CourseFactory(
        id=spec.id,
        title=spec.title,
        slug=spec.slug,
        description=spec.description,
        file_path=_path(spec.slug, "course.md"),
        site=site,
    )
    order = 0
    for topic_spec in spec.topics:
        topic_slug = f"{spec.slug}-{topic_spec.title.lower().replace(' ', '-')}"
        topic = TopicFactory(
            id=topic_spec.id,
            title=topic_spec.title,
            slug=topic_slug,
            content=f"{topic_spec.title}: what you need to know on the warehouse floor.",
            file_path=_path(spec.slug, f"{topic_slug}.md"),
            site=site,
        )
        ContentCollectionItemFactory(
            collection_object=course, child_object=topic, order=order, site=site
        )
        order += 1
    quiz_spec = spec.quiz
    form = cast(
        Form,
        FormFactory(
            id=quiz_spec.id,
            title=quiz_spec.title,
            slug=quiz_spec.slug,
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=50,
            quiz_show_incorrect=True,
            file_path=_path(spec.slug, quiz_spec.slug, "form.md"),
            site=site,
        ),
    )
    page = FormPageFactory(
        form=form,
        title=quiz_spec.title,
        slug=f"{quiz_spec.slug}-page-1",
        order=1,
        file_path=_path(spec.slug, quiz_spec.slug, "page-1.md"),
        site=site,
    )
    for question_order, question_spec in enumerate(quiz_spec.questions, start=1):
        question = cast(
            FormQuestion,
            FormQuestionFactory(
                id=question_spec.id,
                form_page=page,
                question=question_spec.text,
                type="multiple_choice",
                order=question_order,
                file_path=_path(
                    spec.slug, quiz_spec.slug, f"question-{question_order}.md"
                ),
                site=site,
            ),
        )
        options = [
            cast(
                QuestionOption,
                QuestionOptionFactory(
                    id=option_spec.id or _id(f"option/{question_spec.id}/{index}"),
                    question=question,
                    text=option_spec.text,
                    value=str(index + 1),
                    order=index,
                    correct=option_spec.correct,
                    site=site,
                ),
            )
            for index, option_spec in enumerate(question_spec.options)
        ]
        save_question_version(question, options, source_commit="")
    ContentCollectionItemFactory(
        collection_object=course, child_object=form, order=order, site=site
    )


def _build(site: Site) -> None:
    with transaction.atomic():
        for spec in (COURSE_ONE, COURSE_TWO, COURSE_THREE):
            _build_course(spec, site)


def build_seed_owned_content(site: Site) -> SeedOwnedContent:
    """The three courses, built on first run and found by uuid after that.

    Built in one transaction, so a course either exists whole or not at all. Once a
    question has a question version its options refuse changes, so a later run never
    edits anything: it only looks the rows up.
    """
    existing = (
        Course._base_manager.select_related("site").filter(pk=COURSE_ONE_ID).first()
    )
    if existing is None:
        _build(site)
    elif existing.site_id != site.pk:
        raise click.ClickException(
            f"The warehouse-training courses already belong to the site "
            f"'{existing.site.name}'. Run this seed with --site-name "
            f"'{existing.site.name}'."
        )
    return SeedOwnedContent(
        course_one=Course._base_manager.get(pk=COURSE_ONE_ID, site=site),
        course_two=Course._base_manager.get(pk=COURSE_TWO_ID, site=site),
        course_three=Course._base_manager.get(pk=COURSE_THREE_ID, site=site),
    )


def apply_shared_retirement(content: SeedOwnedContent) -> datetime:
    """Retire course three whole, one topic of course one, one question of course two
    with its options, and one wrong option of another course-two question that stays
    live. Rows already retired keep their stamp, so every seed converges on one state."""
    site_id = content.course_one.site_id
    sets: list[RetirementSet] = [
        course_rows(content.course_three),
        topic_rows(
            content.course_one,
            Topic._base_manager.get(pk=TOPIC_TO_RETIRE_ID, site_id=site_id),
        ),
        question_rows(
            content.course_two,
            FormQuestion._base_manager.get(pk=QUESTION_TO_RETIRE_ID, site_id=site_id),
        ),
        option_rows(
            content.course_two,
            QuestionOption._base_manager.get(pk=OPTION_TO_RETIRE_ID, site_id=site_id),
        ),
    ]
    return retire(sets)
