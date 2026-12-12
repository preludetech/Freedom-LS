# Research: codebase (manual-render-4 bugs)

All paths are relative to the worktree root. Line numbers are as read on this branch.

## 1. Give extra attempts hidden from a cohort admin

**Where the check is wrong**
- `freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py:99-100`:
  `ExtraAttemptsActionMixin.permission_object` returns `self.learner(ctx).organisation`.
  The mixin sets `capability = CHANGE_LEARNER_REGISTRATION` (line 73).
- `CHANGE_LEARNER_REGISTRATION = "freedom_ls_learner_management.change_learnercourseregistration"`
  is defined at `freedom_ls/educator_interface/panels/common/registration_actions.py:81-83`.
- One mixin serves four actions, so one fix covers them all: `GiveExtraAttempts` (181),
  `GiveExtraAttemptsFromReview` (246, attempt review page), `GiveExtraAttemptsOnCourse` (351,
  learner course page, the bug's page) and `RevokeExtraAttempts` (361). `CourseRowExtraAttemptsMixin`
  (304) supplies `course_progress()` = `ctx.instance` and inherits `learner()` =
  `course_progress(ctx).learner` (line 92-93).

**The permission system**
- `freedom_ls/learner_management/capabilities.py:175-208`, `can(user, capability, scope)`: superuser,
  site grant, organisation grant (`_granted_organisations`), then cohort grants
  (`_granted_cohorts`). For `scope` a `Cohort` it matches the cohort; for a `Learner` it matches any
  `CohortMembership(learner=scope, cohort__in=granted cohorts)`. For an `Organisation` scope a cohort
  grant never passes. All grants need an active `StaffMember`.
- `_can_on_organisation` (line 211-219) is the deliberate org-only form, used by
  `can_view_course_questions` / `can_moderate_quiz_marks`. So an `Organisation` object is right for
  those, wrong for registration changes.
- Precedent for the right object: `RestartCourseAction` (`panels/learner/actions.py:363-368`, extends
  `LearnerRestart` in `registration_actions.py:287`, same capability) overrides nothing, so the
  framework default scope object (the Learner page instance) is checked; the learner is
  `ctx.instance`. Cohort-level roles pass there. `AddToCohortAction`-style code at
  `panels/learner/actions.py:466-476` returns a `Cohort` or `ctx.scope_object()`.
- Contrast: `panels/learner/actions.py:729` and `panels/learner/mark_moderation_action.py:96-97`
  return the organisation on purpose (org-only capabilities). `mark_moderation_action.py` also
  overrides `has_permission` (99-103).
- `panels/common/course_page.py:61-69` shows the row-subject form: `can(request.user, capability,
  subject)` with a Cohort/Learner subject, `can_on_any(...)` (`learner_management/queries.py:1104`)
  when no subject.

**Fix object**: `permission_object` should return `self.learner(ctx)` (a `Learner`, which `can()` resolves
through `CohortMembership`), not `.organisation`. An org admin still passes through the organisation
grant (`_organisation_of(Learner)` at capabilities.py ~line 100). Check that `learner(ctx)` is cheap at
the point the framework calls `permission_object` (before a row is named on the course page:
`course_progress` = `ctx.instance`, so fine; on `GiveExtraAttemptsFromReview`, `quiz_attempt_facts`
is used and is the only heavier path).

**How the button gets shown**: `learner_course.py:309-349` `_give_placement_id` -> `offered_at_standing`
(extra_attempts_actions.py:292) sets `QuizResultRow.give_placement_id`; template
`educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html:7-10`
also needs `row_action_urls.give_extra_attempts`, which is present only when the action passes
`has_permission`. The table action is registered at `learner_course.py:448`.

**Tests**: `freedom_ls/educator_interface/tests/panels/learner/test_extra_attempts_actions.py`
(`test_a_viewer_without_the_capability_gets_no_button_and_no_dialog` line 193,
`..._writes_nothing` 206, `test_a_course_page_viewer_without_the_capability_gets_a_403` 600,
revoke 743); `tests/invariants/test_permission_matrix.py` and `test_organisation_isolation.py`
(check they list the extra-attempts actions); `tests/panels/learner/test_learner_course.py`.
No existing test gives a cohort-level role these actions; add one.

## 2. Inactivity warning and the full-width outline

**Files**
- Dialog markup: `freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html`.
  Root `<div x-data="presenceClock" class="contents">` (line 15-16) holds a native
  `<dialog x-ref="dialog" ... class="m-auto w-[min(28rem,...)] ... backdrop:bg-black/50">` (35-54).
  The dialog has no `modal-backdrop-host` and none of the side-panel classes.
- Included from `course_topic.html:21,23` (inside `<c-page flush>` > `div.space-y-8`),
  `course_form.html:13`, `course_form_page.html:60`, `form_declaration.html:11` (directly in
  `{% block content %}`).
- JS: `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js:676`
  `Alpine.data("presenceClock")`; `_openDialog()` at 882-893 closes every
  `dialog.side-panel-dialog:modal` (line 889) then calls `dialog.showModal()`. `tick()` 847-858,
  `_reset()` 867, `onCancel` 878.
- Outline layout: `freedom_ls/base/templates/_base_interface.html`. The outline is itself a
  `<dialog class="side-panel-dialog ..." data-shell-navigation>` (line 240-260) that is a direct child
  of `div.side-panel-grid.grid` (217). CSS (inline `<style>` 16-136, `@layer components`):
  `.side-panel-grid { grid-template-columns: minmax(0,1fr) }` (24);
  at lg+ `.side-panel-grid:has(> .side-panel-dialog[open]) { grid-template-columns: var(--sidebar-width,16rem) minmax(0,1fr) }` (125);
  `.side-panel-dialog { position: sticky; height: calc(100vh - var(--sidebar-top)); width:100% }` (128-133).
  Below lg: `.side-panel-dialog { position: fixed; inset: 0; width:100%; height:100% ... }` (44-66) and
  `[open]` gets `display:flex; opacity:1` (94-99). `_course_base.html:48` sets `--sidebar-width:20rem`.
- Docked panel controller (in the package, not in this repo):
  `.venv/lib/python3.13/site-packages/panel_framework/static/panel_framework/js/shell-components.js:61`
  `Alpine.data("sidePanel")`. It docks with `dialog.show()` on desktop and `showModal()` below lg;
  `_mqHandler` (230-245) closes the dialog on a breakpoint flip and re-docks via
  `_dockOnceNoModalIsOpen` (284-297), which queries `document.querySelector("dialog:modal")` and waits
  for that modal's `close` before docking; `_restoreDesktopState` 269-277; `close` listener 123-138
  sets `open = dialog.open`.

**Static finding, root cause not proven**. Nothing in the repo toggles a class on the outline when the
presence dialog opens, and the presence dialog is not a grid item (it sits inside `#interface-main`).
The existing Playwright test `learner_interface/tests/playwright/test_presence_flow.py:452-477`
(`test_the_warning_leaves_the_desktop_outline_column_open`, 1920x1080) already asserts the column
stays `[open]` through the warning, so the bug needs a different trigger: the reproduction is at
1280x800 on course page `/courses/<slug>/` with an outline group expanded. Candidates for the plan to
test in a browser first, in order of likelihood:
1. The `.side-panel-grid:has(> .side-panel-dialog[open])` two-column rule and the sticky/`100vh`
   rules apply to any `dialog` carrying `side-panel-dialog`; check whether the presence dialog
   (or its `::backdrop`) causes the outline dialog to lose `[open]` (the sidePanel `close` listener
   at shell-components.js:123 and `_mqHandler`) so the grid falls back to the one-column rule
   (line 24-26). A one-column grid with the outline still rendered would read as "outline stretches
   across the whole page", with the content pushed below / behind the backdrop.
2. `_openDialog()` line 889 `:modal` selector: at 1280 the docked column is non-modal, so should be
   untouched; confirm in a real browser (Chromium vs Playwright clock) that `:modal` does not match it.
3. The Alpine nested `x-data` quirk the sidePanel comments describe (shell-components.js:68-77):
   `presenceClock` is a nested scope inside `sidePanel`; a same-named property (`open`, `dialog`,
   `text`, `leaving`) set from the inner scope can fall to the ancestor. `presenceClock` uses
   `$refs.dialog` (line 883), and `sidePanel.init` stores `this.dialog`; `$refs.dialog` in the clock
   resolves through ancestor scopes, so check it resolves to the presence dialog, not another
   `x-ref="dialog"`. (The outline's ref is `panelDialog`, so unlikely.)
Fix needs a reproduction (`qa_manual_inactivity_auto_exit`, 45 s rule, 20 s warning, viewport 1280x800,
expand an outline group first) before choosing; add a Playwright regression at that width.

**Tests**: `learner_interface/tests/playwright/test_presence_flow.py` (lines 430-477 outline cases at
375 px and 1920 px; the dialog cases 129-238); `learner_interface/tests/demo_content/test_minimum_learning_time.py`;
`learner_interface/tests/test_middleware.py:557`.

## 3. Pass mark column shows "None"

- `freedom_ls/educator_interface/panels/learner/learner_course.py:287-289`, in `_quiz_row`:
  `pass_mark=("None" if quiz.pass_percentage is None else f"{quiz.pass_percentage}%")`.
  Field `QuizResultRow.pass_mark: str = ""` (235). Attempt child rows leave it `""`.
- Column: `learner_course.py:413-418` `Column(header="Pass mark", template_name=text, attr="pass_mark")`.
- Same string also feeds the card template
  `educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html:17`
  (`<c-panel-definition-row label="Pass mark">{{ object.pass_mark }}`), so the card view changes with it.
- Quick view says "No pass mark": `panels/learner/quiz_attempt.py:254` and `:333`; template
  `educator_interface/templates/educator_interface/quick_views/quiz_attempt.html:6,24`.
- Dash convention: `_percentage_text` (`learner_course.py:217-218`) returns `""` for None;
  `best` and `latest` columns show an empty cell, not a dash. A dash glyph has no existing helper in this
  file; grep for the dash/em dash the panels already use before inventing one (`"—"` / `"–"` did not
  match in `learner_course.py`).
- **Tests to update**: `educator_interface/tests/panels/learner/test_learner_course.py:571-583`
  `test_a_quiz_without_a_pass_mark_reads_none_and_shows_no_result` asserts `quiz_row[-3:-1] == ["None", ""]`
  (rename and change). Also line 229 `test_a_quiz_row_shows_attempts_best_latest_pass_mark_and_result`
  (pass-mark present, unchanged). Quick-view tests in `tests/panels/learner/test_quiz_attempt.py:292,1371`
  stay as they are.

## 4. Two "Accounts" groups in Site administration

- `config/settings_base.py:135` `"freedom_ls.accounts"` and `:167` `"allauth.account"` (also `:166`
  `"allauth"`, `:168` `"axes"`). No other settings file lists `allauth.account` (grep clean; no
  `account.emailaddress` string refs outside migrations/venv).
- FLS: `freedom_ls/accounts/apps.py:4-8` `AccountsConfig`, `name="freedom_ls.accounts"`,
  `label="freedom_ls_accounts"`, `verbose_name="Accounts"`. `AUTH_USER_MODEL = "freedom_ls_accounts.User"`
  (settings_base.py:347). Leave unchanged (answers.md).
- allauth: `.venv/.../allauth/account/apps.py:9-11` `class AccountConfig(AppConfig)`, label `account`
  (default from name), `verbose_name = _("Accounts")`. That is the group holding "Email addresses".
- **Label collision**: allauth's label is `account`, FLS's is `freedom_ls_accounts`, so no model-label
  clash. A custom config must keep `name = "allauth.account"` and `label = "account"` (migrations,
  `ACCOUNT_*` settings, permissions `account.*` depend on the label). Only `verbose_name` changes:
  ```python
  from allauth.account.apps import AccountConfig
  class EmailAddressesConfig(AccountConfig):
      verbose_name = "Email addresses"
  ```
  then replace `"allauth.account"` in INSTALLED_APPS (`settings_base.py:167`) with the dotted path to
  that class. Do not set a second `default = True` in the same module as AppConfigs that Django would
  auto-pick; list the dotted class path explicitly.
- No existing example in the repo overrides a third-party AppConfig (all 40 `apps.py` under
  `freedom_ls/` are FLS apps; each sets `verbose_name`). Place the new class in a repo module that is
  not itself an installed app, or in `freedom_ls/accounts/apps.py` (next to `AccountsConfig`), e.g.
  `AllauthAccountConfig`, so no new app/migration module is needed. Importing allauth in
  `freedom_ls/accounts/apps.py` at module import is safe (`apps.py` is imported at app registry load;
  allauth's `AccountConfig` module only imports `AppConfig` and translation helpers, but its `ready()`
  imports models, which is unchanged).
- Admin site: Unfold admin (`UNFOLD` dict at settings_base.py:357); grouping is by `app_label` +
  `verbose_name`, no custom `get_app_list` in `config/`. Admin list sorts by app name.
- **Tests**: none for admin grouping. A small test could assert `apps.get_app_config("account").verbose_name`
  differs from `apps.get_app_config("freedom_ls_accounts").verbose_name`. Related:
  `freedom_ls/accounts/tests/` (no apps/config test present).

## 5. "Site signup policys"

- `freedom_ls/accounts/models.py:210-231` `class SiteSignupPolicy(SiteAwareModel, TimestampedModel)`;
  its `Meta` (223-228) only has `constraints`. No `verbose_name` / `verbose_name_plural`, so Django
  derives "site signup policy" + "s".
- Fix: add `verbose_name_plural = "site signup policies"` (and optionally `verbose_name`, which
  derives correctly already) to that `Meta`.
- **Migration needed**: yes in effect. Django stores `verbose_name_plural` in `AlterModelOptions`;
  `makemigrations` will generate `0008_alter_sitesignuppolicy_options.py` (latest is
  `0007_alter_user_email.py`; the CLAUDE.md rule is to always run `makemigrations`; existing migrations
  must not be edited). It is a state-only operation (no SQL). Check whether `contrib/conformance`
  tests or a CI "no missing migrations" check would otherwise fail.
- **Tests/refs**: `accounts/tests/test_models.py`, `test_views.py`, `test_middleware.py`, `test_forms.py`
  use `SiteSignupPolicy` but not its plural name. `SiteSignupPolicyAdmin` is at
  `accounts/admin.py:91`. `deadlines/tests/test_force_delete.py:50` shows a plural-name usage pattern
  for other models (counts keyed by `verbose_name_plural`); the user-erasure plan in
  `freedom_ls/accounts/admin.py` (`USER_ERASURE_CASCADE_MODELS`) may print plural names; grep
  `verbose_name_plural` in `accounts` before changing for any test that asserts the old string.

## 6. Effective deadline policy shows code names

- `freedom_ls/deadlines/admin.py:145-172` `effective_deadline_policy` (`@admin.display(description=
  "Effective deadline policy")`). It builds `lines = [(field, _policy_value_text(field, getattr(policy,
  field)), policy.sources[field]) for field in CONFIG_FIELDS]` and renders
  `format_html_join("", "<li>{}: {} ({})</li>", lines)` -- the first tuple member is the raw code
  name, which is the bug. Then an "Access ends: ..." line (163-167).
- `_policy_value_text` (135-142) renders bools as On/Off, 0 on `LIMIT_FIELDS` as "No limit",
  timedelta via `str()`, strings via `.replace("_", " ").capitalize()`.
- Attached to `CourseProgressAdmin` by `setattr` at 400-423 (readonly field and a "Deadlines" fieldset).
- Field list: `freedom_ls/deadlines/models.py:244-257`: `SWITCH_FIELDS` (mark_overdue, close_items,
  end_course_access, notify_educators, learners_may_pause), `LIMIT_FIELDS` (max_pauses, max_pause_days),
  `CONFIG_FIELDS` = switches + `grace_window` + `after_access_ended` + limits.
- **Where form labels come from**: the abstract `DeadlineConfigFields` (models.py:269-311) declares the
  fields with no `verbose_name`; `_switch_field` (260-266) sets only choices/default/help_text. The forms
  (`DeadlineConfigForm` admin.py:426, `SiteDeadlineConfigForm` 437, the `_DeadlineConfigAdmin` family
  from 447) are `ModelForm`s with `fields = list(CONFIG_FIELDS)` and set no `labels`. So the labels are
  Django's default `capfirst(name.replace("_", " "))` from the model field: "Mark overdue",
  "Close items", "End course access", "Grace window", "After access ended", "Max pauses". That is the
  single source to reuse: `capfirst(SiteDeadlineConfig._meta.get_field(field).verbose_name)` (or any
  concrete layer model; `DeadlineConfigFields._meta` also works on the abstract class for local fields).
  `list_display = ["__str__", *CONFIG_FIELDS]` (admin.py:451) uses the same labels as column headings.
- Fix shape: in `effective_deadline_policy`, replace the first tuple member `field` with the model field
  label. Keep `policy.sources[field]` and `_policy_value_text(field, ...)` keyed by the code name. Add a
  small helper (module level) next to `_policy_value_text`. Note the extra line "Access ends:" is
  already words.
- **Tests that pin the old strings** (`freedom_ls/deadlines/tests/test_admin.py`):
  line 233 `"<li>close_items: On (course)</li>"` and 234 `"<li>mark_overdue: On (settings)</li>"` must
  become `"<li>Close items: On (course)</li>"` / `"<li>Mark overdue: On (settings)</li>"`; lines 248-261
  (Access ends) unaffected; line 589 parametrised `("learners_may_pause", True, "On")` should be
  checked (it may assert on the code name or value text only).

## Conflicts with in-flight work

`spec_dd/2. in progress/` holds: `better-error-messages`, `mutation-testing`,
`organisation-configuration-through-educator-interface`, `panel-framework-shell-adoption`,
`user-manual-bugs-render-2026-12-09-upstream`, `...-manual-render-3-upstream`, and this spec.
- `panel-framework-shell-adoption` and `organisation-configuration-through-educator-interface` could touch
  `base/templates/_base_interface.html` and educator `panels/` (bug 1 and 2 files); neither idea was
  opened in this probe, so confirm their todo lists before editing `_base_interface.html` or
  `extra_attempts_actions.py`.
- The two sibling user-manual-bugs specs (earlier renders) are the same kind of work in other worktrees;
  a branch from the same area (`learner_course.py`, `deadlines/admin.py`, presence files) may overlap.
  Not verified; check `git log` / their todo.md for `presence_clock`, `learner_course.py` and
  `deadlines/admin.py` before merging.
- Also from this spec dir: `research_prior_art.md` mentions the same bugs.

status: ok
