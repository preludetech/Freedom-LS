from __future__ import annotations

from typing import Literal, cast

from allauth.account.internal.flows.email_verification import (
    send_verification_email_to_address,
)
from allauth.account.internal.templatekit import get_entrance_context_data
from allauth.account.models import (
    EmailAddress,
    EmailConfirmation,
    EmailConfirmationHMAC,
)
from allauth.account.views import ConfirmEmailView
from panel_framework.panels import region_id_for
from panel_framework.views import (
    NavGroup,
    first_visible_section,
    panel_framework_view,
)

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.decorators import login_required
from django.contrib.sites.models import Site
from django.db.models import QuerySet
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    JsonResponse,
    StreamingHttpResponse,
)
from django.middleware.csrf import get_token
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils.cache import patch_cache_control
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from freedom_ls.site_aware_models.models import get_cached_site

from .legal_docs import get_legal_doc, render_legal_doc
from .middleware import CACHE_SESSION_KEY
from .panels.personal_details.config import PersonalDetailsConfig
from .panels.personal_details.instance_view import (
    EMAIL_ADDRESSES_PANEL,
    PASSWORD_PANEL,
    PersonalDetailsStack,
)
from .registration_forms import (
    RegistrationFormProtocol,
    get_incomplete_forms,
)
from .utils import (
    get_effective_additional_registration_forms,
    get_email_address_from_key,
    get_signup_policy_for_request,
)


class AccountAreaRequest(HttpRequest):
    """The request as the panel framework reads it: it appends these
    templates to a navigation response's out-of-band swaps."""

    panel_extra_oob: list[str]


ACCOUNT_AREA_NAV: list[NavGroup] = [
    NavGroup(heading="Account", sections=[PersonalDetailsConfig]),
]


@login_required
def account_area(
    request: HttpRequest, path_string: str = ""
) -> HttpResponse | StreamingHttpResponse:
    """Serve the panel framework for the signed-in user's own account."""
    if not path_string.strip("/"):
        landing = first_visible_section(ACCOUNT_AREA_NAV, request)
        if landing is None:
            raise Http404
        return redirect("accounts:account_profile", path_string=landing.url_name)
    # The framework's navigation response swaps in its own one-entry
    # #sidebar-nav; the account nav, appended after it, replaces it again.
    cast(AccountAreaRequest, request).panel_extra_oob = [
        "accounts/partials/sidebar_nav.html"
    ]
    return panel_framework_view(
        ACCOUNT_AREA_NAV,
        request,
        path_string,
        template_name="accounts/account_page.html",
        url_name="accounts:account_profile",
    )


def _personal_details_at(panel: str) -> HttpResponse:
    """A redirect to the Personal details page, scrolled to the panel called
    `panel` in its stack."""
    url = reverse(
        "accounts:account_profile",
        kwargs={"path_string": PersonalDetailsConfig.url_name},
    )
    panel_url = f"{url}/{PersonalDetailsStack.child_segment}/{panel}"
    return redirect(f"{url}#{region_id_for(panel_url)}")


def email_redirect(request: HttpRequest) -> HttpResponse:
    """allauth's email page, which the Email addresses panel replaces. Links
    in allauth's emails and templates land there."""
    return _personal_details_at(EMAIL_ADDRESSES_PANEL)


def password_change_redirect(request: HttpRequest) -> HttpResponse:
    """allauth's change-password page, which the Password panel replaces."""
    return _personal_details_at(PASSWORD_PANEL)


def legal_doc_view(request: HttpRequest, doc_type: str) -> HttpResponse:
    if doc_type not in {"terms", "privacy"}:
        raise Http404
    site = get_cached_site(request)
    if not isinstance(site, Site):
        raise Http404
    doc = get_legal_doc(site, doc_type)
    if doc is None:
        raise Http404
    rendered = render_legal_doc(doc, request)
    return render(
        request,
        "accounts/legal_doc.html",
        {"doc": doc, "rendered": rendered},
    )


def _safe_post_completion_redirect(request: HttpRequest) -> HttpResponse:
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect(getattr(settings, "LOGIN_REDIRECT_URL", "/"))


