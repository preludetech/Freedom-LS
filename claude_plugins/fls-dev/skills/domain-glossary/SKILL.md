---
name: domain-glossary
description: "The canonical noun for every FreedomLS concept, where each is defined, and the words already taken that must not be reused. Use whenever you are naming something: writing or reviewing a spec, idea, plan or research note; adding a model, field, function, URL name or template; or writing product docs. Consult it before inventing a word, because FLS almost certainly has one."
---

# FreedomLS Domain Glossary

The vocabulary of this system. If a concept is listed here, use the word listed here, in prose and
in identifiers alike.

If a concept is **not** listed here, find the model that represents it and use its class name and
field names. Those are the vocabulary of last resort and they beat any word you invent. Only when
neither exists is the concept genuinely new; coin a word for it, say at first use that it is new, and
define it once in terms of the nouns below.

**The code is authoritative and this file is an index over it.** When they disagree, the code is
right and this file needs fixing.

## Content — `freedom_ls/content_engine/models/` (a package: `courses.py`, `topics.py`, `articles.py`, `files.py`)

| Term | Defined at | Means |
| --- | --- | --- |
| `Course` | `courses.py` | A course. The top-level content collection. |
| `CoursePart` | `courses.py` | A chapter within a course. Also a collection. People may call it a chapter. |
| `Topic` | `topics.py` | A page of markdown content a learner reads. |
| `Activity` | `topics.py` | Like a `Topic`, plus a difficulty `level`. Not currently used by FLS courses. |
| `Form` | `form_engine/models.py` | A form or quiz, lives in the `form_engine` app. `FormPage`, `FormContent`, `FormQuestion`, `QuestionOption` hang off it. |
| **question detail** (coined) | `content_engine` `view_course_questions` | Quiz question text, option text, which options are correct, wrong-option counts, and a learner's chosen options on a quiz question. Only holders of `view_course_questions` see it in the educator interface, and each view writes a `question.viewed` audit entry. A quiz is a `Form` whose `strategy` is `FormStrategy.QUIZ`. |
| **question bank viewer** (coined) | `base_roles/roles.py` | The organisation role `question_bank_viewer`, holding `view_course_questions` and nothing else. It lets its holder see question detail. |
| **mark moderator** (coined) | `base_roles/roles.py` | The organisation role `mark_moderator`. Holds `moderate_quiz_marks` and `view_course_questions`, and sees every learner and cohort in the organisation. Never "moderator" alone. |
| `ContentCollectionItem` | `courses.py` | **The through model.** One row links a `collection` to a `child`, with an `order` and the placement's due keys (`due_date`, `due_time`, `due_days_after_registration`, `no_due_date`). |
| `CoursePartChildDueDate` | `courses.py` | The due date one **part placement** sets for one child of its part. One row per (`part_collection_item`, `collection_item`). A part's own rows are shared by every course that places the part, so a value that differs per course lives here. |
| **placement** | `ContentCollectionItem` | One child at one position in one collection: the row itself, not a new model. A **part placement** is one whose collection is a `Course` and whose child is a `CoursePart`. |
| **collection** | `ContentCollectionItem.collection` | The `Course` or `CoursePart` a child sits in. A generic FK. |
| **child** | `ContentCollectionItem.child` | The `Topic`, `Form` or `CoursePart` sitting in a collection. A generic FK. |
| `Article` | `articles.py` | A standalone markdown content item (`ContentType.ARTICLE`) that belongs to no course and can be read publicly. Its `ArticleVisibility` is modelled on `CourseVisibility`, with only `published` and `hidden`. |
| **blog** | `freedom_ls/blog` | The public index that lists a site's published articles. |
| **byline** | article page | The line under an article's title that shows its `published_on` date and its `author`, each only when shown. |
| `File` | `files.py` | An uploaded file attached to content. |
| `ContentComment` | `content_comments/models.py` | A comment an educator left on one course, about the course itself or one topic, form or form page in it. A child placed in two courses has separate comments in each. |
| `ContentCommentReply` | `content_comments/models.py` | One reply to a `ContentComment`. It has no anchor of its own and is gated with its comment. |
| `ContentCommentStatusChange` | `content_comments/models.py` | One resolve or reopen of a `ContentComment`, with its note. |
| **comment thread** (coined) | `content_comments/queries.py` `comment_thread` | A `ContentComment` with its replies and status changes. Never bare "thread", which is messaging's. |
| **content maintainer** (coined) | `base_roles/roles.py` | A user with an active `SiteRoleAssignment` for the site role `content_maintainer`. |
| `ContentRepo` | `content_repos.py` | A **content repo**: a git repo registered on a site as a source of its content. The git repo that holds content is also called a content repo. The directory given to `content_save` stays a **source path**. |
| `ContentRepoSave` | `content_repo_saves.py` | A **content repo save**: one request to clone a branch of a content repo and save it. Never a "run", which is taken. Not a `ContentSave`. |
| **owner** (narrowed) | `ContentOwnership` in `content_repos.py` | Of a retirable row, the `ContentRepo` that last saved it in a repo-scoped save. A row with none is **unowned**. Not a course's **owning organisation** (`Course.organisations`). `content_save.py` also says "owner" for the row that holds a slug. |
| **repo-scoped save** (coined) | `content_save --content-repo`, `save_content_to_db(content_repo=...)` | A save made as a `ContentRepo`: it owns every row it writes and retires only that repo's missing rows. Any other save is a **whole-site save**. |

### `ContentCollectionItem` — read this before naming anything nearby

It is the only word FLS has for "this piece of content is in this collection, at this position". A
document describing content structure names *this model* and invents no synonym.

Two accessors sit on top of it and they are **not** the same thing, which is the trap:

- `Course.items` / `CoursePart.items` — the `ContentCollectionItem` **rows** (a `GenericRelation`).
- `Course.children()`, `children_flat()`, `viewable_items()` — the resolved **children**
  (`Topic` / `Form` / `CoursePart` objects), with the `ContentCollectionItem` discarded.

So bare **"item"** is already ambiguous: `Course.items` means rows, `viewable_items()` means
children. Do not add a third sense. To be unambiguous, say **collection item** for the row and
**child** for the resolved object.

## Course access — `freedom_ls/learner_management/models.py`

**"Registration" is the word.** Not "enrolment", not "grant", not "entitlement".

