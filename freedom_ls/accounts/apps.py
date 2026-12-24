from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.accounts"
    label = "freedom_ls_accounts"
    verbose_name = "Accounts"

    def ready(self) -> None:
        # Register system checks on app load.
        from . import checks, signals  # noqa: F401

        self._register_page_parts()

    def _register_page_parts(self) -> None:
        from freedom_ls.base.page_parts import register_page_part

        for place, template_name in (
            ("body_attributes", "accounts/partials/shell_body_attributes.html"),
            ("header_signed_out", "partials/login_prompt.html"),
            ("user_menu", "accounts/partials/shell_user_menu_item.html"),
            ("footer_links", "accounts/partials/shell_footer_links.html"),
        ):
            register_page_part(place, template_name, 10, app=self.name)
