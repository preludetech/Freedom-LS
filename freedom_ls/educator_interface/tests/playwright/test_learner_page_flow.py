"""The educator's learner journeys: reading a learner's courses down to one quiz
attempt, and managing a learner from their page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.core.files.base import ContentFile
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.profile_picture_samples import png_bytes
from freedom_ls.comms.factories import ConversationFactory, MessageFactory
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import AutoExitFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import (
    form_progress,
    quiz_form,
    topic_progress,
)
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_canvas_holds_only_boxes,
    assert_no_horizontal_overflow,
)

from .helpers import (
    assert_no_overflow_at_every_viewport,
    interface_url,
    named_failures,
)

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


@dataclass
class _Quiz:
    form: Form
    page: FormPage
    question: FormQuestion
    right: QuestionOption
    wrong: QuestionOption


@dataclass
class _AlgebraForms:
    unit: _Quiz
    spent: Form
    waiting: Form
    intake: Form
    name_question: FormQuestion
    colour_question: FormQuestion
    red: QuestionOption


def _quiz_with_a_question(course: Course, title: str) -> _Quiz:
    quiz = quiz_form(title, 50)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    page = cast(FormPage, FormPageFactory(form=quiz, order=1))
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page,
            question="What is two plus two?",
            order=1,
            type="multiple_choice",
        ),
    )
    right = cast(
        QuestionOption,
        QuestionOptionFactory(question=question, text="Four", correct=True, order=0),
    )
    wrong = cast(
        QuestionOption,
        QuestionOptionFactory(question=question, text="Five", correct=False, order=1),
    )
    return _Quiz(quiz, page, question, right, wrong)


def _algebra_forms(course: Course) -> _AlgebraForms:
    unit = _quiz_with_a_question(course, "Unit quiz")
    spent = quiz_form("Spent quiz", 50)
    ContentCollectionItemFactory(collection_object=course, child_object=spent, order=1)
    Form.objects.filter(pk=spent.pk).update(max_attempts=1)
    waiting = quiz_form("Waiting quiz", 50)
    ContentCollectionItemFactory(
        collection_object=course, child_object=waiting, order=2
    )
    Form.objects.filter(pk=waiting.pk).update(max_attempts=3, retry_wait_minutes=[60])
    intake = cast(
        Form, FormFactory(title="Intake form", strategy=FormStrategy.UNSCORED)
    )
    ContentCollectionItemFactory(collection_object=course, child_object=intake, order=3)
    intake_page = FormPageFactory(form=intake, order=1)
    name_question = FormQuestionFactory(
        form_page=intake_page, question="What is your name?", order=1, type="short_text"
    )
    colour_question = FormQuestionFactory(
        form_page=intake_page,
        question="Favourite colour?",
        order=2,
        type="multiple_choice",
    )
    FormQuestionFactory(
        form_page=intake_page, question="Anything else?", order=3, type="long_text"
    )
    red = QuestionOptionFactory(question=colour_question, text="Red", order=1)
    QuestionOptionFactory(question=colour_question, text="Blue", order=2)
    return _AlgebraForms(
        unit,
        spent,
        waiting,
        intake,
        cast(FormQuestion, name_question),
        cast(FormQuestion, colour_question),
        cast(QuestionOption, red),
    )


def _sit_the_algebra_forms(record: CourseProgress, forms: _AlgebraForms) -> None:
    """One sitting of each form, the spent quiz's only one, and an automatic exit."""
    for quiz, score in ((forms.unit.form, 1), (forms.spent, 0), (forms.waiting, 0)):
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": score, "max_score": 2},
        )
    AutoExitFactory(
        course_progress=record,
        collection_item__collection_object=record.course,
        collection_item__child_object=TopicFactory(title="Start here"),
    )
    intake_sitting = form_progress(record, forms.intake, completed_time=timezone.now())
    QuestionAnswerFactory(
        form_progress=intake_sitting, question=forms.name_question, text_answer="Ada"
    )
    colour_answer = QuestionAnswerFactory(
        form_progress=intake_sitting, question=forms.colour_question
    )
    colour_answer.selected_options.add(forms.red)


