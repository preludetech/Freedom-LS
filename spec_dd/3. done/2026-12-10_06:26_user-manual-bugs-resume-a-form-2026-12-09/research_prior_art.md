# Research: prior art for "Leave and save" and the password similarity message

Limits: this worker had no shell, so `git log -S` was not run. Findings come from `spec_dd/` greps, code reads and web lookups. Commit hashes are therefore absent. The first step of the plan could run `git log --oneline -S save_and_exit_url -- freedom_ls/learner_interface` to date the GET link.

## 1. Leave and save (GET link)

### What the code does today
- `freedom_ls/learner_interface/templates/learner_interface/course_form_page.html:162-185`: `form.submit_on_exit` gives a `type="submit"` button with `form="runner-page-form"`, `formaction="{{ submit_and_exit_url }}"` and `formnovalidate` (`data-testid="leave-and-submit-button"`). Otherwise `<c-button href="{{ save_and_exit_url }}">Leave and save</c-button>`, with the comment "Save-on-exit: GET back to the form start page".
- `freedom_ls/learner_interface/views.py:2846-2852`: `submit_and_exit_url` is `form_submit_and_exit`. `save_and_exit_url` is `view_course_item` for the same index, which is a plain GET page. There is no `form_save_and_exit` route.
- `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js:279-282` documents the design: "'Leave and save' is a plain anchor; 'Leave and submit' is a submit button associated to the runner page form via form="runner-page-form" and retargeted with formaction, so the page's answers are posted with the exit rather than discarded." So the `formaction` retarget was added for submit and save was left as an anchor. The comment treats the difference as deliberate.
- `freedom_ls/learner_interface/middleware.py:30` lists `form_submit_and_exit` among routes the middleware knows about. A new save route would probably need adding there. Tests assert the same set: `tests/test_middleware.py:441`, `tests/views/test_course_paused.py:81,116` (parametrised over write routes), `tests/views/test_earlier_run.py:59` and `tests/views/test_course_access.py:1254`.
- `freedom_ls/content_engine/tests/demo_content/test_survey_form.py:39-40` states in a docstring that "a save-on-exit form's 'Leave and save' is a GET carrying no answers". The GET behaviour is documented in tests.
- Tests for the submit side to copy: `test_form_runner.py` has `test_submit_and_exit_does_not_enforce_required_answers`, `test_submit_and_exit_leaves_other_pages_answers_alone`, `test_submit_and_exit_re_renders_a_rejected_page_along_the_path_its_saved_answers_give`, `test_form_submit_and_exit_does_not_finalise_save_on_exit_form`, `test_open_save_on_exit_form_is_not_finalised_by_submit_and_exit`, `test_form_submit_and_exit_get_returns_405`. The existing endpoint already refuses to finalise a save-on-exit form (the form must set `submit_on_exit`). A save endpoint cannot reuse the view unchanged. The shared pieces are per-page validation skipping and invalid-answer dropping.
- `.claude/agent-memory/sdd-qa-data-helper/reference_submit_on_exit_flag_flip.md:29` notes `form_submit_and_exit` (~L1691) early-returns a redirect for non-submit_on_exit forms.

