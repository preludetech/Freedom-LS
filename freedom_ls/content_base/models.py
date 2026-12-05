from pathlib import Path
from typing import Self, cast

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.markdown_rendering.markdown_utils import render_markdown
from freedom_ls.site_aware_models.models import (
    SiteAwareManager,
    SiteAwareModel,
    TimestampedModel,
)


class RetirableQuerySet[ModelT: models.Model](models.QuerySet[ModelT]):
    def not_retired(self) -> Self:
        """Rows a learner can be served: every row no content save has retired."""
        return self.filter(retired_at__isnull=True)


class RetirableManager(SiteAwareManager):
    # A hand-written pass-through, as ArticleManager is: SiteAwareManager.from_queryset()
    # is not a base mypy can resolve. The manager itself filters nothing, so upserts,
    # the admin and reports keep seeing retired rows.
    _queryset_class: type[RetirableQuerySet] = RetirableQuerySet

    def not_retired(self) -> RetirableQuerySet:
        return cast("RetirableQuerySet", self.get_queryset()).not_retired()


def path_from_root(file_path: str, other_relative_path: str) -> str:
    """Resolve a path written relative to the file at `file_path` to a content-root path.

    `file_path` is relative to the content root, and `..` parts climb one directory.
    """
    result = Path(file_path).parent

    for part in Path(other_relative_path).parts:
        result = result.parent if part == ".." else result / part

    return result.as_posix()


class BaseContent(SiteAwareModel, TimestampedModel):
    """Base model for all content types."""

    CONTENT_TYPE: str  # Defined on subclasses

    file_path = models.CharField(
        max_length=500,
        help_text=_("Relative path to the source file"),
    )
    meta = models.JSONField(
        null=True, blank=True, help_text=_("Optional metadata as key-value pairs")
    )
    tags = ArrayField(
        models.CharField(max_length=255),
        blank=True,
        default=list,
        help_text=_("Optional list of tags"),
    )

    retired_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("When a content save found this row missing from the source"),
    )

    objects: RetirableManager = RetirableManager()

    class Meta:
        abstract = True

    @property
    def is_retired(self) -> bool:
        return self.retired_at is not None

    @property
    def content_type(self):
        """Instance property that returns the class-level CONTENT_TYPE."""
        return self.CONTENT_TYPE

    def calculate_path_from_root(self, other_relative_path):
        """
        When we load content, the file_paths are relative to the content directory root

        Given a path that is relative to self.file_path, return the path relative to the content root

        For example:
        self.path = tutorial/02-understanding-the-graph-commits-and-checkout.md
        other_relative_path = images/graph1.drawio.svg
        return "tutorial/images/graph1.drawio.svg"

        tutorial/
            images/
                graph1.drawio.svg
            02-understanding-the-graph-commits-and-checkout.md
        """
        return path_from_root(self.file_path, other_relative_path)


class TitledContent(BaseContent):
    """Base content model with title and subtitle."""

    title = models.CharField(max_length=500)
    subtitle = models.CharField(max_length=500, blank=True, default="")
    description = models.TextField(
        blank=True, default="", help_text=_("Optional description")
    )
    slug = models.SlugField(
        max_length=500,
        help_text=_("URL-friendly identifier"),
    )

    class Meta:
        abstract = True

    def __str__(self):
        return self.title


class MarkdownContent(BaseContent):
    """Base content model with markdown content."""

    content = models.TextField(blank=True, default="", help_text=_("Markdown content"))

    def rendered_content(self):
        if not self.content:
            return ""

        # No request: cotton components embedded in content markdown render
        # without request context, so none of them may depend on it.
        return render_markdown(self.content, None, context={"content_instance": self})

    class Meta:
        abstract = True
