from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from allauth.account.forms import (
    ChangePasswordForm,
    LoginForm,
    ReauthenticateForm,
    ResetPasswordKeyForm,
    SetPasswordForm,
    SignupForm,
)
from allauth.core import context as allauth_context
from unfold.forms import AuthenticationForm as UnfoldAuthenticationForm
from unfold.widgets import UnfoldAdminPasswordToggleWidget

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.core.exceptions import PermissionDenied
from django.core.files import File
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from freedom_ls.base.templatetags.password_tags import password_rule_texts
from freedom_ls.site_aware_models.models import get_cached_site

from .images import encode_profile_picture
from .models import get_profile_picture_storage
from .validators import validate_profile_picture
from .widgets import ShowHidePasswordInput

if TYPE_CHECKING:
    from django_stubs_ext import StrPromise

    from .legal_docs import LegalDoc
    from .models import SiteSignupPolicy
    from .models import User as UserModel

User = get_user_model()

logger = logging.getLogger(__name__)


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name"]

    def save(self, commit: bool = True) -> UserModel:
        user: UserModel = super().save(commit=False)
        if commit:
            # Only the name's own columns: a save of the whole row would
            # write back a picture this copy read before another request
            # replaced it.
            user.save(update_fields=[*self.Meta.fields, "updated_at"])
        return user


def _lock_and_read_stored_profile_picture_name(pk: int) -> str:
    """The picture name the database holds now, with the row locked.

    The lock makes two saves of the same account run one after the
    other, so the second reads the file the first wrote and deletes
    it. Read without a lock, both would read the same old name and
    one new file would be left with nothing pointing at it.

    Read from the database, not from the form: validation has already
    put the new file on the instance, and the name the form started
    with is stale once another save commits. Through the base manager,
    because `objects` filters to the request's site.
    """
    stored = (
        User._base_manager.select_for_update()
        .filter(pk=pk)
        .values_list("profile_picture", flat=True)
        .first()
    )
    return stored or ""


def _delete_stored_picture_on_commit(storage: Storage, name: str) -> None:
    # Deferred to commit: a change that rolls back keeps the row pointing at
    # the old file, so the old file has to survive.
    transaction.on_commit(lambda: storage.delete(name))


def remove_profile_picture(user: UserModel) -> None:
    """Clear the user's picture and delete its file once the clear commits.

    Shares the row lock with ProfilePictureForm.save, so a removal and an
    upload of the same account run one after the other."""
    with transaction.atomic():
        stored = _lock_and_read_stored_profile_picture_name(user.pk)
        User._base_manager.filter(pk=user.pk).update(profile_picture="")
    if stored:
        _delete_stored_picture_on_commit(get_profile_picture_storage(), stored)


NO_PICTURE_CHOSEN = "Choose a picture first."


