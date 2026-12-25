"""The actions on the registration behind one learner course page.

Each acts on the page's own course progress record, `ctx.instance`, so no row
parameter travels with the request and none is trusted from it. A dialog opened
before the registration changed is refused, not answered with a 404, so the
actions are reachable even when they are no longer offered."""

from __future__ import annotations

from typing import cast

from panel_framework.actions import refusal_response
from panel_framework.context import PanelContext

from django.db.models import Model
from django.http import Http404, HttpResponse

from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.panels.common.actions import (
    EducatorReasonMixin,
)
from freedom_ls.educator_interface.panels.common.registration_actions import (
    ALREADY_RESTARTED_MESSAGE,
    LearnerRegistrationDeactivation,
    LearnerRegistrationReactivation,
    LearnerRestart,
)
from freedom_ls.learner_management.models import (
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    is_course_available_to_organisation,
    learner_for_course,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import is_earlier_run

__all__ = [
    "DeactivateCourseRegistration",
    "ReactivateCourseRegistration",
    "RestartCourseRun",
    "page_record",
    "page_registration",
    "replaced_registration_refusal",
]


def page_record(ctx: PanelContext) -> CourseProgress:
    """The course progress record the page shows."""
    return cast(CourseProgress, ctx.instance)


def page_registration(ctx: PanelContext) -> LearnerCourseRegistration | None:
    """The individual registration the page's record runs under, or None for a
    run through a cohort."""
    return page_record(ctx).learner_registration


def _individual_registration(ctx: PanelContext) -> LearnerCourseRegistration:
    registration = page_registration(ctx)
    if registration is None:
        raise Http404("This run is not an individual registration")
    return registration


def replaced_registration_refusal(ctx: PanelContext) -> HttpResponse | None:
    """The refusal for a dialog opened before a restart replaced the page's
    individual registration, or None while nothing has replaced it."""
    if _individual_registration(ctx).superseded_at is None:
        return None
    return _already_restarted(ctx)


def _already_restarted(ctx: PanelContext) -> HttpResponse:
    return refusal_response(
        ctx,
        title="Course already restarted",
        message=ALREADY_RESTARTED_MESSAGE,
    )


class RestartCourseRun(EducatorReasonMixin, LearnerRestart):
    """Restarts the run the page shows, when it is the one the learner's work on
    the course is recorded under."""

    renders_in_footer = True
    row_param = None

    def learner(self, ctx: PanelContext) -> Learner:
        return page_record(ctx).learner

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return self.learner(ctx)

    def get_row_object(self, ctx: PanelContext) -> Model:
        return page_record(ctx).course

    def _is_current_run(self, ctx: PanelContext) -> bool:
        record = page_record(ctx)

        def load() -> bool:
            resolved = learner_for_course(record.learner.user, record.course)
            return (
                resolved is not None
                and resolved.registration.is_active
                and resolved.registration.pk
                == (record.cohort_registration_id or record.learner_registration_id)
            )

        return ctx.once(("current_run", record.pk), load)

    def is_offered(self, ctx: PanelContext) -> bool:
        course = cast(Course, self.get_row_object(ctx))
        return not course.is_retired and self._is_current_run(ctx)

    def _refusal(self, ctx: PanelContext) -> HttpResponse | None:
        if is_earlier_run(page_record(ctx)):
            return _already_restarted(ctx)
        if self.is_offered(ctx):
            return None
        return self.refuse(
            ctx,
            "This run can no longer be restarted, so nothing was changed.",
            title="Cannot restart this course",
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        return self._refusal(ctx) or super().render_fragment(ctx)

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        return self._refusal(ctx) or super().handle_confirmed_submit(ctx)


class DeactivateCourseRegistration(
    EducatorReasonMixin, LearnerRegistrationDeactivation
):
    """Deactivates the active individual registration the page's run is under."""

    renders_in_footer = True
    row_param = None

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return page_record(ctx).learner

    def get_row_object(self, ctx: PanelContext) -> Model:
        return _individual_registration(ctx)

    def is_offered(self, ctx: PanelContext) -> bool:
        registration = page_registration(ctx)
        return (
            registration is not None
            and registration.is_active
            and registration.superseded_at is None
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        return replaced_registration_refusal(ctx) or super().render_fragment(ctx)

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        # Deactivating goes by learner and course, so a replaced registration
        # would otherwise take the restarted one with it.
        return replaced_registration_refusal(ctx) or super().handle_confirmed_submit(
            ctx
        )


class ReactivateCourseRegistration(LearnerRegistrationReactivation):
    """Reactivates the inactive individual registration the page's run is under,
    for a course still available to the learner's organisation."""

    renders_in_footer = True
    row_param = None

    def permission_object(self, ctx: PanelContext) -> Model | None:
        return page_record(ctx).learner

    def get_row_object(self, ctx: PanelContext) -> Model:
        return _individual_registration(ctx)

    def is_offered(self, ctx: PanelContext) -> bool:
        registration = page_registration(ctx)
        if (
            registration is None
            or registration.is_active
            or registration.superseded_at is not None
        ):
            return False
        record = page_record(ctx)
        return ctx.once(
            ("course_available", record.pk),
            lambda: is_course_available_to_organisation(
                record.course, record.learner.organisation
            ),
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        return replaced_registration_refusal(ctx) or super().render_fragment(ctx)

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        return replaced_registration_refusal(ctx) or super().handle_submit(ctx)
