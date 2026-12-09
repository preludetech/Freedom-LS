Writing the user manual pages for course restarts, earlier runs, quiz review, minimum learning time, deadline policy, the course details page and locked items turned up a set of bugs. None was fixed on the spot: they are listed here so they can be specified and fixed together. Each one was seen on the development site while driving the flow, unless it says otherwise.

## The bugs

### Learner interface

1. **A locked item's address lands on the course details page with no message.** Opening a locked item from a saved link or a typed address redirects to the course's details page, and nothing on that page says why the learner is there. They see the course's marketing page and don't know their item is locked. The redirect is `_blocked_item_redirect` in `learner_interface/views.py`. The learner should be told the item is locked until they finish the one before it, and ideally be offered the item they have reached.
2. **The details page's Continue button opens the course at its first item.** A learner part-way through a course sees **Continue** on the details page, but it opens item 1, not the item they reached. The dashboard card resumes correctly. `_detail_start_url` sends every registered learner to item 1. Its docstring covers learners with no progress and learners who have finished, but not learners in progress.
3. **The details page shows sign-up copy to learners already registered.** A registered learner sees "Free · open to everyone" and "One click. No credit card." above their **Start course** or **Continue** button. That copy is written for someone deciding whether to join. The free access decision fills `acquisition_heading` and `acquisition_subtext` whether or not the learner is registered. This may be intended; confirm before changing it.

### Educator interface

4. **An earlier run carries an at-risk flag the restart itself caused.** Restarting a learner's course ends any open quiz attempt with the reason "Course restarted". The earlier run's page then flags **Failed most recent quiz** from that attempt, so the old run reads as though the learner failed. Seen on Gia Restart's Run 1 after `qa_create_course_restart_scenario`. An attempt ended by a restart shouldn't count as a failed quiz for at-risk flags.
5. **The Learning time panel leaves out course part minimums.** On a learner's course page, the **Learning time** panel lists each topic's minimum but not a course part's minimum. In the minimum learning time demo course, "Part with a total" asks for 2 minutes across its topics, and that requirement doesn't appear anywhere on the educator side. An educator can't see why a learner is held at the end of the part.

### Content and product docs

6. **The minimum learning time demo quiz describes the wrong rule.** `demo_content/functionality_demo_minimum_learning_time/04. Part ending in a quiz/02. quiz/form.md` says "You can submit it only once you have spent four minutes in the course in total". The code stops the learner from *starting* the quiz until the time is met, and the shortfall message appears before the quiz opens. The text should say the quiz opens once the time is met.
7. **The product doc on quiz results doesn't say correct answers are shown.** The quiz results part of `docs/product/learner-experience.md` says a learner sees "which they got wrong" when `quiz_show_incorrect` is on. The results page also shows the correct answer for each wrong question, under **Correct answer**, and there is no separate setting for that. The same document doesn't mention that a course part's minimum learning time is checked when the learner tries to start a quiz at the end of that part.

### Admin Panel

8. **The deadline config form puts its subject last.** On every deadline config add form, the field that says what the policy is for (**Course**, **Cohort**, **Organisation** and so on) sits at the bottom, under nine policy settings. An administrator sets the policy before choosing what it applies to. The subject field should come first.

### Development tooling

9. **`qa_create_fresh_course_learners` fails on its first run for a new learner.** For an email with no account yet, the command raises `LearnerCourseRegistration.DoesNotExist` partway through. Running it a second time succeeds. Seen three times during this work. The command is in `qa_helpers/management/commands/`.

## What is still open

- Bug 1: whether the locked notice belongs on the details page, or whether the redirect should go to the item the learner reached with the notice shown there.
- Bug 3: whether the acquisition copy is meant for everyone. If it is, drop this one.
- Bug 4: whether the fix is in the at-risk rules (ignore attempts ended by a restart) or in how the earlier run's page reads them.

## Out of scope

- Pausing, resuming and extending a learner's course. These have no screens, and `docs/product/roadmap.md` says so. They are planned in `deadlines-4-learner-self-pause` and `deadlines-6-educator-management`.
- The **Notify educators** and **Learners may pause** deadline settings, which save but do nothing yet. That is known and on the roadmap.
