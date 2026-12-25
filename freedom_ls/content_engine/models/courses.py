from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from typing import TYPE_CHECKING

from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from freedom_ls.content_base.enums import PresenceExit
from freedom_ls.content_base.models import MarkdownContent, TitledContent
from freedom_ls.content_base.schema import ContentType as SchemaContentTypes
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

from ..course_accent import PALETTE


def _is_form(child: object) -> bool:
    # Compares content_type rather than isinstance: form_engine depends on
    # content_engine, so this module cannot import Form.
    return getattr(child, "content_type", None) == SchemaContentTypes.FORM


if TYPE_CHECKING:
    from freedom_ls.content_engine.models.question_sections import (
        FormQuestionCoursePart,
    )
    from freedom_ls.content_engine.prices import CoursePrice
    from freedom_ls.form_engine.models import FormQuestion
    from freedom_ls.organisations.models import Organisation


def live_collection_items(
    collection: Course | CoursePart,
) -> list[ContentCollectionItem]:
    """The collection's own collection items whose child is not retired.

    Memoized per instance. The memo is keyed on the list ``collection_items()`` returns
    and on each child's retired flag, so a collection whose items were reloaded, or a
    child retired or restored on the same instance, is filtered afresh instead of
    served from the memo."""
    items = collection.collection_items()
    key = (id(items), tuple(_is_live(item) for item in items))
    memo = getattr(collection, "_live_collection_items_cache", None)
    if memo is None or memo[0] != key:
        memo = (key, [item for item in items if _is_live(item)])
        collection._live_collection_items_cache = memo
    return list(memo[1])


def _is_live(item: ContentCollectionItem) -> bool:
    child = item._state.fields_cache.get("child") or item.child
    return child is None or not child.is_retired


def _load_part_collection_items(parts: list[CoursePart]) -> None:
    """Load the collection items of every part in ``parts`` in one pass, so walking a
    course costs the same queries however many parts it has instead of two per part.

    Each part's ``collection_items()`` memo is set from the shared result."""
    by_part: dict[uuid.UUID, list[ContentCollectionItem]] = defaultdict(list)
    for item in ContentCollectionItem.objects.filter(
        collection_type=DjangoContentType.objects.get_for_model(CoursePart),
        collection_id__in={part.pk for part in parts},
    ).prefetch_related("child"):
        by_part[item.collection_id].append(item)
    for part in parts:
        if not hasattr(part, "_collection_items_cache"):
            part._collection_items_cache = by_part[part.pk]


def part_holding(
    course: Course, collection_item: ContentCollectionItem
) -> CoursePart | None:
    """The part whose placement list holds this placement.

    Matched by the placement's own collection, not by content: a topic placed in
    two parts has two placements, and each answers to its own part. The course's
    placements are memoized, so a page that already walked them pays nothing.
    """
    if collection_item.collection_type_id != (
        DjangoContentType.objects.get_for_model(CoursePart).pk
    ):
        return None
    for part_placement in live_collection_items(course):
        part = part_placement.child
        if isinstance(part, CoursePart) and part.pk == collection_item.collection_id:
            return part
    return None


class DifficultyLevel(models.TextChoices):
    """Course difficulty level enumeration."""

    BEGINNER = "beginner", _("Beginner")
    INTERMEDIATE = "intermediate", _("Intermediate")
    ADVANCED = "advanced", _("Advanced")
    ALL_LEVELS = "all_levels", _("All levels")


class PriceKind(models.TextChoices):
    """Which of the four shapes a course's price takes."""

    FIXED = "fixed", _("Fixed")
    RANGE = "range", _("Range")
    DISCOUNTED = "discounted", _("Discounted")
    ON_REQUEST = "on_request", _("On request")


class CourseVisibility(models.TextChoices):
    """Course visibility lifecycle state."""

    PUBLISHED = "published", _("Published")
    COMING_SOON = "coming_soon", _("Coming soon")
    HIDDEN = "hidden", _("Hidden")


