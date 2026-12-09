# Audit log table runs past its card at 1280 wide

Found while documenting the read-the-audit-log-and-history manual flow.

## Bug: the Target column is cut off on the organisation Audit log

On the educator **Audit log** page at a 1280x800 viewport, the table is wider than its card. The
**Target** column runs off the right edge of the screen, names in it are cut short, and the card
loses its right border. The table's wrapper is 958px wide and the table 1030px, so the reader
has to scroll sideways inside the card to read who a change was made to.

- **Observed:** the Target column is clipped at the viewport's right edge. Rows read "Amara Ol",
  "Pending (" and "Capped quiz, ex" with the rest hidden.
- **Expected:** the When, Who, What and Target columns fit the card at 1280 wide, or the card
  keeps its border and the cut-off is plainly scrollable.
- **Seen as:** Educator with the Organisation admin role (demodev@email.com), on Coastal Flight
  School's and DemoDev's **Audit log**.
- **Evidence:** `docs/user_manual/images/educator-read-the-audit-log-and-history-03.png` and
  `-28.png`.

Reproduction:

1. Sign in as an educator with the Organisation admin role, at a 1280x800 window.
2. In the educator interface sidebar, under **Administration**, select **Audit log**.
3. Look at the **Target** column at the right of the table.

The organisation log adds a Target column to the columns the History tabs use
(`TargetedAuditLogEntryTable`). The learner History tab, which has no Target column, fits.

## Observed while documenting, for whoever picks this up

The organisation **Audit log** rows for **Extra quiz attempts given** and **Extra quiz attempts
revoked** name the quiz as their Target ("Capped quiz, extra attempts"), and **Quiz mark
moderated** names the quiz attempt ("QA Mark Moderation Quiz M, attempt 1"). None of the three
names the learner, so from the organisation's log a reader cannot tell whose attempts or mark
changed without opening each learner's History tab. Decide whether that is intended.
