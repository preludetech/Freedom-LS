---
flow: inactivity-auto-exit
audience: author
part: 1 of 3
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/topic-files.md
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/skills/content-types/resources/course-files.md
  - claude_plugins/fls-content/validate/schema.py
  - freedom_ls/content_base/schema.py
  - freedom_ls/content_base/enums.py
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/learner_interface/presence.py
  - freedom_ls/learner_interface/middleware.py
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_notice.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - demo_content/functionality_demo_presence_rule/01. start-here/content.md
  - demo_content/functionality_demo_presence_rule/02. Enforced part/part.yaml
  - demo_content/functionality_demo_presence_rule/02. Enforced part/02. rule-off/content.md
captured: a4079deae
---

# How to set an inactivity rule

Make learners keep interacting with a topic or quiz, and take them off it when they stop.

Part 1 of 3. Next: [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The course exists as a content folder, with a `course.md` file.
- The topics, quizzes or course parts the rule covers exist as files in it.

## What the settings mean

The learning system calls this rule a presence rule. Three settings in a file's front matter set
it. You can put them on a topic (`content.md`), a form such as a quiz (`form.md`) or a course part
(`part.yaml`). Activities, articles and the course itself can't carry the rule.

| Setting | What it does | When nobody sets it |
| --- | --- | --- |
| `presence_timeout_seconds` | How many seconds the learner may go without interacting before they are taken off the page. The shortest rule is 21 seconds. `0` turns off the rule of the part that holds the page | No rule, unless the page's part has one |
| `presence_warning_seconds` | How many seconds before the end a warning opens. At least 20, and shorter than the timeout | 60 |
| `presence_exit` | Where the learner goes when the time runs out: `dashboard` takes them to their dashboard, `logout` signs them out | `dashboard` |

The warning sits inside the timeout. With a timeout of 150 and a warning of 60, the warning opens
after 90 quiet seconds, and the learner leaves at 150.

Because the default warning is 60 seconds, a timeout of 60 or less needs its own
`presence_warning_seconds`. For example, a 45-second rule needs a warning between 20 and 44.

### Which exit to choose

- Choose `dashboard` when you want learners kept at the screen but free to carry on at once. It is
  the gentler exit.
- Choose `logout` when your rules say an unattended learner must be signed out. The learner signs
  in again and goes back to the course.

### Where a page's rule comes from

The learning system looks for a rule in this order, and uses the first it finds:

1. The topic's or quiz's own `presence_timeout_seconds`. Any number above `0` is the page's
   whole rule. `0` means no rule on this page.
2. The rule on the part that holds the page.
3. No rule.

A page's own rule replaces its part's rule whole. Settings are never mixed. So a topic that sets
only `presence_timeout_seconds` gets the default warning and exit, not the part's. A part treats
`0` the same as no rule.

### What learners interact with

Clicking, typing, scrolling, touching and moving the pointer count as interaction. Clicking into an
embedded video or PDF counts once. Watching a video or reading a PDF does not count. Give a page
with long media a timeout longer than the media, or put `presence_timeout_seconds: 0` on it.

### What the rule leaves alone

- The learner sees one line under the page title: "This page needs some activity at least every
  2 minutes 30 seconds", with the page's own time. Quiz pages, where the questions are, don't
  show that line, but the rule still applies there.
- The server enforces the rule too. A learner who closes the tab or turns off JavaScript is taken
  off the page on their next visit, once the time has passed.
- Leaving the page for another page of the course, or signing out, stops its clock. Only a learner who stays
  on a page, or leaves without signing out, is taken off.
- A quiz attempt stays open after the learner is taken off it. Answers not yet saved on the page
  are lost, so give a quiz enough time to finish a page. A time limit on the quiz keeps running.
- The rule does not apply while the course is paused for the learner, or on a page they can't
  open any more.
- There is no per-learner or per-cohort exception.
- Each time the rule takes a learner off a page, the learning system keeps a record. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Steps

1. To give one topic its own rule, add the settings to the front matter of its `content.md`,
   between the two `---` lines. This example signs the learner out after 45 quiet seconds, with
   a warning 20 seconds before.

   ```yaml
   ---
   content_type: TOPIC
   title: Start here
   presence_timeout_seconds: 45
   presence_warning_seconds: 20
   presence_exit: logout
   ---

   This page signs you out after 45 seconds without interaction, with a warning 20 seconds before.
   ```

   A quiz takes the same settings in its `form.md`.

2. To give every topic and quiz in a course part the same rule, add the settings to the part's
   `part.yaml`. This example sets a timeout of 150 seconds, so the warning and exit keep their
   defaults: a warning 60 seconds before, then the dashboard.

   ```yaml
   ---
   content_type: COURSE_PART
   title: Enforced part
   presence_timeout_seconds: 150
   ```

   A `part.yaml` has no closing `---`.

3. To turn the part's rule off for one topic or quiz in it, set `presence_timeout_seconds` to `0`
   in that file. Leave out the other two settings.

   ```yaml
   ---
   content_type: TOPIC
   title: Rule switched off
   presence_timeout_seconds: 0
   ---
   ```

4. Check the content folder. Replace `<content folder>` with the folder that holds your courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check prints nothing more when the rules are valid. It stops with an error when a rule
   can't work as written:

   - a warning or exit without a timeout;
   - a warning or exit beside a timeout of `0`;
   - a warning under 20 seconds;
   - a warning as long as the timeout, or longer.

   For example, a 45-second timeout with no warning set, or with `presence_warning_seconds: 60`,
   gives an error that reads, after the file name:

   ```text
   presence_timeout_seconds is 45, so set presence_warning_seconds below 45 (and at least 20)
   ```

5. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Ask learners to keep interacting with the safety topics"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result.

## Result

Each page with a rule shows the one-line notice under its title. A learner who stops interacting
sees the warning, then goes to their dashboard or is signed out.

To remove a rule, delete its settings, then commit and load again.

## What happens next

Learners work through the pages with the rule in place. See
[How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md). Administrators
can read every automatic exit. See
[How to review automatic exits](../admin/review-automatic-exits.md).

## Related pages

- [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [Course author pages](index.md)
