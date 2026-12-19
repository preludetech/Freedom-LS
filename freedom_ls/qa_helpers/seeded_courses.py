"""Courses a flow starts on, built into Your Brand without any ``demo_content/`` file.

Each ``ensure_<name>_course(site)`` finds every record by slug, so a second run makes no
copies, and sets again the settings it owns, so a hand edit does not outlive a re-run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time
from typing import cast

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site

from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    QuestionType,
)
from freedom_ls.qa_helpers.question_versions import save_missing_question_versions
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation


@dataclass(frozen=True)
class OptionSpec:
    text: str
    correct: bool | None


@dataclass(frozen=True)
class QuestionSpec:
    text: str
    options: Sequence[OptionSpec]
    explanation: str = ""
    type: str = QuestionType.MULTIPLE_CHOICE


@dataclass(frozen=True)
class Due:
    """When a placement falls due: days after registration, optionally at a time of day."""

    days_after_registration: int
    time: time | None = None


def _ensure_course(site: Site, title: str, slug: str, **fields: object) -> Course:
    """The course in Your Brand with ``slug``, its title and ``fields`` set again."""
    course = Course._base_manager.filter(site=site, slug=slug).first()
    if course is None:
        course = cast(Course, CourseFactory(site=site, title=title, slug=slug))
    course.title = title
    for name, value in fields.items():
        setattr(course, name, value)
    course.save()
    course.organisations.set([ensure_your_brand_organisation(site)])
    return course


def _ensure_part(site: Site, slug: str, title: str) -> CoursePart:
    part = CoursePart._base_manager.filter(site=site, slug=slug).first()
    if part is None:
        return cast(CoursePart, CoursePartFactory(site=site, slug=slug, title=title))
    part.title = title
    part.save(update_fields=["title"])
    return part


def _ensure_topic(site: Site, slug: str, title: str, content: str) -> Topic:
    topic = Topic._base_manager.filter(site=site, slug=slug).first()
    if topic is None:
        return cast(
            Topic, TopicFactory(site=site, slug=slug, title=title, content=content)
        )
    topic.title = title
    topic.content = content
    topic.save(update_fields=["title", "content"])
    return topic


def _place(
    site: Site,
    collection: Course | CoursePart,
    child: Topic | CoursePart | Form,
    order: int,
    due: Due | None = None,
) -> ContentCollectionItem:
    """One placement of ``child`` in ``collection``, with the due settings given."""
    item = ContentCollectionItem._base_manager.filter(
        site=site,
        collection_type=ContentType.objects.get_for_model(collection),
        collection_id=collection.pk,
        child_type=ContentType.objects.get_for_model(child),
        child_id=child.pk,
    ).first()
    if item is None:
        item = cast(
            ContentCollectionItem,
            ContentCollectionItemFactory(
                site=site, collection_object=collection, child_object=child
            ),
        )
    item.order = order
    item.due_date = None
    item.due_time = due.time if due else None
    item.due_days_after_registration = due.days_after_registration if due else None
    item.no_due_date = False
    item.save()
    return item


def _ensure_form(
    site: Site, slug: str, title: str, strategy: str, **fields: object
) -> Form:
    """The form with ``slug``, its title, strategy and ``fields`` set again."""
    form = Form._base_manager.filter(site=site, slug=slug).first()
    if form is None:
        form = cast(Form, FormFactory(site=site, slug=slug, title=title))
    form.title = title
    form.strategy = strategy
    for name, value in fields.items():
        setattr(form, name, value)
    form.save()
    return form


def _ensure_page(site: Site, form: Form, order: int, title: str) -> FormPage:
    slug = f"{form.slug}-page-{order + 1}"
    page = FormPage._base_manager.filter(site=site, form=form, slug=slug).first()
    if page is None:
        return cast(
            FormPage,
            FormPageFactory(site=site, form=form, slug=slug, title=title, order=order),
        )
    page.title = title
    page.order = order
    page.save(update_fields=["title", "order"])
    return page


def _ensure_question(
    site: Site, page: FormPage, order: int, spec: QuestionSpec
) -> FormQuestion:
    question = FormQuestion._base_manager.filter(
        site=site, form_page=page, order=order
    ).first()
    if question is None:
        question = cast(
            FormQuestion,
            FormQuestionFactory(site=site, form_page=page, order=order),
        )
    question.question = spec.text
    question.type = spec.type
    question.required = True
    question.explanation = spec.explanation
    question.save()
    for option_order, option_spec in enumerate(spec.options):
        _ensure_option(site, question, option_order, option_spec)
    return question


def _ensure_option(
    site: Site, question: FormQuestion, order: int, spec: OptionSpec
) -> QuestionOption:
    option = QuestionOption._base_manager.filter(
        site=site, question=question, order=order
    ).first()
    if option is None:
        option = cast(
            QuestionOption,
            QuestionOptionFactory(site=site, question=question, order=order),
        )
    option.text = spec.text
    option.value = str(order + 1)
    option.correct = spec.correct
    option.save()
    return option


def _ensure_questions(
    site: Site, form: Form, pages: Sequence[tuple[str, Sequence[QuestionSpec]]]
) -> None:
    """The form's pages and questions, then a saved version of each question."""
    for page_order, (page_title, questions) in enumerate(pages):
        page = _ensure_page(site, form, page_order, page_title)
        for question_order, spec in enumerate(questions):
            _ensure_question(site, page, question_order, spec)
    save_missing_question_versions(form)


