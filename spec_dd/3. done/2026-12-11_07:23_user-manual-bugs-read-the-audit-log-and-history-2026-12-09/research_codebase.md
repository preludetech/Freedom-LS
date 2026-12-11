# Research: codebase (what the Target-names-the-learner work touches, reuses, conflicts with)

All paths relative to the worktree root.

## 1. Headline findings

- The fix belongs in the rendering layer. `AuditLogEntry.subjects` already holds the learner for every entry the idea names, so no migration or writer change is needed for those.
- **The premise is wrong for course applications.** `application.approved` / `application.rejected` store subjects `[application, course]` only (`freedom_ls/course_applications/transitions.py:78-91`, via `writer.py:78`). The applicant is not in `subjects`, and an applicant is a `User` (nullable `user` FK, or an `AnonymousApplicant`), not necessarily a `Learner`. Nothing in `course_applications` writes a claim audit entry (only `transitions.py` calls `record_entry`; `claims.py:237` is a referral conversion, not an audit entry). So "course application transitions/claims" cannot be fixed from `subjects` alone. Needs a decision: leave out of scope, or add the applicant's `User` to `subjects` going forward (existing rows would stay unfixed).
- The person chip on Target does **not link** today. `audit_person.html` renders `c-panel-avatar-chip` with no href. Linking needs `c-panel-person-link` (`panel_framework/templates/cotton/panel-person-link.html`, `href` attribute) plus a learner URL.
- `target_label` is not the learner's name for these entries, and the learner's stored name is not in the entry. A subject only gives `learner pk`, so the displayed name is the live `user.display_name` (see section 3).

## 2. record_entry call sites: non-person target, learner among subjects

Subjects are always `[subject_key(target), *subjects]` (`freedom_ls/audit_log/writer.py:78`).

| Action | Call site | Target | Learner in subjects |
| --- | --- | --- | --- |
| `extra_attempts.given`, `extra_attempts.revoked` | `freedom_ls/learner_progress/extra_attempts.py:99-106` | `CourseProgress`, label `"{quiz}, extra attempts"` | `[learner]` |
| `mark.moderated` | `freedom_ls/learner_progress/mark_moderation.py:178-185` | `FormProgress` sitting, label `"{quiz}, attempt N"` | `[learner]` |
| `question.viewed`, surface `attempt_review` only | `freedom_ls/educator_interface/panels/learner/quiz_attempt.py:610-620`, through `record_question_view` (`freedom_ls/learner_management/capabilities.py:232-254`) | the sitting | `[learner]` |
| `conversation.viewed` | `freedom_ls/educator_interface/panels/learner/messages.py:229-238` | `Conversation`, label `"Conversation with {educator}"` | `[learner]` |

`conversation.viewed` is not in the idea's list, but it matches the rule. It is registered at `freedom_ls/audit_log/actions.py:349` and is missing from the README action table (`freedom_ls/audit_log/README.md:75-116`).

Entries that do not fit:
- `question.viewed` with surface `cohort_report` (`educator_interface/panels/cohort/report_panels.py:269`) targets the cohort, and `preview` (`panels/course/content_preview.py:692`) targets the course. Neither has a learner in subjects.
- `course.paused`, `course.resumed`, `deadline.extended` (`freedom_ls/deadlines/actions.py:139-144, 265-270, 365-370`) and all `cohort_membership.*`, `registration.*`, `learner.*` go through `record_learner_entry` (`freedom_ls/learner_management/learner_actions.py:74-94`). Their target IS the learner (a person), so the existing chip applies. Their extra subjects are courses and cohorts.
- `user.deleted` (`force_delete.py:307-313`): target is the `User` (person), subjects are the user's learners. Already a person target.
- `staff_member.*` (`role_assignment.py:230-239, 302-309`): target is the `StaffMember` (counted a person by `_PERSON_TARGETS`), subject is its `User`.
- `role.*` (`role_based_permissions/utils.py:273-283`): target is the `User`, subject is the scope object.
- A subject can be a `User` as well as a `Learner` (staff and role entries). A learner-resolution rule must say which subject types count as "a learner". The row is not about a learner when the only user-like subject is a staff member's `User`, and that is already a person target.

