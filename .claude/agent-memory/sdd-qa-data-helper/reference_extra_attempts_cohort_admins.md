---
name: Extra attempts cohort-admin own/other setup
description: Recipe for cohort-admin-own / cohort-admin-other on the extra-attempts QA scenario, no-pass-mark Wait-only quiz, presence rule on QA MLT topic First
type: reference
---
Order (all idempotent, DemoDev, org demodev):
1. `uv run python manage.py shell < .claude/agent-memory/sdd-qa-data-helper/qa_extra_attempts_cohort_admins_script.py`
   (Other QA cohort via _ensure_cohort; Wait-only quiz `quiz_pass_percentage=None` -- the field is
   quiz_pass_percentage, not pass_percentage; Topic qa-mlt-first presence 45/20 -- presence fields
   live on Topic, CoursePart and Form; warning must be >= 20 and < timeout).
2. `qa_create_single_org_educator --site DemoDev --organisation-slug demodev --email <e> --password <e>
   --first-name .. --last-name .. --cohort-name "<cohort>"` for each admin (adds consents, drops other grants).
3. `uv run python manage.py shell < .../qa_extra_attempts_cohort_admins_staff_script.py`
   (StaffMember rows like extra-viewer, is_staff stays False; prints Quiz results via
   gather_learner_course_details -- a no-pass-mark quiz shows pass None, passed None).
4. `qa_course_deadline_config --course-slug extra-attempts-qa-course --action add --mark-overdue on`.

Re-running qa_create_extra_attempts_scenario deletes and recreates the cohort (new pk), so the
cohort-admin-own grant then points at a dead cohort and the pass mark returns to 80: redo 1-3.
