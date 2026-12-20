# Research: known complaints (user-manual-bugs-render-2026-12-16)

Scope per answers.md: A and B plus the FLS-side C items. Raw question ids removed from the Paper (A5). Demo course content is left alone (B1). QA naming does not matter (B2, B3).

## Times shown in the wrong timezone (A1)
- Moodle deadlines show in the viewer's profile timezone without labelling it. A forum poster asks for the timezone to print beside each time. https://moodle.org/mod/forum/discuss.php?d=323914
- Mixing "Server's local time" with a per-user timezone gives wrong displayed times. https://tracker-old.moodle.org/browse/MDL-27158
- Quiz "Available until" once used the server timezone and not the site timezone. https://tracker-old.moodle.org/browse/MDL-31425
- Edinburgh users fixed odd times by setting the profile timezone to the server timezone. https://www.moodle.is.ed.ac.uk/mod/forum/discuss.php?d=13182
- Takeaway: a two-hour gap between two roles is the classic "one page converts to the user zone, the other prints UTC or server time" bug. Convert both pages through the same filter, and consider showing the zone label.
- I found no Canvas thread in the search results, so no Canvas source is cited.

## Audit logs naming an email or a stale name (A4, A7)
- Zendesk users call a log "not an actual audit log" because the actor name is a snapshot of the profile at write time. https://support.zendesk.com/hc/en-us/community/posts/4534180501146-The-Audit-Log-is-not-an-actual-audit-log-due-to-wrong-actor-names
- HCL Unica's design is the reverse: a rename reaches all past events. https://help.hcl-software.com/unica/MarketingPlatform/9.1.1/Platform/Audit/retroactive_changes.html
- Atlassian tickets complain that the log shows a user ID or key instead of a name. https://jira.atlassian.com/browse/JIRAALIGN-1537
- Ashby added actor name and email to log entries so clients need no lookup. https://developers.ashbyhq.com/changelog/2026-07-28-audit-log-actor-email-and-name
- Takeaway: store the actor id and resolve the name when reading. The fallback to the email should be the last resort, and a no-name fallback should still draw initials (the generic person icon in A7 is the same complaint).

## Tables losing selection or expanded rows (A2, A3)
- DataTables: a checked box loses its check when the table resizes. https://datatables.net/forums/discussion/24277
- DataTables Responsive collapses expanded rows after a redraw unless rows have a stable `rowId`. https://www.datatables.net/forums/discussion/comment/100753/
- Expanding or collapsing rows in Responsive plus Select toggles the selection. https://datatables.net/forums/discussion/35374/responsive-select-expanding-or-collapsing-rows-toggles-selection
- Selection is kept over a reload only with stable row ids. https://datatables.net/extensions/select/examples/initialisation/reload.html
- Takeaway: the cause is usually two renderings (table and cards) holding separate state. Keep selected ids and expanded ids in one place and render both layouts from it. Test the breakpoint switch, since opening a drawer shrinks the container and triggers it.

## Email links and footers with the wrong host or port (A6)
- The default Site `example.com` appears in reset emails until someone edits it. https://docs.djangoproject.com/pl/stable/ref/contrib/sites/ and https://forum.djangoproject.com/t/change-site-name-in-password-reset-email/11127
- Django ticket: with a non-standard port the reset link is wrong (closed needsinfo). https://code.djangoproject.com/ticket/32401
- A Site domain edited in admin can still send example.com. https://groups.google.com/g/django-users/c/r_VbQkjrGj8/m/5S1jfuL0AQAJ
- Takeaway: the link and the footer should come from the same source (the request host or the Site), never one from each.

## Fake-looking "test" data in documentation screenshots (B)
- No dedicated source found by search. Related, from general experience and not verified here: placeholder emails, `QA ...` titles, duplicate names and `.invalid` domains read as unfinished or untrustworthy in a manual, and duplicates in lists raise "is this a bug?" questions. This supports B2 and B3, and the answers say realistic names matter only for the manual.

## Dev setups with no password validators (C)
- No search source gathered. From general Django knowledge, not verified here: `startproject` ships with the four validators in `AUTH_PASSWORD_VALIDATORS`, and the docs say they are not applied when it is empty. The known trap is that someone empties it for dev convenience and the empty list reaches production, where weak passwords are accepted. Prefer keeping the validators on in dev and relaxing them in the tests that need to. Django docs: https://docs.djangoproject.com/en/stable/topics/auth/passwords/#password-validation
- For this spec: the validators are off in dev only to make the password-rules screens impossible, so turning them on in dev fixes both the render and the dev/production parity.

status: ok
