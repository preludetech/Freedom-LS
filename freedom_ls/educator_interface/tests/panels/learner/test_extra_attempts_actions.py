"""The give-extra-attempts action: educator_interface/panels/learner/extra_attempts_actions.py."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest

from django.test import Client
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseFactory,
)
from freedom_ls.content_engine.models import ContentCollectionItem
from freedom_ls.educator_interface.events import EXTRA_ATTEMPTS_CHANGED
from freedom_ls.educator_interface.panels.learner.extra_attempts_actions import (
    NO_UNUSED_MESSAGE,
    REVOKE_COUNT_MESSAGE,
)
from freedom_ls.educator_interface.tests.helpers import (
    _get_document,
    _grant,
    _history_rows,
    _interface_url,
    assert_refusal_dialog,
    organisation_admin_viewer,
)
from freedom_ls.form_engine.models import Form, FormProgress
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_progress.extra_attempts import (
    COUNT_OUT_OF_RANGE_MESSAGE,
    LEARNER_PASSED_MESSAGE,
    MAX_EXTRA_ATTEMPTS_PER_GIVE,
    restarted_message,
    unused_message,
)
from freedom_ls.learner_progress.factories import (
    CourseProgressFactory,
    ExtraAttemptEntryFactory,
)
from freedom_ls.learner_progress.models import CourseProgress, ExtraAttemptEntry
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.reports.tests.helpers import form_progress, quiz_form
from freedom_ls.tests.panel_triggers import without_return_url

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("mock_site_context")]

MAX_ATTEMPTS = 2


@dataclass
class Review:
    """The review page of the latest sitting of a quiz that allows two."""

    organisation: Organisation
    record: CourseProgress
    sitting: FormProgress
    form: Form

    @property
    def url(self) -> str:
        return _interface_url(
            self.organisation.slug,
            f"quiz-attempts/{self.sitting.pk}/__panels/summary/__actions/give_extra_attempts",
        )

    @property
    def page_url(self) -> str:
        return _interface_url(
            self.organisation.slug, f"quiz-attempts/{self.sitting.pk}"
        )

    def open(self, client: Client) -> _MonkeyPatchedWSGIResponse:
        return client.get(self.url, HTTP_HX_REQUEST="true")

    def post(self, client: Client, **fields: str) -> _MonkeyPatchedWSGIResponse:
        data = {"course_progress": str(self.record.pk), "count": "1", **fields}
        return client.post(self.url, data, HTTP_HX_REQUEST="true")


def _review(
    *,
    sittings: int = MAX_ATTEMPTS,
    learner_user: User | None = None,
    scores: dict[str, int] | None = None,
) -> Review:
    organisation = OrganisationFactory()
    learner = (
        LearnerFactory(organisation=organisation, user=learner_user)
        if learner_user
        else LearnerFactory(organisation=organisation)
    )
    record = CourseProgressFactory(learner=learner, course=CourseFactory())
    form = quiz_form("Safety quiz", 50)
    ContentCollectionItemFactory(
        collection_object=record.course, child_object=form, order=0
    )
    Form.objects.filter(pk=form.pk).update(max_attempts=MAX_ATTEMPTS)
    form.refresh_from_db()
    made = [
        form_progress(
            record,
            form,
            completed_time=timezone.now(),
            scores=scores or {"score": 0, "max_score": 4},
        )
        for _ in range(sittings)
    ]
    return Review(organisation, record, made[-1], form)


def _admin(review: Review) -> Client:
    client = Client()
    client.force_login(organisation_admin_viewer(review.organisation))
    return client


def _page(client: Client, review: Review) -> lxml.html.HtmlElement:
    return _get_document(client, review.page_url)


def _triggers(document: lxml.html.HtmlElement) -> list[str]:
    return [without_return_url(str(url)) for url in document.xpath("//@hx-get")]


def _gives(document: lxml.html.HtmlElement) -> list[str]:
    return [url for url in _triggers(document) if url.endswith("give_extra_attempts")]


def test_the_summary_panel_offers_the_action_for_a_learner_out_of_attempts() -> None:
    review = _review()

    document = _page(_admin(review), review)

    assert _gives(document) == [review.url]


def test_a_learner_who_has_passed_is_not_offered_the_action() -> None:
    review = _review(sittings=1, scores={"score": 4, "max_score": 4})

    document = _page(_admin(review), review)

    assert _gives(document) == []


def test_a_quiz_with_no_cap_is_not_offered_the_action() -> None:
    review = _review()
    Form.objects.filter(pk=review.form.pk).update(max_attempts=0)

    document = _page(_admin(review), review)

    assert _gives(document) == []


def test_a_viewer_is_not_offered_the_action_on_their_own_run() -> None:
    admin = organisation_admin_viewer(OrganisationFactory())
    review = _review(learner_user=admin)
    admin_client = Client()
    _grant(admin, "organisation_admin", review.organisation)
    admin_client.force_login(admin)

    document = _page(admin_client, review)

    assert _gives(document) == []


def test_a_run_a_restart_closed_is_not_offered_the_action() -> None:
    review = _review()
    restart_course(
        review.record.learner,
        review.record.course,
        actor=organisation_admin_viewer(review.organisation),
        reason="Retake",
    )

    document = _page(_admin(review), review)

    assert _gives(document) == []


def test_a_removed_placement_is_not_offered_the_action() -> None:
    review = _review()
    ContentCollectionItem.objects.filter(
        form_attempts__form_progress=review.sitting
    ).delete()

    document = _page(_admin(review), review)

    assert _gives(document) == []


def test_a_viewer_without_the_capability_gets_no_button_and_no_dialog(
    logged_in_client: Callable[[User], Client],
) -> None:
    review = _review()
    viewer = cast(User, UserFactory(staff=True))
    _grant(viewer, "mark_moderator", review.organisation)
    client = logged_in_client(viewer)

    response = review.open(client)

    assert response.status_code in (403, 404)


def test_a_post_from_a_viewer_without_the_capability_writes_nothing(
    logged_in_client: Callable[[User], Client],
) -> None:
    review = _review()
    viewer = cast(User, UserFactory(staff=True))
    _grant(viewer, "mark_moderator", review.organisation)

    response = review.post(logged_in_client(viewer), reason="Power cut")

    assert response.status_code in (403, 404)
    assert ExtraAttemptEntry.objects.count() == 0


def test_the_dialog_names_the_learner_and_quiz_and_shows_the_standing() -> None:
    review = _review()
    name = review.record.learner.user.display_name

    response = review.open(_admin(review))
    dialog = lxml.html.fromstring(response.content.decode())

    assert response.status_code == 200
    (title,) = dialog.cssselect("#app-modal-title")
    assert name in title.text_content()
    assert "Safety quiz" in title.text_content()
    assert (
        response.context["used"],
        response.context["max_attempts"],
        response.context["left"],
    ) == (2, 2, 0)
    (count,) = dialog.cssselect("input[name=count]")
    assert count.get("value") == "1"


def _with_a_running_wait(review: Review) -> None:
    Form.objects.filter(pk=review.form.pk).update(retry_wait_minutes=[60])


def test_the_start_now_box_shows_only_while_a_wait_runs() -> None:
    review = _review()
    client = _admin(review)

    without_wait = lxml.html.fromstring(review.open(client).content.decode())
    _with_a_running_wait(review)
    with_wait = lxml.html.fromstring(review.open(client).content.decode())

    assert without_wait.cssselect("input[name=start_now]") == []
    assert len(with_wait.cssselect("input[name=start_now]")) == 1


def test_the_start_now_box_sits_inside_its_label() -> None:
    """The box shares one label with its text, so the text is part of its target."""
    review = _review()
    _with_a_running_wait(review)

    dialog = lxml.html.fromstring(review.open(_admin(review)).content.decode())

    (box,) = dialog.cssselect("input[name=start_now]")
    label = box.getparent()
    assert label.tag == "label"
    assert dialog.cssselect("label[for=id_start_now]") == []


def test_the_start_now_hint_puts_the_full_stop_straight_after_the_time() -> None:
    """The hint used to render a space between the time and the full stop."""
    review = _review()
    _with_a_running_wait(review)

    dialog = lxml.html.fromstring(review.open(_admin(review)).content.decode())

    (hint,) = [
        p
        for p in dialog.cssselect("p")
        if "Their next attempt opens" in p.text_content()
    ]
    (time_el,) = hint.cssselect("time")
    text = " ".join(hint.text_content().split())
    shown_time = " ".join(time_el.text_content().split())
    assert f"{shown_time}." in text


def test_a_give_dialog_for_a_learner_who_has_passed_is_refused_when_it_opens() -> None:
    """A Give button left on a page after the learner passed used to open the
    full dialog, and only the submit refused."""
    review = _review(sittings=1, scores={"score": 4, "max_score": 4})
    name = review.record.learner.user.display_name

    response = review.open(_admin(review))

    assert_refusal_dialog(response, LEARNER_PASSED_MESSAGE.format(name=name))


def test_the_dialog_says_when_the_wait_was_already_ended() -> None:
    """A wait ended by an earlier give stays ended after that give is revoked,
    and the dialog says so rather than leaving staff to expect a wait."""
    review = _review()
    _with_a_running_wait(review)
    placement = _placement(review)
    ExtraAttemptEntryFactory(
        course_progress=review.record,
        collection_item=placement,
        count=1,
        waives_wait_after=MAX_ATTEMPTS,
    )
    ExtraAttemptEntryFactory(
        course_progress=review.record,
        collection_item=placement,
        kind=ExtraAttemptEntry.Kind.REVOKED,
        count=1,
    )

    response = review.open(_admin(review))

    assert response.context["wait_already_ended"] is True
    dialog = lxml.html.fromstring(response.content.decode())
    assert dialog.cssselect("input[name=start_now]") == []


def test_a_give_with_start_now_ends_the_wait() -> None:
    review = _review()
    _with_a_running_wait(review)

    response = review.post(_admin(review), reason="Power cut", start_now="on")

    entry = ExtraAttemptEntry.objects.get()
    assert response.status_code == 204
    assert entry.waives_wait_after == MAX_ATTEMPTS


def test_a_give_without_the_box_ticked_leaves_the_wait_running() -> None:
    review = _review()
    _with_a_running_wait(review)

    review.post(_admin(review), reason="Power cut")

    assert ExtraAttemptEntry.objects.get().waives_wait_after is None


def test_a_field_error_keeps_the_start_now_tick_and_the_reason() -> None:
    review = _review()
    _with_a_running_wait(review)

    response = review.post(
        _admin(review), count="0", reason="Power cut", start_now="on"
    )

    dialog = lxml.html.fromstring(response.content.decode())
    (box,) = dialog.cssselect("input[name=start_now]")
    (reason,) = dialog.cssselect("input[name=reason]")
    assert response.status_code == 422
    assert box.get("checked") is not None
    assert reason.get("value") == "Power cut"


def test_the_dialog_carries_the_run_it_opened_on() -> None:
    review = _review()

    dialog = lxml.html.fromstring(review.open(_admin(review)).content.decode())

    (hidden,) = dialog.cssselect("input[type=hidden][name=course_progress]")
    assert hidden.get("value") == str(review.record.pk)


def test_a_give_writes_the_entry_and_tells_the_page_to_refresh() -> None:
    review = _review()

    response = review.post(_admin(review), count="2", reason="Power cut")

    entry = ExtraAttemptEntry.objects.get()
    assert (entry.count, entry.reason, entry.course_progress) == (
        2,
        "Power cut",
        review.record,
    )
    assert response.status_code == 204
    assert json.loads(response["HX-Trigger"])[EXTRA_ATTEMPTS_CHANGED] == {
        "ids": [str(review.record.pk)]
    }


def test_after_a_give_the_review_standing_row_shows_the_raised_allowance() -> None:
    review = _review()
    client = _admin(review)

    review.post(client, count="1", reason="Power cut")

    (panel,) = _page(client, review).cssselect("section[data-panel='summary']")
    rows = {
        " ".join(row.cssselect("dt")[0].text_content().split()): " ".join(
            row.cssselect("dd")[0].text_content().split()
        )
        for row in panel.cssselect("dl > div")
    }
    assert rows["Attempts (current standing)"] == "2 of 3 used"


@pytest.mark.parametrize("count", ["0", "6", "", "many"])
def test_a_count_outside_the_bound_re_renders_with_422_and_keeps_the_reason(
    count: str,
) -> None:
    review = _review()

    response = review.post(_admin(review), count=count, reason="Power cut")

    dialog = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 422
    assert response.context["reason_form"].errors["count"] == [
        COUNT_OUT_OF_RANGE_MESSAGE.format(max_count=MAX_EXTRA_ATTEMPTS_PER_GIVE)
    ]
    (reason,) = dialog.cssselect("input[name=reason]")
    assert reason.get("value") == "Power cut"
    assert ExtraAttemptEntry.objects.count() == 0


def test_a_blank_reason_re_renders_with_422_and_keeps_the_count() -> None:
    review = _review()

    response = review.post(_admin(review), count="3", reason="  ")

    dialog = lxml.html.fromstring(response.content.decode())
    (count,) = dialog.cssselect("input[name=count]")
    assert (response.status_code, count.get("value")) == (422, "3")
    assert ExtraAttemptEntry.objects.count() == 0


def test_a_re_render_keeps_the_run_the_dialog_first_opened_on() -> None:
    review = _review()
    other = CourseProgressFactory(course=review.record.course)

    response = review.post(
        _admin(review), count="0", reason="Why", course_progress=str(other.pk)
    )

    dialog = lxml.html.fromstring(response.content.decode())
    (hidden,) = dialog.cssselect("input[type=hidden][name=course_progress]")
    assert hidden.get("value") == str(other.pk)


def test_a_give_naming_another_run_is_refused_with_422_and_writes_nothing() -> None:
    review = _review()
    other = CourseProgressFactory(course=review.record.course)

    response = review.post(
        _admin(review), reason="Power cut", course_progress=str(other.pk)
    )

    assert_refusal_dialog(
        response,
        restarted_message(review.record.learner.user.display_name, "give"),
    )
    assert ExtraAttemptEntry.objects.count() == 0


def test_a_malformed_run_id_is_refused_as_a_restart() -> None:
    review = _review()

    response = review.post(_admin(review), reason="Power cut", course_progress="x")

    assert_refusal_dialog(
        response,
        restarted_message(review.record.learner.user.display_name, "give"),
    )


def test_a_service_refusal_returns_422() -> None:
    review = _review(sittings=1, scores={"score": 4, "max_score": 4})

    response = review.post(_admin(review), reason="Power cut")

    assert_refusal_dialog(
        response,
        LEARNER_PASSED_MESSAGE.format(name=review.record.learner.user.display_name),
    )


def test_a_dialog_opened_on_a_run_a_restart_closed_is_refused() -> None:
    review = _review()
    restart_course(
        review.record.learner,
        review.record.course,
        actor=organisation_admin_viewer(review.organisation),
        reason="Retake",
    )

    response = review.open(_admin(review))

    assert_refusal_dialog(
        response,
        restarted_message(review.record.learner.user.display_name, "give"),
    )


def test_a_give_shows_in_the_learners_history_with_the_reason() -> None:
    review = _review()
    client = _admin(review)
    review.post(client, reason="Power cut during the quiz")

    document = _get_document(
        client,
        _interface_url(review.organisation.slug, f"learners/{review.record.learner.pk}")
        + "/__tabs/history",
    )

    given = [
        row
        for row in _history_rows(document)
        if "Extra quiz attempts given" in " ".join(row)
    ]
    assert len(given) == 1
    assert "Power cut during the quiz" in document.text_content()
    assert AuditLogEntry.objects.filter(action="extra_attempts.given").count() == 1


def _course_url(review: Review) -> str:
    return _interface_url(
        review.organisation.slug,
        f"learner-courses/{review.record.pk}/__panels/quizzes/__actions/give_extra_attempts",
    )


def _placement(review: Review) -> ContentCollectionItem:
    return cast(
        ContentCollectionItem,
        ContentCollectionItem.objects.get(
            collection_id=review.record.course_id, child_id=review.form.pk
        ),
    )


def test_the_course_page_dialog_names_the_learner_and_quiz_and_shows_the_standing() -> (
    None
):
    review = _review()
    name = review.record.learner.user.display_name

    response = _admin(review).get(
        _course_url(review),
        {"placement": str(_placement(review).pk)},
        HTTP_HX_REQUEST="true",
    )

    dialog = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    (title,) = dialog.cssselect("#app-modal-title")
    assert name in title.text_content()
    assert "Safety quiz" in title.text_content()
    (hidden,) = dialog.cssselect("input[type=hidden][name=placement]")
    assert hidden.get("value") == str(_placement(review).pk)


def test_a_course_page_give_writes_the_entry_at_the_placement() -> None:
    review = _review()

    response = _admin(review).post(
        _course_url(review),
        {
            "placement": str(_placement(review).pk),
            "course_progress": str(review.record.pk),
            "count": "2",
            "reason": "Power cut",
        },
        HTTP_HX_REQUEST="true",
    )

    entry = ExtraAttemptEntry.objects.get()
    assert response.status_code == 204
    assert (entry.count, entry.collection_item, entry.course_progress) == (
        2,
        _placement(review),
        review.record,
    )


def test_a_placement_from_another_course_is_refused_and_writes_nothing() -> None:
    review = _review()
    other_placement = ContentCollectionItemFactory(
        collection_object=CourseFactory(), child_object=quiz_form("Other quiz", 50)
    )

    response = _admin(review).post(
        _course_url(review),
        {
            "placement": str(other_placement.pk),
            "course_progress": str(review.record.pk),
            "count": "1",
            "reason": "Power cut",
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assert ExtraAttemptEntry.objects.count() == 0


def test_a_course_page_dialog_with_no_placement_is_a_404() -> None:
    review = _review()

    response = _admin(review).get(_course_url(review), HTTP_HX_REQUEST="true")

    assert response.status_code == 404


def test_a_course_page_viewer_without_the_capability_gets_a_403(
    logged_in_client: Callable[[User], Client],
) -> None:
    review = _review()
    viewer = cast(User, UserFactory(staff=True))
    _grant(viewer, "mark_moderator", review.organisation)

    response = logged_in_client(viewer).post(
        _course_url(review),
        {
            "placement": str(_placement(review).pk),
            "course_progress": str(review.record.pk),
            "count": "1",
            "reason": "Power cut",
        },
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code in (403, 404)
    assert ExtraAttemptEntry.objects.count() == 0


def test_a_course_page_dialog_opened_on_a_run_a_restart_closed_is_refused() -> None:
    review = _review()
    placement = _placement(review)
    restart_course(
        review.record.learner,
        review.record.course,
        actor=organisation_admin_viewer(review.organisation),
        reason="Retake",
    )

    response = _admin(review).get(
        _course_url(review),
        {"placement": str(placement.pk)},
        HTTP_HX_REQUEST="true",
    )

    assert_refusal_dialog(
        response,
        restarted_message(review.record.learner.user.display_name, "give"),
    )


def _revoke_url(review: Review) -> str:
    return _interface_url(
        review.organisation.slug,
        f"learner-courses/{review.record.pk}/__panels/extra_attempts/__actions/revoke_extra_attempts",
    )


def _given(review: Review, count: int) -> ContentCollectionItem:
    placement = _placement(review)
    ExtraAttemptEntryFactory(
        course_progress=review.record, collection_item=placement, count=count
    )
    return placement


def _open_revoke(
    client: Client, review: Review, placement: ContentCollectionItem
) -> _MonkeyPatchedWSGIResponse:
    return client.get(
        _revoke_url(review), {"placement": str(placement.pk)}, HTTP_HX_REQUEST="true"
    )


def _revoke(
    client: Client,
    review: Review,
    placement: ContentCollectionItem,
    **fields: str,
) -> _MonkeyPatchedWSGIResponse:
    data = {
        "placement": str(placement.pk),
        "course_progress": str(review.record.pk),
        "count": "1",
        "reason": "Given by mistake",
        **fields,
    }
    return client.post(_revoke_url(review), data, HTTP_HX_REQUEST="true")


def test_the_revoke_dialog_names_the_learner_and_quiz_and_defaults_to_the_unused_number() -> (
    None
):
    review = _review()
    placement = _given(review, 3)
    name = review.record.learner.user.display_name

    response = _open_revoke(_admin(review), review, placement)

    dialog = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    (title,) = dialog.cssselect("#app-modal-title")
    assert name in title.text_content()
    assert "Safety quiz" in title.text_content()
    assert (response.context["extra_attempts"], response.context["unused"]) == (3, 3)
    (count,) = dialog.cssselect("input[name=count]")
    assert count.get("value") == "3"
    assert count.get("max") is None


def test_a_revoke_writes_the_entry_and_tells_the_page_to_refresh() -> None:
    review = _review()
    placement = _given(review, 3)

    response = _revoke(_admin(review), review, placement, count="2")

    entry = ExtraAttemptEntry.objects.get(kind=ExtraAttemptEntry.Kind.REVOKED)
    trigger = json.loads(response["HX-Trigger"])
    assert response.status_code == 204
    assert (entry.count, entry.collection_item, entry.reason) == (
        2,
        placement,
        "Given by mistake",
    )
    assert trigger[EXTRA_ATTEMPTS_CHANGED] == {"ids": [str(review.record.pk)]}


@pytest.mark.parametrize("count", ["0", "4", "", "many"])
def test_a_revoke_over_the_cap_re_renders_with_422_and_keeps_the_reason(
    count: str,
) -> None:
    review = _review()
    placement = _given(review, 3)

    response = _revoke(
        _admin(review), review, placement, count=count, reason="Given by mistake"
    )

    dialog = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 422
    assert response.context["reason_form"].errors["count"] == [
        REVOKE_COUNT_MESSAGE.format(bound=3)
    ]
    (reason,) = dialog.cssselect("input[name=reason]")
    assert reason.get("value") == "Given by mistake"
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 0
    )


def test_a_revoke_from_a_viewer_without_the_capability_gets_a_403(
    logged_in_client: Callable[[User], Client],
) -> None:
    review = _review()
    placement = _given(review, 3)
    viewer = cast(User, UserFactory(staff=True))
    _grant(viewer, "mark_moderator", review.organisation)

    response = _revoke(logged_in_client(viewer), review, placement)

    assert response.status_code in (403, 404)
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 0
    )


def test_a_revoke_naming_a_placement_from_another_course_is_a_404() -> None:
    review = _review()
    _given(review, 3)
    other_placement = ContentCollectionItemFactory(
        collection_object=CourseFactory(), child_object=quiz_form("Other quiz", 50)
    )

    response = _revoke(_admin(review), review, other_placement)

    assert response.status_code == 404
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 0
    )


def test_a_revoke_dialog_opened_on_a_run_a_restart_closed_is_refused() -> None:
    review = _review()
    placement = _given(review, 3)
    restart_course(
        review.record.learner,
        review.record.course,
        actor=organisation_admin_viewer(review.organisation),
        reason="Retake",
    )

    response = _open_revoke(_admin(review), review, placement)

    assert_refusal_dialog(
        response,
        restarted_message(review.record.learner.user.display_name, "revoke"),
    )


def test_a_revoke_dialog_with_nothing_unused_is_refused_when_it_opens() -> None:
    """A Revoke button left on a page after every unused extra attempt was
    revoked used to open a dialog asking for between 1 and 0 attempts."""
    review = _review()
    placement = _given(review, 1)
    ExtraAttemptEntryFactory(
        course_progress=review.record,
        collection_item=placement,
        kind=ExtraAttemptEntry.Kind.REVOKED,
        count=1,
    )
    name = review.record.learner.user.display_name

    response = _open_revoke(_admin(review), review, placement)

    assert_refusal_dialog(
        response, NO_UNUSED_MESSAGE.format(name=name, title="Safety quiz")
    )


def test_a_revoke_after_the_learner_started_a_sitting_is_refused_with_422() -> None:
    review = _review()
    placement = _given(review, 1)
    client = _admin(review)
    form_progress(review.record, review.form, completed_time=None)

    response = _revoke(client, review, placement)

    assert response.status_code == 422
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 0
    )


def test_a_revoke_dialog_gone_stale_is_refused_with_the_unused_count_not_a_field_error() -> (
    None
):
    """A revoke confirmed after the learner used an extra attempt used to show
    "Revoke between 1 and 1 extra attempts." because the form's bound was
    rebuilt from the current unused count, so the refusal never showed."""
    review = _review()
    placement = _given(review, 2)
    client = _admin(review)
    dialog = lxml.html.fromstring(_open_revoke(client, review, placement).content)
    (shown,) = dialog.cssselect("input[type=hidden][name=unused_shown]")
    form_progress(review.record, review.form, completed_time=None)

    response = _revoke(
        client, review, placement, count="2", unused_shown=shown.get("value")
    )

    assert_refusal_dialog(
        response, unused_message(review.record.learner.user.display_name, 1)
    )
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 0
    )


def test_a_revoke_shows_in_the_learners_history_with_the_reason() -> None:
    review = _review()
    placement = _given(review, 3)
    client = _admin(review)
    _revoke(client, review, placement, reason="Given by mistake")

    document = _get_document(
        client,
        _interface_url(review.organisation.slug, f"learners/{review.record.learner.pk}")
        + "/__tabs/history",
    )

    revoked = [
        row
        for row in _history_rows(document)
        if "Extra quiz attempts revoked" in " ".join(row)
    ]
    assert len(revoked) == 1
    assert "Given by mistake" in document.text_content()


def _cohort_admin(review: Review, *, of_learners_cohort: bool) -> Client:
    cohort = CohortFactory(organisation=review.organisation)
    if of_learners_cohort:
        CohortMembershipFactory(cohort=cohort, learner=review.record.learner)
    user = cast(User, UserFactory(staff=True))
    _grant(user, "cohort_admin", cohort)
    client = Client()
    client.force_login(user)
    return client


def _course_page_gives(client: Client, review: Review) -> list[str]:
    document = _get_document(
        client,
        _interface_url(review.organisation.slug, f"learner-courses/{review.record.pk}"),
    )
    return [
        url
        for url in _triggers(document)
        if "give_extra_attempts" in url and str(_placement(review).pk) in url
    ]


def _course_give(
    client: Client, review: Review, **fields: str
) -> _MonkeyPatchedWSGIResponse:
    data = {
        "placement": str(_placement(review).pk),
        "course_progress": str(review.record.pk),
        "count": "2",
        "reason": "Power cut",
        **fields,
    }
    return client.post(_course_url(review), data, HTTP_HX_REQUEST="true")


def test_a_cohort_admin_of_the_learners_cohort_is_offered_the_action_on_the_review_page() -> (
    None
):
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=True)

    assert _gives(_page(client, review)) != []


def test_a_cohort_admin_of_the_learners_cohort_gives_extra_attempts_from_the_review_page() -> (
    None
):
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=True)

    response = review.post(client, reason="Power cut")

    assert response.status_code == 204
    assert ExtraAttemptEntry.objects.count() == 1


def test_a_cohort_admin_of_the_learners_cohort_is_offered_the_action_on_the_course_page() -> (
    None
):
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=True)

    assert _course_page_gives(client, review) != []


def test_a_cohort_admin_of_the_learners_cohort_gives_on_the_course_page() -> None:
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=True)

    response = _course_give(client, review)

    entry = ExtraAttemptEntry.objects.get()
    assert response.status_code == 204
    assert (entry.count, entry.collection_item) == (2, _placement(review))


def test_a_cohort_admin_of_the_learners_cohort_revokes_on_the_course_page() -> None:
    review = _review()
    placement = _given(review, 2)
    client = _cohort_admin(review, of_learners_cohort=True)

    response = _revoke(client, review, placement)

    assert response.status_code == 204
    assert (
        ExtraAttemptEntry.objects.filter(kind=ExtraAttemptEntry.Kind.REVOKED).count()
        == 1
    )


def test_a_cohort_admin_of_another_cohort_is_not_offered_the_action_on_the_review_page() -> (
    None
):
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=False)

    response = client.get(review.page_url)

    assert (
        response.status_code in (403, 404)
        or _gives(_get_document(client, review.page_url)) == []
    )


def test_a_cohort_admin_of_another_cohort_is_not_offered_the_action_on_the_course_page() -> (
    None
):
    review = _review()
    client = _cohort_admin(review, of_learners_cohort=False)

    response = client.get(
        _interface_url(review.organisation.slug, f"learner-courses/{review.record.pk}")
    )

    assert (
        response.status_code in (403, 404) or _course_page_gives(client, review) == []
    )


def _post_each(client: Client, review: Review, which: str) -> int:
    if which == "review":
        return review.post(client, reason="Power cut").status_code
    if which == "course":
        return _course_give(client, review).status_code
    return _revoke(client, review, _placement(review)).status_code


@pytest.mark.parametrize("which", ["review", "course", "revoke"])
def test_a_post_from_a_cohort_admin_of_another_cohort_is_refused(which: str) -> None:
    review = _review()
    _given(review, 2)
    client = _cohort_admin(review, of_learners_cohort=False)

    status = _post_each(client, review, which)

    assert status in (403, 404)
    assert ExtraAttemptEntry.objects.count() == 1


def _run_through_another_cohort(review: Review) -> Client:
    """The learner is in cohorts X and Y; the run was registered through Y; the
    returned client is a cohort admin of X only."""
    client = _cohort_admin(review, of_learners_cohort=True)
    other = CohortFactory(organisation=review.organisation)
    CohortMembershipFactory(cohort=other, learner=review.record.learner)
    registration = CohortCourseRegistrationFactory(
        cohort=other, course=review.record.course
    )
    CourseProgress.objects.filter(pk=review.record.pk).update(
        learner_registration=None, cohort_registration=registration
    )
    return client


def test_a_cohort_admin_is_not_offered_the_action_on_a_run_registered_through_another_cohort() -> (
    None
):
    review = _review()
    client = _run_through_another_cohort(review)

    review_response = client.get(review.page_url)
    course_response = client.get(
        _interface_url(review.organisation.slug, f"learner-courses/{review.record.pk}")
    )

    assert (
        review_response.status_code in (403, 404)
        or _gives(_get_document(client, review.page_url)) == []
    )
    assert (
        course_response.status_code in (403, 404)
        or _course_page_gives(client, review) == []
    )


@pytest.mark.parametrize("which", ["review", "course", "revoke"])
def test_a_post_on_a_run_registered_through_another_cohort_is_refused(
    which: str,
) -> None:
    review = _review()
    _given(review, 2)
    client = _run_through_another_cohort(review)

    status = _post_each(client, review, which)

    assert status in (403, 404)
    assert ExtraAttemptEntry.objects.count() == 1


def test_a_cohort_admin_is_refused_for_a_learner_of_another_organisation() -> None:
    review = _review()
    other_cohort = CohortFactory()
    user = cast(User, UserFactory(staff=True))
    _grant(user, "cohort_admin", other_cohort)
    client = Client()
    client.force_login(user)

    page = client.get(review.page_url)
    status = review.post(client, reason="Power cut").status_code

    assert page.status_code in (403, 404)
    assert status in (403, 404)
    assert ExtraAttemptEntry.objects.count() == 0
