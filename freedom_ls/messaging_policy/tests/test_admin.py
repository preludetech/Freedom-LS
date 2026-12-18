from __future__ import annotations

import html

import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib import admin
from django.contrib.sites.models import Site
from django.db import connection
from django.db.models import Model
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.learner_management.tests.scenario_world import custom_role_config
from freedom_ls.messaging_policy.factories import (
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.forms import (
    USE_SETTINGS_DEFAULT,
    SiteMessagingConfigForm,
)
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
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


REMOVED_ADMIN_MODELS = [
    OrganisationMessagingConfig,
    CohortMessagingConfig,
    LearnerMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    CohortCourseRegistrationMessagingConfig,
]


@pytest.mark.parametrize("model", REMOVED_ADMIN_MODELS)
def test_only_the_site_messaging_config_is_registered_in_the_admin(
    model: type[Model],
) -> None:
    assert admin.site.is_registered(model) is False
    assert admin.site.is_registered(SiteMessagingConfig) is True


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


def _site_config_url(row: SiteMessagingConfig) -> str:
    return reverse(
        "admin:freedom_ls_messaging_policy_sitemessagingconfig_change", args=[row.pk]
    )


def test_a_flag_change_writes_a_site_level_messaging_config_entry(
    staff_client: Client,
) -> None:
    row = SiteMessagingConfigFactory(
        learner_to_educator="inherit", learner_to_cohort_peer="closed"
    )

    staff_client.post(
        _site_config_url(row),
        {
            **POST_DATA,
            "learner_to_educator": "open",
            "offered_educator_roles": [USE_SETTINGS_DEFAULT],
        },
    )

    entry = AuditLogEntry.objects.get(action="messaging_config.changed")
    assert (entry.organisation, entry.details["owner"], entry.details["flags"]) == (
        None,
        "site",
        [
            {
                "flag": "learner_to_educator",
                "label": FLAG_LABELS["learner_to_educator"],
                "old": "inherit",
                "new": "open",
            }
        ],
    )


def test_a_flags_only_change_writes_no_record_changed_entry(
    staff_client: Client,
) -> None:
    row = SiteMessagingConfigFactory(
        learner_to_educator="inherit", learner_to_cohort_peer="closed"
    )

    staff_client.post(
        _site_config_url(row),
        {
            **POST_DATA,
            "learner_to_educator": "open",
            "offered_educator_roles": [USE_SETTINGS_DEFAULT],
        },
    )

    assert not AuditLogEntry.objects.filter(action="record.changed").exists()


def test_an_add_writes_record_created_naming_no_flags(
    staff_client: Client,
) -> None:
    staff_client.post(
        reverse(ADD_URL),
        {**POST_DATA, "offered_educator_roles": ["cohort_admin"]},
    )

    entry = AuditLogEntry.objects.get(action="record.created")
    assert [item["field"] for item in entry.details["fields"]] == [
        "offered_educator_roles"
    ]


def test_a_roles_change_writes_record_changed_naming_only_the_roles_field(
    staff_client: Client,
) -> None:
    row = SiteMessagingConfigFactory(
        learner_to_educator="open",
        learner_to_cohort_peer="closed",
        learner_to_course_peer="inherit",
        offered_educator_roles=None,
    )

    staff_client.post(
        _site_config_url(row),
        {**POST_DATA, "offered_educator_roles": ["cohort_admin"]},
    )

    entry = AuditLogEntry.objects.get(action="record.changed")
    assert [item["field"] for item in entry.details["fields"]] == [
        "offered_educator_roles"
    ]
    assert not AuditLogEntry.objects.filter(action="messaging_config.changed").exists()
