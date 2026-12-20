# Codebase research: ux-bugs-and-polish

Paths are relative to the worktree root. `PF` = the extracted `django-panel-framework` package, installed at `.venv/lib/python3.13/site-packages/panel_framework/` (a change there follows `Skill(xpkg:extracted-packages)`).

## Summary: learner vs educator, package or not

| # | Item | Interface | Panel framework? | Package change needed? |
|---|------|-----------|------------------|------------------------|
| 1 | Quiz "complete" banner | learner | no | no |
| 2 | Learner progress card on phone | educator | yes (`panel-stat-*`) | no: swap to `c-panel-definition-list` (exists in PF) |
| 3 | "No attempts left" chip + reason | educator (dashboard, cohort, learner pages) | badge is PF `c-panel-status-badge`/`StatusBadge` | no (wording is FLS: `reports/at_risk.py`), but the reason string is also printed in report downloads |
| 4 | Eye icon on question verdict | educator | yes: `panel_framework/partials/quick_view_button.html` hard-codes `name="quick_view"` | only if the icon becomes a parameter of that partial; otherwise none (FLS builds its own trigger or shadows the partial) |
| 5 | Progress card + "3 left" | educator | PF tiles + FLS partials | no |
| 6 | Roles on Staff table | educator | PF data table, FLS cell templates | no (cells are FLS templates); a "cell with its own actions" layout is FLS-side |
| 7 | Organisation logo ring | learner (cotton `organisation-mark`) | no | no |
| 8 | "Not passed" copy | learner (+ one notification) | no | no |
| 9 | Callouts/toasts | learner + base | educator uses `c-panel-callout` (PF); out of scope here | no, unless toasts must be raised client-side with a PF hook (they are FLS `base` templates, so no) |
| 10 | Quiz start facts | learner | no | no |
| 11 | Minimum learning time | learner | no | no |
| 12 | Password rules | accounts/allauth (learner-facing) | no | no |
| 13 | Disabled button | base `.btn` CSS | no | no |

## Rule files, skills and tokens that govern this work

- `.claude/sdd/config.md:96-111` (Rule Files section: where `sdd:capture-feedback` writes). Learner interface rules go to `claude_plugins/fls-dev/skills/learner-interface/SKILL.md`. Brand visuals go to `.claude/skills/brand-guidelines/visual.md`. Copy and voice go to `.claude/skills/brand-guidelines/voice.md`. Educator pages go to `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`. Panel-framework specifics go to `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`.
- `claude_plugins/fls-dev/skills/learner-interface/SKILL.md` (72 lines): only covers course detail vs course player placement. It says nothing about callouts, toasts or key-value facts, so "rules for when to use each type" is new content here, plus a Visual checklist bullet each.
- `.claude/skills/brand-guidelines/visual.md` already holds callout rules:
  - `:85` `c-callout` outside the panel framework, `c-panel-callout` inside.
  - `:86` "A page a person cannot use (closed/blocked)": large centred icon + plain text, never a callout box.
  - `:87` an app template never hand-builds a thick coloured start-border box (`border-s-4`/`border-l-4`).
  - `:106-110` callout spacing, lists, form errors as an error callout.
  - `:114` and checklist `:187`: "A result and its explanation sit in a callout ... never a bare heading with a paragraph under it". This is in tension with the quiz results banner (item 1), which is a hand-built bordered box, not `c-callout`. The new rule must reconcile this.
  - `:172`: no bordered/tinted tile per figure in a stat group (relevant to item 5).
  - `:149-151`: a page for one record shows facts in a definition list (supports key-value on item 10).
- Guard tests that enforce current rules: `freedom_ls/base/tests/invariants/test_app_templates_use_app_components.py:72` (`test_app_templates_use_no_content_widget_or_callout_level`) and `:103` (`test_app_templates_hand_build_no_admonition_look`); `freedom_ls/base/tests/invariants/test_panel_template_rules.py:101` (`test_no_fls_panel_template_calls_the_site_callout`). A new learner callout/toast rule may want a sibling invariant.
- `claude_plugins/fls-dev/skills/alpine-js/SKILL.md:22` describes the `toast` Alpine component ("errors persist"). Update it if persistence becomes per-message.
- `claude_plugins/fls-dev/skills/notifications/SKILL.md`, `claude_plugins/fls-dev/resources/frontend_styling.md`, `claude_plugins/fls-dev/resources/templates_and_cotton.md`: not read in depth; check for toast/message rules when planning.
- Theme tokens: `freedom_ls/themes/default/static/themes/default/theme.css:19-47` (`--color-success/warning/error/info`, `-light`, `--color-on-*-light`) and `freedom_ls/themes/first_class/static/themes/first_class/theme.css` (`.btn` `:93`, `.callout-*` `:165-177`, chips `:103-112`). Component-layer CSS is `tailwind.components.css` (`.btn` `:209`, `.callout*` `:350-397`, base `ul` `:60`). There is no disabled-colour token.
- Product docs: `docs/product/learner-experience.md`, `docs/product/educator-interface.md` mention current copy and may need updating.
- Manual pages that show the changed screens will need new screenshots: `docs/user_manual/author/set-a-quiz-pass-mark.md:74,89-94`, `limit-quiz-attempts.md:132`, `set-quiz-disturbance.md:122`, `learner/retake-a-quiz.md:57,89,129-134`, `learner/stay-active-on-a-timed-page.md`, `author/set-a-quiz-time-limit.md`, `author/set-an-inactivity-rule.md`, `learner/meet-a-minimum-learning-time.md`, `learner/reset-a-password.md`, `learner/leave-a-timed-quiz.md`, `educator/give-extra-quiz-attempts.md`.

