# Frontend QA report: extract_panels_framework-5-package-and-install

## Run facts

- The pre-step rebase onto main ran.
- The remote full test tier passed at cf9d5335b: 19,721 passed, 0 failed, 7 skipped.
- The frontend smoke check was folded into this run.
- The dev mailpit container (`fls_dev_db-mailpit-1`) was stopped and was restarted during the run so Resend setup email could send.
- Plan correction: the plan's §10.3 command names the app label `educator_interface`. The real label is `freedom_ls_educator_interface`.
- Every bug B1-B6 is pre-existing. The relevant templates and code are identical on main. This is stated per bug below.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/extract_panels_framework-5-package-and-install/screenshots/`. Each image is linked relative to this report as `screenshots/<name>.png` and sits beside it. A few screenshots were taken from a separate browser context (non-holder user, test 7.5) and copied into the same folder. Some full-page captures show the fixed FLS header mid-image, which is a capture artefact and not a defect. The plan is `3. frontend_qa.md`. The run executed it at three viewports: desktop (1920), tablet (768) and mobile (375).

## Diff scoping

- Class: **FULL**.
- Changed files that triggered it: `freedom_ls/panel_framework/**` (removed, now the installed django-panel-framework package), `freedom_ls/educator_interface/panels/**`, `freedom_ls/accounts/panels/**`, `config/urls.py`, `config/settings_base.py`, `pyproject.toml`, `uv.lock`, `package.json`.
- Nothing was skipped. All three viewports ran every §1-§9 test. This plan overrides do_qa's "mobile and tablet need not re-run every test". The only skips are the §11 items (not reachable in FLS) and 9.15/9.16 at mobile and tablet, which are not layout tests and ran at desktop.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/organisations/demodev/dashboard`. Test 0.1 passed (migrate clean, tailwind build OK, the package's panel_framework directory exists, `freedom_ls/panel_framework` is gone, server on 8996).

## Design check

No design states tested.

## Test results

Status key: pass, fail, partial, skip. "Shot" is this run's screenshot where one was recorded.

### Desktop

| Test | Viewport | Status | Shot | Notes |
|---|---|---|---|---|
| 0.1 | desktop | pass | none | Migrate clean, tailwind_build OK, package dir exists, in-tree panel_framework gone. |
| 9.0 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-56-761Z.png) | Reference page 200 inside FLS chrome. Cotton and base templates resolve to FLS overrides. No panel-btn, 46 .btn, no console error. |
| 9.1 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Page header variants. |
| 9.2 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Stat tiles, badge tones, avatar chips. picture_url example is a lazy 1px gif. |
| 9.3 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Attention rows, progress bars. |
| 9.4 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Cards and definition list. |
| 9.5 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Toolbar one row, applied chip and Clear all. |
| 9.6 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Empty state and skeletons. |
| 9.7 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Static tables and list rows. |
| 9.8 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Callouts. |
| 9.9 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | PanelClearableFileInput normal and error variants. |
| 9.10 | desktop | pass | ![](screenshots/page-2026-12-02T04-53-35-168Z.png) | Reason dialogs. Examples post back to the reference page, so the empty-reason refusal cannot be seen there. |
| 9.11 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Stepping footer. |
| 9.12 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Lazy panel "As of" line. |
| 9.13 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Row detail, nested rows, note row. |
| 9.14 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | Editable list entries, empty, cap line, table layout. |
| 9.16 | desktop | pass | none | Unknown reference URL returns 404. |
| 8.1 | desktop | pass | ![](screenshots/page-2026-12-02T04-54-29-898Z.png) | Personal details cards. "Forgot password?" is a plain anchor (earlier deliberate choice, on main). |
| 8.2 | desktop | pass | ![](screenshots/page-2026-12-02T04-55-12-547Z.png) | Name saved (200), toast, header initials updated. |
| 8.3 | desktop | pass | ![](screenshots/page-2026-12-02T04-55-01-477Z.png) | Add email dialog; empty submit stopped by browser required check. |
| 8.4 | desktop | pass | none | Old email and password URLs redirect to personal details. |
| 6.13 | desktop | pass | ![](screenshots/page-2026-12-02T04-55-29-774Z.png) | "Uploading…" while held, then toast, picture, Remove picture action. |
| 1.4 | desktop | pass | ![](screenshots/page-2026-12-02T04-55-12-547Z.png) | Toast bottom-right inside viewport with icon and close. |
| 6.1 | desktop | pass | ![](screenshots/page-2026-12-02T04-56-41-418Z.png) | Create cohort dialog; empty submit 422 with error callout and field error (HTML required lifted to reach server). |
| 6.2 | desktop | pass | ![](screenshots/page-2026-12-02T04-56-51-021Z.png) | Add and add another keeps dialog open, list refreshed. |
| 6.3 | desktop | pass | ![](screenshots/page-2026-12-02T04-57-10-374Z.png) | Esc shows Discard changes prompt; Keep editing keeps text. |
| 3.8 | desktop | pass | ![](screenshots/page-2026-12-02T04-57-42-945Z.png) | Cohorts filter popover, Show inactive, chips, pager. |
| 3.1 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-03-917Z.png) | Learners list at 1920, 686 learners. |
| 3.2 | desktop | pass | none | Page 2 in URL and footer. |
| 3.3 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-23-305Z.png) | Search narrows as you type. |
| 3.4 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-23-305Z.png) | No-results row with Clear filters. |
| 3.5 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-23-305Z.png) | Header sort toggles direction. |
| 3.6 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-50-848Z.png) | Add filter popover, Cohort filter, chips, Clear all. |
| 3.10 | desktop | pass | ![](screenshots/page-2026-12-02T04-59-02-585Z.png) | Non-modal side drawer 480px. Learner quick view has an "Open conversation" link (on main). |
| 3.11 | desktop | pass | none | Esc closes, focus returns to trigger. |
| 3.13 | desktop | pass | none | Learners Export CSV 200 text/csv. |
| 3.14 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-50-848Z.png) | Sort and filter survive reload. |
| 4.1 | desktop | pass | ![](screenshots/page-2026-12-02T05-00-15-928Z.png) | Selection bar replaces toolbar at its height. |
| 4.2 | desktop | pass | none | Bar stays in view after scroll. |
| 4.3 | desktop | pass | ![](screenshots/page-2026-12-02T05-00-15-928Z.png) | More menu, Remove from cohort last in error text. |
| 4.4 | desktop | pass | none | Select all 520 and Deselect all. |
| 4.5 | desktop | pass | none | Page change clears selection. |
| 4.6 | desktop | fail | ![](screenshots/page-2026-12-02T05-00-42-101Z.png) | "Choose a cohort first." not directly under the picker. See B1. |
| 4.7 | desktop | pass | ![](screenshots/page-2026-12-02T05-01-44-202Z.png) | Run lock with role=status, Cancel and close disabled, Esc ignored. Result dialog. BulkActionRun rows have site_id. |
| 4.8 | desktop | pass | ![](screenshots/page-2026-12-02T05-01-22-089Z.png) | Skipped rows message, confirm disabled. |
| 4.9 | desktop | pass | ![](screenshots/page-2026-12-02T05-02-36-007Z.png) | Select all 520 runs inline under dev ImmediateBackend; 517 changed, 3 already in. |
| 4.10 | desktop | pass | ![](screenshots/page-2026-12-02T05-02-53-502Z.png) | Cohorts bulk Deactivate confirm, no reason field. |
| 5.1 | desktop | pass | ![](screenshots/page-2026-12-02T05-03-16-577Z.png) | Big cohort header, tabs, Overview. |
| 5.2 | desktop | pass | none | Big cohort Learners tab. |
| 5.3 | desktop | pass | ![](screenshots/page-2026-12-02T05-05-09-038Z.png) | Inactive badge shown only for the inactive cohort. |
| 5.4 | desktop | pass | none | Empty cohort empty states in Learners, Courses, History. |
| 5.6 | desktop | pass | ![](screenshots/page-2026-12-02T05-03-27-970Z.png) | Over-limit warning callout, Generate report disabled. |
| 5.7 | desktop | pass | ![](screenshots/page-2026-12-02T05-06-33-183Z.png) | Learner Overview. |
| 5.8 | desktop | pass | ![](screenshots/page-2026-12-02T05-06-42-226Z.png) | Learner Courses, Messages, History, Settings tabs. |
| 5.9 | desktop | pass | ![](screenshots/page-2026-12-02T05-08-08-355Z.png) | Pending badge. |
| 5.10 | desktop | pass | ![](screenshots/page-2026-12-02T05-07-02-493Z.png) | Attempt quick view and attempt page. |
| 5.11 | desktop | pass | ![](screenshots/page-2026-12-02T05-05-41-568Z.png) | History row detail toggle shows Reason. |
| 6.4 | desktop | pass | ![](screenshots/page-2026-12-02T05-04-33-430Z.png) | Inline name form, 422 one-line error, title updates live; no toast (main's behaviour). Name restored. |
| 6.5 | desktop | partial | ![](screenshots/page-2026-12-02T05-03-48-692Z.png) | Add staff member dialog works. The cohort Staff panel holds only organisation admins, so Change role / Remove from cohort had no row to open. |
| 6.6 | desktop | pass | ![](screenshots/page-2026-12-02T05-06-06-246Z.png) | Delete QA Empty Cohort confirm, 204, back on list. |
| 6.7 | desktop | pass | ![](screenshots/page-2026-12-02T05-03-48-692Z.png) | Big cohort cannot be deleted; sentence as body text. |
| 6.8 | desktop | pass | ![](screenshots/page-2026-12-02T05-05-23-417Z.png) | Reactivate and Deactivate with reason, History records it. |
| 6.9 | desktop | pass | none | Learner Name inline form, Save 204. |
| 6.10 | desktop | pass | ![](screenshots/page-2026-12-02T05-08-08-355Z.png) | First attempt 500 (mailpit stopped, ConnectionRefusedError); second 422 cooldown dialog. See Escalations. |
| 6.11 | desktop | pass | ![](screenshots/page-2026-12-02T05-08-29-472Z.png) | Unchanged Change cohorts submit gives 422 "Nothing changed". |
| 6.12 | desktop | pass | ![](screenshots/page-2026-12-02T05-07-26-383Z.png) | Learner Deactivate confirm; cancelled. |
| 3.12 | desktop | fail | ![](screenshots/page-2026-12-02T05-08-18-690Z.png) | Staff quick view shows "Open full page" that leads back to Staff list. See B2. |
| 5.5 | desktop | pass | ![](screenshots/page-2026-12-02T05-10-34-955Z.png) | Report loads automatically with no "Load the figures" click. |
| 5.12 | desktop | pass | ![](screenshots/page-2026-12-02T05-10-44-950Z.png) | Course Overview. |
| 7.1 | desktop | pass | ![](screenshots/page-2026-12-02T05-11-37-503Z.png) | Content outline, groups collapsed. |
| 7.2 | desktop | pass | ![](screenshots/page-2026-12-02T05-11-44-173Z.png) | Expanded groups, numbering, note row. |
| 7.3 | desktop | pass | ![](screenshots/page-2026-12-02T05-11-56-003Z.png) | Preview dialog, reading column, stepping footer. |
| 7.4 | desktop | pass | ![](screenshots/page-2026-12-02T05-12-24-174Z.png) | Next/Previous steps, Esc closes. |
| 7.5 | desktop | pass | ![](screenshots/page-2026-12-02T05-12-43-009Z.png) | Non-holder sees disabled "Needs permission" on quiz rows. |
| 1.1 | desktop | pass | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | Dashboard shell. |
| 1.2 | desktop | pass | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | Static sidebar at 1920, no toggle. |
| 1.3 | desktop | pass | ![](screenshots/page-2026-12-02T05-03-16-577Z.png) | Back links above instance h1s; menu item active. |
| 2.1 | desktop | pass | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | Four skeleton blocks then bodies, no console error. |
| 2.2 | desktop | pass | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | Boxed tiles. |
| 2.3 | desktop | fail | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | Learner quick-view trigger sits far right of the attention row. See B3. |
| 2.4 | desktop | pass | ![](screenshots/page-2026-12-02T05-14-34-117Z.png) | Attention-row quick view opens side drawer. |
| 3.7 | desktop | pass | none | Clear all drops the filter, search kept. |
| 3.9 | desktop | pass | ![](screenshots/page-2026-12-02T05-16-52-630Z.png) | Audit log filters, chips, sort, row toggles. |
| 8.5 | desktop | pass | ![](screenshots/page-2026-12-02T05-17-04-208Z.png) | Set password page for a no-password user. |
| 9.15 | desktop | pass | ![](screenshots/page-2026-12-02T05-17-05-736Z.png) | Logged out, reference page redirects to admin login. |
| 10.1 | desktop | pass | none | btn classes everywhere, overrides resolve, no /static/panel_framework/ 404s. |
| 10.2 | desktop | pass | none | Table check prints False True. |
| 10.3 | desktop | pass | none | panel_framework 0001 and freedom_ls_educator_interface 0001-0004 applied (label corrected, see Run facts). |
| 10.4 | desktop | pass | none | /admin/ 200; zero Permission rows for app_label freedom_ls_panel_framework. |
| 11.1 | desktop | skip | none | BooleanFilter not reachable in FLS. |
| 11.2 | desktop | skip | none | Boolean detail_row kind not reachable. |
| 11.3 | desktop | skip | none | Working EditableListPanel add/edit/remove not reachable (9.14 covers its look). |
| 11.4 | desktop | skip | none | Sidebar menu-count poller not reachable. |

### Mobile

| Test | Viewport | Status | Shot | Notes |
|---|---|---|---|---|
| 1.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-11-380Z.png) | No static sidebar; nav toggle beside h1. |
| 1.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-25-514Z.png) | Toggle opens bottom sheet; Esc and backdrop close. |
| 1.3 | mobile | pass | none | Back links above instance h1s. |
| 2.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-11-380Z.png) | Lazy regions load, no overflow. |
| 2.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-11-380Z.png) | Tiles 2x2. |
| 2.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-11-380Z.png) | Rows stack; learner-trigger placement recorded once at desktop. |
| 2.4 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-36-996Z.png) | Learner quick view as bare bottom sheet. |
| 3.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-58-942Z.png) | Card rows, toolbar with Filter and Sort. |
| 3.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-58-942Z.png) | Previous / Page 1 of 69 / Next. |
| 3.3 | mobile | pass | none | Typing narrows cards. |
| 3.4 | mobile | pass | none | No-results message. |
| 3.5 | mobile | pass | ![](screenshots/page-2026-12-02T05-19-58-440Z.png) | Sort menu flips direction. |
| 3.6 | mobile | pass | ![](screenshots/page-2026-12-02T05-20-46-925Z.png) | Filter bottom sheet, chips, 520 rows. |
| 3.7 | mobile | pass | none | Chips carry own remove; sheet Reset clears all. No toolbar Clear all at 375 with two chips. |
| 3.8 | mobile | pass | ![](screenshots/page-2026-12-02T05-24-59-198Z.png) | Cohorts filter sheet, Show inactive. |
| 4.1 | mobile | fail | ![](screenshots/page-2026-12-02T05-21-03-706Z.png) | Bar wraps to 245px vs 185px toolbar. See B4. |
| 4.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-21-03-706Z.png) | Bar sticks under site header. |
| 4.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-22-18-187Z.png) | More menu inside viewport. |
| 4.4 | mobile | pass | none | Select all 520 and Deselect all. |
| 4.5 | mobile | pass | none | No selection carried over after sort or filter. |
| 4.6 | mobile | fail | ![](screenshots/page-2026-12-02T05-23-34-324Z.png) | Reason placed after selection count. See B1. |
| 4.7 | mobile | pass | ![](screenshots/page-2026-12-02T05-23-52-249Z.png) | Run lock confirmed in DOM; result sheet. |
| 4.8 | mobile | pass | none | Skipped-rows message, confirm disabled. |
| 4.9 | mobile | pass | ![](screenshots/page-2026-12-02T05-24-39-893Z.png) | 520 selected; 518 changed. |
| 4.10 | mobile | pass | ![](screenshots/page-2026-12-02T05-25-08-393Z.png) | Cohorts bulk Deactivate sheet; cancelled. |
| 6.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-25-20-198Z.png) | Create cohort bottom sheet, 422 inside. |
| 6.2 | mobile | pass | none | Add and add another keeps sheet open. |
| 6.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-25-21-886Z.png) | Discard changes prompt. |
| 3.9 | mobile | pass | ![](screenshots/page-2026-12-02T05-26-45-595Z.png) | Audit log as cards, filter sheet. |
| 3.10 | mobile | pass | ![](screenshots/page-2026-12-02T05-18-36-996Z.png) | Quick view as bare bottom sheet. |
| 3.11 | mobile | pass | none | Esc returns focus; Open full page and Back work. |
| 3.12 | mobile | fail | ![](screenshots/page-2026-12-02T05-27-13-332Z.png) | Quick view carries "Open full page". See B2. |
| 3.13 | mobile | pass | none | Export CSV downloads. |
| 3.14 | mobile | pass | none | Sort and filter survive reload. |
| 5.11 | mobile | pass | ![](screenshots/page-2026-12-02T05-26-38-119Z.png) | Audit card disclosure opens inside the card. |
| 6.11 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-11-478Z.png) | Change cohorts sheet; unchanged 422. |
| 5.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-37-684Z.png) | Tabs scroll sideways in header band. |
| 5.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-32-42-284Z.png) | Paging and Export. |
| 5.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-45-836Z.png) | Inactive badge; History as cards. |
| 5.4 | mobile | pass | ![](screenshots/page-2026-12-02T05-32-45-409Z.png) | Empty cohort was deleted at desktop; inactive cohort's empty Courses tab used. |
| 5.5 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-48-549Z.png) | Report loads automatically; table scrolls in its own region. |
| 5.6 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-40-289Z.png) | Over-limit callout, Generate disabled. |
| 5.7 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-51-386Z.png) | Learner Overview. |
| 5.8 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-54-482Z.png) | Courses tab; Messages and History also clean. |
| 5.9 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-59-931Z.png) | Pending badge, Settings. |
| 5.10 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-57-131Z.png) | Attempt page. |
| 5.12 | mobile | pass | ![](screenshots/page-2026-12-02T05-28-02-767Z.png) | Course Overview. |
| 6.4 | mobile | pass | ![](screenshots/page-2026-12-02T05-28-39-267Z.png) | Empty name 422; restored. |
| 6.5 | mobile | partial | ![](screenshots/page-2026-12-02T05-28-41-298Z.png) | Add staff member sheet works; cohort Staff list holds only organisation admins so no Remove from cohort row. |
| 6.6 | mobile | pass | ![](screenshots/page-2026-12-02T05-28-47-862Z.png) | Delete QA Mobile Empty, 204. |
| 6.7 | mobile | pass | ![](screenshots/page-2026-12-02T05-27-42-936Z.png) | Cannot delete sentence as body text. |
| 6.8 | mobile | pass | ![](screenshots/page-2026-12-02T05-29-05-112Z.png) | Reactivate then Deactivate with reason. |
| 6.9 | mobile | pass | none | Learner Name saves inline (204). |
| 6.10 | mobile | pass | ![](screenshots/page-2026-12-02T05-29-22-368Z.png) | First resend 204 (mailpit up); second 422 cooldown. |
| 6.12 | mobile | pass | ![](screenshots/page-2026-12-02T05-29-09-837Z.png) | Deactivate sheet; Cancel. |
| 6.13 | mobile | pass | ![](screenshots/page-2026-12-02T05-30-27-354Z.png) | Uploading… then toast. |
| 7.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-31-09-705Z.png) | Outline as cards. |
| 7.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-31-11-193Z.png) | Expanded groups. |
| 7.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-31-12-830Z.png) | Preview near full height. |
| 7.4 | mobile | pass | none | Next and Esc. |
| 7.5 | mobile | pass | ![](screenshots/page-2026-12-02T05-32-13-128Z.png) | Non-holder "Needs permission". |
| 8.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-30-26-714Z.png) | Personal details cards. |
| 8.2 | mobile | pass | none | Name Save 200. |
| 8.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-30-51-523Z.png) | Add email sheet, 422 inside. |
| 8.4 | mobile | pass | none | Old URLs land on personal details. |
| 8.5 | mobile | pass | ![](screenshots/page-2026-12-02T05-30-57-275Z.png) | Set password page. |
| 9.1 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Header variants stack. |
| 9.2 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Tiles, badges, avatars. |
| 9.3 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Attention rows, progress bars. |
| 9.4 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Cards, definition list. |
| 9.5 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Search, toggle chips. |
| 9.6 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Empty state, skeletons. |
| 9.7 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Static table footer, card-per-row, list rows. |
| 9.8 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Callouts. |
| 9.9 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | File field variants. |
| 9.10 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Reason dialogs. |
| 9.11 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Stepping footer. |
| 9.12 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Lazy panel "As of". |
| 9.13 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Data table as cards at 375. |
| 9.14 | mobile | pass | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | Editable list variants. |
| 9.15 | mobile | skip | none | Not layout (run at desktop). |
| 9.16 | mobile | skip | none | Not layout (run at desktop). |

### Tablet

| Test | Viewport | Status | Shot | Notes |
|---|---|---|---|---|
| 1.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-07-400Z.png) | Header band, toggle beside h1. |
| 1.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-08-405Z.png) | Bottom sheet menu; backdrop and Esc close. |
| 1.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-39-33-899Z.png) | Back links; Cohorts item active. |
| 2.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-07-400Z.png) | Skeletons then body. |
| 2.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-07-400Z.png) | Tiles bordered, two-column grid. |
| 2.3 | tablet | fail | ![](screenshots/page-2026-12-02T05-34-07-400Z.png) | Learner trigger far right. See B3. |
| 2.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-17-141Z.png) | Cohort quick view side drawer. |
| 3.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-34-557Z.png) | Learner cards, one-row toolbar. |
| 3.2 | tablet | pass | none | Next page. |
| 3.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-37-582Z.png) | Search narrows. |
| 3.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-34-39-165Z.png) | No results with Clear filters. |
| 3.5 | tablet | pass | ![](screenshots/page-2026-12-02T05-37-20-694Z.png) | Sort menu flips. |
| 3.6 | tablet | pass | ![](screenshots/page-2026-12-02T05-37-20-145Z.png) | Add filter dropdown, Cohort filter. |
| 3.7 | tablet | pass | none | Clear all drops filters, sort kept. |
| 3.8 | tablet | pass | ![](screenshots/page-2026-12-02T05-39-33-899Z.png) | Cohorts table fits; Show inactive. |
| 3.9 | tablet | fail | ![](screenshots/page-2026-12-02T05-39-47-364Z.png) | 1030px table in 718px scroller. See B5. |
| 3.10 | tablet | pass | ![](screenshots/page-2026-12-02T05-39-51-960Z.png) | Non-modal side drawer. |
| 3.11 | tablet | pass | none | Esc, Open full page, Back. |
| 3.12 | tablet | fail | ![](screenshots/page-2026-12-02T05-40-41-495Z.png) | "Open full page" present (B2) and name/email truncated (B6). |
| 3.13 | tablet | pass | none | Audit log Export downloads. |
| 3.14 | tablet | pass | none | Filter and sort survive reload. |
| 6.11 | tablet | pass | ![](screenshots/page-2026-12-02T05-40-44-336Z.png) | Change cohorts dialog; unchanged 422. |
| 4.1 | tablet | fail | ![](screenshots/page-2026-12-02T05-42-42-547Z.png) | Bar wraps to 97px vs 67px toolbar. See B4. |
| 4.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-42-43-229Z.png) | Bar sticks under header. |
| 4.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-42-44-220Z.png) | More menu inside viewport. |
| 4.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-42-45-425Z.png) | Select all 686 and Deselect all. |
| 4.5 | tablet | pass | none | No selection after page change, history back, Clear, search. |
| 4.6 | tablet | fail | ![](screenshots/page-2026-12-02T05-43-08-392Z.png) | Reason placement. See B1. |
| 4.7 | tablet | pass | ![](screenshots/page-2026-12-02T05-43-17-683Z.png) | Run lock; result dialog. |
| 4.8 | tablet | pass | ![](screenshots/page-2026-12-02T05-44-54-010Z.png) | Skipped message, confirm disabled. |
| 4.9 | tablet | pass | ![](screenshots/page-2026-12-02T05-45-02-932Z.png) | 520 learners changed. |
| 4.10 | tablet | pass | ![](screenshots/page-2026-12-02T05-45-37-612Z.png) | Bulk Deactivate 2 cohorts, no reason field. |
| 5.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-00-754Z.png) | Tabs in header band. |
| 5.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-04-438Z.png) | Learners tab cards. |
| 5.3 | tablet | fail | ![](screenshots/page-2026-12-02T05-46-12-676Z.png) | History table 739px in 718px scroller. See B5. |
| 5.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-15-165Z.png) | Empty Courses tab. |
| 5.5 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-17-704Z.png) | Report loads automatically. |
| 5.6 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-07-121Z.png) | Over-limit callout. |
| 5.7 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-20-425Z.png) | Learner Overview. |
| 5.8 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-23-118Z.png) | Courses tab; Settings at page-2026-12-02T05-46-25-740Z.png. |
| 5.9 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-30-760Z.png) | Pending badge. |
| 5.10 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-28-247Z.png) | Attempt page. |
| 5.11 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-12-676Z.png) | Row-detail chevrons. |
| 5.12 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-33-549Z.png) | Course Overview. |
| 6.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-57-622Z.png) | Create cohort dialog, 422 inside. |
| 6.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-58-748Z.png) | Add and add another. |
| 6.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-59-564Z.png) | Discard prompt. |
| 6.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-47-24-124Z.png) | Empty 422; restore 204; no toast (main's behaviour). |
| 6.5 | tablet | partial | ![](screenshots/page-2026-12-02T05-47-26-262Z.png) | Add staff member dialog works; cohort Staff list holds only organisation admins. |
| 6.6 | tablet | pass | ![](screenshots/page-2026-12-02T05-47-30-293Z.png) | Delete QA Tablet Empty, 204. |
| 6.7 | tablet | pass | ![](screenshots/page-2026-12-02T05-46-09-714Z.png) | Deactivate only. |
| 6.8 | tablet | pass | ![](screenshots/page-2026-12-02T05-47-37-440Z.png) | Reactivate then Deactivate with reason. |
| 6.9 | tablet | pass | none | Learner Name saves (204). |
| 6.10 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-18-273Z.png) | First resend 204, second 422 cooldown. |
| 6.12 | tablet | pass | ![](screenshots/page-2026-12-02T05-48-13-800Z.png) | Deactivate confirm; Cancel. |
| 6.13 | tablet | pass | ![](screenshots/page-2026-12-02T05-48-52-536Z.png) | Uploading… then toast. |
| 7.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-21-188Z.png) | Outline as cards. |
| 7.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-22-667Z.png) | Expanded groups. |
| 7.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-24-301Z.png) | Preview 707x922. |
| 7.4 | tablet | pass | none | Next, Previous, Esc. |
| 7.5 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-42-467Z.png) | Non-holder "Needs permission". |
| 8.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-48-51-301Z.png) | Personal details cards. |
| 8.2 | tablet | pass | none | Name Save 200, toast. |
| 8.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-48-57-716Z.png) | Add email dialog. |
| 8.4 | tablet | pass | none | Old URLs land on personal details. |
| 8.5 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-44-349Z.png) | Set password page. |
| 9.1 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Header variants. |
| 9.2 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Tiles, badges, avatars. |
| 9.3 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Attention rows, progress. |
| 9.4 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Cards, definition list. |
| 9.5 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Toolbar examples. |
| 9.6 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Empty state, skeletons. |
| 9.7 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Static tables fit. |
| 9.8 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Callouts. |
| 9.9 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | File field variants. |
| 9.10 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Reason dialogs. |
| 9.11 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Stepping footer. |
| 9.12 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Lazy panel "As of". |
| 9.13 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Tables stay tables at 768 (two columns fit the 720px container). |
| 9.14 | tablet | pass | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | Editable list variants. |
| 9.15 | tablet | skip | none | Not layout (run at desktop). |
| 9.16 | tablet | skip | none | Not layout (run at desktop). |

## Bug B1: Bulk confirm puts "Choose a cohort first." after the selection count, not under the picker

Pre-existing: `partials/bulk_confirmation.html` in the package is byte-identical to main's `freedom_ls/panel_framework` copy.

Manifestations: 4.6 desktop, 4.6 mobile, 4.6 tablet.

![](screenshots/page-2026-12-02T05-00-42-101Z.png)
![](screenshots/page-2026-12-02T05-23-34-324Z.png)
![](screenshots/page-2026-12-02T05-43-08-392Z.png)

- Expected: the disabled confirm's reason sits directly under the field that causes it (the cohort picker), at body size (panel-framework skill, Dialogs).
- Actual: "Choose a cohort first." renders after "N learners selected.", two lines below the picker.

## Bug B2: Staff quick view shows "Open full page", which leads back to the Staff list

Pre-existing: the same template and JS exist on main.

Manifestations: 3.12 desktop, 3.12 mobile, 3.12 tablet.

![](screenshots/page-2026-12-02T05-27-13-332Z.png)
![](screenshots/page-2026-12-02T05-40-41-495Z.png)

- Expected: Staff has no instance page, so its quick view has no "Open full page" link.
- Actual: the quick view header shows "Open full page". Its href falls back to the quick-view URL (`{% firstof href url %}` in `cotton/quick-view-trigger.html`), and a full load of that URL redirects to the Staff list.

## Bug B3: Dashboard attention row puts the learner's quick-view trigger at the far right, not beside the name

Pre-existing: `cotton/panel-attention-row.html` is identical on main and no dashboard template changed on this branch.

Manifestations: 2.3 desktop, 2.3 tablet. (Mobile 2.3 passed; placement was recorded once at desktop.)

![](screenshots/page-2026-12-02T05-34-07-400Z.png)
![](screenshots/page-2026-12-02T05-14-00-253Z.png)

- Expected: a learner name in an attention row has its quick view button beside it, as the cohort name does (educator-interface skill, Dashboard).
- Actual: the cohort's eye button sits beside the cohort name, but the learner's sits in the row's trailing slot at the far right (about 1300px from the name at 1920).

## Bug B4: Selection bar is taller than the toolbar it replaces at 375 and 768

Pre-existing: `partials/table_selection_bar.html` is identical to main, and the CSS diff only adds the pre-JS hidden rule.

Manifestations: 4.1 mobile, 4.1 tablet.

![](screenshots/page-2026-12-02T05-21-03-706Z.png)
![](screenshots/page-2026-12-02T05-42-42-547Z.png)

- Expected: the selection bar replaces the whole toolbar at its height.
- Actual: with four promoted actions plus More the bar wraps: 245px against a 185px toolbar at 375, 97px against 67px at 768.

## Bug B5: Audit log and History tables scroll sideways at 768 instead of switching to cards

Pre-existing: the audit and History tables never set `cards_when_narrow`, same as on main.

Manifestations: 3.9 tablet, 5.3 tablet.

![](screenshots/page-2026-12-02T05-39-47-364Z.png)
![](screenshots/page-2026-12-02T05-46-12-676Z.png)

- Expected: a table whose columns do not fit its container shows as cards (`cards_when_narrow`), never behind a sideways scroll.
- Actual: the audit log is a 1030px table in a 718px overflow-x-auto region with the Target column hidden. A cohort History tab is 739px in 718px.

## Bug B6: Staff card truncates the member's name and email at 768

Pre-existing: `educator_interface/data-table-cells/staff_member.html` is unchanged from main.

Manifestations: 3.12 tablet.

![](screenshots/page-2026-12-02T05-40-40-087Z.png)

- Expected: in card mode the member's name and email use the card's width and stay readable.
- Actual: the template caps the cell at `md:max-w-56` (224px) in card mode too, so "Colin Cohortad…" and the email are cut inside a 670px card.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 9.1-9.14 | desktop | /panel-framework/components/ | ![](screenshots/page-2026-12-02T04-52-42-416Z.png) | clean |
| 8.1 | desktop | /accounts/profile/personal-details | ![](screenshots/page-2026-12-02T04-54-29-898Z.png) | clean |
| 3.8 | desktop | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-02T04-55-54-369Z.png) | clean |
| 3.1 | desktop | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-02T04-58-03-917Z.png) | clean |
| 4.1 | desktop | /educator/organisations/demodev/learners?learners-cohort=QA Big Cohort | ![](screenshots/page-2026-12-02T05-00-15-928Z.png) | clean |
| 5.1 | desktop | /educator/organisations/demodev/cohorts/<big> | ![](screenshots/page-2026-12-02T05-03-16-577Z.png) | clean |
| 7.1 | desktop | /educator/organisations/demodev/courses/<preview>/__tabs/content | ![](screenshots/page-2026-12-02T05-11-44-173Z.png) | clean |
| 2.1 | desktop | /educator/organisations/demodev/dashboard | ![](screenshots/page-2026-12-02T05-14-00-253Z.png) | clean |
| 2.1 | mobile | /educator/organisations/demodev/dashboard | ![](screenshots/page-2026-12-02T05-18-11-380Z.png) | clean |
| 3.1 | mobile | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-02T05-18-58-942Z.png) | clean |
| 3.12 | mobile | /educator/organisations/demodev/staff | ![](screenshots/page-2026-12-02T05-26-59-889Z.png) | clean |
| 5.1 | mobile | /cohorts/<big> | ![](screenshots/page-2026-12-02T05-27-37-684Z.png) | clean |
| 5.12 | mobile | /courses/<qa preview> | ![](screenshots/page-2026-12-02T05-28-02-767Z.png) | clean |
| 8.1 | mobile | /accounts/profile/personal-details | ![](screenshots/page-2026-12-02T05-30-26-714Z.png) | clean |
| 9.1 | mobile | /panel-framework/components/ | ![](screenshots/page-2026-12-02T05-33-28-297Z.png) | clean |
| 1.1 | tablet | (not recorded) | ![](screenshots/page-2026-12-02T05-34-07-400Z.png) | clean |
| 3.1 | tablet | (not recorded) | ![](screenshots/page-2026-12-02T05-34-34-557Z.png) | clean |
| 3.9 | tablet | (not recorded) | ![](screenshots/page-2026-12-02T05-39-47-364Z.png) | table 1030px wide inside a 718px overflow-x-auto region; Target column hidden (B5) |
| 3.12 | tablet | (not recorded) | ![](screenshots/page-2026-12-02T05-40-40-087Z.png) | staff name/email truncated at 224px inside a 670px card (B6) |
| 5.1 | tablet | /cohorts/<big> | ![](screenshots/page-2026-12-02T05-46-00-754Z.png) | clean |
| 5.3 | tablet | /cohorts/<inactive>/__tabs/history | ![](screenshots/page-2026-12-02T05-46-12-676Z.png) | History table 739px in a 718px sideways scroller (B5) |
| 5.12 | tablet | /courses/<qa preview> | ![](screenshots/page-2026-12-02T05-46-33-549Z.png) | clean |
| 7.1 | tablet | /courses/<qa preview>/__tabs/content | ![](screenshots/page-2026-12-02T05-49-21-188Z.png) | clean |
| 8.1 | tablet | /accounts/profile/personal-details | ![](screenshots/page-2026-12-02T05-48-51-301Z.png) | clean |
| 9.1 | tablet | /panel-framework/components/ | ![](screenshots/page-2026-12-02T05-49-47-468Z.png) | clean |

## Data changes

| What changed | Call or command | Files written |
|---|---|---|
| Added QA records on DemoDev: QA Big Cohort (520 learners, also over REPORTS_MAX_LEARNERS), QA Inactive Cohort, QA Empty Cohort, a pending learner, a quiz attempt scenario, a non-holder educator, audit log history, a QA Report XL cohort, a no-password user with a login session. Demo content re-saved. | `content_save demo_content DemoDev`; `qa_create_course_content_preview --site-name DemoDev`; `qa_create_attempt_review_scenario --site-name DemoDev`; `qa_create_question_access_scenario`; `qa_create_report_fixtures --only xl-cohort-long-course`; `qa_create_audit_log_history`; `qa_create_large_cohort DemoDev --cohort-name "QA Big Cohort" --num-learners 520 --course-slug functionality-demo-course-parts`; a `manage.py shell` factory script for the inactive and empty cohorts; `qa_create_bulk_learners --count 1 --prefix qa.pending --name "QA Pending"`; `qa_create_bulk_learners --count 1 --prefix qa.nopassword --name "QA No Password"`; `qa_login_session --email qa.nopassword001@email.com` | none recorded |
| Started the stopped dev mail catcher container `fls_dev_db-mailpit-1` (SMTP localhost:1025) so setup emails can send. Reason: Resend setup email returned 500 with ConnectionRefusedError. | container start | none |
| Deleted QA Empty Cohort (test 6.6). Mobile and tablet created a fresh empty cohort through Create cohort for their 6.6. Reason: delete is the test. | UI action | none |
| Bulk-added 518 learners of QA Big Cohort to QA Attempt Review C2 (mobile 4.9). Created cohort QA Mobile Empty (mobile 6.2, deleted in mobile 6.6). | UI actions | none |
| Bulk-added 2 learners to Audit QA Cohort and the 520 QA Big Cohort learners to Cohort 2025.04.06 (tablet 4.7, 4.9). | UI actions | none |
| Created and then deleted cohort QA Tablet Empty. QA Inactive Cohort reactivated and deactivated again. QA Pending 001 was sent a setup email (mailpit). | UI actions | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Bulk confirm puts "Choose a cohort first." after the selection count, not under the picker | **FIXED** (commit: package dffa49e) |
| B2 | Staff quick view shows "Open full page", which leads back to the Staff list | **FIXED** (commit: package a926524, FLS 4eaa3ab69) |
| B3 | Dashboard attention row puts the learner's quick-view trigger at the far right, not beside the name | **FIXED** (commit: package 94cc6a9, FLS ebda51b2f) |
| B4 | Selection bar is taller than the toolbar it replaces at 375 and 768 | **FIXED** (commit: package a907eb5) — Selection bar is taller than the toolbar it replaces at 375 and 768 — after the fix: ![](screenshots/fixed/b4_selection_bar_tablet_768.png) ![](screenshots/fixed/b4_selection_bar_mobile_375.png) ![](screenshots/fixed/b4_selection_bar_desktop_1920.png) |
| B5 | Audit log and History tables scroll sideways at 768 instead of switching to cards | **FIXED** (commit: 1053f3108) |
| B6 | Staff card truncates the member's name and email at 768 | **FIXED** (commit: 09f9d1744) |
| — | Test run after the fixes (cf9d5335b..HEAD: 2377 passed, 1 failed) | **FIXED** (commit: c08feda81) — test run after the fixes: test_audit_log_flow[chromium]. Its When/Who table checks moved from 768px, where the log now correctly shows cards, to 1280px, with the assertions unchanged. |

B1, B2 and B3 are fixed in the paired django-panel-framework worktree. The dev server uses that editable install, so each fix was re-checked in the browser. FLS pins the package at tag `v0.2.0`, so installs from the pin get these fixes only after a new package tag and an FLS pin bump.

## Escalations

- Test 6.10 (pre-existing, not caused by this branch): a failed setup-email send still started the 15-minute cooldown and logged "Setup email resent". The first Resend attempt returned 500 because the dev mailpit container was stopped (ConnectionRefusedError). The second click was then refused with "Setup email sent recently … Try again in 15 minutes" although no email had gone out.

## General notes

### Not tested

§11 lists features not reachable in FLS or on the reference page:

- 11.1 BooleanFilter.
- 11.2 The boolean detail_row kind.
- 11.3 A working EditableListPanel add/edit/remove (the reference page renders `action_url='#'`; 9.14 covers its look).
- 11.4 The sidebar menu-count poller.

Also not run at tablet and mobile: 9.15 and 9.16, which are not layout tests and ran at desktop. 9.10's empty-reason refusal cannot be seen on the reference page, because its examples post back to it.

### Other notes

- No toast appears after inline cohort or learner name saves. This is main's behaviour (only imports changed in `cohort/actions.py`).
- 6.5 is PARTIAL at every viewport because the cohort Staff panel holds only organisation admins. Their rows read "Organisation admin" with no row buttons by rule, so Change role and Remove from cohort had no row to open.
- 5.5's report loads automatically, with no "Load the figures" click needed.
- On main, the learner quick view's Messages section has an "Open conversation" link to the learner's Messages tab, a second route into the full page (3.10).
- On main, "Forgot password?" on personal details is a plain underlined anchor, a deliberate choice in an earlier spec (8.1).
- Tablet layout records for 1.1, 3.1, 3.9 and 3.12 recorded no URL.
- The mobile 4.7 screenshot shows the result, not the lock; the lock was confirmed in the DOM. At desktop the screenshot that landed after the run ended (05-01-36) is not referenced.
- With the dev ImmediateBackend, a "runs in the background" bulk action over 500 rows runs during the request (about 6s at desktop).

status: ok · reason: 6 bugs — 6 fixed, 0 unresolved; report rendered, screenshots verified
