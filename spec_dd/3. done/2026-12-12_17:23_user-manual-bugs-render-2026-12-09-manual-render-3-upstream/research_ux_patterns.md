# Research: UX patterns (topic `ux_patterns`)

Recorded answer: Bug 2's course category description renders as inline Markdown on the learner dashboard.

Sources are from general knowledge of the standards and design systems named. I did not fetch the URLs in this session, so check them before quoting.

## 1. Course player outline and progress sidebar

### State must be correct on the page the learner lands on
- The outline is a progress display. Showing 0% and the open item as Locked after a completed topic looks like lost work. The outline needs the post-completion state in the same response that shows the next item. Nothing should depend on a reload.
- Common LMS players (Moodle course index, Coursera, Udemy and Canvas module sidebars) update the completed item's check mark and the percentage as soon as the learner finishes an item. Moodle reloads the whole page, so its sidebar is always right. Players that swap content in place update the sidebar from the same response or by an explicit out-of-band update.
- When main content and sidebar update separately, send the sidebar in the same response as the content. An out-of-band swap whose target is missing (`htmx:oobErrorNoTarget`) fails silently and leaves the old sidebar. The fix belongs in the server response and the swap target. Telling readers to reload is not a fix.

### Status labels
- Use one vocabulary: Not started, In progress, Completed, Locked. These are the project's words from the idea file.
- The open item is In progress. It is never Locked. Opening an item means it is unlocked.
- The finished item is Completed.
- Convey status as text, not colour or icon alone. WCAG 1.4.1 Use of Color covers this: https://www.w3.org/TR/WCAG22/#use-of-color. The visual rules say the same for answer results: tint plus icon plus text.
- A Locked item should say so in text. GOV.UK task list status tags are a good reference: https://design-system.service.gov.uk/components/task-list/. Each row has a link plus a status tag, and a not-yet-available row is plain text, not a link.

### Percentage and progress bar
- Show a number as well as the bar: "14% complete". Use `<c-course-progress-bar>`, which is the project component.
- The percentage should count only completed items. It must match what a reload would show.
- If the bar is a `role="progressbar"`, give it `aria-valuenow`, `aria-valuemin`, `aria-valuemax` and an accessible name. A text percentage next to it is simpler.

### Current-item highlighting
- Mark the open item with `aria-current="page"` (or `"step"` in a sequence), plus a visible highlight. Reference: https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-current and https://www.w3.org/WAI/ARIA/apg/.
- The highlight must not rely on colour alone. The visual system uses the course outline rows (`learner_interface/partials/course_minimal_toc.html#course-children`) everywhere, so the highlight belongs in that partial and not in the player.

### Scroll position
- In a long outline, keep the current item visible. After a swap, scroll the outline so the current row is in view (`scrollIntoView({block: "nearest"})`), and only if it is out of view. Do not reset the outline to the top on each Next. Do not move the page's scroll position or focus because of the outline update.
- If the outline is replaced wholesale, preserve its scroll offset or re-scroll to the current row. This is a progressive enhancement, so the server-rendered state stays correct without it.

### Focus and screen readers
- On a Next that swaps main content, move focus to the new content's heading (`tabindex="-1"` on the `<h1>`) or announce the change. Without this, focus is lost with the replaced button. A full page load does this for free.
- Update the document title when the item changes.
- A progress change that is not focused should be announced politely. WCAG 4.1.3 Status Messages (AA) expects a live region with `role="status"` or `aria-live="polite"`: https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html. For example, "Topic completed. 14% of the course complete."
- Do not make the whole sidebar a live region. That would read out every row. Announce one short sentence in a dedicated status element.
- HTMX notes on accessibility and swaps: https://htmx.org/docs/ (see `hx-swap` `focus-scroll`, `hx-select-oob` and out-of-band swaps).

## 2. Short category and section descriptions on the dashboard

### Which inline formatting
- Allow inline formatting only: bold, italic and links. Perhaps inline code, but a learner dashboard has no need for it.
- Disallow headings, lists, block quotes, tables, images and raw HTML. They break the section's visual hierarchy: a heading in a description competes with the section heading. The visual rules say headings match their siblings.
- Render the description as inline Markdown, so there are no wrapping `<p>` blocks. It should sit in the section's existing description text style (muted body text). Check how the idea's example, `**IMPORTANT:**`, appears: bold, with no extra block spacing.
- Strip or escape anything else rather than showing it raw. Sanitise the output, since authors can enter anything. Links should be ordinary anchors. Links inside a sentence take the prose underline, which the visual rules allow.
- The text is shown in a card or section header at several widths, so test at 375px, 768px and 1280px.

### Length
- Keep it to one or two sentences, about 160 characters or fewer. GOV.UK guidance on short descriptions favours brevity and front-loading: https://www.gov.uk/guidance/content-design/writing-for-gov-uk. The voice rules say to front-load the important information.
- The Get Qualified example runs longer than that. It is a legal or regulatory notice. That suggests either a longer allowance or a callout for it, but a different component is out of scope for this fix.
- Enforce it softly. Show a character count or help text. A hard model limit is a separate decision that needs a migration.

### How authors learn the field accepts Markdown
- Put it in the field's help text in the admin: for example "Inline Markdown only: **bold**, *italic* and [links](https://example.com). Headings and lists are not shown." Django's `help_text` appears under the field and costs nothing.
- Use the project's voice: direct, with a concrete example. No "leverage", and no "Please note".
- Use `verbose_name` and `help_text` on the model field. If it is edited elsewhere (a panel form, an editor), repeat the same text there from one source, so the wording does not drift.
- The idea file's alternative, saying the field takes plain text only, is the weaker choice. The content is already authored in Markdown and the stated example uses it. The visual rules say to respect the content author. Rendering it and documenting it in help text covers both halves of the idea's "either/or".
- A live preview is possible but not needed for a short inline field. Don't build functionality that was not requested.

### Which fields render this way
- Other short descriptions on the same dashboard (section and course category descriptions) should use the same rendering path, so authors meet one rule. Check that the help text and rendering are the same for each of them.

## Local conventions that apply (from `visual.md` and `voice.md`)
- Reuse the course outline rows and `<c-course-progress-bar>`. Do not invent a list or highlight style for the player.
- Status is text plus icon or tint, never colour alone. Status badges use `<c-panel-status-badge>`, and the five tones apply.
- Headings and body text take no classes. The base layer styles them.
- A description link inside a sentence is underlined. A link on its own line is a control and takes a component.
- Voice: plain outcomes ("Completed", "Locked"), short sentences, no SaaS phrasing. The format in `voice.md` for progress is "Progress saved. You're 60% through this module." That is the model for the live-region announcement.
- Dates and times are not involved in these two bugs.

## Reference URLs
- https://www.w3.org/TR/WCAG22/#use-of-color
- https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html
- https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-current
- https://www.w3.org/WAI/ARIA/apg/
- https://design-system.service.gov.uk/components/task-list/
- https://www.gov.uk/guidance/content-design/writing-for-gov-uk
- https://htmx.org/docs/

status: ok
