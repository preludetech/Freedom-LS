"""Tests for the Organisation model: constraints and the initials property."""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image
from pytest_django import DjangoCaptureOnCommitCallbacks

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.forms import modelform_factory

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import (
    Organisation,
    organisation_logo_on_dark_upload_to,
    organisation_logo_upload_to,
    organisation_profile_logo_upload_to,
)
from freedom_ls.role_based_permissions.utils import assign_object_role
from freedom_ls.tests.factories import SiteFactory


def _jpeg_upload(name: str) -> SimpleUploadedFile:
    """A real JPEG, since the logo validators decode the bytes rather than trust
    the extension."""
    buffer = io.BytesIO()
    Image.new("RGB", (200, 100)).save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


class TestInitials:
    def test_two_token_name_uses_first_letter_of_each_token(self) -> None:
        assert Organisation(name="RPAS Training").initials == "RT"

    def test_single_token_name_uses_first_two_letters(self) -> None:
        assert Organisation(name="Northside").initials == "NO"

    def test_single_character_name_returns_that_character(self) -> None:
        assert Organisation(name="X").initials == "X"

    def test_non_alphabetic_name_returns_none(self) -> None:
        assert Organisation(name="12345").initials is None

    def test_non_latin_single_token_name_returns_single_grapheme(self) -> None:
        assert Organisation(name="北京").initials == "北"

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("(Acme) Ltd", "AL"),
            ("1st Choice", "SC"),
            ("- Acme", "AC"),
            ("(Northside)", "NO"),
        ],
    )
    def test_punctuation_and_digits_are_skipped(self, name: str, expected: str) -> None:
        assert Organisation(name=name).initials == expected


class TestLogoUploadPath:
    """The stored path is built from the pk, a fresh uuid and the extension
    only. Interpolating the uploaded filename would allow path traversal, and
    a key reused across uploads would keep serving a cached old logo."""

    @pytest.mark.parametrize(
        ("upload_to", "variant"),
        [
            (organisation_logo_upload_to, ""),
            (organisation_logo_on_dark_upload_to, "-on-dark"),
            (organisation_profile_logo_upload_to, "-profile"),
        ],
    )
    @pytest.mark.parametrize("filename", ["whatever.PNG", "../../../etc/passwd.png"])
    def test_path_is_the_pk_a_uuid_the_variant_and_extension(
        self, upload_to: Callable[[Organisation, str], str], variant: str, filename: str
    ) -> None:
        organisation = Organisation(name="Acme")

        path = upload_to(organisation, filename)

        assert re.fullmatch(
            rf"organisations/{organisation.pk}-[0-9a-f]{{32}}{variant}\.png", path
        )

    def test_each_upload_gets_a_new_path(self) -> None:
        organisation = Organisation(name="Acme")

        assert organisation_logo_upload_to(
            organisation, "logo.png"
        ) != organisation_logo_upload_to(organisation, "logo.png")

    def test_the_three_variants_never_share_a_path(self) -> None:
        organisation = Organisation(name="Acme")

        paths = {
            organisation_logo_upload_to(organisation, "logo.png"),
            organisation_logo_on_dark_upload_to(organisation, "logo.png"),
            organisation_profile_logo_upload_to(organisation, "logo.png"),
        }

        assert len(paths) == 3


