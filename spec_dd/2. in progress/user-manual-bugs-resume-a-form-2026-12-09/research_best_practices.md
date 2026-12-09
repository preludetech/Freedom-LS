# Research: best practices

## Part 1. Save-and-exit in multi-page forms and assessments

Sources for the web-sourced points are listed at the end. Points marked (general) are established
engineering practice, not quoted from one page.

- **State-changing exit is a POST.** (general, HTTP semantics, RFC 9110: GET is "safe", must not change
  state.) A "Leave and save" that persists answers must be a `<button type="submit" formaction=...>`
  inside the page's own `<form>`, so the browser sends the current field values. A link cannot do that.
  This matches the decided fix.
- **CSRF.** The form carries `{% csrf_token %}` as normal; the project already sets the HTMX header
  globally. Do not exempt the endpoint. Because it is a POST, a cross-site link cannot trigger a save.
- **Save partial and invalid input; do not block exit.** (general) Draft/save-and-return patterns (GOV.UK
  "save and come back later", most assessment platforms) treat save-for-later as distinct from
  submit-for-validation: no validation gate, store what was entered, tell the user what happened.
  Use `formnovalidate` on the exit button so HTML5 constraint validation does not stop the submit.
  Server side, run field cleaning per question, keep answers that clean, drop ones that don't, and
  never return 4xx that traps the learner. This matches the decided answer. A partly-saved page should
  be reflected honestly (see copy).
- **Idempotency and double submit.** Saving the same page's answers twice should give the same stored
  state: upsert per question/attempt rather than create. Disable the button on submit (or `hx-disabled-elt`
  / `data-` lock) and redirect after POST (Post/Redirect/Get) so refresh or back does not resubmit. Last
  write wins is acceptable for one learner on one attempt; guard against stale writes only if two tabs are a
  real case.
- **Do not overwrite with blanks.** If a page has questions the learner never touched, an empty value
  should not erase an earlier saved answer unless the learner cleared it deliberately. Decide this
  explicitly in the spec (clearing vs untouched look the same in a POST).
- **Timed exams.** (general) Saving must not stop or restart the clock; the server's deadline stays
  authoritative. If time has already expired when the save arrives, accept or reject by the same rule the
  normal Next/submit uses, and say so. The timed dialog says "Your answers are saved", so the same endpoint
  and the same behaviour must back that sentence. Leaving a timed attempt normally does not pause the timer;
  say that in the dialog if true.
- **Dialog accessibility (W3C APG).** Focus moves into the dialog on open and returns to the opener on close;
  Tab is trapped; Escape closes; a visible cancel/close control exists. For a confirmation, `role="alertdialog"`
  with `aria-labelledby`/`aria-describedby` is the pattern; focus the least destructive action (here
  "Stay"/"Continue test") when the step is hard to undo. The native `<dialog>` with `showModal()` provides
  trap, Escape and inert background for free.
- **Honest copy.** Say what is saved and what is not. After the fix, "Your answers are saved" is true for
  valid answers only, so either say "Answers that are complete and valid are saved; any answer that can't be
  saved is left out" or show a short post-exit message listing how many answers were saved/dropped. Never
  promise "progress saved" from a link that posts nothing (this is the original bug). Update the manual page
  (`learner/resume-a-form.md`) which currently tells learners to press Next first.

## Part 2. UserAttributeSimilarityValidator on an email-login site

Django docs (see links):

- `user_attributes` defaults to `('username', 'first_name', 'last_name', 'email')`; attributes the user
  model lacks are ignored. Setting `OPTIONS: {"user_attributes": ("email", ...)}` narrows what is compared
  but does not change the message.
- The error is `"The password is too similar to the <user_attribute>."` where `<user_attribute>` comes from
  the attribute's `verbose_name` (Django 5.2 added `get_error_message()`; 6.x keeps it). So the cheapest fix
  for the reported symptom is to check why the message says "username": the validator uses
  `user._meta.get_field(attribute_name).verbose_name`. If the custom User defines a `username` field (or
  AbstractUser inherited one) its verbose name "username" is used even if unused. Options, in order of
  preference:
  1. Remove `username` from `user_attributes` (and keep `email`), and set `email`'s `verbose_name` to
     "email address" (or "Email" to match the UI). Then a similar-to-email password reads "too similar to the
     email address". Check this actually fires: the validator also compares the part before `@` of an email,
     so `kim.ndlovu@exa` is caught via the email attribute.
  2. If the message still names username (inherited field retained, or the validator is matched on a
     different attribute), subclass the validator and override `get_error_message()` /
     `validate()` to raise `ValidationError` with project copy, code `password_too_similar`, and register the
     subclass in `AUTH_PASSWORD_VALIDATORS`. Custom validators need only `validate(password, user=None)` and
     `get_help_text()`, must tolerate `user=None`, and all constructor args need defaults.
  3. Translation override is a poor fit (it changes a global string).
- Validators run in the sign-up/reset/change forms and management commands, not at model level; the
  sign-up form must pass an unsaved user instance with `email` set (Django's `UserCreationForm` does this in
  `_post_clean`). Test the sign-up path, since the user object is built from form data.
- Do not duplicate: reuse one validator class across the three flows (settings-driven, so they all change
  together).

Password error copy guidance:

- **NIST SP 800-63B(-4) §3.1.1:** length is the main rule (15 chars single-factor, 8 with MFA; allow 64+); no
  composition rules; check against a blocklist that may include context-specific terms such as the service
  name or username; when a password is rejected the verifier must tell the subscriber why and should offer
  guidance on choosing a strong password. So a specific reason ("too similar to your email address") is
  required practice, and the wrong noun is a defect.
- **OWASP Authentication Cheat Sheet:** prefer length plus breached-password blocklist to complexity; allow
  paste and password managers. Generic messages are for login/recovery/registration account-existence
  outcomes (enumeration), not for password-strength feedback; the similarity message reveals only the
  learner's own input, so it is fine to be specific.
- Copy: name the field as the page labels it ("email address"), say what to do ("Choose a password that
  doesn't contain your email address"), and avoid echoing the attribute value back into the page.

## Open points for the spec

- Explicit rule for untouched vs cleared answers on exit-save.
- Whether the timed-quiz dialog and the non-timed dialog share one endpoint and one test matrix.
- Whether the similarity fix is `verbose_name`/`user_attributes` only or needs a subclass (verify what the
  User model exposes: a `username` field would explain the wording).
- Reword dialog copy to match what is actually saved.

## Sources

- https://docs.djangoproject.com/en/5.2/topics/auth/passwords/
- https://pages.nist.gov/800-63-4/sp800-63b.html
- https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- https://www.rfc-editor.org/rfc/rfc9110 (safe methods)

status: ok
