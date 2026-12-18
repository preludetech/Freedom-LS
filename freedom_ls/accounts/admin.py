import contextlib
from collections.abc import Callable, Sequence
from typing import cast

from allauth.account.admin import EmailAddressAdmin
from allauth.account.models import EmailAddress
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from django.contrib import admin
from django.contrib.admin.exceptions import NotRegistered
from django.contrib.admin.models import LogEntry
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group
from django.contrib.sites.models import Site
from django.db import transaction
from django.db.models import Model, QuerySet
from django.http import HttpRequest, HttpResponse
from django.urls import URLPattern, path
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters

from freedom_ls.audit_log.admin_hooks import (
    STASH_ATTR,
    AuditedAdminMixin,
    AuditStash,
    audited_bulk_change,
)
from freedom_ls.site_aware_models.admin import (
    SiteAwareExportModelAdmin,
    SiteAwareModelAdmin,
)

from .models import LegalConsent, SiteSignupPolicy, User
from .resources import UserResource

Fieldsets = Sequence[tuple[str | None, dict[str, Sequence[str]]]]

# Admins for these models deny delete on their own pages so nobody can thin
# out an audit trail row by row. Force deleting a user is the one path that
# must take those rows with it (their FKs to User cascade), so it allows the
# models in this set; any other model whose admin refuses delete blocks a
# force delete. An app that owns such a model adds it here from its admin
# module.
USER_ERASURE_CASCADE_MODELS: set[type[Model]] = {LegalConsent}

#: Records a user force delete erases that no foreign key reaches, so no
#: collector lists them. Each callable takes the users and returns the model
#: and how many of its rows go. An app whose signal receivers erase such
#: records appends here from its admin module.
USER_ERASURE_UNLINKED_RECORDS: list[
    Callable[[Sequence[User]], tuple[type[Model], int]]
] = []


def _changed_field_labels(message: str | list[object]) -> list[str]:
    """The lower-cased field labels a change message names as changed."""
    if isinstance(message, str):
        return []
    labels: list[str] = []
    for item in message:
        body = item.get("changed") if isinstance(item, dict) else None
        if isinstance(body, dict):
            labels.extend(str(label).lower() for label in body.get("fields", []))
    return labels


# Unregister Django's default Group
with contextlib.suppress(NotRegistered):
    admin.site.unregister(Group)

# allauth's EmailAddress is not site-aware, so its stock admin lists every
# site's addresses. Importing EmailAddressAdmin above registers that stock
# admin; it is swapped for one scoped to the current site's users.
with contextlib.suppress(NotRegistered):
    admin.site.unregister(EmailAddress)


@admin.register(EmailAddress)
class SiteAwareEmailAddressAdmin(AuditedAdminMixin[EmailAddress], EmailAddressAdmin):
    audit_value_fields = ("verified", "primary")

    def audit_site(self, obj: EmailAddress) -> Site | None:
        site: Site = obj.user.site
        return site

    def audit_target_label(self, obj: EmailAddress) -> str:
        """Names the address by its user, so the entry holds no address."""
        name: str = obj.user.display_name
        return f"Email address of {name}"

    def get_queryset(self, request: HttpRequest) -> QuerySet[EmailAddress]:
        queryset: QuerySet[EmailAddress] = super().get_queryset(request)
        return queryset.filter(user__in=User.objects.all())

    @admin.action(description=EmailAddressAdmin.make_verified.short_description)
    def make_verified(
        self, request: HttpRequest, queryset: QuerySet[EmailAddress]
    ) -> None:
        # allauth verifies each address with its own save, which calls no
        # admin hook, so the changes are read from the rows around the call.
        with audited_bulk_change(self, request, queryset, ["verified"]):
            super().make_verified(request, queryset)


class LegalConsentInline(admin.TabularInline):
    """Read-only display of LegalConsent rows on the User change page."""

    model = LegalConsent
    extra = 0
    can_delete = False
    _LEGAL_CONSENT_FIELDS = (
        "document_type",
        "document_version",
        "git_hash",
        "timestamp",
        "ip_address",
        "consent_method",
    )
    fields = _LEGAL_CONSENT_FIELDS
    readonly_fields = _LEGAL_CONSENT_FIELDS

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(SiteSignupPolicy)
class SiteSignupPolicyAdmin(SiteAwareModelAdmin):
    audit_value_fields = (
        "allow_signups",
        "require_name",
        "require_terms_acceptance",
    )
    list_display = [
        "site",
        "allow_signups",
        "require_name",
        "require_terms_acceptance",
    ]
    list_filter = [
        "allow_signups",
        "require_name",
        "require_terms_acceptance",
    ]