## Toast / messages infrastructure (item 9 and the Answers decisions)

- Messages are rendered by `freedom_ls/base/templates/partials/messages.html`, included once by `freedom_ls/base/templates/_base.html:138`. Full page: `#toast-container` (`:52`) with `#toast-region-polite` (`role=status`) and `#toast-region-assertive` (`role=alert`). HTMX: `partials/messages.html` is rendered with `oob=True` and appended to the response by `HtmxMessagesMiddleware` (`freedom_ls/base/middleware.py:38-110`). PF's own toast is shadowed by `freedom_ls/base/templates/panel_framework/partials/toast.html` (always an info card).
- One toast card: `freedom_ls/base/templates/partials/_toast.html` (left `border-l-4` in severity colour, icon, one `<p class="text-sm font-medium">{{ message }}</p>`, close button, `x-data="toast"`). It is a Django messages card only: there is no client-side way to raise a toast (grep found no `showToast`, no event hook).
- Auto-dismiss: `freedom_ls/base/static/base/js/alpine-components.js:461-625`. `_durationFor` (`:564`) gives 5000 ms for success/info/debug, 7000 ms for warning and `null` (persistent) for error. It pauses on hover, focus and window blur, with a 5-toast soft cap (`_enforceCap` `:595`). The severity is read from `data-severity` (`_toast.html:13`). **The Answers decision "stay until dismissed" for "5 minutes left", "signed out because...", "no activity" needs a per-toast persistence flag.** Today only `error` persists. A `warning` toast times out at 7 s, so a persistent warning needs a new `data-sticky`/extra-tag route through `messages.html` (the severity routing at `:28-48`, `:59-70`) and `_toast.html`, plus the JS init (`:494-498`).
- Callout-tagged messages are never toasts: `freedom_ls/base/middleware.py:33-35` (`AUTO_EXIT_TAG`, `LOCKED_ITEM_TAG`, `CALLOUT_TAGS`), `freedom_ls/base/templatetags/base_tags.py:47` (`is_callout_message`), skipped in `messages.html:26,59,78` and re-queued by the middleware (`:89-96`). Moving the auto-exit messages to toasts means removing `AUTO_EXIT_TAG` from `CALLOUT_TAGS` (and the `extra_tags=AUTO_EXIT_TAG` in `learner_interface/presence.py:506`) and deleting `freedom_ls/base/templates/partials/auto_exit_callout.html` and its includes at `freedom_ls/base/templates/account/login.html:9` and `freedom_ls/learner_interface/templates/learner_interface/dashboard.html:13`. `LOCKED_ITEM_TAG` stays a callout (`learner_interface/partials/locked_item_notice.html`, `views.py:1926-1930`, included at `_course_base.html:113`).
- Tests that pin the current behaviour: `freedom_ls/base/tests/test_middleware.py:129-142` (auto_exit never a toast); `freedom_ls/base/tests/components/test_messages_partial.py`; `freedom_ls/base/tests/playwright/test_toast_dismiss.py`; `freedom_ls/qa_helpers/toast_views.py` and `templates/qa_helpers/toast_playground.html` (QA playground, add a sticky case there).
- Existing messages shown as toasts to learners (all fine as is): `learner_interface/views.py:1217,1243` (pause), `:1514`, `:3357`, `:4295` (`DROPPED_ANSWERS_MESSAGE`), `course_applications/views.py:286,380,1019`, allauth messages ("You have confirmed ...", "Successfully signed in as ...") seen in `docs/user_manual/full_page/learner-create-an-account-step-04-full-page.png` (success toasts, the "good" reference in the idea).

## Item 1: Quiz pass-mark "complete" message

Screenshot `author-set-a-quiz-pass-mark-03.png` is the results page of a quiz with **no pass mark**.

- `freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html:25-81` is the results banner, a hand-built `div` (not `c-callout`): `border-border`/`bg-secondary` top strip for the no-verdict case (`:25-29`).
- No-verdict branch `:61-70`: `<c-icon name="complete" class="size-10 text-secondary">`, `<h1>Quiz complete</h1>`, wordy `<p>` "{title} has no pass mark, so there is no pass or fail — here is how you scored." Colours are neutral secondary (slate), not `success`.
- Compare passed `:53-60` (`text-success`, `border-success/30`, `bg-success` strip, "Quiz passed!" + "Well done for completing {title}.") and failed `:32-52`.
- Strip/border colour logic: `:26,29`. The score ring uses `quiz_verdict` too: `learner_interface/partials/exam_score_ring.html:40,48` (`text-secondary` for the no-verdict case, so a success tone needs changes here too).
- Verdict set in `learner_interface/views.py` (search `quiz_verdict`; `_quiz_score_line` area `:1405-1419`).
- Tests: `learner_interface/tests/views/test_form_runner.py:1349` ("Quiz passed!"), `:4021-4022` ("Quiz passed"/"Quiz not passed" absent for no pass mark), `:5883`. Playwright: `learner_interface/tests/playwright/test_course_self_pause_flow.py:126`, `educator_interface/tests/playwright/test_mark_moderation_flow.py:199`. No test asserts the "has no pass mark" sentence by grep.