def _course_price_constraint() -> models.CheckConstraint:
    """One kind's fields set and in order, every other price column empty.

    Each kind gets its own ``Q`` fragment -- the fields it uses, ``> 0`` and
    correctly ordered, with every other price column null or blank -- and the
    kinds are OR-ed together alongside a branch for "no price at all". This
    is the DB-level mirror of ``price_errors`` in ``prices.py``.

    Required amounts are checked with ``isnull=False`` as well as ``> 0``:
    a CHECK constraint passes when its condition is NULL, so ``> 0`` alone
    lets a missing amount through.
    """
    no_amounts = Q(
        price_amount__isnull=True,
        price_sale_amount__isnull=True,
        price_low_amount__isnull=True,
        price_high_amount__isnull=True,
        price_sale_ends_on__isnull=True,
    )
    no_currency_or_tax_note = Q(price_currency="", price_tax_note="")
    has_currency = ~Q(price_currency="")

    no_price = Q(price_kind="") & no_amounts & no_currency_or_tax_note
    on_request = (
        Q(price_kind=PriceKind.ON_REQUEST) & no_amounts & no_currency_or_tax_note
    )
    fixed = (
        Q(price_kind=PriceKind.FIXED)
        & Q(price_amount__isnull=False, price_amount__gt=0)
        & Q(
            price_sale_amount__isnull=True,
            price_low_amount__isnull=True,
            price_high_amount__isnull=True,
            price_sale_ends_on__isnull=True,
        )
        & has_currency
    )
    price_range = (
        Q(price_kind=PriceKind.RANGE)
        & Q(price_low_amount__isnull=False, price_low_amount__gt=0)
        & (
            Q(price_high_amount__isnull=True)
            | Q(
                price_high_amount__gt=0,
                price_low_amount__lt=F("price_high_amount"),
            )
        )
        & Q(
            price_amount__isnull=True,
            price_sale_amount__isnull=True,
            price_sale_ends_on__isnull=True,
        )
        & has_currency
    )
    discounted = (
        Q(price_kind=PriceKind.DISCOUNTED)
        & Q(price_amount__isnull=False, price_sale_amount__isnull=False)
        & Q(price_amount__gt=0, price_sale_amount__gt=0)
        & Q(price_sale_amount__lt=F("price_amount"))
        & Q(price_low_amount__isnull=True, price_high_amount__isnull=True)
        & has_currency
    )
    return models.CheckConstraint(
        condition=no_price | on_request | fixed | price_range | discounted,
        name="course_price_fields_match_kind",
    )


class CourseCategory(TitledContent):
    """A named, ordered group of courses, declared in the content repo."""

    # SchemaContentTypes gains COURSE_CATEGORIES in a later batch of this work,
    # which lands the matching pydantic schema. A StrEnum member compares equal
    # to its value, so this literal already matches what that member will be.
    CONTENT_TYPE = "COURSE_CATEGORIES"

    order = models.PositiveIntegerField(default=0)
    show_on_dashboard = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"], name="unique_course_category_slug_per_site"
            )
        ]

    def __str__(self) -> str:
        return self.title


class CourseAudience(models.TextChoices):
    """Who may see an organisation course."""

    ORGANISATION_LEARNERS = "organisation_learners", _("Organisation learners")
    PUBLIC = "public", _("Public")