def _sit_a_one_quiz_course(learner: Learner, title: str) -> None:
    """A course holding one quiz, sat once with its served paper recorded."""
    course = CourseFactory(title=title)
    quiz = _quiz_with_a_question(course, "Lab quiz")
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    # The commit hooks of a transaction=True test have already minted the record.
    record = CourseProgress.objects.get(learner=learner, course=course)
    sitting = form_progress(
        record,
        quiz.form,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
        served_paper=served_paper_of(
            [(quiz.page, [quiz.question])],
            {quiz.question: [quiz.right, quiz.wrong]},
        ),
    )
    answer = QuestionAnswerFactory(form_progress=sitting, question=quiz.question)
    answer.selected_options.add(quiz.right)


def _check_opening_a_learner_and_their_courses_tab(
    page: Page,
    live_server: LiveServer,
    organisation: Organisation,
    learner: Learner,
    educator: User,
) -> None:
    """The sidebar shows the educator's profile picture, then their initials once
    the file is gone, and no page on the way overflows or puts anything but boxes
    on the canvas."""
    page.goto(interface_url(live_server, organisation.slug, "learners"))
    list_url = page.url
    expect(page.locator("#sidebar-user img[data-profile-picture]")).to_be_visible()
    page.get_by_role("link", name="Ada Lovelace").first.click()

    expect(page.locator("#instance-title")).to_have_text("Ada Lovelace")
    expect(page.get_by_text("ada@example.com").first).to_be_visible()
    page.locator("#main-content").get_by_role(
        "link", name="Courses", exact=True
    ).click()
    expect(page.get_by_text("Algebra").locator("visible=true")).to_be_visible()
    expect(
        page.get_by_text("Nothing completed yet").locator("visible=true")
    ).to_be_visible()
    learner_url = page.url

    stored = educator.profile_picture
    stored.storage.delete(stored.name)
    page.reload()
    sidebar_user = page.locator("#sidebar-user")
    expect(
        sidebar_user.first.get_by_text(educator.initials, exact=True)
    ).to_be_visible()
    expect(sidebar_user.locator("img[data-profile-picture]")).to_have_count(0)

    overview_url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}"
    )
    for name, url in (
        ("learners list", list_url),
        ("Courses tab", learner_url),
        ("Overview tab", overview_url),
    ):
        page.goto(url)
        for viewport in QA_VIEWPORTS:
            page.set_viewport_size(viewport)
            with named_failures(f"{name} at {viewport['width']}px"):
                assert_no_horizontal_overflow(page)
                assert_canvas_holds_only_boxes(page)


def _check_the_courses_tab_rows_keep_to_one_button(page: Page, url: str) -> None:
    """A table at 1440, and cards at 768, on a phone and beside an open quick view;
    only the inactive row has a button."""
    main = page.locator("#main-content")
    table = main.get_by_role("table")
    cards = main.locator("ul[data-row-cards]")

    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(url)
    expect(table, "table hidden at 1440px").to_be_visible()
    expect(cards, "cards shown at 1440px without the quick view").to_be_hidden()
    expect(table.get_by_role("link", name="Deactivate Algebra")).to_have_count(0)
    expect(table.get_by_role("link", name="Reactivate Biology")).to_be_visible()
    assert_no_horizontal_overflow(page)
    assert_canvas_holds_only_boxes(page)

    main.get_by_role("row").filter(has_text="Algebra").locator(
        "[hx-get*='__quick-view']"
    ).click()
    expect(page.get_by_text("Quick view", exact=True)).to_be_visible()
    expect(cards, "cards hidden beside the quick view").to_be_visible()
    expect(table, "table shown beside the quick view").to_be_hidden()
    expect(cards.get_by_role("link", name="Deactivate Algebra")).to_have_count(0)
    expect(cards.get_by_role("link", name="Reactivate Biology")).to_be_visible()
    assert_no_horizontal_overflow(page)
    assert_canvas_holds_only_boxes(page)

    # Loading again closes the quick view.
    page.set_viewport_size({"width": 768, "height": 1024})
    page.goto(url)
    for viewport in ({"width": 768, "height": 1024}, QA_VIEWPORTS[0]):
        page.set_viewport_size(viewport)
        with named_failures(f"{viewport['width']}px"):
            expect(cards, "cards hidden").to_be_visible()
            expect(table, "table shown").to_be_hidden()
            expect(cards.get_by_role("link", name="Deactivate Algebra")).to_have_count(
                0
            )
            expect(cards.get_by_role("link", name="Reactivate Biology")).to_be_visible()
            assert_no_horizontal_overflow(page)
            assert_canvas_holds_only_boxes(page)