class ProfilePictureForm(forms.ModelForm):
    profile_picture = forms.FileField(
        label="Profile picture",
        error_messages={"required": NO_PICTURE_CHOSEN},
        help_text=(
            "JPEG, PNG or WebP, up to 10 MB. Square pictures work best; "
            "others are cropped to the centre."
        ),
        # Not ClearableFileInput: it would print the stored key and a
        # signed link beside the input.
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    class Meta:
        model = User
        fields = ["profile_picture"]

    def clean_profile_picture(self) -> File:
        upload = self.cleaned_data.get("profile_picture")
        if not isinstance(upload, UploadedFile):
            # With a picture stored, the field passes an empty submit and
            # hands that picture back, so "required" alone does not refuse it.
            raise forms.ValidationError(NO_PICTURE_CHOSEN, code="required")
        with validate_profile_picture(upload) as img:
            encoded = encode_profile_picture(img)
        # Storage only ever receives the re-encoded WebP. The name is a
        # placeholder; the upload_to callable picks the key.
        return ContentFile(encoded, name="profile_picture.webp")

    def save(self, commit: bool = True) -> UserModel:
        if not commit:
            # The superseded file is deleted when this save commits, so an
            # unsaved form has nothing to hang that on.
            raise ValueError("ProfilePictureForm.save() does not support commit=False.")
        with transaction.atomic():
            superseded = _lock_and_read_stored_profile_picture_name(self.instance.pk)
            user: UserModel = super().save(commit=False)
            # Only the picture's own columns: a save of the whole row would
            # write back a name this copy read before another request
            # changed it.
            user.save(update_fields=[*self.Meta.fields, "updated_at"])
        if superseded and superseded != user.profile_picture.name:
            _delete_stored_picture_on_commit(user.profile_picture.storage, superseded)
        return user


def _get_request_or_none():
    """Return the active request from allauth's context, or None."""
    try:
        return allauth_context.request
    except LookupError:
        return None


class HoneypotInput(forms.TextInput):
    """A text input that people never see and bots fill in.

    Reports itself as hidden so it lands in `form.hidden_fields`, which the
    signup template renders inside a `hidden` wrapper. Autofill skips inputs
    that can't take focus. Still `type="text"`: bots skip `type="hidden"`.
    """

    @property
    def is_hidden(self) -> bool:
        return True


HONEYPOT_SIGNUP_MESSAGE = _(
    "We couldn't process this sign-up. If you used autofill or a password manager, "
    "please try typing your details in by hand."
)


def tripped_honeypot(form: forms.BaseForm) -> bool:
    """Whether the submission filled the field only a bot can see."""
    return bool(form.cleaned_data.get("fax_number"))


def honeypot_field() -> forms.CharField:
    """The honeypot: bots fill it, people never see it. The name must not be one
    that browsers or password managers autofill, or real people get rejected."""
    return forms.CharField(
        required=False,
        widget=HoneypotInput(
            attrs={
                "tabindex": "-1",
                "autocomplete": "off",
                "aria-hidden": "true",
            }
        ),
        label=_("Leave this field empty"),
    )


def _log_honeypot_trip(request: HttpRequest | None) -> None:
    """Log the site and client IP, never the submitted values."""
    from .utils import get_client_ip_or_none

    if request is None:
        logger.warning("Signup honeypot tripped outside a request")
        return
    site_obj = get_cached_site(request)
    domain = site_obj.domain if isinstance(site_obj, Site) else "unknown"
    logger.warning(
        "Signup honeypot tripped on site %s from IP %s",
        domain,
        get_client_ip_or_none(request) or "unknown",
    )


def reject_honeypot(
    form: forms.BaseForm, request: HttpRequest | None, message: StrPromise
) -> None:
    """Refuse a submission whose honeypot is filled, logging the site and IP, never the values."""
    if not tripped_honeypot(form):
        return
    _log_honeypot_trip(request)
    # Don't say which check failed, but give a person a way forward.
    form.add_error(None, forms.ValidationError(message, code="honeypot"))


def apply_signup_name_policy(
    form: forms.BaseForm, policy: SiteSignupPolicy | None
) -> None:
    """Make first_name optional when the site's policy does not require a name."""
    from .utils import get_effective_require_name

    if not get_effective_require_name(policy):
        form.fields["first_name"].required = False
        form.fields["first_name"].label = _("First name (optional)")


def add_consent_fields(
    form: forms.BaseForm, request: HttpRequest | None, policy: SiteSignupPolicy | None
) -> None:
    """Add the Terms / Privacy clickwrap checkboxes the site's policy asks for.

    Per-site policy takes precedence; without one, ``config.REQUIRE_TERMS_ACCEPTANCE``
    applies so operators can flip consent on for every site without a row per
    site. A checkbox is only added when its document resolves, so the label
    never links to a missing page. Does nothing without a request.
    """
    from .legal_docs import has_legal_doc
    from .utils import get_effective_require_terms_acceptance

    if request is None or not get_effective_require_terms_acceptance(policy):
        return
    site = get_cached_site(request)
    if not isinstance(site, Site):
        return

    if has_legal_doc(site, "terms"):
        form.fields["accept_terms"] = forms.BooleanField(
            required=True,
            label=_("I accept the Terms and Conditions"),
        )
    else:
        logger.warning(
            "Site %s has require_terms_acceptance=True but no terms doc; "
            "skipping accept_terms checkbox",
            site.domain,
        )

    if has_legal_doc(site, "privacy"):
        form.fields["accept_privacy"] = forms.BooleanField(
            required=True,
            label=_("I accept the Privacy Policy"),
        )
    else:
        logger.warning(
            "Site %s has require_terms_acceptance=True but no privacy "
            "doc; skipping accept_privacy checkbox",
            site.domain,
        )


CONSENT_PAIRS: tuple[tuple[str, str], ...] = (
    ("terms", "accept_terms"),
    ("privacy", "accept_privacy"),
)


def accepted_legal_docs(
    site: Site, cleaned_data: Mapping[str, object]
) -> list[tuple[str, LegalDoc]]:
    """The documents this submission consented to, with the version it saw."""
    from .legal_docs import get_legal_doc

    accepted: list[tuple[str, LegalDoc]] = []
    for doc_type, field_name in CONSENT_PAIRS:
        if not cleaned_data.get(field_name):
            continue
        doc = get_legal_doc(site, doc_type)
        if doc is not None:
            accepted.append((doc_type, doc))
    return accepted


class ShowHidePasswordFormMixin(forms.Form):
    """Gives every password input on the form a show/hide button."""

    # Any: the arguments pass unchanged to allauth and Django form constructors,
    # whose signatures differ per form; object fails mypy against BaseForm.
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # After the parent __init__, because allauth builds and removes fields there.
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.PasswordInput) and not isinstance(
                widget, ShowHidePasswordInput
            ):
                field.widget = ShowHidePasswordInput(
                    attrs=dict(widget.attrs), render_value=widget.render_value
                )


class NewPasswordBoundField(forms.BoundField):
    """Describes the input by the page's list of password rules and, once the
    password is rejected, by its error as well.

    An aria-describedby set on the widget would make Django leave the error out.
    """

    @property
    def aria_describedby(self) -> str:
        ids = ["password-rules"] if password_rule_texts() else []
        if self.errors:
            ids.append(f"{self.auto_id}_error")
        return " ".join(ids)


