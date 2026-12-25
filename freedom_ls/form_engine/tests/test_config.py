from __future__ import annotations

from django.test import override_settings

from freedom_ls.form_engine.config import config


def test_a_project_setting_replaces_the_default_declaration_text() -> None:
    with override_settings(FORM_DECLARATION_DEFAULT_TEXT="Project wording."):
        assert config.FORM_DECLARATION_DEFAULT_TEXT == "Project wording."
