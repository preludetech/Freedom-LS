# UX patterns research: organisation settings in the educator interface

Scope: logos (light, dark, square profile), short bio, and messaging settings at organisation, cohort, learner and course registration level, each with an inherited value, its source, per-setting override and "use default".

## 1. What the project already says (fit constraints)

Read from `claude_plugins/fls-dev/skills/{educator-interface,panel-framework,file-storage}`, `.claude/skills/brand-guidelines/{visual,voice}.md`.

- **Placement.** A control sits beside the thing it changes. A Settings tab is "the last resort", for actions with no home. Cohort Settings tab = Name, Staff, Status panels; learner Settings tab = Name, Account panels. So messaging settings for a cohort or learner belong as a new panel on that record's Settings tab (a `PanelStack`); an organisation-level area is the home for logos, bio and org messaging. Course registration level: put it on the registration's own row/quick view/page, not a far-away settings page (educator-interface Placement table).
- **Save model already in use.** "Name" panel = field in the card with **Save in the card footer**. Invariant `test_panel_form_buttons.py` fails on any submit button rendered inside `panel_body`, so Save goes in the footer. One card = one form = one footer Save. This matches Primer and GitLab's explicit-save default (section 3).
- **Panels, not boxes.** Group within a panel = a section with its own heading, never a card in a card. Items separated by space, not a box around each. A group of settings in a card stands as rows with no border/fill per row (visual.md principle 3). `assert_canvas_holds_only_boxes` requires everything on the canvas to be in a `[data-panel-box]`.
- **Feedback.** Out-of-band toast from `partials/messages.html` is the message for HTMX responses; no extra framework error. Validation errors from HTMX return 422. Non-field form errors = `<c-panel-callout tone="error">` above the form; field errors stay beside the field. Only the callout and the field-error partial may draw `role="alert"`, `text-error`, `bg-error/`, `bg-warning/` (invariant `test_only_the_callout_and_the_field_error_draw_an_alert`). Use `<c-panel-callout>`, never `<c-callout>`/`<c-admonition>` in educator templates.
- **Badges/chips.** State of a record = `<c-panel-status-badge tone=…>` (success/warning/error/info/muted). A label that is not a status = `<c-chip>`. "Inherited from Site" is a source label, not a status: use a muted chip or muted text, not a coloured status badge. Overridden could be a `primary` chip. Do not rely on colour alone.
- **Buttons.** Text action ("Edit", "Change", "Use default") = `<c-button variant="link">`; icon-only buttons centre the icon in a flex box; one-line labels down to 375px; verb+noun labels; two buttons in a row never share a bare verb ("Use default for Welcome email"). Destructive/irreversible = `variant="error"`, in the opening button and the confirm. Each repeated-label button's accessible name names its item (panel-framework skill: "Deactivate Organisation admin").
- **Disabled controls** show their reason beside the control and name it with `aria-describedby`; a required field is not a reason to disable (voice.md).
- **Confirm dialogs** state what is true now and what changes (before and after), every sentence true after the action, "you" when the person acts on themselves, final button "Confirm" or names the change. Removing a logo and "use default" on a setting should read this way.
- **Placement of Add/Create** actions is the header, not the footer (`add_actions_not_in_header`). Upload is not an "Add" label, but keep a logo's "Upload logo" in the field's own row, not the footer.
- **Voice.** Plain outcomes; "a label names what the thing is"; the brand terminology table prefers "extend" over "customise" for FLS's own product copy. For UI labels use the plain words "Override" and "Use default" (the user's wording in the idea), not "Customise". Dates via `<c-date>`/`<c-datetime>`. Product name `FreedomLS`.
- **File storage.** Logos are in the `public` alias, key `organisations/{pk}{ext}`, overwrite at a stable key; `Organisation.save()` deletes the superseded object when the extension changes (`file-storage` skill). A UI for logos must go through the model's save, and "remove" must delete the stored object. Three logo slots (light, dark, square) need either stable keys per slot or the same supersede/delete handling, and must stay in a prefix not shared with another alias. Cache is `max-age=86400`, so a replaced logo may show stale in another tab for up to a day; the preview should come from the just-saved URL and the page copy should not promise instant propagation.
- **Existing precedent for image upload.** `accounts/tests/playwright/test_profile_picture_flow.py` and allauth management pages "draw each form as a card with its buttons in the footer, the toggle beside the `<h1>`". The profile-picture flow is the in-repo model for upload card layout; reuse it before inventing one.
- **Component conventions.** Alpine is available (`alpine-components.js`); HTMX 2.x. Icons through `<c-icon>` single-colour outline. A long list in a block scrolls in its own region (not likely relevant here).

