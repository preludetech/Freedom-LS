from django.apps import AppConfig


class CourseApplicationsConfig(AppConfig):
    label = "freedom_ls_course_applications"
    name = "freedom_ls.course_applications"
    verbose_name = "Course applications"

    def ready(self) -> None:
        # NOTE: application review will add its own signals here.
        from freedom_ls.course_applications import receivers  # noqa: F401
        from freedom_ls.course_applications.queries import (
            applied_to_another_organisation,
            sitting_belongs_to_a_non_draft_application,
        )
        from freedom_ls.form_engine.applicant_paths import register_applicant_path
        from freedom_ls.form_engine.sitting_locks import register_sitting_lock
        from freedom_ls.learner_management.account_uses import register_account_use

        register_sitting_lock(sitting_belongs_to_a_non_draft_application)
        register_account_use(applied_to_another_organisation)
        register_applicant_path(
            "course_application__anonymous_applicant", app=self.name
        )
