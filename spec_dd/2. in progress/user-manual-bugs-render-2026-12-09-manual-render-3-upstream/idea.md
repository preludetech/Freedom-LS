# Learner course page and dashboard bugs met while rendering the user manual

Two bugs the 2026-12-09 render of the user manual met on learner screens that First Class does
not customise.

## 1. The Course outline lags one step behind after Next

### Observed

On a course page, selecting **Next** opens the next item, but the **Course outline** on the left
still shows the state from before the click. After Musa Khoza finished the first topic of UAS
Operations Induction, the outline on the next item still read **0% complete**, with **Welcome
to the Operator** marked **Not started** and **Your Operations Manual** (the item now open)
marked **Locked**. Reloading the page showed the true state: **14% complete**, the first topic
**Completed** and the current one **In progress**. The next **Next** did the same, one step
behind again.

The server log shows the `POST` to the topic, a `302`, and a fresh `GET` of the next item that
returns `200`, so the stale outline comes from that response, not from the browser cache. Each
click also logs `htmx:oobErrorNoTarget` in the browser console.

### Expected

The outline on the item **Next** opens shows the topic just finished as **Completed**, the new
percentage, and the open item as **In progress**.

### Why it matters

A learner who checks the outline after each topic sees their progress go missing, and the item
they are reading marked **Locked**. They may think their work was not saved. The manual's
continue-a-course page had to tell readers to reload.

### Reproduce

1. In First Class LMS, run `uv run python manage.py qa_manual_learner_courses`.
2. Sign in as `musa.khoza@yourbrand.test` (the password is the email) at 1280x800.
3. On the dashboard, select the **UAS Operations Induction** card. It opens at **Welcome to the
   Operator**.
4. Select **Next**. The outline on **Your Operations Manual** still shows 0% and the item as
   **Locked**.
5. Reload. The outline now shows 14%.

Evidence: `docs/user_manual/images/learner-continue-a-course-04.png` is the outline after a
reload. No capture of the stale outline was kept.

## 2. A dashboard section description shows raw Markdown

### Observed

On the learner dashboard, the **Get Qualified** section's description reads "These are
regulated by the SACAA. \*\*IMPORTANT:\*\* First Class will route you to an SACAA-approved
training provider…". The asterisks show as typed, so the word is not bold.

### Expected

Either the description renders the Markdown it is written in, so **IMPORTANT:** shows in bold,
or the editing screen for a section's description says it takes plain text only. Deciding which
is part of the fix.

### Why it matters

Learners see stray symbols in the first section that explains regulated courses. It looks
broken on the page that new learners land on.

### Reproduce

1. In First Class LMS, run `uv run python manage.py qa_manual_sign_in`.
2. Sign in as `priya.naidoo@yourbrand.test` (the password is the email), or open `/` signed out.
3. Scroll to **Get Qualified** and read the line under the heading.

Evidence: `docs/user_manual/full_page/learner-create-an-account-step-07-full-page.png` and
`docs/user_manual/images/learner-create-an-account-07.png`.
