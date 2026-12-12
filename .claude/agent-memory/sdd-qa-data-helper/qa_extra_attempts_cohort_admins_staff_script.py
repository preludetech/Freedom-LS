# Run through manage.py shell after qa_create_single_org_educator --cohort-name
# has made cohort-admin-own / cohort-admin-other. Adds the StaffMember rows
# extra-viewer has, then prints both admins' state, extra-viewer's for
# comparison, and extra-waiting's Quiz results as the learner course page builds them.
# ruff: noqa: T201
from allauth.account.models import EmailAddress

from django.contrib.sites.models import Site

from freedom_ls.accounts.models import LegalConsent, User
from freedom_ls.content_engine.models import Course
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    StaffMember,
)
from freedom_ls.learner_management.utils import ensure_staff_member
from freedom_ls.learner_progress.queries import course_progress_for
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.reports.gather import gather_learner_course_details
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment

site = Site.objects.get(name="DemoDev")
_pin_current_site(site)
with _site_context(site):
    org = get_default_organisation(site)
    for email in ("cohort-admin-own@example.com", "cohort-admin-other@example.com"):
        ensure_staff_member(User._base_manager.get(site=site, email=email), org)
    for email in (
        "extra-viewer@example.com",
        "cohort-admin-own@example.com",
        "cohort-admin-other@example.com",
    ):
        u = User._base_manager.get(site=site, email=email)
        print(
            "USER",
            u.pk,
            u.email,
            "staff",
            u.is_staff,
            "super",
            u.is_superuser,
            "active",
            u.is_active,
            "pw ok",
            u.check_password(email),
        )
        print(
            "  email",
            list(
                EmailAddress.objects.filter(user=u).values_list("verified", "primary")
            ),
        )
        print(
            "  consents",
            list(
                LegalConsent._base_manager.filter(user=u).values_list(
                    "document_type", flat=True
                )
            ),
        )
        print(
            "  staff rows",
            list(
                StaffMember._base_manager.filter(user=u).values_list(
                    "pk", "organisation__slug", "is_active"
                )
            ),
        )
        for a in ObjectRoleAssignment._base_manager.filter(user=u).select_related(
            "content_type"
        ):
            print(
                "  grant",
                a.pk,
                a.role,
                a.content_type.model,
                a.content_type.get_object_for_this_type(pk=a.object_id),
                "active",
                a.is_active,
            )
        print("  learner", Learner._base_manager.filter(user=u).exists())

    course = Course._base_manager.get(site=site, title="Extra attempts QA course")
    print("COURSE", course.pk, course.slug)
    learner = Learner._base_manager.select_related("user").get(
        user__email="extra-waiting@example.com"
    )
    reg = CohortCourseRegistration._base_manager.get(
        cohort__name="Extra attempts QA cohort", course=course
    )
    record = course_progress_for(learner.user, course)
    print(
        "WAITING record",
        record.pk,
        f"/educator/organisations/{org.slug}/learner-courses/{record.pk}",
    )
    (detail,) = gather_learner_course_details(learner, [reg], site.pk)
    for q in detail.quiz_results:
        print(
            "  quiz result",
            q.title,
            "pass",
            q.pass_percentage,
            "passed",
            q.passed,
            "attempts",
            len(q.attempts),
            "latest",
            q.latest_percentage,
        )
    print(
        "OTHER COHORT members",
        list(
            CohortMembership._base_manager.filter(
                cohort__name="Other QA cohort"
            ).values_list("learner__user__email", flat=True)
        ),
    )
