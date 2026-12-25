"""The content preview seed builds in Your Brand and Northwind Logistics and is safe to run twice."""

from __future__ import annotations

from datetime import timedelta

import pytest

from django.conf import settings
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.utils import timezone

if "freedom_ls.qa_helpers" not in settings.INSTALLED_APPS:  # pragma: no cover
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.models import User
from freedom_ls.content_comments.factories import ContentCommentFactory
from freedom_ls.content_comments.models import ContentComment
from freedom_ls.content_comments.queries import comments_on
from freedom_ls.content_engine.models import (
    Course,
    CourseCategory,
    CoursePart,
    File,
    Topic,
)
from freedom_ls.form_engine.models import (
    Form,
    FormQuestion,
    FormQuestionVersion,
    save_question_version,
)
from freedom_ls.learner_management.models import Cohort, CohortMembership
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands import (
    qa_create_course_content_preview as seed,
)
from freedom_ls.qa_helpers.management.commands import (
    qa_create_learner_administration_scenario as learner_administration,
)
from freedom_ls.qa_helpers.tests.seed_identity import (
    TEST_DATA_PATTERN,
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import YOUR_BRAND_SLUG
from freedom_ls.role_based_permissions.models import SiteRoleAssignment

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


@pytest.fixture
def qa_site(mock_site_context) -> Site:
    site: Site = mock_site_context
    return site


SEED_EMAILS = [
    seed.LEARNER_EMAIL,
    seed.OTHER_LEARNER_EMAIL,
    seed.OTHER_EDUCATOR_EMAIL,
    seed.PICTURE_AUTHOR_EMAIL,
    seed.INITIALS_AUTHOR_EMAIL,
    seed.MAINTAINER_EMAIL,
    seed.SITE_ADMIN_EMAIL,
]


def _version_every_question() -> None:
    for question in FormQuestion._base_manager.all():
        save_question_version(question, list(question.options.all()), "")


def test_content_preview_rerun_removes_forms_whose_questions_have_versions(qa_site):
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    _version_every_question()
    versioned = set(
        FormQuestionVersion.unfiltered.values_list("question_id", flat=True)
    )

    call_command("qa_create_course_content_preview", site_name=qa_site.name)

    assert versioned
    assert not FormQuestion._base_manager.filter(pk__in=versioned).exists()


def test_content_preview_rerun_removes_comments_left_on_its_courses(qa_site):
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    course = Course.objects.get(slug=seed.PREVIEW_SLUG)
    ContentCommentFactory(course=course)

    call_command("qa_create_course_content_preview", site_name=qa_site.name)

    assert not ContentComment.objects.filter(course_id=course.pk).exists()


def _seeded_courses() -> list[Course]:
    return list(Course.objects.filter(slug__in=seed.ALL_SLUGS))


def _assert_one_row_per_person_cohort_and_course() -> None:
    assert User.objects.filter(email__in=SEED_EMAILS).count() == len(SEED_EMAILS)
    assert Cohort.objects.filter(name=seed.DEMODEV_COHORT).count() == 1
    assert Cohort.objects.filter(name=seed.OTHER_ORG_COHORT).count() == 1
    assert (
        CohortMembership.objects.filter(
            cohort__name__in=[seed.DEMODEV_COHORT, seed.OTHER_ORG_COHORT]
        ).count()
        == 2
    )
    assert Course.objects.filter(slug__in=seed.ALL_SLUGS).count() == len(seed.ALL_SLUGS)


def _assert_both_organisations_hold_real_looking_data() -> None:
    home_cohort = Cohort.objects.get(name=seed.DEMODEV_COHORT)
    other_cohort = Cohort.objects.get(name=seed.OTHER_ORG_COHORT)
    other_course = Course.objects.get(slug=seed.OTHER_SLUG)

    assert home_cohort.organisation.slug == YOUR_BRAND_SLUG
    assert other_cohort.organisation.slug == "northwind-logistics"
    assert list(other_course.organisations.values_list("slug", flat=True)) == [
        "northwind-logistics"
    ]

    titles = set(CoursePart.objects.values_list("title", flat=True))

    assert titles.isdisjoint({"Module one", "Empty module"})

    users = User.objects.filter(email__in=SEED_EMAILS)
    cohorts = Cohort.objects.filter(
        name__in=[seed.DEMODEV_COHORT, seed.OTHER_ORG_COHORT]
    )
    organisations = Organisation.objects.filter(
        slug__in=[YOUR_BRAND_SLUG, "northwind-logistics"]
    )
    titles = [course.title for course in Course.objects.filter(slug__in=seed.ALL_SLUGS)]

    assert identities_that_read_as_test_data(users, cohorts, organisations) == []
    assert [title for title in titles if "QA" in title] == []


def _assert_the_content_reads_as_real_and_is_shared() -> None:
    topics = Topic.objects.filter(slug__startswith=seed.PREVIEW_SLUG) | (
        Topic.objects.filter(slug__startswith=seed.OTHER_SLUG)
    )
    forms = Form.objects.filter(slug__startswith=seed.PREVIEW_SLUG)

    assert topics.exists()
    assert forms.exists()
    assert (
        identities_that_read_as_test_data(
            [],
            courses=_seeded_courses(),
            topics=topics,
            forms=forms,
        )
        == []
    )

    texts = [seed.CATEGORY_SLUG]
    texts += CourseCategory.objects.values_list("slug", flat=True)
    texts += File.objects.values_list("file_path", flat=True)
    texts += File.objects.values_list("original_filename", flat=True)

    assert [text for text in texts if TEST_DATA_PATTERN.search(text)] == []

    titles = [course.title for course in _seeded_courses()]
    learner_administration_titles = {
        title
        for title, _slug in (
            learner_administration.PUB_COURSE,
            learner_administration.HID_COURSE,
            learner_administration.SOON_COURSE,
            learner_administration.OTHER_COURSE,
        )
    }

    assert len(titles) == len(set(titles))
    assert set(titles).isdisjoint(learner_administration_titles)
    assert "Workplace Communication" not in titles

    course = Course.objects.get(slug=seed.PREVIEW_SLUG)

    assert [o.slug for o in course.organisations.all()] == [YOUR_BRAND_SLUG]
    assert [o.slug for o in course.shared_with.all()] == ["northwind-logistics"]
    assert [r.course_part.title for r in course.reference_parts.all()] == [
        "Style guide"
    ]


def _assert_the_site_roles_and_pictures(site: Site) -> None:
    roles = {
        a.user.email: a.role
        for a in SiteRoleAssignment.objects.filter(
            site=site,
            is_active=True,
            user__email__in=[
                seed.MAINTAINER_EMAIL,
                seed.SITE_ADMIN_EMAIL,
            ],
        ).select_related("user")
    }

    assert roles == {
        seed.MAINTAINER_EMAIL: "content_maintainer",
        seed.SITE_ADMIN_EMAIL: "site_admin",
    }

    assert User.objects.get(email=seed.PICTURE_AUTHOR_EMAIL).profile_picture
    assert not User.objects.get(email=seed.INITIALS_AUTHOR_EMAIL).profile_picture


def _assert_the_comments_cover_their_anchors_and_markers() -> None:
    course = Course.objects.get(slug=seed.PREVIEW_SLUG)
    comments = ContentComment.objects.filter(course=course)
    anchor_kinds = {
        None if c.content_type is None else c.content_type.model for c in comments
    }

    assert anchor_kinds == {None, "topic", "form", "formpage"}
    assert comments.count() == 18
    assert ContentComment.objects.filter(course__slug=seed.DRAFT_SLUG).count() == 0
    assert comments.filter(organisation__slug="northwind-logistics").count() == 1
    assert max(c.replies.count() for c in comments) == 2

    course = Course.objects.get(slug=seed.PREVIEW_SLUG)
    reading = Topic.objects.get(slug=f"{seed.PREVIEW_SLUG}-02_reading")
    old = Topic._base_manager.get(slug=f"{seed.PREVIEW_SLUG}-06_old_reading")
    welcome = Topic.objects.get(slug=f"{seed.PREVIEW_SLUG}-01_welcome")

    changed = comments_on(course, reading)
    (retired,) = comments_on(course, old)

    assert old.is_retired
    assert all(c.content_changed and not c.content_retired for c in changed)
    assert retired.content_retired
    assert not any(c.content_changed for c in comments_on(course, welcome))

    course = Course.objects.get(slug=seed.PREVIEW_SLUG)
    topics = Topic._base_manager.filter(slug__startswith=seed.PREVIEW_SLUG)
    missing = [
        comment.quote
        for topic in topics
        for comment in comments_on(course, topic)
        if comment.quote not in topic.content
    ]

    assert len(missing) == 1
    # One quote appears twice, so only its surrounding text says which is meant.
    reading = topics.get(slug=f"{seed.PREVIEW_SLUG}-02_reading")
    quotes = [c.quote for c in comments_on(course, reading) if c.quote]
    assert max(reading.content.count(quote) for quote in quotes) == 2


def _assert_the_comments_have_their_status_and_ages() -> None:
    course = Course.objects.get(slug=seed.PREVIEW_SLUG)
    welcome = Topic.objects.get(slug=f"{seed.PREVIEW_SLUG}-01_welcome")

    (reopened,) = [
        c for c in comments_on(course, welcome) if c.text == "Link to the style guide."
    ]
    (resolved,) = [
        c for c in comments_on(course, welcome) if c.text == "The intro repeats itself."
    ]

    assert resolved.status == ContentComment.Status.RESOLVED
    assert reopened.status == ContentComment.Status.OPEN
    assert [s.status for s in reopened.status_changes.all()] == [
        ContentComment.Status.RESOLVED,
        ContentComment.Status.OPEN,
    ]

    quiz = Form.objects.get(slug=f"{seed.PREVIEW_SLUG}-module-quiz")

    resolved = [
        c
        for c in comments_on(Course.objects.get(slug=seed.PREVIEW_SLUG), quiz)
        if c.status == ContentComment.Status.RESOLVED
    ]

    assert [c.is_quiz_comment for c in resolved] == [True]

    written = [comment.created_at for comment in ContentComment.objects.all()]

    assert len({moment.date() for moment in written}) == len(written)
    assert max(written) <= timezone.now() - timedelta(days=1)

    aged = {
        days: ContentComment.objects.get(text=text).created_at.date()
        for days, text in seed.AGED_COMMENTS.items()
    }
    assert aged == {
        days: (timezone.now() - timedelta(days=days)).date()
        for days in seed.AGED_COMMENTS
    }


def _content_counts() -> tuple[int, int, int, int]:
    return (
        Course.objects.count(),
        CoursePart.objects.count(),
        Topic.objects.count(),
        Form.objects.count(),
    )


def test_two_runs_build_one_real_looking_course_with_its_comments(
    qa_site: Site,
) -> None:
    call_command("qa_create_course_content_preview", site_name=qa_site.name)
    counts = _content_counts()

    call_command("qa_create_course_content_preview", site_name=qa_site.name)

    assert _content_counts() == counts
    _assert_one_row_per_person_cohort_and_course()
    _assert_both_organisations_hold_real_looking_data()
    _assert_the_content_reads_as_real_and_is_shared()
    _assert_the_site_roles_and_pictures(qa_site)
    _assert_the_comments_cover_their_anchors_and_markers()
    _assert_the_comments_have_their_status_and_ages()
