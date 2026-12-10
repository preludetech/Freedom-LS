# Frontend QA report: django-unfold upgrade

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Desktop ran at 1440px (the plan's width), phone at 390px (the plan's Test 7 width), and tablet at 768px.

Before QA the branch was rebased onto main (51 commits). One conflict, on a `captured:` line in `docs/user_manual/reference/about-learner-progress-and-at-risk-flags.md`, took the branch's side, and main's at-risk sentence was restored in commit f3bd286c4. The full suite passed remotely on f3bd286c4. The rebase's front-end check visited 8 pages at all three viewports with no failures. The upstream-change review found that main's changes leave this spec's direction unchanged.

## Diff scoping

Class: FULL. The changed files include admin modules (accounts, api_admin, deadlines, learner_progress, mail), `site_aware_models/static/site_aware_models/css/admin.css`, the numeric slider filter template, `pyproject.toml` and `uv.lock`, the Playwright helpers, the QA seed command and the user manual pages. Nothing was skipped: desktop, phone and tablet passes all ran.

## Smoke gate

Pass. Pages loaded: `/`, `/admin/`, `/admin/freedom_ls_learner_progress/courseprogress/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | Index and Users changelist (57 users) open. Local `unfold/js/htmx/htmx.js` loads, with no request to cdn.jsdelivr.net. No console errors apart from the known vendored notice. |
| 2 | desktop | pass | Reset password opens the form. Mismatched passwords show an error. A matching strong password returns with a success message. The old password is refused and the new one signs the learner in. |
| 3 | desktop | pass | Export downloads straight away. All 57 users are listed and `=SUM(1)` is escaped to `'=SUM(1)`. The selected-rows export holds exactly the 2 ticked rows. A staff user with no permissions gets 403. |
| 4 | desktop | pass | The Object permissions page renders in the unfold theme. The manage-user page grants and removes a permission. Saving the unchanged organisation works. |
| 5 | desktop | pass, with B3 | Revoke, Resume course and Resend actions and their confirmation pages render inside the admin. Cancelling and going back change nothing. Revoked, ended and sent records show no action. |
| 6 | desktop | pass | Date-only range, 12:00 from-time, empty result (no error) and reset all behave as planned. |
| 7.1 | phone, tablet | fail | See B1 and B2. Course progress and messaging policy changelists pass. |
| 7.2 | phone | pass | Force-delete chevron is 16x16 and rotates 180deg when the row opens. |
| 7.3, 7.4 | phone | pass | Reports Generate and webhooks Send Test pages fit, with no horizontal scroll and visible labels. |
| 7.5 | phone | pass | The sidebar opens as a drawer and "Django administration" goes to `/admin/`. |
| 8 | desktop | pass | Learner dashboard and topic load, and Next works over HTMX (topic completes, bar moves to 29%). Educator dashboard and cohort panels load over HTMX. No console errors. |

![](screenshots/page-2026-12-10T04-17-43-350Z.png)
![](screenshots/page-2026-12-10T04-18-28-248Z.png)
![](screenshots/page-2026-12-10T04-18-38-271Z.png)
![](screenshots/page-2026-12-10T04-19-19-665Z.png)
![](screenshots/page-2026-12-10T04-20-50-688Z.png)
![](screenshots/page-2026-12-10T04-24-09-712Z.png)
![](screenshots/page-2026-12-10T04-24-38-731Z.png)
![](screenshots/page-2026-12-10T04-27-10-082Z.png)
![](screenshots/page-2026-12-10T04-27-25-565Z.png)
![](screenshots/page-2026-12-10T04-27-34-657Z.png)
![](screenshots/page-2026-12-10T04-28-37-995Z.png)

## Bugs

### B1: User change page's Reset password button is clipped off the card below lg

Manifestations:
- Test 7.1-password, phone (390px)
- Test 7.1-password, tablet (768px)

![](screenshots/page-2026-12-10T04-26-38-379Z.png)
![](screenshots/page-2026-12-10T04-30-33-798Z.png)

Expected: on a phone and a tablet the Password row's Reset password button is visible and reachable, so the password change form can be opened (Test 2's flow). The hash summary wraps or truncates inside the card.

Actual: Unfold 0.112's `read_only_password_hash_new` widget renders the hash summary and button in one flex row that does not shrink (813px wide in a 332px column). The card's `overflow: hidden` clips it. At 390px the button sits at x=709-842, entirely off screen. At 768px it is cut to "Rese". A phone user cannot reach the password change form.

