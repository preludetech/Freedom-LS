import pytest

from django.apps import apps
from django.contrib import admin
from django.core.checks import run_checks

# Content comes from content_save only, so no content model has an admin page.
# Every model in the app is listed, so a content model added later is covered too.
# ContentRepo is the exception: it is configuration staff enter, not content a save
# writes, so it keeps its admin.
CONTENT_MODELS = [
    ("freedom_ls_content_engine", model.__name__)
    for model in apps.get_app_config("freedom_ls_content_engine").get_models()
    if model.__name__ != "ContentRepo"
]

# Form definitions come from content_save only. The answer models keep their admins.
FORM_DEFINITION_MODELS = [
    ("freedom_ls_form_engine", "Form"),
    ("freedom_ls_form_engine", "FormPage"),
    ("freedom_ls_form_engine", "FormQuestion"),
    ("freedom_ls_form_engine", "FormContent"),
    ("freedom_ls_form_engine", "QuestionOption"),
]

LEARNER_MANAGEMENT_MODELS = [
    ("freedom_ls_learner_management", "Cohort"),
    ("freedom_ls_learner_management", "LearnerCourseRegistration"),
    ("freedom_ls_learner_management", "CohortCourseRegistration"),
]

AUDIT_LOG_MODELS = [
    ("freedom_ls_audit_log", "AuditLogEntry"),
]

PROGRESS_MODELS = [
    ("freedom_ls_learner_progress", "TopicProgress"),
    ("freedom_ls_learner_progress", "ExtraAttemptEntry"),
    ("freedom_ls_learner_progress", "CourseFormAttempt"),
    ("freedom_ls_learner_progress", "AutoExit"),
]

# Reports are generated and downloaded from the cohort Report tab only.
REPORT_MODELS = [
    ("freedom_ls_reports", "GeneratedReport"),
]

REMOVED_ADMIN_MODELS = [
    *CONTENT_MODELS,
    *FORM_DEFINITION_MODELS,
    *LEARNER_MANAGEMENT_MODELS,
    *AUDIT_LOG_MODELS,
    *PROGRESS_MODELS,
    *REPORT_MODELS,
]


@pytest.mark.parametrize(("app_label", "model_name"), REMOVED_ADMIN_MODELS)
def test_the_model_has_no_admin(app_label: str, model_name: str) -> None:
    assert not admin.site.is_registered(apps.get_model(app_label, model_name))


def test_content_repo_is_registered() -> None:
    assert admin.site.is_registered(
        apps.get_model("freedom_ls_content_engine", "ContentRepo")
    )


@pytest.mark.django_db
def test_the_system_checks_raise_no_admin_error() -> None:
    errors = [
        message for message in run_checks() if (message.id or "").startswith("admin.")
    ]
    assert errors == []
