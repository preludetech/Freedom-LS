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
| `dropdownMenu` | `base` | `cotton/dropdown-menu.html` | Toggle open/close, click-away, smart positioning |
| `panelDropdownMenu` | `panel_framework` | `cotton/panel-dropdown-menu.html` | The framework's own copy of `dropdownMenu` (same body, same behaviour), so the framework needs nothing from `base`. It changes in the package repo, not here |
| `toast` | `base` | `partials/_toast.html`, included by `partials/messages.html` | Auto-dismiss by severity (errors persist), pauses on hover, focus and window blur, caps visible toasts at five |
| `sidePanel` | `panel_framework` (`shell-components.js`) | `_base_interface.html` (sidebar); `panel_framework/partials/table_toolbar.html` (phone filter and sort sheet, `data-mobile-only`) | One `<dialog>`: docked with `show()` at `lg`+ with state in localStorage, modal with `showModal()` below, Back closes it, `aria-expanded` sync and focus return |
| `debugBadge` | `base` | `_base.html` | Collapsible debug badge |
| `localTime` | `base` | `local_time` template tag (`<time>`) in `base`'s `time_tags` library; `deadline_tags` re-registers it | Rewrites the server-rendered instant into the viewer's own time zone, with the zone label when `data-show-zone="true"`. Reach it only through `{% local_time %}`; a date in the current zone is `<c-date>` / `<c-datetime>` |
| `notificationBell` | `comms` | `comms/partials/notification_bell.html` | Header disclosure panel (built on `headerPanel`): loads on open, loading and error blocks, badge poll, closes when the messages panel opens |
| `messagesPanel` | `comms` | `comms/partials/messages_button.html` | Header disclosure panel (built on `headerPanel`): newest conversations load on open, refresh on `conversationChanged` while open |
| `refreshTimer` | `panel_framework` (`shell-components.js`) | `comms/partials/messages_button.html`, `comms/partials/conversation_list.html`, `comms/partials/thread.html`, `panel_framework/partials/sidebar_nav.html` (menu counts) | Re-sends the element's own `hx-get` every `data-poll-seconds` while the tab is visible. A menu count also reloads on each event name its section returns from `get_menu_count_events()`, rendered as `<event> from:body` in `hx-trigger` |
| `messageComposer` | `comms` | `comms/partials/composer.html` | Draft flag so a poll never swaps out unsent text, characters-left count, Ctrl/Cmd+Enter submit, retry on a network failure |
| `threadPane` | `comms` | `comms/thread.html` | Sets `--thread-top` to the site header's height on `#thread-pane`, so whatever htmx swaps into it fills the viewport below the header |
| `conversationThread` | `comms` | `comms/partials/thread.html` | Keeps the composer in view, opens the log at its newest message, follows new entries only when the reader is at the bottom, otherwise counts them on a "New messages" button |
| `questionFileUpload` | `form_engine` | `form_engine/inputs/file_upload.html` | Refuses an oversized file in the browser on `htmx:confirm`, before it uploads |
| `phoneHint` | `form_engine` | `form_engine/inputs/phone_input.html` | Keeps the phone question's example hint on the country the picker shows, on start and on change, reading the examples from a `json_script` block; hides it with no country |
| `coursePart` | `learner_interface` | `learner_interface/partials/course_minimal_toc.html` | Expand/collapse with localStorage |
| `coursePlayer` | `learner_interface` | `learner_interface/course_topic.html`, `course_form.html`, `course_item_closed.html` | Scrolls the outline's current row into view on load |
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
| `memberRoleChooser` | `educator_interface` | `educator_interface/modal/add_staff_member.html` | Shows the cohorts block only for a role given on cohorts and tells `cohortChecklist` which role is chosen |
| `cohortChecklist` | `educator_interface` | `educator_interface/modal/add_staff_member.html`, `educator_interface/modal/change_cohorts.html` | Filters cohort rows by search text and by the chosen role; rows not offered are hidden and disabled |
| `appModal` | `panel_framework` | `panel_framework/partials/modal_host.html` | Native `<dialog>` host: trigger tracking, open on swap, focus after 422/re-render, close on `closeModal`. `running` is true from the request of a `form[data-runs-in-request]` confirm until that request ends: Cancel, the close button and Esc do nothing, and `runningMessage()` gives the screen-reader text |
| `quickView` | `panel_framework` | `panel_framework/partials/quick_view_host.html` | Drawer `<dialog>` host: `show()`/`showModal()` by breakpoint, skeleton while loading, retry on error, `aria-expanded` sync |
| `rowDetail` | `panel_framework` | `cotton/data-table.html` | Toggles a table row's hidden detail row (named by the button's `aria-controls`) and syncs `aria-expanded`; rows open independently |
| `childRows` | `panel_framework` | `cotton/data-table.html`, `cotton/data-table-card.html` (when the table sets `has_child_rows`) | Group rows toggle their child rows: a group's chevron names its row in `data-row`, a child row lists every group above it in `data-parents`, so closing a group hides all its descendants and reopening restores each nested group's own state. Every group starts open, unless the table opts into `child_rows_collapsed`; a region swap resets them to that start state. The table and the card list each hold their own state |
| `tableSelection` | `panel_framework` | `cotton/data-table.html` | Lives on the table region and covers the toolbar, the bar and the table: row and header checkbox state for the bulk-action bar, "Select all N matching", the table's background run from the `bulkRuns` store |
| `eventRefresh` | `panel_framework` | `panel_framework/partials/list_refresh.html`, `panel_framework/views/_instance_header.html` | Re-requests a region when a named `HX-Trigger` event reaches the body: the list view's table region (keeping page, sort, search and filters) and `#instance-header` (so stats and tab counts follow a panel's change) |
| `refocusAfterRequest` | `panel_framework` | `educator_interface/panels/cohort_report_downloads.html` | After a form's htmx request, focuses the element `data-refocus-id` names, so a submit button disabled for the request (and possibly re-rendered) gets keyboard focus back |
| `equation` | `content_engine` | `cotton/equation.html` | Client-side KaTeX typesetting (widget-scoped) |
| `flashcard` | `content_engine` | `cotton/flashcard.html` | Flip state and 3-D face styles for the two-sided card; the animation honours reduced motion |
| `contentLightbox` | `content_engine` | `cotton/picture.html` | Focus-managing image lightbox (open/close, escape, focus restore) |
| `audioFile` | `content_engine` | `cotton/audio.html` | Speak button: creates one page-wide audio element on the first press, then plays or stops its file; starting one stops any other, so one plays at a time. Shows idle, loading and playing icons, and a retry message on failure |
| `audioReveal` | `content_engine` | `cotton/audio-reveal.html` | Say it, then reveal: `audioFile`'s player (same page-wide audio element, so one plays at a time) plus a `revealed` flag. Pressing the hidden answer's slot shows the answer and plays its file from the start; the answer hides again 5 seconds after the audio stops (a replay restarts the countdown, never hides mid-clip). Hiding stops any audio and returns focus to the reveal button if it was in the answer; revealing moves focus to the answer's play button. The class bindings return objects so the server-rendered hidden state is removed; a status line announces the label only while revealed |
| `audioClip` | `content_engine` | `cotton/audio-clip.html` | Player card for one longer recording: a play button, seek bar with elapsed and total time, and an optional transcript toggle. Each clip owns its own audio element, created on first play, so clips keep separate positions. Shows loading, playing and failed states (retry on failure), applies a seek made before metadata loads, and seeks by five seconds on the arrow keys |
| `claimLinkNotice` | `course_applications` | `course_applications/partials/claim_link_notice.html` | Reveals the change-address form in place, reopening it with the field focused after a failed change |

A component that hosts a shared cotton component declares every name that component binds, even one it never sets: the CSP build throws on an undeclared name instead of reading it as `undefined`. `quickView` and `sidePanel` declare `running: false` for `<c-modal-footer>` and `<c-panel-close-button>`.

`audioFile`, `audioReveal` and `audioClip` share one page-level active audio handle: starting any of them pauses whichever is playing or loading, so one recording plays at a time across all three.

### Stores (`Alpine.store`)

| Store name | File | Used in | Behaviour |
|-----------|------|---------|-----------|
| `bulkRuns` | `panel_framework` | `tableSelection` (read in JS, not from a template) | Background bulk runs keyed by table region id: polls each run's status URL until the result modal arrives; leaving the table drops the run and the requester gets a notification |

## Icons with Alpine

`<c-icon>` is server-rendered, so toggle icons with `x-show` on wrapper `<span>` elements, never by swapping the icon client-side. See `Skill(fls-dev:icon-usage)`.
