"""Seed the browser-QA scenario for the educator quiz attempt review page.

Creates, idempotently, on one site (default: FORCE_SITE_NAME, else DemoDev):

1. "Aviation Safety Fundamentals", placing in order:

   1. Instruments and Pre-flight Checks (quiz A) - QUIZ, pass mark 60, shuffle pages/questions/options on. Page 1
      holds a content block, a multiple-choice question and a checkboxes
      question; page 2 an optional dropdown question and a long-text question
      (no correct option, so it never scores).
   2. Weather for Pilots (quiz B) - QUIZ, no pass mark.
   3. Radio Procedures (quiz C) - QUIZ, pass mark 50.
   4. Airspace and Charts (quiz D) - QUIZ, pass mark 50, its third question optional.
   5. A survey - UNSCORED.
   6. Emergency Planning (quiz E) - QUIZ, pass mark 50, its page holding a
      content block.
   7. Navigation Basics (quiz F) - QUIZ, pass mark 50, its third question
      optional.
   8. Fuel Planning (quiz G) - QUIZ, pass mark 70 when built.

2. The admin (demodev@email.com) as organisation admin of Your Brand
   and of Northwind Logistics.
3. Learner L1 in Your Brand, a member of cohort C1, with:
   three completed sittings of Quiz A (failed, passed, one with the optional
   dropdown left unanswered) and one in progress, each served a paper whose
   page, question and option order differs from the authored order; a legacy
   Quiz B sitting (``served_paper`` and ``asked`` nulled); a Quiz C sitting
   after which the correct option of one question moved; a Quiz D sitting
   after which its unanswered served question was retired; a completed survey.
4. Learner L2 in Northwind Logistics, registered individually, with one
   completed Quiz A sitting.
5. Cohorts C1 and C2 in Your Brand, both registered on the
   course; a learner in each (the C2 one is L3) with one completed Quiz A
   sitting; L1 is a member of C1; educator E holding ``cohort_viewer`` on C1
   only.
6. Learner L4 in Your Brand, a member of cohort C1, with: a Quiz E sitting
   failed for a disturbance, after which the content block it was served was
   deleted; a Quiz F sitting with one question unanswered, its ``served_paper``,
   ``asked`` and pass mark nulled and one correct option then moved; a Quiz G
   sitting scoring 50%, after which the quiz's pass mark dropped from 70 to 50.

Every sitting goes through ``get_or_create_incomplete`` (so it has its
CourseFormAttempt), ``build_served_paper`` (the product's own shuffler) and
``complete()`` (so ``asked`` and ``scores`` are what the product writes).
Passwords equal the email address.

A re-run creates nothing twice: a learner who already has sittings on the
course is left alone, and the quiz edits are only made right after the
sitting they follow is seeded.

Usage:
    uv run python manage.py qa_create_attempt_review_scenario
    uv run python manage.py qa_create_attempt_review_scenario --site-name DemoDev
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import cast
from unittest import mock

import djclick as click

from django.contrib.sites.models import Site
from django.utils import timezone

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.dev_tools.demo_organisations import ensure_northwind_logistics
from freedom_ls.form_engine.conditions import ServedPaper
from freedom_ls.form_engine.enums import CompletionReason, DisturbanceKind
from freedom_ls.form_engine.factories import (
    FormContentFactory,
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionAnswer,
    QuestionOption,
    QuestionType,
    latest_versions,
    save_question_version,
)
from freedom_ls.form_engine.served_paper import build_served_paper
from freedom_ls.learner_management.factories import (
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.attempts import get_or_create_incomplete
from freedom_ls.learner_progress.models import CourseFormAttempt
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_multiselect_quiz_scoring import (
    _add_member,
    _collection_item_for,
    _get_or_create_user,
    _get_site,
    _item_index,
    _record_for,
    _register_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.question_versions import save_missing_question_versions
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.utils import assign_object_role

ADMIN_EMAIL = "demodev@email.com"
COURSE_TITLE = "Aviation Safety Fundamentals"
COURSE_SLUG = "aviation-safety-fundamentals"
FILE_PATH_ROOT = "aviation-safety"
# The commit of the content repository the seeded question versions were saved from.
SOURCE_COMMIT = "9f2c4e7a1b8d3056ac4e91f7d20b6c38e5a1f947"  # pragma: allowlist secret
SERVED_PAPER_TRIES = 1000


@dataclass(frozen=True)
class OptionSpec:
    text: str
    correct: bool = False


@dataclass(frozen=True)
class QuestionSpec:
    # A short handle the answer plans below use to name the question.
    slot: str
    text: str
    type: str
    options: tuple[OptionSpec, ...] = ()
    required: bool = True


@dataclass(frozen=True)
class PageSpec:
    title: str
    questions: tuple[QuestionSpec, ...]
    content: str = ""


@dataclass(frozen=True)
class FormSpec:
    title: str
    slug: str
    strategy: str
    pages: tuple[PageSpec, ...]
    quiz_pass_percentage: int | None = None
    shuffle: bool = False
    # The folder the form's plausible source-file paths sit under.
    file_path_root: str = FILE_PATH_ROOT


@dataclass
class BuiltForm:
    form: Form
    questions: dict[str, FormQuestion] = field(default_factory=dict)

    def option(self, slot: str, text: str) -> QuestionOption:
        return self.questions[slot].options.get(text=text)


@dataclass(frozen=True)
class PersonSpec:
    label: str
    email: str
    first_name: str
    last_name: str


# An answer plan: question slot -> option texts chosen, or the typed text for a
# free-text question. A slot left out is left unanswered.
AnswerPlan = dict[str, tuple[str, ...] | str]


QUIZ_A = FormSpec(
    title="Instruments and Pre-flight Checks",
    slug="aviation-safety-instruments-and-checks",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=60,
    shuffle=True,
    pages=(
        PageSpec(
            title="Instruments and checks",
            content="Read each question carefully before you answer.",
            questions=(
                QuestionSpec(
                    "mc",
                    "Which instrument shows the aircraft's altitude?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Altimeter", True),
                        OptionSpec("Airspeed indicator"),
                        OptionSpec("Heading indicator"),
                        OptionSpec("Turn coordinator"),
                    ),
                ),
                QuestionSpec(
                    "cb",
                    "Which of these are part of a pre-flight walk-around?",
                    QuestionType.CHECKBOXES,
                    (
                        OptionSpec("Check the fuel quantity", True),
                        OptionSpec("Inspect the control surfaces", True),
                        OptionSpec("Switch on the cabin radio"),
                        OptionSpec("Order the in-flight meal"),
                    ),
                ),
            ),
        ),
        PageSpec(
            title="Rules and briefing",
            questions=(
                QuestionSpec(
                    "dd",
                    "What does VFR stand for?",
                    QuestionType.DROPDOWN,
                    (
                        OptionSpec("Visual Flight Rules", True),
                        OptionSpec("Variable Flight Range"),
                        OptionSpec("Vertical Flight Route"),
                        OptionSpec("Visual Frequency Radio"),
                    ),
                    required=False,
                ),
                QuestionSpec(
                    "lt",
                    "Describe how you would brief a passenger before take-off.",
                    QuestionType.LONG_TEXT,
                ),
            ),
        ),
    ),
)

QUIZ_B = FormSpec(
    title="Weather for Pilots",
    slug="aviation-safety-weather",
    strategy=FormStrategy.QUIZ,
    pages=(
        PageSpec(
            title="Weather basics",
            questions=(
                QuestionSpec(
                    "b1",
                    "Which cloud type usually brings thunderstorms?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Cumulonimbus", True),
                        OptionSpec("Cirrus"),
                        OptionSpec("Stratus"),
                    ),
                ),
                QuestionSpec(
                    "b2",
                    "What does a METAR report?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Current aerodrome weather", True),
                        OptionSpec("Fuel prices"),
                        OptionSpec("Runway lighting faults"),
                    ),
                ),
            ),
        ),
    ),
)

QUIZ_C = FormSpec(
    title="Radio Procedures",
    slug="aviation-safety-radio-procedures",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=50,
    pages=(
        PageSpec(
            title="Radio calls",
            questions=(
                QuestionSpec(
                    "c1",
                    "Which word confirms you have received a message?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Roger", True),
                        OptionSpec("Mayday"),
                        OptionSpec("Standby"),
                    ),
                ),
                QuestionSpec(
                    "c2",
                    "Which squawk code signals a radio failure?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("7600", True),
                        OptionSpec("7700"),
                        OptionSpec("7500"),
                    ),
                ),
            ),
        ),
    ),
)
# After L1's Quiz C sitting, c2's correct option moves from "7600" to "7700".
QUIZ_C_CHANGED_SLOT = "c2"
QUIZ_C_OLD_CORRECT = "7600"
QUIZ_C_NEW_CORRECT = "7700"

QUIZ_D = FormSpec(
    title="Airspace and Charts",
    slug="aviation-safety-airspace",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=50,
    pages=(
        PageSpec(
            title="Airspace",
            questions=(
                QuestionSpec(
                    "d1",
                    "Which airspace class is uncontrolled?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Class G", True),
                        OptionSpec("Class A"),
                        OptionSpec("Class C"),
                    ),
                ),
                QuestionSpec(
                    "d2",
                    "What does CTR stand for?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Control zone", True),
                        OptionSpec("Central traffic route"),
                        OptionSpec("Climb to release"),
                    ),
                ),
                QuestionSpec(
                    "d3",
                    "Which chart shows airspace boundaries?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Aeronautical chart", True),
                        OptionSpec("Road map"),
                        OptionSpec("Tide table"),
                    ),
                    required=False,
                ),
            ),
        ),
    ),
)
# L1 leaves d3 unanswered (an answered question is PROTECTed from deletion),
# then d3 is deleted from the quiz.
QUIZ_D_DELETED_SLOT = "d3"

SURVEY = FormSpec(
    title="Aviation Safety Course Feedback",
    slug="aviation-safety-course-feedback",
    strategy=FormStrategy.UNSCORED,
    pages=(
        PageSpec(
            title="Your feedback",
            questions=(
                QuestionSpec(
                    "s1",
                    "How useful was this course?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Very useful"),
                        OptionSpec("Somewhat useful"),
                        OptionSpec("Not useful"),
                    ),
                ),
                QuestionSpec(
                    "s2", "Anything else to tell us?", QuestionType.SHORT_TEXT
                ),
            ),
        ),
    ),
)

QUIZ_E = FormSpec(
    title="Emergency Planning",
    slug="aviation-safety-emergency-planning",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=50,
    pages=(
        PageSpec(
            title="Emergencies",
            content="Think about what you would do first in each case.",
            questions=(
                QuestionSpec(
                    "e1",
                    "Which call is used for a life-threatening emergency?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Mayday", True),
                        OptionSpec("Pan-pan"),
                        OptionSpec("Securite"),
                    ),
                ),
                QuestionSpec(
                    "e2",
                    "After an engine failure, what do you do first?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Set the best glide speed", True),
                        OptionSpec("Call the passengers' families"),
                        OptionSpec("Raise the nose to climb"),
                    ),
                ),
            ),
        ),
    ),
)

QUIZ_F = FormSpec(
    title="Navigation Basics",
    slug="aviation-safety-navigation-basics",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=50,
    pages=(
        PageSpec(
            title="Finding your way",
            questions=(
                QuestionSpec(
                    "f1",
                    "What is one nautical mile close to?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("1,852 metres", True),
                        OptionSpec("1,609 metres"),
                        OptionSpec("1,000 metres"),
                    ),
                ),
                QuestionSpec(
                    "f2",
                    "Which north does a magnetic compass point to?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Magnetic north", True),
                        OptionSpec("True north"),
                        OptionSpec("Grid north"),
                    ),
                ),
                QuestionSpec(
                    "f3",
                    "Which line on a chart joins places of equal magnetic variation?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Isogonal", True),
                        OptionSpec("Isobar"),
                        OptionSpec("Contour"),
                    ),
                    required=False,
                ),
            ),
        ),
    ),
)
# After L4's Quiz F sitting, f2's correct option moves from magnetic to true north.
QUIZ_F_CHANGED_SLOT = "f2"
QUIZ_F_OLD_CORRECT = "Magnetic north"
QUIZ_F_NEW_CORRECT = "True north"

QUIZ_G = FormSpec(
    title="Fuel Planning",
    slug="aviation-safety-fuel-planning",
    strategy=FormStrategy.QUIZ,
    quiz_pass_percentage=70,
    pages=(
        PageSpec(
            title="Fuel",
            questions=(
                QuestionSpec(
                    "g1",
                    "When should you check the fuel for water?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Before the first flight of the day", True),
                        OptionSpec("Once a year"),
                        OptionSpec("Only after rain"),
                    ),
                ),
                QuestionSpec(
                    "g2",
                    "What is the final reserve fuel for?",
                    QuestionType.MULTIPLE_CHOICE,
                    (
                        OptionSpec("Landing safely after delays", True),
                        OptionSpec("Taxiing to the runway"),
                        OptionSpec("Warming the engine"),
                    ),
                ),
            ),
        ),
    ),
)
# After L4's Quiz G sitting, the pass mark drops to this.
QUIZ_G_NEW_PASS_MARK = 50

BRIEFING = "Point out the exits, the seat belt and where the fire extinguisher is."

QUIZ_A_FAIL: AnswerPlan = {
    "mc": ("Airspeed indicator",),
    "cb": ("Check the fuel quantity",),
    "dd": ("Variable Flight Range",),
    "lt": BRIEFING,
}
QUIZ_A_PASS: AnswerPlan = {
    "mc": ("Altimeter",),
    "cb": ("Check the fuel quantity", "Inspect the control surfaces"),
    "dd": ("Visual Flight Rules",),
    "lt": BRIEFING,
}
QUIZ_A_UNANSWERED: AnswerPlan = {
    "mc": ("Altimeter",),
    "cb": ("Check the fuel quantity", "Inspect the control surfaces"),
    "lt": BRIEFING,
}
QUIZ_A_IN_PROGRESS: AnswerPlan = {"mc": ("Heading indicator",)}
QUIZ_B_ANSWERS: AnswerPlan = {"b1": ("Cumulonimbus",), "b2": ("Fuel prices",)}
QUIZ_C_ANSWERS: AnswerPlan = {"c1": ("Roger",), "c2": ("7600",)}
QUIZ_D_ANSWERS: AnswerPlan = {"d1": ("Class G",), "d2": ("Control zone",)}
QUIZ_E_ANSWERS: AnswerPlan = {
    "e1": ("Mayday",),
    "e2": ("Raise the nose to climb",),
}
QUIZ_F_ANSWERS: AnswerPlan = {"f1": ("1,852 metres",), "f2": ("Magnetic north",)}
QUIZ_G_ANSWERS: AnswerPlan = {
    "g1": ("Before the first flight of the day",),
    "g2": ("Taxiing to the runway",),
}
SURVEY_ANSWERS: AnswerPlan = {
    "s1": ("Somewhat useful",),
    "s2": "More practice questions, please.",
}

L1 = PersonSpec("L1", "lerato.mokoena@yourbrand.test", "Lerato", "Mokoena")
L2 = PersonSpec("L2", "liam.naidoo@yourbrand.test", "Liam", "Naidoo")
L3 = PersonSpec("L3", "lungi.dube@yourbrand.test", "Lungi", "Dube")
L4 = PersonSpec("L4", "lindiwe.khumalo@yourbrand.test", "Lindiwe", "Khumalo")
C1_LEARNER = PersonSpec("C1 learner", "carla.botha@yourbrand.test", "Carla", "Botha")
EDUCATOR = PersonSpec("E", "esi.mensah@yourbrand.test", "Esi", "Mensah")
C1_NAME = "Aviation Safety Spring Intake"
C2_NAME = "Aviation Safety Winter Intake"


# Older than the oldest sitting the seed backdates (30 days).
FORMS_BUILT_DAYS_AGO = 40


def _file_path(*parts: str, root: str = FILE_PATH_ROOT) -> str:
    """A plausible source-file path; the admin requires one to save a row."""
    return "/".join([root, *parts])


def _create_form(spec: FormSpec, site: Site, source_commit: str = "") -> Form:
    form = cast(
        Form,
        FormFactory(
            title=spec.title,
            slug=spec.slug,
            strategy=spec.strategy,
            file_path=_file_path(spec.slug, "form.md", root=spec.file_path_root),
            quiz_pass_percentage=spec.quiz_pass_percentage,
            quiz_show_incorrect=spec.strategy == FormStrategy.QUIZ,
            shuffle_pages=spec.shuffle,
            shuffle_questions=spec.shuffle,
            shuffle_options=spec.shuffle,
            site=site,
        ),
    )
    for page_order, page_spec in enumerate(spec.pages, start=1):
        page_slug = f"{spec.slug}-page-{page_order}"
        page = cast(
            FormPage,
            FormPageFactory(
                form=form,
                title=page_spec.title,
                slug=page_slug,
                file_path=_file_path(
                    spec.slug, f"{page_slug}.md", root=spec.file_path_root
                ),
                order=page_order,
                site=site,
            ),
        )
        child_order = 1
        if page_spec.content:
            FormContentFactory(
                form_page=page,
                content=page_spec.content,
                file_path=_file_path(
                    spec.slug, page_slug, "content-1.md", root=spec.file_path_root
                ),
                order=child_order,
                site=site,
            )
            child_order += 1
        for question_spec in page_spec.questions:
            question = cast(
                FormQuestion,
                FormQuestionFactory(
                    form_page=page,
                    question=question_spec.text,
                    type=question_spec.type,
                    required=question_spec.required,
                    file_path=_file_path(
                        spec.slug,
                        page_slug,
                        f"{question_spec.slot}.md",
                        root=spec.file_path_root,
                    ),
                    order=child_order,
                    site=site,
                ),
            )
            child_order += 1
            for option_order, option_spec in enumerate(question_spec.options):
                QuestionOptionFactory(
                    question=question,
                    text=option_spec.text,
                    value=str(option_order + 1),
                    order=option_order,
                    correct=(
                        option_spec.correct
                        if spec.strategy == FormStrategy.QUIZ
                        else None
                    ),
                    site=site,
                )
            save_question_version(question, list(question.options.all()), source_commit)
    return form


def _build_form(spec: FormSpec, site: Site, source_commit: str = "") -> BuiltForm:
    """Create the form from its spec, or return the existing one by slug."""
    form: Form | None = Form.objects.filter(slug=spec.slug, site=site).first()
    if form is None:
        form = _create_form(spec, site, source_commit)
    else:
        save_missing_question_versions(form, source_commit)
    by_text = {q.question: q for q in FormQuestion.objects.filter(form_page__form=form)}
    questions = {
        question_spec.slot: by_text[question_spec.text]
        for page_spec in spec.pages
        for question_spec in page_spec.questions
        if question_spec.text in by_text
    }
    return BuiltForm(form=form, questions=questions)


def _get_or_create_course(site: Site) -> Course:
    existing: Course | None = Course.objects.filter(slug=COURSE_SLUG, site=site).first()
    if existing is not None:
        return existing
    return cast(
        Course,
        CourseFactory(
            title=COURSE_TITLE,
            slug=COURSE_SLUG,
            description="Flight safety for new pilots: instruments, weather, radio calls and airspace.",
            file_path=_file_path("courses", f"{COURSE_SLUG}.md"),
            site=site,
        ),
    )


def _place_forms(course: Course, forms: list[Form], site: Site) -> None:
    placed = {item.child_id for item in course.items.all()}
    for order, form in enumerate(forms):
        if form.pk not in placed:
            ContentCollectionItemFactory(
                collection_object=course, child_object=form, order=order, site=site
            )


def _ensure_cohort(site: Site, organisation: Organisation, name: str) -> Cohort:
    existing: Cohort | None = Cohort.objects.filter(
        name=name, site=site, organisation=organisation
    ).first()
    if existing is not None:
        return existing
    return cast(Cohort, CohortFactory(name=name, site=site, organisation=organisation))


def _register_individually(
    user: User, organisation: Organisation, course: Course, site: Site
) -> None:
    learner = cast(
        Learner, LearnerFactory(user=user, organisation=organisation, site=site)
    )
    if not LearnerCourseRegistration.objects.filter(
        learner=learner, course=course, site=site
    ).exists():
        LearnerCourseRegistrationFactory(learner=learner, course=course, site=site)


def _differs_everywhere(form: Form) -> Callable[[ServedPaper], bool]:
    """True for a paper whose every shuffleable order differs from authored."""
    pages = list(form.pages.order_by("order"))
    page_ids = [str(page.id) for page in pages]
    children = {str(page.id): [str(c.id) for c in page.children()] for page in pages}
    options = {
        str(question.id): [str(o.id) for o in question.options.order_by("order")]
        for question in FormQuestion.objects.filter(form_page__form=form)
    }

    def wanted(paper: ServedPaper) -> bool:
        if len(page_ids) > 1 and [p["id"] for p in paper["pages"]] == page_ids:
            return False
        for page in paper["pages"]:
            authored = children[page["id"]]
            if len(authored) > 1 and page["children"] == authored:
                return False
        return all(
            len(options[question_id]) <= 1 or served != options[question_id]
            for question_id, served in paper["options"].items()
        )

    return wanted


def _write_served_paper(
    sitting: FormProgress, wanted: Callable[[ServedPaper], bool] | None
) -> None:
    """Serve the sitting a paper built by the product's own shuffler.

    With `wanted`, keep building until a paper satisfies it, so QA sees an
    order that visibly differs from the authored one.
    """
    paper = build_served_paper(sitting.form)
    if wanted is not None:
        for _ in range(SERVED_PAPER_TRIES):
            if wanted(paper):
                break
            paper = build_served_paper(sitting.form)
        else:
            raise click.ClickException(
                f"No served paper of '{sitting.form.title}' met the wanted order."
            )
    FormProgress.objects.filter(pk=sitting.pk, served_paper__isnull=True).update(
        served_paper=paper
    )
    sitting.refresh_from_db()


def _answer(
    sitting: FormProgress, built: BuiltForm, plan: AnswerPlan, site: Site
) -> None:
    versions = latest_versions(built.questions[slot].pk for slot in plan)
    for slot, value in plan.items():
        question = built.questions[slot]
        answer = cast(
            QuestionAnswer,
            QuestionAnswerFactory(
                form_progress=sitting,
                question=question,
                question_version=versions.get(question.pk),
                site=site,
            ),
        )
        if isinstance(value, str):
            answer.text_answer = value
            answer.save(update_fields=["text_answer"])
        else:
            answer.selected_options.set([built.option(slot, text) for text in value])


def _page_id(sitting: FormProgress, form: Form, *, last: bool) -> str:
    """The first or last page the sitting was served (authored order without a paper)."""
    if sitting.served_paper:
        paper = cast(ServedPaper, sitting.served_paper)
        return paper["pages"][-1 if last else 0]["id"]
    pages = list(form.pages.order_by("order"))
    return str(pages[-1 if last else 0].pk)


def _sit(
    user: User,
    course: Course,
    built: BuiltForm,
    plan: AnswerPlan,
    site: Site,
    *,
    started_days_ago: float,
    complete: bool = True,
    differs: bool = False,
    disturbance_kind: DisturbanceKind | None = None,
) -> FormProgress:
    """One sitting of `built` in the learner's course record, through the
    product's own attempt, serving and completion code, then backdated."""
    record = _record_for(user, course)
    sitting = get_or_create_incomplete(record, _collection_item_for(course, built.form))
    if built.form.strategy == FormStrategy.QUIZ:
        _write_served_paper(
            sitting, _differs_everywhere(built.form) if differs else None
        )
    _answer(sitting, built, plan, site)
    started = timezone.now() - timedelta(days=started_days_ago)
    if not complete:
        # start_time is auto_now_add, so backdating goes through the queryset.
        FormProgress.objects.filter(pk=sitting.pk).update(
            start_time=started,
            furthest_page_id=_page_id(sitting, built.form, last=False),
        )
        sitting.refresh_from_db()
        return sitting
    if disturbance_kind is None:
        sitting.complete()
    else:
        sitting.complete(
            CompletionReason.DISTURBED_FAIL,
            disturbance_kind=disturbance_kind,
            disturbed_at=timezone.now(),
        )
    sitting.refresh_from_db()
    completed = started + timedelta(minutes=12)
    FormProgress.objects.filter(pk=sitting.pk).update(
        start_time=started,
        completed_time=completed,
        disturbed_at=None if disturbance_kind is None else completed,
        furthest_page_id=_page_id(sitting, built.form, last=True),
    )
    sitting.refresh_from_db()
    return sitting


