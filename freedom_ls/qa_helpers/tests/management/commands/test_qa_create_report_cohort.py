"""Report cohorts built in one organisation never share a person, and re-run safely."""

from typing import cast

import pytest

from django.contrib.sites.models import Site

from freedom_ls.tests.app_guards import app_not_installed

if app_not_installed("freedom_ls.qa_helpers"):
    pytest.skip("qa_helpers not installed", allow_module_level=True)

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.qa_helpers.management.commands.qa_create_report_cohort import (
    FIRST_NAMES,
    SURNAMES,
    _name_for,
    build_report_cohort,
)
from freedom_ls.qa_helpers.seed_names import email_local_part
from freedom_ls.qa_helpers.tests.seed_identity import (
    identities_that_read_as_test_data,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

pytestmark = [pytest.mark.django_db, pytest.mark.dev_tooling]


def _build(site: Site, name: str, count: int, organisation) -> Cohort:
    return build_report_cohort(
        site=site,
        cohort_name=name,
        num_learners=count,
        course_slugs=(),
        inactive_course_slugs=(),
        num_flagged=0,
        no_progress=True,
        educator_email=None,
        organisation=organisation,
    )


def _full_names(organisation) -> list[str]:
    return [
        f"{user.first_name} {user.last_name}"
        for user in User.objects.filter(learner__organisation=organisation)
    ]


def test_name_for_skips_names_already_taken() -> None:
    first = (FIRST_NAMES[0], SURNAMES[0])

    assert _name_for(0, set()) == first
    assert _name_for(0, {first}) != first


def test_names_past_the_end_of_the_list_are_real_and_distinct() -> None:
    """Past the 40th learner the picker used to number surnames ("Okonkwo-2"); it now pairs real names."""
    taken: set[tuple[str, str]] = set()
    names = []
    for index in range(130):
        name = _name_for(index, taken)
        taken.add(name)
        names.append(name)

    assert len(set(names)) == 130
    assert names[:2] == [("Amara", "Okonkwo"), ("Theo", "Delacroix")]
    assert not any(char.isdigit() for first, last in names for char in first + last)
    assert all(first in FIRST_NAMES and last in SURNAMES for first, last in names)
    emails = {email_local_part(*name) for name in names}
    assert len(emails) == 130


def test_two_cohorts_in_your_brand_hold_distinct_real_people_and_rebuild_in_place(
    mock_site_context: Site,
) -> None:
    brand = ensure_your_brand_organisation(mock_site_context)

    autumn = _build(mock_site_context, "Autumn Cohort", 6, brand)
    winter = _build(mock_site_context, "Winter Cohort", 1, brand)

    names = _full_names(brand)
    assert len(names) == 7
    assert len(set(names)) == 7
    users = User.objects.filter(learner__organisation=brand)
    emails = {user.email for user in users}
    assert "amara.okonkwo@yourbrand.test" in emails
    assert all(email.endswith("@yourbrand.test") for email in emails)
    assert identities_that_read_as_test_data(users, [autumn, winter]) == []
    counts = (User.objects.count(), Learner.objects.count(), Cohort.objects.count())

    _build(mock_site_context, "Autumn Cohort", 6, brand)
    _build(mock_site_context, "Winter Cohort", 1, brand)

    assert (
        User.objects.count(),
        Learner.objects.count(),
        Cohort.objects.count(),
    ) == counts


def test_another_organisation_uses_its_own_domain(mock_site_context: Site) -> None:
    other = OrganisationFactory(name="Northside Institute", slug="northside")

    _build(mock_site_context, "Autumn Cohort", 2, other)

    emails = User.objects.filter(learner__organisation=other).values_list(
        "email", flat=True
    )
    assert emails
    assert all(email.endswith("@northside.test") for email in emails)


def test_a_name_whose_address_someone_else_holds_is_skipped(
    mock_site_context: Site,
) -> None:
    brand = ensure_your_brand_organisation(mock_site_context)
    holder = cast(
        User,
        UserFactory(
            email="sanne.bergstrom@yourbrand.test",
            password="their own password",  # pragma: allowlist secret
            first_name="Sanne",
            last_name="Bergstrom",
        ),
    )

    cohort = _build(mock_site_context, "Autumn Cohort", 3, brand)

    holder.refresh_from_db()
    members = User.objects.filter(learner__cohortmembership__cohort=cohort)
    assert (holder.check_password("their own password"), holder in members) == (
        True,
        False,
    )
    assert members.count() == 3
