# Research: codebase (user-manual-bugs-resume-a-form-2026-12-09)

Paths are relative to the worktree root. Line numbers are from this branch.

## Bug 1: "Leave and save" posts nothing

### The template

`freedom_ls/learner_interface/templates/learner_interface/course_form_page.html`

- L79-85: the top bar. Timed sittings (`remaining_seconds is not None`) put `x-data="examCountdown"` here and set `data-time-up-url="{{ submit_and_exit_url }}"`. The countdown therefore already posts to `form_submit_and_exit` with `time_up`.
- L138-151: the dialog body, three branches. `form.submit_on_exit` says "will submit your answers"; `disturbance_rule` says "Come back within X, or your attempt ends..." (testid `exit-disturbance-text`); the plain branch says "Your answers are saved. The time limit keeps running while you are away." (timed) or "Your progress is saved — you can resume later."
- L162-185: the footer button.
  - `submit_on_exit`: `<c-button type="submit" form="runner-page-form" formaction="{{ submit_and_exit_url }}" formnovalidate data-testid="leave-and-submit-button">` (L171-178). This is the pattern to copy.
  - everything else (plain, timed and disturbance-rule branches, because the footer is `{% if form.submit_on_exit %}…{% else %}`): `<c-button variant="primary" href="{{ save_and_exit_url }}">Leave and save</c-button>` (L180-184). The L180 comment says "GET back to the form start page".
  - So one `{% else %}` button covers all three bodies. A single change to that button fixes the plain, disturbance_rule and timed cases. The text branches above it do not need to change.
- L331-340: `<form id="runner-page-form" method="post" x-ref="pageForm">` with `{% csrf_token %}` and hidden `page_number`. The comment on L333-339 says it exists so "Leave and submit" tells the endpoint which page it was given, because `save_answers()` clears any question it is handed no answer for. A save-and-exit POST needs the same hidden field. It is already there for both buttons.

### The URLs and views

`freedom_ls/learner_interface/urls.py`

- L92-94: `courses/<slug:course_slug>/<int:index>/submit-and-exit` -> `views.form_submit_and_exit`, name `form_submit_and_exit`.
- There is no `save_and_exit` URL. `save_and_exit_url` is just `reverse("learner_interface:view_course_item")`.
- L62-64: `presence_auto_exit`.

`freedom_ls/learner_interface/views.py`

- `_render_form_fill_page` builds the URLs at L2844-2852: `submit_and_exit_url` -> `form_submit_and_exit`, `save_and_exit_url` -> `view_course_item`. There is a second `submit_and_exit_url` at L1724-1744, used by the closed-item page `course_item_closed.html` L21-30.
- `form_fill_page` (L2861-3006) is the Next POST:
  - L2873-2890: a POST inside the grace window after expiry goes to `_save_page_and_complete(..., time_up=False)`, then redirects to the results.
  - L2896-2916: access, paused and blocked gates, run before any write.
  - L2920: `_stamp_presence(...)` runs before the POST branch.
  - L2945: unsigned declaration check. L2948: `ensure_served_paper`. L2950: `off_path_landing`.
  - L2956-2989: `require_current_run`, then `submit_page(current, request.POST, form_progress)` with required-answer enforcement. When accepted it redirects to the next page or completes the form. When rejected it re-renders with the errors.
- `submit_page` is at `freedom_ls/form_engine/page_flow.py:117-155`. It computes `unanswered_required_on_page` only when `require_answers=True`, then always runs `form_progress.save_answers(current.questions, post_data)` (`form_engine/models.py:1055`), which returns the rejected answers. `PageSubmission.accepted` is false when a required answer is missing or an answer is rejected.
  - "Valid saved, invalid dropped" is already the behaviour of `submit_page(..., require_answers=False)`. `_save_page_and_complete` (views.py L1422-1460, comment at L1453-1455) does exactly that and ignores the returned submission. The user's decided behaviour matches it.
