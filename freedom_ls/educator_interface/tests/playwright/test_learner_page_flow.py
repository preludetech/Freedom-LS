"""The educator's learner journey: the learners list, a learner's page and its
Courses tab, with a layout check at every QA viewport."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import cast

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from django.contrib.auth.base_user import AbstractBaseUser
from django.core.files.base import ContentFile
from django.urls import reverse
from django.utils import timezone

from freedom_ls.accounts.tests.profile_picture_samples import png_bytes
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
    TopicFactory,
)
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    served_paper_of,
)
from freedom_ls.form_engine.models import (
    CompletionReason,
    DisturbanceKind,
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
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.learner_progress.factories import AutoExitFactory
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.organisations.factories import OrganisationFactory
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

from .helpers import interface_url

# transaction=True so the live server's own DB connection sees the fixture
# data this test's connection committed.
pytestmark = [pytest.mark.playwright, pytest.mark.django_db(transaction=True)]


def test_opening_a_learner_and_their_courses_tab(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """Opening a learner from the list shows their Courses tab; the sidebar
    shows the educator's profile picture, then their initials once the file
    is gone; and at every viewport the pages do not overflow, hold only boxes
    on the canvas, and the Overview tab has no Registrations heading."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="ada@example.com",
    )
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    educator_user.profile_picture.save("me.png", ContentFile(png_bytes()), save=True)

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

    stored = educator_user.profile_picture
    stored.storage.delete(stored.name)
    page.reload()
    sidebar_user = page.locator("#sidebar-user")
    expect(
        sidebar_user.first.get_by_text(educator_user.initials, exact=True)
    ).to_be_visible()
    expect(sidebar_user.locator("img[data-profile-picture]")).to_have_count(0)

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(list_url)
        assert_no_horizontal_overflow(page)
        page.goto(learner_url)
        assert_no_horizontal_overflow(page)

        assert_canvas_holds_only_boxes(page)

        page.goto(
            interface_url(live_server, organisation.slug, f"learners/{learner.pk}")
        )
        expect(
            page.get_by_role("heading", name="Registrations", exact=True),
            f"Registrations heading shown on Overview at {viewport['width']}px",
        ).to_have_count(0)
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)


def test_the_courses_tab_rows_keep_to_one_button_at_every_width(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The Courses tab is a table at 1440, and cards at 768, on a phone and
    beside an open quick view; only the inactive row has a button, and the page
    never scrolls sideways."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(organisation=organisation)
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Biology"), is_active=False
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )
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

    for viewport in ({"width": 768, "height": 1024}, QA_VIEWPORTS[0]):
        page.set_viewport_size(viewport)
        page.goto(url)
        expect(cards, f"cards hidden at {viewport['width']}px").to_be_visible()
        expect(table, f"table shown at {viewport['width']}px").to_be_hidden()
        expect(cards.get_by_role("link", name="Deactivate Algebra")).to_have_count(0)
        expect(cards.get_by_role("link", name="Reactivate Biology")).to_be_visible()
        assert_no_horizontal_overflow(page)
        assert_canvas_holds_only_boxes(page)


