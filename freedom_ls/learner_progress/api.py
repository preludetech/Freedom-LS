from uuid import UUID

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field

from django.db.models import BooleanField, ExpressionWrapper
from rest_framework import serializers

from freedom_ls.accounts.api import user_fields
from freedom_ls.api.filters import UpdatedSinceFilterSet
from freedom_ls.api.routers import router
from freedom_ls.api.scopes import ApiScope
from freedom_ls.api.viewsets import ReadOnlyApiViewSet
from freedom_ls.learner_management.models import RunStartReason

from .models import CourseProgress
from .queries import earlier_run_expression

# Which kind of registration a progress record sits under.
REGISTRATION_KINDS = ["learner", "cohort"]


class CourseProgressApiSerializer(serializers.ModelSerializer):
    course_id = serializers.UUIDField(read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    registration_id = serializers.SerializerMethodField()
    registration_kind = serializers.SerializerMethodField()
    # Annotated by the viewset, so the list costs no query per record.
    is_current_run = serializers.BooleanField(read_only=True)
    start_reason = serializers.SerializerMethodField()
    previous_registration_id = serializers.SerializerMethodField()
    previous_registration_kind = serializers.SerializerMethodField()
    user_id, user_email, user_first_name, user_last_name = user_fields("learner.user")
    organisation_id = serializers.UUIDField(
        source="learner.organisation.id", read_only=True
    )
    organisation_name = serializers.CharField(
        source="learner.organisation.name", read_only=True
    )

    class Meta:
        model = CourseProgress
        fields = (
            "id",
            "course_id",
            "course_title",
            "registration_id",
            "registration_kind",
            "is_current_run",
            "start_reason",
            "previous_registration_id",
            "previous_registration_kind",
            "user_id",
            "user_email",
            "user_first_name",
            "user_last_name",
            "organisation_id",
            "organisation_name",
            "progress_percentage",
            "started_at",
            "last_accessed_time",
            "completed_time",
            "updated_at",
        )
        read_only_fields = fields

    # Exactly one of the two registration foreign keys is set; the database
    # check constraint course_progress_has_exactly_one_grant keeps it so.
    @extend_schema_field(OpenApiTypes.UUID)
    def get_registration_id(self, record: CourseProgress) -> UUID | None:
        if record.learner_registration_id is not None:
            return record.learner_registration_id
        return record.cohort_registration_id

    @extend_schema_field({"type": "string", "enum": REGISTRATION_KINDS})
    def get_registration_kind(self, record: CourseProgress) -> str:
        if record.learner_registration_id is not None:
            return "learner"
        return "cohort"

    # A record under a cohort registration was never restarted into: only an
    # individual registration carries a start reason.
    @extend_schema_field({"type": "string", "enum": [r.value for r in RunStartReason]})
    def get_start_reason(self, record: CourseProgress) -> str:
        if record.learner_registration is None:
            return RunStartReason.REGISTERED
        return record.learner_registration.start_reason

    @extend_schema_field(OpenApiTypes.UUID)
    def get_previous_registration_id(self, record: CourseProgress) -> UUID | None:
        registration = record.learner_registration
        if registration is None:
            return None
        if registration.previous_learner_registration_id is not None:
            return registration.previous_learner_registration_id
        return registration.previous_cohort_registration_id

    # A plain nullable string: a second inline enum over the same choices makes
    # the schema generator warn about two names for one choice set.
    @extend_schema_field({"type": "string", "nullable": True})
    def get_previous_registration_kind(self, record: CourseProgress) -> str | None:
        registration = record.learner_registration
        if registration is None:
            return None
        if registration.previous_learner_registration_id is not None:
            return "learner"
        if registration.previous_cohort_registration_id is not None:
            return "cohort"
        return None


class CourseProgressFilterSet(UpdatedSinceFilterSet):
    class Meta:
        model = CourseProgress
        fields: list[str] = []


class CourseProgressApiViewSet(ReadOnlyApiViewSet):
    filterset_class = CourseProgressFilterSet
    required_scope = ApiScope.REGISTRATIONS_AND_PROGRESS
    serializer_class = CourseProgressApiSerializer

    # The base manager crosses sites; the base viewset's filter_queryset
    # narrows every lookup to the key's site. The two registrations and
    # last_accessed_item are not joined: the serializer reads only the
    # registration ids, and nothing here reads the item. The individual
    # registration is joined for the run fields; is_current_run is annotated.
    queryset = CourseProgress._base_manager.select_related(
        "course", "learner__user", "learner__organisation", "learner_registration"
    ).annotate(
        is_current_run=ExpressionWrapper(
            ~earlier_run_expression(), output_field=BooleanField()
        )
    )


router.register("course-progress", CourseProgressApiViewSet, basename="course_progress")
