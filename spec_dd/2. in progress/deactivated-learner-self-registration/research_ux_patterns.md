# Research: UX patterns for refusing a deactivated learner's self-registration

## Summary

Recommendation: keep the sign-up button enabled. When the learner follows it, redirect to `course_detail` and show a warning `<c-callout>` in the sign-up panel with the settled sentence. This is the pattern FLS already uses for an ended course access. Do not disable the button. Only add a before-the-click notice if the view can know the learner is deactivated for every organisation the course is open to. The "Your access through <organisation> is paused" wording is itself a notice that works either way.

## How FLS shows this today

- The sign-up button is `<c-button href="{{ start_url }}">{{ cta_label }}</c-button>` in `freedom_ls/learner_interface/templates/learner_interface/course_detail.html` (lines 84-92). `start_url` is `initiate_course_access`. The click is a plain GET to that URL, not an HTMX swap.
- `initiate_course_access` (`learner_interface/views.py`, about line 1451) refuses by redirect. If `decision.can_self_register` is false, it redirects to the backend's `cta_url`, or else to `course_detail`. It also redirects to `course_detail` for coming-soon courses and for courses not open to the organisation. None of these refusals shows a message. A deactivated learner currently falls through to `self_register`, which reactivates them (see the comment at about line 1494).
- The same panel already has a refusal callout. When `access_ended_at` is set, it renders `<c-callout tone="warning">Your access to this course ended on {date}. Your progress is saved. Ask your educator to restore it.</c-callout>` in place of the CTA. This is the closest precedent. It is shown before the click, replaces the button, and names a contact route ("your educator").
- `freedom_ls/base/templates/cotton/callout.html` adds `role="alert"` only for `tone="error"` and `role="status"` for `tone="success"`. A `warning` callout has no live-region role.
- The views use the Django messages framework for redirect-after-action notices. `messages.warning` is used for a locked item, with the first line as the callout title and an `extra_tags` marker. `messages.success` is used for pause. `messages.error` is used elsewhere.
- Staff dialog: `educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html`. Its third paragraph, `{% if on_default_organisation %}<p>If they self-register for an open course, they are reactivated.</p>{% endif %}`, is the sentence to drop. Check whether `on_default_organisation` is still used elsewhere in the action's context. If not, it is dead context.

## Brand voice rules that apply (`.claude/skills/brand-guidelines/voice.md`)

- Error messages are "human, brief, helpful. Name the problem, suggest the fix, leave blame out." They end on a full stop.
- Principle 5: bad news uses the plain word a person would say out loud, never a softened one that could read as "not yet". "Paused" is the settled word and is already the learner-facing term elsewhere (`course-paused-note`). The risk is that "paused" sounds temporary and automatic. The following sentence, "Contact them to restore it", fixes that by saying a person must act.
- A disabled action shows its reason beside the control, and the control names it with `aria-describedby`. A required field is not a reason to disable.
- A confirm dialog states what is true now and what the action changes. Every sentence in it must hold after the action. The self-registration sentence is false after this spec, so it must go. Do not replace it with a new sentence about self-registration. The dialog already says the person "loses access" and that records are "kept and return when you reactivate them", which is complete.
- A dialog says each thing once.
- A copy gap: "Contact them" has no route. The sentence names the organisation but gives no email or link. Check whether the Organisation model or the Site has a contact email before promising one. If it does not, the copy as settled is enough. Do not build functionality that wasn't requested.

## Patterns for telling a suspended member they cannot self-enrol

| Pattern | Used by | Fits here? |
|---|---|---|
| Inline callout in the CTA panel, replacing or sitting beside the button | FLS ended-access callout | Best fit. It is persistent, sits next to the action, and can carry a contact route. |
| Flash message (Django messages) after redirect | FLS locked-item warning | Acceptable if the button must stay as it is. It is transient and can be missed or dismissed. It also shows on the next page that renders messages, so it needs a landing page that does. `course_detail` would have to render it near the panel. |
| Disabled button with explanation | brand voice rule above | Works only if the state is known at render time. Disabled controls are weak signals and often unexplained (Roselli). A disabled link is also not a native thing: an `<a>` needs `aria-disabled` and a click guard. |
| Hide the course | idea.md option | Rejected by the answers. A learner who cannot find the course will assume it has gone. |
| Generic 403 or error page | none | Too harsh for a state the learner can fix by contacting staff. |

## Before the click or after

