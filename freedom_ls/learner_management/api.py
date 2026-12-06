from rest_framework import serializers

from freedom_ls.accounts.api import user_fields
from freedom_ls.api.filters import UpdatedSinceFilterSet
from freedom_ls.api.routers import router
from freedom_ls.api.scopes import ApiScope
from freedom_ls.api.viewsets import ReadOnlyApiViewSet

from .models import CohortCourseRegistration, LearnerCourseRegistration


class LearnerCourseRegistrationApiSerializer(serializers.ModelSerializer):
    # Declared with their types so the OpenAPI schema types them.
    course_id = serializers.UUIDField(read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    user_id, user_email, user_first_name, user_last_name = user_fields("learner.user")
    organisation_id = serializers.UUIDField(
        source="learner.organisation.id", read_only=True
    )
    organisation_name = serializers.CharField(
        source="learner.organisation.name", read_only=True
    )

    previous_learner_registration_id = serializers.UUIDField(
        read_only=True, allow_null=True
    )
    previous_cohort_registration_id = serializers.UUIDField(
        read_only=True, allow_null=True
    )

    class Meta:
        model = LearnerCourseRegistration
        fields = (
            "id",
            "course_id",
            "course_title",
            "user_id",
            "user_email",
            "user_first_name",
            "user_last_name",
            "organisation_id",
            "organisation_name",
            "self_registered",
            "is_active",
            "start_reason",
            "superseded_at",
            "previous_learner_registration_id",
            "previous_cohort_registration_id",
            "registered_at",
            "updated_at",
        )
        read_only_fields = fields


class LearnerCourseRegistrationFilterSet(UpdatedSinceFilterSet):
    class Meta:
        model = LearnerCourseRegistration
        fields: list[str] = []


class LearnerCourseRegistrationApiViewSet(ReadOnlyApiViewSet):
    filterset_class = LearnerCourseRegistrationFilterSet
    required_scope = ApiScope.REGISTRATIONS_AND_PROGRESS
    serializer_class = LearnerCourseRegistrationApiSerializer
    # The base manager crosses sites; the base viewset's filter_queryset
    # narrows every lookup to the key's site.
    queryset = LearnerCourseRegistration._base_manager.select_related(
        "course", "learner__user", "learner__organisation"
    )


router.register(
    "learner-course-registrations",
    LearnerCourseRegistrationApiViewSet,
    basename="learner_course_registration",
)


class CohortCourseRegistrationApiSerializer(serializers.ModelSerializer):
    course_id = serializers.UUIDField(read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    cohort_id = serializers.UUIDField(read_only=True)
    cohort_name = serializers.CharField(source="cohort.name", read_only=True)

    class Meta:
        model = CohortCourseRegistration
        fields = (
            "id",
            "course_id",
            "course_title",
            "cohort_id",
            "cohort_name",
            "is_active",
            "registered_at",
            "updated_at",
        )
        read_only_fields = fields


class CohortCourseRegistrationFilterSet(UpdatedSinceFilterSet):
    class Meta:
        model = CohortCourseRegistration
        fields: list[str] = []


class CohortCourseRegistrationApiViewSet(ReadOnlyApiViewSet):
    filterset_class = CohortCourseRegistrationFilterSet
    required_scope = ApiScope.REGISTRATIONS_AND_PROGRESS
    serializer_class = CohortCourseRegistrationApiSerializer
    # The base manager crosses sites; the base viewset's filter_queryset
    # narrows every lookup to the key's site.
    queryset = CohortCourseRegistration._base_manager.select_related("course", "cohort")


router.register(
    "cohort-course-registrations",
    CohortCourseRegistrationApiViewSet,
    basename="cohort_course_registration",
)
