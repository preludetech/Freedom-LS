# Research: best practices (user-manual-bugs-2026-12-09)

Only points that would change the spec. Web findings carry URLs; codebase findings carry paths. Where I found no source and am giving my own judgement, I say so.

## (a) Redirecting away from a locked item (bug 1)

Answers already decided: redirect to the item the learner has reached, show the notice there.

- Established pattern: a specific message naming the missing prerequisite, plus a single route onward to the furthest unlocked item. The vendor docs found (AIHR, Articulate, Kajabi) are help pages, not formal UX guidance. They support: send the learner to the first incomplete item, not the previous one (a WordPress LMS thread reports a prerequisite redirect landing on the item before the clicked one). The exact wording is my own recommendation, not sourced.
  - https://support.aihr.com/article/95-locked-lesson
  - https://community.articulate.com/discussions/articulate-storyline/lms-and-restricted-navigation
  - https://wordpress.org/support/?p=10144040
- Django mechanism: add the message with `django.contrib.messages` before `redirect()`, and make sure the destination template renders it by iterating the messages. Unrendered messages stay queued and surface on a later, unrelated page. Reusable apps should use the built-in levels only (use `WARNING` or `INFO`).
  - https://docs.djangoproject.com/en/stable/ref/contrib/messages/
- Codebase facts that change the spec:
  - `_blocked_item_redirect` (`freedom_ls/learner_interface/views.py:1579`) is called from three views (lines ~1990, ~2542, ~2908). One fix covers all three. Its comment says it redirects to `course_detail` because `course_home` resumes to the last item accessed. The new target must be the reached item. Check that this cannot loop: the reached item must never itself be BLOCKED, and the redirect must record no visit.
  - The project already has a messages stack: `freedom_ls/base/middleware.py` renders `partials/messages.html` as an out-of-band toast on HTMX responses, and the partial takes an `auto_exit` extra tag. The notice should use that path rather than a new banner. Decide its level and whether it auto-exits. A locked-item notice should probably persist, because it explains why the learner is on a different page.
  - Name the locked item and the item that unlocks it in the message (title, not index).
  - The tests need to assert the redirect target and the message text.
- Edge case: if no item has been reached (a learner with no progress who opens item 5), the target is item 1. If the course is complete, a BLOCKED item should not arise.

## (b) Continue / resume buttons (bug 2)

- Convention across course platforms: the primary button reads "Start" with no progress, "Continue" or "Resume" in progress (goes to the next incomplete or last-visited item), and "Review" or "Restart" when finished. The dashboard card already resumes correctly, so the details page should reuse the same resolver and not grow a second one. This is sourced only from the vendor pages above (resume to the last accessible item), plus the codebase.
- Codebase: `_detail_start_url` (`views.py:291`) takes `is_registered` and `has_items` only. The spec should find the dashboard card's resume resolver and call it for in-progress learners. Do not re-implement it. Update the docstring to cover all three states (none, in progress, finished).
- Keep the button label consistent with the destination: "Continue" must never open item 1 for an in-progress learner.
- The resume target must be unblocked. `course_home` is the existing "resume to last accessed" route, and the comment at line 1612 warns it can bounce back to a blocked item. The same resolver feeds bug 1, so use one function for both. Check whether "last accessed" and "first incomplete/reached" can differ. They can: a learner who revisits item 2 of 6 after reaching item 5. Pick one rule and state it.

## (c) Acquisition copy for enrolled users (bug 3)

Answer already decided: hide for registered learners.

- Established marketing practice: acquisition copy ("Free", "No credit card") is for the decision to join. Once enrolled, the call to action should show progress and next step. I found no authoritative source. This is a common convention, not a cited one.
- Spec implication: do the suppression where the access decision fills `acquisition_heading` and `acquisition_subtext`, or in the template on `is_registered`. Prefer one place, in the view or decision code, so the template needs no condition. Check that unregistered and anonymous visitors still see the copy, and that registered-but-access-ended learners (the `AfterAccessEnded` states) get the right copy rather than none.

## (d) At-risk rules and system-ended attempts (bug 4)

Answer already decided: fix in the at-risk rules. Attempts ended by a course restart do not count as failed quizzes.

