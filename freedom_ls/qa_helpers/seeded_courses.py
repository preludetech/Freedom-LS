"""Courses a flow starts on, built into Your Brand without any ``demo_content/`` file.

Each ``ensure_<name>_course(site)`` finds every record by slug, so a second run makes no
copies, and sets again the settings it owns, so a hand edit does not outlive a re-run.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time, timedelta
from pathlib import Path
from typing import cast

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.management.commands.content_save import (
    estimated_learning_seconds,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    CourseReferencePart,
    DifficultyLevel,
    File,
    Topic,
)
from freedom_ls.form_engine.enums import Disturbance
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    QuestionType,
    save_question_version,
)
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
    group: str = ""
    required: bool = True


@dataclass(frozen=True)
class PassageSpec:
    """Text a learner reads before the questions that share its ``group``."""

    text: str
    group: str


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
    course.organisations.add(ensure_your_brand_organisation(site))
    return course


def ensure_course_with_topic(
    site: Site,
    *,
    title: str,
    slug: str,
    access_config: dict[str, str],
    **fields: object,
) -> Course:
    """The course with ``slug`` on ``site``, its title, access config and ``fields`` set
    again, holding at least one viewable topic."""
    course = Course._base_manager.filter(site=site, slug=slug).first()
    if course is None:
        course = cast(Course, CourseFactory(site=site, title=title, slug=slug))
    course.title = title
    course.access_config = access_config
    for name, value in fields.items():
        setattr(course, name, value)
    course.save()
    if not course.viewable_items():
        topic = cast(
            Topic,
            TopicFactory(
                site=site,
                title=f"Introduction to {title}",
                content=f"# Welcome\n\nThis topic introduces {title}.",
            ),
        )
        ContentCollectionItemFactory(
            site=site, collection_object=course, child_object=topic
        )
    return course


def _ensure_part(site: Site, slug: str, title: str, **fields: object) -> CoursePart:
    """The part with ``slug``, its title and ``fields`` set again."""
    part = CoursePart._base_manager.filter(site=site, slug=slug).first()
    if part is None:
        part = cast(CoursePart, CoursePartFactory(site=site, slug=slug, title=title))
    part.title = title
    for name, value in fields.items():
        setattr(part, name, value)
    part.save(update_fields=["title", *fields])
    return part


def _ensure_topic(
    site: Site,
    slug: str,
    title: str,
    content: str,
    file_path: str = "",
    **fields: object,
) -> Topic:
    """The topic with ``slug`` and ``fields`` set again; ``file_path`` is what its
    picture paths resolve against."""
    topic = Topic._base_manager.filter(site=site, slug=slug).first()
    if topic is None:
        topic = cast(
            Topic, TopicFactory(site=site, slug=slug, title=title, content=content)
        )
    topic.title = title
    topic.content = content
    if file_path:
        topic.file_path = file_path
    for name, value in fields.items():
        setattr(topic, name, value)
    topic.save(update_fields=["title", "content", "file_path", *fields])
    return topic


def ensure_picture_file(site: Site, path: str, data: bytes) -> File:
    """The PNG ``File`` row at content-root ``path`` holding ``data``, made once."""
    picture = File._base_manager.filter(site=site, file_path=path).first()
    if picture is not None:
        return picture
    name = Path(path).name
    return cast(
        File,
        FileFactory(
            file_path=path,
            original_filename=name,
            mime_type="image/png",
            file_type=File.FileType.IMAGE,
            file__data=data,
            file__filename=name,
            site=site,
        ),
    )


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
    question.required = spec.required
    question.explanation = spec.explanation
    question.group = spec.group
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


def _save_question_versions(form: Form) -> None:
    """A new saved version of each of the form's questions that differs from its
    latest one, so an attempt's Paper reads the wording the seed set."""
    questions = FormQuestion.objects.filter(form_page__form=form).prefetch_related(
        "options"
    )
    for question in questions:
        save_question_version(question, list(question.options.all()), "")


def _ensure_questions(
    site: Site, form: Form, pages: Sequence[tuple[str, Sequence[QuestionSpec]]]
) -> None:
    """The form's pages and questions, then a saved version of each question."""
    for page_order, (page_title, questions) in enumerate(pages):
        page = _ensure_page(site, form, page_order, page_title)
        for question_order, spec in enumerate(questions):
            _ensure_question(site, page, question_order, spec)
    _save_question_versions(form)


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


RECEIVING_GOODS_TITLE = "Receiving Goods"
RECEIVING_GOODS_SLUG = "receiving-goods"
_RECEIVING_GOODS_PICTURES = Path(__file__).parent / "fixtures" / "seeded_courses"
_RECEIVING_GOODS_FILES = f"{RECEIVING_GOODS_SLUG}-files"

_CHECKING_A_DELIVERY = """\
Every delivery is checked before it goes into stock. Compare what is on the pallet with
the delivery note, and count the cartons yourself rather than trusting the total.

1. Match the supplier and the order number to the delivery note.
2. Count the cartons and compare the number with the "Received" column.
3. Look over each carton before you accept it.
"""

_RECORDING_DAMAGED_STOCK = f"""\
Write down damage before the driver leaves, not afterwards. The delivery note is the
record, so every mark on it needs a matching note.

<c-picture src="../{_RECEIVING_GOODS_FILES}/delivery-note.png" alt="A delivery note with the supplier, delivery date, carrier and a table of ordered and received quantities" title="A completed delivery note" description="Note any shortfall in the Received column and sign only once the count is right."></c-picture>

A damaged carton is recorded where the damage shows, so a supplier can see what you saw.

<c-picture src="../{_RECEIVING_GOODS_FILES}/damaged-carton.png" alt="A carton with a crushed corner, a torn side panel, a water stain on the base and split tape" title="Marks to record on a damaged carton" description="Photograph each mark and write it on the delivery note."></c-picture>

This short video walks through a delivery schedule, so you can see when each delivery is due.

<c-youtube video_id="IjfSA3kMQP0" video_title="Working through a delivery schedule">
</c-youtube>
"""

_SIGNING_FOR_A_DELIVERY = """\
Sign for a delivery only when the count is right and the damage is written down.
Signing means you agree the goods arrived as the note describes.

Give the driver their copy, keep yours with the goods-in paperwork and tell your team
leader about anything you refused or recorded as damaged.
"""

