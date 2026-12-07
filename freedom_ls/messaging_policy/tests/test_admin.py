from __future__ import annotations

import html
from collections.abc import Callable
from typing import NamedTuple, cast

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.admin.widgets import AutocompleteSelect
from django.contrib.sites.models import Site
from django.db import connection
from django.db.models import Model
from django.forms import Select
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from freedom_ls.learner_management.admin_forms import (
    NO_LEARNER,
    NOT_REGISTERED,
    SEVERAL_ORGANISATIONS,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_management.tests.scenario_world import custom_role_config
from freedom_ls.messaging_policy.factories import (
    CohortCourseRegistrationMessagingConfigFactory,
    CohortMessagingConfigFactory,
    LearnerCourseRegistrationMessagingConfigFactory,
    LearnerMessagingConfigFactory,
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.forms import (
    USE_SETTINGS_DEFAULT,
    SiteMessagingConfigForm,
)
from freedom_ls.messaging_policy.models import (
    FLAG_NAMES,
    CohortCourseRegistrationMessagingConfig,
    CohortMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    LearnerMessagingConfig,
    OrganisationMessagingConfig,
    SiteMessagingConfig,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.site_context import site_context

pytestmark = pytest.mark.django_db

ADD_URL = "admin:freedom_ls_messaging_policy_sitemessagingconfig_add"
CHANGELIST_URL = "admin:freedom_ls_messaging_policy_sitemessagingconfig_changelist"
POST_DATA = {
    "learner_to_educator": "open",
    "learner_to_cohort_peer": "closed",
    "learner_to_course_peer": "inherit",
}


def test_the_add_page_shows_the_flags_and_no_site_field(
    staff_client: Client,
) -> None:
    response = staff_client.get(reverse(ADD_URL))

    content = response.content.decode()
    assert response.status_code == 200
    assert all(f'name="{flag}"' in content for flag in FLAG_NAMES)
    assert 'name="site"' not in content


def test_the_add_page_shows_the_flag_help_text(staff_client: Client) -> None:
    response = staff_client.get(reverse(ADD_URL))

    assert '"Inherit" uses the next level up.' in html.unescape(
        response.content.decode()
    )


def test_a_post_creates_the_row_for_the_site(
    staff_client: Client, mock_site_context: Site
) -> None:
    response = staff_client.post(reverse(ADD_URL), POST_DATA)

    assert response.status_code == 302
    config = SiteMessagingConfig.objects.get()
    assert config.site == mock_site_context
    assert config.learner_to_educator == "open"


def test_the_changelist_shows_the_flags(staff_client: Client) -> None:
    SiteMessagingConfigFactory(learner_to_educator="open")

    response = staff_client.get(reverse(CHANGELIST_URL))

    content = response.content.decode()
    assert response.status_code == 200
    assert all(f"field-{flag}" in content for flag in FLAG_NAMES)


def _changelist_queries(staff_client: Client, url: str) -> int:
    """Queries one GET of the changelist runs, after a warm-up request has filled
    the per-process caches the admin reads."""
    staff_client.get(url)
    with CaptureQueriesContext(connection) as context:
        staff_client.get(url)
    return len(context.captured_queries)


def test_the_changelist_row_costs_no_extra_query(staff_client: Client) -> None:
    # A site has at most one row, so the empty changelist is the baseline.
    url = reverse(CHANGELIST_URL)
    with_no_rows = _changelist_queries(staff_client, url)
    SiteMessagingConfigFactory()

    assert _changelist_queries(staff_client, url) == with_no_rows


def test_a_second_post_for_the_site_is_a_form_error(staff_client: Client) -> None:
    SiteMessagingConfigFactory()

    response = staff_client.post(reverse(ADD_URL), POST_DATA)

    assert response.status_code == 200
    assert response.context["adminform"].form.non_field_errors()
    assert SiteMessagingConfig.objects.count() == 1


OFFERED_ROLE_KEYS = {
    "site_admin",
    "organisation_admin",
    "cohort_admin",
    "cohort_viewer",
    "mark_moderator",
}


def _choice_values(form: SiteMessagingConfigForm) -> set[str]:
    return {
        str(value) for value, _label in form.fields["offered_educator_roles"].choices
    }


def test_the_add_page_offers_the_settings_default_and_only_view_learner_roles(
    staff_client: Client,
) -> None:
    response = staff_client.get(reverse(ADD_URL))

    assert _choice_values(response.context["adminform"].form) == {
        USE_SETTINGS_DEFAULT,
        *OFFERED_ROLE_KEYS,
    }


@pytest.mark.parametrize(
    ("posted", "stored"),
    [
        ([USE_SETTINGS_DEFAULT], None),
        ([], []),
        (["cohort_admin", "cohort_viewer"], ["cohort_admin", "cohort_viewer"]),
    ],
    ids=["settings_default", "nothing_ticked", "two_roles"],
)
def test_a_post_stores_the_chosen_offered_roles(
    staff_client: Client, posted: list[str], stored: list[str] | None
) -> None:
    response = staff_client.post(
        reverse(ADD_URL), {**POST_DATA, "offered_educator_roles": posted}
    )

    assert response.status_code == 302
    assert SiteMessagingConfig.objects.get().offered_educator_roles == stored


@pytest.mark.parametrize(
    "posted",
    [[USE_SETTINGS_DEFAULT, "cohort_admin"], ["no_such_role"], ["system_admin"]],
    ids=["default_and_role", "unknown_key", "role_without_view_learner"],
)
def test_a_post_with_an_invalid_offered_roles_choice_is_a_form_error(
    staff_client: Client, posted: list[str]
) -> None:
    response = staff_client.post(
        reverse(ADD_URL), {**POST_DATA, "offered_educator_roles": posted}
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.errors["offered_educator_roles"]
    assert SiteMessagingConfig.objects.count() == 0


def test_the_change_page_of_a_row_using_the_settings_default_ticks_that_option(
    staff_client: Client,
) -> None:
    row = SiteMessagingConfigFactory(offered_educator_roles=None)

    response = staff_client.get(
        reverse(
            "admin:freedom_ls_messaging_policy_sitemessagingconfig_change",
            args=[row.pk],
        )
    )

    form = response.context["adminform"].form
    assert form.initial["offered_educator_roles"] == [USE_SETTINGS_DEFAULT]


def test_forms_bound_to_two_sites_offer_each_sites_own_roles(
    mock_site_context: Site, settings: SettingsWrapper
) -> None:
    other_site = SiteFactory(name="Other site", domain="other.example.com")
    first = type("First", (SiteMessagingConfigForm,), {"site": mock_site_context})
    second = type("Second", (SiteMessagingConfigForm,), {"site": other_site})

    with custom_role_config(mock_site_context, settings):
        first_choices = _choice_values(first())
    second_choices = _choice_values(second())

    assert first_choices - second_choices == {"custom_educator"}


class OwnerLevel(NamedTuple):
    model_name: str
    owner_field: str
    make_owner: Callable[[], Model]
    make_row: Callable[[Model], object]
    model: type[Model]
    # The add form's field that picks the owner, and what a post puts in it.
    picker_field: str
    picker_post: Callable[[Model], dict[str, object]]


def _pk_post(field: str) -> Callable[[Model], dict[str, object]]:
    return lambda owner: {field: owner.pk}


def _learner_email_post(learner: Model) -> dict[str, object]:
    return {"learner_email": cast(Learner, learner).user.email}


def _registration_email_post(registration: Model) -> dict[str, object]:
    picked = cast(LearnerCourseRegistration, registration)
    return {"learner_email": picked.learner.user.email, "course": picked.course.pk}


OWNER_LEVELS = {
    "organisation": OwnerLevel(
        "organisationmessagingconfig",
        "organisation",
        OrganisationFactory,
        lambda owner: OrganisationMessagingConfigFactory(organisation=owner),
        OrganisationMessagingConfig,
        "organisation",
        _pk_post("organisation"),
    ),
    "cohort": OwnerLevel(
        "cohortmessagingconfig",
        "cohort",
        CohortFactory,
        lambda owner: CohortMessagingConfigFactory(cohort=owner),
        CohortMessagingConfig,
        "cohort",
        _pk_post("cohort"),
    ),
    "learner": OwnerLevel(
        "learnermessagingconfig",
        "learner",
        LearnerFactory,
        lambda owner: LearnerMessagingConfigFactory(learner=owner),
        LearnerMessagingConfig,
        "learner_email",
        _learner_email_post,
    ),
}


def _url(level: OwnerLevel, action: str) -> str:
    return reverse(f"admin:freedom_ls_messaging_policy_{level.model_name}_{action}")


@pytest.fixture(params=list(OWNER_LEVELS.values()), ids=list(OWNER_LEVELS))
def level(request: pytest.FixtureRequest) -> OwnerLevel:
    return cast(OwnerLevel, request.param)


def test_an_owner_level_add_page_shows_the_owner_the_flags_and_no_site_field(
    staff_client: Client, level: OwnerLevel
) -> None:
    response = staff_client.get(_url(level, "add"))

    content = response.content.decode()
    assert response.status_code == 200
    assert f'name="{level.picker_field}"' in content
    assert all(f'name="{flag}"' in content for flag in FLAG_NAMES)
    assert 'name="site"' not in content


def test_an_owner_level_add_page_shows_the_flag_help_text(
    staff_client: Client, level: OwnerLevel
) -> None:
    response = staff_client.get(_url(level, "add"))

    assert '"Inherit" uses the next level up.' in html.unescape(
        response.content.decode()
    )


def test_an_owner_level_post_creates_the_row_for_the_owner(
    staff_client: Client, mock_site_context: Site, level: OwnerLevel
) -> None:
    owner = level.make_owner()

    response = staff_client.post(
        _url(level, "add"), {**POST_DATA, **level.picker_post(owner)}
    )

    assert response.status_code == 302
    row = level.model.objects.get()
    assert getattr(row, level.owner_field) == owner
    assert row.site == mock_site_context


def test_an_owner_level_changelist_shows_the_flags(
    staff_client: Client, level: OwnerLevel
) -> None:
    level.make_row(level.make_owner())

    response = staff_client.get(_url(level, "changelist"))

    content = response.content.decode()
    assert response.status_code == 200
    assert all(f"field-{flag}" in content for flag in FLAG_NAMES)


def test_an_owner_level_changelist_query_count_does_not_grow_with_the_rows(
    staff_client: Client, level: OwnerLevel
) -> None:
    url = _url(level, "changelist")
    level.make_row(level.make_owner())
    with_one_row = _changelist_queries(staff_client, url)
    level.make_row(level.make_owner())
    level.make_row(level.make_owner())

    assert _changelist_queries(staff_client, url) == with_one_row


def test_a_second_post_for_the_same_owner_is_a_form_error(
    staff_client: Client, level: OwnerLevel
) -> None:
    owner = level.make_owner()
    level.make_row(owner)

    response = staff_client.post(
        _url(level, "add"), {**POST_DATA, **level.picker_post(owner)}
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.errors[level.picker_field]
    assert level.model.objects.count() == 1


def test_the_organisation_admin_page_carries_no_messaging_inline(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = staff_client.get(
        reverse(
            "admin:freedom_ls_organisations_organisation_change",
            args=[organisation.pk],
        )
    )

    assert response.status_code == 200
    assert not any(
        "messagingconfig" in inline.opts.model._meta.model_name
        for inline in response.context["inline_admin_formsets"]
    )


class RegistrationLevel(NamedTuple):
    model_name: str
    make_registration: Callable[[], Model]
    make_row: Callable[[Model], object]
    model: type[Model]
    picker_field: str
    picker_post: Callable[[Model], dict[str, object]]


REGISTRATION_LEVELS = {
    "learner_registration": RegistrationLevel(
        "learnercourseregistrationmessagingconfig",
        LearnerCourseRegistrationFactory,
        lambda registration: LearnerCourseRegistrationMessagingConfigFactory(
            registration=registration
        ),
        LearnerCourseRegistrationMessagingConfig,
        "learner_email",
        _registration_email_post,
    ),
    "cohort_registration": RegistrationLevel(
        "cohortcourseregistrationmessagingconfig",
        CohortCourseRegistrationFactory,
        lambda registration: CohortCourseRegistrationMessagingConfigFactory(
            registration=registration
        ),
        CohortCourseRegistrationMessagingConfig,
        "registration",
        _pk_post("registration"),
    ),
}
REGISTRATION_POST_DATA = {"learner_to_course_peer": "open"}


def _registration_url(level: RegistrationLevel, action: str) -> str:
    return reverse(f"admin:freedom_ls_messaging_policy_{level.model_name}_{action}")


@pytest.fixture(
    params=list(REGISTRATION_LEVELS.values()), ids=list(REGISTRATION_LEVELS)
)
def registration_level(request: pytest.FixtureRequest) -> RegistrationLevel:
    return cast(RegistrationLevel, request.param)


def test_a_registration_add_page_shows_only_the_course_peer_flag(
    staff_client: Client, registration_level: RegistrationLevel
) -> None:
    response = staff_client.get(_registration_url(registration_level, "add"))

    content = response.content.decode()
    assert response.status_code == 200
    assert f'name="{registration_level.picker_field}"' in content
    assert 'name="learner_to_course_peer"' in content
    assert 'name="learner_to_educator"' not in content
    assert 'name="learner_to_cohort_peer"' not in content
    assert 'name="site"' not in content


def test_a_registration_add_page_shows_the_flag_help_text(
    staff_client: Client, registration_level: RegistrationLevel
) -> None:
    response = staff_client.get(_registration_url(registration_level, "add"))

    assert '"Inherit" uses the next level up.' in html.unescape(
        response.content.decode()
    )


def test_a_registration_post_creates_the_row_for_the_registration(
    staff_client: Client, mock_site_context: Site, registration_level: RegistrationLevel
) -> None:
    registration = registration_level.make_registration()

    response = staff_client.post(
        _registration_url(registration_level, "add"),
        {**REGISTRATION_POST_DATA, **registration_level.picker_post(registration)},
    )

    assert response.status_code == 302
    row = registration_level.model.objects.get()
    assert row.registration == registration
    assert row.site == mock_site_context


def test_a_registration_changelist_shows_the_course_peer_flag(
    staff_client: Client, registration_level: RegistrationLevel
) -> None:
    registration_level.make_row(registration_level.make_registration())

    response = staff_client.get(_registration_url(registration_level, "changelist"))

    assert response.status_code == 200
    assert "field-learner_to_course_peer" in response.content.decode()


def test_a_registration_changelist_query_count_does_not_grow_with_the_rows(
    staff_client: Client, registration_level: RegistrationLevel
) -> None:
    url = _registration_url(registration_level, "changelist")
    registration_level.make_row(registration_level.make_registration())
    with_one_row = _changelist_queries(staff_client, url)
    registration_level.make_row(registration_level.make_registration())
    registration_level.make_row(registration_level.make_registration())

    assert _changelist_queries(staff_client, url) == with_one_row


def test_a_second_registration_post_for_the_same_registration_is_a_form_error(
    staff_client: Client, registration_level: RegistrationLevel
) -> None:
    registration = registration_level.make_registration()
    registration_level.make_row(registration)

    response = staff_client.post(
        _registration_url(registration_level, "add"),
        {**REGISTRATION_POST_DATA, **registration_level.picker_post(registration)},
    )

    assert response.status_code == 200
    assert response.context["adminform"].form.errors[registration_level.picker_field]
    assert registration_level.model.objects.count() == 1


@pytest.mark.parametrize(
    ("model_name", "field"),
    [
        ("cohortmessagingconfig", "cohort"),
        ("cohortcourseregistrationmessagingconfig", "registration"),
    ],
)
def test_the_add_form_picks_a_cohort_or_cohort_registration_with_a_plain_select(
    staff_client: Client, model_name: str, field: str
) -> None:
    response = staff_client.get(
        reverse(f"admin:freedom_ls_messaging_policy_{model_name}_add")
    )

    widget = response.context["adminform"].form.fields[field].widget.widget
    assert isinstance(widget, Select)
    assert not isinstance(widget, AutocompleteSelect)


def test_the_cohort_registration_picker_query_count_does_not_grow_with_registrations(
    staff_client: Client,
) -> None:
    url = reverse(
        "admin:freedom_ls_messaging_policy_cohortcourseregistrationmessagingconfig_add"
    )
    CohortCourseRegistrationFactory.create_batch(2)
    few = _changelist_queries(staff_client, url)
    CohortCourseRegistrationFactory.create_batch(10)

    many = _changelist_queries(staff_client, url)

    assert many == few


LEARNER_ADD_URL = "admin:freedom_ls_messaging_policy_learnermessagingconfig_add"
REGISTRATION_ADD_URL = (
    "admin:freedom_ls_messaging_policy_learnercourseregistrationmessagingconfig_add"
)


def test_the_learner_email_is_matched_whatever_its_case(
    staff_client: Client,
) -> None:
    learner = LearnerFactory()

    response = staff_client.post(
        reverse(LEARNER_ADD_URL),
        {**POST_DATA, "learner_email": learner.user.email.upper()},
    )

    assert response.status_code == 302
    assert LearnerMessagingConfig.objects.get().learner == learner


def test_an_email_with_no_learner_is_a_form_error(staff_client: Client) -> None:
    response = staff_client.post(
        reverse(LEARNER_ADD_URL), {**POST_DATA, "learner_email": "nobody@example.com"}
    )

    assert response.context["adminform"].form.errors["learner_email"] == [NO_LEARNER]
    assert not LearnerMessagingConfig.objects.exists()


def test_another_sites_learner_is_not_matched(
    staff_client: Client, mock_site_context: Site
) -> None:
    with site_context(SiteFactory()):
        other = LearnerFactory()

    response = staff_client.post(
        reverse(LEARNER_ADD_URL), {**POST_DATA, "learner_email": other.user.email}
    )

    assert response.context["adminform"].form.errors["learner_email"] == [NO_LEARNER]


def test_an_email_in_two_organisations_needs_the_organisation(
    staff_client: Client,
) -> None:
    first = LearnerFactory()
    second = LearnerFactory(user=first.user)

    unpicked = staff_client.post(
        reverse(LEARNER_ADD_URL), {**POST_DATA, "learner_email": first.user.email}
    )
    picked = staff_client.post(
        reverse(LEARNER_ADD_URL),
        {
            **POST_DATA,
            "learner_email": first.user.email,
            "organisation": str(second.organisation.pk),
        },
    )

    assert unpicked.context["adminform"].form.errors["organisation"] == [
        SEVERAL_ORGANISATIONS
    ]
    assert picked.status_code == 302
    assert LearnerMessagingConfig.objects.get().learner == second


def test_a_course_the_learner_is_not_registered_for_is_a_form_error(
    staff_client: Client,
) -> None:
    registration = LearnerCourseRegistrationFactory()
    other_course = LearnerCourseRegistrationFactory().course

    response = staff_client.post(
        reverse(REGISTRATION_ADD_URL),
        {
            **REGISTRATION_POST_DATA,
            "learner_email": registration.learner.user.email,
            "course": str(other_course.pk),
        },
    )

    assert response.context["adminform"].form.errors["course"] == [NOT_REGISTERED]


def test_the_change_page_shows_the_rows_learner_email_and_course(
    staff_client: Client,
) -> None:
    row = LearnerCourseRegistrationMessagingConfigFactory()
    url = reverse(
        "admin:freedom_ls_messaging_policy_learnercourseregistrationmessagingconfig_change",
        args=[row.pk],
    )

    form = staff_client.get(url).context["adminform"].form

    assert form["learner_email"].value() == row.registration.learner.user.email
    assert form["course"].value() == row.registration.course_id
    assert form["organisation"].value() == row.registration.learner.organisation_id


def test_saving_the_change_page_unchanged_keeps_the_row(staff_client: Client) -> None:
    row = LearnerMessagingConfigFactory()
    url = reverse(
        "admin:freedom_ls_messaging_policy_learnermessagingconfig_change",
        args=[row.pk],
    )

    response = staff_client.post(
        url, {**POST_DATA, "learner_email": row.learner.user.email}
    )

    assert response.status_code == 302
    assert LearnerMessagingConfig.objects.get().learner == row.learner