| Term | Defined at | Means |
| --- | --- | --- |
| `Learner` | `models.py` | **A user's association with one organisation.** One row per `(user, organisation)` — `unique_learner_per_organisation`. Fields: `user`, `organisation`, `is_active`, `created_at`. See the note below. |
| `LearnerCourseRegistration` | `models.py` | One learner registered for one course. Fields: `learner`, `course`, `is_active`, `self_registered` (the learner made it, not staff; false on rows older than the field), `registered_at`. Keyed `(site, learner, course)` among non-superseded rows, so a learner can hold several rows for one course, one per run. Also `start_reason`, `superseded_at` and the link to the previous run's registration. It has **no** `organisation` field — that comes from `learner.organisation`. |
| `CohortCourseRegistration` | `models.py` | A cohort registered for a course. Its organisation is reached through `cohort.organisation`. |
| **run** | `LearnerCourseRegistration` + `CourseProgress` | One learner's pass through one course: one registration plus that learner's `CourseProgress` under it. For an individual registration the registration is the run; for a cohort registration the run is the cohort registration as it applies to one learner. Not "attempt" (`CourseFormAttempt`), and never a job execution. |
| **restart registration** | `LearnerCourseRegistration` | A registration whose `start_reason` is `restarted`: minted by a restart, linked to the registration of the run it follows. |
| **superseded** | `LearnerCourseRegistration.superseded_at` | A registration a later restart registration follows. Unrelated to a superseded `CourseApplication` or storage file. |
| **closed for the learner** | `previous_cohort_registration` | A cohort registration's run for one learner, after a restart registration of that learner names it. The cohort registration is unchanged for everyone else. |
| **earlier run** / **current run** | `learner_progress/queries.py` | An earlier run is superseded or closed for the learner; the current run is the one `learner_for_course` resolves for the learner and course. |
| **run number** | derived | A run's position in its chain, oldest first, from 1. Never stored. |
| **application** | `CourseApplication` in `freedom_ls/course_applications/models.py` | A request to take an application-gated course. Its `state` is `draft`, `submitted`, `approved`, `rejected` or `withdrawn`. Approval is what leads to a registration; it is not one. |
| `Cohort` | `models.py` | A group of learners, owned by an organisation. |
| `CohortMembership` | `models.py` | One learner's membership of a cohort, keyed `(learner, cohort)`. **Not** a registration — a membership grants access via the cohort's registrations. Its `clean()` enforces that the learner and the cohort share an organisation. |
| `CohortDeadlineOverride` | `freedom_ls/deadlines/models.py` | A **deadline override** set for every learner registered for a course through one cohort. Keyed `(cohort_registration, collection_item)`; a null `collection_item` overrides the course time limit. Records `set_by` and `replaced_value`. |
| `LearnerDeadlineOverride` | `freedom_ls/deadlines/models.py` | A **deadline override** set for one learner's `CourseProgress`. Beats a `CohortDeadlineOverride` and the content default. A cohort move mints a new `CourseProgress`, so the old record's overrides stay behind. |
| `CoursePause` | `freedom_ls/deadlines/models.py` | One pause of one `CourseProgress`. Fields: `started_at`, `planned_resume_on`, `ended_at`, `reason`, `ended_reason`, `started_by`, `ended_by`. Open while `ended_at` is null; at most one is open per record. While it is open the learner's clock is stopped, and the days it lasted move every unmet deadline forward. |
| `DeadlineExtension` | `freedom_ls/deadlines/models.py` | One addition of `days` to one `CourseProgress`'s deadlines, aimed by `target_kind`. Rows stack by addition. Not a `LearnerDeadlineOverride`, which replaces a value. Records `reason` and `set_by`. |
| `DeadlineReminder` | `freedom_ls/deadlines/models.py` | One thing the sweep has told about one unmet deadline at one due instant. Its `kind` is `approaching`, `due_today` or `missed`: internal names that learner copy never shows. |
| `SiteTimeZoneConfig` | `freedom_ls/site_aware_models/models.py` | One row per site naming the time zone its dates are read in, and whether learners see the zone. No row means the default zone. |
| **registration date** | `CourseProgress.created_at` | The date a relative deadline counts from, read in the site time zone. |
| **content default** | `CoursePartChildDueDate`, `ContentCollectionItem.due_date` / `due_time` / `due_days_after_registration` / `no_due_date`, `Course.time_limit_days` | The deadline the course author set. The lowest layer. For a child of a part, the course's part placement value (`CoursePartChildDueDate`) when it sets one, else the child's own row. A row holds the placement value from its `children:` entry, or the child file's value when the entry sets no due key. A value replaces the one below it whole; keys are never merged. |
| **deadline override** | `CohortDeadlineOverride`, `LearnerDeadlineOverride` | A deadline an admin set over the content default. |
| **time limit end** | `course_deadlines(record).time_limit` | When the course time limit runs out for one learner: registration date plus `time_limit_days`, at the end of that day. |
| **shift** | `CourseDeadlines` in `freedom_ls/deadlines/resolver.py` | The whole days a resolved deadline is moved forward by the pauses and extensions that apply to it. Computed when read, never stored. Learner copy says "moved by N days". |
| **paused days** | `CoursePause` | The length of one pause in whole days, rounded up. An open pause counts up to now. |
| **planned resume** | `CoursePause.planned_resume_on` | A date. The pause ends at 00:00 of that day in the site time zone. |
| **paused** | `CourseProgress` with an open `CoursePause` | The state of a `CourseProgress` with an open pause. Not the sign-in lockout's "paused" in `accounts/lockout.html`. Also the word in the refusal "Your access through <organisation> is paused" (`LearnerDeactivatedError`), which is about a deactivated `Learner`, not a `CoursePause`. |
| **self-pause** | `is_self_pause` in `freedom_ls/deadlines/self_pause.py` | A `CoursePause` whose `started_by` is the user of the record's own learner. Only the learner ends it from the player (`self_resume_course`). Counts toward the policy's Max pauses, like a staff pause. |
| **staff pause** | `CoursePause` | Every `CoursePause` that is not a self-pause, including one with `started_by` null (the system). Staff end it with `resume_course`, or its `planned_resume_on` does. Counts toward Max pauses. |
| `SelfPauseDecision` | `freedom_ls/deadlines/self_pause.py` | What `self_pause_decision(record)` returns: whether the learner may pause now (`may_pause`, with a learner-copy `refusal`) and the pause limits to show (`max_pauses`, `pauses_used`, `pauses_left`, `max_pause_days`, `latest_resume_on`). A learner starts a pause with `self_pause_course`. |
| **unmet deadline** | `CourseDeadlines` | The resolved deadline of a collection item that is incomplete when read, and the time limit while the course is incomplete. |
| **target kind** | `DeadlineExtension.target_kind` | `collection_item`, `time_limit` or `course` (every unmet deadline and the time limit). |
| `reminder_days_before` | `DeadlineConfigFields` in `freedom_ls/deadlines/models.py` | The deadline policy's list of whole days ahead of a deadline's date at which an `approaching` `DeadlineReminder` is raised. An empty list means none. |
| **overdue** | `is_overdue` in `freedom_ls/deadlines/resolver.py` | An incomplete item past its due instant. Deadlines are shown and flagged, never enforced. Learner-facing copy says "Deadline" and "Missed deadline", never "Due" or "Overdue". |
| `RecommendedCourse` | `freedom_ls/course_recommendations/models.py` | A course recommended to a learner. Still keyed on `User`, not `Learner` — it is a recommendation, not an enrolment. |
| `is_registered_for_course` | `learner_management/utils.py` | The access check. Every `COURSE_ACCESS_BACKEND` delegates to it. |
| `ensure_learner` | `learner_management/utils.py` | Get-or-create the `Learner` for a `(user, organisation)` pair. Idempotent, and never changes an existing row's `is_active`: only staff reactivate a deactivated `Learner` (`reactivate_learner`). The only supported way to make one. |
| `CourseAccessDecision`, `CourseAccessBackend`, `CourseAccessType` | `course_access/backends.py` | The pluggable access layer. Note the `*Decision` suffix — it is the house pattern for a resolver's return value. |

