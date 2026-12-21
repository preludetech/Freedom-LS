---
name: alpine-js
description: Inventory of the Alpine components already registered in FreedomLS, plus the icon cross-reference. Use alongside ds:alpine-js when adding client-side interactivity in the FreedomLS repo.
allowed-tools: Read, Grep, Glob
---

# Alpine.js (FreedomLS overlay)

Read `Skill(ds:alpine-js)` first and follow it to the build resource it routes to; that file owns how components are written. This overlay adds **only** the component inventory and the icon cross-reference.

## Existing components

Reuse these registered components before writing a new one. Each app registers its own in `freedom_ls/<app>/static/<app>/js/alpine-components.js`; the File column names the app. Template paths are relative to that app's `templates/` directory.

### Components (`Alpine.data`)

| Component name | File | Used in | Behaviour |
|---------------|------|---------|-----------|
| `headerScroll` | `base` | `partials/header_bar.html` | Sets `scrolled` once the window scrolls, which the template binds to `data-scrolled` for the theme's sticky-header treatment |
| `stretchedLinkProxy` | `base` | `cotton/organisation-byline.html` (`content_engine`) | Passes a click on the organisation name to the card's stretched title link |
| `dropdownMenu` | `base` | `cotton/dropdown-menu.html` | Toggle open/close, click-away, smart positioning; with `top_layer` the panel is a `popover="manual"` opened through `setPopoverOpen` and placed by `positionBelowTrigger` |
| `toast` | `base` | `partials/_toast.html`, included by `partials/messages.html` | Auto-dismiss by severity (errors persist), pauses on hover, focus and window blur, caps visible toasts at five |
| `debugBadge` | `base` | `_base.html` | Collapsible debug badge |
| `localTime` | `base` | `local_time` template tag (`<time>`) in `base`'s `time_tags` library; `deadline_tags` re-registers it; `<c-datetime>`, and `<c-date>` for a date-time value, in `base` | Rewrites the server-rendered instant into the viewer's own time zone, with the zone label when `data-show-zone="true"`. Reach it only through `{% local_time %}`, `<c-datetime>` or `<c-date>`; a calendar date in `<c-date>` stays as written |
| `showHidePassword` | `base` | `accounts/widgets/show_hide_password.html` (`accounts`), the wrapper of `ShowHidePasswordInput` | Button that switches a password input between masked and plain text, keeping the caret and selection; its labels and live-region text come from `data-*` attributes on the root. Masks the field again on form submit and when the page is restored from the back/forward cache |
| `fileDropZone` | `base` | `educator_interface/learner_import_upload.html`, `educator_interface/modal/change_organisation_logo.html` (both `educator_interface`) | Drop zone around a native file input: the label stays a working label, so click and keyboard open the picker; a dropped file is handed to the input through a `DataTransfer`, so the form submits it like a picked one. Tracks the drag-over state and shows the chosen file's name and size. Set `x-on:change="readInput"` on the root so a picked file updates the display |
| `notificationBell` | `comms` | `comms/partials/notification_bell.html` | Header top-layer panel (built on `headerPanel`): `popover="manual"` driven by `open`, placed under the trigger from `sm` up and full screen below, repositioned on resize and when its content changes size, Escape closes; loads on open, loading and error blocks, badge poll, closes when the messages panel opens |
| `messagesPanel` | `comms` | `comms/partials/messages_button.html` | Header top-layer panel (built on `headerPanel`): `popover="manual"` driven by `open`, placed under the trigger from `sm` up and full screen below, repositioned on resize and when its content changes size, Escape closes; newest conversations load on open, refresh on `conversationChanged` while open |
| `messageComposer` | `comms` | `comms/partials/composer.html` | Draft flag so a poll never swaps out unsent text, characters-left count, Ctrl/Cmd+Enter submit, retry on a network failure |
| `threadPane` | `comms` | `comms/thread.html` | Sets `--thread-top` to the site header's height on `#thread-pane`, so whatever htmx swaps into it fills the viewport below the header |
| `conversationThread` | `comms` | `comms/partials/thread.html` | Keeps the composer in view, opens the log at its newest message, follows new entries only when the reader is at the bottom, otherwise counts them on a "New messages" button |
| `questionFileUpload` | `form_engine` | `form_engine/inputs/file_upload.html` | Refuses an oversized file in the browser on `htmx:confirm`, before it uploads |
| `phoneHint` | `form_engine` | `form_engine/inputs/phone_input.html` | Keeps the phone question's example hint on the country the picker shows, on start and on change, reading the examples from a `json_script` block; hides it with no country |
| `coursePart` | `learner_interface` | `learner_interface/partials/course_minimal_toc.html` | Expand/collapse with localStorage; `openForCurrent` opens the part holding the current item without writing storage, and is the `x-init` of the part header a boosted step swaps in |
| `coursePlayer` | `learner_interface` | `learner_interface/course_topic.html`, `course_form.html`, `course_item_closed.html` | Scrolls the outline's current row into view on load |
| `playerSteps` | `learner_interface` | `learner_interface/_course_base.html` (`#player-status`) | Lives outside every boosted swap target and is the `hx-sync` element and live region of the player. Marks the pressed control busy (`data-busy`, `aria-disabled`, `aria-busy` on `#interface-main`, "Loading" in its text) from `htmx:before-request` to `htmx:after-request`, matching the request by its XHR because the pressed element may be swapped away; after an outline link swaps the player, focuses `#main-content` (remembers at request start whether the request began in the outline) |
| `examRunner` | `learner_interface` | `learner_interface/course_form_page.html` | Exam runner root: `beforeunload` warning once an answer is edited, focuses the page heading on load |
| `examExitDialog` | `learner_interface` | `learner_interface/course_form_page.html` | Exit confirmation (built on `makeConfirmDialog`): focus trap, Escape, focus return to the trigger |
| `examRunnerForm` | `learner_interface` | `learner_interface/course_form_page.html` | Live answered count and the final-page submit confirmation (built on `makeConfirmDialog`) |
| `examCountdown` | `learner_interface` | `learner_interface/course_form_page.html` | Timed sitting's countdown on the top bar, read from `data-remaining-seconds` against the larger of two clock deltas; the 5-minute and 1-minute warnings (only when `data-warnings` is set), each announced once through a live region and shown silently on a page that loads already past it; at 0:00 posts the open page to `data-time-up-url` with `time_up=1`, and reloads a page restored from the back/forward cache |
| `attemptCountdown` | `learner_interface` | `learner_interface/partials/attempt_decision.html` | Wait before the next sitting at an attempt-limited quiz, counted down from `data-remaining-seconds` against a deadline set once on load; at zero enables the footer button named by `data-button-id` and announces it once through a live region |
| `presenceClock` | `learner_interface` | `learner_interface/partials/presence_clock.html` | Presence rule's clock, rendered only on an enforced page: trusted pointer, key, wheel, scroll and touch events reset it and send a throttled ping to `data-ping-url`. Inside `data-warning-seconds` of `data-timeout-seconds` it opens a modal "Are you still there?" `<dialog>` with a countdown and one announcement through a live region; "I'm still here" or Escape carries on. At zero it posts `data-exit-url`, which answers with the redirect (`data-exit` names logout or dashboard) or the seconds the server says remain. Reloads a page restored from the back/forward cache. Without `data-timeout-seconds` it is in no-timeout mode: no dialog, no exit, only the throttled ping (5 s window) while `data-recording` credits learning time. With `data-learning-seconds-left`, `data-learning-required-seconds`, `data-learning-cap-seconds`, `data-button-id` and `data-button-label` it also counts down the learning time a page still needs, shown by `learning_time_shortfall.html` (`counting=True`): `learningLeftText` and `learningSpentText` (formatted like the `learning_duration_text` filter) run only while the last interaction is within the cap, otherwise `learningIdle` shows the "only counts while you're active" line. A count that reaches zero pings once; the server's number from a ping is the truth, and the footer button named by `data-button-id` is enabled only when it says 0 (or the minimum is gone), announced once as `data-button-label` "is now available." through a `role="status"` region |
| `dateEyebrow` | `learner_interface` | `learner_interface/dashboard.html` | Today's date in the browser's locale and zone, refreshed when the tab is shown again |
| `courseSectionPagination` | `learner_interface` | `learner_interface/partials/course_list.html`, `course_applications/partials/dashboard_applications.html` | Returns focus to the matching pager control after a swap, or to the section heading |
| `historyBackLink` | `learner_interface` | `learner_interface/course_detail.html` | Back link steps back through history, falling back to its `href` when there is no sending page or it would bounce |
| `revisionFeedback` | `learner_interface` | `learner_interface/partials/revision_feedback.html` | Focuses the feedback's root element (`tabindex="-1"`) when it is swapped in, so a screen reader reads the result |
| `declarationErrors` | `learner_interface` | `learner_interface/form_declaration.html` | Hides a field's server-rendered error and its invalid state as soon as the learner fixes the field; the next submit still validates on the server. The form posts natively, so the first submit marks the Sign button busy (`data-busy`, `aria-busy` on `#interface-main`) and cancels a repeat; a `pageshow` with `persisted` clears it |
| `questionLinkScroll` | `educator_interface` | `educator_interface/panels/quiz_attempt_paper_region.html` | On the first load of the lazy attempt paper, scrolls the question named by a `#question-…` address hash into view below the sticky header; later reloads of the paper do not scroll |
| `roleScreen` | `educator_interface` | `educator_interface/modal/edit_roles.html` | Adds cohort rows to the Edit roles screen from a search over the cohorts not listed yet, and says which ticked organisation role includes another role or reaches every cohort |
| `cohortLineList` | `educator_interface` | `educator_interface/partials/staff_roles_list.html` | Opens and closes the cohort lines folded behind "Show all <n> cohorts" in a Staff table row or card; the button's text and `aria-expanded` follow |
| `contentComments` | `educator_interface` | `educator_interface/partials/content_with_comments.html` | Turns selected preview text into a comment's quote, highlights commented text, places each comment level with its text and guards an unsaved comment |
| `equation` | `content_engine` | `cotton/equation.html` | Client-side KaTeX typesetting (widget-scoped) |
| `flashcard` | `content_engine` | `cotton/flashcard.html` | Flip state and 3-D face styles for the two-sided card; the animation honours reduced motion |
| `contentLightbox` | `content_engine` | `cotton/picture.html` | Focus-managing image lightbox (open/close, escape, focus restore) |
| `audioFile` | `content_engine` | `cotton/audio.html` | Speak button: creates one page-wide audio element on the first press, then plays or stops its file; starting one stops any other, so one plays at a time. Shows idle, loading and playing icons, and a retry message on failure |
| `audioReveal` | `content_engine` | `cotton/audio-reveal.html` | Say it, then reveal: `audioFile`'s player (same page-wide audio element, so one plays at a time) plus a `revealed` flag. Pressing the hidden answer's slot shows the answer and plays its file from the start; the answer hides again 5 seconds after the audio stops (a replay restarts the countdown, never hides mid-clip). Hiding stops any audio and returns focus to the reveal button if it was in the answer; revealing moves focus to the answer's play button. The class bindings return objects so the server-rendered hidden state is removed; a status line announces the label only while revealed |
| `audioClip` | `content_engine` | `cotton/audio-clip.html` | Player card for one longer recording: a play button, seek bar with elapsed and total time, and an optional transcript toggle. Each clip owns its own audio element, created on first play, so clips keep separate positions. Shows loading, playing and failed states (retry on failure), applies a seek made before metadata loads, and seeks by five seconds on the arrow keys |
| `claimLinkNotice` | `course_applications` | `course_applications/partials/claim_link_notice.html` | Reveals the change-address form in place, reopening it with the field focused after a failed change |

