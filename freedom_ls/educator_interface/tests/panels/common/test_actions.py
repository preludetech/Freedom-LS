"""The behaviour every educator action shares: the reason field, the
picker 422s, the single-row dialogs, refusals and rollback."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import lxml.html
import pytest
from panel_framework.actions import REFRESH_SUBMIT_NAME
from pytest_django.asserts import assertTemplateUsed

from django.contrib.sites.models import Site
from django.db import transaction
from django.test import Client

from freedom_ls.accounts.config import config
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.educator_interface.panels.learner.actions import (
    ACCOUNT_ALREADY_SET_UP_MESSAGE,
    LEARNER_ALREADY_CHANGED_MESSAGE,
    SETUP_EMAIL_SENT_RECENTLY_MESSAGE,
)
from freedom_ls.educator_interface.tests.helpers import (
    _add_to_cohort_url,
    _bulk_learner,
    _cohort,
    _cohort_url,
    _edit_name_url,
    _interface_url,
    _learner_reregister_url,
    _learner_state_url,
    _learner_unregister_url,
    _membership,
    _move_url_from_cohort,
    _move_url_from_learner,
    _named_learner,
    _pending_learner,
    _post,
    _registered_cohort,
    _remove_url_from_cohort,
    _remove_url_from_learner,
    _resend_url,
    _RolledBackError,
    _staff_member_holding,
    _state_url,
    _unregister_post_url,
    _unregister_url,
    assert_refusal_dialog,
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
    StaffMember,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

if TYPE_CHECKING:
    from django.test.client import _MonkeyPatchedWSGIResponse


def _rename_cohort_request(organisation: Organisation) -> tuple[str, dict[str, str]]:
    cohort = cast(Cohort, CohortFactory(organisation=organisation, name="Before"))
    return _cohort_url(organisation, cohort, "/__actions/edit"), {"name": "After"}


def _rename_learner_request(organisation: Organisation) -> tuple[str, dict[str, str]]:
    return _edit_name_url(organisation, _named_learner(organisation)), {
        "first_name": "Grace",
        "last_name": "Hopper",
    }


def _deactivate_cohort_request(
    organisation: Organisation,
) -> tuple[str, dict[str, str]]:
    cohort = CohortFactory(organisation=organisation)
    return _cohort_url(organisation, cohort, "/__actions/deactivate"), {}


def _resend_request(organisation: Organisation) -> tuple[str, dict[str, str]]:
    return _resend_url(organisation, _pending_learner(organisation)), {}


def _create_cohort_request(organisation: Organisation) -> tuple[str, dict[str, str]]:
    return _interface_url(organisation.slug, "cohorts/__actions/create_cohort"), {
        "name": "Fresh"
    }


@pytest.mark.django_db
@pytest.mark.usefixtures("_clear_resend_guard")
@pytest.mark.parametrize(
    "build_request",
    [
        _create_cohort_request,
        _rename_cohort_request,
        _rename_learner_request,
        _deactivate_cohort_request,
        _resend_request,
    ],
)
def test_a_failure_after_the_write_leaves_no_entry(
    mock_site_context: Site,
    staff_client: Client,
    build_request: Callable[[Organisation], tuple[str, dict[str, str]]],
) -> None:
    organisation = OrganisationFactory()
    url, data = build_request(organisation)

    def post_then_fail() -> None:
        with transaction.atomic():
            response = _post(staff_client, url, data)
            assert response.status_code in (204, 200)
            assert AuditLogEntry.unscoped.exists()
            raise _RolledBackError

    with pytest.raises(_RolledBackError):
        post_then_fail()

    assert not AuditLogEntry.unscoped.exists()


_DialogRequest = tuple[str, dict[str, str]]


def _reason_deactivate_cohort(organisation: Organisation) -> _DialogRequest:
    cohort = CohortFactory(organisation=organisation)
    return _cohort_url(organisation, cohort, "/__actions/deactivate"), {}


def _reason_deactivate_learner(organisation: Organisation) -> _DialogRequest:
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    return _learner_state_url(organisation, learner, "deactivate"), {}


def _reason_remove_from_cohort(organisation: Organisation) -> _DialogRequest:
    learner, cohort = _membership(organisation)
    return _remove_url_from_learner(organisation, learner), {"cohort": str(cohort.pk)}


def _reason_unregister_cohort(organisation: Organisation) -> _DialogRequest:
    cohort, registration = _registered_cohort(organisation)
    return _unregister_post_url(organisation, cohort), {
        "registration": str(registration.pk)
    }


def _reason_unregister_learner(organisation: Organisation) -> _DialogRequest:
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    registration = LearnerCourseRegistrationFactory(learner=learner, is_active=True)
    return _learner_unregister_url(organisation, learner), {
        "registration": str(registration.pk)
    }


def _reason_suspend_member(organisation: Organisation) -> _DialogRequest:
    user = _staff_member_holding("cohort_viewer", _cohort(organisation))
    return _state_url(organisation, "deactivate"), {"user": str(user.pk)}


REASON_DIALOGS = [
    _reason_deactivate_cohort,
    _reason_deactivate_learner,
    _reason_remove_from_cohort,
    _reason_unregister_cohort,
    _reason_unregister_learner,
    _reason_suspend_member,
]


def _reason_post(
    client: Client, request: _DialogRequest, reason: str | None
) -> tuple[_MonkeyPatchedWSGIResponse, list[AuditLogEntry]]:
    """POST the dialog `request` and return the response with the entries it
    wrote, leaving out those that setting the scene wrote."""
    before = set(AuditLogEntry.unscoped.values_list("pk", flat=True))
    url, params = request
    data = params if reason is None else {**params, "reason": reason}
    response = _post(client, url, data)
    written = list(AuditLogEntry.unscoped.exclude(pk__in=before))
    return response, written


@pytest.mark.django_db
@pytest.mark.parametrize("build_url", REASON_DIALOGS)
def test_a_confirm_dialog_renders_the_optional_reason_field(
    mock_site_context: Site,
    staff_client: Client,
    build_url: Callable[[Organisation], _DialogRequest],
) -> None:
    organisation = OrganisationFactory()
    url, params = build_url(organisation)

    response = staff_client.get(url, params, HTTP_HX_REQUEST="true")

    document = lxml.html.fromstring(response.content.decode())
    (field,) = document.cssselect("form input[name='reason']")
    assert field.get("maxlength") == "500"
    assert document.cssselect(f"label[for='{field.get('id')}']")


@pytest.mark.django_db
@pytest.mark.parametrize("build_url", REASON_DIALOGS)
def test_a_reason_posted_with_a_confirm_dialog_reaches_the_entry(
    mock_site_context: Site,
    staff_client: Client,
    build_url: Callable[[Organisation], _DialogRequest],
) -> None:
    organisation = OrganisationFactory()

    response, written = _reason_post(
        staff_client, build_url(organisation), "  Left the programme  "
    )

    assert response.status_code in (200, 204)
    assert [entry.reason for entry in written] == ["Left the programme"]


@pytest.mark.django_db
@pytest.mark.parametrize("build_url", REASON_DIALOGS)
def test_a_confirm_dialog_allows_an_empty_reason(
    mock_site_context: Site,
    staff_client: Client,
    build_url: Callable[[Organisation], _DialogRequest],
) -> None:
    organisation = OrganisationFactory()

    response, written = _reason_post(staff_client, build_url(organisation), None)

    assert response.status_code in (200, 204)
    assert [entry.reason for entry in written] == [""]


@pytest.mark.django_db
@pytest.mark.parametrize("build_url", REASON_DIALOGS)
def test_a_reason_over_500_characters_answers_422_and_changes_nothing(
    mock_site_context: Site,
    staff_client: Client,
    build_url: Callable[[Organisation], _DialogRequest],
) -> None:
    organisation = OrganisationFactory()

    response, written = _reason_post(staff_client, build_url(organisation), "x" * 501)

    assert response.status_code == 422
    document = lxml.html.fromstring(response.content.decode())
    assert document.cssselect("input[name='reason']")
    assert response.context["form"].has_error("reason", code="max_length")
    assert written == []


@pytest.mark.django_db
def test_a_stale_cohort_in_the_add_to_cohort_picker_answers_422_without_the_id(
    mock_site_context: Site,
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    stale = str(uuid.uuid4())

    response = _post(
        staff_client, _add_to_cohort_url(organisation, learner), {"cohort": stale}
    )

    assert response.status_code == 422
    assert response.context["form"].has_error("cohort", code="invalid_choice")
    assert stale not in response.content.decode()


@pytest.mark.django_db
def test_a_stale_destination_in_the_move_picker_answers_422_without_the_id(
    mock_site_context: Site,
    staff_client: Client,
):
    organisation = OrganisationFactory()
    learner, source = _membership(organisation)
    CohortFactory(organisation=organisation)
    stale = str(uuid.uuid4())

    response = _post(
        staff_client,
        _move_url_from_learner(organisation, learner),
        {"cohort": str(source.pk), "destination": stale},
    )

    assert response.status_code == 422
    assert response.context["form"].has_error("destination", code="invalid_choice")
    assert stale not in response.content.decode()


def _single_row_dialog_url(name: str, organisation: Organisation) -> str:
    """The URL of the confirmation dialog `name`, over records made for it."""
    learner = cast(Learner, LearnerFactory(organisation=organisation))
    cohort = cast(Cohort, CohortFactory(organisation=organisation))
    CohortMembershipFactory(cohort=cohort, learner=learner)
    if name == "deactivate_cohort":
        return _cohort_url(organisation, cohort, "/__actions/deactivate")
    if name == "reactivate_cohort":
        return _cohort_url(organisation, cohort, "/__actions/reactivate")
    if name == "delete_cohort":
        empty = cast(Cohort, CohortFactory(organisation=organisation))
        return _cohort_url(
            organisation, empty, "/__tabs/settings/__panels/status/__actions/delete"
        )
    if name == "deactivate_learner":
        return _learner_state_url(organisation, learner, "deactivate")
    if name == "reactivate_learner":
        return _learner_state_url(organisation, learner, "reactivate")
    if name == "resend_setup_email":
        return _resend_url(organisation, _pending_learner(organisation))
    if name == "remove_from_cohort":
        return _remove_url_from_cohort(organisation, cohort, learner)
    if name == "move":
        destination = CohortFactory(organisation=organisation)
        return (
            _move_url_from_cohort(organisation, cohort, learner)
            + f"&destination={destination.pk}"
        )
    if name == "deactivate_registration":
        LearnerCourseRegistrationFactory(learner=learner, is_active=True)
        return _learner_unregister_url(organisation, learner) + (
            f"?registration={learner.learnercourseregistration_set.get().pk}"
        )
    if name == "reactivate_registration":
        registration = LearnerCourseRegistrationFactory(
            learner=learner, is_active=False
        )
        return (
            _learner_reregister_url(organisation, learner)
            + f"?registration={registration.pk}"
        )
    if name == "deactivate_cohort_registration":
        registration = CohortCourseRegistrationFactory(cohort=cohort)
        return _unregister_url(organisation, cohort, registration)
    member = _staff_member_holding("cohort_viewer", cohort)
    if name == "deactivate_member":
        return f"{_state_url(organisation, 'deactivate')}?user={member.pk}"
    StaffMember.objects.filter(user=member).update(is_active=False)
    return f"{_state_url(organisation, 'reactivate')}?user={member.pk}"


_SINGLE_ROW_DIALOG_VARIANTS: dict[str, str] = {
    "deactivate_cohort": "primary",
    "reactivate_cohort": "primary",
    "delete_cohort": "error",
    "deactivate_learner": "primary",
    "reactivate_learner": "primary",
    "resend_setup_email": "primary",
    "remove_from_cohort": "error",
    "move": "primary",
    "deactivate_registration": "primary",
    "reactivate_registration": "primary",
    "deactivate_cohort_registration": "primary",
    "deactivate_member": "primary",
    "reactivate_member": "primary",
}


def _single_row_dialog_state(
    client: Client, name: str
) -> tuple[int, list[str], int, list[str | None]]:
    """What the dialog `name` answers: its status, what takes focus, how many
    cancel buttons its footer has and the variant of each confirm button."""
    url = _single_row_dialog_url(name, cast(Organisation, OrganisationFactory()))
    response = client.get(url, HTTP_HX_REQUEST="true")
    document = lxml.html.fromstring(response.content.decode())
    cancels = document.cssselect("[data-modal-footer] button[type='button']")
    focused = [
        "cancel" if element in cancels else element.tag
        for element in document.cssselect("[autofocus]")
    ]
    confirms = document.cssselect(
        f"button[type=submit]:not([name='{REFRESH_SUBMIT_NAME}'])"
    )
    return (
        response.status_code,
        focused,
        len(cancels),
        [confirm.get("data-variant") for confirm in confirms],
    )


def _expected_dialog_state(name: str) -> tuple[int, list[str], int, list[str]]:
    # The move dialog opens on its destination picker, every other one on Cancel.
    focused = "select" if name == "move" else "cancel"
    return (200, [focused], 1, [_SINGLE_ROW_DIALOG_VARIANTS[name]])


@pytest.mark.django_db
def test_single_row_dialog_focus_and_confirm_button_weight(
    mock_site_context: Site, staff_client: Client
):
    wrong = {
        name: state
        for name in _SINGLE_ROW_DIALOG_VARIANTS
        if (state := _single_row_dialog_state(staff_client, name))
        != _expected_dialog_state(name)
    }

    assert wrong == {}


@pytest.mark.django_db
def test_a_row_action_on_a_learner_from_another_organisation_answers_the_dialog(
    mock_site_context: Site,
    staff_client: Client,
):
    organisation = OrganisationFactory()
    elsewhere = _bulk_learner(organisation=OrganisationFactory())

    response = staff_client.get(
        _learner_state_url(organisation, elsewhere, "deactivate"),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assertTemplateUsed(response, "panel_framework/partials/action_unavailable.html")


@pytest.mark.django_db
def test_a_row_action_on_an_unknown_learner_answers_the_dialog(
    mock_site_context: Site, staff_client: Client
):
    organisation = OrganisationFactory()

    response = staff_client.get(
        _interface_url(
            organisation.slug, f"learners/{uuid.uuid4()}/__actions/deactivate"
        ),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assertTemplateUsed(response, "panel_framework/partials/action_unavailable.html")


@pytest.mark.django_db
def test_a_bulk_action_that_does_not_exist_answers_the_dialog(
    mock_site_context: Site, staff_client: Client
):
    organisation = OrganisationFactory()

    response = staff_client.post(
        _interface_url(organisation.slug, "learners/__actions/no_such_action"),
        {"keys": [str(uuid.uuid4())]},
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 404
    assertTemplateUsed(response, "panel_framework/partials/action_unavailable.html")


@pytest.mark.django_db
def test_an_already_changed_learner_refusal_is_a_message_dialog(
    mock_site_context: Site, staff_client: Client
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation, is_active=True)

    response = _post(
        staff_client, _learner_state_url(organisation, learner, "reactivate")
    )

    assert_refusal_dialog(
        response, LEARNER_ALREADY_CHANGED_MESSAGE.format(action="Reactivate")
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("_clear_resend_guard")
def test_a_recently_sent_setup_email_refusal_is_a_message_dialog(
    mock_site_context: Site, staff_client: Client, django_capture_on_commit_callbacks
):
    organisation = OrganisationFactory()
    learner = _pending_learner(organisation)
    with django_capture_on_commit_callbacks(execute=True):
        _post(staff_client, _resend_url(organisation, learner))

    with django_capture_on_commit_callbacks(execute=True):
        response = _post(staff_client, _resend_url(organisation, learner))

    minutes = config.SETUP_EMAIL_RESEND_SECONDS // 60
    assert_refusal_dialog(
        response,
        SETUP_EMAIL_SENT_RECENTLY_MESSAGE.format(
            name=learner.user.display_name, minutes=minutes
        ),
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("_clear_resend_guard")
def test_an_already_set_up_account_refusal_is_a_message_dialog(
    mock_site_context: Site, staff_client: Client, django_capture_on_commit_callbacks
):
    organisation = OrganisationFactory()
    learner = LearnerFactory(organisation=organisation)

    with django_capture_on_commit_callbacks(execute=True):
        response = _post(staff_client, _resend_url(organisation, learner))

    assert_refusal_dialog(
        response,
        ACCOUNT_ALREADY_SET_UP_MESSAGE.format(name=learner.user.display_name),
    )
