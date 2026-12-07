# Answers: sacaa-compliance-assessment-controls-5-test-disturbance

Asked by `/sdd:start` before the spec was written.

- Q: Leave-and-return threshold: how long without interaction before an open attempt counts as disturbed? → A: The presence timeout (`presence_timeout_seconds`, from controls-4) that applies to the form. There is no default presence timeout for any form; it must be set explicitly. (asked up front)
- Q: What happens for a QUIZ that sets a disturbance rule (auto-fail or auto-mark) but has no `presence_timeout_seconds` on it or an enclosing part? → A: The validator rejects it: a disturbance rule requires a presence timeout set on the form or an enclosing part. (asked up front)
- Q: What happens to the existing `submit_on_exit` flag once a disturbance rule exists? → A: Deprecated alias for auto-mark, exit dialog text unchanged. When both are set, the disturbance setting wins, and the validator warns on a form that sets `submit_on_exit` with a disturbance of nothing. (asked up front)
- Q: Where is the disturbance event (event kind and time) recorded? → A: Two fields on `FormProgress` beside `completion_reason`; an attempt has at most one disturbance. (asked up front)
- Q: When the sweep finds an attempt that both ran out of time and was disturbed, which completion reason wins? → A: Whichever event happened first in time sets the reason and `completed_time`. (asked up front)
- Q: On a quiz with a disturbance rule, what does the quiz's own exit dialog ("Leave and save") do? → A: Leaving through the dialog is like any other leave: the learner can come back and resume within the presence timeout; past it the sitting is disturbed. The dialog text warns them. (asked while the research ran)
- Q: For leave-and-return and the sweep, what time is recorded as the disturbance (and as `completed_time`)? → A: The learner's last interaction on the sitting plus the presence timeout, matching `AutoExit.exited_at`. Logout uses its own instant. (asked while the research ran)
- Q: How does `submit_on_exit` behave as an alias, given a disturbance rule needs a presence timeout and the flag is also used on non-QUIZ forms? → A: On a QUIZ with a presence timeout, `submit_on_exit` means full auto-mark. Without a timeout it keeps today's lazy finalise-on-next-open. Non-QUIZ forms keep today's meaning. The docs mark it deprecated. (asked while the research ran)