class Course(MarkdownContent, TitledContent):
    """Course - contains an ordered list of child content."""

    CONTENT_TYPE = SchemaContentTypes.COURSE

    # Per-instance memos, set on first use; see collection_items().
    _live_collection_items_cache: tuple[object, list[ContentCollectionItem]]
    _viewable_collection_items_cache: tuple[object, list[ContentCollectionItem]]

    categories = models.ManyToManyField(
        "freedom_ls_content_engine.CourseCategory",
        blank=True,
        related_name="courses",
    )
    dashboard_category = models.ForeignKey(
        "freedom_ls_content_engine.CourseCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="dashboard_courses",
    )
    # Which organisations the course belongs to. Empty means the course is
    # not an organisation course and `audience` has no effect.
    organisations = models.ManyToManyField(
        "freedom_ls_organisations.Organisation", blank=True, related_name="courses"
    )
    # Organisations an owning organisation has shared the course with. Their
    # educators list, preview and register for it as the owners' do. Only
    # meaningful on an organisation course; the loader rejects it otherwise.
    shared_with = models.ManyToManyField(
        "freedom_ls_organisations.Organisation",
        blank=True,
        related_name="shared_courses",
    )
    audience = models.CharField(
        max_length=32,
        choices=CourseAudience.choices,
        default=CourseAudience.ORGANISATION_LEARNERS,
    )
    # BACKEND-PRIVATE: no view, template, or utility may read or branch on access_config
    # directly. All access decisions are made exclusively by the active course-access backend
    # (settings.COURSE_ACCESS_BACKEND). Callers use the backend's CourseAccessDecision fields
    # (can_self_register, can_access_content, cta_label, cta_url) — never this raw config.
    # The single exception is the content loader, which reads the application_form key to bind
    # the foreign key below; it decides nothing, and no other core code may follow suit.
    access_config = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Opaque per-course access configuration. Interpreted ONLY by the active "
            "course-access backend (settings.COURSE_ACCESS_BACKEND); core never reads or "
            "branches on its contents. The default backend stores {'access_type': ...}."
        ),
    )
    # Written by the loader from the `application_form:` path in course.md's access_config.
    # SET_NULL rather than PROTECT: unpublishing a form should not make the
    # course it gated unloadable.
    application_form = models.ForeignKey(
        "freedom_ls_form_engine.Form",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="application_courses",
    )
    icon = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text=_(
            "Semantic icon name (e.g. 'notes') or a literal glyph name "
            "(e.g. 'drone'). Empty means render the default 'course' icon."
        ),
    )
    icon_fallback = models.CharField(
        max_length=80,
        blank=True,
        default="",
        help_text=_(
            "Optional '<iconset>:<glyph>' reference, used only when 'icon' "
            "is a literal glyph that does not resolve in the active icon set."
        ),
    )
    accent_slot = models.PositiveSmallIntegerField(default=0, editable=False)
    learning_outcomes = ArrayField(
        models.CharField(max_length=255),
        blank=True,
        default=list,
        help_text=_(
            "Ordered list of 'what you'll learn' outcomes. Empty hides the section."
        ),
    )
    difficulty = models.CharField(
        max_length=20,
        blank=True,
        default="",
        choices=DifficultyLevel.choices,
    )
    visibility = models.CharField(
        max_length=20,
        choices=CourseVisibility.choices,
        default=CourseVisibility.PUBLISHED,
        db_index=True,
    )
    table_of_contents_in_development = models.BooleanField(default=False)
    estimated_duration = models.DurationField(null=True, blank=True)
    time_limit_days = models.PositiveIntegerField(null=True, blank=True)
    price_kind = models.CharField(
        max_length=20,
        blank=True,
        default="",
        choices=PriceKind.choices,
        help_text=_("Empty means the course has no price."),
    )
    price_amount = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True
    )
    price_sale_amount = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True
    )
    price_sale_ends_on = models.DateField(null=True, blank=True)
    price_low_amount = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True
    )
    price_high_amount = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True
    )
    price_currency = models.CharField(max_length=3, blank=True, default="")
    price_tax_note = models.CharField(max_length=100, blank=True, default="")
    items = GenericRelation(
        "ContentCollectionItem",
        content_type_field="collection_type",
        object_id_field="collection_id",
        related_query_name="course",
    )

    class Meta:
        ordering = ["title", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"], name="unique_course_slug_per_site"
            ),
            _course_price_constraint(),
        ]
        permissions = [
            (
                "view_course_questions",
                "Can view a course's quiz questions, options and correct answers",
            )
        ]

    @property
    def accent_slot_key(self) -> str:
        """Palette slot key (e.g. ``"1"``) for this course's accent.

        Used as the suffix in the ``course-accent-<key>`` /
        ``course-progress-<key>`` component classes. It is a slot key, not a
        semantic UI role — see :mod:`freedom_ls.content_engine.course_accent`.
        """
        return PALETTE[self.accent_slot]

    def display_estimated_duration(self) -> str:
        """Human, coarse duration like '~2 hours' / '~45 min' / '~1 hour 30 min'. '' when unset."""
        # Treat both None and a zero timedelta as "unset" (a zero timedelta is
        # falsy, but be explicit so a stored 0 doesn't render a bare "~").
        if not self.estimated_duration or not self.estimated_duration.total_seconds():
            return ""
        total_minutes = round(self.estimated_duration.total_seconds() / 60)
        hours, minutes = divmod(total_minutes, 60)
        parts: list[str] = []
        if hours:
            parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if minutes:
            parts.append(f"{minutes} min")
        return "~" + " ".join(parts) if parts else ""

    def display_time_limit(self) -> str:
        """The authored time limit as a whole-day count like '90 days'. '' when unset."""
        if self.time_limit_days is None:
            return ""
        return f"{self.time_limit_days} day{'' if self.time_limit_days == 1 else 's'}"

    def iso_estimated_duration(self) -> str:
        """ISO-8601 duration string (e.g. 'PT1H30M'). Returns '' when unset, zero,
        or under half a minute (which would otherwise round to a bare, invalid 'PT')."""
        # Round to whole minutes the same way display_estimated_duration does, so
        # the human label and the machine-readable duration never disagree.
        if not self.estimated_duration:
            return ""
        total_minutes = round(self.estimated_duration.total_seconds() / 60)
        if total_minutes == 0:
            return ""
        hours, minutes = divmod(total_minutes, 60)
        parts: list[str] = ["PT"]
        if hours:
            parts.append(f"{hours}H")
        if minutes:
            parts.append(f"{minutes}M")
        return "".join(parts)

    def save(self, *args, **kwargs):
        if self._state.adding:
            self._set_site_from_request()
            self.accent_slot = Course.objects.filter(
                site_id=self.site_id
            ).count() % len(PALETTE)
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        # Local import to avoid circular imports during app loading.
        from freedom_ls.content_engine.icon_validation import (
            validate_course_icon_fields,
        )

        validate_course_icon_fields(self.icon, self.icon_fallback)

        # Local import: prices.py must not be imported at module level here,
        # since it is also imported by schema.py, which this module's callers
        # load during app setup.
        from freedom_ls.content_engine.config import config
        from freedom_ls.content_engine.prices import (
            KIND_FIELDS,
            PriceError,
            price_errors,
        )

        if self.price_kind:
            uses_currency = "currency" in KIND_FIELDS[self.price_kind][1]
            if uses_currency and not self.price_currency:
                self.price_currency = config.DEFAULT_CURRENCY or ""
            errors = price_errors(
                self.price_kind,
                amount=self.price_amount,
                sale_amount=self.price_sale_amount,
                sale_ends_on=self.price_sale_ends_on,
                low_amount=self.price_low_amount,
                high_amount=self.price_high_amount,
                currency=self.price_currency,
                tax_note=self.price_tax_note,
            )
            if uses_currency and not self.price_currency:
                errors.setdefault(
                    "currency",
                    PriceError(
                        "Set a currency, or set DEFAULT_CURRENCY.",
                        code="currency_missing",
                    ),
                )
            if errors:
                raise ValidationError(
                    {
                        f"price_{field}": ValidationError(
                            str(message), code=message.code
                        )
                        for field, message in errors.items()
                    }
                )
        elif (
            any(
                value is not None
                for value in (
                    self.price_amount,
                    self.price_sale_amount,
                    self.price_sale_ends_on,
                    self.price_low_amount,
                    self.price_high_amount,
                )
            )
            or self.price_currency
            or self.price_tax_note
        ):
            raise ValidationError(
                {
                    "price_kind": ValidationError(
                        "Choose a price kind, or clear the price fields.",
                        code="price_kind_missing",
                    )
                }
            )

    def single_organisation(self) -> Organisation | None:
        """The one organisation this course belongs to, or None.

        None for a course with no organisation or with several, and for the
        site's default organisation: it stands for the site itself, which the
        page chrome already brands, so no surface names it again. Reads the
        prefetched organisations when a caller supplied them and issues one
        query otherwise.
        """
        organisations = list(self.organisations.all())
        if len(organisations) != 1 or organisations[0].is_default:
            return None
        return organisations[0]

    def shared_by(self, organisation: Organisation) -> str | None:
        """The names of the owning organisations other than `organisation`,
        comma-separated and sorted, or None when `organisation` owns the
        course or no organisation does. The site's default organisation is
        never named, for the reason ``single_organisation`` gives. Reads the
        prefetched organisations when a caller supplied them.
        """
        owners = list(self.organisations.all())
        if any(owner.pk == organisation.pk for owner in owners):
            return None
        names = sorted(owner.name for owner in owners if not owner.is_default)
        return ", ".join(names) or None

    def label_for(
        self, organisation: Organisation, *, mark_retired: bool = False
    ) -> str:
        """The title, followed by "(<owners>)" when ``shared_by`` names any:
        how a picker option, a filter choice or a dialog title reads. With
        ``mark_retired``, a retired course also ends in "(Retired)"."""
        owners = self.shared_by(organisation)
        label = f"{self.title} ({owners})" if owners else self.title
        if mark_retired and self.is_retired:
            return f"{label} (Retired)"
        return label

    def current_price(self) -> CoursePrice | None:
        """The price this course shows today, with an expired sale turned fixed.

        Reads only this instance's own columns, so it runs no queries. See
        ``CoursePrice`` in ``prices.py`` for why it, not this method, is what
        the component and the JSON-LD both render from.
        """
        # Local import: see the note above clean() for why prices.py cannot be
        # imported at module level here.
        from freedom_ls.content_engine.prices import CoursePrice

        if not self.price_kind:
            return None
        kind = PriceKind(self.price_kind)
        sale_over = (
            kind == PriceKind.DISCOUNTED
            and self.price_sale_ends_on is not None
            and timezone.localdate() > self.price_sale_ends_on
        )
        if sale_over:
            return CoursePrice(
                kind=PriceKind.FIXED,
                currency=self.price_currency,
                amount=self.price_amount,
                tax_note=self.price_tax_note,
            )
        return CoursePrice(
            kind=kind,
            currency=self.price_currency,
            amount=self.price_amount,
            sale_amount=self.price_sale_amount,
            sale_ends_on=self.price_sale_ends_on,
            low_amount=self.price_low_amount,
            high_amount=self.price_high_amount,
            tax_note=self.price_tax_note,
        )

    def collection_items(self) -> list[ContentCollectionItem]:
        """The ordered rows placing this course's children.

        Memoized per instance for the same reason children() is -- see its
        docstring for the request-scoped staleness contract. children() derives
        from this, so the two can never disagree about order.
        """
        if not hasattr(self, "_collection_items_cache"):
            items = list(self.items.prefetch_related("child"))
            parts = [item.child for item in items if isinstance(item.child, CoursePart)]
            # The first part asked for its items loads them for all of these, and a
            # course nobody walks into its parts pays for none.
            for part in parts:
                part._sibling_parts = parts
            self._collection_items_cache = items
        return self._collection_items_cache

    def collection_items_flat(
        self, include_retired: bool = False
    ) -> list[ContentCollectionItem]:
        """Get a flattened list of all collection items in the course.

        Includes CourseParts' own rows and their nested rows in order. A child
        a content save retired is left out, and so is everything under a
        retired part, unless `include_retired` is true.
        """
        flattened = []
        own = (
            self.collection_items() if include_retired else live_collection_items(self)
        )
        for item in own:
            flattened.append(item)
            child = item.child
            if isinstance(child, CoursePart):
                flattened.extend(
                    child.collection_items()
                    if include_retired
                    else live_collection_items(child)
                )
        return flattened

    def viewable_collection_items(
        self, include_retired: bool = False
    ) -> list[ContentCollectionItem]:
        """Return ordered list of all viewable collection items (no CoursePart sentinels).

        The live list is memoized per instance, keyed on the live items of this course
        and of each part in it, so adding, removing, reloading or retiring items on the
        same instance walks afresh instead of serving the memo."""
        if include_retired:
            return self._walk_viewable(include_retired=True)
        own = live_collection_items(self)
        key: list[int] = [id(item) for item in own]
        for item in own:
            child = item._state.fields_cache.get("child") or item.child
            if isinstance(child, CoursePart):
                key.append(-1)
                key.extend(id(part_item) for part_item in live_collection_items(child))
        memo = getattr(self, "_viewable_collection_items_cache", None)
        if memo is None or memo[0] != key:
            memo = (key, self._walk_viewable(include_retired=False))
            self._viewable_collection_items_cache = memo
        return list(memo[1])

    def _walk_viewable(self, *, include_retired: bool) -> list[ContentCollectionItem]:
        viewable = []
        own = (
            self.collection_items() if include_retired else live_collection_items(self)
        )
        for item in own:
            child = item.child
            if not isinstance(child, CoursePart):
                viewable.append(item)
                continue
            part_items = (
                child.collection_items()
                if include_retired
                else live_collection_items(child)
            )
            viewable.extend(
                part_item
                for part_item in part_items
                if not isinstance(part_item.child, CoursePart)
            )
        return viewable

    def children(self):
        """Return ordered list of child content items.

        Memoized per instance: the player chrome walks this tree several times
        per request (viewable_items, course index, breadcrumb part lookup,
        status), all on the same Course instance from get_object_or_404, so
        caching keeps it to one items query plus one query per child content
        type for the whole request. The cache lives on the instance, so a new
        request (new instance) re-fetches. prefetch_related batches the
        generic-FK ``child`` resolution into one query per content type instead
        of one per item.

        Request-scoped contract: mutating ``items`` after ``children()`` has
        been called and re-reading on the same instance returns stale data; no
        current path does this.
        """
        if not hasattr(self, "_children_cache"):
            self._children_cache = [item.child for item in self.collection_items()]
        return self._children_cache

    def children_flat(self) -> list:
        """Get a flattened list of all content items in the course.

        Includes CourseParts and their nested children in order.
        """
        return [item.child for item in self.collection_items_flat()]

    def viewable_items(self, include_retired: bool = False) -> list:
        """Return ordered list of all viewable child content items (no CoursePart sentinels)."""
        return [item.child for item in self.viewable_collection_items(include_retired)]

    def lesson_count(self) -> int:
        """Viewable children that are lessons: every child except a form,
        which is an assessment and is counted by includes_assessments()."""
        return sum(1 for child in self.viewable_items() if not _is_form(child))

    def includes_assessments(self) -> bool:
        return any(_is_form(child) for child in self.viewable_items())

    def __str__(self):
        return self.title


