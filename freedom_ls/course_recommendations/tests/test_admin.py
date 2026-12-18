import pytest

from django.contrib import admin

from freedom_ls.course_recommendations.admin import RecommendedCourseAdmin
from freedom_ls.course_recommendations.factories import RecommendedCourseFactory
from freedom_ls.course_recommendations.models import RecommendedCourse


@pytest.mark.django_db
def test_a_recommendation_names_the_user_without_their_email(mock_site_context):
    recommendation = RecommendedCourseFactory(
        user__first_name="Ann", user__last_name="Lee"
    )
    model_admin = RecommendedCourseAdmin(RecommendedCourse, admin.site)

    label = model_admin.audit_target_label(recommendation)

    assert ("Ann Lee" in label, recommendation.user.email in label) == (True, False)
