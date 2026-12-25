"""Tests for the individual query loaders in freedom_ls.reports.indexes.

These cover what the pure tests in test_gather_helpers.py structurally cannot:
the orderings, `select_related` calls and site filters that only exist in SQL,
and the per-loader query counts. A per-loader count says *which* stage
regressed, where the whole-function bound in test_gather.py only says that one
did.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
import time_machine
from PIL import Image

from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.factories import (
    ActivityFactory,
    ContentCollectionItemFactory,
    CourseFactory,
    CoursePartFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import Course, CoursePart, Topic
from freedom_ls.form_engine.enums import CompletionReason
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    MarkModerationFactory,
    QuestionAnswerFactory,
    QuestionOptionFactory,
    served_paper_of,
    served_papers_over_seeds,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    QuestionType,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.learner_actions import restart_course
from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.models import CourseProgress
from freedom_ls.learner_progress.tests.helpers import course_progress_record
from freedom_ls.learner_progress.utils import ensure_course_progress_record
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.validators import MAX_BYTES, MAX_DIMENSION
from freedom_ls.reports.gather import (
    _build_course_section,
    _build_learner_detail,
    build_confusions_by_quiz,
    tally_quiz_answers,
)
from freedom_ls.reports.indexes import (
    ReportTooLargeError,
    _registration_filter,
    _registration_ids,
    build_course_catalogue,
    build_question_index,
    build_sat_questions,
    index_distractors,
    learner_sort_key,
    load_active_memberships,
    load_distractor_rows,
    load_first_attempt_ids,
    load_form_progress_rows,
    load_mark_moderations_by_pair,
    load_organisation_logo_data_uri,
    load_progress_index,
    load_quiz_questions,
    load_registrations,
    load_restarted_runs,
    load_roster,
    load_selected_options_by_pair,
    load_topic_progress_rows,
    resolve_site_name,
)
from freedom_ls.reports.tests.helpers import form_progress, topic_progress
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.images import (
    break_png_chunk_crc,
    gif_bytes,
    jpeg_bytes,
    png_bytes,
)
from freedom_ls.tests.retire import retire, retired

pytestmark = pytest.mark.django_db


def _attach(collection: object, child: object, order: int = 0) -> None:
    ContentCollectionItemFactory(
        collection_object=collection, child_object=child, order=order
    )


def _cohort_registered_for(
    course: Course, *, learner_count: int = 1
) -> tuple[CohortCourseRegistration, list[CourseProgress]]:
    """A cohort registered for `course`, and one record per member.

    Every loader below reads through the record, so a member with no record
    has nothing for them to find.
    """
    cohort = CohortFactory()
    registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
        cohort=cohort, course=course
    )
    records = []
    for _ in range(learner_count):
        user = UserFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=user)
        records.append(course_progress_record(registration.course, user))
    return registration, records


def _own_registration_and_record(
    record: CourseProgress,
) -> tuple[LearnerCourseRegistration, CourseProgress]:
    """The same learner's own registration for the same course, and its record."""
    registration: LearnerCourseRegistration = LearnerCourseRegistrationFactory(
        learner=record.learner, course=record.course
    )
    return registration, ensure_course_progress_record(
        registration.learner, registration.course, registration
    )


def _second_record_for(record: CourseProgress) -> CourseProgress:
    """The record under the same learner's own registration for the same course."""
    return _own_registration_and_record(record)[1]


class TestLoadRegistrations:
    def test_active_registrations_come_before_inactive_ones(self, mock_site_context):
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="A Retired"), is_active=False
        )
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Z Running"), is_active=True
        )

        registrations = load_registrations(cohort, mock_site_context.pk)

        assert [reg.course.title for reg in registrations] == [
            "Z Running",
            "A Retired",
        ]

    def test_registrations_are_ordered_by_course_title_within_a_group(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Beta")
        )
        CohortCourseRegistrationFactory(
            cohort=cohort, course=CourseFactory(title="Alpha")
        )

        registrations = load_registrations(cohort, mock_site_context.pk)

        assert [reg.course.title for reg in registrations] == ["Alpha", "Beta"]

    def test_a_registration_on_another_site_is_excluded(self, mock_site_context):
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=CourseFactory())
        other_site = SiteFactory(name="Other", domain="other.test")

        assert load_registrations(cohort, other_site.pk) == []

    def test_registrations_and_their_courses_are_read_in_one_query(
        self, mock_site_context, django_assert_num_queries
    ):
        cohort = CohortFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=CourseFactory())
        CohortCourseRegistrationFactory(cohort=cohort, course=CourseFactory())

        with django_assert_num_queries(1):
            registrations = load_registrations(cohort, mock_site_context.pk)
            # select_related, so reading the course title adds nothing.
            [reg.course.title for reg in registrations]


class TestLoadRoster:
    def test_learners_are_ordered_by_surname(self, mock_site_context):
        cohort = CohortFactory()
        zeta = CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(first_name="Ada", last_name="Zeta")
        )
        alpha = CohortMembershipFactory(
            cohort=cohort, learner__user=UserFactory(first_name="Bo", last_name="Alpha")
        )

        roster = load_roster(cohort, mock_site_context.pk)

        assert roster.learner_ids == [alpha.learner_id, zeta.learner_id]

    def test_the_roster_is_keyed_on_the_learner_and_carries_the_user(
        self, mock_site_context
    ):
        """The key moved to the Learner; the value is still what the report prints."""
        cohort = CohortFactory()
        user = UserFactory(first_name="Ada", last_name="Lovelace")
        membership = CohortMembershipFactory(cohort=cohort, learner__user=user)

        roster = load_roster(cohort, mock_site_context.pk)

        assert roster.learners_by_id == {membership.learner_id: user}

    def test_a_learner_with_no_surname_is_keyed_by_their_email(self, mock_site_context):
        cohort = CohortFactory()
        membership = CohortMembershipFactory(
            cohort=cohort,
            learner__user=UserFactory(
                first_name="", last_name="", email="aaa@example.test"
            ),
        )

        roster = load_roster(cohort, mock_site_context.pk)

        assert roster.sort_key_by_id[membership.learner_id] == ("aaa@example.test", "")

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_a_cohort_over_the_limit_is_refused(self, mock_site_context):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        with pytest.raises(ReportTooLargeError) as refusal:
            load_roster(cohort, mock_site_context.pk)

        assert (refusal.value.learner_count, refusal.value.limit) == (2, 1)

    @override_settings(REPORTS_MAX_LEARNERS=2)
    def test_a_cohort_exactly_at_the_limit_is_allowed(self, mock_site_context):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        assert len(load_roster(cohort, mock_site_context.pk).learner_ids) == 2

    def test_members_and_their_users_are_read_in_one_query(
        self, mock_site_context, django_assert_num_queries
    ):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        with django_assert_num_queries(1):
            roster = load_roster(cohort, mock_site_context.pk)
            [user.display_name for user in roster.learners_by_id.values()]

    def test_a_removed_learner_is_absent_from_the_roster(self, mock_site_context):
        cohort = CohortFactory()
        kept = CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(
            cohort=cohort,
            learner=LearnerFactory(
                user=UserFactory(),
                organisation=cohort.organisation,
                is_active=False,
            ),
        )

        roster = load_roster(cohort, mock_site_context.pk)

        assert roster.learner_ids == [kept.learner_id]

    @override_settings(REPORTS_MAX_LEARNERS=1)
    def test_a_removed_learner_does_not_count_toward_the_limit(self, mock_site_context):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(
            cohort=cohort,
            learner=LearnerFactory(
                user=UserFactory(),
                organisation=cohort.organisation,
                is_active=False,
            ),
        )

        assert len(load_roster(cohort, mock_site_context.pk).learner_ids) == 1