def _invalidate_completion_cache(request: HttpRequest) -> None:
    if hasattr(request, "session"):
        request.session.pop(CACHE_SESSION_KEY, None)


@login_required
def complete_registration_view(request: HttpRequest) -> HttpResponse:
    policy = get_signup_policy_for_request(request)
    dotted_paths = get_effective_additional_registration_forms(policy)

    # `@login_required` guarantees the user is authenticated, so this is a
    # concrete `User` not `AnonymousUser`.
    user = cast(AbstractBaseUser, request.user)
    form_classes = (
        get_incomplete_forms(user, dotted_paths)
        if not getattr(user, "is_superuser", False)
        else []
    )

    if not form_classes:
        return _safe_post_completion_redirect(request)

    if request.method == "POST":
        bound = [cls(request.POST, prefix=cls.__name__) for cls in form_classes]
        # Materialise the list so every form's `is_valid()` is called and
        # populates `.errors` — `all()` on a generator short-circuits on the
        # first falsy result and would leave later forms' errors unrendered.
        validity = [form.is_valid() for form in bound]
        if all(validity):
            for form in bound:
                cast(RegistrationFormProtocol, form).save(user)
            _invalidate_completion_cache(request)
            return _safe_post_completion_redirect(request)
    else:
        bound = [cls(prefix=cls.__name__) for cls in form_classes]

    next_value = request.GET.get("next") or request.POST.get("next") or ""

    return render(
        request,
        "accounts/complete_registration.html",
        {"forms": bound, "next": next_value},
    )


EmailConfirmState = Literal["expired", "already_verified", "invalid"]


def email_confirm_state(address: EmailAddress | None) -> EmailConfirmState:
    if address is None:
        return "invalid"
    return "already_verified" if address.verified else "expired"


class FLSConfirmEmailView(ConfirmEmailView):
    """allauth's confirm page, telling an expired link from a used or broken one."""

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        context: dict[str, object] = super().get_context_data(**kwargs)
        if not self.object:
            key = self.kwargs["key"]
            context["state"] = email_confirm_state(
                get_email_address_from_key(self.request, key)
            )
            context["key"] = key
        return context

    def get_object(
        self, queryset: QuerySet[EmailConfirmation] | None = None
    ) -> EmailConfirmation | EmailConfirmationHMAC:
        """allauth's lookup, limited to addresses whose user belongs to this site.

        Sites share a signing key, so a still-valid link from another site
        would otherwise show that address here and confirm it on POST.
        """
        confirmation = super().get_object(queryset)
        site = get_cached_site(self.request)
        if (
            not isinstance(site, Site)
            or confirmation.email_address.user.site_id != site.pk
        ):
            raise Http404
        return confirmation


@require_POST
def resend_email_verification_link(request: HttpRequest) -> HttpResponse:
    """Send a fresh verification link for the address an expired link names.

    The key is the only input: holding the link shows the person received
    mail at that address, so the page reveals nothing about other accounts.
    """
    key = request.POST.get("key", "")
    if not key:
        return redirect("account_login")
    address = get_email_address_from_key(request, key)
    if address is None or address.verified:
        try:
            return redirect("accounts:confirm_email", key=key)
        except NoReverseMatch:
            # The key comes from POST; one the URL pattern cannot hold
            # (a "/", say) is no link FLS ever sent.
            return redirect("account_login")
    if send_verification_email_to_address(request, address):
        return redirect("account_email_verification_sent")
    return render(
        request,
        "account/email_confirm.html",
        {
            **get_entrance_context_data(request),
            "state": "expired",
            "key": key,
            "resend_limited": True,
        },
        status=429,
    )


@require_GET
def csrf_token(request: HttpRequest) -> JsonResponse:
    """A fresh form token and who it belongs to, for a page whose HTMX request
    was refused with an out-of-date one. The page retries only when `user`
    matches the person it was rendered for."""
    user = str(request.user.pk) if request.user.is_authenticated else ""
    response = JsonResponse({"token": get_token(request), "user": user})
    patch_cache_control(response, no_store=True)
    return response
