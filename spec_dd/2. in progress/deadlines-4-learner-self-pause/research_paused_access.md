# Research: what a learner can open while their course is paused

The question: while a course is paused, may the learner open finished lessons, their quiz results
and their scores? Spec 3's idea said "Nothing can be opened while paused. Past results, including
quiz scores, stay visible." The first build of this spec closed everything, results included. This
note checks common practice and what learners and staff ask for.

Web searches covered pause and freeze features on subscription learning platforms, LMS suspended
or inactive enrolments, apprenticeship breaks in learning, and forum threads where people lost
access. No source covers a self-pause in an LMS with deadlines. Several help pages could not be
read (HTTP 403: Dataquest community, Moodle.org, Udacity). Most evidence is vendor help pages and a
few forum threads, so treat it as indicative.

## 1. What platforms do

| Platform | State | Finished lessons | Results and grades |
| --- | --- | --- | --- |
| Udacity | subscription paused | closed: access to classroom content is cut off when the pause starts ([help](https://support.udacity.com/hc/en-us/articles/30477053848845-Pausing-Subscription), via search summary) | not stated |
| Dataquest | plan paused | closed: premium content drops to the free tier ([forum title](https://community.dataquest.io/t/pausing-plan-access-to-completed-courses/468541); the thread exists because learners asked) | not stated |
| DataCamp | subscription paused (1 to 3 months) | not stated during the pause; progress "is saved" ([help](https://support.datacamp.com/hc/en-us/articles/360001532473-Can-I-pause-my-account-)) | not stated |
| Coursera | no pause; cancelling is the nearest | preview mode only | kept: "all of your progress … will be saved, including any grades"; certificates stay in the Certificates tab ([help](https://www.coursera.support/s/article/learner-000001189?language=en_US)) |
| DeepLearning.AI | subscription ended | videos of finished courses stay | quizzes and labs do not; a moderator: "You cannot download the quizzes" ([forum](https://community.deeplearning.ai/t/can-i-still-access-course-materials-after-completing-the-course-and-subscription-is-ended/376671)) |
| Lingoda, Teachery, Preply | pause is billing only | open | open ([Teachery](https://help.teachery.co/en/articles/219-pausing-a-recurring-subscription-or-payment-plan), [Preply](https://help.preply.com/en/articles/15432131-what-happens-when-i-pause-my-subscription): "Nothing about your access changes.") |
| Canvas, inactive enrolment | withdrawn, dropped, transferred | closed | closed: "Inactive students are unable to access the course; this includes assignments, assessments, grades" ([VCU](https://learningsystems.vcu.edu/guidelines--procedures/user-statuses-in-canvas/inactive-student-in-canvas---faqs/)) |
| Canvas, concluded course (default) | term over | read-only | read-only: students "continue to have read-only access to the concluded class's course materials, discussions, and grades" ([MiraCosta](https://tic.miracosta.edu/canvas-end-of-term/)). Instructors can hide Modules and leave Grades visible. |
| Moodle, suspended enrolment | suspended | closed | closed for the learner; staff see them through filters and Grade History ([NMC](https://teaching.nmc.edu/a-new-approach-to-moodle-suspended-users/)). Forum thread title: "Suspended student on course level can't see own work" ([moodle.org](https://moodle.org/mod/forum/discuss.php?d=468546)) |
| UK apprenticeship break in learning | break of 4 to 6 weeks or more | closed: no learning or resources, no submissions ([BCU guidance](https://bcuassets.blob.core.windows.net/docs/csu2024451-apprenticeships-ops-guidancev2interactive6-1-24-133807165329493001.pdf)) | account stays; the hub keeps a record of past breaks ([Datalaw](https://datalaw.crisp.help/en/article/how-to-access-your-apprenticeship-hub-1lwxiyf/)) |

Pattern: when a pause or suspension is a real stop (not just a billing change), **lessons close**.
**Results** split: the concluded-course and cancel paths keep grades and certificates visible,
while the suspended and inactive paths hide everything. Those are the paths where people complain
(section 2).

## 2. What learners and staff complain about or ask for

- **Losing their own record.** "Suspended student … can't see own work" (Moodle). DeepLearning.AI
  learners asking how to keep quizzes before access ends, and being told to download everything
  first. Moodle teachers finding quiz grades and completions gone after auto-unenrolment
  ([moodle.org](https://moodle.org/mod/forum/discuss.php?d=351846)). Canvas students whose quiz
  results vanished after a move ([Instructure](https://community.canvaslms.com/t5/Canvas-Question-Forum/Student-moved-class-and-their-quiz-results-disappeared/m-p/614994)).
  The complaint is always about results and work, never about not being able to re-read a lesson.
- **Pause should freeze, not reset.** A course operator wants a pause that "freezes access
  immediately", "preserves the student's current drip progress" and "prevents new lessons from
  unlocking while paused", resuming "exactly where the student left off"
  ([HighLevel ideas, Jul 2026](https://ideas.gohighlevel.com/memberships/p/nightmare-pause-course-access-without-removing-them-from-the-course)).
  The staff view treats a pause as a freeze of the content.
- **Records needed for others.** Students under a hold who need grades for an employer are pointed
  to workarounds ([Millersville](https://www.millersville.edu/registrar/gradesandrecords/),
  [Penn](https://srfs.upenn.edu/student-records/grades)). FLS courses include compliance and
  CPD training, where a learner may be asked for a score mid-pause.
- **Review before resuming.** Re-entry guidance says retrieval practice beats rereading, and a short
  check-in on return is what helps
  ([refresher training](https://drjodypeleolazar.substack.com/p/what-people-need-from-refresher-training)).
  That is an argument for review after resume, not for reading lessons during the pause.

## 3. FLS context

- The pause shifts every unmet deadline and the time limit by the time paused. Letting a learner
  read lessons while the clock is stopped gives them free study time no one else gets. Lesson
  content is where that matters; a past score cannot be improved by looking at it.
- The code already holds "a learner is always entitled to the score they earned"
  (`_read_only_route_redirect` docstring, `views.py`). Closed items and ended access both keep
  completed results open. Closing results only for a pause would make the pause stricter than
  ended access, though a pause is temporary and the learner chose it.
- The user's direction for this spec: the paused player shows the outline, no navigation, and the
  paused panel in place of content.

## 4. Recommendation

**Lessons closed, results visible: option 2.**

- Finished lessons stay closed while paused. This matches the platforms that treat pause as a real
  stop, matches staff wanting a freeze, keeps the stopped clock from becoming free study time, and
  is what the user asked for.
- Completed quiz results stay visible, read-only with no retry. This keeps spec 3's "past results
  stay visible" rule and FLS's rule that a learner keeps the score they earned. It avoids the
  complaint seen most often: losing your own record. And it stays consistent with ended access and
  closed items.
- The outline still links nowhere, as the user asked. Results are reached from the paused panel:
  a short "Your results" list under the pause text, one line per completed quiz with its score,
  each linking to its results page. The results page shows the outline unlinked and a link back
  to the paused panel, with no retry, Next or Previous.

Options 1 (close everything) and 3 (spec 3, finished lessons readable) lose on one point each:
option 1 takes away the learner's own scores; option 3 gives study time on a stopped clock and
contradicts "don't show the content".