def _check_the_learner_course_page_with_a_quiz_open(page: Page, url: str) -> None:
    """The page and the answers of its unscored form, at every QA viewport."""
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        with named_failures(f"{viewport['width']}px"):
            # Each pass leaves a quiz open and another page on screen.
            page.goto(url)
            expect(page.locator("#instance-title")).to_have_text("Algebra")
            # The deadline panels above also hold dates, so find this panel by
            # its table.
            expect(
                page.locator("#learner_course_auto_exits-table")
                .get_by_text("Algebra - Start here")
                .locator("visible=true"),
                "the automatic exit's page",
            ).to_have_count(1)
            # The Figures panel flags the same label, so look inside the Quiz
            # results.
            quiz_results = page.locator("#learner_course_quizzes-table")
            expect(
                quiz_results.get_by_text("No attempts left", exact=True).locator(
                    "visible=true"
                ),
                "the spent quiz's badge",
            ).to_have_count(1)
            expect(
                quiz_results.get_by_text("Next attempt opens").locator("visible=true"),
                "the waiting quiz's opening time",
            ).to_have_count(1)
            # The table and the card list both hold the quiz; one is hidden.
            attempt = page.get_by_text("Attempt 1", exact=True).locator("visible=true")
            expect(attempt).to_have_count(0)
            page.get_by_role("button", name="Unit quiz").locator("visible=true").click()
            expect(attempt).to_be_visible()
            assert_canvas_holds_only_boxes(page)
            assert_no_horizontal_overflow(page)
            # The deadline panels name the form too, so look only in the answers table.
            page.locator("#learner_course_form_answers-table").get_by_role(
                "link", name="Intake form"
            ).locator("visible=true").click()
            expect(page.locator("#instance-title")).to_have_text("Intake form")
            expect(
                page.get_by_text("2. Favourite colour?"), "the answers"
            ).to_be_visible()
            expect(page.get_by_text("1. What is your name?")).to_be_visible()
            assert_no_horizontal_overflow(page)


def _check_the_marks_move_under_the_option_text_on_a_phone(page: Page) -> None:
    """A fixed right-hand column of marks on a phone would squeeze the option
    text of a row carrying both into a few words per line."""
    option_row = page.get_by_test_id("answer-option").filter(has_text="Four")
    option_text = option_row.get_by_text("Four", exact=True)
    marks = option_row.get_by_text("Learner's answer")
    page.set_viewport_size(QA_VIEWPORTS[0])
    text_box = option_text.bounding_box()
    marks_box = marks.bounding_box()
    assert text_box is not None
    assert marks_box is not None
    assert marks_box["y"] >= text_box["y"] + text_box["height"], (
        "marks sit beside the option text on a phone instead of under it"
    )
    page.set_viewport_size({"width": 1280, "height": 800})
    text_box = option_text.bounding_box()
    marks_box = marks.bounding_box()
    assert text_box is not None
    assert marks_box is not None
    assert marks_box["y"] < text_box["y"] + text_box["height"], (
        "marks no longer sit beside the option text on a wide screen"
    )