_DELIVERY_FEEDBACK_PAGE = (
    "Your feedback",
    (
        QuestionSpec(
            "How confident are you about checking a delivery?",
            (
                OptionSpec("Very confident", None),
                OptionSpec("Fairly confident", None),
                OptionSpec("Not confident yet", None),
            ),
        ),
        QuestionSpec(
            "What would help you record damaged stock?",
            (),
            type=QuestionType.LONG_TEXT,
        ),
    ),
)


def ensure_receiving_goods_course(site: Site) -> Course:
    """A course of topics and a survey that ends with a topic; one topic holds pictures and a video."""
    slug = RECEIVING_GOODS_SLUG
    course = _ensure_course(
        site,
        RECEIVING_GOODS_TITLE,
        slug,
        description="How to check a delivery, record damaged stock and sign for goods.",
    )
    for name in ("delivery-note.png", "damaged-carton.png"):
        ensure_picture_file(
            site,
            f"{_RECEIVING_GOODS_FILES}/{name}",
            (_RECEIVING_GOODS_PICTURES / name).read_bytes(),
        )
    survey = _ensure_form(
        site,
        f"{slug}-delivery-feedback",
        "Delivery Feedback",
        FormStrategy.UNSCORED,
        quiz_pass_percentage=None,
        quiz_show_incorrect=None,
    )
    _ensure_questions(site, survey, [_DELIVERY_FEEDBACK_PAGE])

    def topic(key: str, title: str, content: str) -> Topic:
        return _ensure_topic(site, f"{slug}-{key}", title, content, f"{slug}/{key}.md")

    children: list[Topic | Form] = [
        topic("checking-a-delivery", "Checking a delivery", _CHECKING_A_DELIVERY),
        topic(
            "recording-damaged-stock",
            "Recording damaged stock",
            _RECORDING_DAMAGED_STOCK,
        ),
        survey,
        topic(
            "signing-for-a-delivery", "Signing for a delivery", _SIGNING_FOR_A_DELIVERY
        ),
    ]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


DELIVERY_SCHEDULES_TITLE = "Reading Delivery Schedules"
DELIVERY_SCHEDULES_SLUG = "delivery-schedules"

_DELIVERY_WINDOWS = """\
Each supplier delivers inside an agreed window, and the delivery schedule lists every
window for the week. A window is a start time, an end time and a dock door.

A lorry that arrives early waits in the yard. A lorry that arrives late is booked into
the next free window, so tell your team leader as soon as you know.
"""

_READING_A_SCHEDULE_LINE = """\
A schedule line holds five things: the supplier, the order number, the dock door, the
window and the number of pallets expected.

Use the pallet count to plan your space. Ten pallets need ten floor locations cleared
before the lorry backs on to the door.
"""

_SCHEDULE_CHECK_PAGES = (
    (
        "Windows and doors",
        (
            QuestionSpec(
                "What happens to a lorry that arrives before its window?",
                (
                    OptionSpec("It waits in the yard", True),
                    OptionSpec("It is unloaded at any free door", False),
                    OptionSpec("It is sent away", False),
                ),
                "Early lorries wait in the yard so the dock doors stay free for the "
                "deliveries booked into them.",
            ),
            QuestionSpec(
                "What happens to a lorry that misses its window?",
                (
                    OptionSpec("It is unloaded straight away", False),
                    OptionSpec("It is booked into the next free window", True),
                    OptionSpec("It loses its order", False),
                ),
                "A late lorry is rebooked into the next free window.",
            ),
            QuestionSpec(
                "Who do you tell when a delivery is running late?",
                (
                    OptionSpec("The driver", False),
                    OptionSpec("The supplier", False),
                    OptionSpec("Your team leader", True),
                ),
                "Your team leader can move the dock plan before the gap is wasted.",
            ),
        ),
    ),
    (
        "Schedule lines",
        (
            QuestionSpec(
                "Which of these is not on a schedule line?",
                (
                    OptionSpec("The dock door", False),
                    OptionSpec("The driver's name", True),
                    OptionSpec("The number of pallets expected", False),
                ),
                "A schedule line shows the supplier, order number, dock door, window and "
                "pallet count, not the driver.",
            ),
            QuestionSpec(
                "What do you use the pallet count for?",
                (
                    OptionSpec("To plan the floor space", True),
                    OptionSpec("To check the driver's hours", False),
                    OptionSpec("To price the order", False),
                ),
                "The count tells you how many floor locations to clear before the "
                "lorry arrives.",
            ),
            QuestionSpec(
                "Ten pallets are expected. How many floor locations do you clear?",
                (
                    OptionSpec("Five", False),
                    OptionSpec("Ten", True),
                    OptionSpec("Twenty", False),
                ),
                "Each pallet needs its own floor location.",
            ),
        ),
    ),
)

_FINAL_ASSESSMENT_PAGE = (
    "Final Assessment",
    (
        QuestionSpec(
            "A schedule line gives a window of 10:00 to 11:00 at door 4. Where does the "
            "lorry unload?",
            (
                OptionSpec("Door 4, between 10:00 and 11:00", True),
                OptionSpec("Any door after 11:00", False),
                OptionSpec("Door 1, at any time", False),
            ),
            "The window and the dock door both come from the schedule line.",
        ),
        QuestionSpec(
            "Twelve pallets are expected and eight floor locations are free. What do you do?",
            (
                OptionSpec("Start unloading and find space later", False),
                OptionSpec("Clear four more locations first", True),
                OptionSpec("Turn the lorry away", False),
            ),
            "Space for every pallet is cleared before the lorry backs on to the door.",
        ),
    ),
)


def ensure_delivery_schedules_course(site: Site) -> Course:
    """A course of a topic, a quiz, a topic and a quiz.

    The first quiz shows incorrect answers and the second hides them.
    """
    slug = DELIVERY_SCHEDULES_SLUG
    course = _ensure_course(
        site,
        DELIVERY_SCHEDULES_TITLE,
        slug,
        description="How to read a delivery schedule and plan for what it lists.",
    )
    check = _ensure_form(
        site,
        f"{slug}-schedule-check",
        "Schedule Check",
        FormStrategy.QUIZ,
        quiz_pass_percentage=80,
        quiz_show_incorrect=True,
        max_attempts=3,
        retry_wait_minutes=[1, 2],
    )
    _ensure_questions(site, check, _SCHEDULE_CHECK_PAGES)
    final = _ensure_form(
        site,
        f"{slug}-final-assessment",
        "Final Assessment",
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=False,
        max_attempts=0,
        retry_wait_minutes=[],
    )
    _ensure_questions(site, final, [_FINAL_ASSESSMENT_PAGE])

    def topic(key: str, title: str, content: str) -> Topic:
        return _ensure_topic(site, f"{slug}-{key}", title, content)

    children: list[Topic | Form] = [
        topic("delivery-windows", "Delivery Windows", _DELIVERY_WINDOWS),
        check,
        topic(
            "reading-a-schedule-line",
            "Reading a Schedule Line",
            _READING_A_SCHEDULE_LINE,
        ),
        final,
    ]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


