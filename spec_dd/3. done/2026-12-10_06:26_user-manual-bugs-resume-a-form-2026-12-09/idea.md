# Leave and save drops the current page's answers; the password message names a username

Found while documenting the resume-a-form and create-an-account manual flows.

## Leave and save loses the answers on the page the learner is on

On a form or quiz with no `submit_on_exit`, **Exit test** opens **Leave the test?**, which says
"Your progress is saved — you can resume later." and offers **Leave and save**. That button is a
plain link back to the form's page, so it posts nothing: answers the learner gave on the page they
are on, since their last **Next**, are lost. Answers on earlier pages, saved by **Next**, are kept.
A timed quiz's dialog makes the same promise ("Your answers are saved.").

- **Seen as:** Learner (qa-resume@example.com) on DemoDev, in the Shuffled quiz of
  "Functionality Demo - shuffled quiz".
- **Reproduce:** start the quiz, answer page 1 and select **Next**, answer a question on page 2,
  select **Exit test**, then **Leave and save**. Select **Continue Form**: page 2's answer is gone,
  and the count is back to the page 1 answers.
- **Expected:** leaving through **Leave and save** keeps every answer on screen, or the dialog
  stops promising that it does.
- **Evidence:** `docs/user_manual/images/learner-resume-a-form-05.png` (the dialog), and the
  "Save-on-exit: GET back to the form start page" branch in
  `learner_interface/templates/learner_interface/course_form_page.html`.

The manual page `learner/resume-a-form.md` tells learners to select **Next** before they leave.
Update it when this is fixed.

## The password similarity message names a username

Sign-up, password reset and password change refuse a password too like the email address with
"The password is too similar to the username." Accounts have no username: people sign in with
their email address, and every page calls it **Email**.

- **Seen as:** anonymous visitor on DemoDev's **Create an account** page, with production password
  validators switched on.
- **Reproduce:** sign up as kim.ndlovu@example.com with the password `kim.ndlovu@exa`.
- **Expected:** the message names the email address.

`reference/about-sign-in-and-passwords.md` quotes the message as it is now. Update it with the fix.