def _check_an_attempt_opens_to_its_paper_and_back(
    page: Page, courses_url: str, course_title: str
) -> None:
    """The course name opens the learner course page, an attempt under its quiz
    opens the quick view with the score, and the back links lead to the Courses
    tab again."""
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(courses_url)
    page.get_by_role("link", name=course_title, exact=True).locator(
        "visible=true"
    ).click()
    expect(page.locator("#instance-title")).to_have_text(course_title)
    page.get_by_role("button", name="Lab quiz").locator("visible=true").click()
    quick_view = page.locator("#quick-view")
    attempt_link = (
        page.get_by_role("link", name="Attempt 1 of Lab quiz")
        .locator("visible=true")
        .first
    )
    attempt_link.click()
    expect(quick_view.get_by_text("1/2").first).to_be_visible()
    # The open quick view narrows the table into cards; the quiz stays open
    # with the selected attempt listed under it.
    expect(
        page.get_by_role("button", name="Lab quiz").locator("visible=true")
    ).to_have_attribute("aria-expanded", "true")
    expect(attempt_link).to_be_visible()

    page.set_viewport_size(QA_VIEWPORTS[0])
    assert_no_horizontal_overflow(page)
    # A phone shows the quizzes as cards, which carry the quiz's open state.
    expect(
        page.get_by_role("button", name="Lab quiz").locator("visible=true")
    ).to_have_attribute("aria-expanded", "true")
    # An attempt trigger at its text height is too small to tap on a phone.
    box = (
        page.get_by_role("link", name="Attempt 1 of Lab quiz")
        .locator("visible=true")
        .first.bounding_box()
    )
    assert box is not None
    size = f"{box['width']}x{box['height']}"
    assert box["width"] >= 44, f"attempt trigger is {size} on a phone"
    assert box["height"] >= 44, f"attempt trigger is {size} on a phone"
    page.set_viewport_size({"width": 1280, "height": 800})

    expect(quick_view.get_by_role("link", name="Open full review")).to_have_count(0)
    page.locator("#quick-view-open").click()
    expect(page.get_by_role("heading", name="Lab quiz, attempt 1")).to_be_visible()
    # Focusing the attempt number as the drawer closes would scroll the page
    # and put the back link under the sticky header.
    back_link = page.get_by_role("link", name=f"Back to {course_title}")
    expect(back_link).to_be_in_viewport()
    assert page.evaluate("window.scrollY") == 0, "the review opens scrolled down"
    expect(page.get_by_text("What is two plus two?")).to_be_visible()
    expect(page.get_by_text("Learner's answer").first).to_be_visible()
    expect(page.get_by_text("Correct answer").first).to_be_visible()
    _check_the_marks_move_under_the_option_text_on_a_phone(page)

    back_link.click()
    expect(page.locator("#instance-title")).to_have_text(course_title)
    expect(page.get_by_text("Quiz results")).to_be_visible()
    page.get_by_role("link", name="Back to Ada Lovelace").click()
    expect(page.locator("#instance-title")).to_have_text("Ada Lovelace")
    expect(
        page.get_by_text("1 of 1", exact=True).locator("visible=true")
    ).to_be_visible()


def _check_pausing_from_the_quick_view_updates_the_drawer_and_the_row(
    page: Page,
) -> None:
    """Starts on the Courses tab."""
    page.set_viewport_size({"width": 1440, "height": 900})
    main = page.locator("#main-content")
    quick_view = page.locator("#quick-view")
    modal = page.locator("#app-modal")

    main.get_by_role("row").filter(has_text="Algebra").locator(
        "[hx-get*='__quick-view']"
    ).click()
    quick_view.get_by_role("link", name="Pause course", exact=True).click()
    modal.get_by_role("button", name="Pause course", exact=True).click()

    expect(modal).to_be_hidden()
    expect(
        quick_view.get_by_role("link", name="Resume course", exact=True)
    ).to_be_visible()
    expect(
        quick_view.get_by_role("link", name="Pause course", exact=True)
    ).to_have_count(0)
    # The open drawer narrows the table into cards.
    expect(
        main.locator("ul[data-row-cards] > li")
        .filter(has_text="Algebra")
        .get_by_text("Paused", exact=True)
    ).to_be_visible()