SAFETY_PROGRAMME_TITLE = "Safety Programme"
SAFETY_PROGRAMME_SLUG = "safety-programme"

_SAFETY_APPLICATION_PAGE = (
    "About you",
    (
        QuestionSpec("What is your full name?", (), type=QuestionType.SHORT_TEXT),
        QuestionSpec(
            "Why do you want to join the safety programme?",
            (),
            type=QuestionType.LONG_TEXT,
        ),
    ),
)


def ensure_safety_programme_application_course(site: Site) -> Course:
    """An application-gated course whose application form asks two questions."""
    slug = SAFETY_PROGRAMME_SLUG
    application = _ensure_form(
        site,
        f"{slug}-application",
        "Safety Programme Application",
        FormStrategy.UNSCORED,
        quiz_pass_percentage=None,
        quiz_show_incorrect=None,
    )
    _ensure_questions(site, application, [_SAFETY_APPLICATION_PAGE])
    course = ensure_course_with_topic(
        site,
        title=SAFETY_PROGRAMME_TITLE,
        slug=slug,
        access_config={"access_type": "application_gated"},
        description="A programme for people who want to take on a safety role.",
        application_form=application,
    )
    course.organisations.add(ensure_your_brand_organisation(site))
    return cast(Course, Course._base_manager.get(pk=course.pk))


FORKLIFT_REFRESHER_TITLE = "Forklift Operator Refresher"
FORKLIFT_REFRESHER_SLUG = "forklift-operator-refresher"

_PRE_OPERATION_CHECKS = """\
## Before you start the truck

Walk around the truck and look before you climb on. A fault found now costs a few
minutes; a fault found with a load on the forks can cost a lot more.

- Check the tyres for cuts and low pressure.
- Look under the truck for oil or hydraulic leaks.
- Test the horn, lights and seat belt.

> If any check fails, tag the truck out of service and tell your team leader.
"""

_LOAD_HANDLING = """\
## Picking up and carrying a load

Approach the pallet square on, with the forks level and spread to fit it.

1. Lift the load just clear of the floor.
2. Tilt the mast back slightly.
3. Travel with the load low, no more than 15 cm off the ground.

| Situation | What to do |
| --- | --- |
| Going down a ramp | Drive with the load uphill |
| Turning a corner | Slow down and sound the horn |
| Vision blocked by the load | Travel in reverse |

Never carry a passenger and never lift anyone on the forks.
"""

_LOAD_CAPACITY_CHARTS = """\
## Reading a load capacity chart

The plate on the truck gives the rated capacity at a stated load centre. Lifting a load
whose centre is further out reduces what the truck can safely carry.

| Load centre | Rated capacity |
| --- | --- |
| 500 mm | 2,500 kg |
| 600 mm | 2,150 kg |
| 700 mm | 1,850 kg |

> When in doubt, treat the load as heavier and ask your team leader before lifting.
"""

_PRE_USE_CHECKLIST = """\
Complete this list at the start of every shift and sign the log.

- Tyres and wheel nuts
- Forks, mast and chains
- Horn, lights and beacon
- Brakes and parking brake
- Seat belt and seat
- Fluid levels and battery charge

Report any fault in the truck log before you move the truck.
"""


def _ensure_reference_part(
    site: Site, course: Course, order: int, slug: str, title: str, content: str
) -> None:
    """A part the course offers as reference material, holding one topic."""
    part = _ensure_part(site, slug, title)
    _place(site, part, _ensure_topic(site, f"{slug}-topic", title, content), 0)
    reference = CourseReferencePart._base_manager.filter(
        course=course, course_part=part
    ).first()
    if reference is None:
        CourseReferencePartFactory(
            site=site, course=course, course_part=part, order=order
        )
    elif reference.order != order:
        reference.order = order
        reference.save(update_fields=["order"])


def ensure_forklift_refresher_course(site: Site) -> Course:
    """A course with every details-page field set, one course part and two reference parts."""
    slug = FORKLIFT_REFRESHER_SLUG
    course = _ensure_course(
        site,
        FORKLIFT_REFRESHER_TITLE,
        slug,
        subtitle="Safe operation, load handling and daily checks",
        description=(
            "A refresher for operators who already hold a licence and want to "
            "revisit the checks and habits that keep a warehouse floor safe."
        ),
        difficulty=DifficultyLevel.INTERMEDIATE,
        estimated_duration=timedelta(minutes=45),
        icon="notes",
        learning_outcomes=[
            "Carry out the daily pre-use checks on a forklift",
            "Pick up, carry and set down a load safely",
            "Read a load capacity chart before lifting",
        ],
    )
    operating_safely = _ensure_part(
        site, f"{slug}-operating-safely", "Operating Safely"
    )
    _place(site, course, operating_safely, 0)
    _place(
        site,
        operating_safely,
        _ensure_topic(
            site,
            f"{slug}-pre-operation-checks",
            "Pre-operation Checks",
            _PRE_OPERATION_CHECKS,
        ),
        0,
    )
    _place(
        site,
        operating_safely,
        _ensure_topic(site, f"{slug}-load-handling", "Load Handling", _LOAD_HANDLING),
        1,
    )
    _ensure_reference_part(
        site,
        course,
        0,
        f"{slug}-load-capacity-charts",
        "Load Capacity Charts",
        _LOAD_CAPACITY_CHARTS,
    )
    _ensure_reference_part(
        site,
        course,
        1,
        f"{slug}-pre-use-checklist",
        "Pre-use Checklist",
        _PRE_USE_CHECKLIST,
    )
    return cast(Course, Course._base_manager.get(pk=course.pk))


SAFE_LIFTING_TITLE = "Safe Lifting at Work"
SAFE_LIFTING_SLUG = "safe-lifting-at-work"
SAFE_LIFTING_EXPLICIT_SLUG = f"{SAFE_LIFTING_SLUG}-assessing-a-load"
SAFE_LIFTING_ESTIMATED_SLUG = f"{SAFE_LIFTING_SLUG}-the-lifting-technique"
SAFE_LIFTING_FIRST_SLUG = f"{SAFE_LIFTING_SLUG}-lifting-as-a-team"
SAFE_LIFTING_LAST_SLUG = f"{SAFE_LIFTING_SLUG}-setting-a-load-down"
SAFE_LIFTING_READ_SLUG = f"{SAFE_LIFTING_SLUG}-reporting-an-injury"
SAFE_LIFTING_TOTAL_PART_SLUG = f"{SAFE_LIFTING_SLUG}-lifting-and-carrying"
SAFE_LIFTING_QUIZ_PART_SLUG = f"{SAFE_LIFTING_SLUG}-reporting-and-review"
SAFE_LIFTING_QUIZ_SLUG = f"{SAFE_LIFTING_SLUG}-check"

