# FORM, FORM_PAGE, FORM_QUESTION, and FORM_CONTENT Files

A form lives in a **numbered subdirectory** (e.g. `03. quiz/`) containing:
- Exactly one `form.md` — the FORM
- One or more numbered `.yaml` files — each contains FORM_PAGE + questions/content

---

## FORM (`form.md`)

### Frontmatter fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `content_type` | `FORM` | Yes | Must be exactly `FORM` |
| `title` | `str` | Yes | Display title |
| `strategy` | `QUIZ`, `CATEGORY_VALUE_SUM`, or `UNSCORED` | Yes | Form scoring strategy |
| `quiz_show_incorrect` | `bool` | Conditional | Required when `strategy: QUIZ`; **must be absent** for `CATEGORY_VALUE_SUM` and `UNSCORED` |
| `quiz_pass_percentage` | `int` (0–100) | Conditional | Required when `strategy: QUIZ`; **must be absent** for `CATEGORY_VALUE_SUM` and `UNSCORED` |
| `submit_on_exit` | `bool` | No (default `false`) | If `true`, partial attempt is finalised on navigation away. Deprecated on a QUIZ: use `disturbance`. See "Disturbance" below |
| `shuffle_pages` | `bool` | No (default `false`) | QUIZ only. Each sitting serves the pages in a random order. See "Shuffling a quiz" below |
| `shuffle_questions` | `bool` | No (default `false`) | QUIZ only. Each sitting serves each page's questions in a random order. `group` keeps questions together |
| `shuffle_options` | `bool` | No (default `false`) | QUIZ only. Each sitting serves each question's options in a random order. `locked` pins an option |
| `disturbance` | `none`, `auto_fail` or `auto_mark` | No (default `none`) | QUIZ only. What happens to a sitting the learner leaves without submitting, by signing out or by being away longer than the presence timeout: `auto_fail` ends it as a fail with a score of 0, `auto_mark` scores the saved answers. Needs a presence timeout on the quiz or its part. `auto_fail` needs `quiz_pass_percentage` above 0 |
| `time_limit_minutes` | `int` (> 0) | No (default none) | QUIZ only. Minutes a learner has to finish a sitting, counted from when it starts. When time runs out the sitting is submitted with the answers saved so far. Remove the line to remove the limit. See "Timing a quiz" below |
| `minimum_course_learning_minutes` | `int` (> 0) | No (default none) | QUIZ only. Minutes of learning time the learner must have spent on the whole course before a new sitting may start. Remove the line to remove the minimum. See "Minimum learning time for a quiz" below |
| `max_attempts` | `int` (0–32767) | No (default `0`) | QUIZ only. The most sittings a learner may complete at one placement of the quiz. `0` means no limit |
| `retry_wait_minutes` | `list[int]` (each 1 to 525600) | No (default none) | QUIZ only. Minutes a learner waits after a failed sitting before the next one may start. Entry N applies after the Nth failed sitting, and the last entry repeats for every failure after the list runs out. Leave the key out for no wait |
| `requires_declaration` | `bool` | No (default `false`) | QUIZ only. The learner signs a declaration before every attempt. A form a course names as its `application_form` must not set it |
| `declaration_text` | `str` | No | QUIZ only, and only with `requires_declaration: true`. The declaration the learner signs. Leave it out to use the site's default text |
| `sections` | `list[path]` | No | Paths to the topic markdown files or `part.yaml` files the questions test, relative to `form.md`'s directory. Questions inherit this list unless they set their own `sections:` |
| `subtitle` | `str` | No | Optional subtitle |
| `description` | `str` | No | Optional description |
| `content` | `str` | No | Optional markdown intro body |
| `due_date` | date | No | Fixed due date as a YAML date, e.g. `2026-03-14` (no time). Not allowed together with `due_days_after_registration`. |
| `due_days_after_registration` | `int` (>= 0) | No | Due this many days after the learner registers for the course. Not allowed together with `due_date`. |
| `due_time` | `str` | No | Quoted 24-hour `"HH:MM"`. Needs `due_date` or `due_days_after_registration`. Without it the form is due at the end of that day. |
| `presence_timeout_seconds` | `int` (>= 0) | No | Seconds the learner may go without interacting with the page before they are taken away from it. Overrides the rule of the part holding the form; `0` turns that rule off. The shortest rule is 21 seconds. See the presence paragraph below |
| `presence_warning_seconds` | `int` (> 0) | No (default `60`) | Seconds before the end of the timeout at which the learner is warned. At least `20`, shorter than the timeout. Needs `presence_timeout_seconds` |
| `presence_exit` | `dashboard` or `logout` | No (default `dashboard`) | Where the learner goes when the rule lapses: their dashboard, or signed out. Needs `presence_timeout_seconds` |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files** |

