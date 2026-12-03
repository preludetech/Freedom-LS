# QA report: FLS on the installed panel framework

Test plan: `3. frontend_qa.md`. Twelve bugs (B1 to B12) are documented below. None has been triaged yet.

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced here is a file in that folder. The run covered every test in the plan at mobile (375x812), tablet (768x1024) and desktop (1920x1080). Where a later record corrected an earlier one for the same test and viewport, the later one is used. Tests marked `skip` are listed in General notes. Many passing tests have no screenshot because they were judged from DOM or URL state. Those tests are 3.2, 3.7 (tablet and mobile), 3.11, 3.13, 3.14, 4.5, 4.8 (tablet and mobile) and 10.x.

## Diff scoping

Class: **FULL**. The change touches 817 files, including template, static, `.html`, `.css` and `.js` paths (for example `freedom_ls/accounts/templates/...` and `freedom_ls/base/templates/cotton/button.html`). Nothing was skipped: the desktop, tablet and mobile passes all ran.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/organisations/demodev/dashboard`. The run was not aborted.

## Design check

No design states tested.

## Bug summary

| Bug | Title | Tests |
| --- | --- | --- |
| B1 | Attention-row quick-view icon sits below the learner name at 375 | 2.3 mobile |
| B2 | 'Deselect all' after Select all clears the whole selection | 4.4 x3 |
| B3 | Cohort report summary table: sticky Learner column takes most of the width at 375 | 5.5 mobile |
| B4 | Cohort report Downloads panel repeats the too-large warning as a bare muted line | 5.6 mobile |
| B5 | Learner Courses tab: a course not started has a link and quick view | 5.8 x3 |
| B6 | Learner Courses tab: 'Register for a course' sits beside the heading at 375 | 5.8 mobile |
| B7 | Dialog forms: the browser's required bubble blocks the 422 error path | 6.1 x3 |
| B8 | Inline Name save shows no toast | 6.4 x3 |
| B9 | Confirm dialog's optional Reason field sits outside the body padding | 6.5 x3, 6.5 layout |
| B10 | Email and password-change redirects land at the top of Personal details | 8.4 x3 |
| B11 | Set-password page uses the entrance layout, not the panel shape | 8.5 x3 |
| B12 | Reference Reason dialogs accept an empty reason | 9.10 x3 |

## B1. Attention-row quick-view icon sits below the learner name at 375

Manifestations: 2.3 (mobile).

![](screenshots/page-1796296151295.png)

- Expected: the quick-view button lines up with the name it sits beside.
- Actual: at 375 the icon is 12px below the name's line (name text 530-550, icon 544-560). The trigger is size-11 (44px) below md and the row aligns items to the top. The avatar itself is centred. It is the same template as the in-tree version, so it is likely pre-existing.

## B2. 'Deselect all' after Select all clears the whole selection

Manifestations: 4.4 (desktop), 4.4 (tablet), 4.4 (mobile).

![](screenshots/page-1796297005721.png)
![](screenshots/page-1796297013149.png)
![](screenshots/page-1796297019640.png)

- Expected: after Select all 520, 'Deselect all' returns to the page selection the person made (3 rows).
- Actual: it empties the selection. 0 rows are ticked and the bar is gone. `alpine-components.js` `activateSelectAll()` calls `clearSelection()` when `allMatchingSelected`. The panel-framework skill only says the link reads 'Deselect all'.

## B3. Cohort report summary table: sticky Learner column takes most of the width at 375

Manifestations: 5.5 (mobile).

![](screenshots/page-1796297822754.png)

- Expected: on a phone the other columns stay readable beside the sticky first column.
- Actual: the sticky Learner column is 256px of the 309px region. That leaves about 53px for every other column, so 'Last item completed' and similar columns show as clipped slivers. The Quiz confusions tables also clip their last column at 375 (`page-1796297800120.png`). The report layout is likely pre-existing.

## B4. Cohort report Downloads panel repeats the too-large warning as a bare muted line

Manifestations: 5.6 (mobile). The same defect is present at every width.

![](screenshots/page-1796297804484.png)

- Expected: the too-large warning shows once, as the callout. A warning is never a bare line.
- Actual: the Downloads panel repeats the sentence as a bare muted line beside a disabled Generate report button. The wording 'so it is not included' also reads oddly under Downloads.

## B5. Learner Courses tab: a course not started has a link and quick view

Manifestations: 5.8 (desktop), 5.8 (tablet), 5.8 (mobile).

![](screenshots/page-1796297907421.png)
![](screenshots/page-1796297920167.png)
![](screenshots/page-1796297932935.png)

- Expected: a course the learner has not started shows its name as plain text (educator-interface skill, Learner Courses tab).
- Actual: the not-started course ('Functionality Demo - Course Parts', Not started, 0 of 7) is a link with a quick view button. A CourseProgress record is created at registration (`started_at` None), so the view's 'has a course progress record' test is always true. The view needs another test for 'not started'. The skill's premise that a not-started registration has no record is also wrong.

## B6. Learner Courses tab: 'Register for a course' sits beside the heading at 375

Manifestations: 5.8 (mobile).

![](screenshots/page-1796297932935.png)

- Expected: at 375 the header action sits under the 'Courses' heading, per the plan.
- Actual: it sits beside the heading, with its right edge tight to the panel edge.

## B7. Dialog forms: the browser's required bubble blocks the 422 error path

Manifestations: 6.1 (desktop), 6.1 (tablet), 6.1 (mobile). Test 8.3 shows the same native-bubble behaviour.

![](screenshots/page-1796298379222.png)
![](screenshots/page-1796298400420.png)
![](screenshots/page-1796298421132.png)

With `novalidate` forced, the 422 path is correct (`page-1796298451600.png`, `page-1796298457925.png`, `page-1796298464119.png`).

- Expected: an empty submit reaches the server and shows the 422 inline error in the dialog (an error-summary callout and the field error).
- Actual: the Name input carries the HTML `required` attribute, so the browser's own 'Please fill out this field.' bubble shows and the request is never sent. Either the dialog form sets `novalidate`, or the plan accepts native validation.

## B8. Inline Name save shows no toast

Manifestations: 6.4 (desktop), 6.4 (tablet), 6.4 (mobile). Test 6.9 shows the same behaviour.

![](screenshots/page-1796298561898.png)
![](screenshots/page-1796298593803.png)
![](screenshots/page-1796298598401.png)

The toast-container check is in `page-1796298613838.png`.

- Expected: a successful inline save confirms with a toast, as the plan says.
- Actual: the save returns 204 with an `HX-Trigger` carrying `cohortChanged`, `closeModal` and `instanceTitleChanged` and no message. The header title updates, but `#toast-container` stays empty. The inline error path is correct (one line under the field, Save right-aligned in the footer). 1.4 passed only because the profile-picture save does show a toast.