### `Learner` — read this before naming anything nearby

`Learner` is **not** a synonym for `User`, and it is not a profile. It is the join row that says *this
person belongs to this organisation*, and it is the thing enrolment hangs off. A person studying
through two client organisations has **two `Learner` rows and one `User`**.

- **Enrolment is per-`Learner`.** `LearnerCourseRegistration` and `CohortMembership` point at `Learner`. An enrolment with no organisation cannot be represented — that is the
  point of the model.
- **Progress is per-`Learner`, keyed on the granting registration.** `CourseProgress` carries a
  `learner` FK plus exactly one of `learner_registration` / `cohort_registration` — the registration
  that minted the record — and `TopicProgress` / `FormProgress` hang off a `CourseProgress` via
  `course_progress`, not off `Learner` or `User` directly. A learner holding both an individual and a
  cohort registration for one course has two `CourseProgress` records; `course_progress_for`
  (`learner_progress/queries.py`) resolves which one a piece of work lands on, the same way
  `learner_for_course` resolves the registration. Nothing filters `CourseProgress`, `TopicProgress` or
  `FormProgress` by hand outside a short, named list of read paths — go through `course_progress_for`.
- **`is_active=False` means the learner is deactivated in this organisation**, never deleted.
  Nothing cascades: a deactivated learner keeps their registrations, memberships and progress. It is
  filtered explicitly at every call site — there is deliberately no manager that hides deactivated
  rows. Only staff reactivate a learner; `ensure_learner` and `self_register` never do.
- **Never construct one directly.** Use `ensure_learner`.
- **`learners_visible_to`** (`learner_management/queries.py`) returns `Learner` rows and replaced
  the deleted `users_visible_to`. Don't reintroduce a user-shaped sibling.

## Staff — `freedom_ls/learner_management/`

| Term | Defined at | Means |
| --- | --- | --- |
| `StaffMember` | `models.py` | A user who helps run an organisation's learners, whether or not they teach. The counterpart of `Learner` and independent of it: one user may hold both in an organisation. `can()` counts an organisation or cohort role only while the user has an active row. A row may exist with no role. |
| `organisation_staff_viewer` | `base_roles/roles.py` | An organisation-level role. Sees the names on the organisation's staff list and changes nothing. Carries `view_organisation_staff`. |
| `organisation_staff_roles_viewer` | `base_roles/roles.py` | An organisation-level role. Sees the staff list with each person's roles and changes nothing. Carries `view_organisation_staff` and `view_organisation_staff_roles`. |
| `staff_member.added` | `audit_log/actions.py` | A user was made a staff member with no role. Giving a role is `role.assigned`. |
| **visible staff** (coined) | `queries.py` `visible_staff` | For one actor and one organisation, the active staff whose names the actor may see: all of them for a holder of `view_organisation_staff`, otherwise those holding a role on a cohort the actor may give `cohort_viewer` on. A set of `User` rows, since staff are users. |
| **pickable staff** (coined) | `queries.py` `pickable_staff` | The users an actor may pick when adding staff: their visible staff, plus the organisation's active learners for someone who holds `add_staffmember`. Not "candidate", which the messaging policy has taken. |
| `target` (of a role) | `queries.py` `role_target` | Where a staff role is held: `"organisation"` for a role in `ORGANISATION_ROLES`, otherwise `"cohort"`. Distinct from the `target` argument of `assign_role`, which is the object the role is given on. |
| **may edit own roles** (coined) | `role_assignment.py` `_may_act_on_self` | Whether an actor may add or deactivate their own role of a type on a target. It holds exactly when they may assign that role on that target, on an organisation or a cohort in it and never on the site. |
| **includes** (coined) | `queries.py` `role_includes` | Role A includes role B when B's permissions, in the site's role config, are some but not all of A's and none outside them. It is about permissions, never role names, and only affects what is shown: holding A gives nobody an assignment of B. |
| **shown cohort role** (coined) | `queries.py` `shown_cohort_role` | The one cohort role a staff member is shown as holding on one cohort: `cohort_admin` when they hold both it and `cohort_viewer`. Not the set of roles they hold there, which may be both. The control that sets it is the **role choice**. |

## Progress — `freedom_ls/learner_progress/models.py`

