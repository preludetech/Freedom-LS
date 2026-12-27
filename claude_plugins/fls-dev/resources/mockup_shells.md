# FLS page shells for mockups

What every FLS page is drawn inside, for `Skill(sdd:mockups)`. Sizes are at a 1280px-wide
viewport, default theme. This file describes the templates named in each section; when one of
those templates changes, change this file with it.

## Theme

| Role | Hex | Used for |
|---|---|---|
| primary | `#2B6CB0` | top bar, links, active nav and tab, primary buttons, chosen answer border |
| on-surface | `#1A2332` | body text and headings |
| muted | `#4A5568` | secondary text, labels, captions |
| surface | `#FFFFFF` | cards, sidebar, header band |
| surface-2 | `#F3F4F6` | educator canvas, table header rows, footer |
| border | `#D1D5DB` | card and table borders, rules |
| input border | `#6B7280` | text inputs |
| success | `#38A169` | ticks, "Marked correct", pass ring |
| error | `#D23319` | crosses, "Marked incorrect", fail ring, count badges |

Status badges are pills, 11–12px semibold, light tint with dark text:

| Tone | Fill | Text |
|---|---|---|
| success | `#F0FFF4` | `#22543D` |
| error | `#FFF5F5` | `#742A2A` |
| info | `#EBF8FF` | `#2A4365` |
| warning | `#FFFFF0` | `#744210` |
| muted | `#F3F4F6` | `#4A5568` |

Radii: 4px small, 6px buttons and inputs, 8px cards and badges. Font: the system sans stack;
draw it as Helvetica.

Buttons: primary is a blue fill with white text; secondary is white with a grey border; ghost
and link are text only, link in primary blue.

## Top bar (every page)

`base/templates/partials/header_bar.html`. Full width, 64px tall, primary blue fill, white text.

- Left: the site title, bold, 22px (a logo before it when the site has one).
- Right, 8px apart: Messages (speech-bubble icon), the notification bell (red count pill on its
  top right corner when there is something unseen), the avatar (40px circle with white initials).
- No navigation links in the bar.

The avatar menu holds "Account", "Educator Interface", "Admin Panel" (staff), "Sign Out".

## Footer (every page)

Grey (`surface-2`) strip with a top border: "© 2026 {site}", "Terms and Conditions",
"Privacy Policy". Compact (28px) on course and educator pages.

## Educator shell

`educator_interface/templates/educator_interface/_shell.html` and the panel framework's
`views/_main_base.html`. URL `/educator/organisations/<org>/...`.

**Sidebar**, 256px, white, right border, full height:

1. Overline "ORGANISATION", then a bordered box: a 24px tile with the organisation's
   `profile_logo`, else its `logo`, else `Organisation.initials`, else the `unknown` icon (the
   order `<c-organisation-mark>` uses), the organisation name, a chevron.
2. Overline "TEACHING": Dashboard, Cohorts, Learners, Courses.
3. Overline "ADMINISTRATION": Staff, Audit log.
4. Pinned at the bottom under a rule: avatar chip with name and email, gear button.

Each item is an outline icon and a 14px label. The active item has a grey (`surface-2`) fill,
semibold blue text and a 2px blue bar on its left edge. A page under a learner keeps "Learners"
active; under a cohort, "Cohorts".

**Content column**, the rest of the width, no max width:

- **Back link strip** (white, ~36px): "← {label}" in semibold blue, 14px. Instance pages only.
  There are no breadcrumbs.
- **Header band** (white, bottom border, 32px side padding):
  - h1 (24px bold) with the badge slot right beside it on the same line. The slot shows only a
    non-default state ("Inactive", "Pending").
  - A muted subtitle line under it.
  - Stats, when the page has any: an inline row of large figures (24px semibold) with a small
    muted label under each, 32px apart. No boxes and no fill around a stat.
  - Tabs on the band's bottom edge when there is more than one: 14px labels; the active tab is
    semibold blue with a 2px blue underline.
  - The one button the header may hold is a title action, a small text link straight after the
    title: Edit, on a learner's or cohort's page. See `InstanceView.get_title_actions` in
    `panel_framework/views.py`. Every other action sits on the card of the thing it changes.
