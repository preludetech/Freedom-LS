# A webhook event type that is also an audit action carries the audit action's
# code and label; see the domain glossary's "Changes" section and
# freedom_ls/audit_log/README.md.
FLS_WEBHOOK_EVENT_TYPES = [
    ("user.signed_up", "User signed up"),
    ("course.completed", "Course completed"),
    ("course.paused", "Course paused"),
    ("course.resumed", "Course resumed"),
    ("deadline.extended", "Deadline extended"),
    ("deadline.revoked", "Deadline extension revoked"),
    ("deadline.missed", "Deadline missed"),
    ("registration.added", "Learner registered for course"),
    ("registration.reactivated", "Learner course registration reactivated"),
    ("registration.deactivated", "Learner course registration deactivated"),
    ("registration.restarted", "Learner course registration restarted"),
    ("cohort_registration.added", "Cohort registered for course"),
    ("cohort_registration.reactivated", "Cohort course registration reactivated"),
    ("cohort_registration.deactivated", "Cohort course registration deactivated"),
    ("learner.added", "Learner added"),
    ("learner.deactivated", "Learner deactivated"),
    ("learner.reactivated", "Learner reactivated"),
    ("cohort_membership.added", "Learner added to cohort"),
    ("cohort_membership.removed", "Learner removed from cohort"),
]

_REGISTRATION_SAMPLE: dict[str, str | int | bool | None] = {
    "user_id": "sample-uuid-1234",
    "user_email": "test@example.com",
    "course_id": "sample-course-uuid",
    "course_title": "Sample Course",
    "registered_at": "2026-01-01T12:00:00Z",
    "organisation_id": "sample-organisation-uuid",
    "course_progress_id": "sample-course-progress-uuid",
}

_COHORT_REGISTRATION_SAMPLE: dict[str, str | int | bool | None] = {
    "organisation_id": "sample-organisation-uuid",
    "cohort_id": "sample-cohort-uuid",
    "course_id": "sample-course-uuid",
    "course_title": "Sample Course",
}

_LEARNER_SAMPLE: dict[str, str | int | bool | None] = {
    "user_id": "sample-uuid-1234",
    "user_email": "test@example.com",
    "organisation_id": "sample-organisation-uuid",
    "learner_id": "sample-learner-uuid",
}

_COHORT_MEMBERSHIP_SAMPLE: dict[str, str | int | bool | None] = {
    **_LEARNER_SAMPLE,
    "cohort_id": "sample-cohort-uuid",
    "cohort_name": "Sample Cohort",
    "move_id": None,
}

_COURSE_PAUSE_SAMPLE: dict[str, str | int | bool | None] = {
    **_LEARNER_SAMPLE,
    "course_id": "sample-course-uuid",
    "course_title": "Sample Course",
    "course_progress_id": "sample-course-progress-uuid",
    "pause_id": "sample-pause-uuid",
    "paused_at": "2026-01-01T12:00:00Z",
    "planned_resume_at": "2026-01-08T00:00:00Z",
    "actor_id": "sample-actor-uuid",
}

WEBHOOK_EVENT_TYPE_SAMPLES: dict[str, dict[str, str | int | bool | None]] = {
    "user.signed_up": {
        "user_id": "sample-uuid-1234",
        "user_email": "test@example.com",
        "first_name": "Jane",
        "last_name": "Doe",
    },
    "course.completed": {
        "user_id": "sample-uuid-1234",
        "user_email": "test@example.com",
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
        "completed_time": "2026-01-01T12:00:00Z",
        "organisation_id": "sample-organisation-uuid",
        "course_progress_id": "sample-course-progress-uuid",
    },
    "course.paused": dict(_COURSE_PAUSE_SAMPLE),
    "course.resumed": {
        **_COURSE_PAUSE_SAMPLE,
        "resumed_at": "2026-01-08T00:00:00Z",
        "shift_days": 7,
        "planned": True,
    },
    "deadline.extended": {
        **_LEARNER_SAMPLE,
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
        "course_progress_id": "sample-course-progress-uuid",
        "extension_id": "sample-extension-uuid",
        "target_kind": "collection_item",
        "collection_item_id": "sample-collection-item-uuid",
        "days": 7,
        "due_at_before": "2026-01-08T23:59:59Z",
        "due_at_after": "2026-01-15T23:59:59Z",
        "actor_id": "sample-actor-uuid",
    },
    "deadline.revoked": {
        **_LEARNER_SAMPLE,
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
        "course_progress_id": "sample-course-progress-uuid",
        "extension_id": "sample-extension-uuid",
        "target_kind": "collection_item",
        "collection_item_id": "sample-collection-item-uuid",
        "days": 7,
        "due_at_before": "2026-01-15T23:59:59Z",
        "due_at_after": "2026-01-08T23:59:59Z",
        "actor_id": "sample-actor-uuid",
    },
    "deadline.missed": {
        **_LEARNER_SAMPLE,
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
        "course_progress_id": "sample-course-progress-uuid",
        "target_kind": "collection_item",
        "collection_item_id": "sample-collection-item-uuid",
        "due_at": "2026-01-08T21:59:59Z",
    },
    "registration.added": dict(_REGISTRATION_SAMPLE),
    "registration.reactivated": dict(_REGISTRATION_SAMPLE),
    "registration.deactivated": {
        **_LEARNER_SAMPLE,
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
    },
    "registration.restarted": {
        **_LEARNER_SAMPLE,
        "course_id": "sample-course-uuid",
        "course_title": "Sample Course",
        "previous_registration_id": "sample-previous-registration-uuid",
        "previous_registration_kind": "cohort",
        "previous_course_progress_id": "sample-previous-course-progress-uuid",
        "registration_id": "sample-registration-uuid",
        "course_progress_id": "sample-course-progress-uuid",
        "registered_at": "2026-01-01T12:00:00Z",
        "reason": "Starting again",
        "actor_id": "sample-actor-uuid",
    },
    "cohort_registration.added": dict(_COHORT_REGISTRATION_SAMPLE),
    "cohort_registration.reactivated": dict(_COHORT_REGISTRATION_SAMPLE),
    "cohort_registration.deactivated": dict(_COHORT_REGISTRATION_SAMPLE),
    "learner.added": {**_LEARNER_SAMPLE, "account_created": True},
    "learner.deactivated": dict(_LEARNER_SAMPLE),
    "learner.reactivated": dict(_LEARNER_SAMPLE),
    "cohort_membership.added": dict(_COHORT_MEMBERSHIP_SAMPLE),
    "cohort_membership.removed": dict(_COHORT_MEMBERSHIP_SAMPLE),
}
