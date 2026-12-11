"""The layer lookups the policy reads in SQL and the editing panels read in Python."""

from __future__ import annotations

from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.db.models import Model

from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.messaging_policy.chains import (
    OWNER_LAYER_PATHS,
    OwnerKind,
    owner_layer_expressions,
    owner_layer_values,
)
from freedom_ls.messaging_policy.factories import (
    CohortCourseRegistrationMessagingConfigFactory,
    CohortMessagingConfigFactory,
    LearnerCourseRegistrationMessagingConfigFactory,
)

FLAG = "learner_to_course_peer"


def _row_with_configs(kind: OwnerKind, *, with_config: bool) -> Model:
    """An owner row of `kind`; with_config gives every layer it reaches a row
    holding a distinct value, otherwise no layer has a row."""
    if kind == "cohort":
        cohort = cast(Cohort, CohortFactory())
        if with_config:
            CohortMessagingConfigFactory(cohort=cohort, **{FLAG: "open"})
        return cohort
    if kind == "registration":
        registration = cast(
            LearnerCourseRegistration, LearnerCourseRegistrationFactory()
        )
        if with_config:
            LearnerCourseRegistrationMessagingConfigFactory(
                registration=registration, **{FLAG: "closed"}
            )
        return registration
    cohort_registration = cast(
        CohortCourseRegistration, CohortCourseRegistrationFactory()
    )
    if with_config:
        CohortCourseRegistrationMessagingConfigFactory(
            registration=cohort_registration, **{FLAG: "closed"}
        )
        CohortMessagingConfigFactory(
            cohort=cohort_registration.cohort, **{FLAG: "open"}
        )
    return cohort_registration


def _by_expression(kind: OwnerKind, row: Model) -> dict[str, str | None]:
    queryset = type(row)._default_manager.filter(pk=row.pk)
    expressions = owner_layer_expressions(kind, FLAG)
    # Prefixed because a layer name can also be a field of the owner model.
    values = queryset.values(
        **{f"layer_{layer}": expression for layer, expression in expressions.items()}
    ).get()
    return {name.removeprefix("layer_"): value for name, value in values.items()}


@pytest.mark.django_db
@pytest.mark.parametrize("kind", list(OWNER_LAYER_PATHS))
@pytest.mark.parametrize("with_config", [True, False])
def test_the_sql_and_python_readings_of_each_owner_kind_agree(
    mock_site_context: Site, kind: OwnerKind, with_config: bool
) -> None:
    row = _row_with_configs(kind, with_config=with_config)

    assert owner_layer_values(kind, row, FLAG) == _by_expression(kind, row)


@pytest.mark.django_db
def test_a_cohort_registration_reads_its_own_row_and_its_cohorts(
    mock_site_context: Site,
) -> None:
    row = _row_with_configs("cohort_registration", with_config=True)

    assert isinstance(row, CohortCourseRegistration)
    assert owner_layer_values("cohort_registration", row, FLAG) == {
        "registration": "closed",
        "cohort": "open",
    }


@pytest.mark.django_db
def test_a_registration_without_a_row_reads_none(mock_site_context: Site) -> None:
    row = _row_with_configs("registration", with_config=False)

    assert isinstance(row, LearnerCourseRegistration)
    assert owner_layer_values("registration", row, FLAG) == {"registration": None}