SAFE_LIFTING_EXPLICIT_MINUTES = 1
SAFE_LIFTING_PART_TOTAL_MINUTES = 2
SAFE_LIFTING_QUIZ_COURSE_MINUTES = 4

_ASSESSING_A_LOAD = """\
## Look before you lift

Before you touch a load, stop for a minute and size it up. Most manual handling
injuries start with a load that was heavier, more awkward or further away than the
person lifting it expected.

- Check the weight on the label, or test one corner before you commit.
- Look at the shape: is it stable, slippery or sharp-edged?
- Walk the route and clear anything you could trip over.
- Decide where the load will go before you pick it up.
"""

_LIFTING_TECHNIQUE = """\
A good lift is planned, slow and smooth. The technique below suits most loads you will
meet in a warehouse, from a carton of stock to a full tote.

Start with your feet. Place them shoulder-width apart, with one foot slightly ahead of
the other and pointing the way you intend to go. Stand as close to the load as you can.
The further a load is from your body, the more force it puts on your lower back, so
bring it in close before you lift.

Bend your knees and keep your back straight and your chest forward. You are not
aiming to keep your back vertical. You are aiming to avoid rounding it. Get a firm grip
with the whole hand, not just the fingertips, and keep your arms close to your body.

Lift smoothly by straightening your legs. Do not jerk the load, and do not twist your
body as you lift. If you need to change direction, move your feet and turn your whole
body so your shoulders and hips face the same way.

Carry the load at waist height where you can. Hold it close and keep your head up so
you can see where you are going. If the load blocks your view, ask someone to guide
you or use a trolley instead.

Put the load down the same way you picked it up: bend your knees, keep your back
straight and lower it slowly. Set it down before you adjust it. Never try to shuffle a
heavy load into place while you are still holding it.

If at any point the load feels too heavy, stop, put it down safely and get help or
use equipment. No delivery is worth an injury.
"""

_LIFTING_AS_A_TEAM = """\
Some loads are too heavy or too long for one person. When you lift with a colleague,
agree who leads before you start. The leader calls each stage: ready, lift, walk,
lower. Keep your hands on the load until everyone has put it down.
"""

_SETTING_A_LOAD_DOWN = """\
Check that the spot is clear and the surface can carry the weight. Lower the load
slowly, keep your fingers out from under it, and let go only when it is fully
supported.
"""

_REPORTING_AN_INJURY = """\
Tell your team leader as soon as you feel a strain, even a small one. Reporting early
means the cause can be fixed before someone else is hurt. Near misses count too: a
load that slipped or a route that was blocked is worth a report.
"""

_SAFE_LIFTING_CHECK_PAGE = (
    "Safe lifting",
    (
        QuestionSpec(
            "What should you do before you lift a load?",
            (
                OptionSpec("Check its weight, shape and the route first", True),
                OptionSpec("Lift it and adjust your grip as you go", False),
            ),
            explanation="Planning the lift is the first step of a safe lift.",
        ),
    ),
)


