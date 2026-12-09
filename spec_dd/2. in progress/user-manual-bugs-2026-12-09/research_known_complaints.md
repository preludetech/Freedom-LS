# Research: known complaints for this kind of work

Evidence is thin and mostly anecdotal. One web search per theme, no deeper reading. Findings are tied to the bugs in `idea.md`. Other systems keep their own terms.

## Bug 1: silent redirect from locked content

- Moodle MDL-85536: a student who follows a restricted section is scrolled to the top of the course page. They see "[section] is unavailable" with no reason and no conditions. Source: https://tracker-old.moodle.org/browse/MDL-85536
- Moodle MDL-39504 (fixed in 2.4.3): the error for a hidden section did not say what the learner had to do, so the message was reworded. Source: https://tracker-old.moodle.org/browse/MDL-39504
- Moodle docs: "greyed out" restricted items show a reason. Fully hidden ones show nothing and are the more confusing option. Source: https://docs.moodle.org/503/en/Restrict_access_settings

Shape for the fix:
- A redirect without a message is a known complaint, not just a Freedom LS oversight.
- The notice should say why (finish the previous item first) and what to do next, as MDL-39504 asked.
- Put the notice where the learner lands. If the redirect goes to the details page, the notice goes there. If it goes to the item they reached, it goes there.
- Offering a link to the item they reached answers "what do I do now".

## Bug 2: Resume/Continue goes to the start

- Articulate Rise 360 users report the overview page's Resume button always starts at lesson 1 unless the learner leaves the course and relaunches it. Sources: https://community.articulate.com/discussions/rise-360/resume-course-button-not-working-as-expected and https://community.articulate.com/discussions/rise-360/start-continue-button-on-home-page
- Other threads report resume dropping learners on the first page, or on slide 1 after completion. Sources: https://community.articulate.com/discussions/articulate-storyline/resuming-html5-course-always-starts-on-first-page and https://community.articulate.com/discussions/articulate-storyline/the-course-doesn-t-resume-properly-once-it-s-completed

Shape for the fix:
- The complaint is that two entry points to one course disagree. Here the dashboard card resumes and the details button does not.
- Both should use one shared "next item" function. A test could assert they agree.
- Cover three states: no progress, in progress, finished. The idea names the first and last as already handled.

## Bug 3: enrolled learners see enrol copy

- LearnWorlds swaps its enrol button to "Continue" for enrolled users and sends them to the player. Source: https://support.learnworlds.com/support/solutions/articles/12000086995
- Forum threads about enrol buttons shown to learners who already have access treat it as a bug, with the page not reading the learner's status. Examples: https://community.oracle.com/CustomerConnect/discussion/776283/enroll-button-is-visible-in-course-even-though-learner-default-enrollment-setting-is-none and https://divibooster.com/?p=343775
- Teachable separates school enrolment from course enrolment, so "enrolled" can mean different things on one page. Source: https://intercom.help/teachableknowledgebase/en/articles/11682462-school-and-course-enrollment

Shape for the fix:
- No source defends sign-up copy for a registered learner. This leans towards the copy being a bug.
- The decision still belongs to the user, since the idea marks it as possibly intended.
- If kept, show it only to learners who are not registered. A registered learner could instead get status copy such as "You're enrolled" or "Free access".

## Bug 4: reset or voided attempts still feed at-risk flags

- Canvas New Quizzes: resetting a test student does not delete attempts, and they stay in reports. Sources: https://kb.wisc.edu/luwmad/153910 and https://community.canvaslms.com/t5/Canvas-Ideas/New-Quizzes-Delete-test-student-attempts-when-test-student-is/idi-p/545559
- Moodle MDL-29447: a course reset left quiz attempts in the results block and chart. Source: https://tracker-old.moodle.org/browse/MDL-29447
- Canvas: educators ask for a way to clear an attempt. Source: https://community.canvaslms.com/t5/Canvas-Question-Forum/Clear-Quiz-Attempt/m-p/442244

Shape for the fix:
- The pattern is reports reading raw attempts after an admin action. The complaint is stale data in analytics.
- This favours fixing the at-risk rule (ignore attempts ended by a restart) over patching the earlier run's page. Every other consumer of the attempts then stays correct.
- Add a test that a restart-ended attempt does not raise "Failed most recent quiz". Check that the flag still fires for a real failed attempt.
- I found no source on at-risk analytics specifically.

## Bug 5: minimum time that learners and educators can't see

- Rise 360 has no built-in minimum time. Teams use custom scripts or pop-ups. Sources: https://community.articulate.com/discussions/discuss/adding-a-timer-into-rise-to-ensure-a-minimum-amount-of-time-is-spent-on-each-les/921519/replies/921536 and https://community.articulate.com/discussions/articulate-presenter/minimum-time-spent-in-a-course
- A greyed Next button during a timer is mistaken for a freeze. One thread describes learners finishing a "navigation restricted" course early. Sources: https://community.articulate.com/discussions/discuss/2-hr-navigation-restricted-course-finished-in-10-minutes/668826 and https://community.articulate.com/discussions/rise-360/too-fast-to-complete
- Advice in these threads: show a visible timer and tell learners about time limits up front.

Shape for the fix:
- A hold without a visible reason is the core complaint. Educators need the same list of minimums the learner is held by. The panel should include course part minimums, not just topic minimums, so an educator can answer "why is this learner held?".
- Learner-side shortfall messaging already exists. Keep the educator wording consistent with it.
- No source covered educator-side visibility directly.

## Bugs 6 and 7: quiz review and the correct answers

- Moodle splits "Right answer" from "Whether correct" in its review options. Instructors find the right-answer summary uninformative, and settings across the time columns confuse them. Sources: https://docs.moodle.org/39/en/How_can_we_show_our_students_only_the_wrong_answers and https://stolafcarleton.teamdynamix.com/TDClient/1893/StOlaf/KB/Article/147541/Setting-Review-Options-for-a-Moodle-quiz
- Moodle MDL-81524: some question types ignore the "Right answer" option. Source: https://tracker-old.moodle.org/browse/MDL-81524
- Moodle forum: answers appearing early are usually the "during the attempt" column. Source: https://moodle.org/mod/forum/discuss.php?d=390799

Shape for the fix:
- Docs and the product should agree on what `quiz_show_incorrect` reveals. Moodle's own docs have a page just on "show only wrong answers", so this is a common point of confusion.
- State plainly that wrong questions show their correct answer and that no separate setting controls it.
- Check demo and manual wording for any promise of a rule the code does not enforce (bug 6: "submit" versus "start").

## Bug 9: seed scripts that fail on first run

- I found no sources. The bug looks like a missing-row race: the command reads a `LearnerCourseRegistration` before it exists for a new user. The fix is to create the registration, or get it through `get_or_create`, in the command. A test that runs the command twice on a new email would cover it.

## Not covered

- Bug 8, form field order. This is a plain usability fix and had no research need.

status: ok