class TestLoadActiveMemberships:
    def test_a_removed_learner_is_excluded(self, mock_site_context):
        cohort = CohortFactory()
        kept = CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(
            cohort=cohort,
            learner=LearnerFactory(
                user=UserFactory(),
                organisation=cohort.organisation,
                is_active=False,
            ),
        )

        memberships = load_active_memberships(cohort, mock_site_context.pk)

        assert list(memberships) == [kept]

    def test_members_and_their_users_are_read_in_one_query(
        self, mock_site_context, django_assert_num_queries
    ):
        cohort = CohortFactory()
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())
        CohortMembershipFactory(cohort=cohort, learner__user=UserFactory())

        with django_assert_num_queries(1):
            memberships = load_active_memberships(cohort, mock_site_context.pk)
            [m.learner.user.display_name for m in memberships]


class TestLearnerSortKey:
    def test_surname_comes_first_then_first_name(self, mock_site_context):
        user = UserFactory(first_name=" Ada ", last_name=" Zeta ")

        assert learner_sort_key(user) == ("Zeta", "Ada")

    def test_a_missing_surname_falls_back_to_the_email(self, mock_site_context):
        user = UserFactory(first_name="", last_name="", email="a@example.test")

        assert learner_sort_key(user) == ("a@example.test", "")


