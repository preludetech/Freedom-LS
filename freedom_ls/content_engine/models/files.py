import uuid
from pathlib import Path

from django.core.files.storage import Storage
from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.base.storage import storage_for_alias
from freedom_ls.content_base.models import RetirableManager
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

from ..config import config

MEDIA_STEM_MAX = 100


def content_media_key(pk: uuid.UUID, stored_name: str, digest: str) -> str:
    """content_engine/<stem><pk>-<digest><ext>. The digest is of the stored bytes, so
    different bytes never share a key; the stem is capped so the storage never has to
    shorten a key."""
    path = Path(stored_name)
    return f"content_engine/{path.stem[:MEDIA_STEM_MAX]}{pk}-{digest}{path.suffix}"


def file_upload_handler(instance, filepath):
    filepath = Path(filepath)
    ext = filepath.suffix
    stem = filepath.stem[:MEDIA_STEM_MAX]
    pk = instance.pk
    if not pk:
        raise ValueError("Instance must be saved before uploading files")
    return f"content_engine/{stem}{pk}{ext}"


def get_content_media_storage() -> Storage:
    """The alias named by CONTENT_MEDIA_STORAGE_ALIAS."""
    return storage_for_alias(
        config.CONTENT_MEDIA_STORAGE_ALIAS, "CONTENT_MEDIA_STORAGE_ALIAS"
    )


class File(SiteAwareModel, TimestampedModel):
    """Stores files (images, documents, etc.) referenced in content."""

    class FileType(models.TextChoices):
        IMAGE = "IMAGE", _("Image")
        DOCUMENT = "DOCUMENT", _("Document")
        VIDEO = "VIDEO", _("Video")
        AUDIO = "AUDIO", _("Audio")
        OTHER = "OTHER", _("Other")

    # A key is 15 ("content_engine/") + a stem of at most MEDIA_STEM_MAX + 36 (pk) +
    # 1 + 16 (digest) = 168 characters before the extension; 255 leaves 87 for it.
    file = models.FileField(
        upload_to=file_upload_handler,
        storage=get_content_media_storage,
        max_length=255,
    )
    file_type = models.CharField(
        max_length=20, choices=FileType.choices, default=FileType.OTHER
    )
    file_path = models.CharField(
        max_length=500,
        help_text=_("Relative path to the source file"),
    )
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, blank=True)
    duration_seconds = models.FloatField(
        null=True,
        blank=True,
        help_text=_(
            "Length of the audio in seconds, read when the file is saved. "
            "Empty for non-audio files and for audio that could not be read."
        ),
    )

    retired_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("When a content save found this row missing from the source"),
    )

    objects = RetirableManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "file_path"], name="unique_file_path_per_site"
            )
        ]

    @property
    def is_retired(self) -> bool:
        return self.retired_at is not None

    def __str__(self):
        return f"{self.original_filename} ({self.get_file_type_display()})"
