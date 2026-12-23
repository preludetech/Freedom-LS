from __future__ import annotations

import unicodedata
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.contrib.sites.models import Site
from django.core.files.storage import Storage
from django.db import models
from django.db.models import Value
from django.db.models.functions import Coalesce, Concat, NullIf, Trim, Upper

from freedom_ls.base.initials import two_or_one
from freedom_ls.base.storage import storage_for_alias
from freedom_ls.site_aware_models.models import (
    SiteAwareModel,
    SiteAwareModelBase,
    TimestampedModel,
    _thread_locals,
    get_cached_site,
)


class UserManager(BaseUserManager["User"]):
    def get_queryset(self):
        queryset = super().get_queryset()
        request = getattr(_thread_locals, "request", None)
        if request:
            site = get_cached_site(request)
            if isinstance(site, Site):
                return queryset.filter(site=site)
        return queryset

    def create_user(
        self,
        email,
        password=None,
        is_active=True,
        is_staff=False,
        is_admin=False,
    ):
        if not email:
            raise ValueError("User must have an email address")
        if not password:
            raise ValueError("User must have a password")

        user_obj = self.model(
            email=self.normalize_email(email),
        )
        user_obj.set_password(password)
        user_obj.is_staff = is_staff
        user_obj.is_superuser = is_admin
        user_obj.is_active = is_active
        user_obj.save(using=self.db)
        return user_obj

    def create_superuser(self, email, password=None):
        user = self.create_user(
            email,
            password=password,
            is_staff=True,
            is_admin=True,
        )
        return user


def display_name_for(first_name: str, last_name: str, email: str) -> str:
    """The name a user shows as: both names, either one, or the email."""
    first = (first_name or "").strip()
    last = (last_name or "").strip()
    if first and last:
        return f"{first} {last}"
    return first or last or email


def display_name_expression() -> Trim:
    """`display_name_for` as a database expression, to order or filter users by
    the name they show as."""
    full_name = Trim(Concat(Trim("first_name"), Value(" "), Trim("last_name")))
    return Trim(Coalesce(NullIf(full_name, Value("")), "email"))


def get_profile_picture_storage() -> Storage:
    """The fixed `profile_pictures` alias; no setting names it, so it names itself."""
    return storage_for_alias("profile_pictures", "STORAGES['profile_pictures']")


def profile_picture_upload_to(instance: User, filename: str) -> str:
    """A new key for every upload, under the user's own prefix.

    The uploader's filename is ignored: the stored bytes are always the WebP
    FLS encoded. A fresh uuid per upload means a replaced picture never shares
    a URL with the one before it, and the user prefix gives an erasure request
    one subtree to sweep.

    Django calls this before the INSERT, so an unsaved user has no prefix
    yet: save the user first, then the picture.
    """
    if instance.pk is None:
        raise ValueError(
            "Save the user before giving it a profile picture; an unsaved user "
            "has no pk to put the picture under."
        )
    return f"{profile_picture_prefix(instance.pk)}/{uuid4().hex}.webp"


def profile_picture_prefix(user_pk: int) -> str:
    """The folder that holds every picture file stored for one user."""
    return f"profile_pictures/{user_pk}"