## Item 2: Educator learner course page on phone

Screenshot is the learner's course page (Progress card), not the Courses tab.

- `freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html:21-31`: `c-panel-stat-row variant="inline"` of `c-panel-stat-tile variant="inline"`, labels Progress, Items completed, Quizzes passed, Learning time (+ "Quiz minimum" sub), Last completed (`:28-30`, value is `<c-date>` in `value_content` slot, sub is the item title).
- Tile: `PF templates/cotton/panel-stat-tile.html:41-45` forces the value to `text-2xl font-semibold` (so the date renders huge) and the label under it. Row: `PF templates/cotton/panel-stat-row.html:13` (2-col grid on phone, wrapping flex from md).
- Key:value alternative that exists in PF: `PF templates/cotton/panel-definition-list.html:18-19` (`layout="inline"`: label column beside value column, `text-sm`) with `panel-definition-row`. FLS already uses it on the same data in `educator_interface/templates/educator_interface/quick_views/learner_course.html:8-20` and on cards in `panels/learner_courses.html:81-85`. So this can be done in FLS with no package change.
- Panel class: `educator_interface/panels/learner/learner_course.py:376` (`template_name`).
- Tests: `educator_interface/tests/panels/learner/test_learner_course.py:232-234` (labels list), `test_panels.py:348,384`.
- Visual rule `visual.md:172` ("no bordered or tinted tile around each figure in a group of stats") already favours dropping tiles.

## Item 3: "No attempts left" chip repetition

Screenshot is the educator Dashboard "Needs attention" list.

- Chip: `educator_interface/templates/educator_interface/partials/learner_badges.html:11-26`. One `c-panel-status-badge` per flag, then `<span class="text-muted">{{ flag.reason }}</span>` when `flag.reason_adds_information` (`:22-24`). Used from `panels/dashboard_region.html:78`, `panels/cohort_needs_attention_region.html:11`, `panels/cohort_report_body_region.html:40`, `panels/learner_course_figures.html:20`, `panels/learner_courses.html:33,38`, `quick_views/learner_course.html:10`.
- Badge: `educator_interface/panels/common/report.py:38-41` (`flag_badge`: tone = severity, label = `flag.label`); template tag `educator_interface/templatetags/educator_tags.py:60-63`. `StatusBadge` is `panel_framework.views.StatusBadge` (PF).
- Source of copy: `freedom_ls/reports/at_risk.py:152-173` (`NoAttemptsLeftRule`: `label = "No attempts left"`; reason "No attempts left at {titles}." built `:173`; `reason_adds_information = True` `:157`). The rule's reason is also printed in report downloads (`reports/templates/reports/partials/flag_list.html:15`, `reports/templates/.../attention_entry.html`), so changing the string affects the PDF/report too. Wanted: badge label with the quiz name, e.g. "No attempts left: Capped Quiz". Options: build a per-flag badge label (FLS `flag_badge`) from the rule's titles, and set `reason_adds_information = False` for this rule.
- The same label is reused for the attempt cell: `educator_interface/panels/common/attempt_status.py:42-48` (`NoAttemptsLeftRule.label` badge in the Quiz results cell). A label change that includes the quiz name should not leak into this cell, where the quiz is the row.
- Tests asserting the strings: `educator_interface/tests/panels/learner/test_panels.py:973-974`, `educator_interface/tests/panels/learner/test_data_tables.py:1524-1539`, `educator_interface/tests/panels/cohort/test_data_tables.py:609-650`, `educator_interface/tests/panels/dashboard/test_panels.py:1002`, `educator_interface/tests/panels/common/test_attempt_status.py`, `reports/tests/test_at_risk.py:277,324`, Playwright `educator_interface/tests/playwright/test_learners_list_flow.py:461`, `test_learner_page_flow.py:198`.
- Manual text: `docs/user_manual/reference/about-learner-progress-and-at-risk-flags.md:91`; `docs/product/reports.md:9`.

## Item 4: Eye icon beside "Marked incorrect"

- Page: attempt review page (moderate a quiz mark). Verdict line: `educator_interface/templates/educator_interface/partials/quiz_attempt_verdict.html:9-32`. The eye is `include "panel_framework/partials/quick_view_button.html"` (`:27`) with `url=<sitting>/__quick-view?question=<id>` and `label="Mark details for question N"` (shown only when `can_moderate or mark.mark_moderation` and the system verdict is not `not_marked`, `:24-29`).
- What it opens: the quick view drawer for the question: `educator_interface/templates/educator_interface/quick_views/quiz_attempt_question.html` (system mark, moderated mark, mark history, and a "Change mark" footer button `:29-33`). Its purpose is to show mark details and moderation history and to open the moderate action. It is the "Mark details" button.
- Icon: PF partial `PF templates/panel_framework/partials/quick_view_button.html:12-16` hard-codes `<c-panel-icon name="quick_view">`. Semantic name `quick_view` maps to `eye` in every icon set: `freedom_ls/icons/mappings.py:28,102,176,250`; registered in `freedom_ls/icons/semantic_names.py:14`. Neighbours that use the same partial/icon on the same screens: staff name `educator_interface/templates/educator_interface/data-table-cells/staff_member.html`, learner name `data-table-cells/learner.html`, course/cohort rows `panels/learner_courses.html:16`, `panels/dashboard_region.html:71,98`, `partials/learner_course_quiz_title.html`. Same icon also: `show_password` (`mappings.py:31,105`) and `reveal_hidden`.
- Options: (a) new FLS semantic icon (e.g. `mark_details`) added to `semantic_names.py` + all four mapping dicts in `icons/mappings.py` (+ `icons/tests/test_mappings.py`), and an FLS-side trigger in `quiz_attempt_verdict.html` built from `c-quick-view-trigger` (PF) directly instead of the PF partial; or (b) PF change to give `quick_view_button.html` an `icon` parameter (package worktree). (a) needs no package change.
- Tests: `educator_interface/tests/playwright/test_mark_moderation_flow.py`, `educator_interface/tests/panels/learner/test_quiz_attempt.py`, `test_mark_moderation_action.py`. Docs page: `docs/user_manual/educator/moderate-a-quiz-mark.md`.