## B9. Confirm dialog's optional Reason field sits outside the body padding

Manifestations: 6.5 (desktop), 6.5 (tablet), 6.5 (mobile), 6.5 layout (all). The same field appears in 6.6 and 6.12.

![](screenshots/page-1796298691213.png)
![](screenshots/page-1796298696163.png)
![](screenshots/page-1796298700979.png)

- Expected: the Reason label, input and help text sit inside the dialog body's horizontal padding.
- Actual: they are flush with the dialog edges and span the full width, while the body sentence above sits at the 24px inset. On the 375 sheet they touch the screen edges (x=0). Seen on Remove from cohort, and it affects the 6.6 and 6.12 confirms too.

## B10. Email and password-change redirects land at the top of Personal details

Manifestations: 8.4 (desktop), 8.4 (tablet), 8.4 (mobile).

![](screenshots/page-1796299098234.png)
![](screenshots/page-1796299108099.png)
![](screenshots/page-1796299117906.png)

- Expected: `/accounts/email/` and `/accounts/password/change/` land at their own panel on the profile page.
- Actual: `personal_details_redirect` sends to `accounts:account_profile` with no fragment, so the page opens at the Name card. At 1920 the Password panel is below the fold, and at 375 it is several screens down. The redirect likely predates this branch.

## B11. Set-password page uses the entrance layout, not the panel shape

Manifestations: 8.5 (desktop), 8.5 (tablet), 8.5 (mobile).

![](screenshots/page-1796299142870.png)
![](screenshots/page-1796299145281.png)
![](screenshots/page-1796299147661.png)

- Expected: per the plan, `/accounts/password/set/` uses the panel shape (heading in a header band with the toggle, form as a card with small buttons in its footer).
- Actual: it renders the entrance layout (centred h1, fields, full-width 'Set password' button). The template's own comment says this is deliberate ('a step on the way in, so it takes the entrance layout', commit 1f23d2575), and no rule file records it. The plan and the code disagree, so this needs a decision.

## B12. Reference Reason dialogs accept an empty reason

Manifestations: 9.10 (desktop), 9.10 (tablet), 9.10 (mobile).

![](screenshots/page-1796299543476.png)
![](screenshots/page-1796299551419.png)
![](screenshots/page-1796299559047.png)

