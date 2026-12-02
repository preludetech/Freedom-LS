# A deactivated learner cannot undo their deactivation by self-registering

## What

When staff deactivate a learner in an organisation, the learner stays deactivated until staff
reactivate them. Signing up for an open course themselves no longer reactivates them.

## Why

Deactivation sets only `Learner.is_active = False`. The learner's registrations, cohort memberships
and progress are kept and come back on reactivation. `self_register`
(`freedom_ls/learner_management/learner_actions.py`) calls `ensure_learner`
(`freedom_ls/learner_management/utils.py`), which sets `is_active=True` on an existing row. So a
deactivated learner who signs up for any course open to the organisation turns their Learner back on
and gets back everything they had before, not just the course they signed up for. A staff decision
is undone by the person it was made about, and the audit log shows it as a system reactivation.

The deactivate dialog (`educator_interface/modal/deactivate_learner_confirmation.html`) says so
("If they self-register for an open course, they are reactivated"), but in a way that reads as
affecting only that one course.

Staff adding a learner (`add_learner`) also reactivates them, and that stays: it is a staff action.
`get_or_create_staff_member` already never reactivates an existing row, so it is the model to follow.

## Settled

- Self-registration never reactivates a deactivated Learner, and never adds a registration under one.
- Only a staff action reactivates a learner: the Reactivate action, or adding them again.
- The deactivate dialog drops the self-registration sentence.

## Open questions

- What a deactivated learner sees when they try to sign up for an open course: a plain refusal, a
  "contact your organisation" message, or the course hidden from them altogether.
- Whether a deactivated learner in one organisation can still self-register through another
  organisation the course is open to, when they belong to both.
- Whether `ensure_learner` should stop reactivating entirely, with every caller that means to
  reactivate doing so explicitly, as `get_or_create_staff_member` does. Its other callers are the
  factories, QA seed commands and `create_demo_data`.
- Whether a staff member gets told when a deactivated learner tries to sign up.

## Size

Small.