## 2. Settings page layout and grouping

- **Shopify Polaris app settings layout:** group related settings in cards, stack all groups vertically, a heading per group, include a description only when it helps. Current Shopify settings template: `s-section` per group with heading and a short subheading saying what the group controls. Legacy two-column "annotated section" (description left, controls right) is the older form. https://polaris.shopify.com/patterns/app-settings-layout , https://shopify.dev/docs/api/app-home/patterns/templates/settings , https://github.com/Shopify/polaris/discussions/8217
- **GitLab Pajamas settings management:** group options where users expect them; keep placement consistent across Admin, group, project and user settings; decide up front whether a setting is a default or enforced; if a child cannot change an inherited value, show it disabled with an explanation of why; explain role or dependency restrictions in the UI. https://design.gitlab.com/patterns/settings-management
- **Fit for FLS:** one panel per concern, a section heading per concern, one footer Save per panel. Suggested organisation page groups: "Logos" (three slots as sections inside one panel), "About" (bio), "Messaging" (the inheritable settings). The same "Messaging" panel component should be reused at cohort, learner and registration level so the layout is identical at every level (visual.md principle 6: one kind of thing, one look).
- Keep descriptions short and under the label; muted `text-muted text-sm` help text. A list page opens with its heading, not an explanatory paragraph (voice.md); same instinct for settings: a one-line help under a group heading at most.

## 3. Save model: autosave vs form submit

- **GitHub Primer:** default to explicit save for forms; do not mix explicit and automatic save in one form, or across forms on one page. Explicit for text inputs, checkbox groups, radio groups, native selects. Automatic only for imperative controls (toggle switches, segmented controls, non-native single selects outside a saved form). Autosaved state must be obvious and not only visual. One save button per form. Keep Save enabled even when the form is invalid or unchanged. Save primary for a page-wide save, secondary for one section. Confirm before destructive changes and offer undo where possible. Stay-on-page feedback = inline message; redirect = banner. On save failure keep user data and explain. https://primer.style/product/ui-patterns/saving/
- **GitLab Pajamas:** default to manual saving. Auto-save only per input, never whole forms, and never for privacy/security/financial data. If autosave: "Saving…" then "Change saved" inline next to the change (not a toast); failure = persistent inline alert with retry; undo as persistent inline control. Typed input saves on blur and 3 s after the last keypress; clicks save immediately. Unsaved-changes modal on leave for manual forms. https://design.gitlab.com/patterns/saving-and-feedback
- **Shopify:** current settings template uses a Save Bar (`data-save-bar`) showing Save and Discard when the form has unsaved changes. https://shopify.dev/docs/api/app-home/patterns/templates/settings

**Recommendation for FLS (consistent with the existing Name panel and invariant):** explicit save, one panel = one form = one footer Save (and Cancel/Discard if the panel is dirty). Do not mix per-field autosave in the same page. Rationale: the messaging settings include a many-fields override model where the inherit/override state and the value must save together; autosaving a toggle that flips "override" would write a half-defined override. Logo upload is the one place for an immediate action (upload or remove is a discrete, self-contained operation with its own confirm/feedback), and it is acceptable as its own HTMX action per slot provided it sits in its own panel/form and is not mixed with the bio form's Save. If mixing is unavoidable, make logos one panel with per-slot actions, and the bio another panel with its own footer Save.
- Open question for the spec: whether "Use default" is an immediate action (own confirm, then saves) or only a form-state change committed by the panel Save. Primer's rule not to mix suggests making it a form-state change (value field reverts to inherited and goes read-only, committed on Save), with an immediate-save variant only for per-slot logo remove. Pajamas calls out an in-context "Undo". A form-state change is itself undoable by Cancel before Save.

## 4. Inherited vs overridden indicators

Pattern across systems: a per-field source indicator, a visible differing state when overridden, and a one-click revert that appears only when overridden.

