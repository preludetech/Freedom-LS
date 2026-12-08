"""Tests for OrganisationCreateForm."""

from __future__ import annotations

import pytest

from django.contrib.sites.models import Site

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.forms import OrganisationCreateForm
from freedom_ls.organisations.models import Organisation


@pytest.mark.django_db
class TestOrganisationCreateForm:
    def test_the_slug_is_derived_from_the_name(self, mock_site_context: Site) -> None:
        form = OrganisationCreateForm({"name": "Acme Academy"})

        assert form.is_valid(), form.errors
        organisation = form.save()

        assert organisation.slug == "acme-academy"
        assert Organisation.objects.filter(pk=organisation.pk).exists()

    def test_a_name_that_slugifies_the_same_gets_a_numbered_slug(
        self, mock_site_context: Site
    ) -> None:
        OrganisationFactory(name="Acme Academy", slug="acme-academy")
        form = OrganisationCreateForm({"name": "Acme  Academy!"})

        assert form.is_valid(), form.errors

        assert form.save().slug == "acme-academy-2"

    def test_a_long_name_that_collides_saves_with_a_slug_that_fits(
        self, mock_site_context: Site
    ) -> None:
        name = "a" * 150
        OrganisationFactory(name="taken", slug=name)
        form = OrganisationCreateForm({"name": name})

        assert form.is_valid(), form.errors
        organisation = form.save()

        assert organisation.slug == "a" * 148 + "-2"

    def test_a_name_that_slugifies_longer_than_itself_saves(
        self, mock_site_context: Site
    ) -> None:
        # NFKC turns each ligature into three letters.
        form = OrganisationCreateForm({"name": "\ufb03" * 150})

        assert form.is_valid(), form.errors
        organisation = form.save()

        assert organisation.slug == "ffi" * 50

    def test_a_duplicate_name_is_an_error_on_name(
        self, mock_site_context: Site
    ) -> None:
        OrganisationFactory(name="Acme Academy")
        form = OrganisationCreateForm({"name": "Acme Academy"})

        assert not form.is_valid()

        assert list(form.errors) == ["name"]

    def test_a_duplicate_name_creates_no_second_organisation(
        self, mock_site_context: Site
    ) -> None:
        OrganisationFactory(name="Acme Academy")
        form = OrganisationCreateForm({"name": "Acme Academy"})

        form.is_valid()

        assert Organisation.objects.filter(name="Acme Academy").count() == 1

    def test_the_organisation_is_saved_on_the_current_site(
        self, mock_site_context: Site
    ) -> None:
        form = OrganisationCreateForm({"name": "Acme Academy"})

        assert form.is_valid(), form.errors

        assert form.save().site == mock_site_context

    def test_a_name_in_another_script_keeps_its_script_in_the_slug(
        self, mock_site_context: Site
    ) -> None:
        form = OrganisationCreateForm({"name": "Школа Знаний"})

        assert form.is_valid(), form.errors

        assert form.save().slug == "школа-знаний"
