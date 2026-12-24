from __future__ import annotations

from functools import cached_property
from typing import cast

from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.base.page_links import page_link
from freedom_ls.content_base.models import (
    MarkdownContent,
    RetirableManager,
    RetirableQuerySet,
    TitledContent,
)
from freedom_ls.content_base.schema import ContentType as SchemaContentTypes
from freedom_ls.content_engine.config import config
from freedom_ls.content_engine.models.files import File


class ArticleVisibility(models.TextChoices):
    PUBLISHED = "published", _("Published")
    HIDDEN = "hidden", _("Hidden")


class ArticleQuerySet(RetirableQuerySet["Article"]):
    def published(self) -> ArticleQuerySet:
        return self.filter(visibility=ArticleVisibility.PUBLISHED)

    def with_image_files(self) -> list[Article]:
        """Evaluate the queryset and resolve every article's image in one File query.

        Keyed by site as well as path, so a page that lists one site's
        articles never picks up another site's file at the same path.
        """
        articles = list(self)
        wanted = {
            (article.site_id, article.calculate_path_from_root(article.image))
            for article in articles
            if article.image
        }
        found = {
            (file.site_id, file.file_path): file
            for file in File.objects.not_retired().filter(
                site_id__in={site_id for site_id, _ in wanted},
                file_path__in={path for _, path in wanted},
            )
        }
        for article in articles:
            key = (article.site_id, article.calculate_path_from_root(article.image))
            article.image_file = found.get(key) if article.image else None
        return articles


class ArticleManager(RetirableManager):
    # Hand-written pass-through, the way comms.NotificationManager does it,
    # because SiteAwareManager.from_queryset() is not a base mypy can resolve.
    _queryset_class: type[ArticleQuerySet] = ArticleQuerySet

    def published(self) -> ArticleQuerySet:
        return cast("ArticleQuerySet", self.get_queryset()).published()


class Article(TitledContent, MarkdownContent):
    """A standalone markdown page that belongs to no course and is publicly readable."""

    CONTENT_TYPE = SchemaContentTypes.ARTICLE

    published_on = models.DateField()
    author = models.CharField(max_length=200, blank=True)
    visibility = models.CharField(
        max_length=20,
        choices=ArticleVisibility.choices,
        default=ArticleVisibility.PUBLISHED,
        db_index=True,
    )
    show_date = models.BooleanField(null=True)
    show_author = models.BooleanField(null=True)
    image = models.CharField(
        max_length=500,
        blank=True,
        help_text=_("Image path, relative to the article file"),
    )
    image_alt = models.CharField(max_length=500, blank=True)

    objects: ArticleManager = ArticleManager()

    class Meta:
        ordering = ["-published_on", "slug"]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"], name="unique_article_slug_per_site"
            )
        ]

    @cached_property
    def image_file(self) -> File | None:
        """The File behind `image`, or None when there is no image or it does not resolve.

        Same resolution as `get_file_by_path`, pinned to this article's own site
        because cards render inside body markdown where no request names a site.
        """
        if not self.image:
            return None
        return (
            File.objects.not_retired()
            .filter(
                site_id=self.site_id,
                file_path=self.calculate_path_from_root(self.image),
            )
            .first()
        )

    def get_absolute_url(self) -> str:
        return page_link("article_detail", slug=self.slug)

    @property
    def shows_date(self) -> bool:
        return config.ARTICLE_SHOW_DATE if self.show_date is None else self.show_date

    @property
    def shows_author(self) -> bool:
        if not self.author:
            return False
        return (
            config.ARTICLE_SHOW_AUTHOR if self.show_author is None else self.show_author
        )