Header menus (account menu, bell, messages) live in the top layer as `popover="manual"` driven by Alpine `open`, so no ancestor clips them. Without the Popover API, `setPopoverOpen` toggles `data-popover-open` instead, and the `@supports not selector(:popover-open)` rules in `partials/header_bar.html` show and hide the panel.

The panel framework owns the `panelDropdownMenu`, `sidePanel`, `refreshTimer`, `appModal`, `quickView`, `rowDetail`, `childRows`, `tableSelection`, `eventRefresh` and `refocusAfterRequest` components and the `bulkRuns` store. `Skill(panel-framework:panel-framework)` routes to the skill that describes each. Where FLS templates use them:

- `refreshTimer`: `comms/partials/messages_button.html`, `comms/partials/conversation_list.html`, `comms/partials/thread.html`
- `sidePanel`: the panel framework shell (`panel_framework/shell/base.html`)
- `refocusAfterRequest`: `educator_interface/panels/cohort_report_downloads.html`

A component that hosts a shared cotton component declares every name that component binds, even one it never sets: the CSP build throws on an undeclared name instead of reading it as `undefined`.

`audioFile`, `audioReveal` and `audioClip` share one page-level active audio handle: starting any of them pauses whichever is playing or loading, so one recording plays at a time across all three.

## Icons with Alpine

`<c-icon>` is server-rendered, so toggle icons with `x-show` on wrapper `<span>` elements, never by swapping the icon client-side. See `Skill(fls-dev:icon-usage)`.
