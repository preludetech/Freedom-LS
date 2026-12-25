from urllib.parse import urlsplit

from encrypted_fields.fields import EncryptedTextField

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Model, QuerySet

from freedom_ls.content_engine.retirable import RETIRABLE_MODELS
from freedom_ls.site_aware_models.models import SiteAwareModel


def validate_clone_url(value: str) -> None:
    # The messages never repeat the value: it may hold a token.
    try:
        parts = urlsplit(value)
        _ = parts.port  # parsed on access; out of range or not a number raises
    except ValueError as error:
        raise ValidationError("Enter a valid URL.", code="invalid_url") from error
    if parts.scheme != "https":
        raise ValidationError("Use a clone URL that starts with https://.")
    if "@" in parts.netloc:
        raise ValidationError(
            "Remove the user name and password from the URL. Put the token in the Token field."
        )
    if parts.query or parts.fragment:
        # A token here would be stored in the clear and shown in the change list.
        raise ValidationError(
            "Remove everything from the ? or # onwards. Put the token in the Token field."
        )


def validate_content_path(value: str) -> None:
    if value.startswith("/") or ".." in value.split("/"):
        raise ValidationError(
            "Use a path inside the repo, with no leading / and no .. in it."
        )


class ContentRepo(SiteAwareModel):
    """A git repo registered on a site as a source of its content."""

    name = models.CharField(max_length=200)
    clone_url = models.URLField(
        "clone URL", max_length=500, validators=[validate_clone_url]
    )
    default_branch = models.CharField(max_length=255, default="main")
    content_path = models.CharField(
        max_length=500,
        blank=True,
        default="",
        validators=[validate_content_path],
        help_text="Folder that holds the content. Blank for the repo root.",
    )
    # Nullable because EncryptedTextField writes an empty string as NULL.
    token = EncryptedTextField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "name"], name="unique_content_repo_name_per_site"
            )
        ]

    def __str__(self) -> str:
        return self.name

    def live_rows[ModelT: Model](self, model: type[ModelT]) -> QuerySet[ModelT]:
        """The live rows of a retirable model that this repo owns."""
        owned = ContentOwnership.for_model(self.site, model).filter(content_repo=self)
        # A save has no request to take the site from, so the site is explicit.
        return model._base_manager.filter(
            site_id=self.site_id,
            retired_at__isnull=True,
            pk__in=owned.values("object_id"),
        )


class ContentOwnership(SiteAwareModel):
    """The content repo that last saved a retirable row.

    There is no foreign key to the row, so a row deleted outside a save leaves its
    ownership behind. Every read joins to the live row, so such a leftover has no effect.
    """

    content_type = models.ForeignKey(DjangoContentType, on_delete=models.PROTECT)
    object_id = models.UUIDField()
    content_repo = models.ForeignKey(
        ContentRepo, on_delete=models.CASCADE, related_name="ownerships"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "content_type", "object_id"],
                name="unique_content_ownership_per_row",
            )
        ]

    def __str__(self) -> str:
        # object_id only: following content_type would cost a query per row in the
        # admin's delete confirmation.
        return f"Ownership of {self.object_id}"

    @classmethod
    def for_model(cls, site: Site, model: type[Model]) -> QuerySet["ContentOwnership"]:
        """Every ownership on the site of a row of one retirable model."""
        # A save has no request to take the site from, so the site is explicit.
        return cls._base_manager.filter(
            site=site, content_type=DjangoContentType.objects.get_for_model(model)
        )

    def clean(self) -> None:
        super().clean()
        # full_clean() gets here with no content_type after reporting it missing.
        if (
            self.content_type_id
            and self.content_type.model_class() not in RETIRABLE_MODELS
        ):
            raise ValidationError(
                "Only content that a save can retire has an owner.",
                code="not_retirable",
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.clean()
        super().save(*args, **kwargs)