## Item 5: Give-extra-attempts page, top card and "3 left"

- Top section: same panel as item 2: `panels/learner_course_figures.html:12-33` (the Progress card with status badges and stat row). Fix once for items 2 and 5. Desktop `inline` row is a wrapping flex (PF `panel-stat-row.html:13`), which leaves ragged widths.
- "3 left": `educator_interface/panels/common/attempt_status.py:36-57` builds `first_line` = "{used} of {max} used" and `left_text` = "{left} left" (`:54`). Rendered by `educator_interface/templates/educator_interface/partials/attempt_status_lines.html:6-11` (muted second line `:8`). Used in `partials/learner_course_quiz_attempts.html:6` (table cell), `partials/learner_course_quiz_card.html:12` (phone card). `attempt_status_text` (`attempt_status.py:60-67`) composes the one-line form ("3 of 3 used, no attempts left", `:64-66`) for details rows and quiz attempt page `panels/learner/quiz_attempt.py:353`.
- Removing `left_text` for capped quizzes: change `attempt_status.py:54` (and the `:65-66` branch of `attempt_status_text`). Tests to update: `tests/panels/common/test_attempt_status.py:27,39,72,109`, `tests/panels/learner/test_learner_course.py:324,363,408-422`, `test_quiz_attempt.py:706,719`, `playwright/test_extra_attempts_flow.py:105`. Retain the "No attempts left" badge and "Next attempt opens ..." lines.
- Learner-side equivalent: `learner_interface/partials/attempt_decision.html:19-23` prints "Attempts: N of M used, K left." (the same redundancy; the learner list should be treated under item 10).

## Item 6: Roles on the Staff table

Screenshot is the Staff list (`educator-give-access-to-quiz-questions-06.png`, Hannah Weber has two org roles).

