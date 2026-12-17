# Research: known complaints

Topic: what users commonly complain about for the problems in the idea. Sources are mostly guidelines, vendor docs and forum threads. Few are measured studies. Two topics (initials placeholders, LMS resume/in-progress) got no direct source; see "Gaps".

## 1. Hidden overflowing tabs on a phone

- Users don't realise more tabs exist when the row just clips. Chrome's guidance: a scrollable tablist is fine, but hide the scrollbar and fade the edge that has more tabs. A fade beats a shadow. https://developer.chrome.com/docs/modern-web-guidance/guides/ui-components/tabs
- Same guide: if there are a few primary tabs and a tail of rarely used ones, an overflow menu listing the hidden tabs is an alternative. It needs script to detect overflow.
- A forum report says tabs look truncated on real phones and users don't know more exist. Workaround: size tabs so one is always partly cut off. https://www.outsystems.com/forums/discussion/15505/silk-tabs-scrolling-on-mobile-not-obvious-enough
- Baymard flags horizontal tabs as a poor pattern, partly because some tabs are hidden by default at narrow widths. https://baymard.com/research-articles/avoid-horizontal-tabs
- NN/g: people swipe on touchscreens, but desktop users often miss horizontal scroll. https://www.nngroup.com/articles/horizontal-scrolling/
- Practitioners disagree on cues. A Wikimedia thread argues a gradient alone is not enough and wants arrows too. https://phabricator.wikimedia.org/transactions/detail/PHID-XACT-TASK-ckiruvz3iqjoaga

Implication: a clipped tab, an edge fade, or arrows. A fade alone is contested.

## 2. Validation errors that persist after the input is corrected

- Baymard testing: sites with inline validation that don't clear the message as soon as the user fixes it cause compounded problems. One stale message wrongly said emails didn't match after the user had fixed them. https://baymard.com/research-articles/inline-form-validation and https://baymard.com/blog/inline-form-validation
- Forum complaints of the same bug: https://toolset.com/forums/topic/validation-error-messages-do-not-disappear/ and https://forums.oracle.com/ords/apexds/post/how-to-reset-inline-validation-error-message-of-input-field-0029
- Counterpoint: errors that appear and vanish on every keystroke are distracting. Smashing Magazine and a WebAIM post favour validating on blur and keeping errors after blur until fixed. https://smashingmagazine.com/2022/09/inline-validation-web-forms-ux/ and https://webaim.org/discussion/mail_message?id=22093
- Screen readers: announcing an error being cleared is a separate accessibility concern. https://github.com/usds/us-forms-system/issues/278

Implication: clear each error when its field becomes valid (on change or blur), not on the next submit. Avoid flashing errors before the first submit.

## 3. LMS outlines not showing partial progress

- Moodle's course index shows few completion states. Tracker issue MDL-72660 says the index reflects only 3 states "to reduce complexity". https://tracker-old.moodle.org/browse/MDL-72660
- Moodle docs describe completion indicators in the course index as done (green circle) versus still to do. Nothing says "started". https://docs.moodle.org/503/en/Using_Activity_completion
- A multi-requirement activity (e.g. forum needing N posts) is partial until done, and learners get no visible "in progress" for it. This is my reading of the Moodle docs, not a quoted complaint.
- I found no specific Moodle or Canvas forum thread on resuming quizzes or forms. See Gaps.

Implication: the idea's item 3 matches a gap in other LMSs. Whether to show "In progress" is still a product decision, and simpler states are Moodle's stated trade-off.

## 4. Unexplained 404s or blank access errors for the wrong role or tenant

- Returning 404 instead of 403 can confuse a user who followed a link they were shown. 404 is justified only when hiding existence matters. https://dev.to/ashallendesign/returning-http-404-responses-instead-of-403-for-unauthorised-access-22ba
- MDN: servers may send 404 instead of 403 to hide a resource from under-privileged clients. https://developer.mozilla.org/en-US/docs/Web/HTTP/status/403
- Redmine bug: users got a blank screen on protected pages. The fix was a clear 403 page. Also notes identical 404 pages can still leak existence. https://redmine.org/issues/51.pdf
- Guidance: a logged-in user without permission gets 403 and a plain-language reason. https://workos.com/blog/http-error-codes.md and https://www.bennadel.com/blog/2400-handling-forbidden-restful-requests-401-vs-403-vs-404.htm

Implication: for a signed-in staff member with a role in another organisation, a 403 or message such as "your role is for a different organisation" is the usual fix. A neutral "not found or not available to you" page is the fallback when hiding existence matters.

## 5. Stale names in audit logs after renames (snapshot or live?)

- Common pattern: key the record on an immutable user ID, which survives renames. Atlassian says its audit log references a user ID that doesn't change when the name does. https://community.atlassian.com/forums/Bitbucket-questions/How-is-changing-a-Bitbucket-username-affecting-the-audit-logs/qaq-p/1062258
- Name-only storage breaks linkage: after a directory change, audit fields hold names for users that no longer exist and can't be linked back. https://community.appian.com/discussions/f/best-practices/25669/best-way-to-store-audit-fields
- Resolving live has its own complaint. Jira users asked to retain the old username in issue history because renames overwrote it. https://jira.atlassian.com/browse/JRACLOUD-81680
- OneStream: names reflect the time of the action, alongside the unchangeable ID. https://community.onestreamsoftware.com/discussions/AppBuild/user-name-changes/17716
- Live resolution costs a join per row. Same Appian thread.

Implication: no one answer. The usual compromise is to store the ID plus the name as it was at the event. Show the snapshot as the record, and optionally the current name beside it. FLS entries already keep their written labels, so the "stale names" in the idea are the snapshot working as designed. The bug is more likely that QA seeds renamed people by hand without a rename flow.

## 6. Demo and sandbox environments full of "test" or placeholder data

- Placeholder names such as "Test Company 123" and wrong-scale numbers make a demo feel fake. Viewers notice quickly. https://dev.to/jitendra_devabhaktuni_0f1/the-demo-environment-is-a-lie-heres-why-thats-hurting-your-sales-c4g and https://leadhaste.com/prompts/demo-environment-story-data-generator
- Demo data must look coherent to a human. Test data must hit edge cases. Keeping them separate is the usual advice. https://supademo.com/blog/dummy-data and https://dev.to/mikh-shytsko/demo-data-looks-real-until-someone-clicks-into-it-gfl
- Shared demo environments decay as people act in them, and resets can break the behaviour you want to show. Time-dependent data (past due dates) goes stale. https://www.testbox.com/post/why-demo-data-goes-stale-in-days-and-how-to-fix-it
- Seeding should keep relationships between objects. https://www.salesforce.com/ca/platform/data-seeding/

Implication: the fixed 31 Jan 2024 due date is the classic stale-demo-data problem. Use dates relative to load time. Seeds that find rows by their original titles or emails break once data is renamed. Match on a stable key.

## 7. Hard-coded example data and initials placeholders

- Hard-coded example values in a UI (e.g. `grace@example.com`): no direct source found. The demo-data sources above cover the "looks fake" cost in general.
- Initials in place of a logo: no direct complaint found. Initials are a normal fallback for a missing image, so the Northwind case is likely missing seed artwork.

## Gaps

- No Moodle or Canvas forum thread on resuming quizzes or forms or on "in progress" in outlines was found. Item 3 rests on Moodle's documented limited states.
- Nothing found on hard-coded example emails or on initials-versus-logo.
- Search results were summaries. I did not open each page, so quotes are paraphrased. Vendor demo-data blogs have commercial interests.

status: ok