- `form_submit_and_exit` (views.py L3852-4004) is the POST-only endpoint (`@login_required @require_POST @refuse_earlier_run`):
  - L3869-3872: course, access decision, collection item, `_open_sitting_at`.
  - L3876: `time_up = "time_up" in request.POST`.
  - L3880-3900: past the window (`accepts_time_up` or `in_grace`), `_save_page_and_complete` saves the posted page and completes the sitting. It redirects to the results.
  - L3901-3913: `_ended_sitting_redirect`, then `_course_access_redirect(route=PlayerRoute.SUBMIT_AND_EXIT)`.
  - L3924-3926: `_ensure_player_course_progress` and `require_current_run`.
  - **L3930-3938, the trap and the likely hook:** `closed` is computed. `if not form.submit_on_exit and not closed and not time_up:` it returns `redirect(view_course_item)` with nothing saved. A save-on-exit form that is not closed therefore already lands on the form page, but it saves nothing and never reaches the `_posted_page` code below.
  - L3940-3950: the latest incomplete sitting, then the declaration redirect for an unsigned sitting.
  - L3951-3990: `ensure_served_paper`. `posted = _posted_page(current_path(form_progress), request.POST)` (None when closed). `submit_page(posted, request.POST, form_progress, require_answers=False)`. If the submission is not accepted (a rejected answer), it re-renders the page via `_render_form_fill_page` and does not leave. **This contradicts the decision "drop invalid, always let the learner leave".** A save-and-exit path must not take this branch; it must ignore the rejection as `_save_page_and_complete` does.
  - L3991-3997: `time_up` before the server's clock allows saves the page and redirects back to it.
  - L3998: `form_progress.complete()`.
- `_posted_page` / `_posted_page_number` (L3831-3849): the page comes from the hidden `page_number` field. No usable page means nothing is saved.
- `_open_sitting_at`, `_ended_sitting_redirect`, `in_grace`, `accepts_time_up`, `expires_at`: the time-limit machinery. `remaining_seconds` is computed in `_render_form_fill_page` at L2818-2821 from `form_progress.expires_at()`.

Implementation options:

1. Add a save-and-exit branch to `form_submit_and_exit`, replacing the early return at L3933. It would save via `submit_page(..., require_answers=False)` and ignore rejections, then redirect to `view_course_item`. The template button becomes `type=submit form=runner-page-form formaction=... formnovalidate`.
2. Add a new route and view, for example `form_save_and_exit`, mirroring this one.

Option 2 touches several places that list the write routes (see Tests). Note that the idea says "post to a save-and-exit endpoint".

### Time limit, presence and disturbance that a save-and-exit POST must respect

- **Window.** If the sitting has passed its expiry, the existing L3880 block saves the page and completes it, for any POST to `form_submit_and_exit`. A new endpoint needs the same or the same helper. After the window, `_ended_sitting_redirect` handles it. Do not save past the window: see the L3953 comment "Nothing posted is saved once closed".
- **Middleware.** `freedom_ls/learner_interface/middleware.py:27-31` `UNCHECKED_URL_NAMES = {record_presence_interaction, presence_auto_exit, form_submit_and_exit}`. The comment says these "answer for themselves: checking them here would race the exit they exist to perform".
  - `form_submit_and_exit` is unchecked, so a stale presence record does not auto-exit before the save. A new endpoint is checked by default, so a lapsed learner's Leave-and-save POST would be turned into `perform_auto_exit` (middleware L53-56, "a stale request must write nothing of its own") and the answers would be lost. Decide whether to add the new URL name to `UNCHECKED_URL_NAMES`. Reusing `form_submit_and_exit` avoids the question.
  - A GET to `view_course_item` after leaving is a NAVIGATION without enforced presence, so the middleware clears the snapshot (L62-73). That is today's behaviour after Leave and save, and the redirect target keeps it.
- `freedom_ls/learner_interface/presence.py`: `disturbance_rule_for` (L104-122; `form.submit_on_exit` is read at L117), `presence_enforced`, `mark_presence_enforced` (L315-319), `_end_ruled_sitting` and `perform_auto_exit` (L415-508). `form_submit_and_exit` calls `_stamp_presence` only on the rejection re-render (L3966), "so the stamp also counts the post as the learner's interaction". A leave-and-save that always leaves needs no stamp. The disturbance rule makes leaving start the clock "Come back within X". That behaviour belongs to the arrival at `view_course_item` and `_complete_disturbed_sitting`, not to this POST. Check this before deciding the redirect target.
- Declaration: an unsigned sitting is served nothing and saves nothing (L2945, L1449). Both guards must be kept on the new path.
- Paused or ended learners: `_course_access_redirect` with a `PlayerRoute`. `test_course_paused.py:116` asserts a paused learner posting to a write route changes nothing. A route enum value (`PlayerRoute.SUBMIT_AND_EXIT`) is used at L3909.
- Earlier run: `@refuse_earlier_run` (tests in `test_earlier_run.py:59`). A new route also needs it.