No other call site passes a learner as a subject with a non-person target (checked every `subjects=` hit in `freedom_ls/`, non-test). QA commands write their own entries (`qa_create_audit_log_history.py:88-94`, cohort only; `qa_create_profile_picture_id_rows_scenario.py:164-170`, `qa_create_dev_org_baseline.py:226`, cohort subjects) and need no change; the audit-log-history QA scenario has no extra-attempts or moderation entries, so the manual's screenshots 28-30 come from another scenario.

## 3. How subjects are stored and resolved

- Format: `"{app_label}.{model_name}:{pk}"` (`writer.py:34-35`), e.g. `freedom_ls_learner_management.learner:<uuid>`. App label comes from `freedom_ls/learner_management/apps.py:7`. `subjects` is `ArrayField(CharField(300))` with a GIN index (`audit_log/models.py:102, 129`).
- The first element is always the target's own key. Targets are also recorded separately in `target_content_type` / `target_object_id`.
- Resolving a learner: filter `subjects` entries by the learner prefix (`freedom_ls_learner_management.learner:`), take the pk, then `Learner.objects.filter(pk__in=...)` with `user`. No existing helper parses a subject key back (only `subject_key()` builds one; `HistoryPanel` queries `subjects__contains=[key]`, `panels/audit_log/data_table_panels.py:48`).
- Batch resolution without N+1: the pattern exists in `_attach_people` (`educator_interface/panels/audit_log/data_tables.py:60-104`). It groups the page's entries by model, runs one `filter(pk__in=...)` per model and `values_list("pk","user_id")`, then `user_picture_urls` (`educator_interface/avatars.py:43-54`) does one query for pictures. Extending `_attach_people` to collect learner pks from subjects for entries whose target is not a person adds one query (Learner with `select_related("user")`, or `values_list`) plus the existing picture query. Run entries are passed in the same call (`data_tables.py:333-335`), so the per-page cost stays flat. `learner_avatars()` (`avatars.py:21-40`) already maps learner pk to user pk and picture URL in one query, but gives no name; name needs `user.display_name`, so a `select_related("user")` is needed.
- New per-entry attributes would join `target_is_person`, `target_user_pk`, `actor_picture_url`, `target_picture_url`, which are declared as set-by-screen annotations on the model (`audit_log/models.py:110-116`), never stored. The CSV export does not call `_attach_people` (see 5).
- Name source: the entry stores no learner label for these subjects (`target_label` is the quiz or attempt). Display-time resolution gives the **live** `display_name` (a rename shows the new name, unlike stored labels elsewhere, which the user docs call "under the name it had then", `docs/user_manual/reference/about-audit-log-entries.md:36`). A learner whose row is deleted cannot be named at all: no stored fallback exists (contrast the deleted-person chip, which keeps `target_label`). Spec should decide the fallback (omit the chip, or show "Deleted learner"). `details` for `extra_attempts`/`mark.moderated` carries no learner name either (`extra_attempts.py:107-120`, `mark_moderation.py:186-198`).
- Learner pk is a UUID; `user_pk` for the avatar colour slot is the user's int pk, resolved through `Learner.user_id` (`data_tables.py:85`).
- Several learner subjects on one entry: current writers pass at most one learner for non-person targets, but `user.deleted` passes many (target is person, so not affected). The rule should still define behaviour (list all, probably capped) for project-defined actions (`AUDIT_LOG_EXTRA_ACTIONS`, `README.md:159-173`) and any future entry.
- Entries where the target is a person AND the learner is also a subject: do not double-show. The rule is "target is not a person".

## 4. Actor can be the learner

- `extra_attempts`: refused when `actor.pk == learner.user_id` (`extra_attempts.py:76-77`).
- `mark.moderated`: refused when `sitting.user_id == moderator.pk` (`mark_moderation.py:116-117`).
- `question.viewed` (`attempt_review`) and `conversation.viewed`: no equivalent guard found in the writers. An educator who is also a learner might open their own attempt, giving Who = Target learner. Not verified whether the panel blocks this; the rendering does no harm (same person chip twice) but the spec could note it. Entries by `actor=None` (system) never involve the learner as actor.
- Self-service writes (`self_register` -> `learner.reactivated`/`registration.reactivated`, actor None, `learner_actions.py:379-384`) have a person target, so out of scope.