- **Unity Editor design system, Inheritance:** an inherited value needs no heavy signifier; add one only if it does not clutter. Explain on interaction (tooltip) and the tooltip names the value's source. Mark overridden values (an override bar; the property label is bold). Do not use the override marker to mean "this line is different" outside real inheritance. Offer revert in context, and a consolidated overrides view at the object level. A locked property shows a lock icon, is disabled and says where the lock comes from. https://unityeditordesignsystem.unity.com/patterns/inheritance
- **Genesys Cloud inherited settings:** inherited shows a chain-link icon; overriding switches to a broken link; reverting restores inheritance. https://help.genesys.cloud/articles/inherited-settings/
- **Google Ad Manager overrides:** an "Override" icon grey when the value matches the parent, orange when it differs, "Clear override" reverts. https://support.google.com/admanager/answer/9697602
- **Optimizely "Restore default":** control appears only on settings that differ from the default. https://support.optimizely.com/hc/en-us/articles/4413199993997-Restore-setting-defaults
- **GitLab:** an inherited, non-editable child value is shown disabled with explanatory popover. https://design.gitlab.com/patterns/settings-management

**Pattern for FLS (rule-set):**
1. Each setting row shows: label; the effective value; a muted source line directly under or beside it: "Inherited from Site" / "Inherited from organisation (Acme)" / "Inherited from cohort (Cohort A)" / "Set on this cohort". Source text must name the level and, where there are several of that level, the record. Link the source name to the record's own settings when the viewer may open it (person-link rule in visual.md: names are links).
2. State is carried by text, not colour alone: "Inherited from X" muted vs "Overridden" (chip `primary`, or a bold label as in Unity). Text plus an icon is fine; colour or icon alone is not (visual.md says a result is never shown by an icon alone; same applies to an inherited/overridden state; WCAG 1.4.1).
3. Inherited rows show the inherited value read-only (plain text, not a disabled control that "looks editable", same reasoning as the submitted-answers rule), with an "Override" link button. Overridden rows show an editable control and a "Use default" link button naming the inherited value and source: "Use default (Site: On)". Show the value that will apply after reset; this is the "show the default value" requirement in the idea.
4. Show the "Use default" control only on overridden rows. Where the level has nothing above it to inherit from (the Site itself), no source line and no control.
5. Tell the user what a change will do to levels below ("Cohort A and 3 learners override this and are not affected"): Unity's consolidated overrides view suggests a "N overrides below" count linking to the list. Treat as an optional follow-up, not required for the first version.

## 5. Override and reset controls: toggle vs link vs icon

| Control | Used by | Pros | Cons for FLS |
|---|---|---|---|
| Per-setting toggle "Override" (switch) that enables the field | Genesys chain-link; Material-style "use default" switches | State visible and reversible in one control; maps to a boolean `use_default`/`override` | A switch is an imperative control (Primer: autosaves) next to a declarative field that is explicit-save: mixed model. Use a checkbox ("Use default") rather than a switch if kept inside a form, so it follows form rules |
| Text link button "Override" / "Use default" | Google "Clear override", Optimizely "Restore default" | Labelled, translatable, 44px target, fits `<c-button variant="link">`, easy to name per item for accessibility | Needs layout space on narrow screens |
| Revert icon (undo arrow) only | Unity, IDE settings editors | Compact | Icon-only is easy to miss and fails "obvious over clever"; must have a tooltip and an accessible name; hit area 44px (`test_touch_targets`) |

Recommended: text link buttons (`<c-button variant="link">`), "Override" on inherited rows and "Use default" on overridden rows, both with an accessible name that names the setting ("Override welcome email", "Use default for welcome email"), consistent with the project rule that repeated labels name their item. Optionally add a revert icon beside the label in a dense table form, but never icon-only without text on first use.
- Avoid a destructive (red) style for "Use default": it is reversible until Save and is not data loss. A confirm is only worth it when the override carries content that is hard to recreate (e.g. a long custom message body). If immediate-save, say what is true before and after ("Cohort A uses 'Welcome to the course'. After this it uses the Site value, 'Welcome'.").
- A disabled/locked state (the parent forbids override) follows Pajamas: show the value, disabled or read-only, with the reason beside it.

