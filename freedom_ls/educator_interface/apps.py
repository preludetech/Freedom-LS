from django.apps import AppConfig


class EducatorInterfaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "freedom_ls.educator_interface"
    label = "freedom_ls_educator_interface"
    verbose_name = "Educator interface"

    def ready(self) -> None:
        from freedom_ls.base.page_links import register_page_link

        register_page_link("educator_page", "educator_interface:interface")
