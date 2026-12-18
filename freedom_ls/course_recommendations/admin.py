from django.contrib import admin

from freedom_ls.course_recommendations.forms import RecommendedCourseAdminForm
from freedom_ls.course_recommendations.models import RecommendedCourse
from freedom_ls.site_aware_models.admin import SiteAwareModelAdmin


@admin.register(RecommendedCourse)
class RecommendedCourseAdmin(SiteAwareModelAdmin):
    audit_value_fields = ("course",)
    form = RecommendedCourseAdminForm
    list_display = ["user", "course", "created_at"]
    search_fields = ["user__email", "course__title"]
    list_filter: list[str | type[admin.SimpleListFilter]] = ["created_at"]
    readonly_fields = ["created_at"]
    exclude = ["site"]

    def audit_target_label(self, obj: RecommendedCourse) -> str:
        """Names the user as every other user entry does, not by email."""
        return f"Course recommendation for {obj.user.display_name}: {obj.course.title}"
