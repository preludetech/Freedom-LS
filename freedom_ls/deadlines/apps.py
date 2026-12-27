from django.apps import AppConfig


class DeadlinesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.deadlines"
    label = "freedom_ls_deadlines"
    verbose_name = "Deadlines"

    def ready(self) -> None:
        from freedom_ls.base.setting_caches import clear_on_setting_change
        from freedom_ls.content_engine.placement_report import register_report_noun
        from freedom_ls.deadlines import checks, signals  # noqa: F401
        from freedom_ls.deadlines.loader import get_deadline_policy

        clear_on_setting_change(get_deadline_policy, "DEADLINE_POLICY")

        register_report_noun(
            "freedom_ls_deadlines.CohortDeadlineOverride", "cohort deadline override(s)"
        )
        register_report_noun(
            "freedom_ls_deadlines.LearnerDeadlineOverride",
            "learner deadline override(s)",
        )
        register_report_noun(
            "freedom_ls_deadlines.DeadlineExtension", "deadline extension(s)"
        )
