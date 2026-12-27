from django.apps import AppConfig


class CourseAccessConfig(AppConfig):
    label = "freedom_ls_course_access"
    name = "freedom_ls.course_access"
    verbose_name = "Course access"

    def ready(self) -> None:
        from freedom_ls.base.setting_caches import clear_on_setting_change
        from freedom_ls.course_access import checks  # noqa: F401
        from freedom_ls.course_access.loader import get_course_access_backend

        clear_on_setting_change(get_course_access_backend, "COURSE_ACCESS_BACKEND")