def test_pausing_from_the_courses_tabs_quick_view_updates_the_drawer_and_the_row(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(organisation=organisation)
    LearnerCourseRegistrationFactory(
        learner=learner, course=CourseFactory(title="Algebra")
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(
        interface_url(
            live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
        )
    )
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
        main.locator("ul[data-row-cards]").get_by_text("Paused", exact=True)
    ).to_be_visible()


def test_the_learner_course_page_fits_every_viewport_with_a_quiz_open(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(organisation=organisation)
    course = CourseFactory(title="Algebra")
    quiz = quiz_form("Unit quiz", 50)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    # The commit hooks of a transaction=True test have already minted the record.
    record = CourseProgress.objects.get(learner=learner, course=course)
    form_progress(
        record,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
    )
    spent = quiz_form("Spent quiz", 50)
    ContentCollectionItemFactory(collection_object=course, child_object=spent, order=1)
    Form.objects.filter(pk=spent.pk).update(max_attempts=1)
    form_progress(
        record,
        spent,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 2},
    )
    waiting = quiz_form("Waiting quiz", 50)
    ContentCollectionItemFactory(
        collection_object=course, child_object=waiting, order=2
    )
    Form.objects.filter(pk=waiting.pk).update(max_attempts=3, retry_wait_minutes=[60])
    form_progress(
        record,
        waiting,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 2},
    )
    AutoExitFactory(
        course_progress=record,
        collection_item__collection_object=course,
        collection_item__child_object=TopicFactory(title="Start here"),
    )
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
    intake_sitting = form_progress(record, intake, completed_time=timezone.now())
    QuestionAnswerFactory(
        form_progress=intake_sitting, question=name_question, text_answer="Ada"
    )
    colour_answer = QuestionAnswerFactory(
        form_progress=intake_sitting, question=colour_question
    )
    colour_answer.selected_options.add(red)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    assign_role(grantor, educator_user, "question_bank_viewer", organisation)

    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        course_page_url = interface_url(
            live_server, organisation.slug, f"learner-courses/{record.pk}"
        )
        page.goto(course_page_url)
        expect(page.locator("#instance-title")).to_have_text("Algebra")
        # The deadline panels above also hold dates, so find this panel by its table.
        expect(
            page.locator("#learner_course_auto_exits-table")
            .get_by_text("Algebra - Start here")
            .locator("visible=true"),
            f"the automatic exit's page at {viewport['width']}px",
        ).to_have_count(1)
        # The Figures panel flags the same label, so look inside the Quiz results.
        quiz_results = page.locator("#learner_course_quizzes-table")
        expect(
            quiz_results.get_by_text("No attempts left", exact=True).locator(
                "visible=true"
            ),
            f"the spent quiz's badge at {viewport['width']}px",
        ).to_have_count(1)
        expect(
            quiz_results.get_by_text("Next attempt opens").locator("visible=true"),
            f"the waiting quiz's opening time at {viewport['width']}px",
        ).to_have_count(1)
        # The table and the card list both hold the quiz; one is hidden.
        attempt = page.get_by_text("Attempt 1", exact=True).locator("visible=true")
        expect(attempt).to_have_count(0)
        page.get_by_role("button", name="Unit quiz").locator("visible=true").click()
        expect(attempt).to_be_visible()
        assert_canvas_holds_only_boxes(page)
        assert_no_horizontal_overflow(page)
        # The same table id is the panel's own, apart from the deadline panels.
        page.locator("#learner_course_form_answers-table").get_by_role(
            "link", name="Intake form"
        ).locator("visible=true").click()
        expect(page.locator("#instance-title")).to_have_text("Intake form")
        expect(
            page.get_by_text("2. Favourite colour?"),
            f"the answers at {viewport['width']}px",
        ).to_be_visible()
        expect(page.get_by_text("1. What is your name?")).to_be_visible()
        skipped = page.locator("[data-testid=unanswered-question]")
        expect(skipped).to_have_text(
            re.compile(r"3\.\s+Anything else\?\s+Not answered")
        )
        expect(page.get_by_text(str(name_question.id))).to_have_count(0)
        assert_no_horizontal_overflow(page)


