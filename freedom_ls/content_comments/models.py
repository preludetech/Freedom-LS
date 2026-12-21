"""Comments educators leave on course content."""

from __future__ import annotations

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models import Q

from freedom_ls.content_engine.models import CoursePart, Topic
from freedom_ls.form_engine.models import Form, FormPage
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

TEXT_LENGTH = 4000
QUOTE_LENGTH = 500

#: The models a comment may be anchored on. A comment on the course itself has no anchor.
ANCHOR_MODELS = Q(
    app_label="freedom_ls_content_engine", model__in=["coursepart", "topic"]
) | Q(app_label="freedom_ls_form_engine", model__in=["form", "formpage"])

type Anchor = CoursePart | Topic | Form | FormPage

#: Each kind's reasons, as stored. The reason-within-kind constraint is built
#: from this, so the two cannot disagree.
REASONS_BY_KIND: dict[str, tuple[str, ...]] = {
    "problem": ("error", "broken_link_or_media", "outdated", "unclear"),
    "request": ("change", "addition"),
}


class ContentComment(SiteAwareModel, TimestampedModel):
    """One comment an educator left on a course, about the course itself or
    about one part, topic, form or form page in it.

    The anchor belongs to the course the comment was left in: a child placed
    in two courses has separate comments in each. `content_hash` is the hash
    of the anchor's content when the comment was written, so a later
    re-import that changes the content can be told apart.
    """

    # Set only by `queries.comments_on`: whether the anchor's content changed
    # since the comment, and whether the anchor was retired or deleted.
    content_changed: bool = False
    content_retired: bool = False

    class Kind(models.TextChoices):
        PROBLEM = "problem", "Problem"
        REQUEST = "request", "Request"

    class Reason(models.TextChoices):
        ERROR = "error", "Error"
        BROKEN_LINK_OR_MEDIA = "broken_link_or_media", "Broken link or media"
        OUTDATED = "outdated", "Outdated"
        UNCLEAR = "unclear", "Unclear"
        CHANGE = "change", "Change"
        ADDITION = "addition", "Addition"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    course = models.ForeignKey(
        "freedom_ls_content_engine.Course",
        on_delete=models.PROTECT,
        related_name="content_comments",
    )
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        limit_choices_to=ANCHOR_MODELS,
        related_name="+",
    )
    object_id = models.UUIDField(null=True, blank=True)
    anchor = GenericForeignKey("content_type", "object_id")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    reason = models.CharField(max_length=20, choices=Reason.choices)
    # A TextField's max_length is only enforced by a form widget, and the
    # service that writes comments runs without a form.
    text = models.TextField(validators=[MaxLengthValidator(TEXT_LENGTH)])
    quote = models.TextField(blank=True, validators=[MaxLengthValidator(QUOTE_LENGTH)])
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    content_hash = models.CharField(max_length=64)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.OPEN
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["course", "status", "content_type", "object_id"],
                name="content_comment_counts_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(content_type__isnull=True, object_id__isnull=True)
                | Q(content_type__isnull=False, object_id__isnull=False),
                name="content_comment_anchor_both_or_neither",
            ),
            models.CheckConstraint(
                condition=Q(
                    *(
                        Q(kind=kind, reason__in=list(reasons))
                        for kind, reasons in REASONS_BY_KIND.items()
                    ),
                    _connector=Q.OR,
                ),
                name="content_comment_reason_within_kind",
            ),
        ]

    def __str__(self) -> str:
        return f"ContentComment({self.pk}, {self.reason})"


def kind_of(reason: str) -> ContentComment.Kind:
    """The kind a reason belongs to. Raises ValueError for an unknown reason."""
    for kind, reasons in REASONS_BY_KIND.items():
        if reason in reasons:
            return ContentComment.Kind(kind)
    raise ValueError(f"{reason!r} is not a comment reason.")


class ContentCommentReply(SiteAwareModel, TimestampedModel):
    """One reply to a `ContentComment`. It has no anchor of its own: it is
    read, and gated, with the comment it answers.

    `author` is cleared when the user is force deleted. `api_key_name` names
    the integration that wrote a reply made without a user, so a reply never
    has both.
    """

    comment = models.ForeignKey(
        ContentComment, on_delete=models.CASCADE, related_name="replies"
    )
    text = models.TextField(validators=[MaxLengthValidator(TEXT_LENGTH)])
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    api_key_name = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name_plural = "content comment replies"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(author__isnull=True) | Q(api_key_name=""),
                name="content_comment_reply_author_or_api_key",
            ),
        ]

    def __str__(self) -> str:
        return f"ContentCommentReply({self.pk}, comment {self.comment_id})"
