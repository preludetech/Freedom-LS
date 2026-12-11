# Research: prior art for the password show/hide eye (passwords-show-hide)

## Here (the FLS repo)

No earlier attempt exists. Searches of `spec_dd/` (1. next, 2. in progress, 3. done), the templates, CSS and Python found no eye icon, reveal pattern or toggle for password fields.

- `spec_dd/3. done/2026-05-05_08:18_better-registration/research_registration_ux.md` (line 75) lists "No password visibility toggle" as a "minor annoyance" and recommends "Add show/hide toggle". The plan for that spec (`2. plan.md`, line 796) treats Alpine-based extras as "out of scope". The recommendation was never built.
- `tailwind.components.css` (line 134) styles `input[type="password"]` together with the other text-like inputs. A toggle that changes the input's `type` to `text` needs to keep this styling. Selectors on `[type="password"]` would stop matching while the password is shown.
- `freedom_ls/webhooks/forms.py` (line 181) uses `forms.PasswordInput` for the webhook secret value. This is not a field where a user types their own password, so it is out of scope. Done-spec QA notes (`2026-08-30_..._final_pre_deploy_db_structure_cleanup/qa_report.md`, line 138) record that it pre-fills the plaintext with `render_value=True`. A blanket widget change would affect it.
- `spec_dd/3. done/2026-12-06_10:06_extract_panels_framework-5-package-and-install/qa_report.md` (line 152) shows `/accounts/password/set/` using the panel shape. The account-settings password panel is a separate template path from the allauth pages.
- No feedback rule about form inputs mentions passwords.
- The `answers.md` for this spec already settles three questions: scope covers allauth, the account-settings panel and the claim page. There is one eye per field, each independent. The icon names the action: an open eye means "click to show", and a crossed or closed eye shows while the password is visible. The idea file itself describes it the other way round.

## Elsewhere

