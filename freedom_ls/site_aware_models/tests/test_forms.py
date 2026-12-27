"""ConstraintValidationFormMixin: keeping site-scoped constraints checkable.

SiteAwareModelAdmin renders no `site` field, and Django excludes every
unrendered field from the instance validation `_post_clean()` runs.
`UniqueConstraint.validate()` then abandons any constraint mentioning an
excluded field, so a duplicate reaches the database as an IntegrityError 500
rather than a form error. The mixin's whole job is one set subtraction.
"""

from __future__ import annotations

import pytest

from django import forms
from django.core.exceptions import NON_FIELD_ERRORS

from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin
from freedom_ls.site_aware_models.tests.admin_export_stubs import StubNamedRow

pytestmark = pytest.mark.django_db


class _RowFormWithoutSite(ConstraintValidationFormMixin):
    class Meta:
        model = StubNamedRow
        fields = ("category", "name")


class _PlainRowForm(forms.ModelForm):
    class Meta:
        model = StubNamedRow
        fields = ("category", "name")


def _cleaned(form_class, mock_site_context):
    """A bound, cleaned form -- exclusions are only computed during cleaning."""
    form = form_class(data={"category": "science", "name": "Year 10 Science"})
    form.is_valid()
    return form


def test_django_excludes_the_unrendered_site_field_from_validation(
    mock_site_context,
) -> None:
    """The behaviour the mixin exists to correct."""
    form = _cleaned(_PlainRowForm, mock_site_context)

    assert "site" in form._get_validation_exclusions()


def test_the_mixin_un_excludes_only_the_named_constraint_fields(
    mock_site_context,
) -> None:
    """Un-excluding switches on that field's own validation, so it is opt-in."""
    form = _cleaned(_RowFormWithoutSite, mock_site_context)

    exclusions = form._get_validation_exclusions()
    assert "site" not in exclusions
    assert "created_at" in exclusions


class _RowNameOnlyForm(ConstraintValidationFormMixin):
    """Renders one of the constraint's fields; the others come from the view."""

    constraint_fields = ("category", "site")

    class Meta:
        model = StubNamedRow
        fields = ("name",)


def test_a_constraint_error_lands_on_its_only_rendered_field(
    mock_site_context,
) -> None:
    StubNamedRow.objects.create(category="science", name="Year 10 Science")
    form = _RowNameOnlyForm(data={"name": "Year 10 Science"})
    form.instance.category = "science"

    assert form.is_valid() is False
    assert form.has_error("name", code="unique")
    assert form.non_field_errors() == []


def test_a_constraint_error_spanning_rendered_fields_stays_form_level(
    mock_site_context,
) -> None:
    """With two rendered fields there is no single field to blame."""
    StubNamedRow.objects.create(category="science", name="Year 10 Science")
    form = _RowFormWithoutSite(data={"category": "science", "name": "Year 10 Science"})

    assert form.is_valid() is False
    assert form.has_error(NON_FIELD_ERRORS, code="unique_together")
    assert "name" not in form.errors
