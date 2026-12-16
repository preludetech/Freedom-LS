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
