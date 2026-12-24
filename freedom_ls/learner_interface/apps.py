from django.apps import AppConfig


class LearnerInterfaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.learner_interface"
    label = "freedom_ls_learner_interface"
    verbose_name = "Learner interface"

    def ready(self) -> None:
        from freedom_ls.base.page_links import register_page_link
        from freedom_ls.learner_interface import checks, receivers  # noqa: F401

        register_page_link("dashboard", "learner_interface:dashboard")
        register_page_link("courses", "learner_interface:courses")
        register_page_link("course_detail", "learner_interface:course_detail")
        register_page_link("course_home", "learner_interface:course_home")
        register_page_link(
            "initiate_course_access", "learner_interface:initiate_course_access"
        )