### The JS

`freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js`

- L279-282: the comment says "'Leave and save' is a plain anchor" and must be updated.
- L337-350: `_onSubmit` skips the required-checkbox gate when `event.submitter?.formNoValidate`. A new `formnovalidate` submit button gets this for free.
- L146-166: the beforeunload guard. `runnerNavigating` is set by the examRunner capture listener on deliberate navigation, so no "Leave site?" prompt appears. Check that a submit button outside `#runner-page-form` (associated by the `form=` attribute) is covered, as "Leave and submit" is. The Playwright test at `test_form_flow.py:316-319` asserts no prompt for Submit only.
- L342: the `formNoValidate` check is the only place the exit button is special-cased.

### Existing tests (mirrored layout under `freedom_ls/learner_interface/tests/`)

- `views/test_form_runner.py`
  - L141-256: `form_submit_and_exit` tests. L214-246: `test_form_submit_and_exit_does_not_finalise_save_on_exit_form` posts with no body and expects a 302 to `view_course_item` with the attempt incomplete. That stays valid. Add a posted-answers variant.
  - L834-872: `test_save_on_exit_dialog_renders_real_view_course_item_url` asserts `href="{view_course_item}"` is in the page. **It breaks and must be rewritten** if the button stops being an `href` link.
  - L804-830: `test_form_fill_page_context_includes_submit_and_exit_url`. L744 is the context section header.
  - L2242-2430: "Leave and submit carries the current page's answers". L2247 `test_submit_and_exit_scores_the_answers_posted_with_it`, and L2389-2417, which asserts the button's attributes by regex on `data-testid="leave-and-submit-button"`. This is the template for a save-and-exit button test.
  - L2675+: "Leave and submit meets a rejected answer". Its tests (`test_submit_and_exit_re_renders_a_rejected_page_...`) pin the re-render-on-rejection behaviour for submit-on-exit. Keep that behaviour for submit; the save path differs by decision.
  - Others: `test_submit_and_exit_does_not_enforce_required_answers`, `test_submit_and_exit_leaves_other_pages_answers_alone`, `test_submit_and_exit_without_a_page_number_still_completes`.
- `views/test_form_disturbance.py:240-252, :610`. A parametrised route test for `form_submit_and_exit`, and a test that `leave-and-submit-button` is absent or present with a disturbance rule.
- `views/test_form_quiz_time_limit.py:92-101, :432`: the time-limit route tests. `_submit_and_exit_url` helper at L432.
- `views/test_course_access.py:1254-1330`: ended-learner submit-and-exit tests.
- `views/test_course_paused.py:81, :116, :174`: a paused learner posting to a write route changes nothing.
- `views/test_course_player.py:2118`: an unregistered learner cannot submit-and-exit.
- `views/test_earlier_run.py:59`: the `Write(...)` table of write routes.
- `views/test_form_declaration.py:775-870`.
- `tests/test_middleware.py:441`: the unchecked URL names.
- `freedom_ls/content_engine/tests/demo_content/test_survey_form.py:37-46`: its docstring says a save-on-exit form's "Leave and save" "is a GET carrying no answers". Update the docstring. The assertion (`survey.submit_on_exit is True`) is unaffected.
- **Playwright:** `tests/playwright/test_form_flow.py` L326-336 covers "Leave and submit" only (Exit test -> Leave and submit -> results, with a required question unanswered). L390-404 opens and escapes the dialog for layout. **No Playwright test clicks "Leave and save".** Add one: answer on page 2, Exit test, Leave and save, Continue Form, assert the answer is kept.
- Fixture note: `.claude/agent-memory/sdd-qa-data-helper/reference_submit_on_exit_flag_flip.md` mentions `form_submit_and_exit` at ~L1691. It is stale line info only.

### Docs that state the old behaviour