class TestBuildCourseCatalogue:
    def test_an_activity_is_excluded_from_the_item_list(self, mock_site_context):
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        topic = TopicFactory()
        _attach(course, topic, order=0)
        _attach(course, ActivityFactory(), order=1)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.all_items == [topic]

    def test_a_placement_whose_content_row_is_gone_is_left_out(
        self, mock_site_context: Site
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        topic = TopicFactory()
        _attach(course, topic, order=0)
        gone = TopicFactory()
        _attach(course, gone, order=1)
        Topic.objects.filter(pk=gone.pk).delete()

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.all_items == [topic]

    def test_a_survey_is_a_form_but_not_a_quiz(self, mock_site_context):
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        survey = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
        _attach(course, survey)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.form_ids == {survey.id}
        assert catalogue.quiz_form_ids == set()

    def test_quizzes_are_ordered_by_their_position_in_the_course(
        self, mock_site_context
    ):
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        first = FormFactory(title="First", strategy=FormStrategy.QUIZ)
        second = FormFactory(title="Second", strategy=FormStrategy.QUIZ)
        _attach(course, first, order=0)
        _attach(course, second, order=1)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.ordered_quiz_form_ids == [first.id, second.id]

    def test_a_retired_topic_and_form_stay_in_the_catalogue_and_are_recorded_as_retired(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        live = TopicFactory()
        gone_topic = retired(TopicFactory())
        gone_form = retired(FormFactory(strategy=FormStrategy.QUIZ))
        for order, child in enumerate([live, gone_topic, gone_form]):
            _attach(course, child, order=order)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.all_items == [live, gone_topic, gone_form]
        assert catalogue.retired_item_ids == {gone_topic.id, gone_form.id}
        assert catalogue.quiz_form_ids == {gone_form.id}

    def test_content_under_a_retired_part_is_recorded_as_retired_and_live_content_is_not(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        live = TopicFactory()
        part = retired(CoursePartFactory())
        topic_in_part = TopicFactory()
        form_in_part = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, live, order=0)
        _attach(course, part, order=1)
        _attach(part, topic_in_part, order=0)
        _attach(part, form_in_part, order=1)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.all_items == [live, topic_in_part, form_in_part]
        assert catalogue.retired_item_ids == {topic_in_part.id, form_in_part.id}

    def test_an_item_retired_in_one_course_and_live_in_another_is_retired_only_there(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        gone_in, live_in = CourseFactory(), CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=gone_in)
        CohortCourseRegistrationFactory(cohort=cohort, course=live_in)
        shared = TopicFactory()
        part = retired(CoursePartFactory())
        _attach(gone_in, part, order=0)
        _attach(part, shared, order=0)
        _attach(live_in, shared, order=0)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.retired_item_ids_by_course == {
            gone_in.id: {shared.id},
            live_in.id: frozenset(),
        }
        assert catalogue.retired_item_ids == frozenset()

    def test_a_retired_course_leaves_out_only_the_items_retired_before_it(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        course: Course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        earlier_item: Topic = TopicFactory()
        same_save_item: Topic = TopicFactory()
        part_item: Topic = TopicFactory()
        live_item: Topic = TopicFactory()
        part: CoursePart = CoursePartFactory()
        for order, child in enumerate([earlier_item, same_save_item, part, live_item]):
            _attach(course, child, order=order)
        _attach(part, part_item, order=0)
        retire(earlier_item, at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
        retire(part, at=datetime(2026, 12, 2, 10, 0, tzinfo=UTC))
        saved_at = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
        retire(same_save_item, at=saved_at)
        retire(course, at=saved_at)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.uncounted_item_ids_by_course == {
            course.id: {earlier_item.id, part_item.id}
        }
        assert catalogue.retired_item_ids_by_course == {
            course.id: {earlier_item.id, same_save_item.id, part_item.id}
        }

    def test_a_retired_course_counts_a_topic_still_placed_live_beside_an_earlier_retired_part(
        self, mock_site_context: object
    ) -> None:
        """A topic placed twice dropped out when only one placement had gone."""
        cohort = CohortFactory()
        course: Course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        shared: Topic = TopicFactory()
        part: CoursePart = CoursePartFactory()
        _attach(course, shared, order=0)
        _attach(course, part, order=1)
        _attach(part, shared, order=0)
        retire(part, at=datetime(2026, 12, 2, 10, 0, tzinfo=UTC))
        retire(course, at=datetime(2026, 12, 8, 10, 0, tzinfo=UTC))

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.uncounted_item_ids_by_course == {course.id: frozenset()}

    def test_a_live_course_leaves_out_its_retired_items(
        self, mock_site_context: object
    ) -> None:
        cohort = CohortFactory()
        course = CourseFactory()
        CohortCourseRegistrationFactory(cohort=cohort, course=course)
        gone: Topic = TopicFactory()
        kept: Topic = TopicFactory()
        _attach(course, gone, order=0)
        _attach(course, kept, order=1)
        retire(gone)

        catalogue = build_course_catalogue(
            load_registrations(cohort, mock_site_context.pk)
        )

        assert catalogue.uncounted_item_ids_by_course == {course.id: {gone.id}}

    def test_the_query_count_does_not_grow_with_the_number_of_courses(
        self, mock_site_context, django_assert_max_num_queries
    ):
        def registrations_for(course_count: int) -> list[LearnerCourseRegistration]:
            registrations = []
            for _ in range(course_count):
                course = CourseFactory()
                part = CoursePartFactory()
                _attach(course, part, order=0)
                _attach(part, TopicFactory(), order=0)
                _attach(part, FormFactory(), order=1)
                _attach(course, TopicFactory(), order=1)
                _attach(course, FormFactory(), order=2)
                registration: LearnerCourseRegistration = (
                    LearnerCourseRegistrationFactory(course=course)
                )
                registrations.append(registration)
            return registrations

        def measure(registrations: list[LearnerCourseRegistration]) -> int:
            ContentType.objects.clear_cache()
            with CaptureQueriesContext(connection) as queries:
                build_course_catalogue(registrations)
            return len(queries)

        one = registrations_for(1)
        four = registrations_for(4)

        single_course_queries = measure(one)

        with django_assert_max_num_queries(single_course_queries):
            ContentType.objects.clear_cache()
            build_course_catalogue(four)


class TestRegistrationIds:
    def test_each_kind_is_split_into_its_own_column(self, mock_site_context):
        course = CourseFactory()
        cohort_registration, (record,) = _cohort_registered_for(course)
        own_registration, _ = _own_registration_and_record(record)

        ids = _registration_ids([cohort_registration, own_registration])

        assert ids.cohort == [cohort_registration.pk]
        assert ids.individual == [own_registration.pk]

    def test_the_filter_reads_only_records_minted_by_the_given_registrations(
        self, mock_site_context
    ):
        course = CourseFactory()
        _, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        ids = _registration_ids([own_registration])

        records = CourseProgress.objects.filter(_registration_filter("", ids))

        assert list(records) == [own_record]


class TestRestartedMembers:
    def _restarted(
        self, mock_site_context: Site
    ) -> tuple[
        CohortCourseRegistration, CourseProgress, LearnerCourseRegistration, Topic
    ]:
        course = CourseFactory()
        topic: Topic = TopicFactory()
        _attach(course, topic)
        registration, (record,) = _cohort_registered_for(course)
        topic_progress(record, topic, complete_time=timezone.now())
        learner = record.learner
        restart = restart_course(
            learner, course, actor=UserFactory(), reason="Fresh start"
        )
        return registration, record, restart, topic

    def test_a_closed_cohort_record_is_not_read(self, mock_site_context: Site) -> None:
        registration, record, _, topic = self._restarted(mock_site_context)

        rows = load_topic_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {topic.id}
        )

        assert rows == []

    def test_the_restart_registrations_record_is_read_in_its_place(
        self, mock_site_context: Site
    ) -> None:
        registration, record, restart, topic = self._restarted(mock_site_context)
        new_record = ensure_course_progress_record(
            record.learner, record.course, restart
        )
        topic_progress(new_record, topic, complete_time=timezone.now())

        rows = load_topic_progress_rows(
            mock_site_context.pk,
            [registration, restart],
            [record.learner_id],
            {topic.id},
        )

        assert [row[0] for row in rows] == [record.learner_id]

    def test_the_restart_registration_is_found_by_learner_and_course(
        self, mock_site_context: Site
    ) -> None:
        registration, record, restart, _ = self._restarted(mock_site_context)
        roster = load_roster(registration.cohort, mock_site_context.pk)

        runs = load_restarted_runs(mock_site_context.pk, [registration], roster)

        assert runs.registrations == [restart]
        assert runs.course_ids_by_learner == {
            record.learner_id: frozenset({record.course_id})
        }

    def test_a_cohort_without_restarts_finds_none(
        self, mock_site_context: Site
    ) -> None:
        registration, _ = _cohort_registered_for(CourseFactory())
        roster = load_roster(registration.cohort, mock_site_context.pk)

        runs = load_restarted_runs(mock_site_context.pk, [registration], roster)

        assert (runs.registrations, runs.course_ids_by_learner) == ([], {})


class TestLoadTopicProgressRows:
    def test_only_the_named_learners_rows_are_read(self, mock_site_context):
        course = CourseFactory()
        topic = TopicFactory()
        _attach(course, topic)
        registration, (record, other_record) = _cohort_registered_for(
            course, learner_count=2
        )
        topic_progress(record, topic, complete_time=timezone.now())
        topic_progress(other_record, topic, complete_time=timezone.now())

        rows = load_topic_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {topic.id}
        )

        assert [row[0] for row in rows] == [record.learner_id]

    def test_a_row_under_another_registration_is_not_read(self, mock_site_context):
        """The same person, the same topic, their own separate enrolment."""
        course = CourseFactory()
        topic = TopicFactory()
        _attach(course, topic)
        registration, (record,) = _cohort_registered_for(course)
        topic_progress(_second_record_for(record), topic, complete_time=timezone.now())

        rows = load_topic_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {topic.id}
        )

        assert rows == []

    def test_an_individual_registrations_rows_are_read_when_it_is_passed(
        self, mock_site_context
    ):
        course = CourseFactory()
        topic = TopicFactory()
        _attach(course, topic)
        _, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        topic_progress(own_record, topic, complete_time=timezone.now())

        rows = load_topic_progress_rows(
            mock_site_context.pk,
            [own_registration],
            [own_record.learner_id],
            {topic.id},
        )

        assert [row[0] for row in rows] == [own_record.learner_id]

    def test_rows_are_keyed_by_course_progress_record_when_asked(
        self, mock_site_context
    ):
        course = CourseFactory()
        topic = TopicFactory()
        _attach(course, topic)
        cohort_registration, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        topic_progress(cohort_record, topic, complete_time=timezone.now())
        topic_progress(own_record, topic, complete_time=timezone.now())

        rows = load_topic_progress_rows(
            mock_site_context.pk,
            [cohort_registration, own_registration],
            [cohort_record.learner_id],
            {topic.id},
            keyed_by="course_progress",
        )

        assert sorted(row[0] for row in rows) == sorted(
            [cohort_record.pk, own_record.pk]
        )

    def test_rows_are_read_in_one_query(
        self, mock_site_context, django_assert_num_queries
    ):
        course = CourseFactory()
        topic = TopicFactory()
        _attach(course, topic)
        registration, (record,) = _cohort_registered_for(course)
        topic_progress(record, topic, complete_time=timezone.now())

        with django_assert_num_queries(1):
            load_topic_progress_rows(
                mock_site_context.pk, [registration], [record.learner_id], {topic.id}
            )


class TestLoadFormProgressRows:
    def test_completed_sittings_arrive_newest_first(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            older = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            newer = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )

        rows = load_form_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        )

        assert [row.id for row in rows] == [newer.id, older.id]

    def test_sittings_with_equal_times_fall_back_to_pk_mirroring_the_numbering_order(
        self, mock_site_context: Site
    ) -> None:
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            sittings = [
                form_progress(record, quiz, completed_time=timezone.now(), scores={})
                for _ in range(4)
            ]
        by_pk = sorted(sitting.pk for sitting in sittings)

        rows = load_form_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        )

        assert [row.id for row in rows] == by_pk[::-1]

    def test_an_incomplete_sitting_sorts_after_every_completed_one(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        started = form_progress(record, quiz, completed_time=None)
        done = form_progress(record, quiz, completed_time=timezone.now(), scores={})

        rows = load_form_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        )

        assert [row.id for row in rows] == [done.id, started.id]

    def test_a_sitting_under_another_registration_is_not_read(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        form_progress(
            _second_record_for(record),
            quiz,
            completed_time=timezone.now(),
            scores={},
        )

        rows = load_form_progress_rows(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        )

        assert rows == []

    def test_reading_each_rows_form_and_record_issues_no_further_query(
        self, mock_site_context, django_assert_num_queries
    ):
        """select_related down the course_attempt chain keeps the fold query-free."""
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        form_progress(record, quiz, completed_time=timezone.now(), scores={})
        form_progress(record, quiz, completed_time=timezone.now(), scores={})

        with django_assert_num_queries(1):
            rows = load_form_progress_rows(
                mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
            )
            [
                (
                    row.form.quiz_pass_percentage,
                    row.course_attempt.course_progress.learner_id,
                )
                for row in rows
            ]


class TestLoadProgressIndexKeyedByCourseProgress:
    def test_one_course_held_two_ways_gives_two_keys_whose_completions_never_merge(
        self, mock_site_context
    ):
        course = CourseFactory()
        topic = TopicFactory()
        other_topic = TopicFactory()
        _attach(course, topic, order=0)
        _attach(course, other_topic, order=1)
        cohort_registration, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        topic_progress(cohort_record, topic, complete_time=timezone.now())
        topic_progress(own_record, other_topic, complete_time=timezone.now())

        index = load_progress_index(
            mock_site_context.pk,
            [cohort_registration, own_registration],
            [cohort_record.learner_id],
            build_course_catalogue([cohort_registration]),
            keyed_by="course_progress",
        )

        assert index.topics.completed_topic_ids_by_learner == {
            cohort_record.pk: {topic.id},
            own_record.pk: {other_topic.id},
        }

    def test_sittings_are_keyed_by_course_progress_record(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        cohort_registration, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        form_progress(cohort_record, quiz, completed_time=timezone.now(), scores={})
        form_progress(own_record, quiz, completed_time=timezone.now(), scores={})

        index = load_progress_index(
            mock_site_context.pk,
            [cohort_registration, own_registration],
            [cohort_record.learner_id],
            build_course_catalogue([cohort_registration]),
            keyed_by="course_progress",
        )

        assert set(index.forms.latest_by_learner_form) == {
            (cohort_record.pk, quiz.pk),
            (own_record.pk, quiz.pk),
        }


class TestLoadFirstAttemptIds:
    def test_an_individual_registrations_sitting_is_honoured(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        _, (cohort_record,) = _cohort_registered_for(course)
        own_registration, own_record = _own_registration_and_record(cohort_record)
        own = form_progress(own_record, quiz, completed_time=timezone.now(), scores={})

        assert load_first_attempt_ids(
            mock_site_context.pk,
            [own_registration],
            [own_record.learner_id],
            {quiz.id},
        ) == {own.id}

    def test_only_the_earliest_completed_sitting_per_learner_and_quiz_is_returned(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            first = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            form_progress(record, quiz, completed_time=timezone.now(), scores={})

        assert load_first_attempt_ids(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        ) == {first.id}

    def test_an_earlier_sitting_under_another_registration_is_not_the_first(
        self, mock_site_context
    ):
        """A sitting outside the report's registrations is not in scope at all,
        so it cannot be the first -- the registration filter excludes it before
        the ranking ever sees it."""
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        other_record = _second_record_for(record)
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            form_progress(other_record, quiz, completed_time=timezone.now(), scores={})
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            here = form_progress(record, quiz, completed_time=timezone.now(), scores={})

        assert load_first_attempt_ids(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        ) == {here.id}

    def test_an_incomplete_sitting_is_never_a_first_attempt(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        form_progress(record, quiz, completed_time=None)

        assert (
            load_first_attempt_ids(
                mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
            )
            == set()
        )

    def test_two_learners_each_contribute_their_own_first_attempt(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (first_record, second_record) = _cohort_registered_for(
            course, learner_count=2
        )
        one = form_progress(
            first_record, quiz, completed_time=timezone.now(), scores={}
        )
        two = form_progress(
            second_record, quiz, completed_time=timezone.now(), scores={}
        )

        attempt_ids = load_first_attempt_ids(
            mock_site_context.pk,
            [registration],
            [first_record.learner_id, second_record.learner_id],
            {quiz.id},
        )

        assert attempt_ids == {one.id, two.id}

    def test_one_quiz_placed_in_two_of_the_cohorts_courses_yields_one_first_attempt(
        self, mock_site_context
    ):
        """The tally keys its cohort-wide counts on (learner, form), so a second
        first attempt for the same pair would count that learner twice in the
        confusion percentages."""
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        first_course = CourseFactory(title="First", slug="first")
        second_course = CourseFactory(title="Second", slug="second")
        _attach(first_course, quiz)
        _attach(second_course, quiz)

        registration, (record,) = _cohort_registered_for(first_course)
        second_registration: CohortCourseRegistration = CohortCourseRegistrationFactory(
            cohort=registration.cohort, course=second_course
        )
        second_record = course_progress_record(
            second_registration.course, record.learner.user
        )

        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            earliest = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            form_progress(second_record, quiz, completed_time=timezone.now(), scores={})

        assert load_first_attempt_ids(
            mock_site_context.pk,
            [registration, second_registration],
            [record.learner_id],
            {quiz.id},
        ) == {earliest.id}

    def test_a_disturbed_fail_sitting_is_skipped_for_the_next_completed_one(
        self, mock_site_context
    ):
        """A sitting ended as disturbed_fail used to count as the learner's first
        attempt, though its marks are not counted."""
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        with time_machine.travel("2026-01-01T00:00:00Z", tick=False):
            form_progress(
                record,
                quiz,
                completed_time=timezone.now(),
                completion_reason=CompletionReason.DISTURBED_FAIL,
                scores={},
            )
        with time_machine.travel("2026-01-02T00:00:00Z", tick=False):
            second = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )

        assert load_first_attempt_ids(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        ) == {second.id}

    def test_a_learner_with_only_a_disturbed_fail_sitting_has_no_first_attempt(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            completion_reason=CompletionReason.DISTURBED_FAIL,
            scores={},
        )

        assert (
            load_first_attempt_ids(
                mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
            )
            == set()
        )

    def test_a_disturbed_mark_sitting_still_counts_as_the_first_attempt(
        self, mock_site_context
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        marked = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            completion_reason=CompletionReason.DISTURBED_MARK,
            scores={},
        )

        assert load_first_attempt_ids(
            mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
        ) == {marked.id}

    def test_first_attempts_are_read_in_one_query(
        self, mock_site_context, django_assert_num_queries
    ):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        registration, (record,) = _cohort_registered_for(course)
        form_progress(record, quiz, completed_time=timezone.now(), scores={})

        with django_assert_num_queries(1):
            load_first_attempt_ids(
                mock_site_context.pk, [registration], [record.learner_id], {quiz.id}
            )


class TestLoadQuizQuestions:
    def test_questions_are_ordered_by_page_then_position(self, mock_site_context):
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        second_page = FormPageFactory(form=quiz, order=1)
        first_page = FormPageFactory(form=quiz, order=0)
        on_second = FormQuestionFactory(form_page=second_page, question="C", order=0)
        second_on_first = FormQuestionFactory(
            form_page=first_page, question="B", order=1
        )
        first_on_first = FormQuestionFactory(
            form_page=first_page, question="A", order=0
        )

        questions, _ = load_quiz_questions(mock_site_context.pk, {quiz.id})

        assert [question.id for question in questions] == [
            first_on_first.id,
            second_on_first.id,
            on_second.id,
        ]

    def test_the_options_map_is_drained_without_a_further_query(
        self, mock_site_context, django_assert_num_queries
    ):
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(form_page=page, order=0)
        QuestionOptionFactory(question=question, text="Mars", correct=True, order=0)

        # One for the questions, one for the prefetched options.
        with django_assert_num_queries(2):
            _, options = load_quiz_questions(mock_site_context.pk, {quiz.id})
            [option.text for option in options[question.id]]

    def test_a_question_on_another_site_is_excluded(self, mock_site_context):
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        page = FormPageFactory(form=quiz, order=0)
        FormQuestionFactory(form_page=page, order=0)
        other_site = SiteFactory(name="Other", domain="other.test")

        questions, _ = load_quiz_questions(other_site.pk, {quiz.id})

        assert questions == []


class TestBuildQuestionIndex:
    def test_a_live_question_is_numbered_as_a_new_sitting_sees_it(
        self, mock_site_context
    ):
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        retired_page = retired(FormPageFactory(form=quiz, order=0))
        FormQuestionFactory(form_page=retired_page, order=0)
        page = FormPageFactory(form=quiz, order=1)
        first = FormQuestionFactory(form_page=page, order=0)
        gone = retired(FormQuestionFactory(form_page=page, order=1))
        last = FormQuestionFactory(form_page=page, order=2)

        index = build_question_index(
            *load_quiz_questions(mock_site_context.pk, {quiz.id})
        )

        assert (
            index.number_by_id[first.id],
            index.number_by_id[gone.id],
            index.number_by_id[last.id],
        ) == (1, 3, 2)


class TestLoadSelectedOptionsByPair:
    def test_a_survey_answer_is_excluded(self, mock_site_context):
        course = CourseFactory()
        survey = FormFactory(strategy=FormStrategy.CATEGORY_VALUE_SUM)
        _attach(course, survey)
        survey_page = FormPageFactory(form=survey, order=0)
        survey_question = FormQuestionFactory(form_page=survey_page, order=0)
        survey_option = QuestionOptionFactory(
            question=survey_question, text="Confident", correct=None, order=0
        )
        _registration, (record,) = _cohort_registered_for(course)
        sitting = form_progress(
            record, survey, completed_time=timezone.now(), scores={}
        )
        QuestionAnswerFactory(
            form_progress=sitting, question=survey_question
        ).selected_options.add(survey_option)

        # The question id list carries only quiz questions, and it is that list
        # which keeps survey answers out of the quiz analysis.
        selected = load_selected_options_by_pair(mock_site_context.pk, [sitting.id], [])

        assert selected == {}

    def test_a_quiz_answer_carries_its_selected_options(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(form_page=page, order=0)
        chosen = QuestionOptionFactory(
            question=question, text="Mars", correct=True, order=0
        )
        _registration, (record,) = _cohort_registered_for(course)
        sitting = form_progress(record, quiz, completed_time=timezone.now(), scores={})
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(chosen)

        selected = load_selected_options_by_pair(
            mock_site_context.pk, [sitting.id], [question.id]
        )

        assert [option.text for option in selected[(sitting.id, question.id)]] == [
            "Mars"
        ]


class TestMarkModerationsFollowTheEffectiveMark:
    def _moderated_wrong_answer(self):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(form_page=page, order=0)
        QuestionOptionFactory(question=question, text="Mars", correct=True, order=0)
        wrong = QuestionOptionFactory(
            question=question, text="Venus", correct=False, order=1
        )
        registration, (record,) = _cohort_registered_for(course)
        sitting = form_progress(record, quiz, completed_time=timezone.now(), scores={})
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(wrong)
        return registration.cohort, sitting, question

    def test_the_latest_mark_moderation_per_pair_is_current(self, mock_site_context):
        _cohort, sitting, question = self._moderated_wrong_answer()
        MarkModerationFactory(
            form_progress=sitting, question=question, awarded=True, system_mark=False
        )
        MarkModerationFactory(
            form_progress=sitting, question=question, awarded=False, system_mark=False
        )

        awarded = load_mark_moderations_by_pair(mock_site_context.pk, [sitting.id])

        assert awarded == {(sitting.id, question.id): False}

    def test_it_issues_one_query(self, mock_site_context, django_assert_num_queries):
        _cohort, sitting, question = self._moderated_wrong_answer()
        MarkModerationFactory(form_progress=sitting, question=question)

        with django_assert_num_queries(1):
            load_mark_moderations_by_pair(mock_site_context.pk, [sitting.id])

    def test_a_moderated_pair_counts_as_correct_and_its_distractor_count_stays(
        self, mock_site_context
    ):
        cohort, sitting, question = self._moderated_wrong_answer()
        MarkModerationFactory(
            form_progress=sitting, question=question, awarded=True, system_mark=False
        )

        loaded = _load_everything(cohort, mock_site_context.pk)

        assert loaded["sat"].correctness[(sitting.id, question.id)] is True
        assert loaded["distractors"][question.id] == [("Venus", 1, False)]

    def test_an_unmoderated_pair_keeps_the_system_verdict(self, mock_site_context):
        cohort, sitting, question = self._moderated_wrong_answer()

        loaded = _load_everything(cohort, mock_site_context.pk)

        assert loaded["sat"].correctness[(sitting.id, question.id)] is False


class TestLoadDistractorRows:
    def _quiz_with_a_wrong_selection(self, *, correct: bool | None):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
        )
        option = QuestionOptionFactory(
            question=question, text="Chosen", correct=correct, order=0
        )
        _registration, (record,) = _cohort_registered_for(course)
        sitting = form_progress(record, quiz, completed_time=timezone.now(), scores={})
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(option)
        return question, sitting

    def test_an_option_marked_correct_is_never_a_distractor(self, mock_site_context):
        question, sitting = self._quiz_with_a_wrong_selection(correct=True)

        rows = load_distractor_rows(mock_site_context.pk, [question.id], {sitting.id})

        assert rows == []

    def test_an_option_with_no_verdict_is_still_a_distractor(self, mock_site_context):
        """`correct` is nullable, and None must not read as 'not wrong'."""
        question, sitting = self._quiz_with_a_wrong_selection(correct=None)

        rows = load_distractor_rows(mock_site_context.pk, [question.id], {sitting.id})

        assert [(row["text"], row["times_selected"]) for row in rows] == [("Chosen", 1)]

    def test_a_selection_outside_the_first_attempts_is_not_counted(
        self, mock_site_context
    ):
        question, _ = self._quiz_with_a_wrong_selection(correct=False)

        rows = load_distractor_rows(mock_site_context.pk, [question.id], set())

        assert rows == []

    def test_distractors_are_ordered_most_selected_first(self, mock_site_context):
        course = CourseFactory()
        quiz = FormFactory(strategy=FormStrategy.QUIZ)
        _attach(course, quiz)
        page = FormPageFactory(form=quiz, order=0)
        question = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=0
        )
        popular = QuestionOptionFactory(
            question=question, text="Popular", correct=False, order=0
        )
        rare = QuestionOptionFactory(
            question=question, text="Rare", correct=False, order=1
        )
        _registration, records = _cohort_registered_for(course, learner_count=3)
        sittings = []
        for record, chosen in zip(records, (popular, popular, rare), strict=True):
            sitting = form_progress(
                record, quiz, completed_time=timezone.now(), scores={}
            )
            QuestionAnswerFactory(
                form_progress=sitting, question=question
            ).selected_options.add(chosen)
            sittings.append(sitting)

        rows = load_distractor_rows(
            mock_site_context.pk, [question.id], {s.id for s in sittings}
        )

        assert [(row["text"], row["times_selected"]) for row in rows] == [
            ("Popular", 2),
            ("Rare", 1),
        ]


class TestResolveSiteName:
    def test_the_header_title_is_preferred_and_issues_no_query(
        self, mock_site_context, django_assert_num_queries
    ):
        with (
            override_settings(HEADER_TITLE="Bright Academy"),
            django_assert_num_queries(0),
        ):
            assert resolve_site_name(mock_site_context.pk) == "Bright Academy"

    def test_the_site_row_is_read_when_no_header_title_is_set(
        self, mock_site_context, django_assert_num_queries
    ):
        with override_settings(HEADER_TITLE=None), django_assert_num_queries(1):
            assert resolve_site_name(mock_site_context.pk) == mock_site_context.name


def _cohort_with_one_completed_quiz(*, learner_count: int):
    """One course, one topic and one two-question quiz every learner has sat."""
    course = CourseFactory()
    topic = TopicFactory()
    _attach(course, topic, order=0)
    quiz = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
    _attach(course, quiz, order=1)
    page = FormPageFactory(form=quiz, order=0)
    questions = [
        FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=index
        )
        for index in range(2)
    ]
    correct_options = [
        QuestionOptionFactory(question=question, text="Right", correct=True, order=0)
        for question in questions
    ]
    registration, records = _cohort_registered_for(course, learner_count=learner_count)
    for record in records:
        topic_progress(record, topic, complete_time=timezone.now())
        sitting = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            scores={"score": 2, "max_score": 2},
        )
        for question, option in zip(questions, correct_options, strict=True):
            QuestionAnswerFactory(
                form_progress=sitting, question=question
            ).selected_options.add(option)
    return registration.cohort


def _load_everything(cohort, site_id):
    """Every loader run once, exactly as the orchestrator runs them."""
    registrations = load_registrations(cohort, site_id)
    roster = load_roster(cohort, site_id)
    catalogue = build_course_catalogue(registrations)
    progress = load_progress_index(
        site_id, registrations, roster.learner_ids, catalogue
    )
    first_attempt_ids = load_first_attempt_ids(
        site_id, registrations, roster.learner_ids, catalogue.quiz_form_ids
    )
    questions = build_question_index(
        *load_quiz_questions(site_id, catalogue.quiz_form_ids)
    )
    sat = build_sat_questions(
        questions,
        progress.forms,
        load_selected_options_by_pair(
            site_id, progress.forms.completed_attempt_ids, questions.question_ids
        ),
        load_mark_moderations_by_pair(site_id, progress.forms.completed_attempt_ids),
    )
    distractors = index_distractors(
        load_distractor_rows(site_id, questions.question_ids, first_attempt_ids),
        questions,
    )
    tallies = tally_quiz_answers(sat, first_attempt_ids)
    return {
        "registrations": registrations,
        "roster": roster,
        "catalogue": catalogue,
        "progress": progress,
        "questions": questions,
        "tallies": tallies,
        "distractors": distractors,
        "sat": sat,
    }


class TestTheAssemblyStageIssuesNoQueriesOnRealRows:
    """The gap the pure tests structurally cannot cover.

    Hand-built instances arrive with their FK cache already populated, so a
    lost `select_related` would leave every pure test passing while production
    lazy-loaded once per row. These drive the same assembly over rows that came
    out of a real queryset.
    """

    def test_building_course_sections_from_loaded_rows_issues_no_queries(
        self, mock_site_context, django_assert_num_queries
    ):
        cohort = _cohort_with_one_completed_quiz(learner_count=2)
        loaded = _load_everything(cohort, mock_site_context.pk)
        confusions = build_confusions_by_quiz(
            loaded["catalogue"].quiz_form_ids,
            loaded["questions"],
            loaded["tallies"],
            loaded["distractors"],
        )

        with django_assert_num_queries(0):
            sections = [
                _build_course_section(
                    reg,
                    loaded["roster"],
                    loaded["catalogue"],
                    loaded["progress"],
                    confusions,
                    10,
                    timezone.now(),
                )
                for reg in loaded["registrations"]
            ]

        assert [row.completion_percentage for row in sections[0].learner_rows] == [
            100,
            100,
        ]

    def test_building_learner_details_from_loaded_rows_issues_no_queries(
        self, mock_site_context, django_assert_num_queries
    ):
        cohort = _cohort_with_one_completed_quiz(learner_count=2)
        loaded = _load_everything(cohort, mock_site_context.pk)
        now = timezone.now()

        with django_assert_num_queries(0):
            details = [
                _build_learner_detail(
                    learner_id,
                    loaded["roster"],
                    loaded["catalogue"],
                    loaded["progress"],
                    now,
                )
                for learner_id in loaded["roster"].learner_ids
            ]

        assert [detail.quiz_results[0].attempt_count for detail in details] == [1, 1]


def test_pathless_storage_raises_on_path_access(pathless_logo_storage):
    """The storage double itself raises, proven independently of the loader.

    Without this, a later change that quietly stops PathlessFileSystemStorage
    raising on `.path()` would go unnoticed until it stopped catching a real
    S3 break -- the double is only as good as this test says it still is.
    """
    with pytest.raises(NotImplementedError):
        pathless_logo_storage.path("whatever.png")


def test_the_logo_field_reads_through_the_pathless_double(
    mock_site_context, pathless_logo_storage
):
    """The double is bound to the field, not merely configured in settings.

    A FileField keeps the Storage its `storage=` callable returned at import,
    so an override that only reassigns settings.STORAGES leaves the field on
    the real backend and every `.path()` claim below silently proves nothing.
    """
    organisation = OrganisationFactory()

    assert organisation.logo.storage is pathless_logo_storage


class TestLoadOrganisationLogoDataUri:
    def test_reads_a_logo_without_calling_storage_path(
        self, mock_site_context, pathless_logo_storage
    ):
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(png_bytes()))

        data_uri = load_organisation_logo_data_uri(organisation)

        assert data_uri is not None
        assert data_uri.startswith("data:image/png;base64,")

    def test_an_organisation_with_no_logo_returns_none(
        self, mock_site_context, pathless_logo_storage
    ):
        organisation = OrganisationFactory()

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_missing_file_falls_back_to_none(self, mock_site_context):
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(png_bytes()))
        organisation.logo.storage.delete(organisation.logo.name)

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_file_that_is_not_an_image_returns_none(self, mock_site_context):
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(b"not an image"))

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_file_over_the_size_cap_returns_none(self, mock_site_context):
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(b"x" * (MAX_BYTES + 1)))

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_bomb_in_the_error_band_returns_none(
        self, mock_site_context, monkeypatch
    ):
        # Image.open() runs its bomb check against header dimensions, so a
        # small image plus a small limit reproduces the bomb case without
        # storing an actual enormous file, mirroring
        # test_decompression_bomb_in_the_error_band_is_rejected in
        # organisations/tests/test_validators.py.
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(png_bytes(20, 20)))

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_bomb_in_the_warning_band_returns_none(
        self, mock_site_context, monkeypatch
    ):
        """Between MAX_IMAGE_PIXELS and twice it, Pillow only warns.

        A warning does nothing in production unless it is escalated, so this
        band is the one an unvalidated upload actually reaches: the file
        decodes, gets embedded, and WeasyPrint allocates the full bitmap in
        the report worker.
        """
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
        organisation = OrganisationFactory()
        # 144px: over the ceiling, under twice it.
        organisation.logo.save("logo.png", ContentFile(png_bytes(12, 12)))

        assert load_organisation_logo_data_uri(organisation) is None

    def test_dimensions_over_the_cap_return_none(self, mock_site_context):
        organisation = OrganisationFactory()
        organisation.logo.save(
            "logo.png", ContentFile(png_bytes(MAX_DIMENSION + 1, 10))
        )

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_decodable_but_disallowed_format_returns_none(self, mock_site_context):
        organisation = OrganisationFactory()
        # A real GIF: Pillow decodes it happily, but it is not one of the
        # formats the upload path allows, so it must not be embedded either.
        organisation.logo.save("logo.gif", ContentFile(gif_bytes()))

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_jpeg_gets_the_jpeg_mediatype(self, mock_site_context):
        organisation = OrganisationFactory()
        # Named .png despite genuine JPEG bytes: the mediatype must come from
        # decoding the bytes, not from the stored filename's extension.
        organisation.logo.save("logo.png", ContentFile(jpeg_bytes()))

        data_uri = load_organisation_logo_data_uri(organisation)

        assert data_uri is not None
        assert data_uri.startswith("data:image/jpeg;base64,")

    def test_a_png_with_a_corrupt_chunk_returns_none(self, mock_site_context):
        """A checksum failure degrades to the wordmark rather than killing the render.

        Pillow reports it as a SyntaxError, which is not one of the families
        `check_logo_safety` would otherwise convert -- so an unvalidated object
        that reached storage would take the whole report down with it.
        """
        organisation = OrganisationFactory()
        organisation.logo.save(
            "logo.png", ContentFile(break_png_chunk_crc(png_bytes(64, 32)))
        )

        assert load_organisation_logo_data_uri(organisation) is None

    def test_an_oversized_object_is_never_opened(
        self, mock_site_context, pathless_logo_storage, monkeypatch
    ):
        """The stored size is what rejects it, before any bytes are fetched.

        S3Storage downloads the whole object the moment the handle is touched,
        so a byte count taken after reading has already paid for the transfer
        -- which is the entire cost the cap exists to avoid.
        """
        organisation = OrganisationFactory()
        organisation.logo.save("logo.png", ContentFile(png_bytes(64, 32)))
        monkeypatch.setattr(pathless_logo_storage, "size", lambda name: MAX_BYTES + 1)
        monkeypatch.setattr(
            pathless_logo_storage,
            "open",
            lambda *args, **kwargs: pytest.fail("the oversized object was fetched"),
        )

        assert load_organisation_logo_data_uri(organisation) is None

    def test_a_truncated_image_body_returns_none(self, mock_site_context):
        organisation = OrganisationFactory()
        truncated = png_bytes(64, 64)
        truncated = truncated[: len(truncated) * 2 // 3]
        organisation.logo.save("logo.png", ContentFile(truncated))

        assert load_organisation_logo_data_uri(organisation) is None


class TestASittingIsPairedOnlyWithItsServedQuestions:
    @pytest.fixture
    def quiz_with_three_questions(
        self, mock_site_context: object
    ) -> tuple[Form, FormPage, list[FormQuestion], CourseProgress]:
        course: Course = CourseFactory()
        quiz: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz, order=0)
        page: FormPage = FormPageFactory(form=quiz, order=0)
        questions: list[FormQuestion] = [
            FormQuestionFactory(
                form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=index
            )
            for index in range(3)
        ]
        for question in questions:
            QuestionOptionFactory(question=question, text="Right", correct=True)
        _, records = _cohort_registered_for(course, learner_count=1)
        return quiz, page, questions, records[0]

    def _paired_question_ids(self, quiz: Form, record: CourseProgress) -> set[UUID]:
        registration = record.cohort_registration
        assert registration is not None
        loaded = _load_everything(registration.cohort, quiz.site_id)
        return {question.id for _, question in loaded["sat"].pairs}

    def test_a_sitting_with_a_subset_paper_is_paired_only_with_its_served_questions(
        self, quiz_with_three_questions
    ):
        quiz, page, questions, record = quiz_with_three_questions
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, [questions[0], questions[2]])]),
        )

        paired = self._paired_question_ids(quiz, record)

        assert paired == {questions[0].id, questions[2].id}

    def test_a_served_question_since_removed_from_the_form_is_not_paired(
        self, quiz_with_three_questions
    ):
        quiz, page, questions, record = quiz_with_three_questions
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, questions)]),
        )
        questions[1].delete()

        paired = self._paired_question_ids(quiz, record)

        assert paired == {questions[0].id, questions[2].id}

    def test_a_sitting_with_no_paper_is_paired_with_every_question_of_its_form(
        self, quiz_with_three_questions
    ):
        quiz, _, questions, record = quiz_with_three_questions
        form_progress(record, quiz, completed_time=timezone.now())

        paired = self._paired_question_ids(quiz, record)

        assert paired == {question.id for question in questions}

    def test_a_blank_served_question_is_paired_and_judged_incorrect(
        self, quiz_with_three_questions
    ):
        quiz, page, questions, record = quiz_with_three_questions
        form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, [questions[0]])]),
        )
        cohort = record.cohort_registration.cohort

        sat = _load_everything(cohort, quiz.site_id)["sat"]

        assert list(sat.correctness.values()) == [False]


