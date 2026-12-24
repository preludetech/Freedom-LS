"""The organisation messaging settings panel and its save action."""

from __future__ import annotations

from collections.abc import Callable

import lxml.html
import pytest
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site
from django.db.models import QuerySet
from django.http import HttpResponse
from django.test import Client

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.writer import subject_key
from freedom_ls.comms.messaging_policy import MessagingPolicy
from freedom_ls.educator_interface.tests.helpers import (
    _audit_log_document,
    _audit_log_rows,
    _interface_url,
    _post,
    course_page_url,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerCourseRegistrationFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.role_assignment import assign_role
from freedom_ls.messaging_policy.factories import (
    CohortCourseRegistrationMessagingConfigFactory,
    CohortMessagingConfigFactory,
    LearnerMessagingConfigFactory,
    OrganisationMessagingConfigFactory,
    SiteMessagingConfigFactory,
)
from freedom_ls.messaging_policy.forms import CHOICE_LABELS, INHERITED_PLACES
from freedom_ls.messaging_policy.models import (
    FLAG_LABELS,
    FLAG_NAMES,
    CohortCourseRegistrationMessagingConfig,
    CohortMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
    LearnerMessagingConfig,
    MessagingFlag,
    OrganisationMessagingConfig,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.panel_triggers import trigger_url


class OtherPolicy(MessagingPolicy):
    """A policy that does not read the layered rows, with no recipients."""

    def recipients_for(self, *, sender: User, site: Site) -> QuerySet[User]:
        return User.objects.none()


PANEL = "organisation-settings/__tabs/settings/__panels/messaging"
ACTION = f"{PANEL}/__actions/save_messaging_settings"


@pytest.fixture(autouse=True)
def _messaging_on(settings: SettingsWrapper) -> None:
    settings.MESSAGING_ENABLED = True


def _url(organisation: Organisation, path: str) -> str:
    return _interface_url(organisation.slug, path)


def _all(value: str) -> dict[str, str]:
    return dict.fromkeys(FLAG_NAMES, value)


def _holder_client(
    logged_in_client: Callable[..., Client], target: object, role: str
) -> Client:
    user = UserFactory(staff=True)
    assign_role(UserFactory(superuser=True), user, role, target)
    return logged_in_client(user)


def _default_line(html: str, flag: str) -> str:
    """What the flag's row says it inherits."""
    (line,) = lxml.html.fromstring(html).cssselect(
        f"[data-messaging-flag={flag}] [data-default]"
    )
    return str(line.text_content())


@pytest.mark.django_db
def test_the_panel_renders_for_an_organisation_admin(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    client = _holder_client(logged_in_client, organisation, "organisation_admin")

    response = client.get(_url(organisation, "organisation-settings/__tabs/settings"))

    document = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    assert "Messaging settings" in response.content.decode()
    (form,) = document.cssselect("form#organisation-messaging-form")
    assert len(form.cssselect("[data-messaging-flag]")) == len(FLAG_NAMES)
    assert len(form.cssselect("select")) == len(FLAG_NAMES)
    assert form.cssselect("[data-messaging-flag] input[type=radio]") == []
    line = _default_line(response.content.decode(), "learner_to_cohort_peer")
    assert INHERITED_PLACES["settings"] in line
    assert CHOICE_LABELS[MessagingFlag.CLOSED] in line


@pytest.mark.django_db
def test_the_organisation_messaging_form_carries_a_csrf_token(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    """The settings form rendered into the page held no csrfmiddlewaretoken, so
    a save with JavaScript off was refused with a 403."""
    organisation = OrganisationFactory()
    client = _holder_client(logged_in_client, organisation, "organisation_admin")

    response = client.get(_url(organisation, "organisation-settings/__tabs/settings"))

    document = lxml.html.fromstring(response.content.decode())
    (form,) = document.cssselect("form#organisation-messaging-form")
    (token,) = form.cssselect("input[name=csrfmiddlewaretoken]")
    assert token.get("value")


@pytest.mark.django_db
def test_the_default_names_the_site_row_that_supplies_the_value(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    SiteMessagingConfigFactory(learner_to_educator="open")

    response = staff_client.get(_url(organisation, PANEL))

    line = _default_line(response.content.decode(), "learner_to_educator")
    assert INHERITED_PLACES["site"] in line
    assert CHOICE_LABELS[MessagingFlag.OPEN] in line


@pytest.mark.django_db
def test_no_row_carries_a_note(staff_client: Client) -> None:
    organisation = OrganisationFactory()

    html = staff_client.get(_url(organisation, PANEL)).content.decode()

    assert "never stops an educator starting a conversation" not in html


@pytest.mark.django_db
def test_the_panel_is_absent_when_messaging_is_off(
    staff_client: Client, settings: SettingsWrapper
) -> None:
    settings.MESSAGING_ENABLED = False
    organisation = OrganisationFactory()

    page = staff_client.get(_url(organisation, "organisation-settings"))

    assert "Messaging settings" not in page.content.decode()
    assert staff_client.get(_url(organisation, PANEL)).status_code == 404


@pytest.mark.django_db
def test_the_panel_is_absent_under_another_policy(
    staff_client: Client, settings: SettingsWrapper
) -> None:
    settings.MESSAGING_POLICY = f"{__name__}.OtherPolicy"
    organisation = OrganisationFactory()

    page = staff_client.get(_url(organisation, "organisation-settings"))

    assert "Messaging settings" not in page.content.decode()
    assert staff_client.get(_url(organisation, PANEL)).status_code == 404


@pytest.mark.django_db
def test_posting_the_fields_alone_saves_the_flags(staff_client: Client) -> None:
    organisation = OrganisationFactory()

    response = _post(
        staff_client,
        _url(organisation, ACTION),
        {**_all("inherit"), "learner_to_educator": "closed"},
    )

    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert response.status_code == 200
    assert "Messaging settings saved" in response.content.decode()
    assert row.learner_to_educator == "closed"


@pytest.mark.django_db
def test_a_browser_post_without_javascript_saves_and_redirects(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = staff_client.post(
        _url(organisation, ACTION),
        {**_all("inherit"), "learner_to_cohort_peer": "open"},
    )

    assert response.status_code == 303
    assert (
        OrganisationMessagingConfig.objects.get(
            organisation=organisation
        ).learner_to_cohort_peer
        == "open"
    )


@pytest.mark.django_db
def test_a_value_outside_the_choices_answers_422_and_saves_nothing(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = _post(
        staff_client,
        _url(organisation, ACTION),
        {**_all("inherit"), "learner_to_educator": "maybe"},
    )

    assert response.status_code == 422
    assert not OrganisationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_the_entry_shows_on_the_organisation_audit_log(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    _post(
        staff_client,
        _url(organisation, ACTION),
        {**_all("inherit"), "learner_to_educator": "open"},
    )

    rows = _audit_log_rows(_audit_log_document(staff_client, organisation))

    assert any("Messaging settings changed" in " ".join(row) for row in rows)
    assert AuditLogEntry.unscoped.filter(action="messaging_config.changed").count() == 1


@pytest.mark.django_db
def test_the_organisation_panel_offers_the_roles_it_controls_and_names_the_default(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    document = lxml.html.fromstring(
        staff_client.get(_url(organisation, PANEL)).content.decode()
    )

    (row,) = document.cssselect("[data-offered-roles]")
    assert "Educators learners can message" in row.text_content()
    (inherited,) = row.cssselect("[data-default]")
    assert INHERITED_PLACES["settings"] in inherited.text_content()
    assert "Cohort admin" in inherited.text_content()
    modes = row.cssselect("input[name=offered_educator_roles_mode]")
    assert [(m.get("value"), m.get("checked") is not None) for m in modes] == [
        ("default", True),
        ("choose", False),
    ]
    assert {c.get("value") for c in row.cssselect("input[type=checkbox]")} == {
        "organisation_admin",
        "cohort_admin",
        "cohort_viewer",
        "mark_moderator",
    }


@pytest.mark.django_db
def test_the_roles_rows_current_setting_reads_like_the_flag_rows_label(
    staff_client: Client,
) -> None:
    """The roles row heads its radios with a legend. The site styles every legend
    bold and indented, so this one sets the flag rows' label weight and no
    inline padding."""
    document = lxml.html.fromstring(
        staff_client.get(_url(OrganisationFactory(), PANEL)).content.decode()
    )

    (legend,) = document.cssselect("[data-offered-roles] legend:not(.sr-only)")
    assert "Current setting" in legend.text_content()
    assert {"px-0", "font-medium", "text-muted"} <= set(legend.classes)


@pytest.mark.django_db
def test_choosing_roles_stores_them_and_records_the_change(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = _post(
        staff_client,
        _url(organisation, ACTION),
        {
            **_all("inherit"),
            "offered_educator_roles_mode": "choose",
            "offered_educator_roles": ["cohort_viewer"],
        },
    )

    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert response.status_code == 200
    assert row.offered_educator_roles == ["cohort_viewer"]
    (entry,) = AuditLogEntry.unscoped.filter(action="messaging_config.changed")
    assert entry.details["flags"] == [
        {
            "flag": "offered_educator_roles",
            "label": "Educators learners can message",
            "old": "inherit",
            "new": "Cohort viewer",
        }
    ]


@pytest.mark.django_db
def test_inherit_for_the_roles_stores_none(staff_client: Client) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, offered_educator_roles=["cohort_viewer"]
    )

    _post(
        staff_client,
        _url(organisation, ACTION),
        {**_all("inherit"), "offered_educator_roles_mode": "default"},
    )

    row = OrganisationMessagingConfig.objects.get(organisation=organisation)
    assert row.offered_educator_roles is None


@pytest.mark.django_db
def test_a_role_the_organisation_does_not_control_is_refused(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()

    response = _post(
        staff_client,
        _url(organisation, ACTION),
        {
            **_all("inherit"),
            "offered_educator_roles_mode": "choose",
            "offered_educator_roles": ["site_admin"],
        },
    )

    assert response.status_code == 422
    assert not OrganisationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_the_cohort_panel_has_no_roles_row(staff_client: Client) -> None:
    cohort = CohortFactory()

    html = staff_client.get(_cohort_url(cohort, COHORT_PANEL)).content.decode()

    assert "data-offered-roles" not in html


@pytest.mark.django_db
def test_a_cohort_admin_gets_a_404_on_the_panel_and_its_action(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    cohort = CohortFactory(organisation=organisation)
    client = _holder_client(logged_in_client, cohort, "cohort_admin")

    assert client.get(_url(organisation, PANEL)).status_code == 404
    assert client.post(_url(organisation, ACTION), _all("open")).status_code == 404
    assert not OrganisationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_admin_of_another_organisation_can_neither_read_nor_post(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    organisation = OrganisationFactory()
    other = OrganisationFactory()
    client = _holder_client(logged_in_client, other, "organisation_admin")

    assert client.get(_url(organisation, PANEL)).status_code == 404
    assert client.post(_url(organisation, ACTION), _all("open")).status_code == 404
    assert not OrganisationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_each_rows_select_is_named_for_its_setting_and_shows_the_stored_choice(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_cohort_peer="closed"
    )

    document = lxml.html.fromstring(
        staff_client.get(_url(organisation, PANEL)).content.decode()
    )

    assert document.cssselect("button[data-override], button[data-use-default]") == []
    for flag, label in FLAG_LABELS.items():
        (row,) = document.cssselect(f"[data-messaging-flag={flag}]")
        (select,) = row.cssselect(f"select[name={flag}]")
        (select_label,) = row.cssselect(f"label[for={select.get('id')}]")
        assert select_label.text_content() == f"Current setting for {label}"
        expected = "closed" if flag == "learner_to_cohort_peer" else "inherit"
        assert select.cssselect("option[selected]")[0].get("value") == expected


COHORT_PANEL = "__tabs/settings/__panels/messaging"
COHORT_ACTION = f"{COHORT_PANEL}/__actions/save_messaging_settings"


def _cohort_url(cohort: Cohort, path: str) -> str:
    return _interface_url(cohort.organisation.slug, f"cohorts/{cohort.pk}/{path}")


@pytest.mark.django_db
def test_the_cohort_settings_tab_shows_the_panel_to_an_organisation_admin(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    client = _holder_client(logged_in_client, cohort.organisation, "organisation_admin")

    response = client.get(_cohort_url(cohort, "__tabs/settings"))

    document = lxml.html.fromstring(response.content.decode())
    headings = [h.text_content().strip() for h in document.cssselect("h2")]
    assert "Messaging settings" in headings
    assert "Messages" not in headings
    assert document.cssselect("form#cohort-messaging-form")


@pytest.mark.django_db
def test_the_cohort_default_names_the_organisation_that_supplies_it(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    OrganisationMessagingConfigFactory(
        organisation=organisation, learner_to_cohort_peer="open"
    )
    cohort = CohortFactory(organisation=organisation)

    html = staff_client.get(_cohort_url(cohort, COHORT_PANEL)).content.decode()

    line = _default_line(html, "learner_to_cohort_peer")
    assert INHERITED_PLACES["organisation"] in line
    assert CHOICE_LABELS[MessagingFlag.OPEN] in line


@pytest.mark.django_db
def test_a_cohort_save_writes_the_cohort_row_and_shows_on_its_history(
    staff_client: Client,
) -> None:
    cohort = CohortFactory()

    response = _post(
        staff_client,
        _cohort_url(cohort, COHORT_ACTION),
        {**_all("inherit"), "learner_to_cohort_peer": "closed"},
    )

    assert response.status_code == 200
    assert (
        CohortMessagingConfig.objects.get(cohort=cohort).learner_to_cohort_peer
        == "closed"
    )
    entry = AuditLogEntry.unscoped.get(action="messaging_config.changed")
    assert subject_key(cohort) in entry.subjects


@pytest.mark.django_db
def test_a_cohort_admin_gets_a_404_on_the_cohort_panel_and_its_action(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    client = _holder_client(logged_in_client, cohort, "cohort_admin")

    assert client.get(_cohort_url(cohort, COHORT_PANEL)).status_code == 404
    assert (
        client.post(_cohort_url(cohort, COHORT_ACTION), _all("open")).status_code == 404
    )
    assert not CohortMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_admin_of_another_organisation_cannot_reach_a_cohorts_panel(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    client = _holder_client(
        logged_in_client, OrganisationFactory(), "organisation_admin"
    )

    assert client.get(_cohort_url(cohort, COHORT_PANEL)).status_code == 404
    assert (
        client.post(_cohort_url(cohort, COHORT_ACTION), _all("open")).status_code == 404
    )
    assert not CohortMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_inactive_cohort_shows_its_values_as_text_with_no_form_or_save(
    staff_client: Client,
) -> None:
    cohort = CohortFactory(is_active=False)
    CohortMessagingConfigFactory(cohort=cohort, learner_to_cohort_peer="open")

    response = staff_client.get(_cohort_url(cohort, COHORT_PANEL))

    document = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    (panel,) = document.cssselect("section[data-panel=messaging]")
    assert not panel.cssselect("form, input, button")
    choices = [c.text_content() for c in document.cssselect("[data-current-choice]")]
    inherit, opened = (
        CHOICE_LABELS[MessagingFlag.INHERIT],
        CHOICE_LABELS[MessagingFlag.OPEN],
    )
    assert choices == [inherit, opened, inherit]
    assert any(
        INHERITED_PLACES["settings"] in line.text_content()
        and CHOICE_LABELS[MessagingFlag.CLOSED] in line.text_content()
        for line in panel.cssselect("[data-default]")
    )


@pytest.mark.django_db
def test_a_stale_post_to_an_inactive_cohort_is_refused_and_writes_nothing(
    staff_client: Client,
) -> None:
    cohort = CohortFactory(is_active=False)

    response = _post(staff_client, _cohort_url(cohort, COHORT_ACTION), _all("open"))

    assert response.status_code == 422
    assert "is inactive" in response.content.decode()
    assert response["HX-Retarget"] == "#app-modal-body"
    assert not CohortMessagingConfig.objects.exists()
    assert not AuditLogEntry.unscoped.filter(action="messaging_config.changed").exists()


LEARNER_PANEL = "__tabs/settings/__panels/messaging"
LEARNER_ACTION = f"{LEARNER_PANEL}/__actions/save_messaging_settings"


def _learner_url(learner: Learner, path: str) -> str:
    return _interface_url(learner.organisation.slug, f"learners/{learner.pk}/{path}")


@pytest.mark.django_db
def test_the_learner_settings_tab_shows_the_panel_to_an_organisation_admin(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    learner = LearnerFactory()
    client = _holder_client(
        logged_in_client, learner.organisation, "organisation_admin"
    )

    response = client.get(_learner_url(learner, "__tabs/settings"))

    document = lxml.html.fromstring(response.content.decode())
    headings = [h.text_content().strip() for h in document.cssselect("h2")]
    assert "Messaging settings" in headings
    assert "Messages" not in headings
    assert document.cssselect("form#learner-messaging-form")


@pytest.mark.django_db
def test_the_learner_settings_tab_shows_the_panel_to_a_site_admin(
    staff_client: Client,
) -> None:
    learner = LearnerFactory()

    response = staff_client.get(_learner_url(learner, "__tabs/settings"))

    document = lxml.html.fromstring(response.content.decode())
    assert document.cssselect("form#learner-messaging-form")


@pytest.mark.django_db
def test_a_learner_in_disagreeing_cohorts_sees_a_line_per_cohort(
    staff_client: Client,
) -> None:
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)
    open_cohort = CohortFactory(organisation=organisation, name="Cohort <A>")
    closed_cohort = CohortFactory(organisation=organisation, name="Cohort B")
    CohortMessagingConfigFactory(cohort=open_cohort, learner_to_cohort_peer="open")
    CohortMessagingConfigFactory(cohort=closed_cohort, learner_to_cohort_peer="closed")
    CohortMembershipFactory(cohort=open_cohort, learner=learner)
    CohortMembershipFactory(cohort=closed_cohort, learner=learner)

    html = staff_client.get(_learner_url(learner, LEARNER_PANEL)).content.decode()

    assert "Cohort &lt;A&gt;" in html
    assert "Cohort <A>" not in html
    first, second = (
        line.text_content()
        for line in lxml.html.fromstring(html).cssselect(
            "[data-messaging-flag=learner_to_cohort_peer] [data-default-lines] li"
        )
    )
    for line, name, flag in (
        (first, "Cohort <A>", MessagingFlag.OPEN),
        (second, "Cohort B", MessagingFlag.CLOSED),
    ):
        assert name in line
        assert CHOICE_LABELS[flag] in line
        assert INHERITED_PLACES["cohort"] in line


@pytest.mark.django_db
def test_a_learner_save_writes_the_learner_row_and_shows_on_their_history(
    staff_client: Client,
) -> None:
    learner = LearnerFactory()

    response = _post(
        staff_client,
        _learner_url(learner, LEARNER_ACTION),
        {**_all("inherit"), "learner_to_educator": "closed"},
    )

    assert response.status_code == 200
    assert (
        LearnerMessagingConfig.objects.get(learner=learner).learner_to_educator
        == "closed"
    )
    entry = AuditLogEntry.unscoped.get(action="messaging_config.changed")
    assert subject_key(learner) in entry.subjects


@pytest.mark.django_db
def test_a_cohort_admin_gets_a_404_on_the_learner_panel_and_its_action(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    learner = LearnerFactory(organisation=cohort.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    client = _holder_client(logged_in_client, cohort, "cohort_admin")

    assert client.get(_learner_url(learner, LEARNER_PANEL)).status_code == 404
    assert (
        client.post(_learner_url(learner, LEARNER_ACTION), _all("open")).status_code
        == 404
    )
    assert not LearnerMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_admin_of_another_organisation_cannot_reach_a_learners_panel(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    learner = LearnerFactory()
    client = _holder_client(
        logged_in_client, OrganisationFactory(), "organisation_admin"
    )

    assert client.get(_learner_url(learner, LEARNER_PANEL)).status_code == 404
    assert (
        client.post(_learner_url(learner, LEARNER_ACTION), _all("open")).status_code
        == 404
    )
    assert not LearnerMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_inactive_learner_shows_their_values_as_text_with_no_form_or_save(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(is_active=False)
    LearnerMessagingConfigFactory(learner=learner, learner_to_cohort_peer="open")

    response = staff_client.get(_learner_url(learner, LEARNER_PANEL))

    document = lxml.html.fromstring(response.content.decode())
    assert response.status_code == 200
    (panel,) = document.cssselect("section[data-panel=messaging]")
    assert not panel.cssselect("form, input, button")
    choices = [c.text_content() for c in document.cssselect("[data-current-choice]")]
    inherit, opened = (
        CHOICE_LABELS[MessagingFlag.INHERIT],
        CHOICE_LABELS[MessagingFlag.OPEN],
    )
    assert choices == [inherit, opened, inherit]


@pytest.mark.django_db
def test_a_stale_post_to_an_inactive_learner_is_refused_and_writes_nothing(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(is_active=False)

    response = _post(staff_client, _learner_url(learner, LEARNER_ACTION), _all("open"))

    assert response.status_code == 422
    assert "is inactive" in response.content.decode()
    assert response["HX-Retarget"] == "#app-modal-body"
    assert not LearnerMessagingConfig.objects.exists()
    assert not AuditLogEntry.unscoped.filter(action="messaging_config.changed").exists()


REGISTRATION_ACTION = "__actions/registration_messaging_settings"
COHORT_ROW_ACTION = f"__tabs/courses/{REGISTRATION_ACTION}"
PAGE_ACTION = f"__panels/registration/{REGISTRATION_ACTION}"


def _course_page_url(registration: LearnerCourseRegistration, path: str = "") -> str:
    return course_page_url(registration, registration.learner, path)


def _registration_triggers(
    document: lxml.html.HtmlElement,
) -> list[lxml.html.HtmlElement]:
    return [
        button
        for button in document.cssselect("a[aria-haspopup='dialog'][hx-get]")
        if "registration_messaging_settings" in (trigger_url(button))
    ]


@pytest.mark.django_db
def test_an_organisation_admin_sees_the_action_on_each_active_cohort_registration(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    active = CohortCourseRegistrationFactory(cohort=cohort, course__title="Algebra")
    CohortCourseRegistrationFactory(
        cohort=cohort, course__title="Dormant", is_active=False
    )
    client = _holder_client(logged_in_client, cohort.organisation, "organisation_admin")

    response = client.get(_cohort_url(cohort, "__tabs/courses"))

    document = lxml.html.fromstring(response.content.decode())
    triggers = _registration_triggers(document.cssselect("table")[0])
    assert [t.get("aria-label") for t in triggers] == ["Messaging settings for Algebra"]
    assert f"registration={active.pk}" in str(trigger_url(triggers[0]))


@pytest.mark.django_db
def test_a_cohort_admin_does_not_see_the_action_and_is_denied_its_url(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    cohort = CohortFactory()
    registration = CohortCourseRegistrationFactory(cohort=cohort)
    client = _holder_client(logged_in_client, cohort, "cohort_admin")

    page = client.get(_cohort_url(cohort, "__tabs/courses"))
    action = client.get(
        f"{_cohort_url(cohort, COHORT_ROW_ACTION)}?registration={registration.pk}",
        HTTP_HX_REQUEST="true",
    )

    assert page.status_code == 200
    assert not _registration_triggers(lxml.html.fromstring(page.content.decode()))
    assert action.status_code == 403
    assert not CohortCourseRegistrationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_the_cohort_dialog_holds_the_course_peer_row_and_no_note(
    staff_client: Client,
) -> None:
    registration = CohortCourseRegistrationFactory()

    response = staff_client.get(
        f"{_cohort_url(registration.cohort, COHORT_ROW_ACTION)}"
        f"?registration={registration.pk}",
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    html = response.content.decode()
    assert "beats this one" not in html
    (row,) = lxml.html.fromstring(html).cssselect("[data-messaging-flag]")
    assert row.get("data-messaging-flag") == "learner_to_course_peer"
    assert row.cssselect("select[name=learner_to_course_peer]")


def _dialog_title(html: str) -> str:
    (title,) = lxml.html.fromstring(html).cssselect("h2")
    return str(title.text_content()).strip()


@pytest.mark.django_db
def test_the_cohort_dialog_title_names_the_registrations_course(
    staff_client: Client,
) -> None:
    registration = CohortCourseRegistrationFactory(
        course__title="Workplace Health and Safety"
    )

    response = staff_client.get(
        f"{_cohort_url(registration.cohort, COHORT_ROW_ACTION)}"
        f"?registration={registration.pk}",
        HTTP_HX_REQUEST="true",
    )

    assert (
        _dialog_title(response.content.decode())
        == "Messaging settings for Workplace Health and Safety"
    )


@pytest.mark.django_db
def test_the_learner_dialog_title_names_the_registrations_course(
    staff_client: Client,
) -> None:
    registration = LearnerCourseRegistrationFactory(
        course__title="Introduction to Bookkeeping"
    )

    response = staff_client.get(
        _course_page_url(registration, PAGE_ACTION),
        HTTP_HX_REQUEST="true",
    )

    assert (
        _dialog_title(response.content.decode())
        == "Messaging settings for Introduction to Bookkeeping"
    )


@pytest.mark.django_db
def test_a_cohort_registration_override_saves_and_shows_on_the_cohorts_history(
    staff_client: Client,
) -> None:
    registration = CohortCourseRegistrationFactory()
    cohort = registration.cohort

    response = _post(
        staff_client,
        _cohort_url(cohort, COHORT_ROW_ACTION),
        {"registration": str(registration.pk), "learner_to_course_peer": "open"},
    )

    assert response.status_code == 200
    assert "closeModal" in response["HX-Trigger"]
    row = CohortCourseRegistrationMessagingConfig.objects.get(registration=registration)
    assert row.learner_to_course_peer == "open"
    entry = AuditLogEntry.unscoped.get(action="messaging_config.changed")
    assert subject_key(cohort) in entry.subjects
    assert entry.organisation == cohort.organisation


@pytest.mark.django_db
def test_inherit_on_a_cohort_registration_stores_inherit(
    staff_client: Client,
) -> None:
    registration = CohortCourseRegistrationFactory()
    CohortCourseRegistrationMessagingConfigFactory(
        registration=registration, learner_to_course_peer="open"
    )

    _post(
        staff_client,
        _cohort_url(registration.cohort, COHORT_ROW_ACTION),
        {"registration": str(registration.pk), "learner_to_course_peer": "inherit"},
    )

    row = CohortCourseRegistrationMessagingConfig.objects.get(registration=registration)
    assert row.learner_to_course_peer == "inherit"


@pytest.mark.django_db
def test_a_registration_of_another_cohort_or_organisation_is_a_404(
    staff_client: Client,
) -> None:
    cohort = CohortFactory()
    other_cohort = CohortFactory(organisation=cohort.organisation)
    elsewhere = CohortCourseRegistrationFactory(
        cohort=CohortFactory(organisation=OrganisationFactory())
    )
    sibling = CohortCourseRegistrationFactory(cohort=other_cohort)

    for registration in (sibling, elsewhere):
        response = _post(
            staff_client,
            _cohort_url(cohort, COHORT_ROW_ACTION),
            {"registration": str(registration.pk), "learner_to_course_peer": "open"},
        )
        assert response.status_code == 404
    assert not CohortCourseRegistrationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_an_inactive_cohorts_registrations_get_no_trigger_and_a_stale_post_is_refused(
    staff_client: Client,
) -> None:
    cohort = CohortFactory(is_active=False)
    registration = CohortCourseRegistrationFactory(cohort=cohort)

    page = staff_client.get(_cohort_url(cohort, "__tabs/courses"))
    response = _post(
        staff_client,
        _cohort_url(cohort, COHORT_ROW_ACTION),
        {"registration": str(registration.pk), "learner_to_course_peer": "open"},
    )

    assert not _registration_triggers(lxml.html.fromstring(page.content.decode()))
    assert response.status_code == 422
    assert not CohortCourseRegistrationMessagingConfig.objects.exists()


@pytest.mark.django_db
def test_the_registration_action_is_absent_when_the_gate_is_off(
    staff_client: Client, settings: SettingsWrapper
) -> None:
    settings.MESSAGING_ENABLED = False
    registration = CohortCourseRegistrationFactory()

    page = staff_client.get(_cohort_url(registration.cohort, "__tabs/courses"))

    assert not _registration_triggers(lxml.html.fromstring(page.content.decode()))


@pytest.mark.django_db
def test_an_organisation_admin_sees_the_action_on_an_individual_runs_page(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    registration = LearnerCourseRegistrationFactory(course__title="Biology")
    client = _holder_client(
        logged_in_client, registration.learner.organisation, "organisation_admin"
    )

    response = client.get(_course_page_url(registration))

    document = lxml.html.fromstring(response.content.decode())
    (trigger,) = _registration_triggers(document)
    assert str(trigger_url(trigger)).endswith(PAGE_ACTION)


@pytest.mark.django_db
def test_a_cohort_runs_page_gets_no_messaging_trigger(
    staff_client: Client,
) -> None:
    learner = LearnerFactory()
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    registration = CohortCourseRegistrationFactory(cohort=cohort)

    response = staff_client.get(course_page_url(registration, learner))

    assert response.status_code == 200
    assert not _registration_triggers(lxml.html.fromstring(response.content.decode()))


@pytest.mark.django_db
def test_a_cohort_admin_is_denied_the_learner_registration_action(
    mock_site_context: Site, logged_in_client: Callable[..., Client]
) -> None:
    learner = LearnerFactory()
    registration = LearnerCourseRegistrationFactory(learner=learner)
    cohort = CohortFactory(organisation=learner.organisation)
    CohortMembershipFactory(cohort=cohort, learner=learner)
    client = _holder_client(logged_in_client, cohort, "cohort_admin")

    response = client.get(
        _course_page_url(registration, PAGE_ACTION), HTTP_HX_REQUEST="true"
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_a_learner_registration_override_saves_and_shows_on_the_learners_history(
    staff_client: Client,
) -> None:
    registration = LearnerCourseRegistrationFactory()
    learner = registration.learner

    response = _post(
        staff_client,
        _course_page_url(registration, PAGE_ACTION),
        {"learner_to_course_peer": "closed"},
    )

    assert response.status_code == 200
    row = LearnerCourseRegistrationMessagingConfig.objects.get(
        registration=registration
    )
    assert row.learner_to_course_peer == "closed"
    entry = AuditLogEntry.unscoped.get(action="messaging_config.changed")
    assert subject_key(learner) in entry.subjects
    assert entry.organisation == learner.organisation


@pytest.mark.django_db
def test_a_posted_registration_of_another_learner_is_ignored(
    staff_client: Client,
) -> None:
    registration = LearnerCourseRegistrationFactory()
    other = LearnerCourseRegistrationFactory()

    _post(
        staff_client,
        _course_page_url(registration, PAGE_ACTION),
        {"registration": str(other.pk), "learner_to_course_peer": "open"},
    )

    (row,) = LearnerCourseRegistrationMessagingConfig.objects.all()
    assert row.registration_id == registration.pk


@pytest.mark.django_db
def test_an_inactive_learners_registration_post_is_refused_and_writes_nothing(
    staff_client: Client,
) -> None:
    learner = LearnerFactory(is_active=False)
    registration = LearnerCourseRegistrationFactory(learner=learner)

    response = _post(
        staff_client,
        _course_page_url(registration, PAGE_ACTION),
        {"learner_to_course_peer": "open"},
    )

    assert response.status_code == 422
    assert not LearnerCourseRegistrationMessagingConfig.objects.exists()


def _server_open_dialog(response: HttpResponse) -> lxml.html.HtmlElement:
    document = lxml.html.fromstring(response.content.decode())
    (dialog,) = document.cssselect("#app-modal[open][data-server-open]")
    return dialog


@pytest.mark.django_db
def test_the_registration_dialog_opens_closes_and_saves_with_javascript_off(
    staff_client: Client,
) -> None:
    registration = CohortCourseRegistrationFactory()
    cohort = registration.cohort
    page = _cohort_url(cohort, "__tabs/courses")
    url = _cohort_url(cohort, COHORT_ROW_ACTION)

    opened = staff_client.get(f"{url}?registration={registration.pk}&next={page}")
    saved = staff_client.post(
        url,
        {
            "registration": str(registration.pk),
            "learner_to_course_peer": "open",
            "next": page,
        },
    )

    dialog = _server_open_dialog(opened)
    (form,) = dialog.cssselect("form[method='post'][action]")
    assert form.cssselect("input[name='csrfmiddlewaretoken']")
    assert [i.get("value") for i in form.cssselect("input[name='next']")] == [page]
    assert {a.get("href") for a in dialog.cssselect("a[href]")} == {page}
    assert len(dialog.cssselect("a[href]")) == 2
    assert saved.status_code == 303
    assert saved["Location"] == page
    row = CohortCourseRegistrationMessagingConfig.objects.get(registration=registration)
    assert row.learner_to_course_peer == "open"
