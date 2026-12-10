# Research: reference implementations

Spec: user-manual-bugs-resume-a-form-2026-12-09. Two questions: (1) save-and-exit that keeps the current page's answers; (2) the password similarity message naming "username" on an email-login site.

## 1. Save-and-exit and unsaved current-page input

### Moodle quiz
- Answers are saved whenever the student clicks a button, or a link in the Quiz navigation block, because those controls submit the page form. The block's links are submit-style, so moving to another page, or "Finish attempt", posts the current page. Source: Moodle forum https://moodle.org/mod/forum/discuss.php?d=187114.
- Leaving by some other route lost answers. Tracker issue MDL-30885 (fixed in 2.3.3) added protection: "Prevent dataloss when a student changes some answers, then navigates away from the quiz without clicking next." https://tracker-old.moodle.org/browse/MDL-30885
- The explicit "Save without submitting" button was dropped because Next already saves everything. Forum and tracker comments only; the exact version was not verified.
- Autosave is on by default, every 2 minutes (admin setting "Autosave period"). If the connection drops, a warning tells the student to note recent responses. To stop partway the student clicks "Finish attempt", and on return Moodle resumes on the page they were on, "having saved your previous questions". https://docs.moodle.org/405/en/Using_Quiz
- Third-party plugin "Quiz fault-tolerant mode" warns on leaving with unsaved data. https://moodle.org/plugins/quizaccess_offlinemode
- Time limits: the Moodle docs page does not cover them. The timer keeps running while the student is away.
- Takeaway: Moodle makes every exit control a form submit, so the current page is posted. Moodle saves whatever the page holds and does not block on validation, since quiz answers are not validated at save time.

### Open edX problems
- "Save" keeps the current response without grading it, so the learner can stop and come back later. Reset clears unsubmitted input. Closed (past-due) problems accept no responses. Saving is an explicit per-problem button, not tied to leaving the page. https://docs.openedx.org/en/ulmo/educators/references/course_development/learner_problem_view.html
- A forum thread asks for autosave plus one "submit all" in a timed exam. That suggests no autosave on exit by default. https://discuss.openedx.org/t/how-to-submit-all-problems-in-a-timed-exam-that-uses-content-libraries-once/12669
- Nothing found on what happens to saved answers when a timed exam's clock runs out.

### GOV.UK and related government patterns
- GOV.UK One Login's design recommendation "Let users create a GOV.UK One Login to save progress" describes a "Save and complete later" link. https://sign-in.service.gov.uk/documentation/design-recommendations/save-progress
- MoJ Forms "save for later" is built so that saving is quicker than finishing the form. https://mojdigital.blog.gov.uk/2023/10/26/balancing-security-and-usability-to-add-save-for-later-to-moj-forms/
- The GOV.UK validation pattern is about errors when moving forward. https://design-system.service.gov.uk/patterns/validation I found no GOV.UK guidance on validating on save-for-later. In the sources found, a save-for-later control is a submit button that stores partial input and does not run the "continue" validation. This is an inference from those sources, not a stated rule.
- ONS design system lists "save progress, sign out, and return later" as a pattern. https://service-manual.ons.gov.uk/design-system/patterns

### Not covered
Canvas, Google Forms, SurveyJS and LimeSurvey: the searches returned nothing usable, so I make no claims about them. If the spec needs them, run a follow-up search.

### Implications for this spec
- The decided design (POST the page form with `formnovalidate`, keep valid answers, drop invalid ones, then leave) matches the common pattern: the exit control is a submit, and exit skips validation. Moodle's history (MDL-30885) shows the cost of a plain link: answers lost on the current page.
- Dropping invalid input silently is the part with no direct precedent found. Moodle never faces it, because its answers are not validated. The "drop the invalid ones" choice is already decided in answers.md. The spec should say the dialog copy must not promise that every answer on screen is kept.
- Time limits: no source describes the rule. In Moodle the clock keeps running while the learner is away. For a timed quiz, the save-and-exit endpoint should be tested for the case where the time has already expired when the POST arrives. Settle which wins, saving or the expiry handling, before building.

## 2. UserAttributeSimilarityValidator on email-login sites

### Where the word "username" comes from (Django source, installed copy)
`django/contrib/auth/password_validation.py`, `UserAttributeSimilarityValidator`:
- `DEFAULT_USER_ATTRIBUTES = ("username", "first_name", "last_name", "email")`.
- Each name is read with `getattr(user, attribute_name, None)`. Non-string or empty values are skipped.
- On a match, `verbose_name = str(user._meta.get_field(attribute_name).verbose_name)`. If `FieldDoesNotExist` is raised, `verbose_name = attribute_name`. The message is `_("The password is too similar to the %(verbose_name)s.")`.
- Repo cause: `freedom_ls/accounts/models.py` has `USERNAME_FIELD = "email"` (line 131) and a `username` property returning the email (line 162). `username` is not a model field, so `get_field("username")` fails and the message prints the bare attribute name "username". The match comes first from the `username` attribute, because it is first in the tuple, and its value is the email.
- `config/settings_base.py` line 257 configures the validator with only `max_similarity: 0.7`, so the defaults apply. `settings_dev.py` empties the validators, which is why the bug only shows with production validators.

### Ways to fix it
1. Set `user_attributes` in `AUTH_PASSWORD_VALIDATORS` to leave out `"username"`, for example `("first_name", "last_name", "email")`. The email field's `verbose_name` is then used and the message reads "too similar to the email address", or whatever the field's verbose_name is. Check what `email` is labelled on the model. This is the workaround suggested in Django ticket #26909 (custom user models with no username field): https://code.djangoproject.com/ticket/26909 and a Django forum thread https://forum.djangoproject.com/t/password-validation-with-similarityvalidator-and-customuser-django/13312.
2. Subclass the validator and override `get_error_message()` (a public method on the class) to reword it. This is heavier and only needed if the field's verbose_name is wrong.
3. Give the property a name that maps to a field. Not applicable here.
- Limit: the validator only compares fields on the user model, not related profile models (ticket #32553, https://code.djangoproject.com/ticket/32553). Fine for FLS if the names are on the user model.
- Option 1 also means a password matching the email is still caught, since the email is listed. Test that the `username` property no longer double-checks. Dropping it loses nothing.

### Other projects
I did not find or verify how django-allauth, Wagtail, Saleor or django-oscar configure this. Searches returned only the Django tickets and forum thread above. I make no claims about them. Reading each repo's settings is a follow-up if wanted.

## Sources
- https://moodle.org/mod/forum/discuss.php?d=187114
- https://tracker-old.moodle.org/browse/MDL-30885
- https://docs.moodle.org/405/en/Using_Quiz
- https://moodle.org/plugins/quizaccess_offlinemode
- https://docs.openedx.org/en/ulmo/educators/references/course_development/learner_problem_view.html
- https://discuss.openedx.org/t/how-to-submit-all-problems-in-a-timed-exam-that-uses-content-libraries-once/12669
- https://sign-in.service.gov.uk/documentation/design-recommendations/save-progress
- https://mojdigital.blog.gov.uk/2023/10/26/balancing-security-and-usability-to-add-save-for-later-to-moj-forms/
- https://design-system.service.gov.uk/patterns/validation
- https://service-manual.ons.gov.uk/design-system/patterns
- https://code.djangoproject.com/ticket/26909
- https://code.djangoproject.com/ticket/32553
- https://forum.djangoproject.com/t/password-validation-with-similarityvalidator-and-customuser-django/13312
- Local: `.venv/lib/python3.13/site-packages/django/contrib/auth/password_validation.py` lines 163-221

status: ok