| Term | Defined at | Means |
| --- | --- | --- |
| `CourseProgress` | `models.py` | A learner's progress through a course. `verbose_name_plural = "course progress records"`, so **"course progress record" is existing FLS language** — use it. |
| `CourseItemProgress` | `models.py` | The abstract base `TopicProgress` extends. |
| `TopicProgress` | `models.py` | "Topic progress records". One row per placement per record. |
| `CourseFormAttempt` | `models.py` | "Course form attempt". The course's side of one sitting: which record it counts toward, and which placement it was sat at. Many per placement, one per attempt. |
| `FormProgress` | `form_engine/models.py` | "Form progress records". The sitting itself: its answers, its score, when it finished. Lives in `form_engine` and knows nothing about courses, so a form can also be sat outside one. |
| `QuestionAnswer` | `form_engine/models.py` | One answer within a `FormProgress`. |
| `FormQuestionVersion` | `form_engine/models.py` | A **question version**: an immutable snapshot of one `FormQuestion`'s wording, settings and options, numbered per question (`number`, unique with `question`). `content_save` records one, with the source commit, whenever any versioned field changes (`save_question_version`). The versioned fields are `question`, `type`, `required`, `min`, `max`, `decimal_places`, `explanation` and the option set. A saved version never changes or goes away. |
| **pinned version** (coined) | `form_engine/models.py` `FormQuestion.pinned_version`, `QuestionAnswer.question_version` | The `FormQuestionVersion` a sitting is held to for one question. A quiz sitting pins the latest version of each question when it is served, in the `versions` of its served paper; each `QuestionAnswer` records the version it was given on in `question_version`. A question with a pinned version is **version-backed**: a read-only view (`FormQuestionVersion.as_question`) with the live ids and the version's values, never saved. `answered_questions` returns the question each answer was given on. |
| **system mark** (coined) | `form_engine/scoring.py`, `FormProgress.scores` | The mark scoring gave: per question, correct or not by `is_quiz_answer_correct`; per sitting, `scores`. Never edited. |
| **moderated mark** (coined) | `FormProgress.moderated_scores` | A mark a mark moderator set on one question of one sitting, recorded as a `MarkModeration`. Per sitting, `moderated_scores`; null until the first one. |
| **effective mark** (coined) | `effective_mark` in `form_engine/scoring.py`, `FormProgress.effective_scores` | The moderated mark when there is one, otherwise the system mark. Every reader of a sitting's result uses it. |
| `MarkModeration` | `form_engine/models.py` | One **mark moderation**: one change to one question's mark in one sitting, with the moderator and a reason. Append-only; the latest row per `form_progress` and `question` is the current one. Service in `learner_progress/mark_moderation.py`. |
| **extra attempts** (coined) | `learner_progress/models.py` `ExtraAttemptEntry` | Sittings allowed at one placement in one `CourseProgress` beyond the quiz's `max_attempts`: the sum of that placement's `ExtraAttemptEntry` rows, given minus revoked. Read as `ExtraAttempts` (`learner_progress/attempts.py`). Not "grant", which is reserved for roles. |
| `ExtraAttemptEntry` | `learner_progress/models.py` | One row, either a give or a revoke (`kind`: `given` or `revoked`), with a count and a reason, at one placement in one `CourseProgress`. Append-only. Service in `learner_progress/extra_attempts.py`. |
| **extra attempts entry** (coined) | `ExtraAttemptEntry` | The prose name for one `ExtraAttemptEntry` row. Always written in full: a bare "entry" means an `AuditLogEntry`. |
| **allowance** (coined) | `learner_progress/attempts.py` `decide_attempt` | `Form.max_attempts` plus the extra attempts, at one placement in one run. Only `attempts.py` computes it. |
| **unused extra attempts** (coined) | `learner_progress/attempts.py` `unused_extra_attempts` | The extra attempts the learner has not yet taken: the smaller of the extra attempts and the attempts left, counting an open sitting as taken. How many staff may still revoke. |
| **attempt standing** | `learner_progress/attempts.py` `AttemptStanding` | What one run holds at one placement now: the decision, the extra attempts and whether a sitting is open. Shown as "Attempts (current standing)" on the attempt review page. |
| **attempt review** (coined) | `educator_interface/panels/learner/quiz_attempt.py` `QuizAttemptConfig` | The educator instance page for one finished quiz sitting that has a course form attempt, at the `quiz-attempts` URL segment. Reached from the attempt number on an attempt row of a learner course page's Quiz results table, as a quick view or the full page. "Attempt" here is the course form attempt and its form progress record; see those rows. |
| **learner course page** (coined) | `educator_interface/panels/learner/learner_course.py` `LearnerCourseConfig` | The educator instance page for one learner on one course: one course progress record, at the `learner-courses` URL segment. Reached from the course name on a learner's Courses tab, as a quick view or the full page. A registration with no course progress record has no such page. |
| `learner_registration` / `cohort_registration` | `CourseProgress.learner_registration` / `CourseProgress.cohort_registration` | Exactly one is set — the registration that minted this record. See `course_progress_for`. |
| `created_at` / `started_at` | `CourseProgress.created_at` / `.started_at` | Split, and not interchangeable: `created_at` is the registration date (`auto_now_add`); `started_at` is the first content access, null until then. |
| **progress percentage** | `CourseProgress.progress_percentage` | Denormalised completion percentage. |
| **resume pointer** | `CourseProgress.last_accessed_item` | Where the learner left off. A concrete `ContentCollectionItem` FK (`on_delete=SET_NULL`), not the child it resolves to — a topic placed twice in a course needs the pointer to name a position, not just the topic. |
| **presence rule** | `PresenceRuleFields` in `content_base/schema.py`, `resolve_presence_rule` in `learner_interface/presence.py` | The front matter rule on a `Topic`, `Form` or `CoursePart`: `presence_timeout_seconds`, `presence_warning_seconds` and the exit. `0` for the timeout under a part turns the part's rule off. |
| **interaction** | `record_interaction` in `learner_interface/presence.py` | A trusted pointer, key, wheel, scroll or touch event on an enforced page, a click into an iframe on it, or a learner interface navigation the server sees. It is what moves the presence rule's clock, which is stamped on the user's `LastInteraction` and also on the open `CourseFormAttempt` (`last_interaction_at`). Not `User.last_active`; see **last active**. |
| `LastInteraction` | `models.py` | One row per user: `last_interaction_at`, and a snapshot of the rule and placement of the page they were on. |
| **auto exit** | `AutoExit` in `models.py` | Sending a learner to the rule's exit because the timeout lapsed. Each one is an append-only `AutoExit` row, written by the page countdown or the server check (`trigger`). Not the quiz exit dialog or `form_submit_and_exit`. |
| **disturbance rule** | `Form.disturbance` (`Disturbance` in `form_engine/enums.py`) | What happens to an open sitting of a quiz when the learner leaves it without submitting: `none`, `auto_fail` or `auto_mark`. Applies only to a `FormStrategy.QUIZ` form. |
| **effective disturbance rule** | `disturbance_rule_for` in `learner_interface/presence.py`, `DisturbanceRule` | The disturbance rule a sitting is held to at its placement: the form's rule, or `auto_mark` when it is `none` and `submit_on_exit` is set, plus the placement's presence timeout. None when the placement has no presence rule. |
| **disturbance** | `DisturbanceKind`, `FormProgress.disturbance_kind` / `disturbed_at` | One of the three ways a sitting under an effective disturbance rule is left: `logout`, `auto_exit` or `away`. |
| **away** | `DisturbanceKind.AWAY` | No interaction on the sitting's placement for longer than its presence timeout, found by the server on a later request or by the sweep. Not an **auto exit**, which the learner's page or request carries out. |
| **enforced page** | `enforced_presence_rule` in `learner_interface/presence.py` | A player page whose placement resolves to a presence rule, while the course is not paused for the learner and the child is not closed. |
| **learning time** (coined) | `TopicProgress.learning_seconds`, `learning_time.py` | Seconds credited to a `TopicProgress` from interaction stamps on that placement. Not `Course.estimated_duration`, which is an author-set display value. |
| **minimum learning time** (coined) | `MinimumLearningTimeFields` in `content_base/schema.py`, `learning_time.py` | The front matter rule that refuses completion or a quiz start until enough learning time is recorded. A topic minimum is met by that placement's learning time, a part minimum by the part total, a quiz minimum by the course total. |
| **learning-time estimate** (coined) | `Topic.estimated_learning_seconds` | Words at 200 per minute plus audio length. What a minimum can be set to instead of explicit minutes. |
| **recording course** (coined) | `is_recording_course` in `learner_progress/learning_time.py` | A course in which any live topic, part or quiz form sets a minimum. Only its topic pages record learning time, and only it shows learning time to educators. |

Say **"course progress record"** rather than a bare "progress record" when more than one of the three
models is in play: all three use the phrase, so an unqualified one reads ambiguously.

Keep **"form progress record"** for the `form_engine` row and **"course form attempt"** for the
`learner_progress` row that places it in a course. They are two halves of one sitting, and a sentence
that says "the attempt" without saying which half is ambiguous wherever the split matters. Course code
resolves attempts through `learner_progress/attempts.py`, never through `FormProgress`'s own
`(user, form)` helpers, which would hand back a sitting from another record.