- Data table: `educator_interface/panels/staff/data_tables.py:55-152`. Columns `:124-147`: Staff member, Roles (`data-table-cells/staff_roles.html`), Role actions (`data-table-cells/staff_role_actions.html`), Staff member actions. Cards on narrow screens: `partials/staff_card.html` (`card_template_name` `:64`). Row data: `get_rows` `:101-120` sets `role_entries` (`educator_interface/staff.py:76-108`, `RoleEntry` `:33-73`: `target` org or cohort, `scope`, `named_cohorts` (first 2), `more_cohorts`, `full_scope`) and `actionable_roles` (`panels/staff/actions.py`).
- Roles column: `staff_roles.html:17-31` is one `li` per role (`min-h-20`) with name over scope; org roles say "Whole organisation" (`staff.py:25`), cohort roles show up to two cohort names and "+N more". Actions are a separate column: `staff_role_actions.html:12-20` aligns `min-h-20` lines with the roles column and includes `partials/staff_role_buttons.html:12-19`: "Deactivate role" (all roles) and "Change cohorts" (cohort roles only; the edit/pencil action) as `c-panel-button-table-cell` (PF), each with an `aria_label` naming role and person. Staff-level actions: "Add role" and "Deactivate staff member" in `data-table-cells/staff_member_actions.html`.
- The wanted two-column split (Organisation roles / Cohort roles) with minimal `[x]` and pencil buttons needs: a new cell template pair replacing Roles + Role actions, icon-only buttons (check `c-panel-button-table-cell` and `c-data-table-actions` in PF for icon-only support, else FLS wrapper; `aria_label` and 44px touch rules from `visual.md`), and a different card layout in `staff_card.html:13-21`. Modal destinations stay: `modal/deactivate_role_confirmation.html`, `modal/change_cohorts.html`. A cohort role grouped per cohort needs `RoleEntry.cohorts` (already a tuple) and a per-cohort deactivate (today Deactivate role removes the role everywhere: `row_action_urls.deactivate_role?user=&role=`). Confirm with the user whether `[x]` per cohort is wanted; the idea sketches it, but the current action is per role, not per cohort.
- Tests: `educator_interface/tests/test_staff.py` (19 matches incl. `:663` renders `staff_role_buttons.html`), `tests/panels/staff/test_data_tables.py`, `tests/panels/staff/test_config.py`, Playwright `tests/playwright/test_staff_table_layout.py`, `test_cohort_settings_staff_flow.py`. Skill: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` and `visual.md:136-138` (Staff table: Add role in the member actions column, per-role actions in Role actions column. This rule would change).
- Quick view for the same data: `educator_interface/templates/educator_interface/quick_views/staff.html`.

## Item 7: Organisation logo border

The screenshot named `learner-create-an-account-07.png` is the learner dashboard after signup, showing a course card with the "N / Northwind Logistics" circle overlapping the card header.

- `freedom_ls/content_engine/templates/cotton/organisation-mark.html:25-26`. `raised` (`:21-22`) swaps `ring-1 ring-border` for `ring-3 ring-surface shadow-md`: the thick ring. `size lg` = `size-12`.
- Raised is used at `freedom_ls/content_engine/templates/cotton/organisation-byline.html:34` and `freedom_ls/educator_interface/templates/educator_interface/partials/organisation_logo_preview.html:31`. The course detail page uses the non-raised mark (`learner_interface/templates/learner_interface/course_detail.html:130`).
- Fix: change `ring-3` to `ring-2` or `ring-1` (single place). The ring is the same colour as the card surface, so it acts as a cut-out gap, and thinning it may affect the overlap look.
- Tests: `freedom_ls/learner_interface/tests/components/test_organisation_mark.py`, `test_organisation_byline.py`, `freedom_ls/educator_interface/tests/test_scoping.py`.

## Item 8: Every learner-facing "not passed" string

- `course_form_complete.html:35` `Quiz not passed` (h1 of the failed banner). Wanted: "Quiz failed". Test: `learner_interface/tests/views/test_form_runner.py:1357` (`"Quiz not passed" in ...`), `:4022` (absent).
- `learner_interface/views.py:1411-1419` `_quiz_score_line`: returns "{score} · Passed" / "Not passed" (docstring says verdict left off with no pass mark). Shown on the paused-course results panel (`learner_interface/templates/learner_interface/course_paused.html`). Test: `learner_interface/tests/views/test_course_paused.py:328` (`"50% · Not passed"`).
- `freedom_ls/learner_progress/mark_moderation.py:60-77` `_verdict_flip_summary`: notification text "Attempt N is now passed / not passed, with a score of X/Y." (a learner notification via comms). Tests: `learner_progress/tests/test_mark_moderation.py:393,433`.
- Related copy to review in the same pass: the failed-banner subtext `course_form_complete.html:38-52` ("You needed {N}% to pass. ..."), `partials/attempt_decision.html:13` ("You passed this quiz, so it can't be retaken."), `partials/disturbance_note.html:10` ("Your attempt was failed with a score of 0."), `course_form.html:67` ("... your attempt ends and is failed ..."), `course_form_page.html:155`.
- Educator side already says "Failed" (`passed_badge`, "Failed most recent quiz"): not part of this.
- Manual pages quoting the copy: `docs/user_manual/author/set-a-quiz-pass-mark.md:74,89-94,118`, `author/limit-quiz-attempts.md:132`, `author/set-quiz-disturbance.md:122`, `learner/retake-a-quiz.md:57,89,129-134`; `claude_plugins/fls-dev/resources/mockup_shells.md:175` ("Quiz not passed" in a mockup note); `.claude/agent-memory/sdd-qa-data-helper/reference_free_text_survey_command.md:26`.

## Item 9: Learner interface system-information inventory

Mechanisms in use (learner-facing), with where each lives:

1. `<c-callout>` (`freedom_ls/base/templates/cotton/callout.html`; CSS `tailwind.components.css:350-397`; theme overrides `themes/first_class/.../theme.css:165-177`). Static toned box with icon + optional bold title. Tones info/success/warning/error. `role=alert` for error, `role=status` for success. Current learner uses:
   - Quiz start: `course_form.html:60` (time limit, info), `:65` (disturbance rule, info, `data-testid="disturbance-callout"`).
   - `partials/attempt_decision.html:16` (No attempts left, warning, title + "You have used all N attempts.").
   - Results: `course_form_complete.html:100` (stored score outdated, info).
   - Quiz runner: `course_form_page.html:271-288` (5 and 1 minute warnings, warning, driven by Alpine `examCountdown`, `learner_interface/static/learner_interface/js/alpine-components.js:563-653`; text copied into live regions by `_copy` `:631`, so a toast replacement must keep the sr-only polite/assertive announcements, `course_form_page.html:289-290`).
   - Auto-exit: `base/templates/partials/auto_exit_callout.html` (warning, `data-testid="auto-exit-callout"`), included on login `base/templates/account/login.html:9` and dashboard `learner_interface/templates/learner_interface/dashboard.html:13`. Messages built by `learner_interface/presence.py:361-391` (`_exit_message`; the logout variant is "You were signed out because there was no activity on {title} for {duration}. Sign in to carry on.{ended}"; the dashboard variant is "There was no activity on {title} for {duration}, so we brought you back here.{ended} <a>Go back to {course}</a>", containing an HTML link, so a toast must render the safe string), added by `perform_auto_exit` at `presence.py:497-507`.
   - Locked item: `partials/locked_item_notice.html:11` (warning, from message tagged `locked_item`, `views.py:1926-1930`).
   - Course detail: `course_detail.html:75` (warning). Note skill `learner-interface/SKILL.md:21` says course detail takes no callout.
   - Pause form error: `partials/course_pause_form.html:13`. Quiz errors: `form_engine/templates/form_engine/partials/answer_errors.html:11,17`, `form_declaration.html:27`, `learner_interface/partials/revision_feedback.html:29` (result + explanation, success/error). Applications: `course_applications/templates/course_applications/applicant_details.html:12`, `check_your_answers.html:26,87`, `form_page.html:30`.
2. Hand-built boxes (not `c-callout`): the quiz results banner `course_form_complete.html:25-81` (rounded border + 1.5 top strip + big centred icon + h1, i.e. the "big icon centre top" pattern the idea mentions); the non-quiz "Form complete!" banner `:200-216`; "Review incorrect answers" cards `:118-189` (`border-error/20`); `learner_interface/partials/revision_end.html:6` (success circle); `revision_feedback.html:13,18` (tinted options, per `visual.md:112`); `comms/templates/comms/notification_list.html:73-76`, `partials/closed_note.html`, `partials/thread.html:73`, `partials/thread_status.html` (messaging), `course_applications/.../claim.html:54`, `partials/claim_link_notice.html:26-29,90` (plain `text-error` / `text-muted` + `role`), `learner_interface/templates/learner_interface/course_paused.html:33`.
3. Muted plain lines under headings: `partials/presence_notice.html:7` ("This page needs some activity at least every {N}.", `text-sm text-muted`, rendered as a subtitle) included at `course_topic.html:8` (inside the `item_page_title` block, directly under `partials/page_title.html`) and `course_form.html:33` (under the h1 in the eyebrow/title stack). This is the item "needs activity message looks like a subtitle". Also `partials/learning_time_shortfall.html:14` (item 11) and `attempt_decision.html:13,20,29-34`.
4. Error-page card: `base/templates/cotton/error-page.html` (icon disc + mono status eyebrow + h1 + text). Used by `accounts/templates/accounts/lockout.html:10` (the `reference-about-sign-in-and-passwords-02.png` screenshot; its "Forgotten your password? Reset it now ..." footer is a plain `text-sm text-muted` line `:32-36`), and `base/templates/{400,403,404,429,500,503}.html`. This is the "page a person cannot use" pattern from `visual.md:86`.
5. Django messages -> toast (`_toast.html`; see the infrastructure section). Examples above.
6. Native `<dialog>` modal: `learner_interface/partials/presence_clock.html:35-54` ("Are you still there?" with a countdown) and the exit dialog in `course_form_page.html` (Leave and save). Not a callout; keep as is.
7. Course content `c-admonition` (`content_engine/templates/cotton/admonition.html`) and other markdown widgets: out of scope.

Pages named in the idea, mapped:
- `author-show-incorrect-answers-after-a-quiz-02.png`: results page for a passed quiz: `course_form_complete.html:25-60` (bordered banner, `border-success/30` + `bg-success` strip + success icon). It looks like a hand-built admonition-ish card.
- `reference-about-sign-in-and-passwords-02.png`: `accounts/lockout.html` (above).
- Create-account step 04 toast: allauth success messages as toasts (see infrastructure).
- `learner/leave-a-timed-quiz.md` callout: `course_form.html:64-72` (disturbance info callout) plus `presence_notice`; the learner-side companion on the runner is the exit dialog text in `course_form_page.html:150-160`; result side `partials/disturbance_note.html`.
- `learner/retake-a-quiz.md` "no attempts left": `partials/attempt_decision.html:15-18` (a warning callout with title "No attempts left"), appearing on the results page (`course_form_complete.html:85`, `item_class="mb-8"`) and start page (`course_form.html:55`). Tests: `learner_interface/tests/views/test_form_attempt_limits.py:136-193,452,507,530`, `test_form_runner.py:4775`, `test_course_access.py:1481`.
- `stay-active-on-a-timed-page.md`: both messages come from `perform_auto_exit` (see auto-exit above). Playwright: `learner_interface/tests/playwright/test_presence_flow.py:186,230`; pytest: `learner_interface/tests/views/test_presence_auto_exit.py:214-427`, `base/tests/test_middleware.py:129-142`.
- `set-a-quiz-time-limit.md` callouts: start-page limit callout `course_form.html:59-63` (sentence: "This quiz has a time limit of X. The clock starts when you press Start Form and does not stop if you leave. When time runs out, your quiz is submitted with the answers you have saved.") and the 5/1-minute callouts `course_form_page.html:265-291` (copy "5 minutes left. When time runs out, your quiz is submitted with your saved answers." and "1 minute left. This page is saved and submitted when time runs out."; the 5-minute one shows only when `form.time_limit_minutes > 5`). Tests: `learner_interface/tests/views/test_form_quiz_time_limit.py:886-887` (`FIVE_MINUTE_COPY`, `ONE_MINUTE_COPY`), Playwright `learner_interface/tests/playwright/test_form_flow.py:922,971-990` (look for `five-minute-warning` testids), `test_form_runner.py:5599`. Toast copy for these must remain the same text used by the live regions (`politeWarning`).
- `set-an-inactivity-rule.md` "needs activity" message: `partials/presence_notice.html` (item 3 above). Tests: `learner_interface/tests/views/test_presence_rule.py:71-139`.

Toast gaps for the new rules: (a) persistence per message (above); (b) no way to raise a toast from JS for the 5/1-minute warnings; (c) toast text is one `<p>` with no title/link styling, though the auto-exit message carries a link; (d) the toast is `fixed` bottom (right on `md+`) and hides the quiz footer/answer area on a phone (see `toasts-bottom-viewport` done spec: `spec_dd/3. done/2026-05-06_07:52_toasts-bottom-viewport/research_toasts.md`).

## Item 10: Quiz start page settings in prose

Start page template: `learner_interface/templates/learner_interface/course_form.html`, rendered by `learner_interface/views.py:2757-2838` (`_form_start_page`; context `question_count`, `page_count`, `attempt_decision`, `disturbance_rule`, `disturbance_duration`, `start_learning_shortfall`, `presence_rule`).

Where each setting appears today:
- Questions and pages: chips from `form_engine/templates/form_engine/partials/form_facts.html:7-14` (included at `course_form.html:48-50`, `flex flex-wrap justify-center`). Time limit chip `:15-19` (`quiz_time_limit_text`, `form_engine_tags`).
- Time limit sentence: callout `course_form.html:59-63`.
- Pass mark: **not shown on the start page at all** (`form.quiz_pass_percentage`, `views.py:1405`). It appears only after a sitting (`course_form_complete.html:40-50`). Adding it to the key-value list is new data.
- Attempts: `partials/attempt_decision.html:19-23` "Attempts: N of M used, K left." paragraph (`data-testid="attempt-count"`), `:11-14` passed note, `:15-18` no attempts left callout, `:24-37` wait countdown ("You can try again at {time} (in {duration})", Alpine `attemptCountdown`, `learner_interface/static/learner_interface/js/alpine-components.js:493-550`).
- Auto-exit / disturbance: callout `course_form.html:64-72` (the "Automatically exits after {time}" idea; `disturbance_rule.outcome` auto_fail vs marked; `disturbance_duration` from `views.py:1701-1710`). The idle rule (`presence_rule`) is the separate subtitle line (`presence_notice.html`).
- Min learning time: `partials/learning_time_shortfall.html` at `course_form.html:73`.
- Previous attempts summary: `learner_interface/partials/exam_previous_attempts.html` (`course_form.html:53`).

Reusable components for a key-value list on the learner side: none learner-specific. PF `c-panel-definition-list`/`-row` are `panel-` prefixed (educator/panel-framework pages). `visual.md:149` says record facts use a definition list. A learner-side cotton component (e.g. `<c-facts>`) would be new, in `freedom_ls/learner_interface/templates/cotton/` or `freedom_ls/base/templates/cotton/`. Also `chip` (`base/templates/cotton/chip.html`) for the current pills.

Tests: `form_engine/tests` for `form_facts` (grep before editing), `learner_interface/tests/views/test_form_runner.py:5599` (limit sentence), `test_form_attempt_limits.py`, `test_form_disturbance.py:450,593-620`, Playwright `test_form_flow.py:922,1096`.

## Item 11: Minimum learning time on topic pages

- Sentence: `learner_interface/templates/learner_interface/partials/learning_time_shortfall.html:12-25`: "{subject} opens after {time left} more learning time {in {part}|on the course|on this page}. You have {spent} of {required}." (`:14-17`), plus idle line "Learning time only counts while you're active on the page." (`:19`) and sr-only status (`:23`). Static when `counting` is false (quiz start page); bound to Alpine when `counting` (`x-show="learningWaiting"`, `x-text="learningLeftText"` etc.).
- Placement: `course_topic.html:18-24` includes `partials/presence_clock.html:58-60` above the footer (`mt-8`, `shortfall_class="mx-auto max-w-reading"`), with the sentence in its own block above the `c-player-footer`. The disabled Next button: `course_topic.html:35-49` (`id="learning-time-next"`, `aria_describedby="learning-time-reason"`).
- The wanted "Time left MM:SS [Next]" beside the button means moving the text into the footer (`cotton/player-footer.html:28-42`, left slot holds Previous, then `{{ slot }}`), or making the shortfall a slot in the same row as the button, keeping `aria-describedby`, `data-testid="learning-time-reason"`, and the sr-only status. The clock format today is a duration phrase ("40 seconds", `learning_duration_text` in `learning_time_tags`, JS `_formatLearningDuration` in `presenceClock`, `alpine-components.js:686-1010`; findings: `learningLeftText` `:806`), not MM:SS, so a formatter is needed (there is `formatClock` already used by `examCountdown`, `:613`).
- Quiz start page uses the same partial with `counting` off (`course_form.html:73`, `:83-85,93-95` disabled start/retry buttons through `attempt_decision.html#attempt-retry-button`), so item 13 and this item interact.
- Tests with the sentence: `learner_interface/tests/views/test_minimum_learning_time.py:136-138,298`, `tests/views/test_form_minimum_learning_time.py:228-367` (incl. exact text at `:241`), Playwright `tests/playwright/test_minimum_learning_time_flow.py:50-182`. Educator counterpart is separate: `educator_interface/partials/learning_time_against_minimum.html`.

