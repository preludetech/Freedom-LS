"""Forms for the organisations admin."""

from __future__ import annotations

from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin
from freedom_ls.site_aware_models.slugs import get_unique_slug, slug_base_for

from .models import Organisation

INVALID_IMAGE_MESSAGE = "File is not a readable image. Use PNG, JPEG or WebP."


class OrganisationAdminForm(ConstraintValidationFormMixin):
    """Admin form for Organisation.

    ``site`` is un-excluded so ``unique_organisation_name_per_site`` is checked
    while cleaning. ``slug`` is deliberately left out: it is read-only in the
    admin and assigned by ``OrganisationAdmin.save_model``, which already
    de-duplicates it, so validating ``unique_organisation_slug_per_site`` here
    would reject names the admin is able to accommodate.
    """

    constraint_fields = ("site",)

    class Meta:
        model = Organisation
        fields = ["name"]


class OrganisationCreateForm(ConstraintValidationFormMixin):
    """Create an organisation from its name alone.

    ``site`` is un-excluded so a name already taken on this site is a field
    error on ``name`` while cleaning, not an IntegrityError.
    """

    constraint_fields = ("site",)

    class Meta:
        model = Organisation
        fields = ["name"]

    def save(self, commit: bool = True) -> Organisation:
        organisation: Organisation = super().save(commit=False)
        # full_clean has already filled the site from the current request. The
        # slug is derived here, as the admin derives it, because a person
        # never types one.
        organisation.slug = get_unique_slug(
            Organisation, organisation.site, slug_base_for(organisation.name)
        )
        if commit:
            organisation.save()
        return organisation
