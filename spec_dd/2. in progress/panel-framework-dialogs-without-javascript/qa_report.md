# Frontend QA report: panel-framework dialogs without JavaScript (run 2, after the review fixes)

Test plan: `3. frontend_qa.md`. Three bugs were found: one in the Add staff member dialog (B1), one in conversation oversight (B2) and one in the shell navigation (B3).

## Methodology

- Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there.
- The JavaScript-off tests (Tests 1, 2, 3, 4, 6 and 7) ran in a second Playwright browser context with `javaScriptEnabled` false. It carried the logged-in session. Its screenshots were written straight into the screenshot directory.
- The layout probe ran in that JavaScript-off context. I evaluated the probe's source in the page, which works with JavaScript off.
- The JavaScript-on tests (Test 5) ran in the normal context.
- There was no design comparison, because the plan has no `-design` tests.
- Compression ran and found nothing over the size limit.
- Viewports: desktop (1920x1080) for most tests, mobile (375x812) and tablet (768x1024) for the responsive checks.

## Diff scoping

Class: **FULL**. The changed files that triggered it:

- `freedom_ls/educator_interface/templates/...`
- `freedom_ls/messaging_policy/templates/...`
- `freedom_ls/base/templates/partials/...`
- the Python panel actions and their tests
- the spec docs

Nothing was skipped. The desktop, mobile and tablet passes all ran.

## Smoke gate

Passed. The pages loaded were `/` and `/accounts/profile/personal-details`.

## Results by test

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1-1.3 | desktop | pass | "Remove picture" is a link carrying `next`. The dialog opens over Personal details with a scrim. The page behind is inert, focus starts on Cancel, and Tab stays inside the dialog. |
| 1.4-1.5 | desktop | pass | Cancel and the header Close both return to Personal details with no dialog. The picture is still there. |
| 1.6 | desktop | pass | Remove does a full page load back to Personal details. Initials are shown with a "Profile picture removed" message. I re-uploaded the picture for later tests. |
| 1.7 | mobile | pass | The dialog is a bottom sheet with no horizontal overflow (`scrollWidth` 375). Cancel returns to Personal details. The dialog buttons are 32px tall in this mouse-pointer context. |
| 2.1-2.2 | desktop | pass | The learners table has no filter, only sort and page, so I used sort plus page 2. The `next` value carries the full query. The dialog names Marcus Abara over the same table. Focus is on Cancel. |
| 2.3 | desktop | pass | A stale registration shows "Registration already deactivated" and "Someone else already deactivated this registration, so nothing was changed." over the same rows. Focus is inside the dialog. |
| 2.4-2.5 | desktop | pass | Close and a successful deactivation both land on the exact start URL, with the row Inactive and no success message. Reactivate then Cancel also returns to the start URL. |
| 3.1 | desktop | pass | Change role re-renders with the confirmation step open, then lands on the Settings tab. No success message appears. JavaScript on shows none either, and the spec only requires messages for registrations. |
| 3.2 search | desktop | pass | The noscript Search button sits below the field with an 8px gap. Matches are listed as buttons with name and email. Enter runs Search, not Next. Choosing a match opens the role step. |
| 3.2 cohorts | desktop | **fail** | The Cohorts checklist is hidden with JavaScript off (B1). The "role cannot be given on a ticked cohort" 422 check could not run: it needs the checklist, and the shipped roles give no grantor different roles on different cohorts. |
| 3.2 finish | desktop | pass | With Organisation staff viewer (no cohorts), the confirmation step opens. Confirm lands on `/staff` with Zephyrine listed. |
| 3.3 | desktop | pass | Move is disabled until a destination is chosen. "Show what changes" re-renders the dialog with nothing moved. Move lands on the learner overview with the new cohort. No message is shown, as with Change role. |
| 3.4 | desktop | pass | The Change cohorts checklist is visible and tickable. Step 2 shows "Adds: Cohort 2025.04.06". Confirm returns to `/staff?staff-role=cohort_viewer`. |
| 3.5 | desktop | pass | First-step Cancel returns to the originating page for all four dialogs, query kept. |
| 4.1-4.5 | desktop | pass | The wide (1024px) preview opens over the outline. Next and Previous load the neighbouring previews. The quiz preview opens with no not-found page. Close returns to `__tabs/content`. |
| 5.1 | desktop, JS on | pass | The dialog opens in place with no URL change. Cancel closes it and returns focus to Remove picture. Remove updates the avatar with a toast. |
| 5.2 | desktop, JS on | pass | A 600-character reason answers 422 inside the dialog with focus on the field. Success refreshes the table in place on the same sort and page. The stale case shows the same refusal. |
| 5.3 | desktop, JS on | pass | Escape after typing shows "Discard changes?". Discard closes the dialog. |
| 5.4 | desktop, JS on | pass | The "Quick view: Liam Xaba" panel opens and Escape closes it. |
| 5.5 | desktop, JS on | pass | Preview Next and Previous move with no page navigation. |
| 6.1-6.4 | desktop | pass | Seven tampered `next` values (an external URL, `//example.com/x`, `/\example.com`, `javascript:`, a `../../admin/` path, another section and no `next`) all give a 200 with the dialog over the course page. Cancel, Close and the hidden `next` field all point at the course overview. |
| 6.5-6.6 | desktop | pass | Reload keeps the same dialog, with nothing submitted. Submit, Back and submit again gives a 422 refusal in the dialog, not a 500. |
| 6.7 | desktop | pass | A cohort viewer loading the move action URL gets the 403 page. |
| 6.8 | desktop | pass | Bulk "Add to cohort" opens its confirmation ("2 learners selected."). The page behind is inert and Tab stays inside the dialog. |
| 7.1 | desktop | pass | Messaging settings saves with a full page load back to the same tab. Close and Cancel both return to the same URL. The setting was restored to "Use default". |
| 7.2 | desktop | pass | The logo upload answers 303 to the settings page with the new logo and "Logo saved". Close and Cancel return to the settings page. Observation: with JavaScript off the drop zone still reads "Drop an image here, or browse", and nothing names the chosen file before Save. |
| 7.3 | desktop | pass | "Learner added" shows over the list. "Add another" opens Add a learner. The result dialog's close returns to the Learners list. |
| 7.4 | desktop | **fail** | The conversation trigger is a dead button with JavaScript off (B2). |
| 2.2/3.2/4.2 | mobile | pass | Deactivate, Add staff member and the quiz preview open as full-width bottom sheets inside the viewport (`scrollWidth` 375). |
| nav-js-off | mobile | **fail** | The shell navigation stacks above the page content (B3). |
| 1.3/2.2/3.2/4.2 | tablet | pass | The dialogs are centred 512px wide and the preview is 706px. All sit inside the viewport (`scrollWidth` 768). The stacked navigation (B3) is also present. |