## 6. Boolean vs multi-choice settings with inheritance

Inheritance adds a third state to a boolean: "inherit". Common treatments:
- **Boolean:** a tri-state is usually rendered as radio group or select with "Use default (Yes)", "Yes", "No", or, better here, the two-step model above: inherited (read-only "On, inherited from Site" plus Override) then, once overridden, a Yes/No radio pair or a checkbox. Prefer radio buttons "Send / Don't send" over a bare checkbox for settings whose off state needs a name, and name the effective value on the inherited row so people see what "default" means without opening anything.
- **Multi-choice (select/radios/checkbox group):** the inherited row shows the chosen option's label; Override swaps in the control pre-set to the inherited value (so overriding starts from the default, not from blank); Use default reverts the control and removes the override. Primer says radios and checkbox groups are declarative controls, so they save with the form.
- **A "null means inherit" model must not be confused with "blank text"**: for text settings (a message subject) an empty overridden value is different from inheriting. The UI must make this explicit: either disallow empty override or label it ("Send no message"). Otherwise "Use default" and "clear the field" read as the same action. This is a spec decision to record.
- Keep one display for every level so a learner-level page looks like a cohort-level page.
- Inheritance chain wording: when an intermediate level has its own override, the source line names the nearest level that sets it, not Site ("Inherited from cohort Cohort A"), because that is where the value comes from. Optionally show the next level up on tooltip.

## 7. Image upload with preview (logos)

