"""Registration actions shared by every page that lists course registrations.

Each dialog lives here once. A page supplies only which registrations it may
reach and how it refreshes."""

from __future__ import annotations

from typing import cast
from uuid import UUID

from panel_framework.actions import (
    ConfirmAction,
    ReasonMixin,
    changed_response,
    count_noun,
    join_prose,
)
from panel_framework.context import PanelContext

from django.db.models import QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import render

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.events import LEARNER_CHANGED, REGISTRATION_CHANGED
from freedom_ls.educator_interface.panels.common.actions import (
    inactive_cohort_response,
)
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.learner.quick_view import (
    visible_registrations_with_progress,
)
from freedom_ls.learner_management.learner_actions import (
    CourseAlreadyRestartedError,
    CourseRestartError,
    deactivate_registration,
    register_for_course,
    restart_course,
)
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    COURSE_NOT_OPEN_MESSAGE,
    NOT_SUPERSEDED,
    CourseNotOpenError,
    cohort_learner_count,
    cohorts_visible_to,
    is_course_available_to_organisation,
    learner_for_course,
    members_keeping_access,
    other_grants_for,
)
from freedom_ls.learner_management.utils import deactivate_cohort_registration
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.queries import LearnerRegistrationProgress
from freedom_ls.organisations.utils import get_default_organisation

__all__ = [
    "ADD_COHORT_REGISTRATION",
    "ADD_LEARNER_REGISTRATION",
    "ALREADY_DEACTIVATED_MESSAGE",
    "ALREADY_DEACTIVATED_TITLE",
    "ALREADY_REACTIVATED_MESSAGE",
    "ALREADY_REACTIVATED_TITLE",
    "ALREADY_RESTARTED_MESSAGE",
    "CHANGE_COHORT_REGISTRATION",
    "CHANGE_LEARNER_REGISTRATION",
    "KEEPING_NAMES_SHOWN",
    "CohortRegistrationDeactivation",
    "LearnerRegistrationDeactivation",
    "LearnerRegistrationReactivation",
    "LearnerRestart",
    "registration_changed_response",
]

ADD_COHORT_REGISTRATION = "freedom_ls_learner_management.add_cohortcourseregistration"
CHANGE_COHORT_REGISTRATION = (
    "freedom_ls_learner_management.change_cohortcourseregistration"
)
ADD_LEARNER_REGISTRATION = "freedom_ls_learner_management.add_learnercourseregistration"
CHANGE_LEARNER_REGISTRATION = (
    "freedom_ls_learner_management.change_learnercourseregistration"
)

KEEPING_NAMES_SHOWN = 10

ALREADY_DEACTIVATED_TITLE = "Registration already deactivated"
ALREADY_REACTIVATED_TITLE = "Registration already reactivated"
ALREADY_DEACTIVATED_MESSAGE = (
    "Someone else already deactivated this registration, so nothing was changed."
)
ALREADY_REACTIVATED_MESSAGE = (
    "Someone else already reactivated this registration, so nothing was changed."
)
ALREADY_RESTARTED_MESSAGE = "This course was already restarted."


def _refuse_already_deactivated(
    action: ConfirmAction, ctx: PanelContext
) -> HttpResponse:
    return action.refuse(
        ctx,
        ALREADY_DEACTIVATED_MESSAGE,
        title=ALREADY_DEACTIVATED_TITLE,
    )