### What earlier specs said (all under `spec_dd/3. done/`)
- `2026-11-27_07:24_sacaa-compliance-assessment-controls-3-test-time-limit/`
  - `research_prior_art.md:27`: "Per-page save: answers are saved on POST only (`form_fill_page` -> `submit_page` -> `save_answers`). An unposted page is lost. The client must post the current page with the expiry submit, and the post must skip `require_answers`." The time-up path was fixed this way (`data-time-up-url="{{ submit_and_exit_url }}"` at `course_form_page.html:83`). The manual exit was not.
  - `research_ux_patterns.md:19`: the dialog says "Your answers are saved. The time limit keeps running while you are away." That is the timed-quiz promise from the idea. The research noted the old "you can resume later" became untrue and changed the copy. Nobody checked whether "Your answers are saved" is true for the unposted page.
  - `qa_report.md:44` (row 6.1-6.2) marked the dialog pass: "'Leave and save' returns to the start page." QA checked the destination, not that the page's answers survived.
  - `research_known_complaints.md:9-11`: Moodle users lose answers typed on the page because Moodle saves on navigation, not in the background (https://moodle.org/mod/forum/discuss.php?d=219960, https://moodle.org/mod/forum/discuss.php?d=217504, MDL-74378 https://tracker-old.moodle.org/browse/MDL-74378).
  - `research_ux_patterns.md:78` warns in the one-minute banner: "Answers on this page that you have not saved are lost."
- `2026-12-07_12:43_sacaa-compliance-assessment-controls-5-test-disturbance/` (the closest prior discussion)
  - `answers.md:10`: leaving through the dialog "is like any other leave: the learner can come back and resume within the presence timeout... The dialog text warns them."
  - `1. spec.md:56`: "The exit dialog keeps 'Leave and save'." `1. spec.md:233` and `2. plan.md:651` added the copy "Answers on the page you are on are lost." to the start-page notice. `1. spec.md:312` and `2. plan.md:473` test "Leaving through 'Leave and save' (no post)".
  - `research_codebase.md:82` flagged that for auto-fail forms without `submit_on_exit` the dialog says "Your progress is saved — you can resume later" while leaving can fail the attempt.
  - `idea.md:46` and `research_best_practices.md:33`: "an unposted page is lost", to be said to the learner in the same words (Waseda/Oxford "only saved answers count").
  - `3. frontend_qa.md:91-92` expected "Leave and save" to land outside the quiz and did not check answer retention.
  - Outcome: that spec chose to warn about the loss in copy on the start page. It did not remove it. The current dialog (`course_form_page.html:143-146`) says "Come back within ..., or your attempt ends and is marked with the answers you have saved" and does not repeat the unposted-page warning. The manual page `learner/leave-a-timed-quiz.md:80` and `author/set-quiz-disturbance.md:115` document that dialog.
- `2026-09-10_09:45_simple-application-forms/research_draft_and_submit_semantics.md` and `research_form_context_backend.md` (8 matches) discuss save-on-exit versus submit-on-exit semantics when `submit_on_exit` was introduced. They were not opened in this pass, so read them for why the submit side is a POST.
- `2026-06-08_21:06_Student interface — course test-exam UI/` (the original exit dialog, 26 plan matches) predates `submit_on_exit`. Not opened.
- `1. next/` has nothing on exit dialogs besides `roadmap.md` (1 hit) and two research files unrelated to the dialog.

### Elsewhere
- Moodle autosaves in the background and saves on navigation. Reported losses come from autosave failing or answers being typed after the last save (links above, also MDL-42504 for the "Autosave failed" warning). It is the same class of bug.
- Blackboard and Sakai guides tell students saving is not submitting and warn that answers may be lost (cited in `research_known_complaints.md:43` of the time-limit spec).
- Common pattern: the exit action posts the current page. Per `research_prior_art.md:27` of the time-limit spec, FLS already does this for time-up and for "Leave and submit", so the fix is in line with existing practice. The user's answer in `answers.md` confirms it: post to a save-and-exit endpoint and skip validation, dropping invalid answers.

## 2. "too similar to the username"

### Root cause found in this repo
- Django 6's `UserAttributeSimilarityValidator` (`.venv/.../django/contrib/auth/password_validation.py:175-216`) defaults `user_attributes` to `("username", "first_name", "last_name", "email")`. For each name it does `getattr(user, attribute_name)`, then uses `user._meta.get_field(name).verbose_name` for the message. On `FieldDoesNotExist` it falls back to the raw attribute name.
- `freedom_ls/accounts/models.py:161-164` defines `@property username` returning `self.email` "for template compatibility". So `getattr(user, "username")` returns the email, which matches the password, but there is no `username` model field. `get_field("username")` raises, and the message uses the literal "username". `username` is first in the default list, so it wins over the real `email` attribute, which would have produced "email".
- `config/settings_base.py:257-261` configures the validator with only `{"max_similarity": 0.7}`. `config/settings_dev.py:26` sets `AUTH_PASSWORD_VALIDATORS = []`, so the message shows only with production validators on (matches the idea).
- Likely fix: add `"user_attributes": ("email", "first_name", "last_name")` to the validator OPTIONS in `settings_base.py`. The message should then read "too similar to the email" using the EmailField's default verbose_name `email` (check the exact text, since `models.EmailField(unique=True)` has no custom `verbose_name`). Alternatively add `verbose_name="email address"` to the field, but that needs a migration and changes other labels, so avoid it. Keep `username` out of the list so the property is not compared twice. The project docs say pages call the field **Email**, so a message saying "email" fits. A custom subclass of the validator is the alternative if the wording must be "email address". Django maintainers say to write a custom implementation for niche needs (ticket 32553 below).
- Earlier specs: `spec_dd/3. done/2026-03-13_21:21_security-audit/1. spec.md:177-179` and `2. plan.md:67-97` set the validator with `max_similarity: 0.7` and a test asserting that option. No earlier spec touched `user_attributes`. Nothing in `spec_dd/` discusses the wording. Any test that asserts the validator's OPTIONS (from that plan, line 97) must be updated.
- Docs to change with the fix: `docs/user_manual/reference/about-sign-in-and-passwords.md:50` quotes "The password is too similar to the username." and line 30 says there are no usernames.

### Elsewhere
- Django ticket 32553 (https://code.djangoproject.com/ticket/32553): asked for related-model fields in the validator. Closed wontfix on 15 March 2021. Maintainers' workaround is properties passed through `user_attributes`, or a custom validator.
- Django ticket 26909 (https://code.djangoproject.com/ticket/26909) and 28127 (https://code.djangoproject.com/ticket/28127) discuss the validator's `username` hardcoding and inconsistent behaviour between forms. Titles only were seen. Not read.
- Django forum, "Password validation with SimilarityValidator and CustomUser" (https://forum.djangoproject.com/t/password-validation-with-similarityvalidator-and-customuser-django/13312): the validator returns early when no user instance is passed, so custom forms must call `validate_password(password, self.instance)` after the instance is populated, as `UserCreationForm._post_clean` does. A message "too similar to the email" appears when `user_attributes` names `email`. The spec should confirm that sign-up, reset and change forms all pass a populated user (the idea says all three show the message today, so they do).

## 3. Takeaways for the spec
1. The GET link was a deliberate simple design (comment in `alpine-components.js:279-282`), later copied warnings were written around it (disturbance spec). No spec ever tried and dropped a save-on-exit POST.
2. QA passed "Leave and save" twice (time-limit QA 6.1-6.2, disturbance QA) by checking only where it lands. The new tests should assert that page answers persist after leaving.
3. Fixing the link removes the need for the "Answers on the page you are on are lost." wording in the disturbance copy (`1. spec.md:233`, `2. plan.md:651`) and for the "select **Next** first" advice in `learner/resume-a-form.md:68`. Both are doc and copy updates to include.
4. A new route probably needs entries in `middleware.py:30` and the paused, earlier-run and course-access write-route tests listed above.
5. The username message is a one-line settings change plus docs, caused by the `username` compatibility property.

status: ok
