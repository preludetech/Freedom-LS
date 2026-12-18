import pytest

from django.contrib.admin.actions import delete_selected
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.tests.admin_hooks_stubs import (
    StubPart,
    StubWidget,
    StubWidgetAdmin,
)
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.urls("freedom_ls.audit_log.tests.admin_hooks_stubs"),
]


@pytest.fixture
def admin_client(mock_site_context) -> Client:
    client = Client()
    client.force_login(UserFactory(superuser=True))
    return client


def _add_url() -> str:
    return reverse("stub_admin:freedom_ls_audit_log_stubwidget_add")


def _entries() -> list[AuditLogEntry]:
    return list(AuditLogEntry.objects.filter(action="record.created"))


def test_adding_a_row_writes_one_record_created_entry(admin_client):
    admin_client.post(
        _add_url(), {**{"name": "Sprocket", "colour": "red"}, **_inline_payload()}
    )

    [entry] = _entries()
    widget = StubWidget.objects.get()
    assert (entry.target_object_id, entry.target_label) == (
        str(widget.pk),
        "Sprocket",
    )


def test_the_entry_names_the_admin_the_model_and_the_fields_set(admin_client):
    admin_client.post(
        _add_url(), {**{"name": "Sprocket", "colour": "red"}, **_inline_payload()}
    )

    [entry] = _entries()
    assert entry.details == {
        "via": "django_admin",
        "model": "stub widget",
        "fields": [
            {"field": "name", "label": "Widget name"},
            {"field": "colour", "label": "Colour"},
        ],
    }


def test_the_entry_names_the_acting_user(admin_client):
    admin_client.post(_add_url(), {**{"name": "Sprocket"}, **_inline_payload()})

    [entry] = _entries()
    assert entry.actor is not None


def test_the_description_ends_in_the_django_admin(admin_client):
    admin_client.post(
        _add_url(), {**{"name": "Sprocket", "colour": "red"}, **_inline_payload()}
    )

    [entry] = _entries()
    assert entry.description == "Widget name; Colour in the Django admin"


def test_djangos_own_log_entry_is_still_written(admin_client):
    admin_client.post(_add_url(), {**{"name": "Sprocket"}, **_inline_payload()})

    assert LogEntry.objects.filter(action_flag=ADDITION).count() == 1


def test_an_invalid_form_writes_nothing(admin_client):
    admin_client.post(_add_url(), {**{"name": ""}, **_inline_payload()})

    assert (_entries(), StubWidget.objects.count()) == ([], 0)


def _change_url(widget: StubWidget) -> str:
    return reverse(
        "stub_admin:freedom_ls_audit_log_stubwidget_change", args=[widget.pk]
    )


def _delete_url(widget: StubWidget) -> str:
    return reverse(
        "stub_admin:freedom_ls_audit_log_stubwidget_delete", args=[widget.pk]
    )


def _entries_for(action: str) -> list[AuditLogEntry]:
    return list(AuditLogEntry.objects.filter(action=action))


def _inline_payload(**extra: object) -> dict[str, object]:
    return {
        "parts-TOTAL_FORMS": "0",
        "parts-INITIAL_FORMS": "0",
        "parts-MIN_NUM_FORMS": "0",
        "parts-MAX_NUM_FORMS": "1000",
        **extra,
    }


@pytest.fixture
def widget(mock_site_context) -> StubWidget:
    created: StubWidget = StubWidget.objects.create(name="Sprocket", colour="red")
    return created


def test_a_change_writes_record_changed_naming_only_the_changed_fields(
    admin_client, widget
):
    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "blue", **_inline_payload()},
    )

    [entry] = _entries_for("record.changed")
    assert entry.details == {
        "via": "django_admin",
        "model": "stub widget",
        "fields": [{"field": "colour", "label": "Colour"}],
        "inlines": [],
    }


def test_a_change_entry_describes_the_field_and_the_admin(admin_client, widget):
    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "blue", **_inline_payload()},
    )

    [entry] = _entries_for("record.changed")
    assert entry.description == "Colour in the Django admin"


def test_a_save_that_changed_nothing_writes_nothing(admin_client, widget):
    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "red", **_inline_payload()},
    )

    assert _entries_for("record.changed") == []