Screenshots for the main checks:

![](screenshots/page-2026-12-17T09-15-55-593Z.png)
![](screenshots/page-2026-12-17T09-17-02-521Z.png)
![](screenshots/page-2026-12-17T09-22-40-454Z.png)
![](screenshots/page-2026-12-17T09-35-32-980Z.png)

## Design check

No design states tested.

## B1: Add staff member's Cohorts checklist is hidden with JavaScript off

Manifestations:

- `3.2-cohorts`, desktop

![](screenshots/page-2026-12-17T09-21-33-059Z.png)

**Expected** (spec requirement 16): in Add staff member's role step, the cohort checklist shows with JavaScript off, so a cohort role can be given.

**Actual:** the Cohorts fieldset (`data-cohort-choice`, with `x-show` and `x-cloak`) in `educator_interface/modal/add_staff_member.html` is `display:none`. Choosing Cohort admin and pressing Next answers 422 "Choose at least one cohort." with nothing to tick. That is a dead end.

Cause: Tailwind's output puts `[x-cloak]{display:none !important}` inside `@layer base`. The template's inline `@media (scripting: none) [data-cohort-choice]{display:block !important}` is unlayered, and a layered `!important` beats an unlayered one. `matchMedia('(scripting: none)')` does match, so the media rule applies but loses.

## B2: Conversation oversight trigger is a dead button with JavaScript off

Manifestations:

- `7.4`, desktop (no screenshot, because nothing loads)

**Expected** (plan 7.4): following a conversation's trigger with JavaScript off loads the 404 page and writes no "conversation viewed" entry.

**Actual:** the trigger in `educator_interface/panels/learner_other_conversations.html` is a `<button hx-get>` with no `href`. With JavaScript off, pressing it does nothing: no request and no 404 page. No history entry is written, because the History tab text is unchanged. The file is unchanged on this branch. The plan expects a plain link that loads the 404 page. The spec only says the action answers a plain GET with 404.

## B3: Shell navigation stacks open above the content on phone and tablet with JavaScript off

Manifestations:

- `nav-js-off`, mobile
- `3.2`, mobile
- `1.3/2.2/3.2/4.2`, tablet

![](screenshots/page-2026-12-17T09-36-20-449Z.png)
![](screenshots/page-2026-12-17T09-35-51-655Z.png)