### B2: Outbound email changelist breaks a hyphenated recipient address at the hyphen below lg

Manifestations:
- Test 7.1, phone (390px)
- Test 7.1, tablet (768px)

![](screenshots/page-2026-12-10T04-25-10-731Z.png)
![](screenshots/page-2026-12-10T04-30-49-908Z.png)

Expected: an email address in a changelist cell stays whole on one line, and the table scrolls sideways inside its card instead.

Actual: the Recipients cell (`field-recipients_display`, `white-space: normal`) wraps `qa-render@example.test` at its hyphen into "qa-" and "render@example.test" at both widths.

### B3: Admin sidebar cuts off long model names with no way to read the rest

Manifestations:
- Test 5-sidebar, desktop (1440px)

![](screenshots/page-2026-12-10T04-22-10-575Z.png)
![](screenshots/page-2026-12-10T04-21-41-285Z.png)

Expected: every sidebar label can be read in full.

Actual: four labels ("Cohort course registration deadline configs", "Learner course registration deadline configs", "Cohort course registration messaging configs", "Learner course registration messaging configs") are `white-space: nowrap`, `overflow: hidden` and `text-overflow: ellipsis`, with no `title` attribute. The last word never shows, and the clip falls at the sidebar edge (the shot reads "Learner course registration messaginc"). The links work and the four stay distinguishable. This is unfold's own sidebar styling and this branch's CSS does not touch the sidebar. The spec accepts unfold's redesign as the new look, so whether to wrap the labels or add tooltips is a design decision for the user.

## Layout probe

