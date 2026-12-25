"""The admin page where a site admin or superuser gives, restores and removes the
content maintainer role.

Only that role is listed: site_admin rows never show here, so a change to who
administers the site cannot be made from this page.
"""

from __future__ import annotations

import copy
from typing import cast

from unfold.widgets import UnfoldAdminSelectWidget

from django import forms
from django.contrib import admin
from django.contrib.sites.models import Site
from django.contrib.sites.shortcuts import get_current_site
from django.db.models import Model, QuerySet
from django.db.models.functions import Lower
from django.forms import ModelForm
from django.http import HttpRequest

from freedom_ls.accounts.admin import USER_ERASURE_CASCADE_MODELS
from freedom_ls.accounts.models import User, display_name_expression
from freedom_ls.learner_management.capabilities import can
from freedom_ls.learner_management.role_assignment import (
    assign_role,
    deactivate_role,
    refuse_role_change,
)
from freedom_ls.role_based_permissions.exceptions import (
    RefusalReason,
    RoleChangeRefused,
)
from freedom_ls.role_based_permissions.loader import load_base_config
from freedom_ls.role_based_permissions.models import SiteRoleAssignment
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin

CONTENT_MAINTAINER = "content_maintainer"
ASSIGN_CONTENT_MAINTAINER = (
    "freedom_ls_role_based_permissions.assign_content_maintainer"
)

REFUSAL_MESSAGES: dict[RefusalReason, str] = {
    RefusalReason.SELF: "You can't change your own role.",
    RefusalReason.INACTIVE_USER: (
        "This person's account is turned off, so they can't be given a role."
    ),
    RefusalReason.NOT_PERMITTED: "You may not change this role.",
}


class SiteUserChoiceField(forms.ModelChoiceField):
    """A choice of user, labelled with the name and the email."""

    def label_from_instance(self, obj: Model) -> str:
        user = cast(User, obj)
        return f"{user.display_name} ({user.email})"


class SiteRoleAssignmentForm(forms.ModelForm):
    """Adds a content maintainer (the user is chosen) or turns an existing
    assignment on or off (only `is_active` is posted). The role is never a
    posted field: it is always content maintainer.
    """

    user = SiteUserChoiceField(
        queryset=User.objects.none(), widget=UnfoldAdminSelectWidget
    )

    class Meta:
        model = SiteRoleAssignment
        fields = ["user", "is_active"]

    # Set on a subclass by SiteRoleAssignmentAdmin.get_form, which knows the request.
    grantor: User
    site: Site

    def clean(self) -> dict[str, object]:
        cleaned = super().clean() or {}
        self.instance.role = CONTENT_MAINTAINER
        if self.errors:
            return cleaned
        if not self.instance._state.adding:
            if "is_active" not in self.changed_data:
                return cleaned
            user = self.instance.user
        else:
            user = cleaned["user"]
        try:
            refuse_role_change(
                self.grantor,
                user,
                CONTENT_MAINTAINER,
                self.site,
                assigning=bool(cleaned.get("is_active", True)),
            )
        except RoleChangeRefused as refusal:
            raise forms.ValidationError(
                REFUSAL_MESSAGES[refusal.reason], code=refusal.reason
            ) from refusal
        return cleaned


@admin.register(SiteRoleAssignment)
class SiteRoleAssignmentAdmin(SiteAwareModelAdmin):
    """Writes go through assign_role and deactivate_role, which validate the
    change and write role.assigned or role.deactivated, so the admin's own
    save and generic record.* entry are skipped."""

    form = SiteRoleAssignmentForm
    list_display = ("user", "is_active", "assigned_by", "assigned_at")
    list_select_related = ("user", "assigned_by")

    def get_queryset(self, request: HttpRequest) -> QuerySet[SiteRoleAssignment]:
        queryset: QuerySet[SiteRoleAssignment] = super().get_queryset(request)
        return queryset.filter(role=CONTENT_MAINTAINER)

    def get_fields(
        self, request: HttpRequest, obj: SiteRoleAssignment | None = None
    ) -> list[str]:
        if obj is None:
            return ["user", "role_name"]
        return ["user", "role_name", "is_active"]

    def get_readonly_fields(
        self, request: HttpRequest, obj: SiteRoleAssignment | None = None
    ) -> tuple[str, ...]:
        if obj is None:
            return ("role_name",)
        return ("user", "role_name")

    @admin.display(description="Role")
    def role_name(self, obj: SiteRoleAssignment | None = None) -> str:
        return load_base_config()[CONTENT_MAINTAINER].display_name

    def get_form(
        self,
        request: HttpRequest,
        obj: SiteRoleAssignment | None = None,
        change: bool = False,
        **kwargs: object,
    ) -> type[ModelForm]:
        form_class = super().get_form(request, obj, change=change, **kwargs)
        site = cast(Site, get_current_site(request))
        bound = cast(
            type[SiteRoleAssignmentForm],
            type(
                form_class.__name__,
                (form_class,),
                {"grantor": request.user, "site": site},
            ),
        )
        if obj is not None:
            bound.base_fields.pop("user", None)
        elif "user" in bound.base_fields:
            user_field = copy.copy(bound.base_fields["user"])
            cast(forms.ModelChoiceField, user_field).queryset = User.objects.filter(
                site=site, is_active=True
            ).order_by(Lower(display_name_expression()), Lower("email"))
            bound.base_fields = {**bound.base_fields, "user": user_field}
        return bound

    def _may_assign(self, request: HttpRequest) -> bool:
        # A superuser is answered without a query: the admin-hook coverage test
        # asks the permission hooks while the tests are collected.
        user = cast(User, request.user)
        if user.is_superuser:
            return True
        return can(
            user, ASSIGN_CONTENT_MAINTAINER, cast(Site, get_current_site(request))
        )

    def has_module_permission(self, request: HttpRequest) -> bool:
        return self._may_assign(request)

    def has_view_permission(
        self, request: HttpRequest, obj: SiteRoleAssignment | None = None
    ) -> bool:
        return self._may_assign(request)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return self._may_assign(request)

    def has_change_permission(
        self, request: HttpRequest, obj: SiteRoleAssignment | None = None
    ) -> bool:
        return self._may_assign(request)

    def has_delete_permission(
        self, request: HttpRequest, obj: SiteRoleAssignment | None = None
    ) -> bool:
        return False

    def audit_skip_generic(
        self, request: HttpRequest, obj: SiteRoleAssignment, change: bool
    ) -> bool:
        return True

    def save_model(
        self,
        request: HttpRequest,
        obj: SiteRoleAssignment,
        form: ModelForm,
        change: bool,
    ) -> None:
        if change and "is_active" not in form.changed_data:
            return
        grantor = cast(User, request.user)
        site = cast(Site, get_current_site(request))
        if not change or obj.is_active:
            assign_role(grantor, obj.user, CONTENT_MAINTAINER, site)
        else:
            deactivate_role(grantor, obj.user, CONTENT_MAINTAINER, site)
        stored = SiteRoleAssignment.objects.get(
            user=obj.user, site=site, role=CONTENT_MAINTAINER
        )
        obj.pk = stored.pk
        obj._state.adding = False


# A force delete of a user takes their role rows with it, though this admin refuses delete.
USER_ERASURE_CASCADE_MODELS.add(SiteRoleAssignment)