- **Canvas**: `surface-2` grey, 24px padding, white cards stacked 24px apart. A card is white,
  1px border, 8px radius; its title is an h2 (18px semibold) at the top left with no rule under
  it; a header action (small secondary button) sits at its top right.

### Educator components

- **Table**: grey header row with muted semibold labels, rows ruled by 1px lines, 40px tall. A
  row's name is a blue link; a 32px quick-view icon button can follow the name.
- **Definition grid**: uppercase 11px muted labels with the value under each, two or three
  columns.
- **Confirm dialog**: 512px wide, centred over a dark scrim, white, 8px radius.
  - Header with a bottom rule: an 18px semibold title phrased as a question, X button on the right.
  - Body: plain paragraphs, 16px apart. A refusal adds a red error callout at the top of the body.
  - Reason field: label "Reason" (required) or "Reason (optional)", a **single-line** text input,
    then muted help text "Only staff can see this. It is shown in the history."
  - Footer with a top rule: "Cancel" (secondary) on the left, the confirm button on the right
    (primary, or error red for a delete).
- **Quick view**: a 480px drawer docked on the right edge, below the top bar, full height, left
  border, no scrim. Header strip: overline "QUICK VIEW", an "Open full page" icon button, an X.
  Body: the record name (18px semibold), a muted subtitle, then a definition grid.

### Educator pages

**Learner detail** (`panels/learner/instance_view.py`). Path: Learners → a learner.
Header: name, email subtitle, badge only if Pending or Inactive, no stats. Tabs: Overview,
Courses, Messages, Settings, History. The Courses tab is one card "Courses" with a "Register for a
course" button and a table: Course (link and quick-view button, muted "via {cohort}" under it) |
Status | Progress | Items | Last completed. An inactive individual registration is a row of its own
under its course's current run, with an "Inactive" badge in Status. Rows have no buttons, except
Reactivate on an inactive registration and Deactivate on an active individual one with no course
progress record; the Actions column shows only when a row has one. It has no attempts.

**Learner course** (`panels/learner/learner_course.py`). Path: Learners → a learner → Courses tab
→ the course name. Back link "Back to {learner}". h1 the course title; subtitle
"{learner} · via {cohort}". No tabs. Cards:

1. "Progress": badges, then figures Progress, Items completed, Quizzes passed, Last completed.
2. "Registration": how and when registered, with Restart course, Messaging settings and Deactivate
   in the footer. An inactive registration has Reactivate there, and an "Inactive" badge on the
   "Progress" card.
3. "Quiz results": Quiz | Attempts | Best | Latest | Pass mark | Result. A quiz is a group row
   with a chevron; its child rows read "Attempt N" (a blue link that opens the quick view).
   Latest reads "80% (8/10) · {date}". Result is a Passed or Failed badge.
4. "Completed items": Item | Completed.

Its quick view, opened from the Courses tab, puts every action of the page in one wrapping row of
buttons between the figures and the quiz results.

**Quiz attempt review** (`panels/learner/quiz_attempt.py`). Path: … Learner course → Quiz results
→ expand the quiz → "Attempt N" → "Open full page" in the quick view. Back link
"Back to {course}". h1 "{Quiz}, attempt N"; subtitle "{learner} · {course}"; no badge, no tabs.
Stats: Score "8/10", Percentage "80%", Result "Passed" / "Failed" / "No pass mark".

- Card "Summary", a three-column definition grid: Started, Completed, Completion reason,
  Time limit (when set), Pass mark, Attempts used (an attempt-limited quiz on the learner's
  current run). Pass mark reads "70%" or "No pass mark", and adds "It was 60% when this attempt
  was completed." when the recorded one differs. Attempts used reads "1 of 2", or "2 of 2, no
  attempts left".
