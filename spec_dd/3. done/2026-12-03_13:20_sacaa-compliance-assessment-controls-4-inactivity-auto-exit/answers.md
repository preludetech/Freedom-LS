# Answers: sacaa-compliance-assessment-controls-4-inactivity-auto-exit

Asked by `/sdd:start` before the spec was written.

- Q: With an interval of 2.5 min and a 1 min warning, when is the learner exited? → A: At 2.5 min. The warning is the last part of the interval: the dialog opens at 1.5 min and the exit happens at 2.5 min. (asked up front)
- Q: The server sees a learner return to an enforced page long after their last recorded interaction (e.g. tab closed yesterday). What happens? → A: Exit once, then fresh: record an auto exit and send them to the configured exit with the inactivity message; the next visit starts a fresh clock. (asked up front)
- Q: Is the last-interaction record per learner per placement, or one per learner holding the page they were last on? → A: One rolling record per learner holding the page, placement and time; moving between pages carries the clock over. (asked up front)
- Q: Is each auto exit kept as its own audit record (learner, placement, time, exit type), with no educator UI in this spec? → A: Yes, keep an exit record. (asked up front)
- Q: Events inside YouTube and PDF iframes never reach the page. What counts as interaction there? → A: Clicking into an iframe counts as one interaction; watching alone does not, so "I'm still here" is the control. A fullscreen video leaves fullscreen when the warning opens, and the authoring docs warn about long media. (asked while research ran)
- Q: What happens to unsaved answers on a form page at auto exit? → A: They are discarded, and the warning dialog on form pages says so. The attempt's fate stays with test-disturbance. (asked while research ran)
- Q: A learner leaves an enforced page for the dashboard or an unenforced page, stays 10 minutes, then opens an enforced page. Auto exit? → A: No. Any learner page load moves the rolling record and carries no rule when the page is not enforced; only real idling on an enforced page becomes an auto exit. (asked while research ran)
- Q: Which page loads check the learner's clock and stop it when not enforced? → A: This is a learner-facing feature: only certain courses, and possibly certain parts of courses, auto exit. Front-end interactions (scroll, mouse, click and so on) are tracked. Educator and admin pages never touch the clock. (asked at spec review)
- Q: On an enforced page, is a non-navigation HTMX POST (an answer or upload save) refused once the clock has lapsed? → A: Yes, check them: the stale POST gets the exit and writes nothing. (asked at spec review)
- Q: What happens to an open quiz attempt at an auto exit? → A: The same as any other exit, consistent with existing behaviour: the attempt stays open and resumable, and a timed sitting keeps running. `-5`'s disturbance rule, when built, treats every exit alike. (asked at spec review)
- Q: The server stamps its own time when a ping arrives, so a trailing ping up to interval/4 late makes the exit that late (about 187 s on a 150 s rule). How wide is the ping throttle window? → A: `min(interval / 4, 5 s)`, so the exit is at most about 5 s late. (asked at plan review)
- Q: Does every GET of an enforced page move `LastInteraction`? → A: No. Only a navigation or a non-GET request stamps it, so a prefetch or embedded load does not count. (asked at plan review)
- Q: The ping does not run the sequential-unlock or closed gates. Accept? → A: Yes, keep the ping cheap; it writes only the learner's own row. (asked at plan review)
- Q: The login callout after a logout exit names the child the learner was on. Keep it? → A: Yes, keep the spec's copy. (asked at plan review)
