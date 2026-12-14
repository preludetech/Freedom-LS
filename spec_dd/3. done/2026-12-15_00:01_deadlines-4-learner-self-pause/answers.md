# Answers: deadlines-4-learner-self-pause

Asked by `/sdd:start` before the spec was written.

- Q: If the policy sets a maximum pause length and the learner gives no planned resume date, is the planned resume date set to the maximum automatically? → A: Yes. Set the planned resume date to the maximum automatically, so spec 5's sweep ends the pause. (asked up front)
- Q: Does every pause count toward `max_pauses`, including pauses made by staff? → A: Yes, every pause counts, including pauses made by staff. (asked up front)
- Q: Can a learner resume a pause staff made? → A: No. Only staff end a staff pause. (asked up front)
- Q: Does the learner see the reason on a staff-made pause? → A: No. They see "Paused by your educator". (asked up front)

Asked by `/sdd:spec_from_idea` after the review wave.

- Q: Does the staff-pause callout lead with the literal text "Paused by your educator."? → A: Yes, followed by the existing sentences. (asked after the review)
- Q: With `max_pauses` at `0` a learner could pause and resume repeatedly and gain a day each time. What stops it? → A: Refuse self-pause unless `max_pauses` is above 0. (asked after the review)
- Q: Does resuming need a reason from the learner? → A: No. The view passes the fixed text "Resumed by the learner." (asked after the review)
- Q: Can a registered learner who has not started the course pause? → A: Yes. When an educator registers a learner the clock starts immediately, so the learner can pause before starting. If a pause needs a `CourseProgress` record, create it. (asked after the review)
- Q: Is the check's return value named `SelfPauseDecision` / `self_pause_decision()`? → A: Yes. (asked after the review)
- Q: Is "sign-up panel" replaced by "CTA panel"? → A: Yes: "the course detail CTA panel (`signup-panel` in `course_detail.html`)" once and "CTA panel" after. (asked after the review)
- Q: Apply all seven recommended feasibility fixes? → A: Yes. (asked after the review)
- Q: Apply the cut-list cuts? → A: Yes, keeping any unanswered open question in its assumed-default form. (asked after the review)
