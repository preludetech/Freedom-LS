"""Signal receivers for the reports app.

Connected by `ReportsConfig.ready()`. A receiver in a module nothing imports
is never connected, and fails silently rather than loudly.
"""

from __future__ import annotations

from django.db.models import Model
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from freedom_ls.form_engine.models import FormProgress
from freedom_ls.form_engine.signals import form_attempt_moderated
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    CohortMembership,
)
from freedom_ls.learner_progress.extra_attempts import extra_attempts_changed
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.reports.models import GeneratedReport
from freedom_ls.reports.screen_cache import forget_cohort


@receiver(post_delete, sender=GeneratedReport)
def delete_report_file(
    sender: type[GeneratedReport], instance: GeneratedReport, **kwargs: object
) -> None:
    """Storage does not follow the row. An orphaned PDF is PII left behind.

    TODO: no retention/expiry policy exists yet for report files while their
    row is still alive — this only cleans up on delete. Do not remove this
    TODO without implementing retention.
    """
    if not instance.file:
        return
    instance.file.delete(save=False)


@receiver([post_save, post_delete], sender=CohortMembership)
@receiver([post_save, post_delete], sender=CohortCourseRegistration)
def forget_changed_cohort(
    sender: type[Model],
    instance: CohortMembership | CohortCourseRegistration,
    **kwargs: object,
) -> None:
    """A cached screen gather holds who is in the cohort and which courses it
    is registered for, so a change to either drops the cohort's entries.
    Progress writes are deliberately not watched: the cache is what keeps
    them off the hot path."""
    forget_cohort(instance.site_id, instance.cohort_id)


def _forget_cohorts_of_user(site_id: int, user_id: int) -> None:
    """Drop the cached screen report of every cohort the user belongs to.

    `_base_manager`, not `objects`: the callers run from `on_commit`, where no
    site context is set, and a membership that has gone inactive still sits in
    a cohort's cached report, so it is included."""
    cohort_ids = CohortMembership._base_manager.filter(
        site_id=site_id, learner__user_id=user_id
    ).values_list("cohort_id", flat=True)
    for cohort_id in cohort_ids:
        forget_cohort(site_id, cohort_id)


@receiver(form_attempt_moderated)
def forget_cohorts_on_form_attempt_moderated(
    sender: object, attempt: FormProgress, **kwargs: object
) -> None:
    """A cached screen report holds each learner's quiz scores, so a mark
    moderation drops the entry of every cohort the learner belongs to."""
    if attempt.user_id is None:
        return
    _forget_cohorts_of_user(attempt.site_id, attempt.user_id)


@receiver(extra_attempts_changed)
def forget_cohorts_on_extra_attempts_changed(
    sender: object, course_progress: CourseProgress, **kwargs: object
) -> None:
    """A cached screen report holds each learner's attempt status, so a give or
    a revoke drops the entry of every cohort the learner is in."""
    _forget_cohorts_of_user(course_progress.site_id, course_progress.learner.user_id)
