"""Tests for the migration that deletes role rows left behind by deleted cohorts."""

import importlib
from datetime import UTC, datetime

import pytest
from guardian.models import UserObjectPermission

from django.apps import apps as django_apps
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
    delete_cohort_leaving_role_rows,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import assign_object_role

migration = importlib.import_module(
    "freedom_ls.learner_management.migrations.0006_delete_orphan_cohort_role_rows"
)

updated_at_migration = importlib.import_module(
    "freedom_ls.learner_management.migrations.0011_registration_updated_at"
)


def _cohort_with_role_rows() -> Cohort:
    cohort: Cohort = CohortFactory()
    assign_object_role(UserFactory(), cohort, "cohort_admin")
    return cohort


@pytest.mark.django_db
class TestDeleteOrphans:
    def test_removes_the_assignment_of_a_deleted_cohort(
        self, mock_site_context: Site
    ) -> None:
        cohort = _cohort_with_role_rows()
        delete_cohort_leaving_role_rows(cohort)

        migration.delete_orphans(django_apps, None)

        assert ObjectRoleAssignment._base_manager.count() == 0

    def test_removes_the_guardian_row_of_a_deleted_cohort(
        self, mock_site_context: Site
    ) -> None:
        cohort = _cohort_with_role_rows()
        delete_cohort_leaving_role_rows(cohort)

        migration.delete_orphans(django_apps, None)

        assert not UserObjectPermission.objects.filter(
            content_type=ContentType.objects.get_for_model(Cohort)
        ).exists()

    def test_keeps_the_rows_of_a_cohort_that_exists(
        self, mock_site_context: Site
    ) -> None:
        _cohort_with_role_rows()
        guardian_rows = UserObjectPermission.objects.count()

        migration.delete_orphans(django_apps, None)

        assert ObjectRoleAssignment._base_manager.count() == 1
        assert UserObjectPermission.objects.count() == guardian_rows


@pytest.mark.django_db
class TestBackfillUpdatedAt:
    @pytest.mark.parametrize(
        ("factory", "model"),
        [
            (LearnerCourseRegistrationFactory, LearnerCourseRegistration),
            (CohortCourseRegistrationFactory, CohortCourseRegistration),
        ],
    )
    def test_stamps_a_registration_with_its_registered_at(
        self, mock_site_context: Site, factory, model
    ) -> None:
        registration = factory()
        model._base_manager.filter(pk=registration.pk).update(
            registered_at=datetime(2020, 1, 1, tzinfo=UTC)
        )

        updated_at_migration.backfill_updated_at(django_apps, None)

        registration.refresh_from_db()
        assert registration.updated_at == datetime(2020, 1, 1, tzinfo=UTC)


APP = "freedom_ls_learner_management"
BEFORE_RUNS = "0012_alter_staffmember_options"


# transaction=True: the test migrates the schema backwards and forwards.
@pytest.mark.django_db(transaction=True)
def test_registration_from_before_runs_reads_registered_with_no_run_links(
    mock_site_context: Site,
) -> None:
    pk = LearnerCourseRegistrationFactory().pk

    executor = MigrationExecutor(connection)
    # Every app's leaf: migrating back also unapplies apps that depend on this one.
    leaf = executor.loader.graph.leaf_nodes()
    executor.migrate([(APP, BEFORE_RUNS)])

    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(leaf)
    Current = executor.loader.project_state(
        executor.loader.graph.leaf_nodes(APP)
    ).apps.get_model(APP, "LearnerCourseRegistration")
    row = Current._base_manager.get(pk=pk)

    assert (
        row.start_reason,
        row.started_by_id,
        row.restart_reason,
        row.previous_learner_registration_id,
        row.previous_cohort_registration_id,
        row.superseded_at,
    ) == ("registered", None, "", None, None, None)