@pytest.mark.django_db
class TestLogoReplacement:
    """A re-uploaded logo is stored at a new key, so its URL changes and no
    cache keeps serving the old one, and the superseded object is deleted."""

    def test_replacing_a_logo_stores_the_new_one_at_a_new_url_and_deletes_the_old(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)
        first_url = organisation.logo.url

        with django_capture_on_commit_callbacks(execute=True):
            organisation.logo.save("second.png", ContentFile(b"second-logo"), save=True)

        assert organisation.logo.url != first_url
        assert Path(organisation.logo.path).read_bytes() == b"second-logo"
        directory = Path(organisation.logo.path).parent
        assert [path.name for path in directory.iterdir()] == [
            Path(organisation.logo.name).name
        ]

    def test_replacing_a_logo_with_another_extension_leaves_one_file_of_that_extension(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        """This bucket is anonymously readable, so a superseded logo left
        behind would stay publicly fetchable for good."""
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)

        with django_capture_on_commit_callbacks(execute=True):
            organisation.logo.save("second.jpg", ContentFile(b"second-logo"), save=True)

        assert organisation.logo.name.endswith(".jpg")
        directory = Path(organisation.logo.path).parent
        assert [path.name for path in directory.iterdir()] == [
            Path(organisation.logo.name).name
        ]

    def test_clearing_a_logo_removes_the_object(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)
        directory = Path(organisation.logo.path).parent

        with django_capture_on_commit_callbacks(execute=True):
            organisation.logo = ""
            organisation.save()

        assert list(directory.iterdir()) == []

    def test_saving_without_touching_the_logo_keeps_it(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)

        with django_capture_on_commit_callbacks(execute=True):
            organisation.name = "Renamed"
            organisation.save()

        assert Path(organisation.logo.path).read_bytes() == b"first-logo"

    def test_an_admin_form_upload_replaces_its_logo_cleanly(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        """The path an admin actually takes. A form assigns the upload and lets
        FileField.pre_save write it during save(), so the new key only exists
        partway through — later than logo.save() sets it, and the previous name
        has to still be readable at that point."""
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)
        directory = Path(organisation.logo.path).parent
        form_class = modelform_factory(Organisation, fields=["name", "slug", "logo"])

        form = form_class(
            data={"name": organisation.name, "slug": organisation.slug},
            files={"logo": _jpeg_upload("second.jpg")},
            instance=Organisation.objects.get(pk=organisation.pk),
        )
        assert form.is_valid(), form.errors
        with django_capture_on_commit_callbacks(execute=True):
            saved = form.save()

        assert [path.name for path in directory.iterdir()] == [
            Path(saved.logo.name).name
        ]

    def test_a_reloaded_instance_replaces_its_logo_cleanly(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)

        reloaded = Organisation.objects.get(pk=organisation.pk)
        with django_capture_on_commit_callbacks(execute=True):
            reloaded.logo.save("second.webp", ContentFile(b"second-logo"), save=True)

        directory = Path(reloaded.logo.path).parent
        assert [path.name for path in directory.iterdir()] == [
            Path(reloaded.logo.name).name
        ]

    def test_replacing_the_dark_variant_leaves_no_superseded_object(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        """The dark variant shares the anonymously-readable bucket, so it needs
        the same sweep — an abandoned object there stays fetchable for good."""
        organisation = OrganisationFactory()
        organisation.logo_on_dark.save(
            "first.png", ContentFile(b"first-logo"), save=True
        )

        with django_capture_on_commit_callbacks(execute=True):
            organisation.logo_on_dark.save(
                "second.jpg", ContentFile(b"second-logo"), save=True
            )

        directory = Path(organisation.logo_on_dark.path).parent
        assert [path.name for path in directory.iterdir()] == [
            Path(organisation.logo_on_dark.name).name
        ]

    def test_replacing_one_variant_leaves_the_other_alone(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        """The sweep is per field. Deleting by pk prefix would take both."""
        organisation = OrganisationFactory()
        organisation.logo.save("light.png", ContentFile(b"light-logo"), save=True)
        organisation.logo_on_dark.save("dark.png", ContentFile(b"dark-logo"), save=True)

        with django_capture_on_commit_callbacks(execute=True):
            organisation.logo.save("light.jpg", ContentFile(b"new-light"), save=True)

        assert Path(organisation.logo_on_dark.path).read_bytes() == b"dark-logo"

    def test_replacing_the_profile_logo_with_another_extension_leaves_one_object(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.profile_logo.save(
            "first.png", ContentFile(b"first-logo"), save=True
        )

        with django_capture_on_commit_callbacks(execute=True):
            organisation.profile_logo.save(
                "second.jpg", ContentFile(b"second-logo"), save=True
            )

        directory = Path(organisation.profile_logo.path).parent
        assert [path.name for path in directory.iterdir()] == [
            Path(organisation.profile_logo.name).name
        ]

    def test_replacing_the_profile_logo_leaves_the_other_logos_alone(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("light.png", ContentFile(b"light-logo"), save=True)
        organisation.logo_on_dark.save("dark.png", ContentFile(b"dark-logo"), save=True)
        organisation.profile_logo.save(
            "first.png", ContentFile(b"first-profile"), save=True
        )

        with django_capture_on_commit_callbacks(execute=True):
            organisation.profile_logo.save(
                "second.jpg", ContentFile(b"second-profile"), save=True
            )

        assert Path(organisation.logo.path).read_bytes() == b"light-logo"
        assert Path(organisation.logo_on_dark.path).read_bytes() == b"dark-logo"

    def test_clearing_the_profile_logo_removes_only_its_object(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("light.png", ContentFile(b"light-logo"), save=True)
        organisation.profile_logo.save(
            "first.png", ContentFile(b"first-profile"), save=True
        )
        directory = Path(organisation.profile_logo.path).parent

        with django_capture_on_commit_callbacks(execute=True):
            organisation.profile_logo = None
            organisation.save()

        assert [path.name for path in directory.iterdir()] == [
            Path(organisation.logo.name).name
        ]

    def test_a_rolled_back_replacement_keeps_the_old_object(
        self,
        mock_site_context: object,
        django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    ) -> None:
        organisation = OrganisationFactory()
        organisation.logo.save("first.png", ContentFile(b"first-logo"), save=True)
        old_path = Path(organisation.logo.path)
        old_name = organisation.logo.name

        def replace_then_fail() -> None:
            with transaction.atomic():
                organisation.logo.save("second.jpg", ContentFile(b"second"), save=True)
                raise RuntimeError

        with (
            django_capture_on_commit_callbacks(execute=True),
            pytest.raises(RuntimeError),
        ):
            replace_then_fail()

        stored = Organisation.objects.get(pk=organisation.pk)
        assert stored.logo.name == old_name
        assert old_path.read_bytes() == b"first-logo"


@pytest.mark.django_db
class TestOrganisationConstraints:
    def test_duplicate_slug_on_same_site_raises_integrity_error(
        self, mock_site_context: object
    ):
        """The unique_organisation_slug_per_site constraint rejects a collision."""
        OrganisationFactory(slug="acme")

        with pytest.raises(IntegrityError):
            OrganisationFactory(slug="acme")

    def test_duplicate_name_on_same_site_raises_integrity_error(
        self, mock_site_context: object
    ):
        """The unique_organisation_name_per_site constraint rejects a collision."""
        OrganisationFactory(name="Acme")

        with pytest.raises(IntegrityError):
            OrganisationFactory(name="Acme")

    def test_same_slug_on_different_sites_is_allowed(self, mock_site_context: object):
        """Slug uniqueness is scoped per site, not global."""
        # Setting site by hand is the deliberate exception to the usual rule:
        # a cross-site test needs a second site the ambient context is not on.
        other_site = SiteFactory(name="OtherSite")

        OrganisationFactory(slug="acme")
        OrganisationFactory(site=other_site, slug="acme")

        assert Organisation._base_manager.filter(slug="acme").count() == 2


@pytest.mark.django_db
class TestOrganisationAdminRole:
    def test_role_holder_may_view_the_organisation(self, mock_site_context: object):
        """The organisation_admin role grants view_organisation on the object
        it was assigned against, and not on any other organisation."""
        organisation = OrganisationFactory()
        other = OrganisationFactory()
        user = UserFactory()

        assign_object_role(user, organisation, "organisation_admin")

        assert user.has_perm("freedom_ls_organisations.view_organisation", organisation)
        assert not user.has_perm("freedom_ls_organisations.view_organisation", other)
