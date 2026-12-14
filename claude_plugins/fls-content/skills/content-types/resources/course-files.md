# COURSE, COURSE_PART, and COURSE_CATEGORIES Files

---

## COURSE (`course.md`)

One `course.md` file per course root directory. Its presence identifies the directory as a COURSE.

A course can contain COURSE_PARTs (sections that group topics and forms), but they are not required: a course can hold topics and forms directly.

### Frontmatter fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `content_type` | `COURSE` | Yes | Must be exactly `COURSE` |
| `title` | `str` | Yes | Course display title |
| `slug` | `str` | No | The course URL. Letters, digits, hyphens and underscores. Omit on new files: `content_save` derives it from the title and writes it back, and it then stays put when the title changes. Another course on the site cannot hold the same slug |
| `subtitle` | `str` | No | Optional subtitle |
| `description` | `str` | No | Optional course description |
| `categories` | `list[str]` | No | Slugs of the categories (declared in `course_categories.yaml`) this course belongs to. Defaults to `[]`. See [Course categories](#course-categories) below. |
| `dashboard_category` | `str` | Conditional | The one category slug the learner dashboard files this course under. **Required when `categories` has two or more entries**, and must be one of them. With exactly one entry, that entry is used automatically. |
| `organisations` | `list[str]` | No | Slugs of the organisations the course belongs to, resolved per site; an unknown slug fails the load. Defaults to `[]`. |
| `audience` | `organisation_learners` or `public` | No | Who may see a course that has organisations: only learners of those organisations, or everyone. Defaults to `organisation_learners`. |
| `shared_with` | `list[str]` | No | Slugs of other organisations whose educators the course is shared with, resolved per site. Needs `organisations`, and must not repeat a slug or name an owning organisation. Defaults to `[]`. |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files** |
| `icon` | `str` | No | Semantic icon name (e.g. `"notes"`) or literal glyph |
| `icon_fallback` | `str` | No | `"<iconset>:<glyph>"` (e.g. `"phosphor:drone"`); only valid when `icon` is also set |
| `learning_outcomes` | `list[str]` | No | "What you'll learn" bullet list |
| `difficulty` | `beginner`, `intermediate`, `advanced`, or `all_levels` | No | Difficulty level |
| `visibility` | `published`, `coming_soon`, or `hidden` | No | Course visibility lifecycle state. Defaults to `published` when omitted. |
| `table_of_contents_in_development` | `bool` | No | Hide the course's table-of-contents surfaces (Lessons stat card, the lesson-count line in "This course includes", and the "Course content" section) while the course is still being built. Defaults to `false`. Independent of `visibility`. See [Table of contents in development](#table-of-contents-in-development) below. |
| `estimated_duration` | `str` | No | Duration string e.g. `"1:30:00"` (HH:MM:SS) |
| `time_limit_days` | `int` (>= 1) | No | Days after the learner registers by which the whole course is due; the last day counts in full. Deleting the key removes the limit on the next load. A course takes no `due_date` or `due_time`; due dates for individual topics and forms go in those files (see `topic-files.md`, "Due dates"). |
| `children` | `list` | No | Explicit ordered list of child paths; if omitted, auto-discovered alphabetically |
| `reference` | `list` | No | Parts offered as reference material beside the learning path, each `- path: <part.yaml>`. See [Reference parts](#reference-parts) below. |
| `content` | `str` | No | Optional markdown intro body |
| `access_config` | `dict` | No | How learners get access to the course. See [Course access configuration](#course-access-configuration) below. Absent → `free`. |
| `price` | `dict` | No | What the course costs. Display only — no payment is processed. See [Course pricing](#course-pricing) below. Omit for no price. |
| `tags` | `list[str]` | No | Optional tag list |
| `meta` | `dict` | No | Arbitrary metadata |

### Minimal example (new course)

```yaml
---
content_type: COURSE
title: Introduction to Python
description: A beginner-friendly guide to Python programming.
---
```

### Full example

```yaml
---
content_type: COURSE
title: Standard Markdown - Demo
subtitle: A standard tour of the content system
description: This will show how all the Standard Markdown goodies show up.
difficulty: beginner
estimated_duration: "1:30:00"
icon: notes
learning_outcomes:
  - Understand how the markdown content system renders
  - Recognise every built-in content widget
  - Author a course with confidence
---

Your competitive advantage is your ability to learn.
```

### Children ordering

When `children:` is omitted, `content_save` auto-discovers children alphabetically. For custom ordering or to exclude files, use an explicit `children:` list:

```yaml
children:
  - path: 01. intro/content.md
  - path: 02. concepts/content.md
  - path: 03. quiz/form.md
```

### Due dates per placement

A `children:` entry that names a TOPIC or FORM can carry the due keys (`due_date`, `due_days_after_registration`,
`due_time`) to give that child a deadline for this placement only, or `no_due_date: true` to remove its deadline
here. `no_due_date` cannot sit beside a due key. An entry with neither keeps the value from the child's own file.

```yaml
children:
  - path: 01. intro/content.md
    due_days_after_registration: 7
  - path: 03. quiz/form.md
    no_due_date: true
```

A course that places a part can set dates for the part's topics and forms with a nested `children:` list on that
entry. Nested paths are relative to the directory holding the part's `part.yaml`; each entry needs a due key or
`no_due_date`, and each child is named once.

```yaml
children:
  - path: ../shared/Core Concepts/part.yaml
    children:
      - path: 01. key-ideas/content.md
        due_days_after_registration: 3
      - path: 03. knowledge-check/form.md
        no_due_date: true
```

Due keys and `no_due_date` fail on an ACTIVITY, ARTICLE or part entry. A nested `children:` list fails on a topic,
form or activity entry and in `part.yaml`'s own entries. The old `overrides:` key on a `children:` entry is removed
and fails validation.

### Reference parts

`reference:` lists parts that sit beside the course's learning path: material a learner looks things up in, not steps to
work through. Each entry names a part's `part.yaml`, relative to `course.md`, and nothing else. The part can sit anywhere
in the repo, including a directory shared with other courses, but not in a path the repo's `ignore:` list names, and not
under a folder whose name starts with `_` or `.`. A part outside the course's directory is saved only when one directory
given to `content_save` holds both the course and the part, such as the repo root. Passing the shared directory as a
separate source path does not work: `content_save` refuses the entry before writing anything.

```yaml
children:
  - path: 01. Flying Basics/part.yaml
reference:
  - path: reference/01. Airspace Rules/part.yaml
  - path: ../shared_reference_material/01. Glossary/part.yaml
```

Rules:

- An entry takes only `path`. A due key, `no_due_date` or `children:` on it fails validation.
- A reference part must be a COURSE_PART and holds topics only. No topic in it may set a due key (see `topic-files.md`,
  "Due dates"), and no `children:` entry in its `part.yaml` may set a due key or `no_due_date`: reference material has no deadline.
- Name each part once, and never list a part under both `children:` and `reference:`.
- Keep a course's own reference parts in a `reference/` directory beside `course.md` if you like: auto-discovery skips a
  directory of that name, so it is never read as a child. A part there still has to be listed under `reference:` to be used.

A bad entry fails validation under the header `Invalid reference list`, naming the field `reference[0]`, `reference[1]`, ...:

```
❌ Invalid reference list in my-course/course.md
Content type: COURSE

  • Field: reference[0]
    Problem: this part is also one of the course's children
    Given value: '01. Flying Basics/part.yaml'

    List the part under children: or under reference:, not both.
```

`reference:` in the file is the whole list. Delete an entry and the next `content_save` stops offering that part as reference
material for the course.

If you move a part from `children:` to `reference:`, `content_save` also removes the course's placement of that part, along with
the deadline records tied to it, and reports it before the success line:

```
Removed part placement: <course.md> no longer places <part.yaml> in its learning path (it is listed under reference:).
  Deleted with it: 0 cohort deadline override(s), 0 learner deadline override(s), 0 deadline extension(s), 0 part child due date(s).
```

Read the counts before you commit to the move: a non-zero count means deadlines set for that placement are gone.

### Course categories

`categories:` lists the slugs of the categories this course belongs to. Every slug must be
declared in the repo's single `course_categories.yaml` (see
[COURSE_CATEGORIES](#course_categories-course_categoriesyaml) below); an undeclared slug fails
validation:

```
Field: categories[0]
Problem: no category is declared with this slug in this content repo
Fix the slug, or add an entry declaring it in course_categories.yaml.
```

`dashboard_category` names the **one** category the learner dashboard files the course under:

- **One entry in `categories`** — `dashboard_category` is optional; that entry is used
  automatically when it is omitted.
- **Two or more entries** — `dashboard_category` is **required**, and must be one of the listed
  `categories`. Omitting it fails with *"this course belongs to two or more categories, so
  dashboard_category must name which one the dashboard uses"*; naming a slug outside
  `categories` fails with *"the dashboard category has to be one the course belongs to"*.
- **No entries** — the course belongs to no category, and the dashboard falls back to its
  built-in sections.

**A single category — no `dashboard_category` needed:**

```yaml
---
content_type: COURSE
title: Functionality Demo - show end with Quiz
categories:
  - assessment
---
```

**Two categories — `dashboard_category` picks one:**

```yaml
---
content_type: COURSE
title: Functionality Demo - show end with Topic
categories:
  - start-here
  - assessment
dashboard_category: start-here
---
```

### The retired `category` field

`category:` (singular) is **not** a course field. Writing it fails validation outright, even
when nothing else about the file is wrong:

```
'category' is no longer a course field. Use 'categories' (a list of category slugs), and
'dashboard_category' when there is more than one.
```

Rename it to `categories:` (a list), adding `dashboard_category:` if there is more than one
entry.

### Table of contents in development

`table_of_contents_in_development: true` hides three TOC surfaces on the course detail page
while the course is being authored: the Lessons stat card, the lesson-count line inside
"This course includes", and the entire "Course content" section. Nothing else changes.

It is independent of `visibility` and composes with all three states. A `published` course
can carry it, which an application-gated course needs: applications are open while the
contents are still being written.

```yaml
---
content_type: COURSE
title: Being Built
table_of_contents_in_development: true
access_config:
  access_type: application_gated
---
```

Remove the flag (or set it back to `false`) once the contents are written.

### Course access configuration

`access_config` controls how a learner gains access to the course. It is an **opaque
configuration block** interpreted by the deployment's active course-access backend
(`COURSE_ACCESS_BACKEND`); the content schema does not interpret its keys.

In practice you set a single `access_type`:

| `access_type` | Meaning |
|---|---|
| `free` | Open to everyone; learners self-enrol with one click. This is the **default** when `access_config` is absent. |
| `application_gated` | The learner must submit an application and be accepted before they can enrol. |

**A free course (the default) — just omit `access_config`:**

```yaml
---
content_type: COURSE
title: Introduction to Python
---
```

**Equivalently, free stated explicitly:**

```yaml
---
content_type: COURSE
title: Introduction to Python
access_config:
  access_type: free
---
```

**An application-gated course:**

```yaml
---
content_type: COURSE
title: Advanced Mentorship Programme
access_config:
  access_type: application_gated
---
```

**A gated course that asks applicants to fill in a form:**

```yaml
---
content_type: COURSE
title: Advanced Mentorship Programme
access_config:
  access_type: application_gated
  application_form: ../mentorship_application/form.md
---
```

`application_form` is the path to the FORM file an applicant fills in before their
application is reviewed, written **relative to this `course.md`**. It is optional: a gated
course without one just takes the application and shows the applicant a status page.

FLS collects the applicant's personal details itself, before the first page of the form (from
a signed-in learner's account, or a details step for a visitor). Do **not** ask for any of
these in an application form; the applicant would give them twice:

- email address
- first name, last name or full name
- agreement to the site's terms and conditions or privacy policy

Ask only for what the course needs beyond that, such as experience, motivation, availability
or supporting documents.

Two rules the host enforces at content-load:

- The path must resolve to a FORM that is loaded in the same run. Point it at a topic, or at
  a form outside the loaded content, and the load fails.
- `application_form` is only valid alongside `access_type: application_gated`. A free course
  naming a form is refused rather than quietly ignored.

The form is named here, **not** listed in the course's `children:`. An application form in a
course's content collection renders and behaves as a survey inside the course (with
`strategy: UNSCORED`, exactly that). The host does not police this authoring mistake.

**Which `access_type` values are valid is deployment-specific.** They come from the active
`COURSE_ACCESS_BACKEND` and are declared, per content repo, in `.fls-content.yaml` under
`access_types` (scaffolded by `/fls-content:init`). The FLS shipped default accepts `free`
and `application_gated`; a free-only deployment accepts only `free`; a custom backend may
define entirely different values.

**Invalid `access_config` is rejected at both ends:**

- `/fls-content:validate-content` flags it offline against the repo's declared
  `access_types`. An unknown key (anything other than `access_type`) or an unrecognised
  `access_type` value fails validation, e.g.:

  ```yaml
  access_config:
    access_type: paid        # ✗ not a valid access type for this deployment
    price: 50                # ✗ unknown key — only `access_type` and
                             #   `application_form` are allowed
  ```

- The FLS host re-validates at content-load through the active backend, so bad config never
  reaches the database.

Set `access_config` deliberately; it is never inferred from course content. When editing an
existing course file, preserve any `access_config` exactly as written; do not invent, change,
or drop it.

### Course pricing

`price` declares what a course costs. It is **display only**: nothing here processes payment;
`access_config` above controls enrolment/access. Omit `price` for a course with no price shown.

Every `price` has a `kind` selecting one of four shapes. Each shape takes only its own
fields: a field another shape uses fails validation with *"Not used by a <kind> price."*,
and omitting a required one fails with *"Required for a <kind> price."*

| `kind` | Required fields | Optional fields | Reads as |
|---|---|---|---|
| `fixed` | `amount` | `currency`, `tax_note` | One amount |
| `range` | `low_amount` | `high_amount`, `currency`, `tax_note` | A span; omit `high_amount` for an open-ended "From X" |
| `discounted` | `amount`, `sale_amount` | `sale_ends_on`, `currency`, `tax_note` | A struck-through original amount plus a sale amount, until an optional end date |
| `on_request` | — | — | No amount published; a visitor is told to ask |

#### Amount fields

`amount`, `sale_amount`, `low_amount` and `high_amount` share these rules:

- **Always write an amount as a quoted string**, e.g. `amount: "1499.00"`. An unquoted number
  (`amount: 1499.00`) is read through YAML's float parser before validation sees it and is
  refused outright: *"write amounts as quoted strings, e.g. \"1499.00\""*.
- Must be greater than zero, and finite.
- At most 3 decimal places, and below 1,000,000,000 — *"Can have at most 3 decimal places."* /
  *"Too large."*
- Cannot carry more decimal places than the resolved `currency` allows, e.g. `1500.50` in `JPY`
  fails with *"Has more decimal places than JPY allows."* (JPY has no minor units at all).
- On a `discounted` price, `sale_amount` must be less than `amount` — *"Must be less than the
  full amount."*
- On a `range` price with both ends set, `low_amount` must be less than `high_amount` —
  *"Must be greater than the low amount."* (reported against `high_amount`)

#### `currency`

An ISO 4217 code (e.g. `ZAR`, `USD`, `JPY`), validated against Babel's currency list — an
unrecognised code fails with *"'XXX' is not a recognised currency code."* `on_request` never
takes a `currency`.

If `currency` is omitted on a kind that needs one, the project's configured `DEFAULT_CURRENCY`
is used at save time. **The offline validator cannot see that setting**, so it skips the
currency-precision check whenever `currency` is omitted from the file. If the project has *no*
`DEFAULT_CURRENCY` either, `content_save` (not validation) fails with *"the price has no
currency and DEFAULT_CURRENCY is not set."* Write `currency` explicitly.

#### `sale_ends_on`

An ISO date (`YYYY-MM-DD`), only valid on `discounted`. Once the date passes, the course shows
`amount` as a plain fixed price — the struck-through `sale_amount` disappears. Omit it for a
sale with no end date.

#### `tax_note`

A short free-text string (max 100 characters), e.g. `"incl. VAT"` or `"excl. tax"`. Shown on the
course page's sign-up panel only — never on cards or list rows.

#### Clearing a price

Omitting `price` leaves any stored price untouched, as with `tags`. To remove a price, write `price: null`.

#### Examples

**A fixed price with a tax note:**

```yaml
---
content_type: COURSE
title: 'Functionality Demo - Price: fixed'
price:
  kind: fixed
  amount: "250.00"
  currency: USD
  tax_note: excl. tax
---
```

**An open-ended range ("From X"):**

```yaml
---
content_type: COURSE
title: 'Functionality Demo - Price: from'
price:
  kind: range
  low_amount: "500.00"
  currency: ZAR
---
```

**A low-high range:**

```yaml
---
content_type: COURSE
title: 'Functionality Demo - Price: range'
price:
  kind: range
  low_amount: "1200.00"
  high_amount: "3000.00"
  currency: ZAR
---
```

**A discounted price with a sale end date:**

```yaml
---
content_type: COURSE
title: 'Functionality Demo - Price: sale with an end date'
price:
  kind: discounted
  amount: "400.00"
  sale_amount: "300.00"
  sale_ends_on: 2099-12-31
  currency: EUR
  tax_note: incl. VAT
---
```

**No published amount:**

```yaml
---
content_type: COURSE
title: 'Functionality Demo - Price: on request'
price:
  kind: on_request
---
```

See `demo_content/functionality_demo_price_*/course.md` for the full set of worked examples,
including a currency with no minor units (`functionality_demo_price_zero_decimal`) and an
already-expired sale (`functionality_demo_price_sale_expired`).

---

## COURSE_PART (`part.yaml`)

One `part.yaml` per course-part subdirectory; its presence identifies the directory as a COURSE_PART. The directory must be numbered (e.g. `01. Getting Started/`).

**`part.yaml` has no closing `---`**: the file ends after the last key (valid single-document YAML).

### Frontmatter fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `content_type` | `COURSE_PART` | Yes | Must be exactly `COURSE_PART` |
| `title` | `str` | Yes | Part display title |
| `subtitle` | `str` | No | Optional subtitle |
| `description` | `str` | No | Optional description |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new files, and NEVER EDIT existing UUIDs** |
| `children` | `list` | No | Explicit ordered child list; if omitted, auto-discovered |
| `presence_timeout_seconds` | `int` (>= 0) | No | Seconds a learner may go without interacting with a page of this part before they are taken away from it. Every topic and form in the part follows it unless it sets its own rule. `0` is the same as leaving it out. The shortest rule is 21 seconds. See "Presence rule on a part" below |
| `presence_warning_seconds` | `int` (> 0) | No (default `60`) | Seconds before the end of the timeout at which the learner is warned. At least `20`, shorter than the timeout. Needs `presence_timeout_seconds` |
| `presence_exit` | `dashboard` or `logout` | No (default `dashboard`) | Where the learner goes when the rule lapses: their dashboard, or signed out. Needs `presence_timeout_seconds` |
| `minimum_learning_minutes` | `int` (> 0) | No | Minutes of learning time the learner must spend on the topics of this part together. Not allowed together with `minimum_learning_estimated`. See "Minimum learning time on a part" below |
| `minimum_learning_estimated` | `bool` | No (default `false`) | Use the sum of the learning-time estimates of the part's topics as the minimum. Not allowed together with `minimum_learning_minutes`. See "Minimum learning time on a part" below |
| `tags` | `list[str]` | No | Optional tag list |
| `meta` | `dict` | No | Arbitrary metadata |

Note: COURSE_PART has **no `content`** field; a part has no markdown body.

### Presence rule on a part

The three presence keys on `part.yaml` give every topic and form in the part the same rule. The keys and their limits are the same as on a topic (see `topic-files.md`, "Presence rule"): the warning defaults to 60 seconds, the exit to `dashboard`, and the warning is at least 20 seconds and shorter than the timeout, so the shortest timeout is 21 seconds.

A topic or form that sets its own `presence_timeout_seconds` replaces the part's rule whole (keys are never merged). `presence_timeout_seconds: 0` on a topic or form turns the part's rule off for that child. A part takes `0` the same as no key, and `presence_warning_seconds` or `presence_exit` beside `0` fails validation.

```yaml
---
content_type: COURSE_PART
presence_timeout_seconds: 150
title: Enforced part
```

Watching a video or reading a PDF is not interaction, so a topic with long media under a short part rule meets the warning; give that topic `presence_timeout_seconds: 0` or a longer timeout of its own. Remove the keys and re-run `content_save` to remove the rule. See `demo_content/functionality_demo_presence_rule` for an enforced part with a topic that turns it off and a quiz under it. A quiz under the part can set `disturbance` to end a sitting the learner leaves; see `form-files.md`, "Disturbance".

### Minimum learning time on a part

`minimum_learning_minutes` or `minimum_learning_estimated: true` on `part.yaml` sets one total of learning time for the whole part. The time is counted across every topic in the part together. It does not become a minimum on each topic; a topic's own minimum (see `topic-files.md`, "Minimum learning time") is a separate rule.

```yaml
---
content_type: COURSE_PART
minimum_learning_minutes: 30
title: Enforced part
```

- Set one of the two keys, not both (the same error as on a topic). `minimum_learning_minutes` is a whole number greater than 0.
- With `minimum_learning_estimated: true` the minimum is the sum of the learning-time estimates of the topics placed in the part. The estimate is approximate: text at 200 words a minute plus the full length of audio clips, no video (see `topic-files.md`).
- The total is checked on the part's last item. When that is a topic, its Next stays disabled until the total is met. When it is a quiz, the learner cannot start the quiz until it is met.
- Only active time on topics counts. Idle time, paused time and time on quizzes do not.
- Remove the keys and re-run `content_save` to remove the rule. See `demo_content/functionality_demo_minimum_learning_time` for a part with a total and a part that ends in a quiz.

### Example (new part — no uuid)

```yaml
---
content_type: COURSE_PART
title: Getting Started
```

### Example (after content_save --generate-uuids — uuid added)

```yaml
---
content_type: COURSE_PART
title: Getting Started
uuid: 66bb8510-ce90-426e-82fb-f02b7ca92fdc
```

The missing closing `---` is correct.

---

## COURSE_CATEGORIES (`course_categories.yaml`)

Declared **once per content repo**, in a file outside every course directory, normally at the
repo root beside the course directories. It is identified by `content_type:
COURSE_CATEGORIES`, not filename; name it `course_categories.yaml` by convention. A second
declaration anywhere in the repo, or one inside a course or course-part directory, fails
validation:

- *"Multiple COURSE_CATEGORIES declarations found: [...]. A content repo may declare its
  categories only once."*
- *"COURSE_CATEGORIES declaration inside a course directory: [...]. Move it to the repo root."*

### Fields of each entry in `categories:`

| Field | Type | Required | Notes |
|---|---|---|---|
| `slug` | `str` | Yes | Stable identifier a course's `categories`/`dashboard_category` references. Letters, digits, hyphens, and underscores only. |
| `title` | `str` | Yes | Category display title |
| `description` | `str` | No | Inline Markdown: `**bold**`, `*italic*`, `` `code` `` and `[links](url)`. Shown under the category's heading on the learner dashboard. Headings, lists and HTML are not shown. |
| `show_on_dashboard` | `bool` | No | Whether the dashboard gives this category its own section. Defaults to `true`. |
| `uuid` | `str` | No | Written by `content_save --generate-uuids`, then you commit the result — **omit on new entries, never hand-edit an existing one** |

An entry takes those five keys and nothing else (no per-entry `content_type`, `tags`, or
`meta`).

**Display order is the order of the entries in the list.** There is no `order:` field;
`content_save` assigns each category's order from its position.

### Rules

- Every `slug` in the file must be unique, and every `uuid` that is set must be unique.
  A copied entry that keeps its `uuid` loads as one row overwriting the other.
- A `slug` may only contain letters, digits, hyphens, and underscores.
- These slugs are reserved for the dashboard's built-in sections and may not be used:
  `in-progress`, `recommended`, `available`, `coming-soon`, `history`.
- **A category is identified by its `uuid`, not its slug.** To rename one, keep its `uuid` and
  change `slug`/`title` — then update every course that referenced the old slug. Dropping the
  `uuid` creates a second category instead of renaming the first.
- **A slug that collides with a category already in the database is only caught by
  `content_save`, not by `/fls-content:validate-content`** (the offline validator has no
  database). `content_save` refuses the save, names the `uuid` that owns the slug, and asks
  you to adopt that category (copy its `uuid` into your entry) or choose a different slug.

### Example (new file — no uuids)

```yaml
---
content_type: COURSE_CATEGORIES
categories:
  - slug: start-here
    title: Start here
    description: New to the platform? Begin with these.
  - slug: assessment
    title: Assessment
    description: Courses that end in a graded quiz.
  - slug: reference
    title: Reference
    description: Reference material, listed in the catch-all rather than its own section.
    show_on_dashboard: false
---
```

After `content_save --generate-uuids`, each entry gains a `uuid:` key (commit the changed file) —
see `demo_content/course_categories.yaml` for the saved form.

Directory layout reference: see [`file-layout.md`](file-layout.md).
UUID and numbering rules: see the `fls-content:conventions` skill.