- After the click only is the simplest and matches the settled answer ("clicking sign up shows..."). The server is the one place that decides, and the chokepoint stays correct even for stale pages or direct URLs.
- Before the click is better UX because the learner is not offered an action that will fail. Show a warning callout in place of the button, as the ended-access branch does. The course page can be rendered for a learner who is deactivated in every organisation the course is open to.
- The multi-organisation answer complicates the pre-click version. A learner deactivated in one organisation but active in another can still sign up, so the page should only show the refusal when no active route exists. That is the same test the view needs anyway, so a single helper or decision flag (for example on the access decision) can serve both. Keep the server-side refusal regardless. The pre-click state is an enhancement, not a replacement.
- If scope stays small, ship after-click only. A pre-click callout can be listed as a follow-up.

## Accessibility

- MDN: `role="alert"` is for content that is dynamically displayed after user interaction, "should not be used on HTML that the user hasn't interacted with", and is intrusive, so use it sparingly. `role="status"` or `aria-live="polite"` suits less urgent changes. The element must already exist and be updated for the announcement to fire. A pre-populated element injected into the page is often not announced.
- Applied here:
  - After a full-page redirect, a screen reader announces nothing from a live-region role on load. The reliable cue is page structure. Place the callout at the top of the sign-up panel, or move focus to it (`tabindex="-1"`). The GOV.UK error summary moves keyboard focus to the summary for the same reason, and the page title is a second cue.
  - Do not add `role="alert"` to a callout that is present on page load, such as the pre-click callout. Plain text in the panel is right, and `warning` already carries none.
  - If the refusal were an HTMX swap, use an empty `role="status"` or `role="alert"` container present at load and fill it on response. Return 422 for the HTMX validation case, as the project's convention says.
  - Do not rely on colour alone. The callout has text, and it can carry an icon.
- Disabled-button guidance: if a button must be disabled, give the reason in text beside it and link it with `aria-describedby`. Prefer `aria-disabled="true"` so the control stays focusable and its explanation can be reached by keyboard. A natively disabled button drops out of the tab order, so the reason is invisible to a keyboard user.

## How staff deactivate dialogs explain consequences

Common pattern in admin consoles: the dialog names the person, states what they lose now, states what is kept, and states how to reverse it. Examples are the GitHub, Slack and Google Workspace member-suspension dialogs. FLS's dialog already does the first three: "{name} loses access to this organisation's courses." and "Their cohorts, registrations and progress are kept and return when you reactivate them." After dropping the self-registration line, the "how to reverse it" part is implied by "when you reactivate them". No new sentence is needed. The voice rule that every sentence holds after the action applies. Do not add "They cannot sign themselves up again", which is true but would be a second statement of the first line.

## Suggested copy

- Learner (settled): "Your access through {organisation} is paused. Contact them to restore it."
  - "them" has no clear antecedent if more than one organisation name is shown. Keep it to the one organisation the refusal concerns. The pre-click and after-click copy should be identical.
  - If the learner is deactivated in more than one organisation, name the organisation the course is open through, or fall back to one sentence per organisation.
- Staff dialog body after the change:
  - "{name} loses access to this organisation's courses."
  - "Their cohorts, registrations and progress are kept and return when you reactivate them."

## Risks

- Redirect loops: refusing to `course_detail` is safe (the course page does not redirect back). Do not refuse to `course_home` (see the comment at line 1918).
- Messages framework: the flash is consumed on the first render. If `course_detail` does not render messages in the panel, the learner sees nothing. This is the main argument for the inline callout over a flash.
- Reactivation signal: the existing comment ("re-registering is a live signal of re-association") is wrong after this change and must be rewritten with the code change.
- A staff notification when a deactivated learner tries (an open question in idea.md) is not a UX pattern issue. Leave it out unless asked.

## Sources

- MDN, ARIA alert role: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role
- GOV.UK Design System, error summary (focus, `role="alert"`, wording): https://design-system.service.gov.uk/components/error-summary/
- Adrian Roselli, "Don't Disable Form Controls": https://adrianroselli.com/2024/02/dont-disable-form-controls.html
- Repo: `freedom_ls/learner_interface/templates/learner_interface/course_detail.html`, `freedom_ls/learner_interface/views.py` (`initiate_course_access`), `freedom_ls/base/templates/cotton/callout.html`, `freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html`, `.claude/skills/brand-guidelines/voice.md`

The GitHub, Slack and Google Workspace dialog examples above are from general knowledge and were not fetched.

status: ok
