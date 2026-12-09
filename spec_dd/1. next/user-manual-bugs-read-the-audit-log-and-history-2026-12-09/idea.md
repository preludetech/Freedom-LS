# Audit log entries about a quiz do not name the learner

Found while documenting the read-the-audit-log-and-history manual flow.

## Observed while documenting

The organisation **Audit log** rows for **Extra quiz attempts given** and **Extra quiz attempts
revoked** name the quiz as their Target ("Capped quiz, extra attempts"), and **Quiz mark
moderated** names the quiz attempt ("QA Mark Moderation Quiz M, attempt 1"). None of the three
names the learner, so from the organisation's log a reader cannot tell whose attempts or mark
changed without opening each learner's History tab.

- **Seen as:** Educator with the Organisation admin role (demodev@email.com), on DemoDev's
  **Audit log**, filtered by **What** to each of the three kinds.
- **Evidence:** `docs/user_manual/images/educator-read-the-audit-log-and-history-28.png`, `-29.png`
  and `-30.png`.

Decide whether that is intended. If it is not, the entries' targets or Target column need to
name the learner.
