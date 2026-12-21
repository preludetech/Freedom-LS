"""Domain event names the educator interface's panel actions fire.

Every name are declared here, including ones nothing listens for yet, so
every panel fires events from one fixed list instead of inventing names.
"""

from __future__ import annotations

LEARNER_CHANGED = "learnerChanged"
COHORT_CHANGED = "cohortChanged"
REGISTRATION_CHANGED = "registrationChanged"
STAFF_CHANGED = "staffChanged"
MARK_MODERATED = "markModerated"
EXTRA_ATTEMPTS_CHANGED = "extraAttemptsChanged"
ORGANISATION_CHANGED = "organisationChanged"
CONTENT_COMMENTS_CHANGED = "contentCommentsChanged"
