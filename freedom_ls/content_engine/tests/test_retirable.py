from django.apps import apps

from freedom_ls.content_engine.retirable import RETIRABLE_MODELS

SAVE_APP_LABELS = {"freedom_ls_content_engine", "freedom_ls_form_engine"}


def test_retirable_models_are_every_content_and_form_model_with_a_retired_at_field() -> (
    None
):
    with_retired_at = {
        model
        for label in SAVE_APP_LABELS
        for model in apps.get_app_config(label).get_models()
        if any(field.name == "retired_at" for field in model._meta.get_fields())
    }

    assert set(RETIRABLE_MODELS) == with_retired_at