## 5. Where the Target column shows

- `TargetedAuditLogEntryTable` (`data_tables.py:233-251`) owns the Target column (`audit_target.html`, `sort_field="target_label"`). Subclasses/users: `OrganisationAuditLogTable` (`data_tables.py:289`, org Audit log via `panels/audit_log/config.py:33`) and `CohortHistoryPanel` (`panels/cohort/data_table_panels.py:106-108`). The learner History tab uses the plain `AuditLogEntryTable` and has no Target column (confirmed by docs, `read-the-audit-log-and-history.md:99, 260-261`). So the learner History needs no change.
- Target cell also appears in: the card (`partials/audit_log_card_targeted.html:7-9`, only when `target_label` is non-empty) and the run-summary row detail's per-entry lines (`partials/audit_row_detail.html:25`, `with object=entry`). One change in `audit_target.html` covers all three; the per-entry lines are fed by the same `_attach_people` call.
- Cohort History: learner-subject entries (extra attempts, moderation) have the learner but not the cohort in subjects, so they do not appear on cohort History at all (`HistoryPanel` filters by the cohort key). Cohort History impact is limited to entries that show there already; learner-subject non-person targets are practically org-Audit-log-only.
- CSV: `ExportColumn("Target", "target_label")` (`data_tables.py:195`) reads the attribute directly; the export queryset is `select_related("actor")` only (`audit_log/config.py:44`, `data_table_panels.py:51-52`) and `_attach_people` is never run for it. Fixing the CSV needs a callable column like `_export_who` (`data_tables.py:111-112`) plus resolution of learner names. The export streams all rows, so per-row lookup would be N+1; the lookup needs batching or a prefetch strategy suited to the framework's streamed export (not investigated in `panel_framework`; check how `ExportColumn` callables and chunking work before choosing). The text must be a plain string (e.g. `"Capped quiz, extra attempts (Ada Lovelace)"`) and CSV formula neutralisation applies (the learners export test, `tests/panels/cohort/test_data_table_panels.py:456`, shows the framework neutralises formula-looking text; check whether `ExportColumn` callables go through it).

## 6. Sort on Target

`sort_field="target_label"` is the stored column (`data_tables.py:248`). Once the cell shows object label plus learner name, sorting still orders by the object label only, so rows with the same quiz sort together, not by learner. Learner names live in `subjects` (array of keys), so a name sort needs an annotation or subquery per page, which conflicts with the cheap column sort. Options: keep sort on `target_label` and say the header sorts by the object; or annotate. The skill states the sort fields (`claude_plugins/fls-dev/skills/educator-interface/SKILL.md:127`), and the user docs say "sort by ... Target" (`read-the-audit-log-and-history.md:119`). Either choice needs those two lines kept true.

## 7. Access rules on linking to a learner

- Learner page: `LearnerConfig.authorise_instance` allows it only when the learner is in `learners_visible_to(user, organisation, include_inactive=True)` (`panels/learner/config.py:63-71`), raising `ScopeDenied` otherwise. A site/organisation-level `view_learner` grant sees all; a cohort-scoped role sees members of its cohorts only (`learner_management/queries.py:1074-1101`).
- The org Audit log needs the organisation-level `freedom_ls_audit_log.view_auditlogentry`; cohort admins are barred from it (`docs/user_manual/educator/read-the-audit-log-and-history.md:55-66`). Roles that can view the log but not learners could exist (the capability and `view_learner` are separate grants), and could then see a link that denies. On cohort History a cohort admin sees learners in their cohorts, but a learner-subject entry could name a learner outside it. Decide: link everyone and accept a denied page (the existing Who chip already shows names without links), or link only when the viewer may open the learner, which needs a visibility check per page of learners (`learners_visible_to(...).filter(pk__in=...)`, one more query).
- Existing link helpers: `{% resolve_url_path_template row 'educator_interface:interface' 'learners/{learner_id}' as learner_url %}` (e.g. `templates/educator_interface/panels/cohort_report_body_region.html:37, 78-80`) with `c-panel-person-link :href=...`. Neither is used in the audit templates yet. A Learner URL can be built from `organisation.slug` and the learner pk; the entry holds `organisation` (nullable for `user.deleted`).
- Invariant tests exist on these templates: `base/tests/invariants/test_profile_picture_fallback.py` (no inline `onerror`) and `test_app_templates_use_app_components.py` run per template, so any new template/partial gets covered automatically; keep to cotton components.

