from __future__ import annotations

from django.contrib import admin
from django.contrib.sites.models import Site
from django.forms import ModelForm
from django.http import HttpRequest

from freedom_ls.audit_log.writer import acting_user
from freedom_ls.messaging_policy.editing import record_messaging_change
from freedom_ls.messaging_policy.forms import SiteMessagingConfigForm
from freedom_ls.messaging_policy.models import (
    FLAG_NAMES,
    MessagingFlag,
    SiteMessagingConfig,
)
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin
from freedom_ls.site_aware_models.models import get_cached_site


@admin.register(SiteMessagingConfig)
class SiteMessagingConfigAdmin(SiteAwareModelAdmin):
    audit_value_fields = (
        "learner_to_educator",
        "learner_to_cohort_peer",
        "learner_to_course_peer",
    )
    form = SiteMessagingConfigForm
    list_display = ["__str__", *FLAG_NAMES]
    list_select_related = ["site"]
    list_filter = list(FLAG_NAMES)

    def audit_changed_fields(
        self, obj: SiteMessagingConfig, changed: list[str]
    ) -> list[str]:
        """The flags have their own `messaging_config.changed` entry, so only
        the other fields reach `record.created` and `record.changed`."""
        return [name for name in changed if name not in FLAG_NAMES]

    def save_model(
        self,
        request: HttpRequest,
        obj: SiteMessagingConfig,
        form: ModelForm,
        change: bool,
    ) -> None:
        flag_changes = {
            flag: (
                str(form.initial.get(flag, MessagingFlag.INHERIT)),
                str(form.cleaned_data[flag]),
            )
            for flag in FLAG_NAMES
            if flag in form.changed_data
        }
        super().save_model(request, obj, form, change)
        if flag_changes:
            record_messaging_change(obj, obj.site, acting_user(request), flag_changes)

    def get_form(
        self,
        request: HttpRequest,
        obj: SiteMessagingConfig | None = None,
        change: bool = False,
        **kwargs: object,
    ) -> type[ModelForm]:
        """Bind the request's site to a subclass of the form, so the role choices
        belong to this site and nothing shared is mutated."""
        site = get_cached_site(request)
        bound = type(
            "BoundSiteMessagingConfigForm",
            (SiteMessagingConfigForm,),
            {"site": site if isinstance(site, Site) else None},
        )
        form_class: type[ModelForm] = super().get_form(
            request, obj, change=change, form=bound, **kwargs
        )
        return form_class
