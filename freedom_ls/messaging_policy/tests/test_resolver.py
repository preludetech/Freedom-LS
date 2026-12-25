from __future__ import annotations

from typing import cast

import pytest

from django.contrib.sites.models import Site
from django.db.models import CharField, F, Value
from django.db.models.functions import Coalesce

from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
)
from freedom_ls.messaging_policy.factories import (
    CohortCourseRegistrationMessagingConfigFactory,
    CohortMessagingConfigFactory,
)
from freedom_ls.messaging_policy.resolver import (
    ResolvedFlag,
    resolve_flag,
    resolved_flag_expression,
)


def test_a_constant_above_the_settings_layer_cuts_the_expression_short() -> None:
    expression = resolved_flag_expression({"site": "open", "settings": "closed"})

    assert isinstance(expression, Value)
    assert expression.value == "open"


# (cohort, organisation, site, settings) -> the layer that wins
CHAIN_TABLE = [
    ("open", "closed", "closed", "closed", ResolvedFlag("open", "cohort")),
    ("inherit", "open", "closed", "closed", ResolvedFlag("open", "organisation")),
    (None, None, "closed", "open", ResolvedFlag("closed", "site")),
    ("inherit", "inherit", "inherit", "open", ResolvedFlag("open", "settings")),
]
CHAIN_IDS = [expected.source + "-" + expected.value for *_, expected in CHAIN_TABLE]


@pytest.mark.parametrize(
    ("cohort", "organisation", "site_value", "settings_value", "expected"),
    CHAIN_TABLE,
    ids=CHAIN_IDS,
)
def test_the_cohort_chain_resolves_the_most_specific_layer(
    cohort: str | None,
    organisation: str | None,
    site_value: str | None,
    settings_value: str,
    expected: ResolvedFlag,
) -> None:
    layers = {
        "cohort": cohort,
        "organisation": organisation,
        "site": site_value,
        "settings": settings_value,
    }

    assert resolve_flag(layers) == expected


def _cohort_with(flag: str | None) -> Cohort:
    """A cohort whose messaging row carries `flag`, or no row for None."""
    if flag is None:
        return cast(Cohort, CohortFactory())
    row = CohortMessagingConfigFactory(learner_to_educator=flag)
    return cast(Cohort, row.cohort)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("cohort", "organisation", "site_value", "settings_value", "expected"),
    CHAIN_TABLE,
    ids=CHAIN_IDS,
)
def test_the_cohort_chain_expression_agrees_with_the_python_resolver(
    mock_site_context: Site,
    cohort: str | None,
    organisation: str | None,
    site_value: str | None,
    settings_value: str,
    expected: ResolvedFlag,
) -> None:
    _cohort_with(cohort)
    expression = resolved_flag_expression(
        {
            "cohort": F("messaging_config__learner_to_educator"),
            "organisation": organisation,
            "site": site_value,
            "settings": settings_value,
        }
    )

    assert isinstance(expression, Coalesce)
    assert isinstance(expression.output_field, CharField)
    resolved = (
        Cohort.objects.annotate(resolved=expression)
        .values_list("resolved", flat=True)
        .get()
    )

    assert resolved == expected.value


@pytest.mark.parametrize(
    ("value", "opposite"), [("open", "closed"), ("closed", "open")]
)
def test_a_learner_layer_beats_every_lower_layer_set_to_the_opposite(
    value: str, opposite: str
) -> None:
    lower_layers = ("registration", "cohort", "organisation", "site", "settings")
    layers = {**dict.fromkeys(lower_layers, opposite), "learner": value}

    assert resolve_flag(layers) == ResolvedFlag(value, "learner")


@pytest.mark.parametrize(
    ("registration", "expected"),
    [
        ("open", ResolvedFlag("open", "registration")),
        ("inherit", ResolvedFlag("closed", "cohort")),
    ],
)
def test_a_registration_layer_beats_the_cohort_layer_unless_it_inherits(
    registration: str, expected: ResolvedFlag
) -> None:
    layers = {"registration": registration, "cohort": "closed", "settings": "open"}

    assert resolve_flag(layers) == expected


# (registration, cohort, organisation, settings) -> the resolved value
REGISTRATION_OVER_COHORT_TABLE = [
    ("open", "closed", "closed", "closed", "open"),
    ("inherit", "open", "closed", "closed", "open"),
    ("inherit", "inherit", "closed", "open", "closed"),
]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("registration", "cohort", "organisation", "settings_value", "expected"),
    REGISTRATION_OVER_COHORT_TABLE,
)
def test_the_cohort_registration_chain_expression_resolves_registration_then_cohort(
    mock_site_context: Site,
    registration: str,
    cohort: str,
    organisation: str,
    settings_value: str,
    expected: str,
) -> None:
    CohortCourseRegistrationMessagingConfigFactory(
        registration=CohortCourseRegistrationFactory(cohort=_cohort_with(cohort)),
        learner_to_course_peer=registration,
    )
    expression = resolved_flag_expression(
        {
            "registration": F("messaging_config__learner_to_course_peer"),
            "cohort": F("cohort__messaging_config__learner_to_educator"),
            "organisation": organisation,
            "settings": settings_value,
        }
    )

    resolved = (
        CohortCourseRegistration.objects.annotate(resolved=expression)
        .values_list("resolved", flat=True)
        .get()
    )

    assert resolved == expected