The probe's region selectors name the FLS learner/educator shell. On admin pages every region is `missing`, which is expected and not a flag. On the learner topic page and the educator cohort page all three regions were found, with no flags.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/admin/` | ![](screenshots/page-2026-12-10T04-17-43-350Z.png) | clean |
| 1 | desktop | `/admin/freedom_ls_accounts/user/` | ![](screenshots/page-2026-12-10T04-17-57-450Z.png) | clean |
| 2 | desktop | `/admin/freedom_ls_accounts/user/73/change/` | ![](screenshots/page-2026-12-10T04-18-15-396Z.png) | clean |
| 2 | desktop | `/admin/freedom_ls_accounts/user/73/password/` | ![](screenshots/page-2026-12-10T04-18-28-248Z.png) | clean |
| 3 | desktop | `/admin/freedom_ls_accounts/user/?is_staff__exact=0` | ![](screenshots/page-2026-12-10T04-19-19-665Z.png) | clean |
| 4 | desktop | `/admin/freedom_ls_organisations/organisation/<pk>/permissions/` | ![](screenshots/page-2026-12-10T04-19-47-877Z.png) | clean |
| 4 | desktop | `.../permissions/user-manage/77/` | ![](screenshots/page-2026-12-10T04-19-57-637Z.png) | clean |
| 4 | desktop | `/admin/freedom_ls_organisations/organisation/<pk>/permissions/` | ![](screenshots/page-2026-12-10T04-20-50-688Z.png) | clean |
| 5 | desktop | `/admin/freedom_ls_api/apikey/revoke/` | ![](screenshots/page-2026-12-10T04-21-27-750Z.png) | clean |
| 5 | desktop | `/admin/freedom_ls_deadlines/coursepause/<pk>/resume/` | ![](screenshots/page-2026-12-10T04-21-41-285Z.png) | clean |
| 5 | desktop | `/admin/freedom_ls_mail/outboundemail/<pk>/resend/` | ![](screenshots/page-2026-12-10T04-22-10-575Z.png) | clean |
| 6 | desktop | `/admin/freedom_ls_learner_progress/courseprogress/?completed_time_from_0=2026-12-10&completed_time_to_0=2026-12-10` | ![](screenshots/page-2026-12-10T04-24-09-712Z.png) | clean |
| 6 | desktop | `/admin/freedom_ls_learner_progress/courseprogress/` (empty) | ![](screenshots/page-2026-12-10T04-24-38-731Z.png) | clean |
| 7 | phone | `/admin/freedom_ls_mail/outboundemail/` | ![](screenshots/page-2026-12-10T04-25-10-731Z.png) | clean |
| 7 | phone | `/admin/freedom_ls_accounts/user/73/change/` | ![](screenshots/page-2026-12-10T04-26-38-379Z.png) | clean |
| 7 | phone | `/admin/freedom_ls_accounts/user/force-delete/?ids=73` | ![](screenshots/page-2026-12-10T04-27-10-082Z.png) | clean |
| 7 | phone | `/admin/freedom_ls_webhooks/webhookendpoint/<pk>/send-test/` | ![](screenshots/page-2026-12-10T04-27-25-565Z.png) | clean |
| 7 | phone | `/admin/freedom_ls_learner_progress/courseprogress/` | ![](screenshots/page-2026-12-10T04-27-45-180Z.png) | clean |
| 8 | desktop | `/courses/functionality-demo-show-end-with-topic/2/` | ![](screenshots/page-2026-12-10T04-28-37-995Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/cohorts/<pk>/__tabs/learners` | ![](screenshots/page-2026-12-10T04-30-09-453Z.png) | clean |
| 7 | tablet | `/admin/freedom_ls_accounts/user/73/change/` | ![](screenshots/page-2026-12-10T04-30-33-798Z.png) | clean |
| 7 | tablet | `/admin/freedom_ls_mail/outboundemail/` | ![](screenshots/page-2026-12-10T04-30-49-908Z.png) | clean |

The probe reports "clean" on the B1 and B2 pages. It does not detect the clipped button or the mid-address wrap, which were found by hand.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Re-ran `qa_create_admin_render_seed` on DemoDev for 2026-12-10: replaced its API keys, course pauses and outbound emails (new pks), re-stamped course progress completions to 2026-12-07 11:00, 2026-12-09 14:00, 2026-12-10 09:15 and 2026-12-10 22:30 UTC, webhook endpoint kept | `sdd:qa-data-helper` | none |

Test-driven changes in the database: learner `qa_pw_learner` (pk 73) now has the password `Qa-Render-Strong-91!` until the seed is re-run, and the first completion in Test 8 moved `qa_render_learner`'s course progress from 0% to 29%.

## Bug status

| Bug | Title | Lane | Status |
|---|---|---|---|
| B1 | User change page's Reset password button is clipped off the card below lg | green | **FIXED** (commit: 60f4b242f) |
| B2 | Outbound email changelist breaks a hyphenated recipient address at the hyphen below lg | green | **FIXED** (commit: 931b1989d) |
| B3 | Admin sidebar cuts off long model names with no way to read the rest | red | **UNRESOLVED** |

- **FIXED** (commit: 60f4b242f) — User change page's Reset password button is clipped off the card below lg. Re-checked on the live server: the button sits at x=228-361 inside a card ending at 374 at 390px, and at x=606-739 inside 752 at 768px; the hash summary truncates with an ellipsis ![](screenshots/page-2026-12-10T04-47-17-803Z.png). Desktop user change page and the users and course progress changelists unchanged.
- **FIXED** (commit: 931b1989d) — Outbound email changelist breaks a hyphenated recipient address at the hyphen below lg. Re-checked at 390px and 768px: both addresses on one line, page scrollWidth equals the viewport ![](screenshots/page-2026-12-10T04-52-05-560Z.png).
- **FIXED** (commits: 60f4b242f, 931b1989d) — test run after the fixes: full tier (the fixes touch `site_aware_models/**`), run locally because the remote runner refused a dirty tree: 21299 passed, 0 failed, 2 skipped.
- **UNRESOLVED** — Admin sidebar cuts off long model names with no way to read the rest (reason: unfold's own sidebar styling, accepted as the new look; wrapping the labels or adding tooltips is a design decision).

B3 is UNRESOLVED because the truncation is unfold's own sidebar styling, which the spec accepts as the new look. The links work and stay distinguishable. Whether to wrap labels or add tooltips is a design decision for the user.

## General notes

Observations, not bugs:
- `/favicon.ico` returns 404 on admin pages. This predates the branch.
- Django's `RelatedObjectLookups.js` logs an 'unload' permissions-policy console notice. It is known and vendored.
- The admin index shows two "Accounts" groups, because allauth and FLS share the label. This predates the branch.
- Unfold's empty-state copy reads "This page yielded into no results." It is upstream wording.
- The object-permissions manage-user page uses Django's two-box permission picker, not the checkboxes the plan describes. It works.
- At 1440px the course progress table (1613px) scrolls sideways inside its card, and the page does not.
- Non-screenshot files (a user CSV export, console logs, snapshot yml) were kept out of the spec dir.
- The seed re-run forced `qa_render_learner`'s course progress to 0% by direct update, so Test 8 showed 0% with topic 1 already Completed. This is a seed artefact, not a code fault.

status: ok · reason: 3 bugs — 2 fixed, 1 unresolved; report rendered, screenshots verified
