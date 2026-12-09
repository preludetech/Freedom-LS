# Answers: user-manual-bugs-resume-a-form-2026-12-09

Asked by `/sdd:start` before the spec was written.

- Q: How should **Leave and save** on a save-on-exit form or quiz be fixed? → A: Post and save answers: submit the page form to a save-and-exit endpoint, as **Leave and submit** does, so the dialog's promise becomes true (asked up front)
- Q: When the learner selects **Leave and save** with an answer on the page that doesn't validate, what happens? → A: Save the valid answers, drop the invalid ones and let the learner leave, skipping validation as **Leave and submit** does (asked up front)
- Q: Should the learner be told when **Leave and save** drops an answer that failed validation? → A: Yes: after leaving, the form's start page shows a short message that some answers on that page couldn't be saved and need entering again (asked while research ran)