class CoursePart(TitledContent):
    """CoursePart - a chapter or section within a course, contains an ordered list of child content."""

    CONTENT_TYPE = SchemaContentTypes.COURSE_PART

    # Per-instance memos, set on first use; see collection_items().
    _live_collection_items_cache: tuple[object, list[ContentCollectionItem]]
    _sibling_parts: list[CoursePart]

    category = models.CharField(max_length=200, blank=True, default="")
    presence_timeout_seconds = models.PositiveIntegerField(null=True, blank=True)
    presence_warning_seconds = models.PositiveIntegerField(null=True, blank=True)
    presence_exit = models.CharField(  # noqa: DJ001
        max_length=20, choices=PresenceExit.choices, null=True, blank=True
    )
    minimum_learning_minutes = models.PositiveIntegerField(null=True, blank=True)
    minimum_learning_estimated = models.BooleanField(default=False)
    items = GenericRelation(
        "ContentCollectionItem",
        content_type_field="collection_type",
        object_id_field="collection_id",
        related_query_name="course_part",
    )
    testing_questions: models.ManyToManyField[FormQuestion, FormQuestionCoursePart] = (
        models.ManyToManyField(
            "freedom_ls_form_engine.FormQuestion",
            through="FormQuestionCoursePart",
            blank=True,
            related_name="course_parts",
        )
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "slug"], name="unique_course_part_slug_per_site"
            )
        ]

    def collection_items(self) -> list[ContentCollectionItem]:
        """The ordered rows placing this part's children.

        Memoized per instance for the same reason children() is -- see its
        docstring for the request-scoped staleness contract. children() derives
        from this, so the two can never disagree about order.
        """
        if not hasattr(self, "_collection_items_cache"):
            siblings = getattr(self, "_sibling_parts", None)
            if siblings is None:
                self._collection_items_cache = list(
                    self.items.prefetch_related("child")
                )
            else:
                _load_part_collection_items(siblings)
        return self._collection_items_cache

    def children(self):
        """Return ordered list of child content items.

        Memoized per instance, like Course.children: the player chrome walks
        each part's children several times per request on the same instance, so
        caching keeps it to one items query plus one query per child content
        type. See Course.children for the request-scoped staleness contract.
        """
        if not hasattr(self, "_children_cache"):
            self._children_cache = [item.child for item in self.collection_items()]
        return self._children_cache

    def __str__(self):
        return self.title