def _sittings_of(user: User, course: Course) -> list[FormProgress]:
    return list(
        FormProgress.objects.filter(
            course_attempt__course_progress__learner__user=user,
            course_attempt__course_progress__course=course,
        )
        .select_related("form")
        .order_by("start_time")
    )


def _has_sittings(user: User, course: Course) -> bool:
    return CourseFormAttempt.objects.filter(
        course_progress__learner__user=user, course_progress__course=course
    ).exists()


def _seed_l1(
    user: User, course: Course, forms: dict[str, BuiltForm], site: Site
) -> None:
    quiz_a = forms["A"]
    for plan, days_ago in (
        (QUIZ_A_FAIL, 10),
        (QUIZ_A_PASS, 7),
        (QUIZ_A_UNANSWERED, 3),
    ):
        _sit(user, course, quiz_a, plan, site, started_days_ago=days_ago, differs=True)
    _sit(
        user,
        course,
        quiz_a,
        QUIZ_A_IN_PROGRESS,
        site,
        started_days_ago=0.05,
        complete=False,
        differs=True,
    )

    legacy = _sit(user, course, forms["B"], QUIZ_B_ANSWERS, site, started_days_ago=30)
    # A sitting finished before served papers and the asked record existed.
    FormProgress.objects.filter(pk=legacy.pk).update(served_paper=None, asked=None)

    _sit(user, course, forms["C"], QUIZ_C_ANSWERS, site, started_days_ago=5)
    changed = forms["C"].questions[QUIZ_C_CHANGED_SLOT]
    changed.options.filter(text=QUIZ_C_OLD_CORRECT).update(correct=False)
    changed.options.filter(text=QUIZ_C_NEW_CORRECT).update(correct=True)

    _sit(user, course, forms["D"], QUIZ_D_ANSWERS, site, started_days_ago=4)
    # A versioned question cannot be deleted; a content save retires one that left
    # the source, which is what the sitting's served paper then points at.
    removed = forms["D"].questions.pop(QUIZ_D_DELETED_SLOT)
    removed.retired_at = timezone.now()
    removed.save(update_fields=["retired_at"])

    _sit(user, course, forms["S"], SURVEY_ANSWERS, site, started_days_ago=2)


