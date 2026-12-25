from django.apps import AppConfig


class PublicProfilesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.public_profiles"
    label = "freedom_ls_public_profiles"
    verbose_name = "Public profiles"

    def ready(self) -> None:
        # Imported here: the module imports models.
        from freedom_ls.accounts.middleware import exempt_from_registration_gate

        # Anyone with the link may open the page, signed in or not.
        exempt_from_registration_gate("public_profiles:profile")
