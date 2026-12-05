"""Signal receivers for the learner_management app.

Connected by `LearnerManagementConfig.ready()`. A receiver in a module
nothing imports is never connected, and fails silently rather than loudly.
"""

from __future__ import annotations

from django.db.models.signals import post_save, pre_delete
from django.dispatch import Signal, receiver

from freedom_ls.learner_management.models import Cohort
from freedom_ls.learner_management.utils import ensure_staff_member
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.models import ObjectRoleAssignment
from freedom_ls.role_based_permissions.utils import delete_role_rows_for

# Sent synchronously inside the move's transaction, after the destination
# membership exists, with `learner`, `source` and `destination`. A receiver that
# raises rolls the whole move back.
cohort_membership_moved = Signal()

# Sent synchronously inside the restart's transaction, after the restart
# registration exists, with `learner`, `course`, `previous_registration` (the
# individual or cohort registration of the earlier run), `registration` (the
# restart registration), `actor` and `reason`. A receiver that raises rolls
# the whole restart back.
registration_restarted = Signal()


@receiver(post_save, sender=ObjectRoleAssignment)
def ensure_staff_member_for_active_grant(
    sender: type[ObjectRoleAssignment], instance: ObjectRoleAssignment, **kwargs: object
) -> None:
    """Every organisation or cohort grant needs an StaffMember to be
    counted by can(), so any path that creates or reactivates one -- the
    checked utilities, a QA command, a raw factory in a test -- gets one
    without having to ask for it separately.

    Reads instance.target rather than resolving the organisation from
    content_type/object_id by hand: the GenericForeignKey already resolves
    through _base_manager, so no ambient site filter on either model can
    hide the target from this receiver.
    """
    if not instance.is_active:
        return
    target = instance.target
    if isinstance(target, Organisation):
        ensure_staff_member(instance.user, target)
    elif isinstance(target, Cohort):
        ensure_staff_member(instance.user, target.organisation)


@receiver(pre_delete, sender=Cohort)
def delete_cohort_role_rows(
    sender: type[Cohort], instance: Cohort, **kwargs: object
) -> None:
    """Runs inside the deleting transaction, so a delete from the Django
    admin is covered too."""
    delete_role_rows_for(instance)