def _seed_l4(
    user: User, course: Course, forms: dict[str, BuiltForm], site: Site
) -> None:
    _sit(
        user,
        course,
        forms["E"],
        QUIZ_E_ANSWERS,
        site,
        started_days_ago=3,
        disturbance_kind=DisturbanceKind.AWAY,
    )
    # A content block, not a question: an answered question is PROTECTed, and a
    # retired one still shows on the paper.
    FormContent.objects.filter(form_page__form=forms["E"].form).delete()

    unrecorded = _sit(
        user, course, forms["F"], QUIZ_F_ANSWERS, site, started_days_ago=2
    )
    FormProgress.objects.filter(pk=unrecorded.pk).update(
        served_paper=None, asked=None, quiz_pass_percentage=None
    )
    changed = forms["F"].questions[QUIZ_F_CHANGED_SLOT]
    changed.options.filter(text=QUIZ_F_OLD_CORRECT).update(correct=False)
    changed.options.filter(text=QUIZ_F_NEW_CORRECT).update(correct=True)

    _sit(user, course, forms["G"], QUIZ_G_ANSWERS, site, started_days_ago=1)
    Form.objects.filter(pk=forms["G"].form.pk).update(
        quiz_pass_percentage=QUIZ_G_NEW_PASS_MARK
    )