class TestADrawnSittingIsPairedOnlyWithTheQuestionsItDrew:
    def test_each_sitting_is_paired_only_with_the_questions_its_own_draw_served(
        self, mock_site_context: object
    ) -> None:
        course: Course = CourseFactory()
        quiz: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz, order=0)
        page: FormPage = FormPageFactory(form=quiz, order=0, draw=2)
        questions: list[FormQuestion] = [
            FormQuestionFactory(
                form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=index
            )
            for index in range(5)
        ]
        for question in questions:
            QuestionOptionFactory(question=question, text="Right", correct=True)
        first_paper = served_papers_over_seeds(quiz, range(1))[0]
        second_paper = next(
            paper
            for paper in served_papers_over_seeds(quiz, range(1, 200))
            if set(paper["pages"][0]["children"])
            != set(first_paper["pages"][0]["children"])
        )
        _, records = _cohort_registered_for(course, learner_count=2)
        first, second = (
            form_progress(
                record, quiz, completed_time=timezone.now(), served_paper=paper
            )
            for record, paper in zip(records, [first_paper, second_paper], strict=True)
        )
        registration = records[0].cohort_registration
        assert registration is not None
        cohort = registration.cohort

        sat = _load_everything(cohort, quiz.site_id)["sat"]

        paired: dict[UUID, set[UUID]] = {first.id: set(), second.id: set()}
        for attempt_id, question in sat.pairs:
            paired[attempt_id].add(question.id)
        assert paired[first.id] == {
            UUID(child_id) for child_id in first_paper["pages"][0]["children"]
        }
        assert paired[second.id] == {
            UUID(child_id) for child_id in second_paper["pages"][0]["children"]
        }
        assert paired[first.id] != paired[second.id]