A shuffle knob set to `true` on a `CATEGORY_VALUE_SUM` or `UNSCORED` form fails validation with `<knob> should only be set when strategy is QUIZ`. `time_limit_minutes`, `minimum_course_learning_minutes`, `max_attempts` and `retry_wait_minutes` follow the same rule: any value on a non-QUIZ form fails with the same error. On a QUIZ form, `max_attempts` must be a whole number from 0 to 32767. `retry_wait_minutes` entries must be whole numbers from 1 to 525600 (one year), so `0`, a negative number, a decimal or a longer wait fails validation. `retry_wait_minutes: []` fails with `retry_wait_minutes must not be an empty list; remove the key for no wait`. The knobs go in `form.md` only, never in a page header.

`requires_declaration` and `declaration_text` follow the same QUIZ-only rule, with the same error. `declaration_text` without `requires_declaration: true` fails with `declaration_text should only be set when requires_declaration is true`. A form that a course's `access_config` names as its `application_form` cannot set `requires_declaration: true`: the validator reports `application_form <path> names a form (<file>) with requires_declaration: true` on the course. Name a form without it, or remove it from that form.

Due-date fields follow the same rules as on a topic (see `topic-files.md`, "Due dates"). Write them in
`form.md`; a `children:` entry can replace them for one placement (see `course-files.md`, "Due dates per
placement").

The presence keys (`presence_timeout_seconds`, `presence_warning_seconds`, `presence_exit`) work on a form of any strategy and follow the rules in `topic-files.md`, "Presence rule": the warning defaults to 60 seconds and the exit to `dashboard`, the warning is at least 20 seconds and shorter than the timeout (so the shortest timeout is 21 seconds), and `presence_timeout_seconds: 0` turns off the rule of the part that holds the form. A form with no keys follows its part's rule. Write them in `form.md` only. Any answers not yet saved on a page are discarded when the rule lapses, so give a quiz a timeout long enough to finish a page. Watching a video or PDF is not interaction. Remove the keys and re-run `content_save` to remove the rule.

**Disturbance.** `disturbance` (QUIZ only) ends a sitting the learner leaves without submitting, by signing out or by being away longer than the presence timeout. `auto_fail` fails it with a score of 0 and needs `quiz_pass_percentage` above 0 (otherwise `disturbance is auto_fail, so set quiz_pass_percentage above 0`). `auto_mark` scores the answers saved so far. `none`, the default, leaves the sitting open. Every placement of the quiz needs a presence timeout, on the quiz or on the part holding it; without one the validator reports `disturbance is <value> but no presence timeout applies at <path>; set presence_timeout_seconds on the form or its part`. Give a timeout long enough for a learner to reconnect after a dropped connection. `submit_on_exit: true` on a quiz under a presence timeout acts as `auto_mark`, so the sitting also ends on sign-out and when the learner stays away. Setting `disturbance: none` beside it does not turn that off; it draws the warning `submit_on_exit is deprecated on quizzes and still ends the sitting as auto_mark; remove it, or set disturbance to auto_fail or auto_mark`. To leave the sitting open, remove `submit_on_exit`. `demo_content/functionality_demo_presence_rule/02. Enforced part/04. disturbance-quiz/` is an `auto_fail` example.

### QUIZ example

```yaml
---
content_type: FORM
strategy: QUIZ
title: Module Knowledge Check
quiz_show_incorrect: true
quiz_pass_percentage: 80
max_attempts: 3
retry_wait_minutes: [1, 2]
---
```

### Survey (CATEGORY_VALUE_SUM) example

```yaml
---
content_type: FORM
strategy: CATEGORY_VALUE_SUM
title: Course Feedback Survey
---
```

### Unscored (UNSCORED) example

`UNSCORED` records answers without a score or pass/fail outcome. It is the strategy an
application form uses (see the course access configuration section of `course-files.md`). An
application form never asks for the applicant's email, name or agreement to the site's terms:
FLS collects those itself, and that section lists them.

```yaml
---
content_type: FORM
strategy: UNSCORED
title: Application form
subtitle: Tell us about yourself
---

There are no right answers here. Answer as honestly as you can.
```

---

## FORM_PAGE (first section of a page YAML file)

Page YAML files are named with a numeric prefix: `1. page.yaml`, `2. more-questions.yaml`.
Each one is a page of questions. The results/score page a learner sees after submitting is
generated by FLS, never authored. There is no RESULTS content type; only the ten
documented content types exist.

The **first** `---`-delimited YAML section is the FORM_PAGE.

### Frontmatter fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `content_type` | `FORM_PAGE` | Yes | Must be exactly `FORM_PAGE` |
| `title` | `str` | Yes | Page heading |
| `subtitle` | `str` | No | Optional subtitle |
| `description` | `str` | No | Optional instruction text |
| `when` | mapping | No | Show this page only when an earlier answer matches. See "Conditional pages, questions and content (`when`)" below |
| `draw` | `int` (>= 1) | No | QUIZ only. Serve this many of the page's questions or groups to each sitting, preferring those the learner has been served least. Leave out to serve all. See "Drawing from a pool" below |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files** |

### Example FORM_PAGE section

```yaml
---
content_type: FORM_PAGE
title: Feedback
description: Tell us what you thought of this course.
```

Note: there is no closing `---` at the end of this first section when followed by question sections — the next `---` opens the next section.

---

## FORM_QUESTION (subsequent sections with a `question` key)

**FORM_QUESTION and FORM_CONTENT inherit a smaller base model** — they have **no** `title`, `subtitle`, `description`, `category` (as a display field), or `image` fields.

The parser selects `FORM_QUESTION` when a subsequent section contains a `question` key.

### Fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `question` | `str` | Yes | The question text |
| `type` | `multiple_choice`, `checkboxes`, `short_text`, `long_text`, `number`, `file_upload`, `date`, `time`, `email`, `url`, `phone`, or `dropdown` | Yes | Question type |
| `required` | `bool` | No (default `true`) | Whether the question must be answered |
| `category` | `str` | No | Used by `CATEGORY_VALUE_SUM` scoring strategy |
| `options` | `list` | Conditional | Required for `multiple_choice`, `checkboxes`, and `dropdown` |
| `explanation` | `str` (markdown) | No | Shown to a learner after they answer this question in revision: why the correct answer is correct. Never refer to an option by its letter or position, because options are shuffled. See "Explaining answers in revision" below |
| `min` | `str` | No | Inclusive lower bound for `date`, `time` or `number` — `YYYY-MM-DD`, `HH:MM`, or a plain number |
| `max` | `str` | No | Inclusive upper bound — same formats as `min` |
| `decimal_places` | `int` | No (default `0`) | Decimal places a `number` answer may use. Only valid on `number` |
| `slug` | `str` | No | The name a later `when` uses to refer to this question. Lowercase letters, digits and underscores only (`^[a-z0-9_]+$`), at most 100 characters, unique within the form. Only needed on a question that a `when` points at |
| `when` | mapping | No | Show this question only when an earlier answer matches. See "Conditional pages, questions and content (`when`)" below |
| `sections` | `list[path]` | No | Paths to the topic markdown files or `part.yaml` files this question tests, relative to the page yaml's directory. Overrides the form's `sections:` for this question; `sections: []` means none. See the `sections` section below |
| `group` | `str` | No | QUIZ forms only. Keep-together group: children of one page that share this name stay together, in authored order, when the page's questions shuffle, and count as one unit when the page's `draw` is applied. See "Shuffling a quiz" and "Drawing from a pool" below |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files** |
| `meta` | `dict` | No | Optional metadata |
| `tags` | `list[str]` | No | Optional tags |

Each option in `options`:

| Field | Type | Required | Notes |
|---|---|---|---|
| `text` | `str` | Yes | Display text |
| `value` | `int` or `str` | Yes | Stored value |
| `correct` | `bool` | No | For QUIZ strategy — marks the correct answer |
| `locked` | `bool` | No (default `false`) | Used in shuffled quizzes: keep this option at its authored position while the others shuffle. Only valid when the form sets `shuffle_options: true` |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result |

### Editing a saved question

Each `content_save` that finds a question's question text, type, `required`, `min`, `max`, `decimal_places`, `explanation` or options (text, value, order, `correct`) different from its last saved version records a new version, even for a typo fix. A learner already part-way through an attempt keeps the version they were served, so an edit reaches only attempts started after it, and scores already stored never change. The run prints `Question versions: N new, M revised, K unchanged`, then one line per revised question naming its file, slug and changed fields: check that list matches what you meant to change.

### Multiple-choice question example

```yaml
---
question: "What is a variable?"
type: multiple_choice
options:
  - text: "A named container for a value"
    value: a
    correct: true
  - text: "A fixed constant"
    value: b
  - text: "A function parameter"
    value: c
```

### Short-text question example

```yaml
---
question: "What did you find most useful about this course?"
type: short_text
required: false
category: general
```

### Number question example

`min` and `max` are inclusive. `decimal_places` defaults to `0` — whole numbers only.

```yaml
---
question: "How many years have you been writing software?"
type: number
required: true
min: 0
max: 70
```

### Date question example

Write `min`/`max` as `YYYY-MM-DD`, quoted.

```yaml
---
question: "What is your date of birth?"
type: date
required: true
min: '1900-01-01'
max: '2010-01-01'
```

### Time question example

Write `min`/`max` as `HH:MM`. Quote any bound whose hour starts with a zero-free
digit pair YAML could read as a number: `'17:00'` needs quotes, `09:00` does not.
Quoting both is the safe habit.

```yaml
---
question: "What time of day do you prefer for live sessions?"
type: time
required: true
min: '09:00'
max: '17:00'
```

### Email and URL question examples

Both validate the answer's format when the learner submits it.

```yaml
---
question: "What is your email address?"
type: email
required: true
```

```yaml
---
question: "Share a link to your portfolio, GitHub profile or LinkedIn, if you have one"
type: url
required: false
```

### Phone question example

Renders a country picker, preselected from the learner's browser language, beside a number box. The learner types the
number that follows the country's calling code, and it is checked against the chosen country when they submit. A
number typed with a leading `+` and its country code is read as international whatever the picker says. The answer
is stored in international (E.164) form, e.g. `+27821234567`, and shown that way. Extensions are not accepted.
There are no phone-specific YAML keys.

```yaml
---
question: "What is your phone number?"
type: phone
required: false
```

### Dropdown question example

Takes `options` in the same shape as `multiple_choice`, but renders as a select; use it
when there are too many options for radio buttons.

```yaml
---
question: "Which time zone are you usually in?"
type: dropdown
required: true
options:
  - text: "Pacific (UTC-8)"
    value: pacific
  - text: "Eastern (UTC-5)"
    value: eastern
```

### File-upload question example

```yaml
---
question: "Upload a scan of your ID or a recent certificate"
type: file_upload
required: true
```

---

## FORM_CONTENT (subsequent sections with a `content` key)

The parser selects `FORM_CONTENT` when a subsequent section has a `content` key instead of a `question` key. It embeds explanatory markdown between questions.

### Fields

| Field | Type | Required |
|---|---|---|
| `content` | `str` | Yes |
| `when` | mapping | No |
| `group` | `str` | No |
| `uuid` | `str` | No |

### Example

```yaml
---
content: |
  ## Reading comprehension

  Read the following passage before answering the questions below.

  > "The goal of education is not to fill a bucket but to light a fire."
```

---

## Conditional pages, questions and content (`when`)

`when` shows a page, a question, or a content block only when an earlier answer matches. It works
in `UNSCORED` and `CATEGORY_VALUE_SUM` forms and is not allowed in a `QUIZ` form. A page's `when`
goes in its FORM_PAGE section; a question's or content block's `when` goes in its own section.

```yaml
when:
  question: employer_pays   # the slug of the source question
  equals: 'yes'             # or `includes:` for a checkboxes source (exactly one of the two)
```

Rules (`validate.py` checks all of them across the form's files):

- `question` is the `slug` of a question in the same form. Give that question a `slug:`. A `when`
  naming a slug no question has is an error, and the error lists the slugs the form does declare.
- The source question must be on an **earlier page**, not the same page or a later one. Pages run
  in sorted file-name order, so pad page numbers consistently, as for other numbered files.
- The source must be a `multiple_choice`, `dropdown` or `checkboxes` question.
- Use exactly one of `equals` or `includes`. `equals` is for a `multiple_choice` or `dropdown`
  source; `includes` is for a `checkboxes` source (the value must be among those ticked). Using the
  wrong one for the source type is an error.
- The value must be one of the source question's option `value`s (not its `text`). The error lists
  the valid values.
- Quote the value. Unquoted `yes`, `no`, `on`, `off`, `true` and `false` are read by YAML as
  booleans and are rejected: write `equals: 'yes'`. A number such as `3` is accepted and compared
  as the text `"3"`.
- `slug` must be unique within the form. A duplicate is an error.

Example, from the `functionality_demo_application_form` demo. Page 1 declares the source question:

```yaml
question: Is your employer paying for this course?
type: multiple_choice
required: true
slug: employer_pays
options:
  - text: 'Yes'
    value: 'yes'
  - text: 'No'
    value: 'no'
```

Page 2 (`2. your-employer.yaml`) is shown only when the answer was `yes`:

```yaml
---
content_type: FORM_PAGE
title: Your employer
subtitle: So we can invoice the right people
when:
  question: employer_pays
  equals: 'yes'
---
content: |-
  We invoice employers directly. Tell us who they are and where the invoice
  should go.
---
question: What is your employer's name?
type: short_text
required: true
```

---

## Timing a quiz

`time_limit_minutes` in the `form.md` front matter gives a `QUIZ` form a time limit. It is a whole number of minutes greater than 0. Leave it out for no limit. The clock counts from when the learner starts the sitting and keeps running if they leave. When time runs out the quiz is submitted with the answers the learner has saved.

```yaml
---
content_type: FORM
strategy: QUIZ
title: Timed quiz
quiz_pass_percentage: 50
quiz_show_incorrect: true
time_limit_minutes: 10
---
```

- `0`, a negative number or a non-whole number fails validation. The knob is QUIZ only.
- Deleting `time_limit_minutes` from `form.md` and re-running `content_save` clears the limit on the next load.
- Say the limit in the intro body, because the learner needs to know it before starting. See `demo_content/functionality_demo_quiz_time_limit` for a working example.

---

## Minimum learning time for a quiz

`minimum_course_learning_minutes` in the `form.md` front matter holds a `QUIZ` form back until the learner has spent that many minutes of learning time on the course in total, counting every topic they have worked through. It is a whole number of minutes greater than 0. Leave it out for no minimum. Until it is met the Start button is disabled and says how much time is left. A learner with a sitting already open can resume it.

```yaml
---
content_type: FORM
strategy: QUIZ
title: Knowledge check
quiz_pass_percentage: 50
quiz_show_incorrect: true
minimum_course_learning_minutes: 90
---
```

- A non-QUIZ form with the key fails with `minimum_course_learning_minutes should only be set when strategy is QUIZ`. `0`, a negative number or a non-whole number fails validation.
- The quiz takes explicit minutes only; there is no estimate switch for it.
- Only active time on topics counts. Idle time, paused time and time on quizzes do not.
- A part's minimum (see `course-files.md`, "Minimum learning time on a part") is checked on the quiz too when the quiz is the last item of the part.
- Deleting the key from `form.md` and re-running `content_save` clears the minimum. Say the minimum in the intro body so the learner knows it before starting. See `demo_content/functionality_demo_minimum_learning_time` for a working example.

---

## Shuffling a quiz

Three independent `form.md` knobs shuffle a `QUIZ` form once per sitting. All default to `false`:

- `shuffle_pages: true` serves the pages in a random order.
- `shuffle_questions: true` serves each page's questions and content blocks in a random order. It never moves a question to another page.
- `shuffle_options: true` serves each question's options in a random order.

Two controls keep a shuffled quiz correct.

**`locked` on an option** keeps that option at its authored position while the others shuffle. Use it for "All of the above" and "None of these", which only make sense last:

```yaml
options:
  - text: "Red"
    value: red
  - text: "Blue"
    value: blue
    correct: true
  - text: "All of the above"
    value: all
    locked: true
```

**`group` on a content block or question** keeps a stimulus with its questions. Children of one page that share a `group` name form one block, in authored order, and the block moves as one when the page's questions shuffle:

```yaml
---
content: |-
  Look at the picture, then answer the next two questions.

  <c-picture src="../images/shuffled-quiz-picture.svg" alt="..."></c-picture>
group: sky-picture
---
group: sky-picture
question: What is the yellow shape in the picture?
type: multiple_choice
```

The validator checks:

- `group` is only allowed on `QUIZ` forms.
- `locked: true` needs `shuffle_options: true` on the form. Otherwise the option never moves, and the error says so.
- A `group` name must not be empty or have leading or trailing spaces.
- A `group` stays on one page. The same name on two pages is an error.
- A group's members must be next to each other. Another child between them is an error naming that child.
- A one-member group is valid. So is a group with no content block. Groups are a no-op when `shuffle_questions` is off, but they are still allowed.

Writing a shuffled form:

- **Reword "All of the above" and "None of these", else lock it, else turn `shuffle_options` off.** A lock fixes a position, not a meaning. "Both A and B" and "Both of the first two" still break when options move.
- **No positional references.** Don't write "see question 3", "the diagram above" or "option (b)". Order changes per learner.
- **Group a stimulus with its questions.** Don't rely on a passage sitting above the questions it supports.
- **When `shuffle_pages` is on, put instructions in the form body** (the markdown after the `form.md` front matter), not on the first page. Any page can come first.
- Authored page numbers still show in page URLs, even when the served order differs.
- Shuffling is not proctoring. It makes copying harder and nothing more.

Example: `demo_content/functionality_demo_shuffled_quiz/` has a `QUIZ` with all three knobs on, a locked option, and a `sky-picture` group made of a picture block and its two questions, next to ungrouped questions.

---

## Drawing from a pool

`draw` on a FORM_PAGE serves each sitting a subset of that page's questions: the ones the learner has been served least in earlier sittings, picked at random among equals. A learner who sits the quiz again gets questions they have not had yet, and repeats begin only once every question on the page has been served. It is a QUIZ-only page option and goes in the page's first section, not in `form.md`:

```yaml
---
content_type: FORM_PAGE
title: The planets
draw: 3
---
question: Which planet is closest to the Sun?
type: multiple_choice
```

What counts as one thing to draw: a **unit**. A run of consecutive children that share a `group` is one unit, and every other question or content block is its own unit. `draw: 2` on a page of three groups serves two whole groups. A drawn group keeps its content block with its questions.

The validator checks:

- `draw` is only allowed on `QUIZ` forms.
- `draw` is a whole number of 1 or more. A bare `draw:`, `draw: 0`, `draw: true` and `draw: 2.0` all fail.
- `draw` is no larger than the number of units on the page.
- Every unit must hold the same number of questions, so every sitting is worth the same. Either give every question on the page its own unit, or give every group the same number of questions.
- A content block must be in a `group` with the questions it introduces. A content block with no question to travel with fails on a drawing page.

How it combines with shuffling:

- The draw happens first and keeps the drawn units in authored order. `shuffle_questions: true` then reorders only the drawn units. `shuffle_options` and `shuffle_pages` work as before.
- Each page draws on its own. Put the questions you want drawn from together on one page, and split pages when the unit sizes differ.

Example: `demo_content/functionality_demo_question_pools/` has a `QUIZ` whose "The planets" page draws 3 questions, and whose "Short passages" page draws 2 of its groups (each a passage plus two questions).

---

## Sections a question tests (`sections`)

`sections` names the topics or course parts a question tests. `content_save` stores the link, and
revision uses it: a question joins a learner's revision once they finish a section it tests. It
works on every form `strategy`, so a bank form need not be a `QUIZ`.

```yaml
sections:
  - ../01. key-ideas/content.md   # a topic's markdown file
  - ../part.yaml                  # or a part's part.yaml
```

Each entry is a path to a topic markdown file or a `part.yaml`, relative to the directory of the
file that holds the `sections:` key. See [course-files.md](course-files.md) for path syntax.

- Put `sections:` on the form (`form.md`) to set a default for every question.
- Put it on a question to replace the form's list for that question. A question without the key
  inherits the form's list. `sections: []` means the question tests no section, even when the form
  names some.
- A `sections:` key with no value (for example, every entry commented out) fails validation. Write
  `sections: []` for none, or, on a question, remove the key to inherit the form's list.
- Order carries no meaning, and each section may be named only once per list.
- Every `content_save` rewrites each question's sections to exactly its effective list. Removing a
  path or the key removes the link on the next load.
- A target must sit inside the directory passed to `content_save`, because only files loaded in
  that run are linked. A target outside it, a path with no file, a file that is not a topic or
  `part.yaml` (an image, or a file that does not parse), or a file under a name starting with `_`
  or `.` fails the load with an "Invalid section reference" error. The offline validator reports
  the same errors, except a target outside the validated directory, which it reads from disk. The error names the
  declaring file, the field (`sections[<i>]`) and the problem. Every bad entry is reported at once,
  before anything is written. A moved or renamed target is not followed: fix the path.
- A form that sits in no course (a bank form) needs no placement, but where it sits matters. Put
  it in a **sibling directory of the courses**. Do not put it in a course directory that has no
  `children:` list: `content_save` auto-discovers it and places it in that course. Do not put it
  under a `_` prefix: files and directories starting with `_` are not loaded.

Example, from `functionality_demo_course_parts`. The form defaults to the whole part, and the
question overrides it with one topic:

```yaml
# 03. knowledge-check/form.md
---
content_type: FORM
strategy: QUIZ
title: Knowledge Check
sections:
  - ../part.yaml
---
```

```yaml
# 03. knowledge-check/1. page.yaml (a question section)
question: What is a course part?
type: multiple_choice
sections:
  - ../01. key-ideas/content.md
```

### Explaining answers in revision (`explanation`)

A question that names `sections` (its own or the form's) comes back to a learner in revision, and
`explanation` is the text shown after they answer it.

```yaml
question: Which of these best describes a course part?
type: multiple_choice
explanation: A course part groups related topics and forms under one title. It organises
  a course without adding any content of its own.
options:
  - text: A named group of related topics and forms
    value: v1
    correct: true
  - text: A single page of a topic
    value: v2
```

- Write why the correct answer is correct. Never write "the answer is B" or "the first option":
  options are shuffled, so letters and positions are wrong for the learner.
- It is optional. The validator warns, without failing, on a `multiple_choice`, `dropdown` or
  `checkboxes` question that has a correct option, names sections and has no `explanation`. Write
  the explanation, or set `sections: []` on a question that tests no section.
- A question deleted from its file stops coming up in revision at the next load. Keep a question's
  `uuid` when you move or reword it.

Example: `demo_content/functionality_demo_revision_bank/` is a bank form that sits in no course and
gives every question an `explanation`.

---

## Full page YAML file example

```yaml
---
content_type: FORM_PAGE
title: Module 1 Quiz
description: Answer all questions to complete the module.
---
question: "What does a variable store?"
type: multiple_choice
options:
  - text: "A value that can change"
    value: a
    correct: true
  - text: "A fixed program instruction"
    value: b
---
content: |
  Great job! Now let's test your understanding of data types.
---
question: "Which type holds whole numbers in Python?"
type: multiple_choice
options:
  - text: "int"
    value: int
    correct: true
  - text: "float"
    value: float
  - text: "str"
    value: str
```
