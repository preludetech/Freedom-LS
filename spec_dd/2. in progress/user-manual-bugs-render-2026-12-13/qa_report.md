# Frontend QA report: user manual bugs, render run 2026-12-13

Test plan: `3. frontend_qa.md`. Result: 4 bugs documented (B1 to B4).

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked here exists
there. The run did not abort at the smoke gate, so every step ran, apart from the tests recorded as
skipped under General notes. Mobile was 375x812, desktop 1280x800, and tablet 768x1024 for two tests.

## Diff scoping

Class: **FULL**. Changed files: 162 files across templates, static js/css, python and demo_content.
Nothing was skipped: the mobile, tablet and desktop passes all ran where the plan called for them.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/` (which redirected to
`/educator/organisations/demodev/dashboard`).

## Design check

No design states tested.

## Bug B1: Tab row does not scroll a keyboard-focused tab into view

Manifestations: 1.7 (mobile).

![](screenshots/page-2026-12-14T19-15-04-310Z.png)

- Expected: tabbing onto a tab clipped at the edge of an overflowing tab row scrolls the row so the
  focused tab and its focus ring are fully in view.
- Actual: with History focused on the cohort page at 375, `scrollLeft` stays 0. History sits at x
  353-424 against a strip ending at 359, under the right-edge fade, with only a sliver of its focus
  ring showing. `element.focus()` does not scroll it either, but `scrollIntoView({inline:'nearest'})`
  does. The package's `tabStrip` Alpine component has no `focusin` handling.

## Bug B2: Outline row title squeezed to one letter in the desktop player sidebar

Manifestations: 3.4 (desktop).

![](screenshots/page-2026-12-14T19-18-31-858Z.png)

For contrast, the 375 outline sheet where the same row truncates correctly:

![](screenshots/page-2026-12-14T19-18-59-464Z.png)

- Expected: an outline item with the In progress chip and a date still shows a readable title.
- Actual: in the ~280px desktop player sidebar, "Knowledge Check" shows as "K". The shrink-0 chip
  and the shrink-0 date take the whole row (`course_minimal_toc.html`). At 375 and at 768 (bottom
  drawer, `screenshots/tablet-outline-drawer.png`) the title reads fine.

## Bug B3: End-with-quiz topic embeds an unrelated video

Manifestations: 6.2 (desktop).

![](screenshots/page-2026-12-14T19-22-07-060Z.png)

- Expected: the video matches the text: a driver working through a delivery schedule.
- Actual: the embed (YouTube `IjfSA3kMQP0`) is "Getting Git 02 01 what is a graph". The text and the
  embed's title attribute both describe a driver working through a schedule.

## Bug B4: Route diagram leaves Stop 1 as a dead end

Manifestations: 6.2 (desktop).

![](screenshots/page-2026-12-14T19-22-07-060Z.png)

- Expected: the diagram shows a route from the depot through three stops, each leg linking one stop to
  the next, as the text and alt text say.
- Actual: the diagram kept the old graph's shape. Depot to Stop 1 has no onward leg
  (`demo_content/functionality_demo_end_with_quiz/2. topic/images/graph1.drawio.svg`).

## Layout probe

No layout records: the layout probe did not run in this QA run.

## Data changes

| What changed | Call or command | Files written |
|---|---|---|
| Test 4 needed three users the seeds don't make. Created ada.okeke@, ben.marais@, cara.naidoo@yourbrand.test (password = email, emails verified) on DemoDev. All three got mark_moderator in Your Brand (assign_object_role creates an active StaffMember row, so Ada's and Cara's Your Brand rows were deleted and Ben's set inactive). Cara also got mark_moderator with an active StaffMember in Northwind Logistics. | QA data helper (database changes only) | none |

## Bug status

- B1: **FIXED** (commit: django-panel-framework 36d190c; FLS pin e837bf182) — Tab row does not scroll a keyboard-focused tab into view
- B2: **FIXED** (commit: 1de24db98) — Outline row title squeezed to one letter in the desktop player sidebar
- B3: **UNRESOLVED** — End-with-quiz topic embeds an unrelated video (reason: choosing a replacement video, or dropping the embed, is a content decision; no test can prove a video matches the text)
- B4: **UNRESOLVED** — Route diagram leaves Stop 1 as a dead end (reason: the fix attempt rebuilt the diagram as a tall vertical chain that renders about 1,500px high at desktop width, so it was reverted (7d0f18171, reverted by 1f6aad3bd); the diagram's layout, and whether to keep the original Stop 3 to Depot return leg, need a decision)

## General notes

Results by test: 1.1-1.6, 1.8, 1.9 (desktop and tablet), 2.1-2.8, 3.1-3.3, 3.5-3.7, 4.1-4.8, 5.1-5.2,
5.4, 6.1, 6.3-6.6, 6.8 and 7.1-7.5 passed. 1.7, 3.4 and 6.2 failed (B1, B2, B3, B4).

Not tested:
- 3.8 (paused-course side effect) was not driven in the browser. The Paused chip branch is unchanged
  and its view tests (`test_course_paused.py`) passed in the full suite.
- 5.3 (course detail byline) and 5.5 (dark mode) were not driven.
- 6.3 to 6.5 were checked in the rendered course and source yaml, not by sitting the quizzes or
  waiting for the idle presence warning.
- 5.1: Harbour College's course is not in the admin's catalogue, so its card was not seen there.

Observations with no action attached:
- The generated `profile_logo` artwork for Harbour College and Northwind Logistics is a single-letter
  monogram (H, N in a dark circle), which reads much like an initials tile (5.1, 5.4).
- Some unchanged body text still describes the platform rather than a subject: the course parts
  subtitle "Demonstrating course organisation with parts", its Knowledge Check asking which file marks
  a course part (`part.yaml`), and the declaration quiz text "This quiz shows its own declaration text
  before the first question". These files were outside the rewrite's listed scope (6.1).
- The attempt review Paper shows each question's UUID in small mono text under its text
  (`data-testid` question-id). It looks deliberate and is outside this spec (7.2).
- Unreferenced screenshots also sit in `screenshots/`: `tablet-player-outline.png` and several
  `page-...` captures from steps recorded without a link.

status: ok · reason: 4 bugs — 2 fixed, 2 unresolved; report rendered, screenshots verified
