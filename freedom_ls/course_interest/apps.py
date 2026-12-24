from django.apps import AppConfig


class CourseInterestConfig(AppConfig):
    label = "freedom_ls_course_interest"
    name = "freedom_ls.course_interest"
    verbose_name = "Course interest"

    def ready(self) -> None:
        from freedom_ls.base.page_links import register_page_link

        register_page_link("express_interest", "course_interest:express_interest")
