# User manual bugs found documenting retire-content

Found while driving the `retire-content` manual flow in the browser at 1280x800, as the educator
`demodev@email.com`. The data came from `qa_create_retire_walkthrough_scenario`, then
`retired_at` set directly on the course "Functionality Demo - show end with Topic", the topic
"What to Expect", the question "What colour is the sky at midday?" and the option "Jupiter", then
`qa_create_retired_content_scenario`. The badges the spec lists all showed: the report's last item
completed and quiz confusions, the **Learners** page, a learner's **Registrations** panel and the
cohort's **Courses** tab.

## A retired course shows without a Retired badge on three cohort screens

**Observed:** the retired course "Functionality Demo - show end with Topic" is listed with no
**Retired** badge in three places:

- the **Cohorts** page, in the **Courses** column of the cohort's row;
- the cohort's **Overview** tab, under **Course completion** ("0 of 4 completed");
- the cohort's **Report** tab, as the heading of its table under **Summary of learner progress**
  ("0 of 7 items" for every learner).

The same course carries the badge on the cohort's **Courses** tab and on the **Learners** page.

**Expected:** an educator can tell a retired course from a live one on every cohort screen that
names it. The spec (`sacaa-compliance-content-versions-and-access-2-retire-removed-content`)
does not list these three screens, so this may be a gap in the spec rather than in the build.

**Steps to reproduce:**

1. Run `qa_create_retire_walkthrough_scenario`, set `retired_at` on the course above, then run
   `qa_create_retired_content_scenario`.
2. Sign in as `demodev@email.com`, open **Educator Interface**, then **Cohorts**.
3. Read the **QA Retire Cohort** row, then open the cohort and read **Overview** and **Report**.
