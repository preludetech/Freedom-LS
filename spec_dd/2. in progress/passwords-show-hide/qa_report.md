# QA report: show/hide password

## Methodology

Frontend QA of the show/hide password button, run in a browser against the plan in `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. The smoke gate passed, so no steps were skipped because of it.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/accounts/templates/accounts/widgets/show_hide_password.html`
- `freedom_ls/base/static/base/js/alpine-components.js`
- `freedom_ls/base/templates/account/signup.html`
- `freedom_ls/accounts/static/accounts/css/admin_password_toggle.css`
- `freedom_ls/accounts/forms.py`
- `freedom_ls/accounts/widgets.py`
- `config/settings_base.py`
- `freedom_ls/icons/*`

Nothing was skipped by scoping. Desktop, mobile (375px) and tablet (768px) passes all ran where the plan calls for them.

## Smoke gate

Pass. Pages loaded: `/` and `/accounts/profile/personal-details`.

## Results summary

| Test | Viewport | Result |
|---|---|---|
| 1.2 Sign-in checklist | desktop, mobile, tablet | pass |
| 1.2-caret Caret and focus survive a mouse toggle | desktop | **fail** (bug B1) |
| 1.3 Shown password submits masked | desktop | pass |
| 1.4 Wrong password re-render | desktop | pass |
| 1.5 Back button after showing | desktop | pass |
| 2.2 Signup, two buttons | desktop, mobile, tablet | pass |
| 2.3 Independent toggling | desktop | pass |
| 2.4 Mismatched passwords | desktop | pass |
| 2.5 Valid signup with fields shown | desktop | pass |
| 3.2 Set password (Learner B) | desktop | pass |
| 3.3 Application claim flow | desktop | skip |
| 4 Reset from link | desktop | pass |
| 5 Reauthenticate | desktop | pass |
| 6.1 Password panel (Learner A) | desktop, mobile, tablet | pass |
| 6.2 Wrong current password | desktop | pass |
| 6.3 Valid change | desktop | pass |
| 6.4 Password panel (Learner B) | desktop | pass |
| 7 JavaScript off | desktop | pass |
| 8 Admin login | desktop, mobile, tablet | pass |
| 9 Pages that must not get the button | desktop | pass |
| 10.1 Audio-reveal activity | desktop | skip |
| 10.2 Quick-view icon unchanged | desktop | pass (checked from data, not browsed) |
| 11 Edge | desktop | skip |

## Design check

No design states tested.

## B1: Clicking the show/hide button moves focus off the password input, so typing does not continue at the caret

Manifestations:

- `1.2-caret`, desktop

No screenshot was taken for this bug.

**Expected.** The QA checklist says: click into the middle of the text, toggle, keep typing, and the characters land where the caret was. The spec says the element is kept so its value, caret position and focus survive.

**Actual.** The caret position survives (selection 3,3 was kept). A mouse click on the button focuses the button, though. Typing `XY` went nowhere and the value stayed `abcdef`. The user has to click back into the input before typing continues.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-11T14-59-34-900Z.png) | clean |
| 6.2 | desktop | /accounts/profile/personal-details | ![](screenshots/page-2026-12-11T15-00-40-469Z.png) | clean |
| 5 | desktop | /accounts/reauthenticate/ | ![](screenshots/page-2026-12-11T15-01-43-052Z.png) | clean |
| 2.4 | desktop | /accounts/signup/ | ![](screenshots/page-2026-12-11T15-02-37-733Z.png) | clean |
| 4 | desktop | /accounts/password/reset/key/3-set-password/ | ![](screenshots/page-2026-12-11T15-03-30-000Z.png) | clean |
| 8 | desktop | /admin/login/ | ![](screenshots/page-2026-12-11T15-04-20-000Z.png) | clean |
| 1.2 | mobile | /accounts/login/ | ![](screenshots/page-2026-12-11T15-10-00-000Z.png) | clean |
| 2.2 | mobile | /accounts/signup/ | ![](screenshots/page-2026-12-11T15-10-01-000Z.png) | clean |
| 8 | mobile | /admin/login/ | ![](screenshots/page-2026-12-11T15-10-02-000Z.png) | clean |
| 6.1 | mobile | /accounts/profile/personal-details | ![](screenshots/page-2026-12-11T15-10-03-000Z.png) | clean |
| 1.2 | tablet | /accounts/login/ | ![](screenshots/page-2026-12-11T15-15-00-000Z.png) | clean |
| 2.2 | tablet | /accounts/signup/ | ![](screenshots/page-2026-12-11T15-15-01-000Z.png) | clean |
| 8 | tablet | /admin/login/ | ![](screenshots/page-2026-12-11T15-15-02-000Z.png) | clean |
| 6.1 | tablet | /accounts/profile/personal-details | ![](screenshots/page-2026-12-11T15-15-03-000Z.png) | clean |

Other screenshots from tests that were not layout probes: test 7 (JavaScript off) ![](screenshots/page-2026-12-11T15-04-10-000Z.png).

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Created Site DemoDev (domain 127.0.0.1:8993) and demo organisations; Learner A (password) and Learner B (unusable password), reset link and session cookie for B | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_password_toggle_learners.py` |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Clicking the show/hide button moves focus off the password input, so typing does not continue at the caret | **UNRESOLVED** — Clicking the show/hide button moves focus off the password input, so typing does not continue at the caret (reason: product/UX decision — the QA checklist expects typing to continue at the caret after a mouse toggle, the spec only requires the element to be kept so value, caret and focus survive; keeping focus in the input means the button must not take focus on mouse click, which changes how the button behaves for mouse and assistive-technology users) |

## General notes

Not run, and why:

- 3.3, the application claim flow: the dev database has no application-gated course or claimable application. pytest covers the claim redirect to set password (`test_claim_post_for_a_passwordless_account_redirects_to_set_password`).
- 10.1, audio-reveal activity: the dev database has no course content, so no such activity exists. The bundled icon data diff was checked instead: no existing glyph changed or was removed, only eye-off and eye-slash variants were added.
- 10.2, quick-view icon: not browsed, because there is no cohort data with rows. It was checked from the data instead: `mappings.py` only adds `show_password` and `hide_password`, and the `quick_view` and `reveal_hidden` mappings and every existing glyph in the lucide, ph and tabler `icons.json` files are byte-identical to main.
- 11, Edge: no Edge browser is available, and Chromium draws no reveal eye, so the single-eye check cannot be exercised here. The `::-ms-reveal` hiding rules are in place (wrapper utility and `admin_password_toggle.css`). The same applies to the "one eye only" checklist item in the other tests: it only shows that Chromium draws none.
- 6.3: the Password panel's success message itself was not captured. Learner A did sign in with the new password afterwards.

Difficulties:

- Browser Back after a failed POST sign-in gives `ERR_CACHE_MISS` in Chromium, so test 1.5 started from a fresh GET.

Observations unrelated to this branch (no action attached):

- Signup (2.4): `signup.html` renders each field's error above its label, so the password2 mismatch error sits under the first input visually although it belongs to the second. The layout is unchanged by this branch. The `aria-describedby` link is correct.
- Admin login (8): Unfold's login template renders no `next` field, so sign-in lands on the site dashboard (`/`) rather than `/admin/` (`LOGIN_REDIRECT_URL`). The page title reads "Log in | None" because Unfold's default `SITE_TITLE` is `None`.

status: ok · reason: report rendered, 1 bug documented (B1, unresolved pending triage)
