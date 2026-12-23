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
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/base/templates/partials/messages.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - demo_content/functionality_demo_presence_rule/01. start-here/content.md
  - demo_content/functionality_demo_presence_rule/02. Enforced part/part.yaml
  - demo_content/functionality_demo_presence_rule/02. Enforced part/02. rule-off/content.md
captured: 297d14c5f
---

# How to set an inactivity rule

Make learners keep interacting with a topic or quiz, and take them off it when they stop.

Part 1 of 3. Next: [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md).

## Who this is for

Course author.

## Settings

The learning system calls this rule a presence rule. You can set it on a topic, on a quiz or
other form, or on a course part, where it covers every topic and quiz in the part. Activities,
articles and the course itself can't carry the rule.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `presence_timeout_seconds` | Whole number | The timeout: how many seconds the learner may go without interacting before they are taken off the page. `0` on a topic or quiz turns off its course part's rule for that page. Left out, the page uses its course part's rule, or has none | Yes, for a rule | `45`, `150` |
| `presence_warning_seconds` | Whole number | The warning time: how many seconds before the end of the timeout a warning opens. Left out, it is 60 | No | `20`, `60` |
| `presence_exit` | `dashboard` or `logout` | Where the learner goes when the time is up: `dashboard` takes them to their dashboard, `logout` signs them out. Left out, it is `dashboard` | No | `logout` |

## How the rule runs

| Name | Type | Description |
| --- | --- | --- |
| `presence_timeout_seconds` | Whole number | Seconds without interaction before the learner is taken off the page |
| `presence_warning_seconds` | Whole number | Seconds before the end of the timeout that the warning opens |

![Timeline: the learner interacts, stops interacting, the warning opens with a countdown, then the learner goes to the dashboard or is signed out. Interacting during the warning starts the time again.](../images/author-set-an-inactivity-rule-timeline.drawio.svg)

*How an inactivity rule runs on one page.*

The warning sits inside the timeout. With a timeout of 150 and a warning time of 60, the warning
opens after 90 quiet seconds, and the learner leaves at 150. Any interaction during the warning
closes it and starts the time again.

Because the default warning time is 60 seconds, a timeout of 60 or less needs its own
`presence_warning_seconds`. For example, a 45-second timeout needs a warning time from 20 to 44.

Clicking, typing, scrolling, touching and moving the pointer count as interaction. Clicking into
an embedded video or PDF counts once. Watching a video or reading a PDF does not count. Give a
page with long media a timeout longer than the media, or turn the rule off on that page.

## Which exit to choose

| Name | Type | Description |
| --- | --- | --- |
| `presence_exit` | `dashboard` or `logout` | Where the learner goes when the time is up |

- Choose `dashboard` when you want learners kept at the screen but free to carry on at once. It
  is the gentler exit.
- Choose `logout` when your rules say an unattended learner must be signed out. The learner signs
  in again and goes back to the course.

## Where a page's rule comes from

| Name | Type | Description |
| --- | --- | --- |
| `presence_timeout_seconds` | Whole number | The timeout. `0` on a topic or quiz turns off its course part's rule |

The learning system looks for a rule in this order, and uses the first it finds:

1. The topic's or quiz's own timeout. Any number above `0` makes the page's whole rule. `0` means
   no rule on this page.
2. The rule on the course part that holds the page.
3. No rule.

A page's own rule replaces its course part's rule whole. Settings are never mixed. So a topic
that sets only a timeout gets the default warning time and exit, not the course part's. A course
part treats `0` the same as no rule.

## What the rule leaves alone

- The learning system enforces the rule too. A learner who closes the tab or turns off
  JavaScript is taken off the page on their next visit, once the time has passed.
- Leaving the page for another page of the course, or signing out, stops its clock. Only a
  learner who stays on a page, or leaves without signing out, is taken off.
- A quiz attempt stays open after the learner is taken off it, unless the quiz is set to end
  the attempt then, as a fail or marked on the saved answers. See
  [How to end a quiz attempt when the learner leaves](set-quiz-disturbance.md). Answers not yet saved on the page
  are lost, so give a quiz enough time to finish a page. A time limit on the quiz keeps running.
- The rule does not apply while the course is paused for the learner, or on a page they can't
  open any more.
- There is no per-learner or per-cohort exception.
- Each time the rule takes a learner off a page, the learning system keeps a record. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).

## What is checked

| Name | Accepted values |
| --- | --- |
| `presence_timeout_seconds` | A whole number of 0 or more. A rule that warns needs at least 21 |
| `presence_warning_seconds` | A whole number of at least 20, and shorter than the timeout. Only beside a timeout above 0 |
| `presence_exit` | `dashboard` or `logout`. Only beside a timeout above 0 |

A warning time or exit with no timeout, or beside a timeout of `0`, is refused.

## What learners see

A quiz or other form with a rule lists **Stay active** on its start page, with its own time.
Topics and pages with questions don't show the rule, but it still applies there. Say so in the
topic's text if learners need to know.

![The Dock Safety Check start page, with the row Stay active, Every 2 minutes 30 seconds outlined.](../images/learner-stay-active-on-a-timed-page-03.png)

*As Aisha Khan: this quiz needs activity at least every 2 minutes 30 seconds.*

When the warning time is reached, a window asks whether the learner is still there, with a
countdown.

![The Are you still there? window reading We'll sign you out in 0:19 unless you carry on, with I'm still here outlined.](../images/learner-stay-active-on-a-timed-page-04.png)

*As Aisha Khan: the countdown shows how long is left.*

With the `logout` exit, a message at the bottom of the sign-in page then says why the learner was
signed out.

![Log in page. A message at the bottom right says there was no activity on Before You Enter the Dock for 45 seconds, outlined.](../images/learner-stay-active-on-a-timed-page-05.png)

*As Aisha Khan: the message names the page and the time.*

With the `dashboard` exit, a message at the bottom of the dashboard says why the learner was
brought back.

![Dashboard. A message at the bottom right, outlined, says there was no activity on Trucks and Forklifts for 2 minutes 30 seconds.](../images/learner-stay-active-on-a-timed-page-06.png)

*As Aisha Khan: the message links back to the course.*

## What educators see

The learner's course page lists each automatic exit, with the rule that applied and when it
happened.

![The Automatic exits panel, outlined, with three rows. Each row has a page, times, exit, trigger, timeout and warning.](../images/educator-review-automatic-exits-02.png)

*As Amara Okafor: each row keeps the timeout and warning that applied.*

## Result

Each quiz with a rule lists **Stay active** on its start page. On any page with a rule, a learner
who stops interacting sees the warning, then goes to their dashboard or is signed out.

To remove a rule, remove its settings.

## What happens next

Learners work through the pages with the rule in place. See
[How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md). Educators
can read each learner's automatic exits. See
[How to review automatic exits](../educator/review-automatic-exits.md).

## Related pages

- [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md)
- [How to review automatic exits](../educator/review-automatic-exits.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to end a quiz attempt when the learner leaves](set-quiz-disturbance.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