- Card "Paper": at most one callout at the top (warning or info, with any further messages under
  a closed "Details" disclosure), then "Page 1 of 3: {page title}" and questions in a 672px
  column, 24px apart. Each question is a bold "3. {question text}", with a "Retired" (muted) or
  "Changed since this attempt" (warning) badge above it when either holds, then one bordered row
  per option (radio or checkbox, option text; right-aligned "Learner's answer" in blue on the chosen
  row and "Correct answer" in green on the correct one; the chosen row has a blue border and pale
  blue tint). Under the options, the verdict line, 14px: green ✓ "Marked correct", red ✗
  "Marked incorrect", or muted "Not marked".

**Cohort report** (`panels/cohort/report_panels.py`). Path: Cohorts → a cohort → Report tab.
Cohort tabs: Overview, Learners, Courses, Report, Settings, History. Cards:

1. "Downloads": "Generate report" in the card header; table Generated | By | Download.
2. "Cohort report": "Figures as of {datetime}" and a ghost "Refresh"; "Cohort at a glance"
   figures; "Learners needing attention"; "Summary of learner progress" with one table per
   course: Learner | Status | Completion | Last item completed | When | one column per quiz,
   headed by an abbreviation (Air Law Quiz → "ALQ") explained in a legend under the table. A
   quiz cell reads "80%", a Passed/Failed badge, muted "×2" (attempts). Then "Quiz confusions
   across the cohort".

**Cohort report PDF** (`reports/templates/reports/`): portrait A4, black on white. Summary table
Learner | Completion | Last item completed | When | quizzes (no Status column). A quiz cell is
"✓ 80% ×2" on a pale green fill, "✗ 60% ×2" on pale red, "—" when not attempted.

## Learner course shell

`learner_interface/templates/learner_interface/_course_base.html`, below the top bar:

- **Course outline**, 320px, white, left column:
  - Eyebrow "COURSE OUTLINE", the course title (18px semibold), a progress bar and
    "{n}% complete".
  - Numbered rows ("1.", "2.3" inside a part): a type icon coloured by status (green complete,
    red failed, blue ready, faded locked), then the title. The current row has a pale blue fill
    and semibold title.
  - "REFERENCE" and "Revision" at the bottom.
- **Content column**, 48px gap after the outline, max 896px:
  - Breadcrumb, small and muted: "{Course} > {Part} > {Item}"; the last crumb darker.
  - The page body.
  - The player footer: a top rule, "Previous" (secondary, back arrow) on the left, and
    "Next" ("Finish Course" on the last item) / "Retry quiz" / "Return to course" on the right.

### Learner pages

**Quiz results** (`course_form_complete.html`). Path: course → the quiz in the outline, after
submitting.

1. Verdict card, centred, with a 6px coloured strip across its top: green "Quiz passed!" with
   "Well done for completing **{quiz}**."; red "Quiz not passed" with "You need {N}% to pass.
   Review the material and try again."; grey "Quiz complete" when there is no pass mark.
2. Attempt line, when the quiz has a limit: "Attempts: 2 of 3 used, 1 left."
3. Score ring, centred: a 128px ring in the verdict colour with "{pct}%" in its centre, then
   "{score} / {max}" (bold, 30px) and muted "correct" under it.
4. "Review incorrect answers" cards, when the quiz shows them.
5. Player footer.

There is no attempts table on this page.

**Quiz start** (`course_form.html`). The quiz intro, a "Start quiz" button, then "Previous
attempts": up to five bordered rows, date (muted) on the left, "{pct}%" and muted
"({score} / {max})" on the right. No header row.

## Notifications (any page)

The bell opens a 384px dropdown under it, right-aligned, white, bordered, large shadow.

- Top row: "Notifications" and muted "{n} unread".
- Rows: a 36px tinted icon square, the message (bold when unread, two lines at most), then muted
  "{category} · {time}" ("5 min ago"); unread rows have a pale blue fill and a blue dot on the
  right. The message is the whole notification: there is no separate title.
- Bottom row: "Mark all as read" (ghost) and "See all →".
