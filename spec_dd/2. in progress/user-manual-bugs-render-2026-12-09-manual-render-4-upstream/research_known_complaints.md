# Research: known complaints (manual-render-4 bugs)

Evidence is thin for some areas. Items marked (general knowledge) were not confirmed by a source.

## 1. Group-level staff granting extra quiz attempts

- Moodle has separate user and group overrides. A user override beats group overrides. With several group overrides, the most generous value wins, including the most attempts. Overrides are managed per quiz, one group at a time. https://docs.moodle.org/503/en/Quiz_overrides
- Group-scoped staff visibility is a recurring Moodle complaint. Non-editing teachers in separate-groups mode miss the group selector, or see the wrong users, depending on `moodle/site:accessallgroups`. https://moodle.org/mod/forum/discuss.php?d=467901
- The override permission is its own capability (`mod/quiz:manageoverrides`), not granted to non-editing teachers by default (general knowledge). So a teacher who can see a learner often can't act on them.
- Implication:
  - Check the permission against the learner or registration object, not the organisation. Both an organisation-level role and a cohort-level role must pass.
  - Test that a cohort admin of another cohort still cannot grant attempts. Test the same for a learner in no cohort.
  - Test that the action stays hidden and the POST is refused (403) for a user who only holds the role on a different cohort. Hiding the button is not enough.
  - Reuse the same permission that gates "change course registration", so the two cannot drift apart.

## 2. Session timeout warnings

- WCAG 2.2.1 Timing Adjustable (Level A) says to warn before time expires. The user needs at least 20 seconds and a simple action to extend, and may extend at least ten times. https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html
- Sources advise more than 20 seconds where the dialog is complex. https://github.com/alphagov/guide-to-wcag/wiki/2.2.1 and https://digitalaccessibility.nyu.edu/testing/sc221.html
- Announce the warning with `role="alert"` or `aria-live="assertive"` and give an extend button. https://dash.uga.edu/accessibility-techniques/time-limits/
- GOV.UK/DWP's session timeout pattern covers warning content and accessibility behaviour. https://design-system.dwp.gov.uk/patterns/manage-a-session-timeout/accessibility
- CSUN advises that focus returns to where the user was once the dialog closes. https://www.csun.edu/universal-design-center/web-and-mobile/web-accessibility-criteria/timed-response (best practice, not part of 2.2.1).
- Common complaints (general knowledge):
  - The warning appears while the user is reading, with no activity to reset it.
  - It re-lays out or covers the page.
  - Focus is lost, or it lands on the page behind.
  - A short fixed countdown is not announced to screen readers.
- Implication:
  - The warning must not change page layout. The outline stays a narrow column, which points to a CSS or `<dialog>` modal issue rather than a content issue.
  - Add a test or Playwright check at 1280x800. Compare outline width and content visibility before and after the warning opens.
  - Move focus into the dialog on open, trap it, and restore it to the previous element on dismissal.
  - Keep the 20-second minimum. Confirm that "Stay active" resets the timer.

## 3. Django admin and UI wording

- Django appends "s" to the model name for the plural. Irregular plurals ("Policys") are wontfix upstream, so each model sets `verbose_name_plural` itself. https://code.djangoproject.com/ticket/29326 and https://testdriven.io/tips/0a618266-3339-44bd-9cbf-39939dd857ab/
- Two groups with the same name come from two apps sharing an AppConfig `verbose_name` (here, accounts and allauth's `account`). Django's admin index groups by app, so the fix is a custom AppConfig `verbose_name` (unconfirmed by search; general Django behaviour). This matches the answer already chosen.
- "None" leaking into a UI comes from rendering a null value in a template. The usual fix is `|default:"-"` or `default_if_none`, or a property that returns display text. (general knowledge)
- Code names in admin come from rendering raw dict keys or enum values. Use the same label source the forms use. (general knowledge)
- Implication:
  - Set `verbose_name_plural = "Site signup policies"` explicitly, and check other models for the same "-ys" plural.
  - Set the allauth AppConfig `verbose_name` and assert there is exactly one "Accounts" group on the admin index.
  - Show a dash for a null pass mark (answer chosen). Add a test that the rendered cell contains no literal "None".
  - Add a test that the deadline policy display uses form labels, not code names. Reuse the form's label mapping instead of a second list.

status: ok