## Item 12: Password rules on set-new-password vs signup

- Reset-from-key page (`docs/user_manual/learner/reset-a-password.md`, image-2): FLS does **not** override `account/password_reset_from_key.html`, so allauth's own template (`.venv/lib/python3.13/site-packages/allauth/templates/account/password_reset_from_key.html`) renders it via `{% element fields form=form %}`, which prints each field's `help_text`. allauth's `password1` help text is `password_validators_help_text_html()` (a `<ul>` of Django validator help from `AUTH_PASSWORD_VALIDATORS`, `config/settings_base.py:262-276`: similarity, min length 10, common, numeric; `config/settings_dev.py:29` sets it empty in dev). The `<ul>` is styled by the global base rule `tailwind.components.css:60-68` (`list-disc list-outside ml-6 space-y-2`), hence "big bullets".
- Set password (first password) page: `freedom_ls/base/templates/account/password_set.html:22` uses the same `{% element fields form=form %}`, so it shows the same list. Change-password panel: `freedom_ls/accounts/templates/accounts/panels/password.html` (check if it renders help text).
- Signup: `freedom_ls/base/templates/account/signup.html:19-26` loops `form.visible_fields` and prints only `{{ field.label_tag }} {{ field }}` and errors, never `field.help_text`, so no rules show. Form: `freedom_ls/accounts/forms.py:343` `SiteAwareSignupForm` (via `config/settings_base.py:466-473` `ACCOUNT_FORMS`). All password forms get the show/hide widget via `ShowHidePasswordFormMixin` (`forms.py:305-320`, widget template `accounts/templates/accounts/widgets/show_hide_password.html`).
- Decision (Answers): show rules compactly on both, before typing. Plan: one shared compact include (e.g. `base/templates/partials/password_rules.html` or a cotton component) fed by `password_validators_help_texts()` (list of strings, not the HTML `<ul>`), placed above/under the password1 field on signup, set-password, reset-from-key (needs a new FLS override `account/password_reset_from_key.html` because none exists), and probably change-password; the allauth field's own help text should be hidden to avoid showing twice (`field.help_text = ""` in `ShowHidePasswordFormMixin.__init__` or a custom `elements/field`). The rules text itself is Django's validator copy ("Your password can't be too similar to your other personal information." etc.).
- Tests: `freedom_ls/accounts/tests/test_allauth_pages.py:132,234-252,346`, `accounts/tests/test_forms.py:818,875-891`, `accounts/tests/playwright/test_signup_flow.py`, `tests/password_validators.py` (`EMAIL_SIMILARITY_VALIDATORS` helper).