## Tenancy — `freedom_ls/organisations/`, `freedom_ls/site_aware_models/`

| Term | Defined at | Means |
| --- | --- | --- |
| `Site` | Django `Sites` | The tenant, and the isolation boundary. |
| `Organisation` | `organisations/models.py` | A client **inside** a site. A grouping, **not** an isolation boundary — see the Organisations heading in `docs/product/multi-tenancy-and-isolation.md`. |
| **owning organisation** (coined) | `Course.organisations` | An `Organisation` that owns a course. A course may have several; none means it is not an organisation course. |
| **course share** (coined) | `Course.shared_with` | An owning organisation naming another organisation in `shared_with:`. That organisation's educators then use the course as the owners' do; `available_to_organisation_expression` / `is_course_available_to_organisation` (`learner_management/queries.py`) read it. Not "grant", which is a role assignment. |
| `SiteAwareModel` / `SiteAwareModelBase` / `SiteAwareManager` | `site_aware_models/models.py` | The base model and manager that apply the site filter. |
| **organisation settings** (coined) | `educator_interface/panels/organisation_settings/` | The educator-interface section that edits the request's `Organisation`: its name, logos, bio, organisation-level messaging settings and registration-rules switch (`OrganisationHRSettings.registration_rules_enabled`). The admin page for `Organisation` is view-only. |
| **form answers page** (coined) | `educator_interface/panels/learner/form_answers.py` | The educator page that shows one non-quiz `FormProgress` sitting's answers, reached from the Form answers panel of a learner course page. It is where an educator reads a learner's form answers, so the admin has none. Not the quiz attempt review. |
| `change_organisation_settings` | `base_roles/registry.py` | `freedom_ls_organisations.change_organisation_settings`, the permission that gates organisation settings (`CHANGE_ORGANISATION_SETTINGS` in `learner_management/queries.py`). Not Django's `change_organisation`: granting that through a role would also grant change rights on the organisation in the admin. |

## Between apps: `freedom_ls/site_aware_models/`, `freedom_ls/base/`

What a higher app registers with a lower one, which cannot name it.

| Term | Defined at | Means |
| --- | --- | --- |
| **admin recorder** (coined) | `site_aware_models/audited_admin.py` `AdminRecorder` | The object `audit_log` registers with `site_aware_models`, which turns an admin change or export into `AuditLogEntry` rows. |
| **page link** (coined) | `base/page_links.py` `register_page_link` | A name a lower app uses for a page, such as `course_detail`. The app that owns the page registers its URL name, so the page link is not the URL name. |
| **page part** (coined) | `base/page_parts.py` `register_page_part` | A template a higher app registers for a named place in `base`'s page shell. |

## Account area — `freedom_ls/accounts/`

| Term | Defined at | Means |
| --- | --- | --- |
| **account area** (coined) | `accounts/sidebar.py` | The signed-in user's own settings pages, which share the account shell and its sidebar. Its sections: **Personal details** (name, profile picture, email addresses and password panels); the public profile section, which `public_profiles` adds through `accounts/contributions.py`, under the site's name for the feature, only for those `may_use_section` (`public_profiles/access.py`) admits; and allauth's optional management pages when their apps are installed. The area itself applies to every signed-in user, learner, educator or admin. |
| **Personal details** | `accounts/panels/personal_details/` | The private page in the account area where users edit their own details. Not the public profile, so don't call this page "Profile", though its URL name is `accounts:account_profile`. |

## Public profiles — `freedom_ls/public_profiles/`

| Term | Defined at | Means |
| --- | --- | --- |
| **public profile** (coined) | `models.py` `PublicProfile` | What one `User` publishes about themselves on one site, and the page that shows it. "Profile" is kept for this. It hangs off the `User`, not a `Learner`. **On** (`is_on`) is the owner's switch; **public** (`PublicProfile.objects.public()`) is what anyone may open, which takes more than being on. Words a person reads use the site's name for the feature (`site_config.display_name`), never a hard-coded "Public profile". |
| **handle** (coined) | `models.py` `ProfileHandle` | The name a learner picks for the end of their public profile's address, such as `jane-smith`. Not a slug, which content rows hold. |
| **held handle** (coined) | `ProfileHandle` with `is_current=False` | A handle that is no longer current and stays reserved for the learner who used it. |
| **place** (coined) | `PublicProfile.country`, `region`, `city` | The country, province and city a learner chooses to show. Not `hr_attributes.Location`, and not a **placement**. |
| **province** | `PublicProfile.region`, `City.region` | The part of a country between it and a city, states included. People read "Province"; the identifier is `region`, after GeoNames. |
| **other link** (coined) | `models.py` `ProfileLink` | A link on a public profile with a label and address the learner makes up. The fixed social and website links (`social_links.py`) are not other links. |
| **work experience entry** (coined) | `models.py` `WorkExperience` | One job, internship or volunteer role on a public profile. Always in full: a bare "entry" means an `AuditLogEntry`. |

## Messaging: `freedom_ls/messaging_policy/`, `freedom_ls/learner_management/queries.py`