- Expected: the reason_required, reason_choices and combined examples refuse an empty submit (a choice is required, and text is required where reason_required).
- Actual: none of the three variants carries a `required` attribute. The POST to `/panel-framework/components/` returns 200 with the full page and no error. The labels are right (the choices variant reads 'Details (optional):', the combined variant 'Details:'). The reference page may only render these statically.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 1.1 | desktop | /educator/organisations/demodev/dashboard | [page-1796296127750.png](screenshots/page-1796296127750.png) | clean |
| 1.1 | tablet | /educator/organisations/demodev/dashboard | [page-1796296147678.png](screenshots/page-1796296147678.png) | clean |
| 1.1 | mobile | /educator/organisations/demodev/dashboard | [page-1796296151295.png](screenshots/page-1796296151295.png) | clean |
| 1.3 | desktop | /educator/organisations/demodev/cohorts/bcd7cf40-fc9d-4bc1-a8b6-6e828c07ef26 | [page-1796296214142.png](screenshots/page-1796296214142.png) | clean |
| 1.3 | tablet | /educator/organisations/demodev/cohorts/bcd7cf40-fc9d-4bc1-a8b6-6e828c07ef26 | [page-1796296216793.png](screenshots/page-1796296216793.png) | clean |
| 1.3 | mobile | /educator/organisations/demodev/cohorts/bcd7cf40-fc9d-4bc1-a8b6-6e828c07ef26 | [page-1796296219539.png](screenshots/page-1796296219539.png) | clean |
| 3.1 | desktop | /educator/organisations/demodev/learners | [page-1796296334473.png](screenshots/page-1796296334473.png) | clean |
| 3.1 | tablet | /educator/organisations/demodev/learners | [page-1796296337402.png](screenshots/page-1796296337402.png) | clean |
| 3.1 | mobile | /educator/organisations/demodev/learners | [page-1796296340252.png](screenshots/page-1796296340252.png) | clean |
| 5.x | all | every section 5 page | none | clean: no flags and no page h-scroll at all three widths |
| 6.5 | all | Remove from cohort confirm dialog (Big cohort Settings > Staff) | [page-1796298700979.png](screenshots/page-1796298700979.png) | flagged by visual review (see B9): the Reason field is outside the body padding. The probe regions don't cover dialogs |
| 6-8 | all | section 6 to 8 pages | none | clean: no flags and no page h-scroll. Account pages report the content-region selector as missing because they use the account shell, not the educator header/content split |
| 9.x | all | /panel-framework/components/ | none | clean: no horizontal scroll or server error at any width; sections reviewed visually |

## Data changes

| What changed | Made by | Files written |
| --- | --- | --- |
| Created QA Empty Cohort (6ef01679), QA Oversized Cohort (2d76881c, 510 learners via `qa_create_large_cohort`) and an individual registration for Lerato Mokoena on Functionality Demo - Course Parts. Created a login session for QA No Password 001 via `qa_login_session`. Everything else was reused. | `sdd:qa-data-helper` | none |
| 3 learners added to Cohort 2025.03.04 (4.7), then all 520 learners added to it (4.9: 508 changed, 12 already in). Bulk action runs recorded in `panel_framework_bulkactionrun`. QA Dialog cohorts created and deleted (6.6). QA Big Cohort renamed, then restored. QA Learner 1 last name edited, then restored. Resend setup email sent to QA Pending 001. The inactive cohort was reactivated, then deactivated again with a reason (left inactive). demodev's (pk 11) profile picture was replaced with a 160px test PNG for 1.4. `qa-data-helper` then cleared the field and removed the file, since the seed gives demodev no picture. The earlier yellow avatar was not from the seed and could not be recovered. | do_qa (direct UI actions) and `sdd:qa-data-helper` | none |

## Bug status

