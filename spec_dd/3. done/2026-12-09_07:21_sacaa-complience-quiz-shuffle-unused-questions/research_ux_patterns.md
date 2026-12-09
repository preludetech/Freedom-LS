# Research: UX patterns for least-seen-first question selection

Confidence: low to medium. One web search only. It found Moodle developer docs and nothing on usage-ranked selection. The rest comes from general knowledge of LMS products and is not verified. Treat it as a prompt for the spec, not as evidence.

## What the search found

- Moodle's random question type picks from a category. It excludes questions already in the quiz so none repeats within one paper. The older docs describe a shuffle, not a usage-ranked pick. Nothing found in the search shows a built-in "least used" mode.
  - https://docs.moodle.org/dev/Random_question_type
  - https://docs.moodle.org/35/en/Development:Random_question_type
- From general knowledge, not checked here: Moodle, Canvas (question groups), Blackboard (random blocks) and Google Forms-style tools draw pools at random. They do not track which questions each learner has seen. Least-seen-first is rare, so there is no strong standard to copy.

## Pattern assessment

Standard, or the sensible default for this change:

- **Invisible to learners.** The change needs no new learner-facing screen or message. Learners already see a paper of N questions. They need no notice about how it was picked. Telling them a repeat is possible is not needed.
- **Same paper shape as before.** Question count, order and marking stay as they are. The selection is the only difference.
- **Fixed once the paper is drawn.** A paper keeps its questions for the whole sitting, including a resume. The "seen" count only changes when a new paper is drawn. This is a correctness concern for the spec more than a UX one.
- **Seen means served, not answered.** The idea says "seen". The spec has to decide whether a question counts once it is drawn into a paper, or only once it is shown or answered. Serving at draw time is simpler and matches what an educator can audit.

Optional extras, each outside the stated scope:

- **Educator view of questions served per learner.** Assessment tools commonly let a reviewer open an attempt and see its questions. That already covers "what was this learner asked". A cross-attempt "served N times" column is an extra. Fits the compliance audit use if an auditor asks why a learner got a repeat.
- **Author pool coverage report.** A list showing how often each question has been served across all learners. It helps authors find stale or over-used questions. It is an extra and needs aggregation.
- **Pool-too-small warning.** Warn the author when the pool holds fewer questions than N times the expected attempts. Warn only when the pool is smaller than N, which is a hard fault. A simple check at publish or save time is cheap. A forecast based on attempt limits is an extra. With the extra-attempts feature recently added, attempts are not capped, so a forecast would be unreliable.
- **Learner-facing "new questions" messaging.** Rarely done. Skip unless a stakeholder asks.

## Recommendation for scope

Do the selection change with no new UI. If one visible item is wanted, make it a read-only "times served" figure on the educator's attempt or learner view, because it supports audit and explains repeats. Leave author coverage reports and forecasting warnings as follow-up ideas, recorded but not built.

## Questions for the spec

- Does "seen" mean drawn into a paper, or displayed, or answered?
- Is the seen count per learner per quiz, or across quizzes that share questions?
- What happens to counts when a question is edited, replaced or removed from the pool?
- Do extra attempts and retakes after a fail count the same as normal attempts?
- Within the same seen-count tier, is the pick uniformly random (as the idea says)?

## Sources

- https://docs.moodle.org/dev/Random_question_type
- https://docs.moodle.org/35/en/Development:Random_question_type

status: ok