class User(SiteAwareModelBase, TimestampedModel, AbstractBaseUser, PermissionsMixin):
    # Deliberately an integer pk, not a UUID: User is the one object whose identity
    # appears in a URL as a small sequential number. Permission checks are keyed on
    # email, the actual auth identifier, not on this pk.
    email = models.EmailField(unique=True, verbose_name="email address")

    first_name = models.CharField(blank=True, default="", max_length=200)
    last_name = models.CharField(blank=True, default="", max_length=200)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)

    profile_picture = models.FileField(
        blank=True,
        storage=get_profile_picture_storage,
        upload_to=profile_picture_upload_to,
    )

    last_active = models.DateTimeField(null=True, blank=True, editable=False)

    USERNAME_FIELD = "email"

    class Meta:
        # Case-insensitive lookups compile to UPPER(email) on PostgreSQL; this
        # is what lets them use an index instead of scanning every account.
        indexes = [
            models.Index(Upper("email"), name="accounts_user_email_upper_idx"),
            models.Index(
                fields=["site", "updated_at", "id"],
                name="accounts_user_site_updated_idx",
            ),
        ]

    EMAIL_FIELD = "email"
    # The fields required when user is created. Email and password are required by default
    REQUIRED_FIELDS = []

    objects: models.Manager = UserManager()

    @property
    def profile_picture_url(self) -> str | None:
        """The picture's URL, minted now, or None without a picture.

        Reads no request state, so it works for any viewer and outside a request.
        On S3 the URL is signed locally; nothing here calls the bucket.
        """
        if not self.profile_picture:
            return None
        return self.profile_picture.url

    @property
    def username(self) -> str:
        """Return email as username for template compatibility."""
        return self.email

    @property
    def display_name(self) -> str:
        return display_name_for(self.first_name, self.last_name, self.email)

    @property
    def initials(self) -> str | None:
        """Return one-or-two-character initials for avatar display, or ``None``.

        Cascade (first match wins):
          1. ``first_name`` and ``last_name`` both present → first letter of each.
          2. Single name token → if it splits on whitespace into ≥2 tokens,
             first letter of the first two; otherwise first two letters.
          3. Otherwise, first two alphabetic chars of the email local-part,
             skipping any leading non-alphabetic characters.
          4. Otherwise: ``None`` — caller renders a fallback icon.

        Diacritics are preserved (no ASCII folding). Source strings are
        normalised to NFC first, so a decomposed accent (e.g. ``E`` + combining
        acute) is folded back into a single precomposed grapheme before slicing
        rather than being silently dropped. Non-Latin scripts return a single
        grapheme rather than two characters.
        """
        first = unicodedata.normalize("NFC", (self.first_name or "").strip())
        last = unicodedata.normalize("NFC", (self.last_name or "").strip())

        if first and last:
            return two_or_one(first[0], last[0])

        name = first or last
        if name:
            tokens = name.split()
            if len(tokens) >= 2:
                return two_or_one(tokens[0][0], tokens[1][0])
            # Single token — first two characters if both Latin, else single grapheme.
            return two_or_one(name[0], name[1] if len(name) > 1 else "")

        # Email local-part fallback — skip leading non-alphabetic chars.
        local = unicodedata.normalize("NFC", (self.email or "").split("@", 1)[0])
        alphas = [ch for ch in local if ch.isalpha()]
        if not alphas:
            return None
        return two_or_one(alphas[0], alphas[1] if len(alphas) > 1 else "")


class SiteSignupPolicy(SiteAwareModel, TimestampedModel):
    """
    Per-site signup policy — controls whether signups are allowed and what
    information is collected from the user at signup / post-verification.
    If no row exists for a site, the global default in config.ALLOW_SIGN_UPS
    is used for `allow_signups`; the other fields use their model defaults.
    """

    allow_signups = models.BooleanField(default=True)
    require_name = models.BooleanField(default=True)
    require_terms_acceptance = models.BooleanField(default=False)
    additional_registration_forms = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name_plural = "site signup policies"
        constraints = [
            models.UniqueConstraint(
                fields=["site"], name="unique_signup_policy_per_site"
            ),
        ]

    def __str__(self):
        return f"{self.site.domain}: allow_signups={self.allow_signups}"


class LegalConsent(SiteAwareModel):
    """Append-only record of a user's consent to a legal document.

    Each row is created exactly once (at signup, or via a future re-consent
    flow). The model rejects updates to existing rows; the admin registers
    this model as fully read-only.

    For the `application_details_step` method `timestamp` is the moment the
    applicant's claim created the user. The moment they ticked the boxes is kept
    by the anonymous applicant that was claimed.
    """

    DOCUMENT_TYPE_CHOICES = [("terms", "Terms"), ("privacy", "Privacy")]
    CONSENT_METHOD_CHOICES = [
        ("signup_checkbox", "Signup checkbox"),
        ("application_details_step", "Application details step"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="legal_consents",
    )
    document_type = models.CharField(max_length=16, choices=DOCUMENT_TYPE_CHOICES)
    document_version = models.CharField(max_length=64)
    git_hash = models.CharField(max_length=64)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    consent_method = models.CharField(
        max_length=32,
        choices=CONSENT_METHOD_CHOICES,
        default="signup_checkbox",
    )

    class Meta:
        indexes = [models.Index(fields=["user", "document_type"])]
        ordering = ["-timestamp"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        # `SiteAwareModel` uses a UUID PK with `default=uuid.uuid4`, so
        # `self.pk` is set as soon as the instance is constructed — before
        # the row exists in the DB. We therefore need `_state.adding` to
        # distinguish "first-time insert" from "update an existing row".
        # Note: this guard only covers ``.save()``. ``QuerySet.update()`` and
        # ``bulk_update()`` bypass it silently — the admin is registered as
        # fully read-only as the second layer of defence.
        if self.pk is not None and self._state.adding is False:
            raise ValueError(
                "LegalConsent records are append-only and cannot be updated"
            )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return (
            f"{self.user_id} accepted {self.document_type} "
            f"v{self.document_version} at {self.timestamp:%Y-%m-%d %H:%M}"
        )


# class SiteGroup(SiteAwareModelBase, AuthGroup):
#     """Custom Group model with site awareness"""

#     group_name  = models.CharField(null=True, max_length=200)
#     class Meta:
#         verbose_name = _("group")
#         verbose_name_plural = _("groups")
#         unique_together = [['site_id', 'group_name']]

#     def __str__(self):
#         return self.group_name
