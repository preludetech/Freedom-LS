# User manual bugs: render run 2026-12-09 (manual-render-1), FLS side

A user-manual render run on 2026-12-09 met these problems on screens this project does not
customise. Each entry records what was seen and how to see it again. The fix is left to whoever
picks this up.

## 1. The Learners table cuts names short when there is room

- **Seen in:** open-a-quiz-attempt step 3, follow-a-learners-progress step 3, and
  read-a-learners-history steps 3 and 4 ("Sipho Ndlo…" and "Nosipho Ce…" in a two-row list,
  with the table at 1024px wide).
- **Persona:** Riaan Botha (organisation admin, Your Brand).
- **Expected:** the Learner column shows the learner's full name and email.
- **Actual:** at 1280px the column cuts them to "Thab…" and "thabo…" ("Priya…" on the second
  page), even though the row has spare width.
- **Reproduce:** run `qa_manual_quiz_attempts`. As Riaan, open the educator interface at 1280x800,
  then **Learners**.
- **Evidence:** `docs/user_manual/images/educator-open-a-quiz-attempt-03.png`,
  `docs/user_manual/images/educator-follow-a-learners-progress-03.png`,
  `docs/user_manual/images/educator-read-a-learners-history-03.png`,
  `docs/user_manual/images/educator-read-a-learners-history-04.png`.

## 2. A learner who has sat a quiz shows "Not started"

- **Seen in:** the Dashboard, at open-a-quiz-attempt step 2.
- **Persona:** Riaan Botha.
- **Expected:** a learner who has sat a quiz three times does not read as "Not started".
- **Actual:** Mohammed Essop shows **Not started** next to **Failed most recent quiz** and **No
  attempts left**.
- **Cause found:** the status comes only from the completion percentage
  (`reports/gather.py`, `progress_status(completion)`; `reports/statuses.py` maps 0% to
  NOT_STARTED). A failed quiz does not complete its item (`attempt_completes_form`). A learner
  whose only activity is failed attempts therefore stays at 0%. Whether the status should
  reflect attempts is a product decision.
- **Reproduce:** run `qa_manual_quiz_attempts`. As Riaan, open the Dashboard and find Mohammed
  Essop under **Needs attention**.
- **Evidence:** `docs/user_manual/full_page/educator-open-a-quiz-attempt-step-02-full-page.png`.

## 3. A cohort admin can read a cohort's History but not a learner's History

- **Seen in:** read-a-learners-history, before driving. The flow stopped and its page is
  unwritten.
- **Persona:** Naledi Dlamini (cohort admin on three Your Brand cohorts, including Sipho Ndlovu's).
- **Expected (by the flow map):** Naledi opens Sipho Ndlovu's **History** tab and reads who
  changed what about him.
- **Actual:** Sipho's learner page shows Naledi no **History** tab. Its tab URL returns 404 for
  her and 200 for Riaan Botha (organisation admin). The cohort's own History tab opens for her,
  and it shows the same move of Sipho, with its reason. `LearnerHistoryPanel.has_permission`
  allows the tab only to staff who can read the whole organisation's audit log.
- **Decision needed:** whether a cohort admin should read the History of learners in their own
  cohorts. If not, this project's flow map should run the flow as an organisation admin.
- **Reproduce:** run `qa_manual_audit_log_and_history`. As Naledi, open **Learners**, then Sipho
  Ndlovu.
- **Evidence:** none captured; the flow stopped before driving.
- **Since then:** this project's flow map now runs read-a-learners-history as Riaan Botha
  (organisation admin), and the page is written. The decision above is still open.