class TestASittingIsScoredOnTheOptionsItWasOffered:
    @pytest.fixture
    def question_with_a_retired_correct_option(
        self, mock_site_context: object
    ) -> tuple[Form, FormPage, FormQuestion, QuestionOption, CourseProgress]:
        course: Course = CourseFactory()
        quiz: Form = FormFactory(strategy=FormStrategy.QUIZ, quiz_pass_percentage=50)
        _attach(course, quiz, order=0)
        page: FormPage = FormPageFactory(form=quiz, order=0)
        question: FormQuestion = FormQuestionFactory(
            form_page=page, type=QuestionType.CHECKBOXES, order=0
        )
        kept: QuestionOption = QuestionOptionFactory(
            question=question, text="Kept", correct=True, order=0
        )
        retire(
            cast(
                "QuestionOption",
                QuestionOptionFactory(
                    question=question, text="Retired", correct=True, order=1
                ),
            )
        )
        _, records = _cohort_registered_for(course, learner_count=1)
        return quiz, page, question, kept, records[0]

    def _verdicts(self, quiz: Form, record: CourseProgress) -> list[bool]:
        registration = record.cohort_registration
        assert registration is not None
        sat = _load_everything(registration.cohort, quiz.site_id)["sat"]
        return list(sat.correctness.values())

    def test_a_sitting_whose_paper_lacks_a_retired_correct_option_is_scored_correct(
        self,
        question_with_a_retired_correct_option: tuple[
            Form, FormPage, FormQuestion, QuestionOption, CourseProgress
        ],
    ) -> None:
        quiz, page, question, kept, record = question_with_a_retired_correct_option
        sitting = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, [question])], {question: [kept]}),
        )
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(kept)

        assert self._verdicts(quiz, record) == [True]

    def test_a_live_correct_option_added_since_the_paper_makes_the_answer_wrong(
        self,
        question_with_a_retired_correct_option: tuple[
            Form, FormPage, FormQuestion, QuestionOption, CourseProgress
        ],
    ) -> None:
        quiz, page, question, kept, record = question_with_a_retired_correct_option
        sitting = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, [question])], {question: [kept]}),
        )
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(kept)
        QuestionOptionFactory(question=question, text="Added", correct=True, order=2)

        assert self._verdicts(quiz, record) == [False]

    def test_a_sitting_whose_served_options_are_all_gone_is_scored_on_every_option(
        self,
        question_with_a_retired_correct_option: tuple[
            Form, FormPage, FormQuestion, QuestionOption, CourseProgress
        ],
    ) -> None:
        quiz, page, question, kept, record = question_with_a_retired_correct_option
        served: QuestionOption = QuestionOptionFactory(question=question, order=2)
        sitting = form_progress(
            record,
            quiz,
            completed_time=timezone.now(),
            served_paper=served_paper_of([(page, [question])], {question: [served]}),
        )
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(kept)
        served.delete()

        assert self._verdicts(quiz, record) == [False]

    def test_a_sitting_with_no_paper_is_scored_on_every_option_retired_ones_included(
        self,
        question_with_a_retired_correct_option: tuple[
            Form, FormPage, FormQuestion, QuestionOption, CourseProgress
        ],
    ) -> None:
        quiz, _page, question, kept, record = question_with_a_retired_correct_option
        sitting = form_progress(record, quiz, completed_time=timezone.now())
        QuestionAnswerFactory(
            form_progress=sitting, question=question
        ).selected_options.add(kept)

        assert self._verdicts(quiz, record) == [False]

    def test_a_sitting_with_no_paper_keeps_its_right_answer_to_a_retired_question(
        self,
        question_with_a_retired_correct_option: tuple[
            Form, FormPage, FormQuestion, QuestionOption, CourseProgress
        ],
    ) -> None:
        quiz, page, _question, _kept, record = question_with_a_retired_correct_option
        gone: FormQuestion = FormQuestionFactory(
            form_page=page, type=QuestionType.MULTIPLE_CHOICE, order=1
        )
        right: QuestionOption = QuestionOptionFactory(
            question=gone, correct=True, order=0
        )
        QuestionOptionFactory(question=gone, correct=False, order=1)
        sitting = form_progress(record, quiz, completed_time=timezone.now())
        QuestionAnswerFactory(
            form_progress=sitting, question=gone
        ).selected_options.add(right)
        retire(gone)
        for option in gone.options.all():
            retire(option)

        assert self._verdicts(quiz, record)[-1] is True