@click.command()
@seed_site_name_option(help="Site name to create the data on.")
def command(site_name: str) -> None:
    """Seed the attempt-review browser-QA course, quizzes, learners and sittings."""
    site = _get_site(site_name)
    _pin_current_site(site)
    with _site_context(site):
        _seed_and_report(site)


def _build_forms_before_the_sittings(site: Site) -> dict[str, BuiltForm]:
    """Build the forms with the clock set back past the oldest sitting, so each
    saved question version predates every attempt that answers it.

    A saved version is immutable (a database trigger refuses any update) and its
    saved_at is set on insert, so the only way to date it earlier is to insert
    it earlier.
    """
    built_at = timezone.now() - timedelta(days=FORMS_BUILT_DAYS_AGO)
    with mock.patch.object(timezone, "now", return_value=built_at):
        return {
            "A": _build_form(QUIZ_A, site, SOURCE_COMMIT),
            "B": _build_form(QUIZ_B, site, SOURCE_COMMIT),
            "C": _build_form(QUIZ_C, site, SOURCE_COMMIT),
            "D": _build_form(QUIZ_D, site, SOURCE_COMMIT),
            "S": _build_form(SURVEY, site, SOURCE_COMMIT),
            "E": _build_form(QUIZ_E, site, SOURCE_COMMIT),
            "F": _build_form(QUIZ_F, site, SOURCE_COMMIT),
            "G": _build_form(QUIZ_G, site, SOURCE_COMMIT),
        }