def clear_new_password_help_text(form: forms.Form, field_name: str) -> None:
    """Drops the validators' rules from the field's help text.

    The page shows them once, in the partial above the field; the field points
    at that list so a screen reader reads the rules with the input.
    """
    field = form.fields[field_name]
    field.help_text = ""
    field.bound_field_class = NewPasswordBoundField


class AccountLoginForm(ShowHidePasswordFormMixin, LoginForm):
    pass


class AccountChangePasswordForm(ShowHidePasswordFormMixin, ChangePasswordForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        clear_new_password_help_text(self, "password1")


class AccountSetPasswordForm(ShowHidePasswordFormMixin, SetPasswordForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        clear_new_password_help_text(self, "password1")


class AccountResetPasswordKeyForm(ShowHidePasswordFormMixin, ResetPasswordKeyForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        clear_new_password_help_text(self, "password1")

    def save(self) -> None:
        with transaction.atomic():
            # The account's email may have changed since the view checked the
            # link. It is read again with the row locked, so whoever holds a
            # link to the old address cannot set the password.
            checked_email = self.user.email
            User._base_manager.select_for_update().get(pk=self.user.pk)
            self.user.refresh_from_db()
            if self.user.email != checked_email:
                raise PermissionDenied
            super().save()


class AccountReauthenticateForm(ShowHidePasswordFormMixin, ReauthenticateForm):
    pass


class SiteAwareSignupForm(ShowHidePasswordFormMixin, SignupForm):
    """allauth signup form extended for FLS:

    - Adjusts whether ``first_name`` is required based on the site's policy.
    - Adds T&C and Privacy Policy clickwrap checkboxes when the site requires
      explicit consent and the relevant docs resolve.
    - Records LegalConsent rows in ``custom_signup``.
    """

    first_name = forms.CharField(max_length=200, required=True)
    last_name = forms.CharField(max_length=200, required=False)

    fax_number = honeypot_field()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # A passkey or passwordless signup has no password field.
        if "password1" in self.fields:
            clear_new_password_help_text(self, "password1")

        # Local imports to avoid circulars at module import time.
        from .utils import (
            get_effective_require_terms_acceptance,
            get_signup_policy_for_request,
        )

        request = _get_request_or_none()
        policy = get_signup_policy_for_request(request) if request is not None else None

        # Name handling. Per-site policy takes precedence; without one, fall
        # back to config.REQUIRE_NAME.
        apply_signup_name_policy(self, policy)

        add_consent_fields(self, request, policy)

        if get_effective_require_terms_acceptance(policy) and request is None:
            # Out-of-request construction (e.g. management command). Refuse to
            # silently skip the checkboxes — fail closed.
            raise RuntimeError(
                "SiteAwareSignupForm cannot determine the current site/policy "
                "outside of a request when require_terms_acceptance is in play. "
                "This form is only intended for use from the signup HTTP view."
            )

    def clean(self) -> dict[str, object] | None:
        from .utils import get_client_ip

        request = _get_request_or_none()
        if request is not None:
            # Signing in after signup refuses a request with no client IP.
            # Refusing here, before the account and its consents are written,
            # lets the same signup work once the edge sends the header.
            get_client_ip(request)
        cleaned_data = super().clean()
        reject_honeypot(self, request, HONEYPOT_SIGNUP_MESSAGE)
        return cleaned_data

    def custom_signup(self, request, user) -> None:
        """allauth hook called after the user is created.

        Records LegalConsent rows for the consents that were submitted.
        The writes are wrapped in a transaction so a partial DB failure (one
        consent saved, the other 500s) does not leave asymmetric state.
        """
        from .models import LegalConsent
        from .utils import get_client_ip_or_none

        site_obj = get_cached_site(request)
        if not isinstance(site_obj, Site):
            return

        accepted = list(accepted_legal_docs(site_obj, self.cleaned_data))
        if not accepted:
            return

        ip = get_client_ip_or_none(request)

        with transaction.atomic():
            for doc_type, doc in accepted:
                LegalConsent.objects.create(
                    user=user,
                    document_type=doc_type,
                    document_version=doc.version,
                    git_hash=doc.git_hash,
                    ip_address=ip,
                    consent_method="signup_checkbox",
                )


class AdminLoginForm(UnfoldAuthenticationForm):
    """Unfold's login form with Unfold's own show/hide toggle on the password.

    The admin runs Unfold's Alpine and styles, not FLS's CSP Alpine build, so
    FLS's widget would not work there.
    """

    def __init__(
        self, request: HttpRequest | None = None, *args: object, **kwargs: object
    ) -> None:
        super().__init__(request, *args, **kwargs)
        # The parent already set autocomplete="current-password" and Unfold's
        # login input classes on this field's widget; the toggle keeps both.
        password = self.fields["password"]
        password.widget = UnfoldAdminPasswordToggleWidget(
            attrs=dict(password.widget.attrs)
        )