- **UNRESOLVED**: B1. Attention-row quick-view icon sits below the learner name at 375 (reason: the fix belongs in the pinned django-panel-framework package (v0.4.0), so it needs a package change, release and re-pin: `templates/panel_framework/partials/quick_view_button.html`)
- **UNRESOLVED**: B2. 'Deselect all' after Select all clears the whole selection (reason: the fix belongs in the pinned django-panel-framework package (v0.4.0), so it needs a package change, release and re-pin: `static/panel_framework/js/alpine-components.js`)
- **UNRESOLVED**: B3. Cohort report summary table: sticky Learner column takes most of the width at 375 (reason: the fix, commit dbdf207ae, cut the column only to 224px of 309px, so Status still clipped on re-verification, and it left the quiz-confusion tables alone. Reverted in 0b8efe2d1. A narrower column needs the package's avatar chip to truncate names, and a decision on how wide the pinned column may be on a phone)
- **FIXED** (commit: 7657d38c5): B4. Cohort report Downloads panel repeats the too-large warning as a bare muted line
- **FIXED** (commit: f91ac2419): B5. Learner Courses tab: a course not started has a link and quick view. The educator-interface skill still says a not-started registration "has no record"; that wording needs correcting.
- **UNRESOLVED**: B6. Learner Courses tab: 'Register for a course' sits beside the heading at 375 (reason: the plan says the button sits under the heading at 375, but the panel-framework rule only says it wraps under it on a narrow card. The header is the package's `cotton/panel-card.html`. Someone must decide whether a header action should always stack on a phone)
- **FIXED** (commit: a13bae936): B7. Dialog forms: the browser's required bubble blocks the 422 error path (CohortForm and LearnerNameForm. Other educator forms, such as the pickers, still render `required`)
- **FIXED** (commit: b5f3c9710): B8. Inline Name save shows no toast
- **UNRESOLVED**: B9. Confirm dialog's optional Reason field sits outside the body padding (reason: the fix belongs in the pinned django-panel-framework package (v0.4.0), so it needs a package change, release and re-pin: `templates/panel_framework/partials/reason_field.html` and the confirm form)
- **FIXED** (commit: 83002cebb): B10. Email and password-change redirects land at the top of Personal details
- **UNRESOLVED**: B11. Set-password page uses the entrance layout, not the panel shape (reason: the plan asks for the panel shape, but the template deliberately uses the entrance layout (commit 1f23d2575). Someone must choose which is right)
- **UNRESOLVED**: B12. Reference Reason dialogs accept an empty reason (reason: the fix belongs in the pinned django-panel-framework package (v0.4.0), so it needs a package change, release and re-pin: `templates/panel_framework/reference/_examples.html`. It may also be a static render, like 9.14, so it needs a decision on whether the reference page should validate at all)

- Test run after the fixes (`change`, commits 259f34a0a..HEAD): 16134 passed, 1 failed. The failure was `test_cohort_report_layout_flow` ("name cut short at 375px"), caused by stale Tailwind output from the reverted B3 attempt. After `npm run tailwind_build` it passes. No code change was needed.

## General notes

Not tested or skipped:
- 4.3 mobile: no More menu at 375 by design, since every action is listed in the bar (4.1).
- 4.8 tablet and mobile: the dialog body is the same server-rendered content as desktop, and the dialog shapes are covered by 4.6 and 4.7.
- 9.15 tablet and mobile, and 9.16 tablet and mobile: `skip: not layout`. 9.15 and 9.16 passed at desktop (redirect to the admin login; Django technical 404).
- 11.1 to 11.4: `skip: not reachable in FLS or the reference page` (BooleanFilter; the boolean kind of `InstanceDetailsPanel.detail_row`; a working `EditableListPanel` add, edit or remove; the sidebar menu-count poller).

Where the plan and the code disagree, not filed as bugs:
- 6.9: no 'Edit name' dialog exists. The learner Settings > Name is an inline form, which matches the educator-interface rule file, so the plan's dialog wording is stale. Saving works, but it shows no toast (same cause as B8).
- 9.13 tablet: at 768 the two-column data-table examples stay a table. The panel-framework rule switches to cards only when the columns don't fit, so the plan's 'cards at 768' is out of step with the rule. Cards were confirmed at 375.
- 10.3: the plan names the app label `educator_interface`. The real label is `freedom_ls_educator_interface`, and migrations 0001 to 0004 are applied.
- 5.8b tablet: the four figures fit in one row at 768, where the plan says four from 1024. There is no overflow.
- 4.4: the plan expects 'Deselect all' to return to the page selection, but the panel-framework skill doesn't specify it (B2).

Observations with no action attached:
- 5.11 mobile: in the audit card disclosure, the Description value starts further right (x about 161) than the When, Who and Target values (x about 126), so the card's value column does not line up.
- 5.5 desktop: the Report tab figures were already cached, so it showed 'Figures as of ...' and Refresh instead of 'Load the figures'. Refresh showed no skeleton (fast).
- 3.9 desktop: all seeded audit entries are recent, so the When period alone did not reduce the row count.
- 5.12 desktop: no inactive direct registration exists, so a Reactivate row could not be shown.
- 4.7 tablet: a first attempt that submitted within milliseconds of picking the cohort got a 422 'This field is required', because picking re-renders the dialog body. A normal pause works.
- 1.1 desktop: the dev branch badge sits over the lower edge of the sidebar footer avatar chip (dev tooling only).
- 3.10 tablet: the 480px drawer overlays the right part of the cards rather than reflowing the list at 768.
- 5.8 mobile: the Messages, Settings and History tabs were fine (`page-1796297942076.png`).
- 6.7: the 'can't be deleted while it has 520 learners and 1 course registration...' sentence is a plain paragraph, as the plan expects.
- 0.1: `tailwind.panel_framework.css` is gitignored and both paths point into the linked package worktree (`/home/sheena/workspace/software_factory/django-panel-framework.git/main/panel_framework`). `freedom_ls/panel_framework` is absent.

status: ok · reason: 12 bugs: 5 fixed, 7 unresolved; report rendered, screenshots verified
