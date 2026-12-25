"""Guardrail: the models FLS commits to timestamping still take the mixin.

``TimestampedModel`` is two field declarations, so there is nothing to test
about the stamping itself -- Django's ``auto_now_add``/``auto_now`` do that.
What is worth pinning is the *decision*: which models carry creation and
modification times. This probe compares the registry against that decision,
so dropping the mixin from a model fails, and adding a model to a
timestamped app forces a deliberate yes or no rather than a silent no.

It opens no database connection; it only reads the populated app registry.
"""

from __future__ import annotations

import pytest

from django.apps import apps

from freedom_ls.site_aware_models.models import TimestampedModel

pytestmark = pytest.mark.fls_internal

# Content authoring, enrolment, identity, and messaging and deadline configuration. Progress and delivery records
# are deliberately absent: they carry their own domain-meaningful timestamps
# (completion, dispatch, consent) and a second pair would invite the wrong
# one to be read.
TIMESTAMPED_MODELS = frozenset(
    {
        "freedom_ls_accounts.SiteSignupPolicy",
        "freedom_ls_accounts.User",
        "freedom_ls_api.ApiKey",
        "freedom_ls_content_comments.ContentComment",
        "freedom_ls_content_comments.ContentCommentReply",
        "freedom_ls_content_comments.ContentCommentStatusChange",
        "freedom_ls_content_engine.Activity",
        "freedom_ls_content_engine.Article",
        "freedom_ls_content_engine.ContentCollectionItem",
        "freedom_ls_content_engine.Course",
        "freedom_ls_content_engine.CourseCategory",
        "freedom_ls_content_engine.CoursePart",
        "freedom_ls_content_engine.File",
        "freedom_ls_content_engine.Topic",
        "freedom_ls_course_applications.AnonymousApplicant",
        "freedom_ls_deadlines.CohortCourseRegistrationDeadlineConfig",
        "freedom_ls_deadlines.CohortDeadlineConfig",
        "freedom_ls_deadlines.CohortDeadlineOverride",
        "freedom_ls_deadlines.CourseDeadlineConfig",
        "freedom_ls_deadlines.CoursePause",
        "freedom_ls_deadlines.DeadlineExtension",
        "freedom_ls_deadlines.DeadlineReminder",
        "freedom_ls_deadlines.LearnerCourseRegistrationDeadlineConfig",
        "freedom_ls_deadlines.LearnerDeadlineOverride",
        "freedom_ls_deadlines.OrganisationDeadlineConfig",
        "freedom_ls_deadlines.PendingEducatorRecount",
        "freedom_ls_deadlines.SiteDeadlineConfig",
        "freedom_ls_form_engine.Form",
        "freedom_ls_form_engine.FormContent",
        "freedom_ls_form_engine.FormPage",
        "freedom_ls_form_engine.FormQuestion",
        "freedom_ls_form_engine.QuestionAnswer",
        "freedom_ls_form_engine.QuestionAnswerFile",
        "freedom_ls_form_engine.QuestionOption",
        "freedom_ls_learner_management.Cohort",
        "freedom_ls_learner_management.CohortMembership",
        "freedom_ls_learner_progress.CourseFormAttempt",
        "freedom_ls_messaging_policy.CohortCourseRegistrationMessagingConfig",
        "freedom_ls_messaging_policy.CohortMessagingConfig",
        "freedom_ls_messaging_policy.LearnerCourseRegistrationMessagingConfig",
        "freedom_ls_messaging_policy.LearnerMessagingConfig",
        "freedom_ls_messaging_policy.OrganisationMessagingConfig",
        "freedom_ls_messaging_policy.SiteMessagingConfig",
        "freedom_ls_organisations.Organisation",
        "freedom_ls_public_profiles.ProfileLink",
        "freedom_ls_public_profiles.PublicProfile",
        "freedom_ls_public_profiles.SitePublicProfileConfig",
        "freedom_ls_public_profiles.WorkExperience",
        "freedom_ls_registration_rules.RegistrationRule",
        "freedom_ls_site_aware_models.SiteTimeZoneConfig",
    }
)


def _timestamped_fls_models() -> set[str]:
    """The FLS concrete models that take ``TimestampedModel`` today."""
    return {
        f"{model._meta.app_label}.{model.__name__}"
        for model in apps.get_models()
        if model.__module__.startswith("freedom_ls.")
        and not model._meta.proxy
        and issubclass(model, TimestampedModel)
    }


def _recorded_models_of_installed_apps() -> set[str]:
    """TIMESTAMPED_MODELS minus the models of optional apps this project leaves out."""
    installed_labels = {config.label for config in apps.get_app_configs()}
    return {
        name for name in TIMESTAMPED_MODELS if name.split(".")[0] in installed_labels
    }


def test_timestamped_models_match_the_recorded_decision() -> None:
    actual = _timestamped_fls_models()
    expected = _recorded_models_of_installed_apps()

    assert actual == expected, (
        "The set of models taking TimestampedModel has drifted. "
        f"Gained: {sorted(actual - expected)}. "
        f"Lost: {sorted(expected - actual)}. "
        "Either restore the mixin on the model, or update TIMESTAMPED_MODELS "
        "above to record the new decision."
    )