def ensure_safe_lifting_course(site: Site) -> Course:
    """A course whose topics, parts and quiz each carry a minimum learning time.

    A topic with a fixed minimum, a topic with an estimated one, a part with a total
    over two topics that set none of their own, and a part with an estimated minimum
    that ends in a quiz with a course minimum. No item carries a presence rule.
    """
    slug = SAFE_LIFTING_SLUG
    course = _ensure_course(
        site,
        SAFE_LIFTING_TITLE,
        slug,
        description="How to lift, carry and set down a load without hurting yourself.",
        access_config={"access_type": "free"},
    )

    def topic(
        topic_slug: str,
        title: str,
        content: str,
        minutes: int | None = None,
        estimated: bool = False,
    ) -> Topic:
        return _ensure_topic(
            site,
            topic_slug,
            title,
            content,
            minimum_learning_minutes=minutes,
            minimum_learning_estimated=estimated,
            estimated_learning_seconds=estimated_learning_seconds(content, "", site),
        )

    explicit = topic(
        SAFE_LIFTING_EXPLICIT_SLUG,
        "Assessing a Load",
        _ASSESSING_A_LOAD,
        minutes=SAFE_LIFTING_EXPLICIT_MINUTES,
    )
    estimated = topic(
        SAFE_LIFTING_ESTIMATED_SLUG,
        "The Safe Lifting Technique",
        _LIFTING_TECHNIQUE,
        estimated=True,
    )
    total_part = _ensure_part(
        site,
        SAFE_LIFTING_TOTAL_PART_SLUG,
        "Lifting and Carrying",
        minimum_learning_minutes=SAFE_LIFTING_PART_TOTAL_MINUTES,
        minimum_learning_estimated=False,
    )
    quiz_part = _ensure_part(
        site,
        SAFE_LIFTING_QUIZ_PART_SLUG,
        "Reporting and Review",
        minimum_learning_minutes=None,
        minimum_learning_estimated=True,
    )
    quiz = _ensure_form(
        site,
        SAFE_LIFTING_QUIZ_SLUG,
        "Safe Lifting Check",
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        minimum_course_learning_minutes=SAFE_LIFTING_QUIZ_COURSE_MINUTES,
    )
    _ensure_questions(site, quiz, [_SAFE_LIFTING_CHECK_PAGE])

    placements: list[tuple[Course | CoursePart, list[Topic | CoursePart | Form]]] = [
        (course, [explicit, estimated, total_part, quiz_part]),
        (
            total_part,
            [
                topic(SAFE_LIFTING_FIRST_SLUG, "Lifting as a Team", _LIFTING_AS_A_TEAM),
                topic(
                    SAFE_LIFTING_LAST_SLUG, "Setting a Load Down", _SETTING_A_LOAD_DOWN
                ),
            ],
        ),
        (
            quiz_part,
            [
                topic(
                    SAFE_LIFTING_READ_SLUG,
                    "Reporting an Injury or Near Miss",
                    _REPORTING_AN_INJURY,
                ),
                quiz,
            ],
        ),
    ]
    for collection, children in placements:
        for order, child in enumerate(children):
            _place(site, collection, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


ASSESSMENT_INTEGRITY_TITLE = "Assessment Integrity"
ASSESSMENT_INTEGRITY_SLUG = "assessment-integrity"
ASSESSMENT_INTEGRITY_TOPIC = "Why Honest Work Matters"
ASSESSMENT_INTEGRITY_OWN_QUIZ = "Referencing Your Sources"
ASSESSMENT_INTEGRITY_DEFAULT_QUIZ = "Working Independently"

_WHY_HONEST_WORK_MATTERS = """\
A certificate says you can do something. It only says so truthfully when the work behind it
is yours.

Before each quiz in this course you sign a short declaration. It confirms that the answers
you give are your own and that you have not shared the questions with anyone else.
"""

_REFERENCING_DECLARATION = (
    "I declare that every answer in this quiz is my own work, and that any source I used "
    "is one I could name."
)

_REFERENCING_PAGE = (
    "Referencing",
    (
        QuestionSpec(
            "You use a colleague's published checklist in your own report. What do you do?",
            (
                OptionSpec("Name the checklist and its author", True),
                OptionSpec("Leave the author out so the report reads as yours", False),
            ),
            "A source you name is a source you can be checked against.",
        ),
        QuestionSpec(
            "Which of these needs a reference?",
            (
                OptionSpec("A figure copied from a safety bulletin", True),
                OptionSpec("Your own count of the pallets on site", False),
            ),
            "Anything taken from someone else's work needs one.",
        ),
    ),
)

_INDEPENDENT_WORK_PAGE = (
    "Independent work",
    (
        QuestionSpec(
            "A teammate asks you to send them your quiz answers. What do you do?",
            (
                OptionSpec("Decline and suggest they sit the quiz themselves", True),
                OptionSpec("Send them your answers this once", False),
            ),
            "Each learner's certificate has to rest on their own answers.",
        ),
        QuestionSpec(
            "Can you ask a colleague to talk through the answers while you sit the quiz?",
            (
                OptionSpec("No, the answers have to be your own", True),
                OptionSpec("Yes, if they only nod or shake their head", False),
            ),
            "Help during the quiz is the thing the declaration rules out.",
        ),
    ),
)


def ensure_assessment_integrity_course(site: Site) -> Course:
    """A course of a topic and two quizzes that each need a signed declaration.

    The first quiz has its own declaration text; the second has none, so it shows the
    site's default. Both pass at 50% and show the incorrect answers.
    """
    slug = ASSESSMENT_INTEGRITY_SLUG
    course = _ensure_course(
        site,
        ASSESSMENT_INTEGRITY_TITLE,
        slug,
        description="What honest work means when you sit an assessment.",
        access_config={"access_type": "free"},
    )
    topic = _ensure_topic(
        site,
        f"{slug}-why-honest-work-matters",
        ASSESSMENT_INTEGRITY_TOPIC,
        _WHY_HONEST_WORK_MATTERS,
    )
    own = _ensure_form(
        site,
        f"{slug}-referencing-your-sources",
        ASSESSMENT_INTEGRITY_OWN_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        requires_declaration=True,
        declaration_text=_REFERENCING_DECLARATION,
    )
    _ensure_questions(site, own, [_REFERENCING_PAGE])
    default = _ensure_form(
        site,
        f"{slug}-working-independently",
        ASSESSMENT_INTEGRITY_DEFAULT_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        requires_declaration=True,
        declaration_text="",
    )
    _ensure_questions(site, default, [_INDEPENDENT_WORK_PAGE])
    children: list[Topic | Form] = [topic, own, default]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


STOCK_COUNTING_TITLE = "Stock Counting"
STOCK_COUNTING_SLUG = "stock-counting"
STOCK_COUNTING_TOPIC = "Why We Count Stock"
STOCK_COUNTING_QUIZ = "Stock Counting Check"

_WHY_WE_COUNT_STOCK = """\
A count that matches the system lets the warehouse promise a customer what it can ship.
A count that drifts hides shortages until an order cannot be filled.

The quiz that follows asks about cycle counts, counting a location and recording a variance.
Its pages, its questions and the answer options under each question appear in a different
order each time you sit it.
"""

_CYCLE_COUNTS_PAGE = (
    "Cycle counts",
    (
        QuestionSpec(
            "What is a cycle count?",
            (
                OptionSpec("A count of a few locations on a regular schedule", True),
                OptionSpec("A count of the whole warehouse once a year", False),
                OptionSpec("A count done only when a customer complains", False),
            ),
            "Counting a few locations often finds drift early without stopping work.",
        ),
        QuestionSpec(
            "Why count the fastest-moving stock more often?",
            (
                OptionSpec("It changes the most, so it drifts the most", True),
                OptionSpec("It is the cheapest to count", False),
            ),
            "The more a location is picked from, the more chances there are to miscount.",
        ),
    ),
)

_COUNTING_A_LOCATION_PAGE = (
    "Counting a location",
    (
        QuestionSpec(
            "You reach a bay with a pallet half-covered by another. What do you do?",
            (
                OptionSpec("Make the stock visible, then count it", True),
                OptionSpec(
                    "Estimate the covered part from the pallet beside it", False
                ),
                OptionSpec("Skip the bay and count the next one", False),
            ),
            "Every unit has to be seen to be counted.",
        ),
        QuestionSpec(
            "Which of these should you check on the label before you count?",
            (
                OptionSpec("The product code and the unit of measure", True),
                OptionSpec("The colour of the carton", False),
            ),
            "A right count of the wrong product, or in the wrong unit, is still a wrong count.",
        ),
    ),
)

_RECORDING_A_VARIANCE_PAGE = (
    "Recording a variance",
    (
        QuestionSpec(
            "Your count is two units short of the system. What do you do?",
            (
                OptionSpec("Recount, then record the variance with the location", True),
                OptionSpec("Change the system quantity to match without a note", False),
                OptionSpec("Leave it for the next counter to find", False),
            ),
            "A variance is recorded so someone can find out why it happened.",
        ),
        QuestionSpec(
            "Who approves an adjustment to the system quantity?",
            (
                OptionSpec("The supervisor, after the recount", True),
                OptionSpec("Whoever counted the location", False),
            ),
            "The person who counted should not also approve the change.",
        ),
    ),
)


def ensure_stock_counting_course(site: Site) -> Course:
    """A course of a topic and a quiz whose pages, questions and options all shuffle.

    The quiz has three pages of two questions each and passes at 50%.
    """
    slug = STOCK_COUNTING_SLUG
    course = _ensure_course(
        site,
        STOCK_COUNTING_TITLE,
        slug,
        description="Counting stock in a location and recording what you find.",
        access_config={"access_type": "free"},
    )
    topic = _ensure_topic(
        site,
        f"{slug}-why-we-count-stock",
        STOCK_COUNTING_TOPIC,
        _WHY_WE_COUNT_STOCK,
    )
    quiz = _ensure_form(
        site,
        f"{slug}-check",
        STOCK_COUNTING_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        shuffle_pages=True,
        shuffle_questions=True,
        shuffle_options=True,
    )
    _ensure_questions(
        site,
        quiz,
        [_CYCLE_COUNTS_PAGE, _COUNTING_A_LOCATION_PAGE, _RECORDING_A_VARIANCE_PAGE],
    )
    children: list[Topic | Form] = [topic, quiz]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


SHIPPING_DOCUMENTS_TITLE = "Shipping Documents"
SHIPPING_DOCUMENTS_SLUG = "shipping-documents"
SHIPPING_DOCUMENTS_TOPIC = "The Papers That Travel With a Load"
SHIPPING_DOCUMENTS_QUIZ = "Shipping Documents Check"

_PAPERS_THAT_TRAVEL = """\
Every load that leaves the dock carries paper: a delivery note, a bill of lading and,
for some loads, a customs declaration. The driver, the receiver and the carrier each rely on
the paper being right.

The quiz that follows draws a different set of questions each time you sit it. Its first
page draws three of six questions. Its second page draws two of three shipments, and each
shipment brings its own questions.
"""

_BILL_OF_LADING_PAGE_QUESTIONS = (
    QuestionSpec(
        "What does a bill of lading prove?",
        (
            OptionSpec("The carrier has received the goods for carriage", True),
            OptionSpec("The goods have been paid for", False),
            OptionSpec("The goods have cleared customs", False),
        ),
        "It is the carrier's receipt, and the contract of carriage.",
    ),
    QuestionSpec(
        "Who signs the bill of lading when the load leaves the dock?",
        (
            OptionSpec("The driver, for the carrier", True),
            OptionSpec("The customer's accounts clerk", False),
        ),
        "The carrier signs to confirm what it took on.",
    ),
    QuestionSpec(
        "The carton count on the paper is 24 and you load 23. What do you do?",
        (
            OptionSpec(
                "Correct the paper or find the missing carton before release", True
            ),
            OptionSpec("Release the load and note it next week", False),
            OptionSpec("Sign the paper as it stands", False),
        ),
        "The paper has to match what is on the truck.",
    ),
    QuestionSpec(
        "Which detail identifies the load on every document?",
        (
            OptionSpec("The shipment reference", True),
            OptionSpec("The driver's phone number", False),
            OptionSpec("The pallet colour", False),
        ),
        "One reference ties the delivery note, the bill and the invoice together.",
    ),
    QuestionSpec(
        "When is a delivery note signed as received?",
        (
            OptionSpec("When the receiver has counted the goods in", True),
            OptionSpec("When the truck arrives at the gate", False),
        ),
        "A signature before the count says nothing about what arrived.",
    ),
    QuestionSpec(
        "What should a clean bill of lading show about the goods?",
        (
            OptionSpec("That they were loaded in good order", True),
            OptionSpec("That they were damaged on loading", False),
            OptionSpec("Nothing about their condition", False),
        ),
        "Damage noted at loading makes the bill claused, not clean.",
    ),
)

_COLD_CHAIN_GROUP = "cold-chain-load"
_DANGEROUS_GOODS_GROUP = "dangerous-goods-load"
_EXPORT_GROUP = "export-load"

_SHIPMENT_PASSAGES_PAGE_CHILDREN = (
    PassageSpec(
        "A pallet of chilled dairy leaves for a supermarket depot. The load must stay "
        "between 2 and 6 degrees and the receiver checks the temperature on arrival.",
        _COLD_CHAIN_GROUP,
    ),
    QuestionSpec(
        "Where does the temperature requirement for the chilled load appear?",
        (
            OptionSpec("On the delivery note and the transport instructions", True),
            OptionSpec("Only on the pallet label", False),
        ),
        "The driver and the receiver both need the limit in writing.",
        group=_COLD_CHAIN_GROUP,
    ),
    QuestionSpec(
        "The chilled load arrives at 9 degrees. What does the receiver do?",
        (
            OptionSpec("Record the reading and refuse the load", True),
            OptionSpec("Accept it and say nothing", False),
        ),
        "A reading outside the limit is recorded and the load is not accepted as sound.",
        group=_COLD_CHAIN_GROUP,
    ),
    PassageSpec(
        "Six drums of solvent leave for a manufacturer. The drums are a dangerous good, "
        "so the load travels with a transport document that names the substance and its "
        "hazard class.",
        _DANGEROUS_GOODS_GROUP,
    ),
    QuestionSpec(
        "What must the transport document name for the solvent drums?",
        (
            OptionSpec("The substance and its hazard class", True),
            OptionSpec("Only the number of drums", False),
        ),
        "Emergency responders read the hazard class first.",
        group=_DANGEROUS_GOODS_GROUP,
    ),
    QuestionSpec(
        "Who keeps a copy of the dangerous goods document in the cab?",
        (
            OptionSpec("The driver", True),
            OptionSpec("The receiving clerk", False),
        ),
        "It has to be within reach if the vehicle is stopped or involved in an incident.",
        group=_DANGEROUS_GOODS_GROUP,
    ),
    PassageSpec(
        "A container of machine parts leaves for a port to be shipped abroad. Customs at "
        "the port needs a commercial invoice and an export declaration before it will let "
        "the container through.",
        _EXPORT_GROUP,
    ),
    QuestionSpec(
        "Which papers does customs need for the container of machine parts?",
        (
            OptionSpec("A commercial invoice and an export declaration", True),
            OptionSpec("A delivery note alone", False),
        ),
        "Without both, the container waits at the port.",
        group=_EXPORT_GROUP,
    ),
    QuestionSpec(
        "The invoice value and the declaration value differ. What happens first?",
        (
            OptionSpec("Customs may hold the container until they agree", True),
            OptionSpec("The container is released and the gap is ignored", False),
        ),
        "A mismatch is the most common reason a container is held.",
        group=_EXPORT_GROUP,
    ),
)


def _ensure_passage(
    site: Site, page: FormPage, order: int, spec: PassageSpec
) -> FormContent:
    passage = FormContent._base_manager.filter(
        site=site, form_page=page, order=order
    ).first()
    if passage is None:
        passage = cast(
            FormContent,
            FormContentFactory(site=site, form_page=page, order=order),
        )
    passage.content = spec.text
    passage.group = spec.group
    passage.save()
    return passage


def _ensure_drawing_page(
    site: Site,
    form: Form,
    order: int,
    title: str,
    draw: int,
    children: Sequence[QuestionSpec | PassageSpec],
) -> None:
    """A page that serves ``draw`` of its questions or groups to each sitting."""
    page = _ensure_page(site, form, order, title)
    page.draw = draw
    page.save(update_fields=["draw"])
    for child_order, child in enumerate(children):
        if isinstance(child, PassageSpec):
            _ensure_passage(site, page, child_order, child)
        else:
            _ensure_question(site, page, child_order, child)


def ensure_shipping_documents_course(site: Site) -> Course:
    """A course of a topic and a quiz whose pages each draw part of their questions.

    The first page draws three of six questions. The second draws two of three
    groups, each a passage and two questions.
    """
    slug = SHIPPING_DOCUMENTS_SLUG
    course = _ensure_course(
        site,
        SHIPPING_DOCUMENTS_TITLE,
        slug,
        description="The papers that travel with a load and what each one proves.",
        access_config={"access_type": "free"},
    )
    topic = _ensure_topic(
        site,
        f"{slug}-papers-that-travel",
        SHIPPING_DOCUMENTS_TOPIC,
        _PAPERS_THAT_TRAVEL,
    )
    quiz = _ensure_form(
        site,
        f"{slug}-check",
        SHIPPING_DOCUMENTS_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        shuffle_questions=True,
    )
    _ensure_drawing_page(
        site, quiz, 0, "Bills of lading", 3, _BILL_OF_LADING_PAGE_QUESTIONS
    )
    _ensure_drawing_page(
        site, quiz, 1, "Papers for a shipment", 2, _SHIPMENT_PASSAGES_PAGE_CHILDREN
    )
    _save_question_versions(quiz)
    children: list[Topic | Form] = [topic, quiz]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


HAZARDOUS_GOODS_TITLE = "Hazardous Goods Handling"
HAZARDOUS_GOODS_SLUG = "hazardous-goods-handling"
HAZARDOUS_GOODS_TOPIC = "Recognising Hazardous Goods"
HAZARDOUS_GOODS_QUIZ = "Hazardous Goods Check"
HAZARDOUS_GOODS_TIME_LIMIT_MINUTES = 10

_RECOGNISING_HAZARDOUS_GOODS = """\
Hazardous goods carry a diamond-shaped label that names the danger: flammable, corrosive,
toxic and so on. The label, and the safety data sheet that travels with the goods, tell you
how to store and move them.

The quiz that follows asks about labels and about storing and moving hazardous goods. It has
a time limit, so keep an eye on the clock.
"""

_HAZARD_LABELS_PAGE = (
    "Hazard labels",
    (
        QuestionSpec(
            "A pallet carries a red diamond with a flame. What does it warn of?",
            (
                OptionSpec("Flammable contents", True),
                OptionSpec("Contents that must stay frozen", False),
                OptionSpec("Contents that are fragile", False),
            ),
            "A flame on a red diamond marks goods that can catch fire.",
        ),
        QuestionSpec(
            "Where do you find how to handle a chemical safely?",
            (
                OptionSpec("In its safety data sheet", True),
                OptionSpec("On the pallet wrap's barcode", False),
            ),
            "The safety data sheet sets out the hazards and the handling steps.",
        ),
    ),
)

_STORING_AND_MOVING_PAGE = (
    "Storing and moving",
    (
        QuestionSpec(
            "Why are acids and flammable liquids kept in separate bays?",
            (
                OptionSpec("They can react dangerously if they mix", True),
                OptionSpec("They are picked from different aisles", False),
                OptionSpec("They are counted on different days", False),
            ),
            "Goods that react with each other are kept apart so a leak cannot mix them.",
        ),
        QuestionSpec(
            "You find a leaking drum of hazardous goods. What do you do first?",
            (
                OptionSpec("Keep clear and report it to your supervisor", True),
                OptionSpec("Wipe it up with a cloth", False),
            ),
            "Do not touch a spill you cannot identify. Report it so the right team deals with it.",
        ),
    ),
)


def ensure_hazardous_goods_course(site: Site) -> Course:
    """A course of a topic and a quiz with a ten minute limit.

    The quiz has two pages of two questions each and passes at 50%.
    """
    slug = HAZARDOUS_GOODS_SLUG
    course = _ensure_course(
        site,
        HAZARDOUS_GOODS_TITLE,
        slug,
        description="Reading hazard labels and storing and moving hazardous goods.",
        access_config={"access_type": "free"},
    )
    topic = _ensure_topic(
        site,
        f"{slug}-recognising-hazardous-goods",
        HAZARDOUS_GOODS_TOPIC,
        _RECOGNISING_HAZARDOUS_GOODS,
    )
    quiz = _ensure_form(
        site,
        f"{slug}-check",
        HAZARDOUS_GOODS_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        time_limit_minutes=HAZARDOUS_GOODS_TIME_LIMIT_MINUTES,
    )
    _ensure_questions(site, quiz, [_HAZARD_LABELS_PAGE, _STORING_AND_MOVING_PAGE])
    children: list[Topic | Form] = [topic, quiz]
    for order, child in enumerate(children):
        _place(site, course, child, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


LOADING_DOCK_TITLE = "Loading Dock Safety"
LOADING_DOCK_SLUG = "loading-dock-safety"
LOADING_DOCK_FIRST_TOPIC = "Before You Enter the Dock"
LOADING_DOCK_PART = "Working at the Dock"
LOADING_DOCK_INHERITING_TOPIC = "Trucks and Forklifts"
LOADING_DOCK_UNTIMED_TOPIC = "Reading the Dock Log"
LOADING_DOCK_QUIZ = "Dock Safety Check"
LOADING_DOCK_DISTURBANCE_QUIZ = "Dock Safety Assessment"
LOADING_DOCK_CLOSING_TOPIC = "Reporting a Hazard"

_BEFORE_YOU_ENTER_THE_DOCK = """\
Before you step onto a loading dock, stop and look. Check where the trucks are, where the
forklifts are working and which doors are open. A few seconds of attention at the edge of the
dock prevents most accidents.
"""

_TRUCKS_AND_FORKLIFTS = """\
Trucks reverse into a bay with a limited view behind them, and forklifts carry loads that block
the driver's view ahead. Keep to the marked walkways, make eye contact with a driver before you
cross their path and never stand between a truck and the dock edge.
"""

_READING_THE_DOCK_LOG = """\
The dock log lists every truck on the dock, the bay it is at and the time it arrived. Read it
slowly: take your time over the entries, because a missed entry can mean a truck you did not
expect.
"""

_REPORTING_A_HAZARD = """\
If you see a hazard on the dock, tell your supervisor straight away and keep others clear until
it is dealt with. Write the hazard in the dock log before the end of your shift.
"""

_DOCK_CHECK_PAGES = [
    (
        "Dock hazards",
        (
            QuestionSpec(
                "Who should you tell first when you spot a hazard on the dock?",
                (
                    OptionSpec("The site supervisor", True),
                    OptionSpec("Nobody until the end of the shift", False),
                ),
                "A supervisor can clear the area and act before anyone is hurt.",
            ),
        ),
    ),
    (
        "Emergency procedures",
        (
            QuestionSpec(
                "Where do you go when the fire alarm sounds?",
                (
                    OptionSpec("The nearest assembly point", True),
                    OptionSpec("Back to your locker", False),
                ),
                "The assembly point is where everyone is counted.",
            ),
        ),
    ),
]


def ensure_loading_dock_course(site: Site) -> Course:
    """A course whose items each carry a different inactivity rule.

    The first topic has its own rule: 45 seconds, a warning at 20 and a sign out. The part
    has a 150 second rule that its first topic, its quiz and its disturbance quiz inherit,
    while its second topic switches the rule off. The closing topic has no rule. The
    disturbance quiz auto-fails a sitting the learner leaves.
    """
    slug = LOADING_DOCK_SLUG
    course = _ensure_course(
        site,
        LOADING_DOCK_TITLE,
        slug,
        description="Working safely where trucks load and unload.",
        access_config={"access_type": "free"},
    )
    first = _ensure_topic(
        site,
        f"{slug}-before-you-enter-the-dock",
        LOADING_DOCK_FIRST_TOPIC,
        _BEFORE_YOU_ENTER_THE_DOCK,
        presence_timeout_seconds=45,
        presence_warning_seconds=20,
        presence_exit=PresenceExit.LOGOUT,
    )
    part = _ensure_part(
        site,
        f"{slug}-working-at-the-dock",
        LOADING_DOCK_PART,
        presence_timeout_seconds=150,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    inheriting = _ensure_topic(
        site,
        f"{slug}-trucks-and-forklifts",
        LOADING_DOCK_INHERITING_TOPIC,
        _TRUCKS_AND_FORKLIFTS,
        presence_timeout_seconds=None,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    untimed = _ensure_topic(
        site,
        f"{slug}-reading-the-dock-log",
        LOADING_DOCK_UNTIMED_TOPIC,
        _READING_THE_DOCK_LOG,
        presence_timeout_seconds=0,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    quiz = _ensure_form(
        site,
        f"{slug}-check",
        LOADING_DOCK_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        disturbance=Disturbance.NONE,
        presence_timeout_seconds=None,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    disturbance_quiz = _ensure_form(
        site,
        f"{slug}-assessment",
        LOADING_DOCK_DISTURBANCE_QUIZ,
        FormStrategy.QUIZ,
        quiz_pass_percentage=50,
        quiz_show_incorrect=True,
        disturbance=Disturbance.AUTO_FAIL,
        presence_timeout_seconds=None,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    for form in (quiz, disturbance_quiz):
        _ensure_questions(site, form, _DOCK_CHECK_PAGES)
    closing = _ensure_topic(
        site,
        f"{slug}-reporting-a-hazard",
        LOADING_DOCK_CLOSING_TOPIC,
        _REPORTING_A_HAZARD,
        presence_timeout_seconds=None,
        presence_warning_seconds=None,
        presence_exit=None,
    )
    part_children: list[Topic | Form] = [inheriting, untimed, quiz, disturbance_quiz]
    for order, child in enumerate(part_children):
        _place(site, part, child, order)
    course_children: list[Topic | CoursePart] = [first, part, closing]
    for order, member in enumerate(course_children):
        _place(site, course, member, order)
    return cast(Course, Course._base_manager.get(pk=course.pk))


INCIDENT_REPORTING_TITLE = "Incident Reporting"
INCIDENT_REPORTING_SLUG = "incident-reporting"
INCIDENT_REPORT_FORM_SLUG = f"{INCIDENT_REPORTING_SLUG}-report"

_INCIDENT_PAGES = (
    (
        "What happened",
        (
            QuestionSpec("Where did it happen?", (), type=QuestionType.SHORT_TEXT),
            QuestionSpec("Describe what happened.", (), type=QuestionType.LONG_TEXT),
            QuestionSpec(
                "Was anyone hurt?",
                (
                    OptionSpec("No one", None),
                    OptionSpec("Minor, first aid given", None),
                    OptionSpec("A doctor was needed", None),
                ),
            ),
            QuestionSpec(
                "Attach a photo of the scene.", (), type=QuestionType.FILE_UPLOAD
            ),
        ),
    ),
    (
        "Follow-up",
        (
            QuestionSpec(
                "What should change so it does not happen again?",
                (),
                type=QuestionType.LONG_TEXT,
                required=False,
            ),
        ),
    ),
)


def ensure_incident_reporting(site: Site) -> tuple[Course, Form]:
    """A course with one unscored form, the incident report, holding a text, a
    choice, a file upload and an optional question a learner may skip.

    Not named ``ensure_*_course``: `qa_create_seeded_courses` builds every one
    of those, and this course exists only for the form answers flow.
    """
    course = _ensure_course(
        site,
        INCIDENT_REPORTING_TITLE,
        INCIDENT_REPORTING_SLUG,
        description="How to report a workplace incident so it can be followed up.",
    )
    report = _ensure_form(
        site,
        INCIDENT_REPORT_FORM_SLUG,
        "Incident Report",
        FormStrategy.UNSCORED,
        quiz_pass_percentage=None,
        quiz_show_incorrect=None,
    )
    _ensure_questions(site, report, _INCIDENT_PAGES)
    topic = _ensure_topic(
        site,
        f"{INCIDENT_REPORTING_SLUG}-what-to-report",
        "What to Report",
        "# What to report\n\nReport every injury, near miss and damaged equipment.",
    )
    _place(site, course, topic, 0)
    _place(site, course, report, 1)
    return cast(Course, Course._base_manager.get(pk=course.pk)), report
