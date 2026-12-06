# TOPIC and ACTIVITY Files

## TOPIC

A numbered directory (e.g. `01. welcome/`) inside a course or course-part directory,
containing a `content.md` with the topic's frontmatter and body. Put images used only by
this topic in the directory's own `images/` subfolder; shared images live in an `images/`
directory higher up (see `resources/file-layout.md`).

A flat numbered file (`01. welcome.md`) is accepted, but the directory-with-`content.md`
form is preferred.

### Frontmatter fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `content_type` | `TOPIC` | Yes | Must be exactly `TOPIC` |
| `title` | `str` | Yes | Rendered as the page H1 by the template |
| `subtitle` | `str` | No | Optional subtitle shown beneath the title |
| `description` | `str` | No | Optional description (not in body) |
| `due_date` | date | No | Fixed due date as a YAML date, e.g. `2026-03-14`. A date with a time (`2026-03-14 00:00:00`) is rejected. Not allowed together with `due_days_after_registration`. |
| `due_days_after_registration` | `int` (>= 0) | No | Due this many days after the learner registers for the course. Not allowed together with `due_date`. |
| `due_time` | `str` | No | Time of day the item falls due, a **quoted** 24-hour `"HH:MM"` such as `"17:00"`. Needs `due_date` or `due_days_after_registration`. Without it the item is due at the end of that day. |
| `presence_timeout_seconds` | `int` (>= 0) | No | Seconds the learner may go without interacting with the page before they are taken away from it. `0` turns off a rule the topic's part sets. The shortest rule is 21 seconds. Remove the key to remove the rule. See "Presence rule" below |
| `presence_warning_seconds` | `int` (> 0) | No (default `60`) | Seconds before the end of the timeout at which the learner is warned. At least `20`, and shorter than the timeout. Needs `presence_timeout_seconds` |
| `presence_exit` | `dashboard` or `logout` | No (default `dashboard`) | Where the learner goes when the rule lapses: their dashboard, or signed out. Needs `presence_timeout_seconds` |
| `minimum_learning_minutes` | `int` (> 0) | No | Minutes of learning time the learner must spend on this topic before Next opens. Not allowed together with `minimum_learning_estimated`. Remove the key to remove the rule. See "Minimum learning time" below |
| `minimum_learning_estimated` | `bool` | No (default `false`) | Use the topic's learning-time estimate (text and audio) as the minimum instead of typing minutes. Not allowed together with `minimum_learning_minutes`. See "Minimum learning time" below |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files** |
| `tags` | `list[str]` | No | Optional tag list |
| `meta` | `dict` | No | Arbitrary metadata for downstream use |

### Due dates

