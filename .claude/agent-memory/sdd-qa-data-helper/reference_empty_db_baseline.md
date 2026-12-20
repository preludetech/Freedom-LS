---
name: reference-empty-db-baseline
description: Bootstrapping an EMPTY branch dev DB ("FORCE_SITE_NAME='DemoDev' does not match any Site") to the standard demo baseline, plus giving demodev@ explicit site_admin + organisation_admin
metadata:
  type: reference
---

Symptom: every page says `FORCE_SITE_NAME='DemoDev' does not match any Site. Available sites: ['example.com']`.
Each worktree has its own DB (name derived from branch), so a new branch starts empty (migrations may already be applied).

Recipe (Nov 2026, educator-interface-design-learner-csv-upload-design-fix):
1. `uv run python manage.py create_demo_data --yes` (freedom_ls/dev_tools; needs --yes or it prompts). Creates 5 sites, DemoDev pk varies, demodev@email.com superuser (pw = email, verified EmailAddress), 50 learners demodev_s1..s50 in "Cohort 2025.03.04" of the DEFAULT org `demodev` (name "DemoDev"), plus demo orgs harbour-college / northwind-logistics with 0 learners.
2. `uv run python manage.py content_save demo_content DemoDev` -> 16 courses.
3. create_demo_data grants NO roles. For an explicit site_admin + organisation_admin on `demodev` (plus an OrganisationMember row where that model exists), grant them on the spot with a one-off `manage.py shell` script that is not saved (`can()` short-circuits on is_superuser anyway; `_pin_current_site`/`_site_context` from qa_create_organisation_scenarios help). `OrganisationMember` and `learner_management.utils.ensure_organisation_member` do NOT exist on some branches: skip the member row there.
Learners list: /educator/organisations/demodev/learners ; CSV import: /educator/organisations/demodev/learners/import/
Also asked for cohort "QA bulk cohort" (demodev_s1 only) via
Cohort/CohortMembership.objects.get_or_create(site=site) under _site_context.
Headless render check: see the correction below (HTTP_HOST must be "127.0.0.1:8000").

Nov 2026 (educator-interface-13-staff-roles): `create_demo_data --yes` alone is enough for a staff-administration QA
run (needs only DemoDev + Bloom sites and demodev@ superuser; no content_save). That scenario's persona with no
StaffMember row (nomember@qa.test / northside) is deleted by design. For a "lone cohort admin" ask, create it on the spot
with an unsaved shell script: Westside gets an active "Cohort W" and lone.admin@qa.test (Lou Lone) as its ONLY
cohort_admin via assign_object_role (which creates the Westside StaffMember). west.admin@qa.test stays organisation_admin
on Westside (org-level, not a Cohort W grant). Cohort page: /educator/organisations/westside/cohorts/<pk>?tab=settings.

Nov 2026 (learner-interface-features-1-question-sections): caller wanted ONLY step 1 (no content_save, no roles).
DemoDev pk 3, domain 127.0.0.1:8000, but the dev server on ANY port (8801 here) serves DemoDev because
settings_dev FORCE_SITE_NAME="DemoDev". Verify login with curl against the running server (csrf token from
GET, then POST login/password -> 302 to /, then /admin/ 200). The Django test Client in `manage.py shell`
500s on /accounts/login/ with Site.DoesNotExist (host lookup of 'testserver') — not a real failure.

Nov 2026 (educator-interface-course-list-shows-too-much): same bootstrap (create_demo_data --yes, then
content_save -> 17 courses, exit 0). Org-sharing demo courses: callers name them by CONTENT DIRECTORY
(`functionality_demo_organisation_course_northwind`), not slug — look up with
`Course._base_manager.get(site=site, file_path=f"{dir}/course.md")`. Slugs: northwind ->
`workplace-safety-essentials-2`, northwind_unshared -> `forklift-safety-basics`, harbour ->
`workplace-safety-essentials` (Harbour and Northwind share the title "Workplace Safety Essentials").
Course NOW HAS `organisations` and `shared_with` m2m (Organisation) on this branch — the old
"Course has no organisation FK" note in reference_org_course_registration is outdated here.
Educators per org: `qa_create_single_org_educator --organisation-slug X --email E --password E`.
Learners/cohort: reuse that command's `_ensure_user`/`_ensure_consents` + LearnerFactory/CohortFactory/
CohortMembershipFactory with explicit site= under `_site_context`. Educator course URL:
/educator/organisations/<slug>/courses/<course-pk>.

Correction (Nov 2026, this branch): the headless check with HTTP_HOST="testserver" raised
Site.DoesNotExist (create_demo_data gives DemoDev the domain `127.0.0.1:8000`). Use
`Client(HTTP_HOST="127.0.0.1:8000")` and set `settings.ALLOWED_HOSTS=["*"]` after setup_test_environment.
Educator learner pages are keyed by the LEARNER pk (`/learners/<learner-uuid>`), not the user pk (404).

Nov 18 2026 (content-widget-sayit-reveal-1-audio-player): empty DB -> create_demo_data --yes ->
`content_save ./demo_content DemoDev` (16 courses; 4 AUDIO Files bravo/charlie/oscar/romeo.mp3).
`content-widgets-demo-reference` is visibility coming_soon; superuser is NOT exempt from registration
OR sequential unlock. To open Media (item 2) as learner: ensure_learner(user, default org) +
LearnerCourseRegistrationFactory under _site_context, then
`qa_set_item_completion --learner demodev@email.com --course-slug content-widgets-demo-reference --item "Annotation and Emphasis" --action complete`.
c-audio renders as /content/audio/<File pk>/ (no <audio> tag in HTML). Educator preview URL:
/educator/organisations/demodev/courses/<course pk>/__panels/content/__actions/preview_content?item=<ContentCollectionItem pk>
(course page /educator/organisations/demodev/courses/<course pk>; slug in URL 404s).
If asked again, do registration+unlock with an unsaved shell script plus `qa_set_item_completion`.

Dec 2026 (forced-site-name-for-host-based-site-lookup): same 2-step bootstrap, both exit 0. DemoDev pk 3,
demodev@ user pk 8; content_save -> 24 courses on DemoDev (82 question versions). Cohort 2025.03.04 has
50 members, 2025.04.06 has 0. Don't pipe create_demo_data output through grep with escaped quotes in zsh
(unmatched-quote error); redirect to a log file and grep that.