class ContentCollectionItem(SiteAwareModel, TimestampedModel):
    """Through model for Course/CoursePart children: one placement, with its order and content default."""

    # Generic foreign key to Course or CoursePart
    collection_type = models.ForeignKey(
        DjangoContentType,
        on_delete=models.CASCADE,
        related_name="items",
        # null=True,
        # blank=True,
    )
    collection_id = models.UUIDField()
    collection = GenericForeignKey("collection_type", "collection_id")

    # Generic foreign key to any content type
    child_type = models.ForeignKey(
        DjangoContentType, on_delete=models.CASCADE, related_name="child_items"
    )
    child_id = models.UUIDField()
    child = GenericForeignKey("child_type", "child_id")

    order = models.PositiveIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    due_time = models.TimeField(null=True, blank=True)
    due_days_after_registration = models.PositiveIntegerField(null=True, blank=True)
    no_due_date = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]
        indexes = [
            models.Index(
                fields=["collection_type", "collection_id"], name="cci_collection_idx"
            ),
            models.Index(fields=["child_type", "child_id"], name="cci_child_idx"),
        ]

    def __str__(self):
        collection_title = self.collection.title if self.collection else "Unknown"
        return f"{collection_title} - {self.child} (order={self.order})"


class CoursePartChildDueDate(SiteAwareModel):
    """The due date one part placement gives one child of its part. A part's own rows are
    shared by every course that places the part, so a value that differs per course lives
    here, keyed by the course's placement of the part."""

    part_collection_item = models.ForeignKey(
        ContentCollectionItem, on_delete=models.CASCADE, related_name="child_due_dates"
    )
    collection_item = models.ForeignKey(
        ContentCollectionItem, on_delete=models.CASCADE, related_name="+"
    )
    due_date = models.DateField(null=True, blank=True)
    due_time = models.TimeField(null=True, blank=True)
    due_days_after_registration = models.PositiveIntegerField(null=True, blank=True)
    no_due_date = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["part_collection_item", "collection_item"],
                name="cpcdd_one_value_per_child",
            )
        ]

    def __str__(self) -> str:
        return f"Due date for {self.collection_item}"


