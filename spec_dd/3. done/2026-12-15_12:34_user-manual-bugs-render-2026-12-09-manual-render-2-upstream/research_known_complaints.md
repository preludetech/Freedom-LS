# Research: known complaints

Scope: what users complain about in LMSs and admin UIs for the three bugs (wrapping admin table, missing Retired badge and restart on a retired course, report showing Not started 0/0 on a retired course). Evidence is thin. Two web searches were run (Moodle, Canvas). Nothing was found on horizontal-scroll admin tables, and no Blackboard, TalentLMS, LearnDash or Open edX sources were checked. Each claim below is tied to a URL the searches returned. Items marked "inferred" are my reading, not a user quote.

## Reports misstate completion after content changes (bug 3)

- Moodle MDL-78213: a required activity was deleted, and the course completion report kept showing the student as not completed although the remaining activity was ticked. https://tracker-old.moodle.org/browse/MDL-78213
- Moodle MDL-85099: the Course Completion status is not updated after an activity is deleted. It is unresolved and affects 4.4.4 through 5.1. https://tracker-old.moodle.org/browse/MDL-85099
- Moodle MDL-51447: hidden activities still appear on the completion progress details page when they are completion conditions. https://tracker-old.moodle.org/browse/MDL-51447
- Moodle MDL-71966: unlocking completion options deletes user completion data, and course completion is recalculated later by a scheduled task. https://tracker-old.moodle.org/browse/MDL-71966
- Moodle MDL-67611: a student can drop out of the completion report once their enrolment end date passes. This is the closest match to archived courses. https://tracker-old.moodle.org/browse/MDL-67611
- Articulate community threads on a Moodle completion report that is "randomly incorrect" and on Rise courses losing learner progress. The full text was not read. https://community.articulate.com/discussions/building-better-courses/completion-report-randomly-incorrect-in-moodle and https://community.articulate.com/discussions/discuss/courses-developed-in-rise-losing-learners-progress/1254906

What users want (inferred from the tickets): progress that is recalculated or kept when content changes, and a report that matches the work recorded. A report that treats removed content as "not completed" is the complaint, the same shape as our 0/0 Not started.

## Concluded or archived courses stay actionable, or lock out too hard (bug 2)

- Canvas concluded courses are read-only for students. Institutions handle exceptions by hand, such as a per-user exception or having an administrator unconclude the course. https://canvas.gse.harvard.edu/resource/canvas-course-conclusion-policy
- Canvas policies differ on view access. Harvard keeps read-only access to everything. UMT says students cannot view quiz questions and answers or submit work. https://www.umt.edu/canvas/tip-sheets/files/concluding-a-course.pdf
- Kent State: handling incompletes means extending student access past the term end, and once a course is concluded instructors cannot adjust its dates. https://www.kent.edu/regional-campuses/quick-tip-handling-incompletes-canvas
- Canvas Community: students report they can no longer see or access content after conclusion. https://community.canvaslms.com/t5/Canvas-Question-Forum/Concluded-Courses/m-p/649809
- Canvas Community: the To Do list includes grading from a course concluded last semester. Concluded state leaks into staff views. https://community.canvaslms.com/t5/Question-Forum/To-do-list-includes-grading-from-a-course-concluded-last/td-p/435357

What users want: the state is visible, concluded courses block new actions consistently, and staff can read the old work and make a deliberate, reversible exception. I found no source on restart buttons specifically.

## Horizontal-scroll tables and truncated names (bug 1)

No source found in these searches. General practice (inferred, not cited): wrap long cell content, keep the identifying column and the actions visible, and do not rely on sideways scroll for primary actions.

## Gaps

Not searched: Blackboard, TalentLMS, Docebo (one Docebo community result on reinstating course completions appeared but was not read), LearnDash and Open edX. Not searched: admin-table UX forums. If the spec needs more evidence, search those next.

status: ok
