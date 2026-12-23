from __future__ import annotations

from panel_framework.views import (
    NavGroup,
    build_menu_items,
    panel_framework_view,
    scope_create_view,
    scope_root_view,
    sections_by_url_name,
)

from django.contrib.auth.decorators import login_required
from django.http import (
    HttpRequest,
    HttpResponse,
    StreamingHttpResponse,
)
from django.urls import reverse

from freedom_ls.base.viewer_zone import in_viewer_zone
from freedom_ls.comms.views import login_required_htmx_to
from freedom_ls.educator_interface.panels.audit_log.config import AuditLogConfig
from freedom_ls.educator_interface.panels.cohort.config import CohortConfig
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.content_comments.config import (
    ContentCommentConfig,
)
from freedom_ls.educator_interface.panels.course.config import CourseConfig
from freedom_ls.educator_interface.panels.dashboard.config import DashboardConfig
from freedom_ls.educator_interface.panels.learner.config import LearnerConfig
from freedom_ls.educator_interface.panels.learner.form_answers import (
    FormAnswersConfig,
)
from freedom_ls.educator_interface.panels.learner.learner_course import (
    LearnerCourseConfig,
)
from freedom_ls.educator_interface.panels.learner.quiz_attempt import (
    QuizAttemptConfig,
)
from freedom_ls.educator_interface.panels.organisation_settings.config import (
    OrganisationSettingsConfig,
)
from freedom_ls.educator_interface.panels.staff.config import StaffConfig
from freedom_ls.educator_interface.scoping import (
    EDUCATOR_SCOPE,
    INTERFACE_URL_NAME,
)

# TODO
# Data Tables
# top level filters (searchable dropdown)
#   use HTMX to only reload that one panel
# Bulk delete
# Export as csv
#
# instance edit
# instance, other actions (eg: send_email)


interface_config = [
    NavGroup(
        "Teaching",
        [
            DashboardConfig,
            CohortConfig,
            LearnerConfig,
            QuizAttemptConfig,
            FormAnswersConfig,
            LearnerCourseConfig,
            CourseConfig,
            ContentCommentConfig,
        ],
    ),
    NavGroup(
        "Administration",
        [StaffConfig, AuditLogConfig, OrganisationSettingsConfig],
    ),
]


@login_required
def interface_root(request: HttpRequest) -> HttpResponse:
    """Redirect a bare /educator/ to a concrete organisation URL.

    The session remembers the last-visited organisation only to decide this
    redirect, and that value is re-authorised on every use: once a URL
    names an organisation, the URL always wins over the session.
    """
    return scope_root_view(
        request,
        config=interface_config,
        scope_config=EDUCATOR_SCOPE,
        url_name=INTERFACE_URL_NAME,
        template_name="educator_interface/interface.html",
    )


# Reached only by htmx, so an expired session must reload the page into login
# rather than swap the login page into the dialog.
@login_required_htmx_to("educator_interface:root")
def scope_create(request: HttpRequest) -> HttpResponse:
    """The dialog that creates an organisation, and the POST that saves it."""
    return scope_create_view(
        request,
        config=interface_config,
        scope_config=EDUCATOR_SCOPE,
        url_name=INTERFACE_URL_NAME,
    )


def standalone_page_context(
    request: OrganisationScopedRequest, heading: str, section: str
) -> dict[str, object]:
    """The shell context for a page outside the panel framework: the menu
    with `section` marked, and a trail back to the section, shaped like the
    one an instance page gets so the shell renders it as a back link."""
    extra_url_kwargs = request.panel_url_kwargs
    url_name = INTERFACE_URL_NAME
    # The switcher links to the same path in another organisation; a run or
    # import belongs to one organisation, so the other lands on the section.
    request.path_string = section
    section_config = sections_by_url_name(interface_config)[section]
    return {
        "menu_groups": build_menu_items(
            interface_config,
            url_name,
            request,
            active_section=section,
            extra_url_kwargs=extra_url_kwargs,
        ),
        "breadcrumbs": [
            {
                "label": section_config.menu_label,
                "url": reverse(
                    url_name, kwargs={"path_string": section, **extra_url_kwargs}
                ),
            },
            {"label": heading},
        ],
        "heading": heading,
    }


@login_required
@in_viewer_zone
def interface(
    request: HttpRequest, organisation_slug: str, path_string: str = ""
) -> HttpResponse | StreamingHttpResponse:
    """Serve the panel framework for the organisation named in the URL."""
    return panel_framework_view(
        config=interface_config,
        request=request,
        path_string=path_string,
        template_name="educator_interface/interface.html",
        url_name=INTERFACE_URL_NAME,
        scope_config=EDUCATOR_SCOPE,
    )
