"""Signals emitted by the form_engine app."""

from django.dispatch import Signal

# Sent when a learner finishes an attempt. Receivers take
# (sender, user, form, attempt).
form_attempt_completed = Signal()

# Sent when a mark moderation changes a completed sitting's marks. Receivers
# take (sender, attempt, mark_moderation). It is separate from
# `form_attempt_completed` because the sitting did not complete again: a
# receiver of completion must not run twice for one sitting.
form_attempt_moderated = Signal()

# Sent once per content load, inside its transaction, with `question_ids`: the
# questions of the forms that load read which their files no longer hold.
# A receiver that raises rolls the load back.
form_questions_dropped = Signal()
