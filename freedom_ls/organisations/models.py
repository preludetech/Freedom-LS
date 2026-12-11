"""The Organisation model — the tenancy layer that sits below a Site."""

from __future__ import annotations

import unicodedata
from pathlib import Path

from django.core.files.storage import Storage
from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.base.initials import two_or_one
from freedom_ls.base.storage import storage_for_alias
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

from .config import config
from .validators import validate_organisation_logo, validate_organisation_logo_extension


def _logo_upload_path(instance: Organisation, filename: str, variant: str) -> str:
    """Storage path from the pk, a variant suffix and the extension only.

    The uploaded filename is never interpolated — that is what prevents path
    traversal, overwrite collisions and leaking the uploader's local paths.
    SiteAwareModel.id defaults at instantiation, so the pk always exists here.

    The variant suffix is what keeps the logo fields off each other's
    paths: without it both would resolve to `organisations/<pk>.png` and the
    second upload would overwrite the first.
    """
    ext = Path(filename).suffix.lower()
    return f"organisations/{instance.pk}{variant}{ext}"


def organisation_logo_upload_to(instance: Organisation, filename: str) -> str:
    """Storage path for the light-background logo."""
    return _logo_upload_path(instance, filename, "")


def organisation_logo_on_dark_upload_to(instance: Organisation, filename: str) -> str:
    """Storage path for the dark-background logo."""
    return _logo_upload_path(instance, filename, "-on-dark")


def organisation_profile_logo_upload_to(instance: Organisation, filename: str) -> str:
    """Storage path for the profile logo drawn in the organisation mark."""
    return _logo_upload_path(instance, filename, "-profile")


#: The logo fields, in one place: save() sweeps every one of them, and they all
#: land in the same public bucket, so a field added here without the sweep
#: following would abandon its superseded objects there.
LOGO_FIELD_NAMES = ("logo", "logo_on_dark", "profile_logo")


def get_organisation_logo_storage() -> Storage:
    """The alias named by ORGANISATION_LOGO_STORAGE_ALIAS."""
    return storage_for_alias(
        config.ORGANISATION_LOGO_STORAGE_ALIAS, "ORGANISATION_LOGO_STORAGE_ALIAS"
    )


class Organisation(SiteAwareModel, TimestampedModel):
    name = models.CharField(_("name"), max_length=150)
    # Unicode so a wholly non-Latin name keeps its own script in the URL
    # rather than reducing to nothing. Derived on save, never typed.
    slug = models.SlugField(max_length=150, allow_unicode=True)
    # Two variants rather than one file scaled to fit every surface: a mark
    # drawn for paper disappears against a panel painted in the deployment's
    # primary colour, and the reverse. Which one a surface reaches for is the
    # surface's decision, made from the background it paints itself.
    logo = models.ImageField(
        _("logo (for light backgrounds)"),
        upload_to=organisation_logo_upload_to,
        storage=get_organisation_logo_storage,
        blank=True,
        validators=[validate_organisation_logo_extension, validate_organisation_logo],
        help_text=_(
            "The full-colour mark, for white and near-white surfaces. Used on "
            "the report cover and anywhere the organisation appears on screen."
        ),
    )
    logo_on_dark = models.ImageField(
        _("logo (for dark backgrounds)"),
        upload_to=organisation_logo_on_dark_upload_to,
        storage=get_organisation_logo_storage,
        blank=True,
        validators=[validate_organisation_logo_extension, validate_organisation_logo],
        help_text=_(
            "The reversed mark, for surfaces painted in a strong colour. "
            "Optional — a surface with no dark variant to reach for falls back "
            "to the organisation's name."
        ),
    )
    profile_logo = models.ImageField(
        _("profile logo"),
        upload_to=organisation_profile_logo_upload_to,
        storage=get_organisation_logo_storage,
        blank=True,
        validators=[validate_organisation_logo_extension, validate_organisation_logo],
        help_text=_(
            "Shown in a circle beside the organisation's name on course cards and "
            "the course page. A square image of at least 128 by 128 pixels works "
            "best; other shapes are scaled down to fit inside it. Without one, the "
            "light-background logo is shown instead."
        ),
    )
    bio = models.CharField(
        _("bio"),
        max_length=500,
        blank=True,
        help_text=_(
            "A short plain-text description shown on the course page, up to 500 characters."
        ),
    )
    #: Marks the one Organisation a Site falls back to when nothing narrower is
    #: in scope. Set only by the post_save receiver on Site — never exposed in
    #: the admin, so the flag cannot be moved to a different Organisation.
    is_default = models.BooleanField(default=False)

    class Meta:
        permissions = [
            (
                "change_organisation_settings",
                "Can change the organisation's settings",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"], name="unique_organisation_slug_per_site"
            ),
            models.UniqueConstraint(
                fields=["site", "name"], name="unique_organisation_name_per_site"
            ),
            # Partial, so the many non-default Organisations on a Site do not
            # collide with each other. This is what lets the receiver key its
            # get_or_create on (site, is_default) and get exactly one row.
            models.UniqueConstraint(
                fields=["site"],
                condition=models.Q(is_default=True),
                name="one_default_organisation_per_site",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: object, **kwargs: object) -> None:
        """Save, then remove the logo objects this save superseded.

        Overwriting only replaces an object at the same key, and the key carries
        the uploaded file's extension. Four extensions are allowed, so replacing a
        PNG logo with a JPEG writes a second object and abandons the first — in a
        bucket whose whole purpose is anonymous read, which would leave the old
        logo publicly fetchable indefinitely. Deleting is the fix rather than
        normalising the extension away, because the key's extension is what gives
        the object its Content-Type.

        Every logo field goes to that same public bucket, so each needs the sweep.
        """
        superseded = self._stored_logo_names()
        super().save(*args, **kwargs)
        for field_name, previous in superseded.items():
            current = getattr(self, field_name)
            if previous and previous != current.name:
                current.storage.delete(previous)

    def _stored_logo_names(self) -> dict[str, str]:
        """The logo names the database currently holds, empty for an unsaved row.

        Read through the base manager, because `objects` filters to the current
        request's Site and this has to see the row whatever Site it belongs to.
        Read from the database rather than tracked on the instance, because
        `logo.save()` mutates and saves an instance that was never loaded.
        """
        if self._state.adding:
            return {}
        stored = (
            Organisation._base_manager.filter(pk=self.pk)
            .values_list(*LOGO_FIELD_NAMES)
            .first()
        )
        if stored is None:
            return {}
        return {
            field_name: name or ""
            for field_name, name in zip(LOGO_FIELD_NAMES, stored, strict=True)
        }

    @property
    def initials(self) -> str | None:
        """Two-letter (or single-grapheme) monogram derived from the name.

        Mirrors User.initials (base.initials.two_or_one), but there is no
        email to fall back to here: a name with no alphabetic characters at
        all yields None, so the template can fall back to a generic icon.
        """
        name = unicodedata.normalize("NFC", self.name).strip()
        if not any(ch.isalpha() for ch in name):
            return None
        tokens = name.split()
        if len(tokens) >= 2:
            return two_or_one(tokens[0][0], tokens[1][0])
        return two_or_one(name[0], name[1] if len(name) > 1 else "")
