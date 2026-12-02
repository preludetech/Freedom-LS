from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import TYPE_CHECKING, Self

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from freedom_ls.audit_log.models import REASON_LENGTH
from freedom_ls.panel_framework.models import RunStatus
from freedom_ls.site_aware_models.models import SiteAwareModel, TimestampedModel

User = get_user_model()


def _relations_are_set(instance: models.Model, *field_names: str) -> bool:
    """Whether every named foreign key on ``instance`` resolves.

    An unset one means the form already holds a field-level error for it -- an
    invalid choice in an admin inline, say. Callers return early on False so
    that error surfaces instead of a RelatedObjectDoesNotExist crash out of
    clean().
    """
    try:
        for field_name in field_names:
            getattr(instance, field_name)
    except ObjectDoesNotExist:
        return False
    return True


def _is_new_or_reactivated(
    registration: LearnerCourseRegistration | CohortCourseRegistration,
) -> bool:
    """Whether this save creates the registration or switches an inactive one
    on: the two writes the open-to check guards. An edit that leaves an active
    row active, or deactivates it, is not checked, so a course that later
    gained organisations never locks the registrations made before it did.
    """
    if registration._state.adding:
        return True
    if not registration.is_active:
        return False
    return (
        not type(registration)
        ._base_manager.filter(pk=registration.pk, is_active=True)
        .exists()
    )


if TYPE_CHECKING:
    from django.db.models.base import ModelBase

    # The mixin calls Model.from_db and save through super(), so the type
    # checker is handed Model as its base. At runtime it is a plain mixin and
    # super() reaches the concrete model's methods through the MRO.
    _MixinBase = models.Model
else:
    _MixinBase = object


class LoadedIsActiveMixin(_MixinBase):
    """Remember the is_active a row was loaded with, or last saved.

    A save compares it with the new value to tell a flip from a no-op without a
    second query. None for a row built in memory or loaded with is_active deferred.
    """

    is_active: bool
    loaded_is_active: bool | None = None

    @classmethod
    def from_db(
        cls,
        db: str | None,
        field_names: Collection[str],
        values: Collection[object],
    ) -> Self:
        instance = super().from_db(db, field_names, values)
        loaded = dict(zip(field_names, values, strict=False))
        if "is_active" in loaded:
            instance.loaded_is_active = bool(loaded["is_active"])
        return instance

    def save(
        self,
        *,
        force_insert: bool | tuple[ModelBase, ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        fields = None if update_fields is None else frozenset(update_fields)
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=fields,
        )
        # After the save, so every post_save receiver compared against the
        # loaded value; a second save of this instance then compares against
        # what this one wrote. A save that left is_active out wrote nothing.
        if fields is None or "is_active" in fields:
            self.loaded_is_active = self.is_active

    def _writes_is_active(self, update_fields: frozenset[str] | None) -> bool:
        """A save that leaves is_active out of update_fields decides nothing,
        whatever a stale instance holds."""
        return update_fields is None or "is_active" in update_fields

    def flipped_on(self, update_fields: frozenset[str] | None = None) -> bool:
        """Whether the save in progress turned is_active on. For post_save receivers."""
        return (
            self._writes_is_active(update_fields)
            and self.loaded_is_active is False
            and self.is_active
        )

    def flipped_off(self, update_fields: frozenset[str] | None = None) -> bool:
        """Whether the save in progress turned is_active off. For post_save receivers."""
        return (
            self._writes_is_active(update_fields)
            and self.loaded_is_active is True
            and not self.is_active
        )


class UpdatedAtInUpdateFieldsMixin(_MixinBase):
    """Keep updated_at moving on partial saves."""

    def save(
        self,
        *,
        force_insert: bool | tuple[ModelBase, ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        # Every is_active writer saves with update_fields=["is_active"], which
        # skips auto_now; the stamp rides along so a deactivation is visible
        # to anyone syncing on updated_at. An empty update_fields means "write
        # nothing" and is left alone.
        fields = None if update_fields is None else frozenset(update_fields)
        if fields:
            fields = fields | {"updated_at"}
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=fields,
        )


class Cohort(LoadedIsActiveMixin, SiteAwareModel, TimestampedModel):
    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation",
        on_delete=models.PROTECT,
    )
    name = models.CharField(_("name"), max_length=150)
    is_active = models.BooleanField(_("active"), default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "organisation", "name"],
                name="unique_cohort_name_per_organisation",
            )
        ]
        permissions = [("download_cohort_report", "Can download cohort report")]

    def __str__(self):
        return self.name