## Item 13: Disabled "retry quiz" button illegible

Screenshot: `image-5.png`, a pale blue rectangle with no readable label (primary-variant disabled button in the player footer).

- Component: `freedom_ls/base/templates/cotton/button.html:42-66` (`class="btn btn-{{ variant }}..."`, `disabled` attribute `:49`).
- Disabled style: `tailwind.components.css:209-214` only `disabled:opacity-50 disabled:cursor-not-allowed`. `.btn-primary` (`:216-219`) is `bg-primary text-on-primary`, so at 50% opacity it is white text on a washed-out blue: contrast collapses. `first_class` theme `.btn` (`themes/first_class/.../theme.css:93-97`) does not add a disabled rule. Secondary (`:223-226`) at 50% fades to a faint outline. There is no `--color-disabled*` token (`themes/default/.../theme.css`). Hover still applies (`hover:bg-primary-hover`).
- Disabled retry/start buttons are rendered by `learner_interface/templates/learner_interface/partials/attempt_decision.html:41-58` (`#attempt-retry-button` partial, a `<form method=get>` with `c-button type=submit disabled`) used from `course_form_complete.html:292`, `course_form.html:85,95,98`. Other disabled uses: `course_topic.html:36-48` (Next, Finish Course), `base/templates/cotton/pagination.html:28,41,105,118`.
- JS that toggles them: `attemptCountdown` (`learner_interface/static/learner_interface/js/alpine-components.js:493-550`) and `presenceClock` (button by id, `:686-1010`); they set/remove `disabled`, so a CSS-only fix is enough, and a `[disabled]` and `aria-disabled` selector matters too.
- Fix target: `.btn:disabled` (readable muted fill/text per variant, keep cursor-not-allowed, no hover change). Tests: add to `freedom_ls/base/tests` (component) and a Playwright contrast/visibility check (`ds:playwright-tests`).