class CohortRegistrationDeactivation(ConfirmAction):
    """Deactivates one active cohort course registration, after
    confirmation. The registration travels as a `registration` parameter
    and carries its own cohort and course, so the same dialog serves any
    page that lists registrations. A subclass narrows the rows it may reach
    and says how the page refreshes."""

    label = "Deactivate"
    action_name = "deactivate_cohort_registration"
    renders_in_footer = False
    capability = CHANGE_COHORT_REGISTRATION
    loading_text = "Deactivating…"
    template_name = (
        "educator_interface/modal/deactivate_cohort_registration_confirmation.html"
    )
    row_param = "registration"

    def registration_scope(
        self, ctx: PanelContext
    ) -> QuerySet[CohortCourseRegistration]:
        raise NotImplementedError

    def success_response(
        self, ctx: PanelContext, registration: CohortCourseRegistration
    ) -> HttpResponse:
        raise NotImplementedError

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[CohortCourseRegistration]:
        # Inactive rows stay reachable so a registration someone else
        # deactivated meanwhile is refused in the dialog instead of a 404.
        return self.registration_scope(ctx).select_related("cohort", "course")

    def _registration(self, ctx: PanelContext) -> CohortCourseRegistration:
        return cast(CohortCourseRegistration, self.get_row_object(ctx))

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if not self._registration(ctx).is_active:
            return _refuse_already_deactivated(self, ctx)
        return super().render_fragment(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        registration = self._registration(ctx)
        cohort = registration.cohort
        keeping = list(members_keeping_access(registration))
        member_count = cohort_learner_count(cohort)
        names = [learner.user.display_name for learner in keeping[:KEEPING_NAMES_SHOWN]]
        if len(keeping) > KEEPING_NAMES_SHOWN:
            names.append(f"{len(keeping) - KEEPING_NAMES_SHOWN} more")
        return {
            "cohort": cohort,
            "registration": registration,
            "course": registration.course,
            "losing_count": member_count - len(keeping),
            "losing_phrase": count_noun(Learner, member_count - len(keeping)),
            "keeping_names": join_prose(names),
        }

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        registration = self._registration(ctx)
        if not registration.is_active:
            return _refuse_already_deactivated(self, ctx)
        if not registration.cohort.is_active:
            return inactive_cohort_response(
                ctx, registration.cohort, "deactivate one of its course registrations"
            )
        deactivate_cohort_registration(
            registration, actor=cast("User", ctx.request.user), reason=ctx.reason
        )
        return self.success_response(ctx, registration)


def registration_changed_response(learner: Learner) -> HttpResponse:
    """The 204 every learner registration change answers with: both events,
    and the modal closed. The events name the learner and each of their course
    progress records, since an open learner course quick view refetches only
    for its record."""
    record_ids = CourseProgress.objects.filter(learner=learner).values_list(
        "pk", flat=True
    )
    ids = [str(learner.pk), *(str(pk) for pk in record_ids.order_by("pk"))]
    return changed_response({REGISTRATION_CHANGED: ids, LEARNER_CHANGED: ids})


class LearnerRegistrationDeactivation(ConfirmAction):
    """Deactivates one active individual course registration, after
    confirmation. The registration travels as a `registration` parameter and
    carries its own learner and course, so the same dialog serves any page
    that lists them. A subclass narrows the rows it may reach."""

    label = "Deactivate"
    action_name = "deactivate_registration"
    renders_in_footer = False
    capability = CHANGE_LEARNER_REGISTRATION
    loading_text = "Deactivating…"
    template_name = "educator_interface/modal/deactivate_registration_confirmation.html"
    row_param: str | None = "registration"

    def registration_scope(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        raise NotImplementedError

    def get_row_queryset(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        return (
            self.registration_scope(ctx)
            .filter(NOT_SUPERSEDED)
            .select_related("learner__user", "course")
        )

    def _registration(self, ctx: PanelContext) -> LearnerCourseRegistration:
        return cast(LearnerCourseRegistration, self.get_row_object(ctx))

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if not self._registration(ctx).is_active:
            return _refuse_already_deactivated(self, ctx)
        return super().render_fragment(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        registration = self._registration(ctx)
        learner = registration.learner
        request = cast(OrganisationScopedRequest, ctx.request)
        granting = other_grants_for(learner, registration.course)
        # A cohort the educator cannot see is never named.
        visible_ids = set(
            cohorts_visible_to(request.user, request.organisation).values_list(
                "pk", flat=True
            )
        )
        return {
            "learner": learner,
            "registration": registration,
            "course": registration.course,
            "keeping_cohorts": join_prose(
                [cohort.name for cohort in granting if cohort.pk in visible_ids]
            ),
            "keeps_access": bool(granting),
            # A deactivated learner cannot self-register, so the dialog only
            # promises reactivation through self-registration to an active one.
            "on_default_organisation": (
                learner.is_active
                and learner.organisation_id == get_default_organisation(learner.site).pk
            ),
        }

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        registration = self._registration(ctx)
        if not registration.is_active:
            return _refuse_already_deactivated(self, ctx)
        deactivate_registration(
            registration.learner,
            registration.course,
            actor=cast("User", ctx.request.user),
            reason=ctx.reason,
        )
        return registration_changed_response(registration.learner)


class LearnerRegistrationReactivation(ConfirmAction):
    """Reactivates one inactive individual course registration, after
    confirmation. Like deactivating, the registration travels as a
    `registration` parameter and carries its own learner and course."""

    label = "Reactivate"
    action_name = "reactivate_registration"
    renders_in_footer = False
    capability = CHANGE_LEARNER_REGISTRATION
    loading_text = "Reactivating…"
    template_name = "educator_interface/modal/reactivate_registration_confirmation.html"
    row_param: str | None = "registration"

    def registration_scope(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        raise NotImplementedError

    def get_row_queryset(
        self, ctx: PanelContext
    ) -> QuerySet[LearnerCourseRegistration]:
        return (
            self.registration_scope(ctx)
            .filter(NOT_SUPERSEDED)
            .select_related("learner__user", "course")
        )

    def _registration(self, ctx: PanelContext) -> LearnerCourseRegistration:
        return cast(LearnerCourseRegistration, self.get_row_object(ctx))

    def _refuse_already_reactivated(self, ctx: PanelContext) -> HttpResponse:
        return self.refuse(
            ctx,
            ALREADY_REACTIVATED_MESSAGE,
            title=ALREADY_REACTIVATED_TITLE,
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        if self._registration(ctx).is_active:
            return self._refuse_already_reactivated(ctx)
        return super().render_fragment(ctx)

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        registration = self._registration(ctx)
        return {
            "learner": registration.learner,
            "registration": registration,
            "course": registration.course,
        }

    def _refused(self, ctx: PanelContext, message: str) -> HttpResponse:
        context = self.get_context_data(ctx)
        context["refusal"] = message
        return render(ctx.request, self.template_name, context, status=422)

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        registration = self._registration(ctx)
        if registration.is_active:
            return self._refuse_already_reactivated(ctx)
        learner = registration.learner
        course = registration.course
        # The write gate accepts every public course, but an educator registers
        # only for courses available to the organisation.
        if not is_course_available_to_organisation(course, learner.organisation):
            return self._refused(ctx, COURSE_NOT_OPEN_MESSAGE)
        try:
            register_for_course(learner, course, actor=cast("User", ctx.request.user))
        except CourseNotOpenError as error:
            # The course may have gained organisations since the registration
            # was made, leaving it closed to this learner's organisation.
            return self._refused(ctx, str(error))
        return registration_changed_response(learner)


class LearnerRestart(ReasonMixin, ConfirmAction):
    """Restarts one learner's current run of one course, after confirmation.
    The course travels as the row parameter, so one dialog serves an
    individual and a cohort run. A subclass says which learner."""

    label = "Restart course"
    action_name = "restart_course"
    renders_in_footer = False
    capability = CHANGE_LEARNER_REGISTRATION
    reason_required = True
    confirm_label = "Restart course"
    confirm_variant = "error"
    loading_text = "Restarting…"
    template_name = "educator_interface/modal/restart_course_confirmation.html"
    row_param: str | None = "course"

    def learner(self, ctx: PanelContext) -> Learner:
        raise NotImplementedError

    def _visible_runs(self, ctx: PanelContext) -> list[LearnerRegistrationProgress]:
        learner = self.learner(ctx)
        request = cast(OrganisationScopedRequest, ctx.request)
        return ctx.once(
            (type(self), ctx.base_url, "visible_runs", learner.pk),
            lambda: visible_registrations_with_progress(learner, request),
        )

    def get_row_queryset(self, ctx: PanelContext) -> QuerySet[Course]:
        # The courses of the learner's current runs that this viewer may see:
        # the registrations the Courses tab lists for them, and no others. A
        # retired course cannot be restarted, so it is never a row this action
        # opens for.
        return Course.objects.not_retired().filter(
            pk__in=[entry.course.pk for entry in self._visible_runs(ctx)]
        )

    def _current_run(
        self, ctx: PanelContext
    ) -> tuple[LearnerCourseRegistration | CohortCourseRegistration, int | None]:
        """The registration that is the learner's current run of the course, and
        how far through it they are (None while nothing has been done on it).

        404 when that run is one this viewer may not see, such as a run through
        a cohort hidden from them while the course row they clicked is the
        learner's individual registration.
        """
        learner = self.learner(ctx)
        course = cast(Course, self.get_row_object(ctx))
        resolved = learner_for_course(learner.user, course)
        if resolved is None:
            raise Http404
        entry = next(
            (
                entry
                for entry in self._visible_runs(ctx)
                if entry.registration.pk == resolved.registration.pk
            ),
            None,
        )
        if entry is None:
            raise Http404
        if entry.progress_percentage is None or (
            entry.progress_percentage == 0 and entry.last_accessed_time is None
        ):
            return resolved.registration, None
        return resolved.registration, entry.progress_percentage

    def _course_label(self, ctx: PanelContext) -> str:
        request = cast(OrganisationScopedRequest, ctx.request)
        course = cast(Course, self.get_row_object(ctx))
        return course.label_for(request.organisation)

    def get_title(self, ctx: PanelContext) -> str:
        name = self.learner(ctx).user.display_name
        return f"Restart {name}'s {self._course_label(ctx)}?"

    def get_confirm_context(self, ctx: PanelContext) -> dict[str, object]:
        learner = self.learner(ctx)
        registration, percentage = self._current_run(ctx)
        return {
            "learner": learner,
            "course_label": self._course_label(ctx),
            "cohort": (
                registration.cohort
                if isinstance(registration, CohortCourseRegistration)
                else None
            ),
            "percentage": percentage,
            "is_own_course": ctx.request.user.pk == learner.user_id,
        }

    def get_hidden_fields(self, ctx: PanelContext) -> dict[str, str]:
        # The registration the dialog was opened on travels with the form, so a
        # submit can tell that the run was restarted in the meantime.
        registration, _ = self._current_run(ctx)
        return {
            **super().get_hidden_fields(ctx),
            "current_registration": str(registration.pk),
        }

    def _refuse_already_restarted(self, ctx: PanelContext) -> HttpResponse:
        return self.refuse(
            ctx, ALREADY_RESTARTED_MESSAGE, title="Course already restarted"
        )

    def handle_confirmed_submit(self, ctx: PanelContext) -> HttpResponse:
        learner = self.learner(ctx)
        course = cast(Course, self.get_row_object(ctx))
        # Refuses a run this viewer may not see before anything is changed.
        self._current_run(ctx)
        try:
            expected = UUID(ctx.request.POST.get("current_registration", ""))
        except ValueError:
            return self._refuse_already_restarted(ctx)
        try:
            restart_course(
                learner,
                course,
                actor=cast("User", ctx.request.user),
                reason=ctx.reason,
                expected_registration_id=expected,
            )
        except CourseAlreadyRestartedError:
            return self._refuse_already_restarted(ctx)
        except (CourseRestartError, CourseNotOpenError) as error:
            return self.refuse(ctx, str(error), title="Cannot restart this course")
        return registration_changed_response(learner)