### GOV.UK (GDS): the most documented case
- GDS compared a checkbox with a button and chose a button. They already had a visually distinct checkbox style and did not want to add a new style for an existing component. The component uses a text "Show"/"Hide" button, not an icon.
- Mechanism: switch the input between `type=password` and `type=text`. Duplicating the password elsewhere was rejected as confusing.
- The button is `type="button"` so it cannot submit the form. It is hidden when JavaScript is unavailable, so sign-in never depends on it.
- It uses `aria-controls`, which not every screen reader supports, so it counts as an enhancement.
- Rejected: `aria-live` on the field to read the password aloud, because bystanders could overhear it. Adopted: a visually hidden `aria-live` message that announces only the state ("your password is shown/hidden").
- Password managers and autocomplete: the browser might save a field switched to `text` as an autocomplete suggestion. `autocomplete="off"` was rejected as inconsistent across browsers. The fix is to switch the field back to `type=password` when the form is submitted.
- The request came from users of the GOV.UK Account trial. The article reports no formal usability testing. Adding the toggle let GOV.UK Accounts drop the "confirm password" fields.
- A later GOV.UK-adjacent finding: a label that changes text on toggle was first called a WCAG failure and later retracted, but changing behaviour without warning can still fail.
- Sources:
  - https://technology.blog.gov.uk/2021/04/19/simple-things-are-complicated-making-a-show-password-option/
  - https://design-system.service.gov.uk/components/password-input
  - https://design-system.service.gov.uk/patterns/passwords
  - https://components.publishing.service.gov.uk/component-guide/password_input
  - Adopted by NHS (https://service-manual.nhs.uk/design-system/components/password-input), the ONS (https://service-manual.ons.gov.uk/design-system/components/password) and the Ministry of Justice (https://design-patterns.service.justice.gov.uk/archive/password-reveal, now archived).
  - A govuk-form-builder issue (https://redirect.github.com/x-govuk/govuk-form-builder/issues/496) shows the button needing the `hidden` attribute so it stays out of the layout when JavaScript is off.

### Browser built-in reveal (Microsoft Edge)
- Edge adds its own reveal eye to password inputs (also Alt+F8). A custom eye then shows two icons.
- Microsoft's documented fix is `input::-ms-reveal { display: none }`. Bram.us suggests keeping the custom button only where the pseudo-element is not supported, using `@supports selector(::-ms-reveal)`. Hiding the native button does not disable the Alt+F8 shortcut.
- Sources:
  - https://learn.microsoft.com/en-us/Microsoft-edge/web-platform/password-reveal
  - https://bram.us/2022/01/11/customize-the-password-hide-reveal-button-in-microsoft-edge
  - https://www.stefanjudis.com/blog/how-to-hide-microsoft-edges-password-reveal-button
  - https://textslashplain.com/2020/07/29/revealing-passwords/
  - https://microsoftedge.github.io/MSEdgeExplainers/PasswordReveal/explainer.html

### Nielsen Norman Group and the masking debate
- Nielsen (2009) argued most passwords should be shown in clear text as they are typed. Backlash followed, mostly about shoulder-surfing.
- NN/g later settled on masked by default on desktop plus a "Show password" control. The control helps users check their typing and supports memory.
- Opinion split: SitePoint argues for a button over a checkbox because the user initiates an action. Some commenters say it adds confusion for mainstream users.
- Sources:
  - https://www.nngroup.com/articles/stop-password-masking/
  - https://www.sitepoint.com/better-passwords-2-show-password/
  - https://cxl.com/blog/password-ux/
  - https://www.schneier.com/blog/archives/2009/07/the_pros_and_co.html

### Django and django-allauth
- No django-allauth issue or discussion about a built-in reveal toggle turned up in search. I did not browse the allauth tracker directly, so that is not proven. Allauth leaves the widget to the project: its forms use `PasswordField`, which subclasses `forms.CharField` with `PasswordInput`. The usual route is overriding templates or the widget in the project.
- There is no Django core ticket for a reveal option on `PasswordInput` in what I found. The community answer is a third-party widget or a few lines of JavaScript.
- Third-party package: `django-password-eye` (https://pypi.org/project/django-password-eye/1.0.4/) adds a Font Awesome eye through a custom field and widget. Its Font Awesome dependency would clash with FLS's icon conventions.
- Tutorials (all are the same JS `type` swap): https://dev.to/httperror500/django-toggle-password-visibility-with-a-button-using-crispy-forms-25aj and https://csestack.org/?p=8371.
- WordPress core added the toggle (ticket https://core.trac.wordpress.org/ticket/62147). It cites GOV.UK for resetting the field to hidden on submit.
- Accessibility tooling treats the missing toggle as an issue: https://www.browserstack.com/docs/accessibility/rules/a11y-engine/5.5/show-password.
- Password manager interplay (1Password forum): https://1password.community/discussion/comment/134875.

## Outcomes and lessons for this spec
1. The toggle itself is not controversial. GOV.UK, NHS, ONS and WordPress adopted it. I found no report of a product removing it.
2. The pitfalls are all in the details:
   - **Duplicate eye in Edge.** Hide `::-ms-reveal`, or the field shows two eyes.
   - **Accidental form submit.** The button must be `type="button"`.
   - **Browser saving the revealed text.** Reset the field to `password` on submit.
   - **Screen readers.** Use `aria-controls`, an accessible name that says what the click does, and a polite state announcement. Never read the password aloud.
   - **No JavaScript.** The button should be hidden and the field must still work.
   - **Styling.** FLS styles `input[type="password"]` in `tailwind.components.css`, so the shown state needs the same styling.
3. Icon versus text: GOV.UK uses text. The idea asks for an icon, which is common but needs an accessible name. Answer 3 (the icon names the action) matches the accessible-name guidance. It is the reverse of the idea's "closed/open eye" wording, so the spec should say so explicitly.
4. One eye per field: GOV.UK lets the confirm field have its own toggle. Dropping "confirm password" is a separate decision they made, which is out of scope here.
5. Widget scope: a global `PasswordInput` change would also hit the webhook secret field. The toggle should be opt-in or limited to the user-password fields.

status: ok
