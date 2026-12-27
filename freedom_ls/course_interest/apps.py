from django.apps import AppConfig


class CourseInterestConfig(AppConfig):
    label = "freedom_ls_course_interest"
    name = "freedom_ls.course_interest"
    verbose_name = "Course interest"

    def ready(self) -> None:
        from freedom_ls.base.page_links import register_page_link
        from freedom_ls.content_engine.course_list_counts import (
            register_course_list_count,
        )

        register_page_link("express_interest", "course_interest:express_interest")
        register_course_list_count("Interest", "interests", app=self.name)