def test_an_attempt_opens_from_the_learner_course_page_to_its_paper_and_back(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The course name on the Courses tab opens the learner course page; an
    attempt under its quiz opens the quick view with the score; its link opens
    the full review with the paper; the back link returns to the learner
    course page, and that page's to the Courses tab; and a phone does not
    overflow with the quick view open."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    course = CourseFactory(title="Algebra")
    quiz = quiz_form("Unit quiz", 50)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    quiz_page = cast(FormPage, FormPageFactory(form=quiz, order=1))
    question = cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=quiz_page,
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
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    # The commit hooks of a transaction=True test have already minted the record.
    record = CourseProgress.objects.get(learner=learner, course=course)
    sitting = form_progress(
        record,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 1, "max_score": 2},
        served_paper=served_paper_of(
            [(quiz_page, [question])], {question: [right, wrong]}
        ),
    )
    answer = QuestionAnswerFactory(form_progress=sitting, question=question)
    answer.selected_options.add(right)
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    assign_role(grantor, educator_user, "question_bank_viewer", organisation)

    courses_url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
    )
    page.goto(courses_url)
    page.get_by_role("link", name="Algebra", exact=True).locator("visible=true").click()
    expect(page.locator("#instance-title")).to_have_text("Algebra")
    page.get_by_role("button", name="Unit quiz").locator("visible=true").click()
    quick_view = page.locator("#quick-view")
    attempt_link = (
        page.get_by_role("link", name="Attempt 1 of Unit quiz")
        .locator("visible=true")
        .first
    )
    attempt_link.click()
    expect(quick_view.get_by_text("1/2").first).to_be_visible()
    # The open quick view narrows the table into cards; the quiz stays open
    # with the selected attempt listed under it.
    expect(
        page.get_by_role("button", name="Unit quiz").locator("visible=true")
    ).to_have_attribute("aria-expanded", "true")
    expect(attempt_link).to_be_visible()

    page.set_viewport_size(QA_VIEWPORTS[0])
    assert_no_horizontal_overflow(page)
    # A phone shows the quizzes as cards, which carry the quiz's open state.
    expect(
        page.get_by_role("button", name="Unit quiz").locator("visible=true")
    ).to_have_attribute("aria-expanded", "true")
    # An attempt trigger at its text height is too small to tap on a phone.
    box = (
        page.get_by_role("link", name="Attempt 1 of Unit quiz")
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
    expect(page.get_by_role("heading", name="Unit quiz, attempt 1")).to_be_visible()
    # Closing the drawer used to focus the attempt number, which scrolled the
    # page so the back link sat under the sticky header.
    back_link = page.get_by_role("link", name="Back to Algebra")
    expect(back_link).to_be_in_viewport()
    assert page.evaluate("window.scrollY") == 0
    expect(page.get_by_text("What is two plus two?")).to_be_visible()
    expect(page.get_by_text("Learner's answer").first).to_be_visible()
    expect(page.get_by_text("Correct answer").first).to_be_visible()

    # The marks used to keep a fixed right-hand column on a phone, squeezing
    # the option text of a row carrying both marks into a few words per line.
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

    back_link.click()
    expect(page.locator("#instance-title")).to_have_text("Algebra")
    expect(page.get_by_text("Quiz results")).to_be_visible()
    page.get_by_role("link", name="Back to Ada Lovelace").click()
    expect(page.locator("#instance-title")).to_have_text("Ada Lovelace")
    expect(
        page.get_by_text("1 of 1", exact=True).locator("visible=true")
    ).to_be_visible()


def test_moving_a_learner_between_cohorts_carries_their_progress(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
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
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    page.goto(interface_url(live_server, organisation.slug, f"learners/{learner.pk}"))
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


def test_learner_settings_flow(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """An organisation admin deactivating a learner with a 500-character
    reason sees the Inactive badge, the reason in the History row detail
    (wrapped inside the table) and in the audit log as a table row and as a
    card on a phone, with no overflow at any viewport. Reactivating clears the
    badge and brings back the Deactivate button."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)
    reason = "abcdefghij" * 50
    settings_url = interface_url(
        live_server, organisation.slug, f"learners/{learner.pk}/__tabs/settings"
    )
    audit_log_url = interface_url(live_server, organisation.slug, "audit-log")
    page.goto(settings_url)
    modal = page.locator("#app-modal")
    main = page.locator("#main-content")
    header = page.locator("#instance-header")

    # Deactivate.
    expect(header.get_by_text("Active", exact=True)).to_have_count(0)
    main.get_by_role("link", name="Deactivate", exact=True).first.click()
    modal.get_by_label("Reason (optional)").fill(reason)
    modal.get_by_role("button", name="Deactivate", exact=True).click()

    # The header refreshes on the learner-changed event and shows the badge.
    expect(modal).to_be_hidden()
    expect(header.get_by_text("Inactive", exact=True)).to_be_visible()
    expect(main.get_by_text("Inactive", exact=True).first).to_be_visible()

    # History.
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

    # Audit log.
    page.goto(audit_log_url)
    row = main.get_by_role("row").filter(has_text="Learner deactivated")
    expect(row.get_by_text("Ada Lovelace").first).to_be_visible()
    row.get_by_role("button", name="More about", exact=False).click()
    expect(main.locator("tr[data-row-detail]").get_by_text(reason)).to_be_visible()
    page.set_viewport_size({"width": 375, "height": 800})
    page.goto(audit_log_url)
    card = main.locator("li").filter(has_text="Learner deactivated")
    card_toggle = card.get_by_role("button", name="More about", exact=False)
    card_toggle.click()
    expect(card_toggle).to_have_attribute("aria-expanded", "true")
    expect(card.get_by_text(reason)).to_be_visible()
    for viewport in QA_VIEWPORTS:
        page.set_viewport_size(viewport)
        page.goto(audit_log_url)
        assert_no_horizontal_overflow(page)

    # Reactivate.
    page.goto(settings_url)
    main.get_by_role("link", name="Reactivate", exact=True).first.click()
    modal.get_by_role("button", name="Reactivate", exact=True).click()
    expect(modal).to_be_hidden()
    expect(header.get_by_text("Inactive", exact=True)).to_have_count(0)
    expect(
        main.get_by_role("link", name="Deactivate", exact=True).first
    ).to_be_visible()


def test_renaming_a_learner_from_the_courses_tab(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """An organisation admin renames a learner from the button beside their
    name, on a computer and on a phone: the heading and tab title change
    without a reload, and focus stays on Edit."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    page.goto(
        interface_url(
            live_server, organisation.slug, f"learners/{learner.pk}/__tabs/courses"
        )
    )
    modal = page.locator("#app-modal")
    edit = page.get_by_role("link", name="Edit learner name")
    for viewport, first_name in (
        ({"width": 1280, "height": 800}, "Grace"),
        ({"width": 375, "height": 800}, "Augusta"),
    ):
        page.set_viewport_size(viewport)
        edit.click()
        modal.get_by_label("First name").fill(first_name)
        modal.get_by_role("button", name="Save", exact=True).click()
        expect(modal).to_be_hidden()
        expect(page.locator("#instance-title")).to_have_text(f"{first_name} Lovelace")
        expect(page).to_have_title(re.compile(rf"^{first_name} Lovelace — "))
        expect(edit).to_be_focused()
        assert_no_horizontal_overflow(page)


def test_changing_a_pending_learners_email(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """The header shows the new address without a reload."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(
        organisation=organisation,
        user__first_name="Ada",
        user__last_name="Lovelace",
        user__email="typo@example.com",
        user__last_login=None,
    )
    learner.user.set_unusable_password()
    learner.user.save(update_fields=["password"])
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    page.goto(
        interface_url(
            live_server, organisation.slug, f"learners/{learner.pk}/__tabs/settings"
        )
    )
    modal = page.locator("#app-modal")
    header = page.locator("#instance-header")
    expect(header.get_by_text("typo@example.com")).to_be_visible()
    page.evaluate("window.notReloaded = true")

    page.get_by_role("link", name="Change email", exact=True).click()
    modal.get_by_label("Email").fill("right@example.com")
    modal.get_by_role("button", name="Change email", exact=True).click()

    expect(modal).to_be_hidden()
    expect(header.get_by_text("right@example.com")).to_be_visible()
    expect(page.get_by_text("Email changed and setup email sent")).to_be_visible()
    assert page.evaluate("window.notReloaded")


@pytest.mark.browser_context_args(timezone_id="Pacific/Auckland", locale="en-NZ")
def test_a_disturbance_time_reads_the_same_on_the_results_page_and_the_attempt_review(
    live_server: LiveServer,
    educator_logged_in_page: Page,
    educator_user: AbstractBaseUser,
) -> None:
    """Both pages show the time in the browser's zone, so the educator and the
    learner read one clock time for the same disturbance."""
    page = educator_logged_in_page
    organisation = OrganisationFactory(name="Org A")
    learner = LearnerFactory(organisation=organisation, user=educator_user)
    course = CourseFactory(title="Algebra", slug="algebra")
    quiz = quiz_form("Unit quiz", 50)
    ContentCollectionItemFactory(collection_object=course, child_object=quiz, order=0)
    LearnerCourseRegistrationFactory(learner=learner, course=course)
    record = CourseProgress.objects.get(learner=learner, course=course)
    sitting = form_progress(
        record,
        quiz,
        completed_time=timezone.now(),
        scores={"score": 0, "max_score": 2},
        completion_reason=CompletionReason.DISTURBED_FAIL,
        disturbance_kind=DisturbanceKind.AUTO_EXIT,
        disturbed_at=datetime(2026, 3, 1, 22, 30, tzinfo=UTC),
    )
    grantor = LearnerFactory(user__superuser=True).user
    assign_role(grantor, educator_user, "organisation_admin", organisation)

    page.goto(
        f"{live_server.url}"
        f"{reverse('learner_interface:course_form_complete', kwargs={'course_slug': 'algebra', 'index': 1})}"
    )
    result_time = page.get_by_test_id("disturbance-note").locator("time")
    # 22:30 UTC on 1 March is 11:30 on 2 March in Auckland.
    expect(result_time).to_contain_text("11:30")
    result_text = result_time.inner_text()
    page.goto(
        interface_url(live_server, organisation.slug, f"quiz-attempts/{sitting.pk}")
    )
    review_time = (
        page.locator("section[data-panel='summary'] dl > div")
        .filter(has_text="Disturbed at")
        .locator("time")
    )
    expect(review_time).to_have_text(result_text)