## Cross-cutting notes

- Items 1, 8, 9, 10, 11, 13 are learner interface: one new rule set in `claude_plugins/fls-dev/skills/learner-interface/SKILL.md` (callout vs toast vs centred-icon vs key-value facts vs plain muted text) is the natural deliverable from the idea ("make some rules"), and the `learner-quiz-ux` idea (`spec_dd/1. next/learner-quiz-ux/idea.md`) is just three bullets already covered (standard alerts, key-values on start pages, clearer messages). Fold it in and retire it from the roadmap per Answers.
- Items 2-6 are educator interface (panel framework). `visual.md` and `educator-interface/SKILL.md` apply there; panel framework generic rules live in the PF package (`claude_plugins/panel-framework/resources/visual_checklist.md` in the package checkout), so a rule about stat rows or icon-only role buttons would be a package change.
- Item 4 is the only one where the natural fix may touch the package (the partial hard-codes the icon name); FLS can avoid it.
- Item 7, 13 are base-component/CSS fixes affecting every page that uses the component; rebuild Tailwind with `npm run tailwind_build`.
- Items 2, 5 share one template (`learner_course_figures.html`); items 8 and 1 share `course_form_complete.html`; items 9, 10, 11 share `course_form.html`, `attempt_decision.html`, `presence_notice.html`, `learning_time_shortfall.html`, so plan them as one "learner quiz start and results" group.
- Idea's image refs `.../main/docs/user_manual/images/...` are in the repo at `docs/user_manual/images/`; screenshots will need regenerating after the changes (user-docs).

status: ok