class Learner(LoadedIsActiveMixin, SiteAwareModel):
    """A user's association with an organisation for enrolment purposes.

    A user may hold a Learner row in more than one organisation. Enrolment
    records (CohortMembership, LearnerCourseRegistration) hang off Learner
    rather than User, so an enrolment with no organisation association
    cannot be represented.

    Self-service registration on the default organisation reactivates a
    deactivated learner rather than refusing it: registering again is treated as
    a live signal of re-association, so ensure_learner overwrites
    is_active=False instead of erroring on it.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation", on_delete=models.PROTECT
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "user", "organisation"],
                name="unique_learner_per_organisation",
            )
        ]
        permissions = [("bulk_manage_learners", "Can bulk manage learners")]

    def __str__(self) -> str:
        return f"{self.user} - {self.organisation}"


class StaffMember(SiteAwareModel):
    """A user who helps run an organisation's learners, whether or not they teach.

    The counterpart of Learner, and independent of it: a user may hold both
    a StaffMember and a Learner row in the same organisation. This
    is the gate can() checks before an organisation- or cohort-level role
    assignment counts -- deactivating a row here suspends every grant it
    covers without touching the role assignments themselves, and
    reactivating it restores them exactly as they were.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation", on_delete=models.PROTECT
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["site", "user", "organisation"],
                name="unique_staff_member_per_organisation",
            )
        ]
        permissions = [
            ("view_organisation_staff", "Can view the organisation's staff"),
            (
                "view_organisation_staff_roles",
                "Can view the organisation's staff and their roles",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} - {self.organisation}"


class CohortMembership(SiteAwareModel, TimestampedModel):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE)
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "cohort"],
                name="unique_learner_cohort_membership",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if not _relations_are_set(self, "learner", "cohort"):
            return
        if self.learner.organisation_id != self.cohort.organisation_id:
            raise ValidationError(
                "Learner and cohort must belong to the same organisation."
            )

    def __str__(self):
        return f"{self.learner} - {self.cohort}"


class RunStartReason(models.TextChoices):
    """How a run of a course began. The column is wide enough for further
    reasons."""

    REGISTERED = "registered", _("Registered")
    RESTARTED = "restarted", _("Staff restart")


class LearnerCourseRegistration(
    UpdatedAtInUpdateFieldsMixin, LoadedIsActiveMixin, SiteAwareModel
):
    """Individual learner registration for a course."""

    course = models.ForeignKey(
        "freedom_ls_content_engine.Course",
        on_delete=models.PROTECT,
        related_name="learner_registrations",
    )
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
    # False for registrations made before this field existed, whoever made them.
    self_registered = models.BooleanField(
        default=False,
        help_text="The learner registered themselves rather than being registered by staff.",
    )
    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    start_reason = models.CharField(
        max_length=20, choices=RunStartReason.choices, default=RunStartReason.REGISTERED
    )
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    restart_reason = models.CharField(max_length=REASON_LENGTH, blank=True)
    # The run this one replaced, when that run was an individual registration.
    previous_learner_registration = models.OneToOneField(
        "self",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
        related_name="superseded_by",
    )
    # The run this one replaced, when that run came through a cohort.
    previous_cohort_registration = models.ForeignKey(
        "CohortCourseRegistration",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
        related_name="restart_registrations",
    )
    # Set once a restart has followed this registration.
    superseded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["site", "updated_at", "id"], name="lm_learner_reg_site_upd_idx"
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "learner", "course"],
                condition=models.Q(superseded_at__isnull=True),
                name="unique_learner_course_registration",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        start_reason="registered",
                        previous_learner_registration__isnull=True,
                        previous_cohort_registration__isnull=True,
                    )
                    | (
                        models.Q(start_reason="restarted")
                        & ~models.Q(restart_reason="")
                        & (
                            models.Q(
                                previous_learner_registration__isnull=False,
                                previous_cohort_registration__isnull=True,
                            )
                            | models.Q(
                                previous_learner_registration__isnull=True,
                                previous_cohort_registration__isnull=False,
                            )
                        )
                    )
                ),
                name="registration_previous_link_matches_start_reason",
            ),
            models.UniqueConstraint(
                fields=["learner", "previous_cohort_registration"],
                condition=models.Q(previous_cohort_registration__isnull=False),
                name="unique_learner_previous_cohort_registration",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if not _relations_are_set(self, "learner", "course"):
            return
        if _is_new_or_reactivated(self):
            from freedom_ls.learner_management.queries import validate_course_open_to

            validate_course_open_to(self.course, self.learner.organisation)

    def __str__(self):
        return f"{self.learner} - {self.course}"


class CohortCourseRegistration(
    UpdatedAtInUpdateFieldsMixin, LoadedIsActiveMixin, SiteAwareModel
):
    """Cohort-wide registration for a course."""

    course = models.ForeignKey(
        "freedom_ls_content_engine.Course",
        on_delete=models.PROTECT,
        related_name="cohort_registrations",
    )
    cohort = models.ForeignKey(
        Cohort, on_delete=models.CASCADE, related_name="course_registrations"
    )
    is_active = models.BooleanField(default=True)
    registered_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["site", "updated_at", "id"], name="lm_cohort_reg_site_upd_idx"
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "course", "cohort"],
                name="unique_cohort_course_registration",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if not _relations_are_set(self, "cohort", "course"):
            return
        if _is_new_or_reactivated(self):
            from freedom_ls.learner_management.queries import validate_course_open_to

            validate_course_open_to(self.course, self.cohort.organisation)

    def __str__(self):
        return f"{self.cohort} - {self.course}"


