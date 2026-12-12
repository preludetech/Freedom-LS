# Run through manage.py shell. Prepares the "cohort admin of own vs other cohort"
# extra-attempts QA state: Other QA cohort, Wait-only quiz without a pass mark,
# and a presence rule on topic "First" of QA minimum learning time. Run AFTER
# qa_create_extra_attempts_scenario and qa_create_minimum_learning_time_course,
# then run qa_create_single_org_educator --cohort-name for each cohort admin and
# qa_extra_attempts_cohort_admins_staff_script.py.
# ruff: noqa: T201
from django.contrib.sites.models import Site

from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CoursePart,
    Topic,
)
from freedom_ls.form_engine.models import Form
from freedom_ls.learner_management.models import CohortMembership
from freedom_ls.organisations.utils import get_default_organisation
from freedom_ls.qa_helpers.management.commands.qa_create_cohort_administration_scenario import (
    _ensure_cohort,
)
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)

site = Site.objects.get(name="DemoDev")
_pin_current_site(site)
with _site_context(site):
    org = get_default_organisation(site)
    print("ORG", org.pk, org.slug, "site", site.pk, site.domain)

    other = _ensure_cohort(site, org, "Other QA cohort")
    members = CohortMembership._base_manager.filter(cohort=other)
    print(
        "OTHER COHORT",
        other.pk,
        other.name,
        "org",
        other.organisation.slug,
        "members",
        list(members.values_list("learner__user__email", flat=True)),
    )

    course = Course._base_manager.get(site=site, title="Extra attempts QA course")
    quiz = Form._base_manager.get(
        site=site,
        title="Wait-only quiz",
        pk__in=ContentCollectionItem._base_manager.filter(
            collection_id=course.pk
        ).values_list("child_id", flat=True),
    )
    print("QUIZ", quiz.pk, quiz.slug, "pass old", quiz.quiz_pass_percentage)
    quiz.quiz_pass_percentage = None
    quiz.save(update_fields=["quiz_pass_percentage"])
    quiz.refresh_from_db()
    print("QUIZ pass new", quiz.quiz_pass_percentage)

    mlt = Course._base_manager.get(site=site, slug="qa-minimum-learning-time")
    part = CoursePart._base_manager.get(
        site=site,
        title="Part with a total",
        pk__in=ContentCollectionItem._base_manager.filter(
            collection_id=mlt.pk
        ).values_list("child_id", flat=True),
    )
    topic = Topic._base_manager.get(
        site=site,
        title="First",
        pk__in=ContentCollectionItem._base_manager.filter(
            collection_id=part.pk
        ).values_list("child_id", flat=True),
    )
    placements = ContentCollectionItem._base_manager.filter(child_id=topic.pk)
    print(
        "TOPIC",
        topic.pk,
        topic.slug,
        "placements",
        list(placements.values_list("collection_id", flat=True)),
    )
    print(
        "TOPIC presence old",
        topic.presence_timeout_seconds,
        topic.presence_warning_seconds,
        topic.presence_exit,
    )
    topic.presence_timeout_seconds = 45
    topic.presence_warning_seconds = 20
    topic.save(update_fields=["presence_timeout_seconds", "presence_warning_seconds"])
    topic.refresh_from_db()
    print(
        "TOPIC presence new",
        topic.presence_timeout_seconds,
        topic.presence_warning_seconds,
        topic.presence_exit,
    )
    print(
        "PART",
        part.pk,
        part.slug,
        "presence",
        part.presence_timeout_seconds,
        part.presence_warning_seconds,
        part.presence_exit,
    )