A topic can carry a due date, set with **one** of `due_date` or `due_days_after_registration`,
plus an optional `due_time`. Write these in the topic's own `content.md` frontmatter; a
`children:` entry can replace them for one placement (see `course-files.md`, "Due dates per
placement"). `due_time` must be quoted: YAML reads an unquoted `17:00` as a number and it is
rejected. With no `due_time` the item is due at the end of the day. Remove the fields and
re-run `content_save` to remove the due date.

```yaml
---
content_type: TOPIC
title: Key ideas
due_days_after_registration: 14
due_time: "17:00"
---
```

Due dates apply to TOPIC and FORM files only, not to ACTIVITY, ARTICLE or `course.md`. A topic in a reference part (one
listed under `reference:` in `course.md`) must carry no due key: validation rejects it, because reference material has no
deadline. See `course-files.md`, "Reference parts".

### Presence rule

A topic can require the learner to keep interacting with its page. Set `presence_timeout_seconds` to the number of seconds the learner may go without clicking, typing, scrolling, touching or moving a pointer. A warning dialog opens `presence_warning_seconds` before the end (default 60), and when the timeout lapses the learner is sent to their dashboard (`presence_exit: dashboard`, the default) or signed out (`presence_exit: logout`). Write the keys in the topic's own `content.md` frontmatter; a topic with no keys follows the rule of the part that holds it, if any (see `course-files.md`, "Presence rule on a part").

```yaml
---
content_type: TOPIC
title: Key ideas
presence_timeout_seconds: 150
presence_warning_seconds: 30
presence_exit: logout
---
```

- A topic's own rule replaces its part's rule whole. The keys are never merged, so a topic that sets only `presence_timeout_seconds` gets the default warning (60) and exit (`dashboard`), not the part's.
- `presence_timeout_seconds: 0` turns the part's rule off for this topic. `presence_warning_seconds` and `presence_exit` must be absent beside `0`.
- `presence_warning_seconds` and `presence_exit` need `presence_timeout_seconds`. The warning must be at least 20 seconds and shorter than the timeout, so the shortest timeout is 21 seconds. Because the default warning is 60, any timeout of 60 or less needs an explicit `presence_warning_seconds` (for example `presence_timeout_seconds: 45` with `presence_warning_seconds: 20`).
- Watching a video or reading a PDF is not interaction. A topic with long media under a short rule shows the warning part-way through, so set the timeout longer than the media, or put `presence_timeout_seconds: 0` on that topic.
- Remove the keys and re-run `content_save` to remove the rule.
- Applies to TOPIC, FORM and COURSE_PART files only, not ACTIVITY, ARTICLE or `course.md`. See `demo_content/functionality_demo_presence_rule` for a working example.

### Minimum learning time

A topic can hold the learner on its page until they have spent a minimum of active learning time there. Set `minimum_learning_minutes` to a number of minutes, or set `minimum_learning_estimated: true` to use the topic's learning-time estimate. Until the minimum is met the learner's Next button stays disabled and says how much time is left. Write the key in the topic's own `content.md` frontmatter.

```yaml
---
content_type: TOPIC
title: Key ideas
minimum_learning_minutes: 5
---
```

- Set one of the two keys, not both. Both together fail validation with `minimum_learning_minutes and minimum_learning_estimated are both set; set minimum_learning_minutes or minimum_learning_estimated, not both`. `minimum_learning_minutes` must be a whole number greater than 0.
- The estimate is approximate. `content_save` works it out on every save: the words of the body at 200 words a minute (HTML tags and their attribute text are not counted, markdown syntax is), plus the full length of every audio clip the topic embeds with a `src` that resolves to an audio file with a known duration. Video and other media add nothing. Save audio files before the topic they belong to, or re-save the topic, so the clip is counted.
- Only active time on topic pages counts. Idle time, paused time and time on quizzes do not.
- A part's own minimum (see `course-files.md`, "Minimum learning time on a part") and a quiz's course minimum (see `form-files.md`, "Minimum learning time for a quiz") are separate rules.
- Remove the keys and re-run `content_save` to remove the rule. Applies to TOPIC and COURSE_PART files only. See `demo_content/functionality_demo_minimum_learning_time` for a working example.

### Heading rule (load-bearing)

The `title` and `subtitle` frontmatter values are rendered automatically (title as the page
H1, subtitle beneath it) — **do not repeat either as a heading or prose in the body**.
Writing `title: Foo` and then `# Foo` in the body renders `Foo` twice (an H1 and an H2).

Body headings use the `mdx_headdown` rendering shift: every body heading moves down one level at render time:
- Body `#` (H1) → rendered H2
- Body `##` (H2) → rendered H3
- Body `###` (H3) → rendered H4

This nests body content beneath the page title. Use `#` for top-level body sections, `##` for sub-sections, and so on. Never skip heading levels (no `#` straight to `###`).

### Minimal example (new file — no uuid)

```yaml
---
content_type: TOPIC
title: Introduction to Variables
description: Learn what variables are and how to use them.
---

Variables are named containers for values. In Python, you create one by assignment:

# What is a variable?

A variable stores a value that can change.

## Integers and strings

The two most common types...
```

### Full example (after content_save has run)

```yaml
---
content_type: TOPIC
title: Welcome
subtitle: What this course covers
description: An overview of what you will learn.
uuid: 8bc127c1-edf1-4997-b7fc-35fdf8604f30
---

Welcome to the course. Here is what we will cover.

# Module overview

This module covers the fundamentals.

## Getting started

Start with the basics...
```

---

## ACTIVITY

Same on-disk shape as a TOPIC (a numbered directory with a `content.md`; a flat numbered `.md`
file is also accepted), plus one optional field.

### Additional field

| Field | Type | Required | Notes |
|---|---|---|---|
| `level` | `int` | No | Difficulty level; 1 = easiest |

### Example

```yaml
---
content_type: ACTIVITY
title: Practice Exercise — Variables
level: 1
---

Complete the following tasks...
```

Widget syntax for topic/activity bodies: see the `fls-content:widget-reference` skill.
