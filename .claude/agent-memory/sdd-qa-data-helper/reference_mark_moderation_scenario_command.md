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

**Reset after a QA run (Dec 2026, asked once).** The seed reuses sittings, so moderation residue
survives a re-run. In-place reset keeps the sitting pks: delete `MarkModeration` rows on the
sittings (queryset `.delete()` is allowed; `.update()` raises), `FormProgress._base_manager...
.update(moderated_scores=None)`, delete `Notification` category `mark.moderated`, delete
`AuditLogEntry` action `mark.moderated` by `subjects__overlap=[learner keys]` — subjects hold the
`freedom_ls_learner_management.learner:<pk>` key, NOT the user key — via
`models.QuerySet.delete(AuditLogEntry.unscoped.filter(pk__in=...))` (the model's own delete raises
AppendOnlyError). Then `recalculate_progress_percentage(cp, include_earlier_run=True)` per
CourseFormAttempt (failing 67->33, passer 33->67). Topic locking is derived live; no stored row.
Dev CACHES is LocMemCache, so `forget_cohort` from a shell cannot reach the runserver's cached
report: it expires in 300s (REPORTS_SCREEN_CACHE_SECONDS) or on server restart — say so.
Script: /tmp scratchpad only; if asked a second time, make it `qa_reset_mark_moderation_scenario`.

**Stray role-grant reset (Dec 2026, asked once).** A QA run that tests "Assign Mark moderator role"
from the Staff page leaves an org-level `mark_moderator` row on the assignee (qa-no-questions@,
user 87). Remove it the way the UI does: `deactivate_object_role(user, org, "mark_moderator",
deactivated_by=demodev@, reason=...)` (sets is_active=False, resyncs guardian, audit
`role.deactivated`); needs the thread-local site + SITE_ID recipe from
[[reference_organisation_scenarios_command]]. Guardian holds NO org-CT perms for mark_moderator
(its perms are on other CTs) - verify with `capabilities.can_view_course_questions(user, org)`.
`qa.qbvonly@qa.test` question_bank_viewer is from `qa_create_question_access_scenario`, not stray.
Unassigned DemoDev staff for the assign test: qa_review_educator@email.com (pw=email),
qa.cohortadmin/holder/nonholder/third/qbvonly@qa.test (pw testpass123).
If asked again: make it `qa_reset_mark_moderation_roles`.
