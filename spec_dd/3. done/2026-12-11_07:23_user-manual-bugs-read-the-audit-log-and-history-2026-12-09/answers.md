# Answers: user-manual-bugs-read-the-audit-log-and-history-2026-12-09

Asked by `/sdd:start` before the spec was written.

- Q: On the organisation Audit log, the Target for "Extra quiz attempts given/revoked" and "Quiz mark moderated" names only the quiz or attempt, not the learner. Is that intended? → A: Not intended: the Target must name the learner. (asked up front)
- Q: Should the spec cover every entry whose subject is a learner but whose Target isn't a person (for example "question viewed" on an attempt review, course application transitions and claims), or only the three kinds the idea names? → A: Every such entry, under one rule for the Target column. (asked up front)
- Q: How should the learner's name reach the Target cell? → A: Render it from the entry's existing `subjects`: the Target cell shows the learner as a person chip linked to their page, next to the object label, so entries already written are fixed too. Don't write the name into `target_label`. (asked up front)
- Q: Should the CSV export's Target column also name the learner? → A: Yes, with the same text as the table. (asked up front)
- Q: Main's working tree had unrelated uncommitted changes when the worktree was created. Proceed? → A: Waive the clean-tree check. The worktree branched from the committed HEAD and the files stayed on main untouched. (asked up front)
- Q: How should the Target cell put the learner next to the object? → A: Object first, a muted "for", then the person chip ("Capped quiz, extra attempts for [chip] Ada"). (asked by spec_from_idea)
- Q: On a learner's own History tab, should the Target cell still show "for [that learner]"? → A: Hide it on their own tab. The learner History tab has no Target column, so this already holds. (asked by spec_from_idea)
- Q: What should the Target cell show for a learner who has since been deleted? → A: "for a deleted learner", unlinked. (asked by spec_from_idea)
- Q: When one entry has several learners as subjects, what should the cell and the CSV show? → A: The first chip and "+N more" in the cell; every name in the CSV. (asked by spec_from_idea)
- Q: Course application entries don't record the applicant in subjects. How should the spec handle them? → A: From now on, transitions write the applicant's User into subjects. Old rows and anonymous applicants are not named. (asked by spec_from_idea)
- Q: Should the learner chip always link? → A: Link only when the viewer can open that learner. (asked by spec_from_idea)
- Q: Is sorting Target by the object label alone acceptable? → A: Yes. (asked by spec_from_idea)
- Q: The CSV export streams rows in chunks of 500 and its column sees one row. How should it get names without a query per row? → A: Add a per-chunk export hook to django-panel-framework through the xpkg flow. (asked by spec_from_idea, end of review)
- Q: If an applicant User (who may never have been a learner) is later deleted, what should the Target cell say? → A: "a deleted person" for User keys; Learner keys keep "a deleted learner". (asked by spec_from_idea, end of review)
