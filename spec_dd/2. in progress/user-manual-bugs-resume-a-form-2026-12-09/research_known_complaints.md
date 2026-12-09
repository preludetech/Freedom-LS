# Research: known complaints

Scope: what users complain about when an LMS quiz or form drops answers on exit, and when a password message names a field the user never sees. Sources were found by web search; summaries come from search snippets and were not read in full, so treat specifics as leads to verify. I found no thread that matches either FLS bug exactly.

## 1. Lost answers on leave, navigation or timeout

### Moodle
- Tracker MDL-30885: answers are saved when the student uses Next, the question-navigation buttons or Finish attempt. Leaving by some other link (nav bar, settings block) can discard the current page's answers, so Moodle added a warning. https://tracker-old.moodle.org/browse/MDL-30885
- Related trackers surfaced by the search: https://tracker-old.moodle.org/browse/MDL-70513 and https://tracker-old.moodle.org/browse/MDL-38538 (not read in detail).
- Forum thread: answers are saved only when a button or navigation link is clicked, and unsaved answers are lost when the timer runs out. https://moodle.org/mod/forum/discuss.php?d=219960
- Moodle's docs rely on autosave (default 2 minutes) and say to use Finish attempt to leave and resume later. They warn students on connection loss to note their recent responses. https://docs.moodle.org/500/en/Using_Quiz
- Lesson: Moodle's remedies are autosave, a leave-page warning and a connection-loss warning. The complaint class is "the leave path I used did not save".

### Canvas
- Timed quizzes keep running after the student navigates away. The attempt auto-submits at the limit, so returning students find a finished attempt or missing answers. Guidance is to check the "Last saved at" time. https://community.canvaslms.com/t5/Question-Forum/What-happens-when-a-student-accidentally-exits-a-timed-classic/m-p/454386
- "Canvas Quiz not saving student progress". https://community.canvaslms.com/t5/Question-Forum/Canvas-Quiz-not-saving-student-progress/m-p/464003
- "Does New Quizzes save work so students can finish later". https://community.canvaslms.com/t5/Canvas-Question-Forum/Does-New-Quizzes-save-work-so-students-can-finish-later/m-p/506357
- "Why doesn't Canvas auto-save unsaved quiz questions". Users ask for a warning before navigating away. https://community.canvaslms.com/t5/Canvas-Question-Forum/WHY-doesn-t-Canvas-auto-save-unsaved-quiz-questions/m-p/618947
- In New Quizzes, jumping to another question through the side links reportedly loses the current answer. Moving only with Next avoids it. The same class of bug as FLS: some leave paths save and some do not.
- Hotspot answers reset on backtracking. https://community.canvaslms.com/t5/Canvas-Question-Forum/Canvas-Quiz-Hotspot-Why-does-backtracking-clear-the-answer/m-p/635748
- Known issue about responses not kept with backtracking disabled. https://community.canvaslms.com/t5/Known-Issues/OPEN-Build-on-Last-Attempt-does-not-retain-all-responses-for/ta-p/629658
- Lumen Learning, "Can my quiz attempt get lost?": https://courses.lumenlearning.com/waymakersuccessv2/chapter/can-my-quiz-attempt-get-lost/

### Other
- H5P: quiz answers not saved when the user exits the presentation. https://h5p.org/node/989054
- Articulate Rise: https://community.articulate.com/discussions/rise-360/questions-answered
- Blackboard and Google Forms: not searched, so no sourced findings.

## 2. Misleading "saved" messages
- The common thread across Moodle and Canvas is that students trust a save cue (button label, "saved" text) and then find answers missing. The complaint is the broken promise, more than the lost data. The Moodle and Canvas threads above are the evidence. I found no source on dialog wording specifically.
- Implication for FLS: the two options in the idea were to make the promise true or drop it. Posting the form on **Leave and save** makes it true. The timed-quiz dialog ("Your answers are saved.") has the same wording, so it needs the same fix or the same check.

## 3. Timed-quiz exits and double submits
- Timed attempts keep running after exit and auto-submit (Canvas link above). Complaints follow when the exit dialog implies the quiz is paused.
- Moodle and Canvas threads on double submit were not found in this pass. The usual mitigation is to disable the button on submit, or make the endpoint idempotent. This is general knowledge, not sourced here.
- Implication: the leave-and-save endpoint should be safe to hit twice, for example a double click or a retry after a timeout.

## 4. Password similarity messages naming a username
- Django ticket 26909: the validator's default attribute list includes `username`, which is a problem for custom user models that log in by email. Missing attributes are silently skipped. https://code.djangoproject.com/ticket/26909
- Django ticket 28127: sign-up checks similarity against `username` only, while password change checks `username`, `first_name`, `last_name` and `email`, so the behaviour looks inconsistent. https://code.djangoproject.com/ticket/28127
- Django forum: "Password validation with SimilarityValidator and CustomUser". https://forum.djangoproject.com/t/password-validation-with-similarityvalidator-and-customuser-django/13312
- Django's test suite shows the message uses the matched field's verbose name ("username", "email address"), so the wording follows the model field. https://sources.debian.org/data/main/p/python-django/3:6.0-1/tests/auth_tests/test_validators.py
- The help text is generic ("can't be too similar to your other personal information") and names no field.
- Known complaint classes: message names a field the user never sees; the error does not say what to change; the sign-up form and the change form disagree.
- Implication for FLS: with `USERNAME_FIELD = "email"` the message should say "email address". Check whether the field's verbose_name or the validator's `user_attributes` is the right lever. Also check that the sign-up, reset and change forms all pass the same user attributes.

## Takeaways for the spec
1. Every leave path should save the same way, or the user sees "saved" on one and loss on another.
2. Keep valid answers and drop invalid ones on exit. This matches the answers in answers.md. Tell the learner when answers were dropped, because silent dropping is itself a complaint. This is my inference, not sourced.
3. Make the endpoint idempotent and check the timed-quiz variant of the dialog.
4. Name the field the user sees (**Email**) in the password message, and update `reference/about-sign-in-and-passwords.md` and `learner/resume-a-form.md`.

status: ok