- No formal standard found. The general principle in early-warning analytics is that signals should reflect learner behaviour, so administrative or system events are excluded from failure signals. This is stated from general practice, not a cited source.
- Codebase facts:
  - `FailedLatestQuizAttemptRule` in `freedom_ls/reports/at_risk.py:101` picks the attempt with the latest `completed_at` and flags it when `passed is False`. It reads only `completed_at` and `passed` from `QuizResultLike`.
  - `FormProgress.completion_reason` has: `learner_submitted`, `time_expired`, `course_restarted`, `disturbed_fail`, `disturbed_mark` (`freedom_ls/form_engine/enums.py:56`, migration 0030). The result type the rule reads needs a `completion_reason` field, or a precomputed "counts toward at-risk" flag, supplied wherever `quiz_results` is built.
  - Filter before picking the latest, not after. A restart-ended attempt is excluded and the next latest real attempt decides. If it were chosen as latest and then ignored, an older failure would be lost or a stale pass would show.
  - Decide each reason explicitly: `course_restarted` excluded (decided). `time_expired` is a learner outcome, so keep it. `disturbed_fail` and `disturbed_mark` are administrative decisions. I recommend excluding only `course_restarted`, per the decision, and noting the others as open for the spec to settle. Do not widen scope silently.
  - Other readers of the same rule: the cohort report, dashboard and learner panel tests all assert the label (`educator_interface/tests/...`, `reports/tests/test_at_risk.py`). Add a test where a restart-ended attempt is the latest and its predecessor passed (no flag), and one with no other attempt (no flag).
  - Confirm whether `passed` is even computed for a restart-ended attempt, since the answers are kept. The bug shows it is.

## (e) Django admin field order (bug 8)

- Django's rule: with neither `fields` nor `fieldsets`, the admin uses model field order. `ModelAdmin.fields` or `fieldsets` set the order and override it. A form's `field_order` is not honoured in the admin (ticket #35696, closed invalid). A custom `get_fields()` is the documented workaround. For a different layout on add and change forms, use `get_fieldsets()` or `get_fields()`, which receive `obj`.
  - https://docs.djangoproject.com/en/6.0/ref/contrib/admin/
  - https://code.djangoproject.com/ticket/35696
- Codebase: `freedom_ls/deadlines/admin.py`. `_DeadlineConfigAdmin` (line 445) is the shared base for all six config admins, and `DeadlineConfigForm` has no `Meta.fields` of its own. Only `SiteDeadlineConfigForm` sets `fields = list(CONFIG_FIELDS)` (site is filled by `SiteAwareModelAdmin`, so there is no subject field to move). Setting `fields` on the shared base would be wrong, because the subject name differs per subclass (`organisation`, `course`, `cohort`, `cohort_registration`, learner registration). Best fit: give each admin a class attribute (or one class attribute `subject_field`) and have a `get_fields()` on the base return `[subject, *CONFIG_FIELDS]`. Test it by asserting the first field on each add form.
  - The picker admins (`CohortRegistrationPickerAdmin`, `LearnerRegistrationPickerForm`) inject their own fields (cohort and course pickers). Check the order there too, since "subject first" means the pickers, not just the model field.
  - The change form: the subject is probably read-only or fixed after creation. Check whether the change form wants the same order. I would keep it the same, so add and change match.
  - Do not reorder model fields (that would be a migration-free change but affects every consumer). Do it in admin.

## (f) Idempotent QA seed commands (bug 9)

- Practices: use `get_or_create` / `update_or_create` with a stable natural key, and create dependents using the `created` flag or by re-fetching. Wrap the per-learner work in `transaction.atomic()` so a mid-run failure leaves nothing half-done. Do not catch `IntegrityError` inside `atomic` without a nested savepoint. Side effects in signal handlers should use `transaction.on_commit`, which runs immediately when no transaction is open.
  - https://docs.djangoproject.com/en/stable/topics/db/transactions/
  - https://pypi.org/project/django-seedkit/
  - https://adamj.eu/tech/2022/10/13/dry-run-mode-for-data-imports-in-django/
- Signals: `post_save` fires on `create()` and so inside `get_or_create`. User creation through a factory therefore fires any user-created handlers. I found no source for ordering claims, so treat the cause below as a hypothesis to verify by reproducing.
- Codebase (`freedom_ls/qa_helpers/management/commands/qa_create_fresh_course_learners.py`):
  - `_ensure_user` takes a different path for new users (`UserFactory`) than existing ones. The failure only happens for new users and not on a rerun, so the cause is in what the new-user path leaves out or does in a different order: the `Learner` / registration state that `ensure_learner`, `_register` or `ensure_course_progress_record` assume.
  - `_register` (in `qa_create_dashboard_paging_fixtures.py:355`) does `get_or_create` on `LearnerCourseRegistration`, then `ensure_course_progress_record`. `DoesNotExist` is raised from a plain `.get()` on `LearnerCourseRegistration`. Grep found no such catch in non-test code, so the failing `.get()` is probably in a signal handler or in `ensure_course_progress_record` (`freedom_ls/learner_progress/utils.py:72`). Reproduce with a brand-new email and read the traceback before deciding. Do not guess a fix.
  - Likely fix classes: (1) a signal on registration or user creation runs a `.get()` before the row is visible, which an `atomic` block or `on_commit` fixes; (2) the lookup `superseded_at__isnull=True` finds a different row to the one created; (3) the command should create everything for a learner in one `atomic()`.
  - Acceptance test: run the command twice with a new email in one test. The first run must succeed and the second must leave the same state. The spec should require a regression test that runs it against a fresh email, since the bug appeared three times and a rerun hid it.

status: ok