def _seed_and_report(site: Site) -> None:
    first_org = ensure_your_brand_organisation(site)
    second_org = ensure_northwind_logistics(site)
    admin = User.objects.get(email=ADMIN_EMAIL)
    for organisation in (first_org, second_org):
        assign_object_role(admin, organisation, "organisation_admin", assigned_by=admin)

    forms = _build_forms_before_the_sittings(site)
    course = _get_or_create_course(site)
    _place_forms(course, [built.form for built in forms.values()], site)
    course = Course.objects.get(pk=course.pk)

    users: dict[str, User] = {}
    for spec in (L1, L2, L3, L4, C1_LEARNER, EDUCATOR):
        users[spec.label], _created = _get_or_create_user(
            site, spec.email, spec.first_name, spec.last_name
        )

    _register_individually(users[L2.label], second_org, course, site)
    c1 = _ensure_cohort(site, first_org, C1_NAME)
    c2 = _ensure_cohort(site, first_org, C2_NAME)
    for cohort, spec in ((c1, C1_LEARNER), (c2, L3)):
        _register_cohort(cohort, course, site)
        _add_member(users[spec.label], cohort, site)
    _add_member(users[L1.label], c1, site)
    _add_member(users[L4.label], c1, site)
    assign_object_role(users[EDUCATOR.label], c1, "cohort_viewer", assigned_by=admin)

    if not _has_sittings(users[L1.label], course):
        _seed_l1(users[L1.label], course, forms, site)
    if not _has_sittings(users[L4.label], course):
        _seed_l4(users[L4.label], course, forms, site)
    for spec in (L2, L3, C1_LEARNER):
        if not _has_sittings(users[spec.label], course):
            _sit(
                users[spec.label],
                course,
                forms["A"],
                QUIZ_A_PASS,
                site,
                started_days_ago=6,
            )

    _report(site, (first_org, second_org), course, forms, users, (c1, c2))