@admin.register(LegalConsent)
class LegalConsentAdmin(SiteAwareModelAdmin):
    list_display = [
        "user",
        "document_type",
        "document_version",
        "timestamp",
        "ip_address",
    ]
    list_filter = ["document_type", "document_version"]
    search_fields = ["user__email", "git_hash"]
    readonly_fields = [
        "user",
        "document_type",
        "document_version",
        "git_hash",
        "timestamp",
        "ip_address",
        "consent_method",
    ]

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(User)
class UserAdmin(SiteAwareExportModelAdmin):
    audit_value_fields = ("is_active", "is_staff", "is_superuser")
    resource_classes = [UserResource]

    def audit_target_label(self, obj: User) -> str:
        """Entries name a user as every other user entry does, not by email."""
        return obj.display_name

    # Forms loaded from `unfold.forms`
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    change_user_password_template = None

    # Django's user admin owns the password change view; this admin does not
    # extend it, so the view and its `<id>/password/` route are wired here. The
    # change page's password row links to that route.
    def user_change_password(
        self, request: HttpRequest, id: str, form_url: str = ""
    ) -> HttpResponse:
        # Django's view saves the new password and writes its log entry in
        # separate steps, so the audit entry needs the same transaction.
        with transaction.atomic():
            response: HttpResponse = DjangoUserAdmin.user_change_password(
                cast(DjangoUserAdmin, self), request, id, form_url
            )
        return response

    def log_change(
        self, request: HttpRequest, obj: User, message: str | list[object]
    ) -> LogEntry:
        # Django's password view logs through here without going through
        # `save_model`, so nothing has stashed the changed field.
        if not hasattr(obj, STASH_ATTR) and _changed_field_labels(message) == [
            "password"
        ]:
            setattr(obj, STASH_ATTR, AuditStash(changed=["password"]))
        return super().log_change(request, obj, message)

    list_display = [
        "email",
        "first_name",
        "last_name",
        "is_staff",
        "is_active",
        "last_active",
    ]
    search_fields = ["email", "first_name", "last_name"]
    list_filter = ["is_staff", "is_superuser", "is_active"]
    ordering = ["email"]
    # The picture is read-only because the account page is the only path that
    # validates and re-encodes an upload, so the admin must not be a second
    # way to store a file.
    readonly_fields = ["last_login", "last_active", "profile_picture"]
    inlines = [LegalConsentInline]

    add_fieldsets = (
        (
            None,
            {
                "fields": ("email", "password1", "password2"),
            },
        ),
        (
            "Personal info",
            {
                "fields": ("first_name", "last_name"),
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
    )

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal info",
            {"fields": ("first_name", "last_name", "profile_picture")},
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        ("Important dates", {"fields": ("last_login", "last_active")}),
    )

    def get_urls(self) -> list[URLPattern]:
        return [
            path(
                "<id>/password/",
                self.admin_site.admin_view(self.user_change_password),
                name=f"{self.opts.app_label}_{self.opts.model_name}_password_change",
            ),
            *super().get_urls(),
        ]

    def lookup_allowed(self, lookup: str, value: str, request: HttpRequest) -> bool:
        # A filter on the hash would let anyone who can list users recover it
        # one character at a time.
        if lookup.startswith("password"):
            return False
        return bool(super().lookup_allowed(lookup, value, request))

    @method_decorator(sensitive_post_parameters())
    def add_view(
        self,
        request: HttpRequest,
        form_url: str = "",
        extra_context: dict[str, object] | None = None,
    ) -> HttpResponse:
        return cast(HttpResponse, super().add_view(request, form_url, extra_context))

    def get_fieldsets(self, request: HttpRequest, obj: User | None = None) -> Fieldsets:
        # Unfold's ModelAdmin stopped switching to add_fieldsets in 0.112.0.
        if obj is None:
            return cast(Fieldsets, self.add_fieldsets)
        fieldsets: Fieldsets = super().get_fieldsets(request, obj)
        return fieldsets

    def get_form(self, request, obj=None, **kwargs):
        """Use special form during user creation"""
        defaults = {}
        if obj is None:
            defaults["form"] = self.add_form
        defaults.update(kwargs)
        return super().get_form(request, obj, **defaults)

    def has_delete_permission(
        self, request: HttpRequest, obj: User | None = None
    ) -> bool:
        # Records must be kept, so a user is deactivated. Erasure is force
        # delete, which a superuser runs with a reason.
        return False


# @admin.register(SiteGroup)
# class SiteGroupAdmin(SiteAwareModelAdmin):
#     list_display = ["name"]
#     search_fields = ["name"]
#     filter_horizontal = ["permissions"]