## 8. Existing tests that pin current Target text

Mostly unaffected, because `AuditLogEntryFactory` defaults `subjects` to `[subject_key(entry.target)]` (`audit_log/factories.py:30`), so factory entries never carry a learner subject for a non-person target.
- `educator_interface/tests/panels/audit_log/test_data_tables.py`: `test_the_audit_log_target_column_reads_the_target_label` (line 157, organisation target, expects `"Spring cohort"`), `..._escapes_a_target_label_in_the_table_and_the_card` (220, needs at least two escaped occurrences), `test_a_cohort_target_renders_plain_text_with_no_circle` (491, asserts no `[aria-label]`; a learner chip would add one, but only for a learner subject), `test_a_learner_target_whose_row_was_deleted...` (466), and `_audit_row_cells` which matches rows with `_visible_text(cells[4]).endswith(target_label)` (79-87). That helper breaks for any new test whose Target text ends with a learner name rather than the object label, which suggests the label comes first, then the chip, or the helper changes.
- `test_the_audit_log_renders_three_runs_of_learner_entries_within_a_query_budget` (541) uses `QUERY_BUDGET + 3` (`tests/helpers.py:316`, 60): the extra learner lookup must fit.
- Export tests in `educator_interface/tests/panels/audit_log/test_config.py` read `row[4]` (the What/Target-adjacent column; lines 117-161, 260) and cohort History tests (`tests/panels/cohort/test_data_table_panels.py:700, 742` headers `["Details","When","Who","What","Target"]` and `["When","Who","Target"]`) pin column structure, not learner text.
- Cell pin in the manual: `read-the-audit-log-and-history.md:319-337` (steps 28-30) states Target is the quiz or attempt and screenshots 28-30 show it; they need rewriting and re-capturing.
- No test in `freedom_ls/educator_interface/tests` mentions `extra_attempts`, `mark.moderated` or `question.viewed` in audit-table form, so new tests are needed for those kinds. Tests for the writers are in `learner_progress` and `audit_log/tests` (`test_actions.py`, `test_writer.py`).

## 9. Docs and skills to update

- `docs/user_manual/educator/read-the-audit-log-and-history.md`: line 99 (Target definition), 119 (sort), 319-337 (steps 28-30 and images 28-30). Frontmatter lists `audit_target.html`, `audit_person.html` (lines 32-37).
- `docs/user_manual/reference/about-audit-log-entries.md`: line 36 (Target definition) and per-kind tables (69-138).
- `freedom_ls/audit_log/README.md`: action table needs `conversation.viewed`; add the Target-column rule.
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md:125-130`: the only audit-log rule there is the sort and filter fields; add the Target rule there.
- Product docs (`docs/product`) were not searched for Target text beyond the grep over `docs/**/*.md`, which found only the two user manual files above.

## 10. Reuse / conflicts summary

Reuse: `_attach_people` batching pattern, `user_picture_urls`, `audit_person.html` and `c-panel-person-link`, `subject_key`, `learners_visible_to`, `_export_who` as a template for a callable export column.
Conflicts: `ExportColumn("Target", "target_label")` reads a column; export rows get no `_attach_people`; `target_label` sort; `_audit_row_cells` helper; the CSV and cell must stay textually in sync ("same text as the table").
Open questions for the spec: application entries (no applicant in subjects); deleted-learner fallback; live versus entry-time name; link only if viewer can open the learner; cap on several learners; name order in the cell (object label then chip, per the answers file).

status: ok