def _verdict(sitting: FormProgress) -> str:
    if sitting.completed_time is None:
        return "IN PROGRESS"
    if sitting.form.strategy != FormStrategy.QUIZ:
        return "completed (non-quiz)"
    try:
        percentage = sitting.quiz_percentage()
    except ValueError:
        return f"scores={sitting.scores}"
    if sitting.form.quiz_pass_percentage is None:
        verdict = "no pass mark"
    else:
        verdict = "PASS" if sitting.passed() else "FAIL"
    scores = sitting.scores or {}
    return f"{scores['score']}/{scores['max_score']} = {percentage}% {verdict}"


def _print_served_paper(sitting: FormProgress) -> None:
    paper = sitting.served_paper
    if not paper:
        click.echo("    served_paper: null")
        return
    answers = {
        answer.question_id: answer
        for answer in sitting.answers.prefetch_related("selected_options")
    }
    for number, page in enumerate(paper["pages"], start=1):
        form_page = FormPage.objects.get(pk=page["id"])
        click.echo(
            f"    Served page {number}: '{form_page.title}' (authored {form_page.order})"
        )
        for child_id in page["children"]:
            question: FormQuestion | None = FormQuestion.objects.filter(
                pk=child_id
            ).first()
            if question is None:
                content: FormContent | None = FormContent.objects.filter(
                    pk=child_id
                ).first()
                click.echo(
                    f"      [content] {content.content if content else '(deleted)'}"
                )
                continue
            answer = answers.get(question.id)
            click.echo(f"      [{question.type}] {question.question}")
            if not paper["options"].get(child_id):
                typed = answer.text_answer if answer else "(unanswered)"
                click.echo(f"        typed: {typed}")
                continue
            chosen = (
                {option.id for option in answer.selected_options.all()}
                if answer
                else set()
            )
            for option_id in paper["options"][child_id]:
                option = QuestionOption.objects.get(pk=option_id)
                marks = [
                    mark
                    for mark, on in (
                        ("SELECTED", option.id in chosen),
                        ("CORRECT", option.correct is True),
                    )
                    if on
                ]
                click.echo(f"        - {option.text}  {' '.join(marks)}")
            if answer is None:
                click.echo("        (unanswered)")