def test_an_added_inline_row_is_named_in_the_entry(admin_client, widget):
    admin_client.post(
        _change_url(widget),
        {
            "name": "Sprocket",
            "colour": "red",
            **_inline_payload(
                **{"parts-TOTAL_FORMS": "1", "parts-0-label": "Cog"},
            ),
        },
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["inlines"] == [
        {"model": "widget part", "change": "added", "label": "Cog"}
    ]
    assert entry.details["fields"] == []


def test_a_deleted_inline_row_is_named_in_the_entry(admin_client, widget):
    part = StubPart.objects.create(widget=widget, label="Cog")

    admin_client.post(
        _change_url(widget),
        {
            "name": "Sprocket",
            "colour": "red",
            **_inline_payload(
                **{
                    "parts-TOTAL_FORMS": "1",
                    "parts-INITIAL_FORMS": "1",
                    "parts-0-id": str(part.pk),
                    "parts-0-widget": str(widget.pk),
                    "parts-0-label": "Cog",
                    "parts-0-DELETE": "on",
                }
            ),
        },
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["inlines"] == [
        {"model": "widget part", "change": "deleted", "label": "Cog"}
    ]


def test_a_changed_inline_row_is_named_in_the_entry(admin_client, widget):
    part = StubPart.objects.create(widget=widget, label="Cog")

    admin_client.post(
        _change_url(widget),
        {
            "name": "Sprocket",
            "colour": "red",
            **_inline_payload(
                **{
                    "parts-TOTAL_FORMS": "1",
                    "parts-INITIAL_FORMS": "1",
                    "parts-0-id": str(part.pk),
                    "parts-0-widget": str(widget.pk),
                    "parts-0-label": "Gear",
                }
            ),
        },
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["inlines"] == [
        {"model": "widget part", "change": "changed", "label": "Gear"}
    ]


def test_a_single_delete_writes_one_record_deleted_entry(admin_client, widget):
    admin_client.post(_delete_url(widget), {"post": "yes"})

    [entry] = _entries_for("record.deleted")
    assert (StubWidget.objects.count(), entry.target_label, entry.details["model"]) == (
        0,
        "Sprocket",
        "stub widget",
    )


def test_a_deleted_entry_describes_the_model_and_the_admin(admin_client, widget):
    admin_client.post(_delete_url(widget), {"post": "yes"})

    [entry] = _entries_for("record.deleted")
    assert entry.description == "stub widget deleted in the Django admin"


def test_a_delete_that_raises_leaves_no_entry(admin_client, widget, monkeypatch):
    def fail(self: object, *args: object, **kwargs: object) -> None:
        raise RuntimeError("delete failed")

    monkeypatch.setattr(StubWidgetAdmin, "delete_model", fail)
    admin_client.raise_request_exception = False

    admin_client.post(_delete_url(widget), {"post": "yes"})

    assert (_entries_for("record.deleted"), StubWidget.objects.count()) == ([], 1)


def test_a_change_stores_old_and_new_for_an_allowlisted_field(admin_client, widget):
    widget.note = "before"
    widget.save()

    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "red", "note": "after", **_inline_payload()},
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["fields"] == [
        {"field": "note", "label": "Note", "old": "before", "new": "after"}
    ]


def test_a_change_stores_only_the_name_for_a_field_off_the_allowlist(
    admin_client, widget
):
    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "blue", **_inline_payload()},
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["fields"] == [{"field": "colour", "label": "Colour"}]


def test_a_create_stores_value_for_an_allowlisted_field(admin_client):
    admin_client.post(
        _add_url(),
        {"name": "Sprocket", "colour": "red", "note": "hi", **_inline_payload()},
    )

    [entry] = _entries()
    assert entry.details["fields"] == [
        {"field": "name", "label": "Widget name"},
        {"field": "colour", "label": "Colour"},
        {"field": "note", "label": "Note", "value": "hi"},
    ]


def test_the_description_of_a_create_names_the_allowed_value(admin_client):
    """An add entry used to read "Note", leaving out what the note was set to."""
    admin_client.post(
        _add_url(),
        {"name": "Sprocket", "colour": "red", "note": "hi", **_inline_payload()},
    )

    [entry] = _entries()
    assert entry.description == (
        "Widget name; Colour; Note set to hi in the Django admin"
    )


def test_a_foreign_key_stores_the_related_objects_text(admin_client, widget):
    other = StubWidget.objects.create(name="Gear")

    admin_client.post(
        _change_url(widget),
        {
            "name": "Sprocket",
            "colour": "red",
            "partner": str(other.pk),
            **_inline_payload(),
        },
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["fields"] == [
        {"field": "partner", "label": "Partner", "old": None, "new": "Gear"}
    ]


def test_a_choice_stores_its_display_label(admin_client, widget):
    admin_client.post(
        _change_url(widget),
        {"name": "Sprocket", "colour": "red", "size": "l", **_inline_payload()},
    )

    [entry] = _entries_for("record.changed")
    assert entry.details["fields"] == [
        {"field": "size", "label": "Size", "old": "", "new": "Large"}
    ]


def _changelist_url() -> str:
    return reverse("stub_admin:freedom_ls_audit_log_stubwidget_changelist")


def _delete_selected(client: Client, *widgets: StubWidget):
    return client.post(
        _changelist_url(),
        {
            "action": "delete_selected",
            "_selected_action": [str(w.pk) for w in widgets],
            "post": "yes",
        },
    )


def _summaries() -> dict[Organisation | None, AuditLogEntry]:
    return {
        entry.organisation: entry
        for entry in AuditLogEntry.objects.filter(action="bulk_action.completed")
    }


def test_deleting_one_selected_row_writes_its_entry_and_a_summary(admin_client, widget):
    _delete_selected(admin_client, widget)

    [entry] = _entries_for("record.deleted")
    [summary] = _summaries().values()
    assert entry.run_id is not None
    assert (entry.run_id, summary.details["counts"]["changed"]) == (summary.run_id, 1)


def test_deleting_selected_rows_writes_one_summary_per_organisation(
    admin_client, mock_site_context
):
    first_organisation = OrganisationFactory()
    second_organisation = OrganisationFactory()
    rows = [
        StubWidget.objects.create(name="A", organisation=first_organisation),
        StubWidget.objects.create(name="B", organisation=first_organisation),
        StubWidget.objects.create(name="C", organisation=second_organisation),
        StubWidget.objects.create(name="D"),
    ]
    first, second = rows[0].organisation, rows[2].organisation

    _delete_selected(admin_client, *rows)

    entries = _entries_for("record.deleted")
    summaries = _summaries()
    assert (
        {entry.run_id for entry in entries},
        {org: s.details["counts"]["changed"] for org, s in summaries.items()},
        {s.details["bulk_action"] for s in summaries.values()},
        {s.run_id for s in summaries.values()},
    ) == (
        {summaries[first].run_id},
        {first: 2, second: 1, None: 1},
        {"record.deleted"},
        {summaries[first].run_id},
    )


def test_the_site_level_summary_targets_the_site(admin_client, widget):
    _delete_selected(admin_client, widget)

    summary = _summaries()[None]
    assert summary.target_label == Site.objects.get_current().name


def test_a_pinned_site_names_the_runs_site_whatever_the_host(
    admin_client, widget, settings, mock_site_context, monkeypatch
):
    settings.FORCE_SITE_NAME = mock_site_context.name
    host_site = Site.objects.create(domain="host.example.com", name="Host")

    # Undone before the site fixture undoes its own patch of the same method:
    # the other order would leave the fixture's mock in place for later tests.
    with monkeypatch.context() as patch:
        patch.setattr(
            "django.contrib.sites.models.SiteManager.get_current",
            lambda self, request=None: host_site,
        )
        _delete_selected(admin_client, widget)

    assert _summaries()[None].site_id == mock_site_context.id


def test_the_confirmation_page_writes_nothing(admin_client, widget):
    admin_client.post(
        _changelist_url(),
        {"action": "delete_selected", "_selected_action": [str(widget.pk)]},
    )

    assert (AuditLogEntry.objects.count(), StubWidget.objects.count()) == (0, 1)


def test_a_bulk_delete_that_raises_leaves_no_entry(admin_client, widget, monkeypatch):
    def fail(self: object, *args: object, **kwargs: object) -> None:
        raise RuntimeError("delete failed")

    monkeypatch.setattr(StubWidgetAdmin, "delete_queryset", fail)
    admin_client.raise_request_exception = False

    _delete_selected(admin_client, widget)

    assert (AuditLogEntry.objects.count(), StubWidget.objects.count()) == (0, 1)


def test_staff_without_delete_permission_get_no_delete_selected_action(
    mock_site_context, widget
):
    client = Client()
    user = UserFactory(staff=True)
    content_type = ContentType.objects.get_for_model(StubWidget)
    for codename in ("view_stubwidget", "change_stubwidget"):
        permission, _ = Permission.objects.get_or_create(
            codename=codename, content_type=content_type
        )
        user.user_permissions.add(permission)
    client.force_login(user)

    response = client.get(_changelist_url())

    model_admin = response.context["cl"].model_admin
    assert "delete_selected" not in model_admin.get_actions(response.wsgi_request)


def test_the_wrapped_delete_selected_keeps_its_description_and_permission(
    admin_client, widget
):
    response = admin_client.get(_changelist_url())

    func, name, description = response.context["cl"].model_admin.get_actions(
        response.wsgi_request
    )["delete_selected"]
    assert (name, str(description), list(func.allowed_permissions)) == (
        "delete_selected",
        "Delete selected %(verbose_name_plural)s",
        ["delete"],
    )
    assert func is not delete_selected


def test_an_admins_own_delete_selected_runs_in_place_of_djangos(
    admin_client, widget, monkeypatch
):
    def delete_selected(self, request, queryset):
        queryset.update(note="archived")

    delete_selected.short_description = "Archive selected"
    monkeypatch.setattr(
        StubWidgetAdmin, "delete_selected", delete_selected, raising=False
    )
    monkeypatch.setattr(StubWidgetAdmin, "actions", ["delete_selected"])

    _delete_selected(admin_client, widget)

    widget.refresh_from_db()
    assert widget.note == "archived"


def _list_editable_payload(*widgets: StubWidget, **colours: str) -> dict[str, str]:
    payload = {
        "form-TOTAL_FORMS": str(len(widgets)),
        "form-INITIAL_FORMS": str(len(widgets)),
        "form-MIN_NUM_FORMS": "0",
        "form-MAX_NUM_FORMS": "1000",
        "_save": "Save",
    }
    for index, w in enumerate(widgets):
        payload[f"form-{index}-id"] = str(w.pk)
        payload[f"form-{index}-colour"] = colours.get(w.name, w.colour)
    return payload


def test_a_list_editable_save_writes_a_change_entry_per_changed_row(
    admin_client, mock_site_context
):
    first = StubWidget.objects.create(name="A", colour="red")
    second = StubWidget.objects.create(name="B", colour="red")
    third = StubWidget.objects.create(name="C", colour="red")

    admin_client.post(
        _changelist_url(),
        _list_editable_payload(first, second, third, A="blue", C="green"),
    )

    entries = _entries_for("record.changed")
    assert (
        {entry.target_label for entry in entries},
        len({entry.run_id for entry in entries}),
        entries[0].details["fields"],
    ) == ({"A", "C"}, 1, [{"field": "colour", "label": "Colour"}])


def test_a_list_editable_save_writes_a_summary_sharing_the_run(
    admin_client, mock_site_context
):
    first = StubWidget.objects.create(name="A", colour="red")
    second = StubWidget.objects.create(name="B", colour="red")

    admin_client.post(
        _changelist_url(), _list_editable_payload(first, second, A="blue", B="blue")
    )

    entries = _entries_for("record.changed")
    [summary] = _summaries().values()
    assert (
        {entry.run_id for entry in entries},
        summary.details["counts"]["changed"],
        summary.details["bulk_action"],
    ) == ({summary.run_id}, 2, "record.changed")


def test_a_list_editable_save_that_changed_nothing_writes_nothing(admin_client, widget):
    admin_client.post(_changelist_url(), _list_editable_payload(widget))

    assert AuditLogEntry.objects.count() == 0