**Expected:** navigation stays a bar or drawer at phone width and is not drawn across the page above the content.

**Actual:** with JavaScript off at 375 and 768, `dialog[data-shell-navigation]` (the bottom-sheet variant) renders in flow as a full-width 503px block above the content of every educator page, with or without a dialog open. With JavaScript on it is a drawer. The layout probe flags the header and navigation overlapping on the mobile Add staff member page. This is a pre-existing shell fallback, not added by this branch.

## Layout probe

The probe ran in the JavaScript-off context for every layout record.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/` | [page-2026-12-17T08-59-31-182Z.png](screenshots/page-2026-12-17T08-59-31-182Z.png) | clean |
| 1.3 | desktop | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | [page-2026-12-17T09-15-55-593Z.png](screenshots/page-2026-12-17T09-15-55-593Z.png) | clean |
| 1.6 | desktop | `/accounts/profile/personal-details` | [page-2026-12-17T09-16-07-663Z.png](screenshots/page-2026-12-17T09-16-07-663Z.png) | clean |
| 2.2 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/overview/__panels/learners/__actions/deactivate_registration` | [page-2026-12-17T09-17-02-521Z.png](screenshots/page-2026-12-17T09-17-02-521Z.png) | clean |
| 2.4 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/overview?learner_registrations-sort=-learner__user__first_name&learner_registrations-page=2` | [page-2026-12-17T09-17-33-663Z.png](screenshots/page-2026-12-17T09-17-33-663Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/demodev/cohorts/<pk>/__tabs/settings/__panels/staff/__actions/change_role` | [page-2026-12-17T09-18-02-105Z.png](screenshots/page-2026-12-17T09-18-02-105Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/demodev/staff/__actions/add_staff_member` | [page-2026-12-17T09-19-43-162Z.png](screenshots/page-2026-12-17T09-19-43-162Z.png) | clean |
| 3.3 | desktop | `/educator/organisations/demodev/learners/<pk>/__tabs/overview/__panels/cohorts/__actions/move` | [page-2026-12-17T09-21-58-512Z.png](screenshots/page-2026-12-17T09-21-58-512Z.png) | clean |
| 3.4 | desktop | `/educator/organisations/demodev/staff/__actions/change_cohorts` | [page-2026-12-17T09-22-17-832Z.png](screenshots/page-2026-12-17T09-22-17-832Z.png) | clean |
| 4.3 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | [page-2026-12-17T09-22-40-454Z.png](screenshots/page-2026-12-17T09-22-40-454Z.png) | clean |
| 6.8 | desktop | `/educator/organisations/demodev/learners/__actions/add_to_cohort` | [page-2026-12-17T09-24-19-274Z.png](screenshots/page-2026-12-17T09-24-19-274Z.png) | clean |
| 7.2 | desktop | `/educator/organisations/demodev/organisation-settings/__tabs/profile/__panels/logos/__actions/change_profile_logo` | [page-2026-12-17T09-25-58-160Z.png](screenshots/page-2026-12-17T09-25-58-160Z.png) | clean |
| 5.2 | desktop (JS on) | `/educator/organisations/demodev/courses/<pk>/__tabs/overview?learner_registrations-sort=-learner__user__first_name&learner_registrations-page=2` | [page-2026-12-17T09-34-12-629Z.png](screenshots/page-2026-12-17T09-34-12-629Z.png) | clean |
| 1.7 | mobile | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | [page-2026-12-17T09-35-32-980Z.png](screenshots/page-2026-12-17T09-35-32-980Z.png) | clean |
| 2.2 | mobile | `/educator/organisations/demodev/courses/<pk>/__tabs/overview/__panels/learners/__actions/deactivate_registration` | [page-2026-12-17T09-35-49-127Z.png](screenshots/page-2026-12-17T09-35-49-127Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/demodev/staff/__actions/add_staff_member` | [page-2026-12-17T09-35-51-655Z.png](screenshots/page-2026-12-17T09-35-51-655Z.png) | **fail**: overlap: header and sidebar ink intersect (B3) |
| 4.2 | mobile | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | [page-2026-12-17T09-35-54-385Z.png](screenshots/page-2026-12-17T09-35-54-385Z.png) | clean |
| 4.2 | tablet | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | [page-2026-12-17T09-36-46-634Z.png](screenshots/page-2026-12-17T09-36-46-634Z.png) | clean |
| 1.3 | tablet | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | [page-2026-12-17T09-36-39-228Z.png](screenshots/page-2026-12-17T09-36-39-228Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Re-ran `qa_create_dialogs_without_js_scenario`. It restored demodev's profile picture and made all 24 registrations on "Functionality Demo - show end with Quiz" active. It returned Barnaby Quillon to a non-staff learner (StaffMember row deleted, `organisation_staff_viewer` grant deactivated). The command now resets the Quill candidates on each run. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_dialogs_without_js_scenario.py`, `freedom_ls/qa_helpers/tests/test_qa_create_dialogs_without_js_scenario.py` |
| Extended the same command to put Aisha Mokoena in Cohort 2025.03.04 and seed one conversation from Priya Staffordshire to her, for the conversation-oversight check. The rerun also reset Zephyrine to non-staff and re-granted Priya `cohort_admin`. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_dialogs_without_js_scenario.py`, `freedom_ls/qa_helpers/tests/test_qa_create_dialogs_without_js_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_dialogs_without_js_scenario_command.md` |

During testing I also changed data through the UI. These changes were not made by the data helper:

- I removed and re-uploaded the profile picture.
- I deactivated and reactivated registrations.
- I changed Priya's roles and cohorts.
- I moved a learner's cohort.
- I added Zephyrine as staff.
- I uploaded a logo.
- I added a learner.
- I changed a messaging setting and restored it.

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Add staff member's Cohorts checklist is hidden with JavaScript off | **FIXED** (commit: b2a4a5fb1). Re-driven with JavaScript off: the checklist shows, and adding Zephyrine Quillfeather as Cohort admin on Cohort 2025.03.04 completes. With JavaScript on, the checklist still hides until a cohort role is chosen. |
| B2 | Conversation oversight trigger is a dead button with JavaScript off | **WONTFIX** — Conversation oversight trigger is a dead button with JavaScript off (reason: the user chose to keep the button that does nothing without JavaScript; Test 7 step 4 of `3. frontend_qa.md` now expects that, commit c38f51e3b) |
| B3 | Shell navigation stacks open above the content on phone and tablet with JavaScript off | **FIXED** (commit: package be0a315 and 3f5cd7b, FLS pin 525e48693, tests 7402898a7) — Shell navigation stacks open above the content on phone and tablet with JavaScript off — after the fix: ![](screenshots/fixed/page-2026-12-17T11-14-20-968Z.png) ![](screenshots/fixed/page-2026-12-17T11-14-21-076Z.png) ![](screenshots/fixed/page-2026-12-17T11-14-21-905Z.png) ![](screenshots/fixed/page-2026-12-17T11-14-23-137Z.png) |
| — | With JavaScript off on phone and tablet, the navigation's "Menu" has no open/closed cue | **FIXED** (commit: package 8dc4f10, FLS pin 73e6cf11d) — With JavaScript off on phone and tablet, the navigation's "Menu" has no open/closed cue — after the fix: ![](screenshots/fixed/page-2026-12-17T12-24-21-245Z.png) ![](screenshots/fixed/page-2026-12-17T12-24-45-559Z.png) ![](screenshots/fixed/page-2026-12-17T12-24-22-406Z.png) |
| — | With JavaScript off on a phone, a table's filter sheet shows open in the page before the rows | **FIXED** (commit: package 51e13e6, FLS pin 73e6cf11d, tests d0fd8194f) — With JavaScript off on a phone, a table's filter sheet shows open in the page before the rows — after the fix: ![](screenshots/fixed/page-2026-12-17T12-24-21-245Z.png) ![](screenshots/fixed/page-2026-12-17T12-24-46-796Z.png) |
| — | Test run after the fixes | **FIXED** (commit: b2a4a5fb1). Targeted tests over 8faecf3cc..HEAD (educator_interface, messaging_policy, qa_helpers): 4055 passed, 0 failed. |

## General notes

- Test 2's plan step asks for a filter, but the learners table has no filter, so I used sort plus page 2. The `next` value carries the full query.
- The role-on-ticked-cohort 422 check (Test 3 step 2) was not run. It needs the Cohorts checklist, which B1 hides, and the shipped roles give no grantor different roles on different cohorts. B1 is now fixed, but the shipped roles still give no grantor different roles on different cohorts, so this check still can't be set up in the browser.
- Change role and Move to cohort show no success message. JavaScript on shows none either, and the spec only rules on messages for registrations.
- The logo upload with JavaScript off still says "Drop an image here, or browse", and nothing names the chosen file before Save. No action is attached.
- On mobile, the dialog buttons measure 32px tall in this mouse-pointer context. I noted it but did not treat it as a failure.

status: ok · reason: 3 bugs and 2 follow-up fixes: 4 fixed, 1 won't fix, 0 unresolved; report rendered, screenshots verified