- `docs/user_manual/learner/resume-a-form.md`
  - L28-32: "Select **Next** before you leave... **Previous** and leaving the form both take you away without saving the page you are on." Must change (Previous still drops the page: see the footer note in the template at L354-358, "Going back won't save unsaved changes on this page.").
  - L62-73: steps 4-5 and the screenshots. L68: "You go back to the form's page."
  - L83-87: "The count shows the answers you saved" and the screenshot `learner-resume-a-form-08.png`, which shows "3 of 9 answered". The count would change if the step is rerun with page 2 answered, so screenshots 04, 05, 08 and 09 may need retaking. The frontmatter has `captured: 616dd262a`.
  - Images: `docs/user_manual/images/learner-resume-a-form-02,03,04,05,07,08,09.png`.
- `docs/user_manual/learner/leave-a-timed-quiz.md`
  - L57-58: "Answers on the page you are on are lost, because they are saved only when you move to the next page." Affected by the fix for the disturbance-rule branch where leaving is by Leave and save. It still holds for sign-out and for lapse by timeout (middleware `perform_auto_exit` writes nothing). Rewrite carefully.
  - L79-85: step 4, "select **Leave and save**", screenshot `learner-leave-a-timed-quiz-04.png`, `captured: 03ce0df93`.
- `docs/user_manual/learner/take-a-timed-quiz.md:57-58`: "An answer you have chosen on the open page is saved when time runs out, but not if you leave the quiz first." Changes with the fix.
- `docs/user_manual/author/set-quiz-disturbance.md:115`: the same screenshot and mention.
- `docs/product/learner-experience.md` L216, 286, 298, 306 (very long lines, grep omitted the text). L306 mentions exit behaviour. Read these lines in full before editing. `docs/product/content-editing-workflow.md:122` mentions submit-on-exit.
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md:163`: the `auto exit` row says it is "Not the quiz exit dialog or `form_submit_and_exit`". If the endpoint gets a second role (leaving a save-on-exit form) the glossary may need a note. No change is needed if a new view is added.

## Bug 2: "too similar to the username"

### Cause (confirmed from source)

- `config/settings_base.py:257-268`: `AUTH_PASSWORD_VALIDATORS` lists `UserAttributeSimilarityValidator` with `OPTIONS: {"max_similarity": 0.7}`, so it uses the default `user_attributes = ("username", "first_name", "last_name", "email")`. Other validators: `MinimumLengthValidator` (`min_length` 10), `CommonPasswordValidator`, `NumericPasswordValidator`. `config/settings_dev.py:26` sets `AUTH_PASSWORD_VALIDATORS = []`, which is why the bug only shows with production validators (as the idea says). No other settings override it. `settings_prod.py` does not set it.
- `freedom_ls/accounts/models.py:161-164`: `User.username` is a **property** returning `self.email` ("for template compatibility"). `USERNAME_FIELD = "email"` (L131). `email = models.EmailField(unique=True)` (L114), so its default `verbose_name` is "email address". `first_name` and `last_name` exist (L116-117).
- Django's validator (`.venv/lib/python3.13/site-packages/django/contrib/auth/password_validation.py:163-216`) loops over the attributes in order. For `username` it reads `getattr(user, "username")` (the property, so the email string) and compares. On a match it tries `user._meta.get_field("username").verbose_name`. That raises `FieldDoesNotExist`, so `verbose_name = "username"` (L207-208). The message is `"The password is too similar to the %(verbose_name)s."` (L216). Because `username` comes first in the tuple and holds the same string as `email`, "username" always wins over "email address".
- allauth: `allauth/account/adapter.py:397` calls `validate_password(password, user)`. No allauth-specific text. `ACCOUNT_USER_MODEL_USERNAME_FIELD = None` (settings_base L457) is already set. The sign-up form class is `freedom_ls.accounts.forms.SiteAwareSignupForm` (L459). No project code builds the message. Grep of `freedom_ls/accounts` found nothing for "too similar" or `password_validation`.
- Note: for the sign-up form allauth builds a user from the form fields, so only `email` (and perhaps names) are filled in. The reproduction `kim.ndlovu@example.com` / `kim.ndlovu@exa` matches via `username` (the property) first.

### Where to fix

- **Smallest, correct fix:** in `config/settings_base.py:259-261` set `"OPTIONS": {"max_similarity": 0.7, "user_attributes": ("email", "first_name", "last_name")}`. Drop `username` from the list so the `email` field is matched and its verbose_name is used: "The password is too similar to the email address." Leave the `username` property alone: it is used by templates (see the model docstring) and by django-axes (`accounts/tests/test_utils.py:126` lists `["ip_address", "username"]` for lockout keys).
- Alternatives (more code, less clear): override `User.username`'s name (no), or a subclass of the validator that maps attribute names to labels (new class, which CLAUDE.md discourages without need).
- Check for any test pinning the validators: grep for `AUTH_PASSWORD_VALIDATORS`, `max_similarity` and `user_attributes` under `freedom_ls/` found **nothing**. `config/settings_dev.py:26` sets no validators, so a settings test must use `override_settings` or call the validator directly. An old security-audit spec (`spec_dd/3. done/2026-03-13_21:21_security-audit/2. plan.md:97`) planned a test asserting `max_similarity: 0.7`, but it does not exist in the code. `freedom_ls/accounts/tests/test_allauth_pages.py` and the sign-up tests are where a new test would sit (with `override_settings(AUTH_PASSWORD_VALIDATORS=...)` using production settings, since dev has none).
- Because `first_name` and `last_name` are listed, a name-like password still reports "first name" or "last name". Those are real fields with verbose names.

### Docs and screenshots

- `docs/user_manual/reference/about-sign-in-and-passwords.md:50`: the table row quotes **The password is too similar to the username.** Change it to the new message. L52 ("The sign-up page shows one message at a time. The **Change Password** page lists all four rules under the first field.") stays. L30 says "There are no separate usernames." Frontmatter `captured: 616dd262a`. `source_files` already includes `config/settings_base.py`.
- Screenshots in this page are `reference-about-sign-in-and-passwords-01.png` (failed sign-in) and `-02.png` (lockout). Neither shows the similarity message, so no retake is needed.
- `docs/user_manual/learner/create-an-account.md:69`: has a "too short" message screenshot (`learner-create-an-account-03.png`). It does not quote the similarity message.
- Check `docs/user_manual/learner/reset-a-password.md` and any change-password page for the quote. A grep for "too similar" found only `about-sign-in-and-passwords.md:50`.
- `docs/product/authentication.md:44` and `docs/product/security-and-data-handling.md:62` say "too similar to the user's own details". They stay accurate, so no change is needed.

## Conflicts and traps

1. `form_submit_and_exit` re-renders the page when an answer is rejected (L3962-3990). The decision says to drop invalid answers and let the learner leave, so reusing `submit_page` there unguarded gives the wrong behaviour for save-on-exit. Keep the submit-on-exit behaviour unchanged (existing tests pin it).
2. The L3933 early return for save-on-exit forms precedes `ensure_served_paper`, the declaration check and `_posted_page`. A save branch needs those guards and `require_current_run`.
3. A new endpoint is "checked" by `PresenceMiddleware`. A lapsed learner's POST would be auto-exited before saving. A new route also needs entries in the route lists in `test_course_paused.py`, `test_earlier_run.py`, `test_middleware.py:441`, `test_form_disturbance.py:240` and `test_form_quiz_time_limit.py:101`, plus a `PlayerRoute` value if used.
4. `test_save_on_exit_dialog_renders_real_view_course_item_url` (test_form_runner.py:834) asserts an `href`. The older bug it guards against (django-cotton passing a `{% url %}` tag through literally in `c-button` attributes) means any new `formaction` must use a context variable such as `{{ ... }}`, not `{% url %}` inside the tag.
5. The dialog copy for the disturbance branch ("Come back within X, or your attempt ends...") is correct as is. Check the docs at `leave-a-timed-quiz.md:57-58` do not over-correct: the timeout and sign-out ends still lose the open page.
6. Timed quiz: the plain-branch copy already promises "Your answers are saved. The time limit keeps running while you are away." After the fix this holds. The POST must not complete the sitting (unlike a time_up POST) and must still redirect to the form page that shows Continue Form.
7. The `username` property must stay: removing it could break templates and axes.
8. The `answers.md` decision says "formnovalidate"; the JS `_onSubmit` already honours it (L342).
9. Manual screenshots in `resume-a-form.md` were captured at `616dd262a`. Re-recording after the fix means a flow run with page 2 answered, and the counts in captions (3 of 9) will change.

status: ok