class ImportStatus(models.TextChoices):
    """The lifecycle of a `LearnerImport`: the `RunStatus` values, preceded by
    the stage where the file is parsed and previewed but not yet confirmed."""

    PREVIEWED = "previewed", _("Previewed")
    QUEUED = RunStatus.QUEUED.value, RunStatus.QUEUED.label
    RUNNING = RunStatus.RUNNING.value, RunStatus.RUNNING.label
    DONE = RunStatus.DONE.value, RunStatus.DONE.label
    FAILED = RunStatus.FAILED.value, RunStatus.FAILED.label


class ImportLabel(models.TextChoices):
    """What an import row gets, from the outcome of adding that address."""

    NEW_ACCOUNT = "new_account", _("New account")
    JOINED = "joined", _("Joined the organisation")
    REACTIVATED = "reactivated", _("Reactivated")
    ADDED_TO_COHORT = "added_to_cohort", _("Added to the cohort")
    ALREADY_MEMBER = "already_member", _("Already a member")
    ERROR = "error", _("Error")


class LearnerImport(SiteAwareModel):
    """One uploaded CSV file of learners, from upload through preview to result.

    The file itself is not kept: its rows are stored as `LearnerImportRow`
    and only the file's name is recorded, for display.
    """

    organisation = models.ForeignKey(
        "freedom_ls_organisations.Organisation", on_delete=models.CASCADE
    )
    cohort = models.ForeignKey(
        Cohort, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    file_name = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20,
        choices=ImportStatus.choices,
        default=ImportStatus.PREVIEWED,
        db_index=True,
    )
    row_count = models.PositiveIntegerField(default=0)
    processed_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.file_name} ({self.status})"


class LearnerImportRow(SiteAwareModel):
    """One data line of a `LearnerImport`: the raw cells, the label it was
    given at preview, and the label it got when committed (null until then)."""

    learner_import = models.ForeignKey(
        LearnerImport, on_delete=models.CASCADE, related_name="rows"
    )
    line_number = models.PositiveIntegerField()
    email = models.TextField()
    first_name = models.TextField(blank=True, default="")
    last_name = models.TextField(blank=True, default="")
    cohort_name = models.TextField(blank=True, default="")
    preview_label = models.CharField(max_length=20, choices=ImportLabel.choices)
    preview_reason = models.CharField(max_length=255, blank=True, default="")
    # Null, not blank, until committed: a blank label would be a label.
    final_label = models.CharField(  # noqa: DJ001
        max_length=20, choices=ImportLabel.choices, null=True, blank=True
    )
    final_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["line_number"]
        indexes = [
            models.Index(
                fields=["learner_import", "line_number"],
                name="learnerimportrow_line_idx",
            )
        ]

    def __str__(self) -> str:
        return f"line {self.line_number}"
