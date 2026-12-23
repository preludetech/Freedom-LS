from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.content_engine.models.content_repos import ContentRepo
from freedom_ls.site_aware_models.models import SiteAwareModel

if TYPE_CHECKING:
    from freedom_ls.accounts.models import User  # noqa: F401


class ContentRepoSave(SiteAwareModel):
    """One request to clone a branch of a content repo and save it as that repo."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Waiting to start")
        RUNNING = "running", _("Running")
        SUCCEEDED = "succeeded", _("Succeeded")
        FAILED = "failed", _("Failed")

    content_repo = models.ForeignKey(
        ContentRepo, on_delete=models.CASCADE, related_name="content_repo_saves"
    )
    branch = models.CharField(max_length=255)
    allow_course_retire = models.BooleanField(default=False)
    commit = models.CharField(max_length=40, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_count = models.PositiveIntegerField(null=True, blank=True)
    updated_count = models.PositiveIntegerField(null=True, blank=True)
    retired_count = models.PositiveIntegerField(null=True, blank=True)
    unretired_count = models.PositiveIntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["site"],
                condition=models.Q(status__in=["pending", "running"]),
                name="one_inflight_content_repo_save_per_site",
            )
        ]

    def __str__(self) -> str:
        return f"{self.content_repo.name}: {self.branch}"
