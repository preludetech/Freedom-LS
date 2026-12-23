"""Comments educators leave on course content."""

from __future__ import annotations

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models import Q

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import Form, FormPage
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

TEXT_LENGTH = 4000
QUOTE_LENGTH = 2000
#: How much text either side of a quote is kept, to find it again.
QUOTE_CONTEXT_LENGTH = 64

#: The models a comment may be anchored on. A comment on the course itself has no anchor.
ANCHOR_MODELS = Q(app_label="freedom_ls_content_engine", model="topic") | Q(
    app_label="freedom_ls_form_engine", model__in=["form", "formpage"]
)

type Anchor = Topic | Form | FormPage


class ContentComment(SiteAwareModel, TimestampedModel):
    """One comment an educator left on a course, about the course itself or
    about one topic, form or form page in it.

    `quote` is the text the author selected, empty for a comment on the whole
    page. `quote_prefix` and `quote_suffix` are the text either side of it, so
    a phrase that appears twice is found in the right place.

    The anchor belongs to the course the comment was left in: a child placed
    in two courses has separate comments in each. `content_hash` is the hash
    of the anchor's content when the comment was written, so a later
    re-import that changes the content can be told apart.
    """

    # Set only by `queries.attach_anchor_facts`: the current anchor row (the
    # course for a course-wide comment, None when the row is gone), whether its
    # content changed since the comment, whether it was retired or deleted, and
    # whether the comment is about a quiz, whose question detail it may quote.
    anchor_row: Anchor | Course | None = None
    content_changed: bool = False
    content_retired: bool = False
    is_quiz_comment: bool = False

    class Tag(models.TextChoices):
        UNCLEAR = "unclear", "Unclear"
        ERROR = "error", "Error"
        OUTDATED = "outdated", "Outdated"
        URGENT = "urgent", "Urgent"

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
    tags = ArrayField(
        models.CharField(max_length=10, choices=Tag.choices), default=list, blank=True
    )
    # A TextField's max_length is only enforced by a form widget, and the
    # service that writes comments runs without a form.
    text = models.TextField(validators=[MaxLengthValidator(TEXT_LENGTH)])
    quote = models.TextField(blank=True, validators=[MaxLengthValidator(QUOTE_LENGTH)])
    quote_prefix = models.CharField(max_length=QUOTE_CONTEXT_LENGTH, blank=True)
    quote_suffix = models.CharField(max_length=QUOTE_CONTEXT_LENGTH, blank=True)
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
        permissions = [
            (
                "triage_content_comments",
                "Can read, resolve and reopen every content comment on the site",
            ),
        ]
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
        ]

    def __str__(self) -> str:
        return f"ContentComment({self.pk})"

    @property
    def tag_labels(self) -> list[str]:
        return [str(self.Tag(tag).label) for tag in self.tags]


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


class ContentCommentStatusChange(SiteAwareModel, TimestampedModel):
    """One resolve or reopen of a ContentComment, kept so every note stays
    readable after the comment moves again. The audit log cannot hold this:
    its entries are pruned.

    `changed_by` is cleared when the user is force deleted. `api_key_name`
    names the integration that made a change without a user, so a change
    never has both.
    """

    comment = models.ForeignKey(
        ContentComment, on_delete=models.CASCADE, related_name="status_changes"
    )
    status = models.CharField(max_length=10, choices=ContentComment.Status.choices)
    note = models.TextField(blank=True, validators=[MaxLengthValidator(REASON_LENGTH)])
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    api_key_name = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(changed_by__isnull=True) | Q(api_key_name=""),
                name="content_comment_status_change_author_or_api_key",
            ),
            models.CheckConstraint(
                condition=~Q(status=ContentComment.Status.RESOLVED) | ~Q(note=""),
                name="content_comment_status_change_resolve_note",
            ),
        ]

    def __str__(self) -> str:
        return f"ContentCommentStatusChange({self.pk}, comment {self.comment_id})"
