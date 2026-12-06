# Collisions: sacaa-compliance-assessment-controls-8-educator-attempt-status

Specs that edit the same code as this one, for the roadmap.

- `sacaa-compliance-assessment-controls-1-score-moderation` and
  `sacaa-compliance-assessment-controls-5-test-disturbance` edit `QuizAttemptSummaryPanel`
  (`educator_interface/panels/learner/quiz_attempt.py`).
- `sacaa-compliance-assessment-controls-7-course-restart` edits `reports/gather.py` around
  `_record_id_by_registration`.
- `deadlines-7-educator-at-risk` adds a rule to `reports/at_risk.py`.
- Any of them may also bump `SCHEMA_VERSION` in `reports/screen_cache.py`.
