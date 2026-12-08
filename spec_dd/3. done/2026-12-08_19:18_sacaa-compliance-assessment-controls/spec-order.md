Archived from the spec roadmap on 2026-12-08, when the last of its specs finished.

## SACAA compliance

Priority: 🔴 High

Learner record retention, question versions and access, and assessment controls, for training organisations audited by SACAA. Parents: `sacaa-complianc-deletion-and-declaration`, `sacaa-compliance-content-versions-and-access`, `sacaa-compliance-assessment-controls`.

### In progress



**Notes**
- Build order: `sacaa-compliance-content-versions-and-access-5-answered-version-review` and `sacaa-compliance-assessment-controls-9-extra-quiz-attempts` run in parallel.
- Collisions share code: both edit the attempt review page; `sacaa-compliance-assessment-controls-9-extra-quiz-attempts` also changes `QuizAttemptSummaryPanel` and `decide_attempt`.
- Decided, content: retired content is served to no one and never deleted. Each `FormQuestion` change makes an immutable version; an attempt pins its versions at start.
- Decided, access: `sacaa-compliance-content-versions-and-access-5-answered-version-review` reuses `can_view_course_questions`, `record_question_view` and the Paper panel gate, and adds only the answered-version display.
- Decided, assessment: every control is off by default and set in content front matter. A moderated mark sits beside the system mark. Attempts count per `CourseProgress`; a course restart starts a new count.
- Assumptions: a question version covers text, type, required, bounds and options.
- Out of scope: regrading, versioning topics or courses, per-cohort overrides, bulk extra-attempt grants.
- References: the `research_*.md` files in `sacaa-compliance-content-versions-and-access` and `sacaa-compliance-assessment-controls`.