def test_an_educator_reads_a_learners_courses_down_to_an_attempt(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="ada@example.com",
    )
    algebra = CourseFactory(title="Algebra")
    forms = _algebra_forms(algebra)
    LearnerCourseRegistrationFactory(learner=learner, course=algebra)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    assign_role(grantor, educator_user, "question_bank_viewer", organisation)
    educator_user.profile_picture.save("me.png", ContentFile(png_bytes()), save=True)
    courses_url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )

    with named_failures("opening the learner"):
        _check_opening_a_learner_and_their_courses_tab(
            page, live_server, organisation, learner, educator_user
        )

    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Biology"), is_active=False
    )
    with named_failures("Courses tab rows"):
        _check_the_courses_tab_rows_keep_to_one_button(page, courses_url)

    # The commit hooks of a transaction=True test have already minted the record.
    record = CourseProgress.objects.get(learner=learner, course=algebra)
    _sit_the_algebra_forms(record, forms)
    with named_failures("learner course page"):
        _check_the_learner_course_page_with_a_quiz_open(
            page,
            interface_url(
                live_server, organisation.slug, f"learner-courses/{record.pk}"
            ),
        )

    _sit_a_one_quiz_course(learner, "Chemistry")
    with named_failures("opening an attempt"):
        _check_an_attempt_opens_to_its_paper_and_back(page, courses_url, "Chemistry")

    # Last: pausing changes Algebra's registration.
    with named_failures("pausing from the quick view"):
        _check_pausing_from_the_quick_view_updates_the_drawer_and_the_row(page)


