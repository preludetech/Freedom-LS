# Research: UX patterns for example data in retired-content screenshots

Sources: the repo's manual pages, `.claude/user-docs/config.md` and `personas.md`, and the user-docs
`resources/page_standard.md` "Example data" section (lines 259-279). I did not fetch Moodle, Canvas,
Open edX or Docebo docs. The LMS comparison below is from general knowledge and is unverified. The
reserved-domain rule is RFC 2606 / RFC 6761 (https://www.rfc-editor.org/rfc/rfc2606,
https://www.rfc-editor.org/rfc/rfc6761).

## The project's own rules (these decide the seed)

- **Realistic names.** A "QA" or "Test" prefix, a numbered placeholder ("Cohort 1") or a joke name is
  a data fault. Fix the data, then capture. This rules out "QA Retire Cohort", "Cohort 1",
  "Cohort 2", "Retire A" and "Retire B".
- **Enough of it.** Enough rows to look in use, and each state the page explains shows up.
- **Example organisation.** Your Brand, with its logo. Initials or a blank tile where a logo belongs
  is a bug, not the design. `ensure_your_brand_organisation` (`freedom_ls/qa_helpers/your_brand.py`)
  is the helper, and the logos are in `freedom_ls/qa_helpers/fixtures/northside-*.png`.
- **Emails.** The persona map uses `first.last@yourbrand.test`. `.test` is reserved, so it can never
  reach a real mailbox. The email is the lower-cased name, joined with a dot.
- The manual already names the cohort "Intake January 2028" and the learner "Noah Jacobs". The
  administrator is Amara Okafor. The seed has to produce exactly these, or the captured pages and
  alt text go stale.

## What the on-screen data should look like

Cohort: "Intake January 2028" (the cohort-naming style the standard gives: "Intake February 2027").
Organisation switcher: "Your Brand" with its logo tile, not "DemoDev" and "D".

Learners: a small cohort of about 4 to 6 people with varied, full names. Mix first-name and
surname origins, as the persona map does (Okafor, Jacobs, Molefe, Khan, Dubois). Use one email
pattern throughout. Noah Jacobs is the learner the page follows, with an email like
`noah.jacobs@yourbrand.test`. No two learners share a surname or an initial pattern that looks
generated.

States, so each badge shows once and no state repeats without reason:

| State | Where it shows | What the data needs |
| --- | --- | --- |
| Retired topic | **Last item completed**, a quiz column | "What to Expect": Noah did it, and the item count drops to 1 of 6 |
| Retired course | The course heading with "Progress as of <date>", the Learners list, Registrations, Courses tab | One course retired after learners had progress: Noah 2 of 7, 29%. Registration stays Active |
| Retired quiz question and options | **Quiz confusions** | "What colour is the sky at midday?" with Blue (right) and Green (wrong), two learners choosing Green (Green x2) |
| Live courses beside the retired one | Registrations (three courses), Courses tab | At least two live courses, one above and one below the retired one, so Restart course is visible on the live rows and missing on the retired row |
| Mixed progress across learners | Summary tables | Different completion per learner: one finished, one half-way, one not started. This keeps a retired item's effect on percentages readable |

Dates: the retired-course date ("14 Dec 2026") should be recent and plausible relative to the cohort
(a January 2028 intake is a future date in the manual, so keep dates consistent between the cohort
name and the capture, or check how the existing seed handles this).

## Cross-LMS pattern (general knowledge, unverified)

Moodle (hidden or deleted-activity), Canvas (unpublished or concluded courses), Open edX
(archived courses) and Docebo (archived or unpublished learning objects) all keep the learner's
history and mark the retired item with a status label next to its name. Documentation for these
shows one learner row per state, in a small realistic class, rather than many rows of the same state.
That matches what the standard asks for here.

## Concrete asks for the seed

1. Everything in Your Brand, with the logo set, so the sidebar tile shows the logo.
2. Cohort "Intake January 2028". Learners with real full names, `@yourbrand.test` emails, listed in
   the persona map so `qa_apply_persona_map` leaves them alone and does not overwrite them.
3. Leave no leftovers. `qa_create_retired_content_scenario` currently adds "Retire A" and "Retire B"
   to the cohort. Remove them, or rename them as real learners in the persona map.
4. Retire a course, a topic and a quiz question after learners did work, so a fresh database shows
   every badge the page lists. The retire step must be part of the seed, not left to earlier runs.
5. Three registered courses in total for Noah, one retired, two live.

status: ok
