"""URL builders for notification categories that target educator-interface records."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from django.urls import reverse

from freedom_ls.content_engine.models import Course
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.learner_management.models import CohortCourseRegistration
from freedom_ls.organisations.models import Organisation

if TYPE_CHECKING:
    from panel_framework.models import BulkActionRun


def bulk_run_table_url(run: BulkActionRun) -> str | None:
    """The table the run was started from. An educator run is always scoped
    to an organisation; None once that organisation has been deleted, since
    nothing cascades to the run and there is no table left to link."""
    if run.scope is None:
        return None
    return reverse(
        "educator_interface:interface",
        kwargs={
            "organisation_slug": cast(Organisation, run.scope).slug,
            "path_string": run.table_key,
        },
    )


def missed_deadlines_url(target: CohortCourseRegistration | Course) -> str | None:
    """The cohort page for a cohort registration, the course page under the course's one
    organisation for a course, or None when it has none or several.

    Read from the organisations themselves, not Course.single_organisation, which
    returns None for the default organisation: a course in only that organisation still
    has its page there."""
    if isinstance(target, CohortCourseRegistration):
        cohort = target.cohort
        return interface_path(cohort.organisation, f"cohorts/{cohort.pk}")
    organisations = list(target.organisations.all())
    if len(organisations) != 1:
        return None
    return interface_path(organisations[0], f"courses/{target.pk}")