| Term | Defined at | Means |
| --- | --- | --- |
| `MessagingDecision`, `MessagingRefusal`, `MessagingPolicy` | `comms/messaging_policy.py` | Whether one user may message another. `MessagingDecision` follows the `*Decision` suffix, the house pattern for a policy's return value; read `.allowed`, never its truthiness. |
| `Conversation` | `comms/models.py` | The one direct-message exchange between exactly two users on a site, keyed by `pair_key`. Not a group chat and not a notification. |
| `ConversationParticipant` | `comms/models.py` | One user's membership in a `Conversation`, holding their `last_read_at`. |
| `Message` | `comms/models.py` | One text a participant sent in a `Conversation`. `sender` is null once the sender's account is deleted. Distinct from Django's `messages` framework. |
| `is_messaging_staff`, `visible_cohort_names`, `cohort_condition`, `email_condition` | `comms/messaging_policy.py` `MessagingPolicy` | The policy methods through which messaging asks who is **staff**, which cohorts a viewer may see and whose email a staff sender may search by and see. Ask the policy, so that a project's own policy decides. |
| **staff** (messaging's sense, coined) | `learner_management/queries.py` `can_view_any_learner`, the default policy's `is_messaging_staff` | A superuser, or a user holding an active role granting `VIEW_LEARNER` on the site, an organisation or a cohort. Organisation and cohort roles count only with an active `StaffMember` row. Not the set of **staff members** (`staff_of`), which needs no such permission, and not `User.is_staff`. |
| **visible cohort** (coined) | `learner_management/queries.py` `all_cohorts_visible_to` | Of a viewer: a `Cohort` they may see, active or inactive. It turns on viewing cohorts (`VIEW_COHORT`), not on `VIEW_LEARNER` as **staff** does. |
| **inbox** | `comms/messaging.py` `inbox_for` | A user's list of their `Conversation` rows, newest activity first. |
| **thread** | `comms/messaging_views.py` | The page showing one `Conversation`'s messages with its composer. |
| **educator of a learner** (coined) | `learner_management/queries.py` `educators_of` | An active user holding an active grant, through a role granting `VIEW_LEARNER`, that reaches a `Learner` row: a site grant, an organisation grant on the learner's organisation, or a cohort grant on a cohort the learner belongs to. The inverse of `learners_visible_to` without its superuser branch. |
| **colleague** (coined) | `learner_management/queries.py` `colleagues_of` | An active user, other than the given one, holding an organisation- or cohort-scoped role granting `VIEW_LEARNER` in an organisation where the given user holds one too. A site-scoped role makes nobody a colleague. |
| **peer** (coined) | `learner_management/queries.py` `peers_of` | Another user's active `Learner` row in the same organisation that shares a cohort with the given learner, or a course both hold an active registration for (individually or through a cohort). Course peers stay inside the organisation because most courses are owned by none and are shared across the site, so without the restriction one client's learners would see another's; a course owned by organisations does not lift it. |
| **candidate** (coined) | `messaging_policy/policy.py` | A relationship that could let one user start a conversation with another, before the settings layers decide whether it is open. A candidate that resolves open allows the start; one that resolves closed is refused with `CLOSED_BY_CONFIGURATION`; no candidate at all is `NO_RELATIONSHIP`. Today every cohort the sender shares with another learner is one. |
| **offered educator** (coined) | `messaging_policy/policy.py` `offered_roles_for` | An educator of a learner whose role is on the offered list (`MESSAGING_OFFERED_EDUCATOR_ROLES`), always narrowed to roles granting `VIEW_LEARNER`. Only an offered educator can resolve open as a candidate; an educator through any other role is still a candidate and resolves closed. |
| **oversight** (coined) | `educator_interface/messaging.py` `oversight_conversations_for` | Read-only access, for holders of `freedom_ls_comms.view_conversation`, to a learner's `Conversation` rows whose other participant is in `educators_of(learner)`, except the viewer's own, which they read as a participant. A conversation opens in place, under its row on the Messages tab of the learner page, and is reached from nowhere else. It never marks a thread read and never goes through participant code paths; each open writes one `conversation.viewed` audit entry. |
| **rollup** (coined) | `base/notification_categories.py` `NotificationCategory.rollup`, `comms/notify.py` `raise_notification` | A notification category that keeps one unread `Notification` per user and target. A further event updates that row (`created_at` then means "last changed") instead of adding one; once the row is read, the next event starts a new one. Keyed by `Notification.rollup_key`. |
| **messaging settings** (narrowed) | `messaging_policy/models.py` | The three `MessagingFlags` fields (`learner_to_educator`, `learner_to_cohort_peer`, `learner_to_course_peer`) on one owner's `*MessagingConfig` row, or the single `learner_to_course_peer` on a registration's row, plus `OrganisationMessagingConfig.offered_educator_roles` on an organisation's row. `SiteMessagingConfig.offered_educator_roles` is not included; it stays in the admin. |
| **inherited value** (coined) | `messaging_policy/resolver.py` `ResolvedFlag`; `educator_interface/panels/learner/deadline_actions.py` `default_line` | What applies where nothing of one's own is set: the first value held by the layers above. For messaging, it is what a flag resolves to at an owner whose own value is `MessagingFlag.INHERIT`, with the layer it came from. For deadlines, it is what a learner or cohort with no override gets: a learner the cohort's override if the course came to them through that cohort, otherwise the course's deadline; a cohort the course's deadline. |

## HR attributes — `freedom_ls/hr_attributes/models.py`

| Term | Defined at | Means |
| --- | --- | --- |
| `JobTitle`, `Department`, `Location` | `models.py` | A per-organisation list entry. `is_active=False` retires one from every picker; it is never deleted, because a learner may still hold it. |
| `LearnerHRAttributes` | `models.py` | The one-to-one on `Learner` (`learner.hr_attributes`). Holds one `job_title`, `department` and `location`, plus `organisation_start_date`, `job_title_start_date`, `department_start_date` and `location_start_date`. `organisation_start_date` is the hire date. |
| `OrganisationHRSettings` | `models.py` | The one-to-one on `Organisation` (`organisation.hr_settings`). Holds `registration_rules_enabled`, the switch: off by default, and off when no row exists. |

## Changes — `freedom_ls/audit_log/actions.py`, `freedom_ls/base/webhook_event_types.py`

A change to the system is named once, as a `noun.verb` code. The audit action and the webhook
event type for the same change are **the same string**: `registration.deactivated` is what the
audit log stores and what a receiver gets as `type`. The full table of codes, with the label each
shows in the UI, is `freedom_ls/audit_log/README.md`; `freedom_ls/audit_log/tests/invariants/test_vocabulary.py`
fails a code that steps outside this section.

The noun is a glossary noun in snake_case: `learner`, `cohort`, `cohort_membership`, `registration`
(a `LearnerCourseRegistration`), `cohort_registration`, `role`, `staff_member` (a `StaffMember`),
`user`, `course`, `content_comment` (a `ContentComment`), `content_repo_save` (a `ContentRepoSave`), `bulk_action`, `import`, `conversation`, `api_key` (an `ApiKey`), `deadline` (a deadline extension, or one unmet deadline), `deadline_override` (a `CohortDeadlineOverride` or `LearnerDeadlineOverride`), `audit_log` (the log the `AuditLogEntry` rows make up), `application` (a `CourseApplication`), `question` (question detail of one or more quizzes, read rather than changed), `mark` (a question's mark in one sitting), `extra_attempts` (extra attempts at one placement in one run), `organisation` (an `Organisation`), `messaging_config` (a `*MessagingConfig` row), `record` (a row of any model edited or exported through the Django admin that no more specific code names), `report` (a `GeneratedReport`, the cohort report PDF). The verb comes from this list and nowhere else:

| Verb | Means | Not |
| --- | --- | --- |
| `created` | A standalone object now exists: `cohort.created`. | |
| `added` | An association now exists: a learner in an organisation (`learner.added`), in a cohort (`cohort_membership.added`), or registered for a course (`registration.added`, `cohort_registration.added`), or a user made a staff member with no role (`staff_member.added`). | `registered`, `enrolled`, `granted` |
| `deactivated` / `reactivated` | An `is_active` flag went False / True, on any model that has one. | `unregistered`, `suspended`, `removed`, `revoked` (for an `is_active` flip), `reregistered` |
| `removed` | An association row was deleted: `cohort_membership.removed`, `role.removed` (a role row deleted with its cohort), `learner.removed` (a **force delete** of a `Learner`, labelled "Learner force deleted"). | |
| `deleted` | A standalone object was deleted: `cohort.deleted`, `user.deleted` (a **force delete** of a `User`, labelled "User force deleted"). | |
| `assigned` | A role was given to a user. Its opposite is `role.deactivated`. | `granted` |
| `viewed` | Something was read, not changed: `conversation.viewed`, a conversation opened under oversight; `question.viewed`, question detail shown to a holder of `view_course_questions`. Only for a read worth auditing. | `opened`, `accessed`, `read` |
| `issued` | An API key was created and its key text shown once: `api_key.issued`. | `generated`, `minted` |
| `revoked` | An API key was ended for good: `api_key.revoked`. One-way and never cleared, unlike `deactivated`, which a `reactivated` undoes. Also extra attempts were taken back: `extra_attempts.revoked`; and an extension taken back: `deadline.revoked`, which keeps the `DeadlineExtension` row. | `deactivated`, `cancelled`, `disabled` |
| `given` | Extra attempts were given: `extra_attempts.given`. Its opposite is `revoked`. | `added` (an association), `assigned` (a role), `granted` |
| `paused` / `resumed` | A `CoursePause` opened / ended on a `CourseProgress`: `course.paused`, `course.resumed`. | `suspended`, `unsuspended`, `held` |
| `extended` | Days were added to a learner's deadlines by a `DeadlineExtension`: `deadline.extended`. | `postponed`, `moved` |
| `missed` | A learner's unmet deadline passed its due instant, found by the reminder sweep: `deadline.missed`. Webhook-only. | `overdue`, `expired`, `lapsed` |
| `approved` / `rejected` | A reviewer decided a `CourseApplication`: `application.approved`, `application.rejected`. In code, audit actions and the API the verb is `rejected`; the words a person reads for that state are "Declined" and its "Reason" (the `rejection_message`). | `accepted`, `admitted` / `denied`, and `declined` as a code name |
| `restarted` | A learner's run was closed and a new run started for them by staff: `registration.restarted`. | `reset`, `retaken`, `reregistered` |
| `moderated` | A mark moderator changed one question's mark in a sitting by writing a `MarkModeration`: `mark.moderated`, labelled "Quiz mark moderated". | `graded`, `overridden`, `adjusted`, `regraded` |
| `exported` | A copy of records left the system as a file: `audit_log.exported`. | `downloaded` |
| `changed` | A field or setting of an existing object took a new value: `organisation.changed`, `messaging_config.changed`. Not names, which stay `renamed`. | `updated`, `edited`, `modified` |
| `replied` | A `ContentCommentReply` was written on a `ContentComment`: `content_comment.replied`. | `commented`, `answered` |
| `resolved` | A `ContentComment` was marked resolved with a note: `content_comment.resolved`. | `closed`, `fixed` |
| `reopened` | A resolved `ContentComment` was set open again: `content_comment.reopened`. | |
| `moved`, `renamed`, `resent`, `completed`, `committed`, `signed_up` | As read. `user.signed_up` is an account being created at signup — never `user.registered`, since registration means course access. A verb may carry the thing it acted on when the noun alone would mislead: `learner.setup_email_resent`, `learner.email_changed` (a pending account's address was corrected). | |

The audit log groups codes by the noun's family in the "What" filter. `course.paused`,
`course.resumed`, `deadline.extended`, `deadline.revoked`, `deadline_override.created`, `deadline_override.changed` and `deadline_override.deleted` sit in the **Course progress** group.

The words a person reads follow the same verbs:

- **Buttons and dialogs** use the verb: Deactivate, Reactivate, Remove, Delete, Register, Assign.
- **The state** of a row whose `is_active` is False is **Inactive** — in a badge, a filter, a status
  column. Not "Removed", "Suspended" or "Deactivated".
- **A registration that exists** is "Registered" (`registration.added` reads "Learner registered
  for course"); one switched off has its "Learner course registration deactivated". An audit
  label names the noun first (Learner, Cohort, Staff member), since the "What" filter lists it
  under that group.
- A webhook event that is also an audit action carries the audit action's label. A webhook-only
  event (`user.signed_up`, `course.completed`) follows the same `noun.verb` shape.

## Words that are already taken

Do not give these a second meaning.

| Word | What it already means | Use instead |
| --- | --- | --- |
| **staff member** | What the educator interface calls a user who holds an organisation or cohort role in an organisation: the Staff section at `/<org>/staff`, "Add staff member", "Staff member deactivated". The row is a `StaffMember` (`learner_management/models.py`), the audit noun is `staff_member` (`staff_member.deactivated`), and the Python names say staff too (`StaffDataTable`, `AddStaffMemberAction`, `STAFF_ROLES`, `staff_of`). One word in the GUI and in the code. | staff, staff member. Not member, `OrganisationMember`, `member.*`: those were the old names and are retired. Messaging's bare **staff** is a different set: see Messaging. |
| **grant** | A *role or object permission* — `learner_management/queries.py` ("per-cohort guardian grant", `granted_cohorts`, `assign_object_role`), `context_processors.py`. | For course access: **registration**. (The verb is fine: "the registration that granted access".) |
| **item** | Ambiguous already — `Course.items` are `ContentCollectionItem` rows, `viewable_items()` are children, `content_item` is the resolved `Topic`/`Form`. | **collection item** for the row, **child** for the object. |
| **link** | An `<a href>` in ~280 template and view usages. | Fine as a verb ("links a collection to a child"); not as a noun for a new model or field. A **page link** and an **other link** (`ProfileLink`) are neither: say each in full. |
| **part** | A `CoursePart` (**part placement**, part total). | **page part**, in full, for a template in the page shell. |
| **slot** | `Course.accent_slot`, palette slots, cotton template slots. | Something else. |
| **course item** | Positional content in a course — `view_course_item`. Today it means the resolved `Topic`/`Form`. | Only reuse it deliberately, and say so. |
| **collection** | `ContentCollectionItem.collection` only. | Keep it for that; don't widen it. |
| **is_active** | Several different things across several models: a learner active in the organisation (`Learner`), a registration in force (`LearnerCourseRegistration`, `CohortCourseRegistration`), an active cohort (`Cohort`), a staff member active in the organisation (`StaffMember`), an account that cannot sign in (`User`), a role assignment in force (`SiteRoleAssignment`, `ObjectRoleAssignment`), and a list entry retired from the pickers (`JobTitle`, `Department`, `Location`). | Fine to reuse — it is the house flag name. But a sentence naming two of them must name the model. Setting it to False is **deactivating**; setting it back is **reactivating**; the state is **Inactive** — in UI copy, audit log labels, webhook event types, identifiers and docs alike (see the Changes section above). Not "unregister", "suspend", "remove" or "revoke" for an `is_active` flip ("revoke" is kept for ending an `ApiKey`, `api_key.revoked`, for taking back extra attempts, `extra_attempts.revoked`, and for taking back an extension, `deadline.revoked`): those either name a different action or invent a new one. "Remove" and "delete" are kept for rows that are actually deleted, such as a `CohortMembership`. The one exception is the list entries, which are **retired**; so are content rows, but those carry `retired_at`, not `is_active` (see **retired**). |
| **retired** | Two senses. A `JobTitle`, `Department` or `Location` with `is_active=False`. And a content row whose `retired_at` is set: a `content_save` run did not find it in the source. A retired content row is never served to learners and never deleted; a later run that finds its uuid (or a `File`'s path) un-retires it. Models: `Course`, `CoursePart`, `Topic`, `Activity`, `Article`, `Form`, `FormPage`, `FormContent`, `FormQuestion`, `QuestionOption`, `CourseCategory`, `File`. | **retired** / **live** (`retired_at` null; `not_retired()` on `RetirableQuerySet`, `live_children`). Not "inactive", "deactivated", "removed" or "archived" for a content row. |
| **live** | The opposite of **retired**: a content row whose `retired_at` is null. | Keep it to that sense. |
| **version** | A `FormQuestionVersion` only: a numbered snapshot of one question. A `Course`, `Topic` or `Form` has no versions. | **question version**. For the git commit a version came from: `source_commit`. Not "revision" or "edit" for the snapshot. |
| **registered**, **registration** | Course access: a `LearnerCourseRegistration` or `CohortCourseRegistration`. | For an account being created: **signup** (`SiteSignupPolicy`, `user.signed_up`). |
| **removed** | A row that was actually deleted (`cohort_membership.removed`, `role.removed`). One copy exception: the **Remove from cohort** button on a person's cohort role deactivates the role (`role.deactivated`), and `RemoveFromCohortBulkAction` keeps the label for its real deletion of a `CohortMembership`. | For an `is_active` flip: **deactivated**; for the state: **inactive**. |
| **force delete** | The superuser-only Django admin erasure of a `User` or a `Learner` with its records, a required reason and an audit entry (`user.deleted`, `learner.removed`; `learner_progress/force_delete.py`). The ordinary delete is refused on `UserAdmin`; people are deactivated, not deleted. | Say "force delete" for this and nothing else. Not "purge", "erase" or "hard delete"; a plain "delete" is the ordinary delete of a row such as a `Cohort`. |
| **last active** | `User.last_active`: when the user last made a signed-in request, written by `LastActiveMiddleware` at most every `LAST_ACTIVE_WRITE_SECONDS`. API-key requests do not count. Every "Last active" in the educator interface reads it. | Not `Max(CourseProgress.last_accessed_time)`, which is course activity (`last_accessed_time`); the reports inactivity rule still reads that. |
| **interaction** | The presence rule's clock: a trusted page event on an enforced page, stored in `LastInteraction`, to the second. `User.last_active` is a different, coarser clock that the same signed-in requests also move; the two never read each other. | **last active** for `User.last_active`. Not "activity" (`Activity` is a content model) or "inactivity" (`is_active`, `InactiveForDaysRule`). |
| **learner** | `Learner`, the `(user, organisation)` association row — and also the everyday English word for the person. | In prose either is fine. As an identifier, `learner` means the model; write `learner.user` / `learner__user` when you mean the account. |
| **role**, bare **title** | Reserved, not in use. `role` is a permission role (`assign_object_role`), and a bare `title` is a content title. | `JobTitle` / `job_title` for what a learner does at work. |
| **start date** | `organisation_start_date` is the hire date: when the learner started at the organisation, not at a course. | For a course, `started_at` on `CourseProgress`. |
| **suspend** | Retired. Pausing a learner's course is a `CoursePause`; the verbs are `paused` and `resumed`. | pause, `CoursePause` |
| **callout** | `<c-callout>` (`freedom_ls/base/templates/cotton/callout.html`): a static, toned status box on a page outside the panel framework. In a panel or dialog it is the framework's `<c-panel-callout>` family, toned text with no box, which FLS does not override. | **admonition** for the box in authored course content (`<c-admonition>`); **toast** for the dismissible, fixed-position message, from Django's messages framework or raised in the browser by a `show-toast` window event (a **persistent toast** has no auto-dismiss); **notification** for a `Notification` row. "Alert" is only the ARIA role (`role="alert"`), never a component name. |
| **moderation** (bare) | Message moderation (`user-communication-6-moderation`). | **mark moderation** for a `MarkModeration`; **mark moderator** for the role. Never bare "moderation" or "moderator" for marks. |
| **record** (audit noun) | Narrowed in an audit action code only (`record.changed`): a row of any model edited or exported through the Django admin that no more specific code names. Bare "record" elsewhere keeps its meanings: `CourseProgress`, "form progress record", the `record_*` writer functions. | A specific noun (`cohort`, `learner`, `registration`) whenever one exists. |
| **report** (audit noun) | A `GeneratedReport` (`reports/models.py`), the cohort report PDF: `report.created`, `report.exported`. | Not a table or export of rows; that is `record.exported`. |
| **withdraw** | The applicant closing their own open application (`CourseApplication.State.WITHDRAWN`), the only sense that is a `state`. Elsewhere "withdrawn" means a deactivated registration or learner (`registration_rules/signals.py`, `learner_management/queries.py`), and `qa_reset_course_application` uses it for deletion. | Deactivate for an `is_active` flip, delete for a deleted row. |

## Prose vs. code

`.claude/skills/brand-guidelines/voice.md` §Terminology holds the **copy-scoped** Use/Not table:
learners not students, content not curriculum, extend not customise, builders not administrators,
learning system not LMS, foundation not platform.

**The word is *learner*.** That is settled, in prose and in code alike.

The codebase has caught up. `learner-terminology-rename` moved the three apps to `learner_management`,
`learner_progress` and `learner_interface`, renamed their app labels, and reset their migration history to a single `0001_initial` each. No `student_*` namespace is left to match.

- **Never introduce a `student_*` name** (app, module, class, field, function, template, URL name or
  test). Nothing is left for it to be consistent with.
- **A `student` you find in the tree is one of three things**, none of them a naming convention to
  follow: another product's word in research prose (Open edX's `StudentModule`, SCORM's), a stale
  `__pycache__` directory from before the rename, or a genuine miss — fix the last one.
- **`user` is not the same question.** Where a model's field genuinely is `user`
  (`FormProgress.user`, `Learner.user`, `RecommendedCourse.user`), that is Django's own noun for an
  account, not the old word for a learner. Leave it alone — renaming it to `learner` would be wrong,
  because `Learner` is a different thing.
- **But do check which one a model *should* key on.** Enrolment moved from `User` to `Learner`
  (`unique_user_course_registration` is gone; the constraint is now
  `unique_learner_course_registration`), and `CourseProgress` followed, keying on `learner` rather than
  `user`. `FormProgress` has not moved yet — it still keys on `user` directly, since a form can be sat
  outside a course. A new model keying on `user` should be able to say why.

## Where else to look

- `freedom_ls/*/models.py` — the canonical nouns. Model class names and field names are a document's
  nouns, and the vocabulary of last resort.
- `docs/user_manual/` — the words people see on screen, page by page.
- `freedom_ls/audit_log/README.md` — every audit action code with its label, target and details,
  and which of them are also webhook event types.
- `docs/app_structure.md` — the canonical app names and the authoritative dependency graph.
- `claude_plugins/fls-content/skills/content-types/SKILL.md` — the author-facing `content_type` values.
- `freedom_ls/content_base/schema.py` — `ContentType` as a `StrEnum`.
