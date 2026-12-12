# Prior art: manual-render-4 bugs

Paths are relative to the worktree root. Nothing here changes code.

## Sibling specs (overlap check)

- `spec_dd/1. next/user-manual-bugs-render-2026-12-09-manual-render-1-upstream/idea.md`: Learners table cuts names short; "Not started" for a learner who failed quizzes; cohort admin cannot read a learner's History (`LearnerHistoryPanel.has_permission` is organisation-wide).
- `spec_dd/1. next/user-manual-bugs-render-2026-12-09-manual-render-2-upstream/idea.md`: Staff table overflow at 1280px; no Retired badge on a learner's Courses tab; retired course report shows Not started.
- `spec_dd/1. next/user-manual-bugs-open-a-cohort-report-2026-12-09-upstream/idea.md`: not read in detail.
- No overlap with the six bugs here. Bug 1 shares a theme with render-1 bug 3 (educator checks written against the organisation, not the learner or cohort); a fix pattern for one could serve the other, but render-1 is a separate, still-open decision.
- Both siblings are only ideas in `1. next/`; no done spec exists for them, so there is no earlier fix to reuse. Done specs that touched the same screens: `spec_dd/3. done/2026-12-11_07:23_user-manual-bugs-read-the-audit-log-and-history-2026-12-09/` (audit log and History), `spec_dd/3. done/2026-12-09_21:14_user-manual-bugs-message-a-learner/`, `...resume-a-form-2026-12-09/`, `...render-2026-12-08-upstream/` (todo.md only).

## Bug 1: extra attempts permission

- Spec that added it: `spec_dd/3. done/2026-12-08_19:18_sacaa-compliance-assessment-controls-9-extra-quiz-attempts/` (`1. spec.md` line 158, `2. plan.md` line 248-251, `answers.md`, `upgrade_notes.md` line 41-43).
- Decision made: "Who may give and revoke extra attempts? Whoever may restart the course: reuse `CHANGE_LEARNER_REGISTRATION`, no new role" (`answers.md`). The spec and plan say `permission_object` is "the learner's organisation". No document gives a reason for organisation over learner; it reads as a default copied from the mark-moderation action (`panels/learner/mark_moderation_action.py:96` has the same override). The upgrade note promises "anyone who can change a learner's registration can give and revoke extra attempts", which a cohort admin should satisfy: the code does not meet the spec's own stated intent.
- The spec made no mention of cohort-level roles in its scope or exclusions (only "giving to a cohort at once" is excluded).
- Current code, `freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py`: `ExtraAttemptsActionMixin.permission_object` returns `self.learner(ctx).organisation` (line 99). The row actions (`GiveExtraAttemptsOnCourse`, `RevokeExtraAttempts`) inherit it.
- Working precedent in the same app: `common/course_page.py:58-69` has `permission_object` return the request's organisation but overrides `has_permission` to call `can(user, capability, subject)` for a named row (cohort or learner), else `can_on_any(...)`. `LearnerRestart` (`common/registration_actions.py:295`, same capability) does not override `permission_object`, so it takes this path. `learner_management/capabilities.py:175` `can()` resolves site, organisation, then cohort grants, and for a Learner "through a CohortMembership". This is the mechanism that makes "the same permission checked against the learner" pass for Naledi.
- Also note `GiveExtraAttemptsOnCourse.is_offered` without a named row calls `run_offers_rows`, which does not check permission; the table-level gate relies on `has_permission`. A fix must cover both the table-level (no row named) call and the row call.
- Related: the audit entry and `give_extra_attempts` service take `organisation=learner organisation` (spec line 128); this is data, not permission, so it is not a constraint on the check.

## Bug 2: inactivity warning layout

- Spec: `spec_dd/3. done/2026-12-03_13:20_sacaa-compliance-assessment-controls-4-inactivity-auto-exit/` (`1. spec.md` lines 148-153; `2. plan.md` 580-592; `3. frontend_qa.md` Test 11; `research_ux_patterns.md` line 97; `research_codebase.md` line 164-170).
- Decision made: the warning is a native `<dialog>` opened with `showModal()`, separate from the panel framework modal host. On open it exits fullscreen and closes "any open sidebar `<dialog>`" so it is not stacked under it. The plan wrote this as `querySelectorAll("dialog.side-panel-dialog[open]")` and closing each. QA Test 11 only covered 375px with the outline sheet open (mobile). Desktop 1280px with the docked outline was not tested.
- Current code (`freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js:882-893`) was later narrowed to `dialog.side-panel-dialog:modal`, with the comment "The non-modal desktop column is not a sheet and stays open". So the earlier author already hit a desktop problem and fixed the close side. The bug now reported (outline stretches full width, content hidden) happens with the warning open on desktop and is not what that fix addressed.
- Relevant layout CSS: `freedom_ls/base/templates/_base_interface.html` lines 44-135. At `min-width: 1024px` the grid gets its sidebar track only from `.side-panel-grid:has(> .side-panel-dialog[open])`; the comment at 121-124 records an earlier bug "which is how the sidebar once rendered as a band" (an open full-width panel stacked above content). Base `.side-panel-dialog` is `position: fixed; inset: 0; width: 100%`, with the desktop block making it `position: sticky; width: 100%`. Inert/top-layer interaction with the non-modal docked dialog when another dialog calls `showModal()` is the likely area; not verified in a browser.
- The `sidePanel` Alpine component lives in the installed panel framework (`shell-components.js`), which research flagged as existing coupling not to be extended (`research_codebase.md` line 164-170). A fix in that component follows the extracted-package rule in CLAUDE.md.
- Other `showModal()` user: `freedom_ls/content_engine/static/content_engine/js/alpine-components.js:68-90` (a content dialog that "mirrors sidePanel").

