from django.apps import AppConfig, apps


class MessagingPolicyConfig(AppConfig):
    name = "freedom_ls.messaging_policy"
    label = "freedom_ls_messaging_policy"
    verbose_name = "Messaging policy"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from freedom_ls.comms.messaging_loader import register_messaging_policy
        from freedom_ls.messaging_policy import checks, signals  # noqa: F401

        register_messaging_policy(
            "freedom_ls.messaging_policy.policy.LayeredMessagingPolicy"
        )

        if apps.is_installed("freedom_ls.educator_interface"):
            # Contributes the panels to the educator interface's pages.
            from freedom_ls.messaging_policy import educator_panels  # noqa: F401
