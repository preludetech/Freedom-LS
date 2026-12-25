from django.contrib import admin

from freedom_ls.public_profiles.models import SitePublicProfileConfig
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin
from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin


class SitePublicProfileConfigAdminForm(ConstraintValidationFormMixin):
    """Checks the one-row-per-site constraint while cleaning, not at the database."""

    class Meta:
        model = SitePublicProfileConfig
        fields = ["enabled", "display_name"]


@admin.register(SitePublicProfileConfig)
class SitePublicProfileConfigAdmin(SiteAwareModelAdmin):
    audit_value_fields = ("enabled", "display_name")
    form = SitePublicProfileConfigAdminForm
    list_display = ["display_name", "enabled"]
    fields = ["enabled", "display_name"]