class CourseReferencePart(SiteAwareModel):
    """A part a course offers as reference material. The part is an ordinary CoursePart;
    this row, not a ContentCollectionItem, attaches it, so it never counts toward what a
    learner must complete."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="reference_parts"
    )
    course_part = models.ForeignKey(
        CoursePart, on_delete=models.CASCADE, related_name="+"
    )
    order = models.PositiveIntegerField()

    class Meta:
        ordering = ["order"]
        constraints = [
            # Both foreign keys already pin the site, so it is not part of the constraint.
            models.UniqueConstraint(
                fields=["course", "course_part"],
                name="one_reference_part_per_course_part",
            )
        ]

    def __str__(self) -> str:
        return f"{self.course_part} as reference in {self.course}"


def prefetch_collection_items(collections: Iterable[Course | CoursePart]) -> None:
    """Fill each collection's collection_items() memo, and its nested parts', in
    one query per nesting level plus one per child content type, instead of a
    query per collection.

    A collection whose memo is already set is left alone. Every collection
    passed in ends up with a memo, an empty list when it has no items. The
    parts found among the children are the instances the items hold, so the
    memos land on the objects a later traversal reads.
    """
    pending = [c for c in collections if not hasattr(c, "_collection_items_cache")]
    while pending:
        by_content_type: dict[int, dict[object, Course | CoursePart]] = defaultdict(
            dict
        )
        for collection in pending:
            content_type = DjangoContentType.objects.get_for_model(collection)
            by_content_type[content_type.pk][collection.pk] = collection

        match = Q()
        for content_type_id, collections_by_pk in by_content_type.items():
            match |= Q(
                collection_type_id=content_type_id,
                collection_id__in=list(collections_by_pk),
            )

        items_by_collection: dict[tuple[int, object], list[ContentCollectionItem]] = (
            defaultdict(list)
        )
        for item in ContentCollectionItem.objects.filter(match).prefetch_related(
            "child"
        ):
            items_by_collection[(item.collection_type_id, item.collection_id)].append(
                item
            )

        next_pending: list[Course | CoursePart] = []
        for content_type_id, collections_by_pk in by_content_type.items():
            for pk, collection in collections_by_pk.items():
                items = items_by_collection.get((content_type_id, pk), [])
                collection._collection_items_cache = items
                next_pending.extend(
                    item.child
                    for item in items
                    if isinstance(item.child, CoursePart)
                    and not hasattr(item.child, "_collection_items_cache")
                )
        pending = next_pending
