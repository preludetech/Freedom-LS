---
name: reference-deactivated-self-registration-scenario-command
description: qa_create_deactivated_self_registration_scenario: course P + Quinn course opened public/free, QA Org A/B, qa.twoorg (deactivated in A, active in B), courses S/T/U; run after qa_create_dev_org_baseline
metadata:
  type: reference
---

`uv run python manage.py qa_create_deactivated_self_registration_scenario [--site-name DemoDev]`
(Dec 2026, branch deactivated-learner-self-registration). Needs `qa_create_dev_org_baseline` first.

- P = `functionality-demo-reference-material` (no org, not in any baseline cohort, so Dan/Aaron have
  no registration). Quinn's inactive-reg course = `standard-markdown-demo-finance`. Both get
  audience=public (only change; audience has NO effect on a course with no organisations, and
  content_save reverts it).
- Orgs via `ensure_organisation`: slugs `qa-org-a`, `qa-org-b`.
- qa.twoorg@email.com / testpass123, terms+privacy LegalConsent, Learner A deactivated
  (deactivate_learner writes one audit entry, only on first run), Learner B active.
- Courses `qa-twoorg-course-{s,t,u}`, 3 topics each, `organisations.set(...)` each run.
- Create-only; prints `STRAY` for a default-org Learner / S-T-U registrations for twoorg / P
  registrations for Dan or Aaron left by a QA run. Clear them by hand (Tests 5 and 9 create them).

Gotchas: `/courses/<slug>/` 302s to `/courses/<slug>/detail/` (follow=True when probing for
"Enrol for free"). DemoDev had no SiteSignupPolicy, so no registration forms gate learners.

Re-run lessons (Dec 17 2026):
- Once S/T/U exist, `content_save demo_content DemoDev` ABORTS (would retire them; asks for
  `--allow-course-retire`). It changes nothing, so skip it when demo content is already loaded.
- STRAY cleanup order: CourseProgress (cascades TopicProgress; PROTECTs both reg and Learner) ->
  LearnerCourseRegistration (check `previous_learner_registration` RESTRICT first) -> default-org
  Learner. Note the twoorg reg on T sat under the DEFAULT-org Learner, the S reg under Org B's.
- The baseline personas (dan/aaron/quinn) and demodev@ have NO LegalConsent rows; add them with
  `_ensure_consents(site, user)` from qa_create_single_org_educator when the caller asks for consents.