def _check_moving_between_cohorts_carries_progress(page: Page, url: str) -> None:
    page.goto(url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("link", name=re.compile(r"^Move from ")).first.click()
    modal.locator("select[name='destination']").select_option(label="Evening group")
    expect(modal.get_by_text("Algebra: continues at 40%")).to_be_visible()
    modal.get_by_role("button", name="Move", exact=True).click()

    expect(modal).to_be_hidden()
    expect(main.get_by_text("Evening group").first).to_be_visible()
    expect(main.get_by_text("Morning group")).to_have_count(0)
    main.get_by_role("link", name="Courses", exact=True).click()
    expect(
        main.get_by_text("1 of 2", exact=True).locator("visible=true")
    ).to_be_visible()


def _check_deactivating_records_a_long_reason(
    page: Page, settings_url: str, audit_log_url: str
) -> None:
    """The header shows the Inactive badge, and the reason reads in the History row
    detail, wrapped inside the table, and in the audit log as a table row and as
    a card on a phone."""
    reason = "abcdefghij" * 50
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(settings_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    header = page.locator("#instance-header")

    expect(header.get_by_text("Active", exact=True)).to_have_count(0)
    main.get_by_role("link", name="Deactivate", exact=True).first.click()
    modal.get_by_label("Reason (optional)").fill(reason)
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    # The header refreshes on the learner-changed event and shows the badge.
    expect(modal).to_be_hidden()
    expect(header.get_by_text("Inactive", exact=True)).to_be_visible()
    expect(main.get_by_text("Inactive", exact=True).first).to_be_visible()

    page.get_by_role("link", name="History", exact=True).click()
    history_row = main.get_by_role("row").filter(has_text="Learner deactivated")
    expect(history_row).to_have_count(1)
    toggle = history_row.get_by_role("button", name="More about", exact=False)
    toggle.focus()
    page.keyboard.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(main.locator("tr[data-row-detail]").get_by_text(reason)).to_be_visible()
    expect(toggle).to_be_focused()
    # A long unbroken reason wraps inside the row detail instead of
    # stretching the table past its scroll wrapper.
    table = main.get_by_role("table")
    assert table.evaluate("t => t.offsetWidth <= t.parentElement.clientWidth"), (
        "the History table is wider than its wrapper"
    )

    page.goto(audit_log_url)
    row = main.get_by_role("row").filter(has_text="Learner deactivated")
    expect(row.get_by_text("Ada Lovelace").first).to_be_visible()
    row.get_by_role("button", name="More about", exact=False).click()
    expect(main.locator("tr[data-row-detail]").get_by_text(reason)).to_be_visible()
    page.set_viewport_size({"width": 375, "height": 800})
    # A page loaded at phone width has every row closed.
    page.goto(audit_log_url)
    card = main.locator("li").filter(has_text="Learner deactivated")
    card_toggle = card.get_by_role("button", name="More about", exact=False)
    card_toggle.click()
    expect(card_toggle).to_have_attribute("aria-expanded", "true")
    expect(card.get_by_text(reason)).to_be_visible()
    assert_no_overflow_at_every_viewport(page, "audit log")


def _check_reactivating_clears_the_badge(page: Page, settings_url: str) -> None:
    page.goto(settings_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")

    main.get_by_role("link", name="Reactivate", exact=True).first.click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()

    expect(modal).to_be_hidden()
    expect(
        page.locator("#instance-header").get_by_text("Inactive", exact=True)
    ).to_have_count(0)
    expect(
        main.get_by_role("link", name="Deactivate", exact=True).first
    ).to_be_visible()


def _check_changing_a_pending_learners_email(page: Page, settings_url: str) -> None:
    """The header shows the new address without a reload."""
    page.goto(settings_url)
    modal = page.locator("#app-modal")
    header = page.locator("#instance-header")
    expect(header.get_by_text("typo@example.com")).to_be_visible()
    page.evaluate("window.notReloaded = true")

    page.get_by_role("link", name="Change email", exact=True).click()
    modal.get_by_label("Email").fill("right@example.com")
    modal.get_by_role("button", name="Change email", exact=True).click()

    expect(modal).to_be_hidden()
    expect(header.get_by_text("right@example.com")).to_be_visible()
    expect(page.locator("#toast-region-polite > *")).to_be_visible()
    assert page.evaluate("window.notReloaded"), "the page reloaded"


def _check_renaming_from_the_courses_tab(page: Page, courses_url: str) -> None:
    """On a computer and on a phone the heading and tab title change without a
    reload, and focus stays on Edit."""
    page.goto(courses_url)
    modal = page.locator("#app-modal")
    edit = page.get_by_role("link", name="Edit learner name")
    for viewport, first_name in (
        ({"width": 1280, "height": 800}, "Grace"),
        ({"width": 375, "height": 800}, "Augusta"),
    ):
        page.set_viewport_size(viewport)
        with named_failures(f"{viewport['width']}px"):
            edit.click()
            modal.get_by_label("First name").fill(first_name)
            modal.get_by_role("button", name="Save", exact=True).click()
            expect(modal).to_be_hidden()
            expect(page.locator("#instance-title")).to_have_text(
                f"{first_name} Lovelace"
            )
            expect(page).to_have_title(re.compile(rf"^{first_name} Lovelace — "))
            expect(edit).to_be_focused()
            assert_no_horizontal_overflow(page)


def test_an_admin_moves_deactivates_and_reactivates_a_learner(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    course = CourseFactory(title="Algebra")
    done_topic = TopicFactory()
    open_topic = TopicFactory()
    ContentCollectionItemFactory(
        collection_object=course, child_object=done_topic, order=0
    )
    ContentCollectionItemFactory(
        collection_object=course, child_object=open_topic, order=1
    )
    source = CohortFactory(organisation=organisation, name="Morning group")
    destination = CohortFactory(organisation=organisation, name="Evening group")
    CohortMembershipFactory(cohort=source, learner=learner)
    CohortCourseRegistrationFactory(cohort=source, course=course)
    CohortCourseRegistrationFactory(cohort=destination, course=course)
    # The commit hooks of a transaction=True test have already minted the record.
    CourseProgress.objects.filter(learner=learner, course=course).update(
        progress_percentage=40
    )
    topic_progress(
        CourseProgress.objects.get(learner=learner, course=course),
        done_topic,
        complete_time=timezone.now(),
    )
    # An account that is not set up yet, so its email can still be changed.
    pending = LearnerFactory(
        organisation=organisation,
        user__first_name="Alan",
        user__last_name="Turing",
        user__email="typo@example.com",
        user__last_login=None,
    )
    pending.user.set_unusable_password()
    pending.user.save(update_fields=["password"])
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    def learner_url(path: str) -> str:
        return interface_url(live_server, organisation.slug, f"learners/{path}")

    settings_url = learner_url(f"{learner.pk}/__tabs/settings")

    with named_failures("moving between cohorts"):
        _check_moving_between_cohorts_carries_progress(
            page, learner_url(f"{learner.pk}")
        )
    with named_failures("deactivating"):
        _check_deactivating_records_a_long_reason(
            page,
            settings_url,
            interface_url(live_server, organisation.slug, "audit-log"),
        )
    with named_failures("reactivating"):
        _check_reactivating_clears_the_badge(page, settings_url)
    with named_failures("changing a pending learner's email"):
        _check_changing_a_pending_learners_email(
            page, learner_url(f"{pending.pk}/__tabs/settings")
        )
    # Last: renaming changes the name the earlier steps look for.
    with named_failures("renaming"):
        _check_renaming_from_the_courses_tab(
            page, learner_url(f"{learner.pk}/__tabs/courses")
        )


def _check_the_dialog_holds_the_whole_conversation(page: Page) -> None:
    """The header, the thread and the footer all lie inside the open dialog, the
    dialog lies on the screen, and the messages are what scrolls."""
    dialog = page.locator("#app-modal")
    expect(dialog.get_by_role("log")).to_be_visible()
    # Below the sm breakpoint the dialog slides up into place.
    expect(dialog).to_have_css("transform", "none")
    screen = page.viewport_size
    assert screen is not None
    frame = dialog.bounding_box()
    title = dialog.locator("#app-modal-title").bounding_box()
    log = dialog.get_by_role("log")
    thread = log.bounding_box()
    footer = dialog.locator("#app-modal-body [data-modal-footer]").bounding_box()
    assert frame is not None
    assert title is not None
    assert thread is not None
    assert footer is not None
    bottom = frame["y"] + frame["height"]
    assert frame["y"] >= 0, "the dialog starts above the screen"
    assert bottom <= screen["height"] + 1, "the dialog ends below the screen"
    assert title["y"] >= frame["y"], "the title is cut off"
    assert footer["y"] + footer["height"] <= bottom + 0.5, "the footer is cut off"
    assert thread["y"] + thread["height"] <= footer["y"], (
        "the thread is under the footer"
    )
    assert frame["height"] >= screen["height"] * 0.8, "the dialog is short"
    assert log.evaluate("el => el.scrollHeight > el.clientHeight"), (
        "the messages do not scroll"
    )


def test_a_colleagues_conversation_dialog_fits_the_screen(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: User,
    settings: SettingsWrapper,
) -> None:
    """A long name wraps the dialog title on a phone, which used to push the
    footer's Close button out of the dialog and off a short screen."""
    settings.MESSAGING_ENABLED = True
    page = educator_logged_in_page
    organisation = OrganisationFactory()
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    learner = LearnerFactory(organisation=organisation)
    colleague = UserFactory(
        staff=True, first_name="Maximiliana", last_name="Featherstonehaugh-Ahmed"
    )
    assign_role(grantor, colleague, "organisation_admin", organisation)
    conversation = ConversationFactory(between=(colleague, learner.user))
    MessageFactory.create_batch(30, conversation=conversation, sender=colleague)

    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(
        interface_url(
            live_server, organisation.slug, f"learners/{learner.pk}/__tabs/messages"
        )
    )
    page.locator("#main-content [hx-get*='view_conversation']").click()
    for viewport in (
        {"width": 375, "height": 812},
        {"width": 375, "height": 667},
        *QA_VIEWPORTS[1:],
        {"width": 1280, "height": 700},
    ):
        page.set_viewport_size(viewport)
        with named_failures(f"{viewport['width']}x{viewport['height']}"):
            _check_the_dialog_holds_the_whole_conversation(page)
