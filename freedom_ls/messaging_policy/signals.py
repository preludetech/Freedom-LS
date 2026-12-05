"""Signal receivers for the messaging_policy app.

Connected by `MessagingPolicyConfig.ready()`. A receiver in a module nothing imports
is never connected, and fails silently rather than loudly.
"""

from __future__ import annotations

from django.dispatch import receiver

from freedom_ls.learner_management.models import (
    CohortCourseRegistration,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.signals import registration_restarted
from freedom_ls.messaging_policy.models import (
    CohortCourseRegistrationMessagingConfig,
    LearnerCourseRegistrationMessagingConfig,
)


@receiver(
    registration_restarted, dispatch_uid="messaging_policy.registration_restarted"
)
def carry_messaging_config_on_restart(
    sender: object,
    previous_registration: LearnerCourseRegistration | CohortCourseRegistration,
    registration: LearnerCourseRegistration,
    **kwargs: object,
) -> None:
    """Give the restart registration the course-peer flag the earlier run's
    registration set, so a restart does not reopen or close messaging the educator
    had configured. An earlier registration with no config leaves the new one
    without, so it inherits as any registration does."""
    source: (
        LearnerCourseRegistrationMessagingConfig
        | CohortCourseRegistrationMessagingConfig
        | None
    )
    if isinstance(previous_registration, LearnerCourseRegistration):
        source = LearnerCourseRegistrationMessagingConfig._base_manager.filter(
            registration=previous_registration
        ).first()
    else:
        source = CohortCourseRegistrationMessagingConfig._base_manager.filter(
            registration=previous_registration
        ).first()
    if source is None:
        return
    LearnerCourseRegistrationMessagingConfig._base_manager.update_or_create(
        registration=registration,
        defaults={
            "site": registration.site,
            "learner_to_course_peer": source.learner_to_course_peer,
        },
    )
