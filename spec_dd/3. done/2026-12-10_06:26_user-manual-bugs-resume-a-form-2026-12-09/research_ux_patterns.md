# Research: UX patterns for save-and-exit on multi-page forms and quizzes

Method note: written from established guidance. I did not re-fetch the cited pages in this run, so check the wording before quoting any of it.

## 1. Save-and-exit confirmation dialogs and copy

- A confirmation dialog is justified when leaving loses work or has consequences the learner may not expect. Make the title a question that names the action ("Leave the test?"). Label the buttons with verbs that describe the outcome, not "OK" or "Yes". Offer the safe choice ("Keep going") as an easy way back.
  - NN/g, "Confirmation Dialogs Can Prevent User Errors (If Not Overused)": https://www.nngroup.com/articles/confirmation-dialog/
  - NN/g, "Modal and Nonmodal Dialogs": https://www.nngroup.com/articles/modal-nonmodal-dialog/
- The dialog's body text is a promise. If it says "Your progress is saved", the action must save it. Copy that over-promises is worse than no copy. This supports the decision already made: make the promise true, not drop it.
- Existing copy "Leave and save" / "Keep going" already follows the verb-label pattern. The dialog should say what is kept ("Answers on this page are saved") and, if the decision to drop invalid answers stays, say so briefly (see section 4).
- GOV.UK "Save and return" pattern: the service saves what the user has entered and lets them come back later. The pattern notes that it must be clear what was saved and how to get back: https://design-system.service.gov.uk/patterns/ (see also "Check answers": https://design-system.service.gov.uk/patterns/check-answers/ and the GOV.UK service manual on "Save and return": https://www.gov.uk/service-manual/design/save-and-return).
- Avoid the browser's native `beforeunload` prompt as the only guard. It can't carry custom copy and is easy to dismiss. This is not needed if Exit goes through the dialog.

## 2. Feedback after leaving

- Confirm the outcome on the landing page, not only in the dialog. Common pattern: a success notification or banner at the top of the next page ("Your answers have been saved. You can carry on later."). GOV.UK Notification banner (success variant): https://design-system.service.gov.uk/components/notification-banner/. Use it for something the user needs to know right after an action, and keep it brief.
- Show progress state on the landing page: "In progress: N of M questions answered" plus a primary action labelled for resuming. NN/g on progress indicators: https://www.nngroup.com/articles/progress-indicators/
- Answered-count should reflect what was actually saved. If the count drops after "Leave and save" (the bug in idea.md), trust is lost. After the fix, the count after leaving should include the current page's valid answers, so the count itself becomes the proof of saving.
- If some answers were dropped, the confirmation should not claim "all answers saved" (see section 4).

## 3. Resuming where you left off

- Button label should say it resumes: "Continue Form" / "Continue the test" rather than "Start". Existing label "Continue Form" fits the pattern.
- Resume at the first unanswered page, or at the page the learner left. Both are common. Landing on the page they left, with saved answers pre-filled, is the least surprising when leaving mid-page. Pre-filled answers must be visibly populated, so the learner can see the save worked.
- Baymard on long forms and checkout: preserve entered data on return and don't make users re-enter it: https://baymard.com/blog/checkout-flow-average-form-fields (general principle) and https://baymard.com/learn/ux-design-principles.
- Reaffirm in the resumed view that earlier pages are intact ("Page 2 of 4").

## 4. Answers that couldn't be saved (silently drop vs mention)

- Decided: save valid answers, drop invalid ones, don't block leaving. The UX question is whether to say so.
- Recommended pattern: don't block, but don't hide it either. Silent loss is the failure mode the idea is fixing. Options, lightest first:
  1. Landing-page banner worded honestly: "Your answers were saved. Some answers on the page you left were not valid and were not saved." Only shown when something was dropped.
  2. A count: "1 answer was not saved."
  3. Dialog hint before leaving, e.g. "Answers that are incomplete or invalid will not be saved." Cheap, needs no extra state, and keeps the button promise accurate.
- Option 3 is the minimum for honesty. Option 1 is a bonus if the save endpoint can report what it dropped. Because validation is skipped on leaving by design, the cost of option 1 is carrying a flash message.
- Related guidance: GOV.UK error messages say what went wrong and how to fix it; here the learner has chosen to leave, so a non-error informational message is right, not an error summary: https://design-system.service.gov.uk/components/error-message/ and https://design-system.service.gov.uk/components/error-summary/.

## 5. Timed tests where the clock keeps running

- Dialog copy for a timed quiz must say the timer continues (or stops). Say it plainly in the dialog, e.g. "Your answers are saved. The timer keeps running while you are away." Hiding this is the largest risk of a surprise failed attempt.
- Common practice in assessment tools (Moodle, Canvas): the timer keeps running after leaving and the attempt auto-submits at the deadline. Resuming shows the remaining time. Moodle quiz timing docs: https://docs.moodle.org/en/Quiz_settings (see "Timing"). Canvas quiz timer behaviour: https://community.canvaslms.com/t5/Canvas-Basics-Guide/tkb-p/basics (search "timed quiz").
- Show remaining time on the landing page and on the resume button ("Continue: 12 min left"). If time has expired, the landing page should say the attempt was submitted/closed, not offer "Continue".
- Decide separately whether save-on-leave in a timed quiz should be offered at all, or whether leaving is equivalent to pausing. Keeping the clock running is the common and simplest rule.
- Accessibility: time limits need a warning and, where possible, an extension. WCAG 2.2.1 Timing Adjustable: https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html

## 6. Password-similarity error wording on email-login forms

- Error messages should use the same word the page's label uses. The form field is labelled "Email" everywhere, so "username" is a mismatch. GOV.UK: use the user's words and say how to fix it: https://design-system.service.gov.uk/components/error-message/ and https://design-system.service.gov.uk/components/password-input/.
- Suggested copy: "The password is too similar to your email address." Matching the project's own vocabulary on the page: "email address" in running text; "Email" is the field label.
- Likely mechanism: Django's `UserAttributeSimilarityValidator` builds the message from the matched field's `verbose_name` ("The password is too similar to the %(verbose_name)s."). The "username" text suggests the matched field is `username` or the model's field verbose_name is "username". The spec should check which (a custom `verbose_name="email address"` on the email field, or a custom validator/translation override). Django docs: https://docs.djangoproject.com/en/stable/topics/auth/passwords/#django.contrib.auth.password_validation.UserAttributeSimilarityValidator
- Whichever fix is chosen, it must cover sign-up, password reset and password change from one place (single validator or a single message override) so the three forms stay consistent, and then update `reference/about-sign-in-and-passwords.md`.
- Add a test that registers with a password close to the email and asserts the message contains "email address" and not "username".

## Recommendations summary

1. Keep dialog buttons "Leave and save" / "Keep going". Make the copy true and specific, and add a one-line hint about invalid answers not being saved.
2. After leaving, show a success banner on the landing page and a truthful answered-count.
3. Resume with pre-filled answers; button says "Continue".
4. Don't drop invalid answers silently: at minimum mention it in the dialog; better, flash a note after saving.
5. For timed quizzes, say the clock keeps running, in the dialog and on the landing page, and show remaining time.
6. Change the password message to name "your email address" through one shared mechanism.

status: ok