## Bug 3: "None" pass mark

- No earlier spec on the Quiz results Pass mark column.
- Code: `freedom_ls/educator_interface/panels/learner/learner_course.py:287-289` sets `"None"` when `pass_percentage is None`. The quick view wording sits in `quick_views/quiz_attempt.html` ("No pass mark") and `quiz_attempt.py:254,333`. The same page's quiz card uses `{{ object.pass_mark }}` (`partials/learner_course_quiz_card.html:17`), fed by the same field, so a changed value reaches the card too. `answers.md` decided: a dash.
- Check for tests that assert the string "None" before changing (not searched).

## Bugs 4 and 5: admin grouping and "Site signup policys"

- Specs: only passing mentions. `spec_dd/3. done/2026-03-12_07:10_upgrade-to-django-6/qa_report.md:107` lists admin sections "Accounts, Content Engine, ..." (one Accounts then). The allauth-related done spec `spec_dd/3. done/2026-07-17_09:12_bugfix-shitty-allauth-decisions/` concerns home/auth touchpoints, not admin grouping. `spec_dd/3. done/2026-03-09_11:26_role_based_permission_system_foundations/1. spec.md:99-102` fixes the permission codenames as `freedom_ls_accounts.*_sitesignuppolicy`; a verbose name change does not touch codenames, but a label change would.
- Code: `freedom_ls/accounts/apps.py` has `label = "freedom_ls_accounts"`, `verbose_name = "Accounts"`. `config/settings_base.py:166-167` installs `"allauth"` and `"allauth.account"` as plain strings (allauth's own AppConfig, verbose name "Accounts", label `account`). `SiteSignupPolicy` (`accounts/models.py:210`) has no `verbose_name_plural`; Django pluralises "site signup policy" to "policys". `LegalConsent` and others can have the same issue; only this one was reported. The model has existing migrations, so adding `verbose_name_plural` makes a migration (options-only, like `audit_log/migrations/0002_alter_auditlogentry_options.py`, which did exactly this for `verbose_name_plural = "audit log entries"`).
- Decision made in `answers.md`: give allauth's group its own name, such as "Email addresses", through a custom AppConfig, and leave FLS's "Accounts" as is.
- The repo already follows this approach for other third-party apps: `settings_base.py:98-101` swaps unfold's default config for `unfold.apps.BasicAppConfig` with an explanatory comment.

### Elsewhere (web)

- Changing only `verbose_name` fixes the admin heading; the app **label** must stay unique and changing it would break migrations and permissions. The community answer for allauth is a custom `AppConfig` subclass of `allauth.account.apps.AccountConfig` registered in `INSTALLED_APPS`, keeping `label = "account"` and setting a new `verbose_name`; one answer suggests changing the label, which is riskier. Sources: https://forum.djangoproject.com/t/application-labels-arent-unique-duplicates-account/9531, https://code.djangoproject.com/ticket/25071, https://docs.djangoproject.com/en/dev/ref/applications/.
- I found no allauth issue or discussion specific to the admin showing two "Accounts" groups. The sources above were search summaries, not read in full; the class and attribute names for allauth's config should be checked against the installed version.

## Bug 6: effective deadline policy labels

- Specs: `spec_dd/3. done/2026-11-01_23:53_deadlines-2-consequence-policy/` (the settings and config forms; `qa_report.md`), and the `deadlines-*` done specs. The admin field was added by the deadlines work; no spec discusses its labels.
- Code: `freedom_ls/deadlines/admin.py:145-172`. `effective_deadline_policy` loops `CONFIG_FIELDS` (`deadlines/models.py:252`) and prints the raw field name via `format_html_join("", "<li>{}: {} ({})</li>", lines)`. Values go through `_policy_value_text` (line 135), which already humanises string values (`replace("_", " ").capitalize()`). The same label source the forms use is the model field `verbose_name`, or the form field label; which one produces "Mark overdue", "Close items", "Grace window" was not checked.
- Tests pin the current text: `deadlines/tests/test_admin.py:598` (`test_effective_policy_lists_the_pause_settings_with_their_deciding_layer`) and `:593` (`_policy_value_text`). They will need updating.
- `policy.sources[field]` also prints a layer name; the idea does not say whether it needs a label, so treat as out of scope unless it too prints a code name.

## Modal dialogs and layout (web)

- General reports are about the scroll lock and scrollbar removal causing layout shifts when `showModal()` or an overlay opens (Chrome guidance: https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/prevent-page-scroll-under-modal-dialog; shift on open/close: https://bugzilla.mozilla.org/show_bug.cgi?id=1549727, https://github.com/radix-ui/primitives/discussions/1100; `scrollbar-gutter` as the fix, e.g. daisyUI: https://github.com/saadeghi/daisyui/issues/3040). A modal makes the rest of the document inert and moves itself to the top layer.
- I found nothing on a docked non-modal `<dialog>` changing size when another modal opens. The in-repo history (above) is the better lead.

status: ok
