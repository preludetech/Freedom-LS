---
name: reference-mark-moderation-scenario-command
description: qa_create_mark_moderation_scenario - Quiz M moderation seed (failing 3/5 + passing 4/5 learner, mark_moderator, question viewer); empty-DB bootstrap order
metadata:
  type: reference
---

Dec 2026 (sacaa-compliance-assessment-controls-1-score-moderation). Empty DB bootstrap that worked:
`create_demo_data --yes` -> `content_save demo_content DemoDev` (exit 0, no UUID collision) ->
`qa_create_mark_moderation_scenario` (no site arg needed) -> `qa_create_attempt_review_scenario`.
All exit 0, both scenario commands idempotent (same sitting pks on re-run).
Moderation command prints its own educator URLs: /educator/organisations/demodev/quiz-attempts/<pk>.
Attempt review command prints sitting pks only; build the same URL (L2 is on harbour-college).
Passwords == emails. Nothing written to the repo.