Pattern from product help and design guidance (search results; no single standard):
- Separate **light-background** and **dark-background** logo slots, each previewed on the matching background. Google Publisher Center and Knack offer separate light/dark versions; Atlassian community notes a transparent background alone is not enough, a logo must read on both. https://support.google.com/news/publisher-center/answer/9545397 , https://docs.knack.com/docs/managing-your-brand-assets-in-the-theme-builder , https://community.atlassian.com/forums/Jira-articles/How-to-Upload-A-Logo-To-Work-in-Both-Light-and-Dark-Mode-In-Jira/ba-p/2557970
- State format, size and aspect guidance next to the control: prefer SVG (scalable), PNG with a transparent background as fallback, JPEG lacks transparency. Typical limits: square logo 1000x1000 recommended, 512x512 minimum (Google Publisher Center); rectangular logo no wider than 2:1 (Google Merchant Center); 300x120 / 2.5:1 / max 2 MB (Docupath); hard cap with a plain error message "PNG dimensions must not exceed 200x60 px" while SVG is exempt (Prowler). https://support.google.com/merchants/answer/7059936 , https://intercom.help/docupath/en/articles/15810087-branding-and-customization-white-labelling , https://docs.prowler.com/user-guide/tutorials/prowler-for-msps-branding , https://blog.hubspot.com/website/logo-size
- Show a **live preview** (placement preview: the logo as it will appear in a header / on a dark band / as a circle or rounded square for the profile logo) before and after saving (Prowler placement preview, Knack Theme Preview).
- **Missing slot behaviour:** say what is shown when a slot is empty ("Falls back to the light logo", or the Site's logo, or the organisation name as text). This is the same inheritance idea: a logo slot can be "Inherited from Site" with the inherited logo previewed and an "Upload logo" link, which keeps logos and messaging in one mental model. The idea only requires inheritance for messaging; decide if logos fall back to a Site default.
- **Crop and aspect guidance:** for a square profile logo, either (a) accept only a square or near-square image and show a centred crop preview with the mask shape (circle/rounded square) applied, or (b) provide a client crop step. A crop UI is substantial JS (cropper library, Alpine wiring) and the project rule is "Don't build functionality that is not explicitly requested": the minimum is clear guidance text plus validation (min dimensions, max file size, aspect ratio range) with a preview showing how it will be masked. Record "crop tool" as an optional extension, not first version.
- **Validation:** server-validate type (SVG needs sanitising since the file is served anonymously from the public bucket; confirm the project decision on SVG; the `file-storage` skill lists four allowed extensions), size and dimensions. Return 422 with a field error; keep the form state. Use the Prowler-style plain message: name the limit and the fix ("This image is 1200 px wide. Upload an image up to 800 px wide, or an SVG.").
- **Remove image:** a link-style "Remove logo" next to "Replace logo" on a slot that has an image, with a confirm that states before and after ("Remove the dark-background logo? Learners will see the light-background logo on dark pages instead." Every sentence true after the action). Removal is irreversible for the file (the stored object is deleted), so the opening button and the confirm button use `variant="error"` per the brand rule. Do not show Remove on an empty slot.
- **Placeholders and file inputs:** a visible text label per slot ("Logo for light backgrounds"), the current file name or "No logo uploaded", and a native `<input type="file" accept="image/png,image/svg+xml,…">` (keyboard and screen reader accessible) styled via the button component. A drag-and-drop zone is optional; it must have the native input as its keyboard path. Primer and Atlassian file-upload component docs were not retrievable in this run; no claim is made from them.
- **Preview on dark:** a dark background in a preview tile must use a theme token for the dark surface that exists in every theme (not a hard-coded hex), and the preview box needs a visible edge on both so a white logo on the white card does not vanish (use the light preview tile's own border/fill; but visual.md prohibits boxes inside boxes without a job, and a preview swatch has a job, so a swatch is justified; keep it a single swatch per slot).
- **Cache and stale preview:** after replacing, show the new image from the freshly saved URL; the CDN `max-age=86400` means other viewers may see the old one for up to a day (file-storage skill).
- **Upload mechanics with HTMX:** `hx-encoding="multipart/form-data"` on the form; return the re-rendered slot (preview + actions) as the swap target; 422 on invalid; a progress indicator for large files is optional.

## 8. Confirmation and feedback

- Stay on the page, update in place: Primer inline message; Pajamas inline "Change saved" near the affected content, not a toast, and a persistent inline alert with retry on failure since a toast auto-dismisses and cannot hold a retry. FLS differs on one point: its existing response feedback is the out-of-band toast (`partials/messages.html`) and the framework suppresses its own error message when that toast is present. For FLS, use the toast for a successful save (consistent with the Name panel), keep field errors inline beside the field (422), keep form-level errors in `<c-panel-callout tone="error">`, and make the toast text specific ("Welcome email override saved for Cohort A.", the same style as voice.md's "Progress saved. You're 60% through this module.").
- After Save, the panel re-renders with the new state (source lines and Use default controls updated), so the saved result is visible, not only announced.
- Keep Save enabled when nothing changed (Primer); on a dirty panel offer Cancel/Discard. An unsaved-changes warning on navigate away (Pajamas modal, Primer `beforeunload`) is optional for first version.
- A failure after an action that may have partly run says some changes may not have been made and how to check (voice.md). Relevant if one Save writes several settings: write in one transaction so a failure leaves nothing half done.
- Audit: educator pages have an Audit log and History tables; a settings change at a level is a natural History entry (who changed what, when) and answers "why does this learner get this message" (see the consolidated override view idea). Out of scope for UX unless the spec asks; flag as a question.

## 9. Accessibility

- **State not by colour alone.** "Inherited from Site" and "Overridden" are text; an icon alone, an orange dot or a bar alone is not enough. WCAG 1.4.1 use of colour. The project already requires result tint plus icon plus text.
- **Labels and association.** Every control has a visible `<label>`; help text and source line are linked via `aria-describedby` so a screen reader reads "Welcome email, Inherited from Site, On". Name the repeating controls by item ("Use default for Welcome email").
- **Disabled/read-only.** A read-only inherited value is plain text or `readonly`, not a `disabled` control that drops out of tab order and looks editable. If disabled, the reason is beside the control and named by `aria-describedby` (voice.md).
- **Focus management.** When Override swaps a read-only value for a control (HTMX swap), keep focus on a sensible target: move focus to the new control or keep it on the toggle button, and return it to the "Override" button after "Use default". Without this a keyboard user is dropped to the top of the page after the swap. After a 422, move focus to the first field with an error and connect each error with `aria-describedby` (W3C WAI form notifications). https://www.w3.org/WAI/tutorials/forms/notifications/
- **Live announcements.** Announce save results and state changes through a polite live region (`aria-live="polite"`); `role="alert"` is reserved for the callout and the field-error partial in FLS (invariant). The toast partial should already be the announcement route; check it has a live region before relying on it. W3C: polite for non-urgent, assertive/alert for errors, error summary at the top with links to fields, combine messages with visual cues, update page title if the page reloads.
- **Targets and keyboard.** Link buttons and icon buttons have a 44px hit area (`test_touch_targets.py`); all actions reachable by keyboard; a drag-and-drop zone has the native file input as its keyboard path; the confirm dialog traps focus (native `<dialog>`) and returns focus to the opener.
- **Images.** The preview image has alt text naming the slot ("Logo for dark backgrounds, current"); an empty slot has no `<img>`, text "No logo uploaded". Decorative preview backdrops are `aria-hidden`.
- **Toggles.** A switch needs `role="switch"` and `aria-checked`; a checkbox is simpler and fits form-submit semantics.
- **Phone width.** Label and value stack; labels break only between words; the "Use default" and "Override" labels fit on one line at 375px (visual checklist); preview tiles scale down without horizontal scroll.

## 10. Suggested shape (to feed the spec, not a decision)

- Organisation Settings tab: panels "Logos" (three slots, each: label, guidance line, preview on the matching background, Upload/Replace, Remove), "About" (bio textarea, character limit shown, footer Save), "Messaging" (one row per setting with value, source line, Override / Use default, footer Save).
- Cohort, learner and course-registration pages: the same "Messaging" panel component, each row's source naming the level that supplies the value.
- Explicit save per panel; logos remove/upload as discrete HTMX actions inside the Logos panel; "Use default" a form-state change committed on Save, with the row showing what will apply.
- Copy: "Override", "Use default", "Inherited from Site", "Set on this cohort". Avoid "customise".
- Remove the matching admin fields once each is reachable (idea requirement); keep the educator form the only editor to avoid two sources of truth.

## Open questions for the spec

1. Do logos inherit from the Site, or is an empty slot just empty (and what does the learner UI show)?
2. Is "Use default" immediate (with confirm) or committed on Save?
3. Is an empty override allowed for text settings, and how is "send nothing" distinguished from "inherit"?
4. Is a lock (parent forbids override) in scope? Pajamas and Unity treat it as a separate feature.
5. Do we show "N overrides below" or an overrides summary? (Unity consolidated view.)
6. SVG upload: allowed, and sanitised? (public bucket, anonymous read.)
7. Crop tool or guidance plus validation only? (recommended: guidance plus validation.)
8. Do setting changes write to History/Audit log?

## References

- GitHub Primer, Saving: https://primer.style/product/ui-patterns/saving/
- GitLab Pajamas, Saving and feedback: https://design.gitlab.com/patterns/saving-and-feedback
- GitLab Pajamas, Settings management: https://design.gitlab.com/patterns/settings-management
- Shopify Polaris, App settings layout: https://polaris.shopify.com/patterns/app-settings-layout
- Shopify settings template (Save Bar): https://shopify.dev/docs/api/app-home/patterns/templates/settings
- Polaris discussion on layout: https://github.com/Shopify/polaris/discussions/8217
- Unity Editor design system, Inheritance: https://unityeditordesignsystem.unity.com/patterns/inheritance
- Genesys Cloud, Inherited settings: https://help.genesys.cloud/articles/inherited-settings/
- Google Ad Manager, How overrides work: https://support.google.com/admanager/answer/9697602
- Optimizely, Restore setting defaults: https://support.optimizely.com/hc/en-us/articles/4413199993997-Restore-setting-defaults
- Logo guidance: https://support.google.com/news/publisher-center/answer/9545397 , https://support.google.com/merchants/answer/7059936 , https://docs.knack.com/docs/managing-your-brand-assets-in-the-theme-builder , https://docs.prowler.com/user-guide/tutorials/prowler-for-msps-branding , https://intercom.help/docupath/en/articles/15810087-branding-and-customization-white-labelling , https://blog.hubspot.com/website/logo-size , https://community.atlassian.com/forums/Jira-articles/How-to-Upload-A-Logo-To-Work-in-Both-Light-and-Dark-Mode-In-Jira/ba-p/2557970
- W3C WAI, Form notifications: https://www.w3.org/WAI/tutorials/forms/notifications/

Not retrieved: Primer file-upload component page (landing page only), Atlassian dropzone examples (404), Material Design settings guidance (not fetched). No claims above rest on them.

status: ok
