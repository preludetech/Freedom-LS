from django.apps import AppConfig


class PublicProfilesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.public_profiles"
    label = "freedom_ls_public_profiles"
    verbose_name = "Public profiles"

    def ready(self) -> None:
        # Imported here: the modules import models.
        from freedom_ls.accounts.contributions import contribute_section
        from freedom_ls.accounts.middleware import exempt_from_registration_gate
        from freedom_ls.base.page_parts import register_page_part
        from freedom_ls.base.personal_addresses import register_personal_address
        from freedom_ls.public_profiles.panels.config import (
            PublicProfileConfig,
            menu_label,
        )

        # Anyone with the link may open the page, signed in or not.
        exempt_from_registration_gate("public_profiles:profile")
        register_personal_address("public_profiles:profile")
        contribute_section(PublicProfileConfig, label=menu_label)
        register_page_part(
            "head_scripts",
            "public_profiles/partials/shell_script.html",
            20,
            app=self.name,
        )