def _report(
    site: Site,
    organisations: tuple[Organisation, Organisation],
    course: Course,
    forms: dict[str, BuiltForm],
    users: dict[str, User],
    cohorts: tuple[Cohort, Cohort],
) -> None:
    click.secho("\n--- Attempt review data ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    for label, organisation in zip(("First", "Second"), organisations, strict=True):
        click.echo(
            f"{label} organisation: {organisation.name} slug={organisation.slug} "
            f"/educator/organisations/{organisation.slug}/"
        )
    click.echo(f"Course: '{course.title}' slug={course.slug} pk={course.pk}")
    for built in forms.values():
        index = _item_index(course, built.form)
        click.echo(
            f"  item {index} /courses/{course.slug}/{index}/: '{built.form.title}' "
            f"pk={built.form.pk} strategy={built.form.strategy} "
            f"pass%={built.form.quiz_pass_percentage}"
        )
    for name, cohort in zip(("C1", "C2"), cohorts, strict=True):
        click.echo(f"Cohort {name}: '{cohort.name}' pk={cohort.pk}")
    for label, user in users.items():
        learners = Learner.objects.filter(user=user).select_related("organisation")
        learner_pks = ", ".join(
            f"{learner.pk} ({learner.organisation.slug})" for learner in learners
        )
        click.secho(
            f"\n{label}: {user.display_name} | {user.email} / {user.email} | "
            f"user pk={user.pk} | learner pk={learner_pks or '-'}",
            fg="green",
        )
        for sitting in _sittings_of(user, course):
            click.echo(
                f"  sitting {sitting.pk}  '{sitting.form.title}'  "
                f"started={sitting.start_time:%Y-%m-%d %H:%M}  {_verdict(sitting)}  "
                f"served_paper={'yes' if sitting.served_paper else 'null'}  "
                f"asked={'yes' if sitting.asked else 'null'}"
            )
    completed_quiz_a = [
        sitting
        for sitting in _sittings_of(users[L1.label], course)
        if sitting.form_id == forms["A"].form.pk and sitting.completed_time
    ]
    for number, sitting in enumerate(completed_quiz_a, start=1):
        click.secho(
            f"\nL1 Quiz A attempt {number} ({sitting.pk}) served paper:", fg="cyan"
        )
        _print_served_paper(sitting)