WAREHOUSE_INDUCTION_TITLE = "Warehouse Induction"
WAREHOUSE_INDUCTION_SLUG = "warehouse-induction"

_WELCOME = """\
Welcome to the warehouse. This course covers what you need to know before your first
shift: where things are, who to ask and how the work is organised.

Take your time. You can leave and pick the course up again where you stopped.
"""

_WHAT_TO_EXPECT = """\
Your first week is a mix of short training sessions and shadowing a team member.

- Day one: site tour, safety briefing and collecting your protective equipment.
- Days two to four: shadowing on goods in, picking and packing.
- Day five: a catch-up with your team leader about how it went.
"""

_KEY_IDEAS = """\
Three ideas run through everything we do in the warehouse.

1. **Safety first.** If a task is not safe, stop and tell your team leader.
2. **Accuracy.** A wrong item sent out costs more than a slow pick.
3. **Tidy as you go.** Clear aisles and labelled locations keep everyone quick.
"""

_GOING_DEEPER = """\
Stock moves through four stages: received, put away, picked and dispatched. Each stage
has a scan point, and every scan updates the stock system.

If a scan fails, do not move the item. Tell your team leader so the record can be
corrected before the next shift relies on it.
"""

_SUMMARY = """\
You have covered what to expect in your first week, the three ideas behind our work and
how stock moves through the building.

Your team leader will go through anything you are unsure of at the end of your first
week.
"""

_KNOWLEDGE_CHECK_PAGE = (
    "Knowledge Check",
    (
        QuestionSpec(
            "What should you do if a task does not feel safe?",
            (
                OptionSpec("Finish it quickly and report it later", False),
                OptionSpec("Stop and tell your team leader", True),
                OptionSpec("Ask a colleague to do it instead", False),
            ),
            "Stopping and telling your team leader keeps you and others safe and lets "
            "the problem be fixed.",
        ),
        QuestionSpec(
            "What should you do when a scan fails?",
            (
                OptionSpec("Move the item and scan it later", False),
                OptionSpec("Leave the item and tell your team leader", True),
                OptionSpec("Write the location on a note", False),
            ),
            "The item must stay put so the stock record can be corrected before anyone "
            "relies on it.",
        ),
        QuestionSpec(
            "Which of these is the last stage stock moves through?",
            (
                OptionSpec("Received", False),
                OptionSpec("Picked", False),
                OptionSpec("Dispatched", True),
            ),
            "Stock is received, put away, picked and finally dispatched.",
        ),
    ),
)

_FEEDBACK_PAGE = (
    "Your feedback",
    (
        QuestionSpec(
            "How clear was this induction?",
            (
                OptionSpec("Very clear", None),
                OptionSpec("Mostly clear", None),
                OptionSpec("Not clear", None),
            ),
        ),
        QuestionSpec(
            "What would you add to this course?",
            (),
            type=QuestionType.LONG_TEXT,
        ),
    ),
)


def ensure_warehouse_induction_course(site: Site) -> Course:
    """A course of three course parts: topics, a quiz and a survey, most with due settings."""
    slug = WAREHOUSE_INDUCTION_SLUG
    course = _ensure_course(
        site,
        WAREHOUSE_INDUCTION_TITLE,
        slug,
        description="What a new warehouse team member needs to know before a first shift.",
        time_limit_days=90,
    )

    getting_started = _ensure_part(site, f"{slug}-getting-started", "Getting Started")
    core_concepts = _ensure_part(site, f"{slug}-core-concepts", "Core Concepts")
    wrapping_up = _ensure_part(site, f"{slug}-wrapping-up", "Wrapping Up")

    quiz = _ensure_form(
        site,
        f"{slug}-knowledge-check",
        "Knowledge Check",
        FormStrategy.QUIZ,
        quiz_pass_percentage=80,
        quiz_show_incorrect=True,
    )
    _ensure_questions(site, quiz, [_KNOWLEDGE_CHECK_PAGE])
    survey = _ensure_form(
        site,
        f"{slug}-course-feedback",
        "Course Feedback",
        FormStrategy.UNSCORED,
        quiz_pass_percentage=None,
        quiz_show_incorrect=None,
    )
    _ensure_questions(site, survey, [_FEEDBACK_PAGE])

    def topic(key: str, title: str, content: str) -> Topic:
        return _ensure_topic(site, f"{slug}-{key}", title, content)

    for order, part in enumerate((getting_started, core_concepts, wrapping_up)):
        _place(site, course, part, order)
    placements: list[tuple[CoursePart, list[tuple[Topic | Form, Due | None]]]] = [
        (
            getting_started,
            [
                (topic("welcome", "Welcome", _WELCOME), Due(3)),
                (topic("what-to-expect", "What to Expect", _WHAT_TO_EXPECT), Due(7)),
            ],
        ),
        (
            core_concepts,
            [
                (topic("key-ideas", "Key Ideas", _KEY_IDEAS), Due(14, time(17, 0))),
                (topic("going-deeper", "Going Deeper", _GOING_DEEPER), None),
                (quiz, Due(21)),
            ],
        ),
        (
            wrapping_up,
            [(topic("summary", "Summary", _SUMMARY), None), (survey, Due(30))],
        ),
    ]
    for part, children in placements:
        for order, (child, due) in enumerate(children):
            _place(site, part, child, order, due)
    return cast(Course, Course._base_manager.get(pk=course.pk))
