# Research: known complaints about random question pools and retakes

Scope: a quiz draws N questions at random from a pool per sitting. The change is to prefer questions the learner has been served least (unseen first, then seen once, and so on).

Method note: this was a light pass of two web searches. The Moodle tracker page (MDL-6340) could not be fetched, so its status and comments are NOT verified. Items marked "unverified" come from search snippets or general knowledge, not from a read page.

## Complaints and findings by role

### Learners
- Same questions on a retake. Moodle's pool is drawn fresh per attempt. A forum thread titled "randomized questions repeating" shows the complaint. Part of the cause there was duplicate copies of a question in the bank, which look like repeats. (https://moodle.org/mod/forum/discuss.php?d=236679)
- Canvas behaves the same way. A new attempt draws from the bank at random and ignores earlier attempts. (https://community.canvaslms.com/t5/Canvas-Question-Forum/Retaking-quiz-with-randomized-test-bank-questions/m-p/504710)
- Adobe Captivate users report the same thing: "random questions repeating on retakes". (https://community.adobe.com/questions-567/captivate-quiz-random-questions-repeating-on-retakes-212318)

### Educators
- Requests for no-repeat selection exist on several platforms:
  - Canvas Ideas: "New Quizzes: Allow random questions with no repeats". (https://community.canvaslms.com/t5/Idea-Conversations/New-Quizzes-Allow-random-questions-with-no-repeats/m-p/495711)
  - Moodle tracker MDL-6340, "force unique/unseen questions in quiz retakes". Status unverified. (https://tracker-old.moodle.org/browse/MDL-6340)
- Moodle's docs say repeats across attempts are expected, and that the answer is a larger pool. They give no built-in "prefer unused" setting. (https://docs.moodle.org/en/Random_question_type)
- Unfair difficulty between papers. The University of Saskatchewan tells instructors to keep difficulty equal across draws. (https://teaching.usask.ca/articles/2025-03-04-randomizing-canvas-quizzes-using-item-banks.php) Pitt advises separate banks for questions of different point value. (https://teaching.pitt.edu/resources/how-to-create-random-quizzes-in-canvas/)
- A 2019 ASEE paper says pooled random exams can be unfair when pool difficulty varies a lot. It proposes lowering difficulty variance while keeping variety. (https://peer.asee.org/33228.pdf)

### Authors
- Pool size is the lever. Authors are told to make pools much larger than N. Under least-seen-first, a pool barely larger than N exhausts quickly and the behaviour degrades to ordinary random.
- Duplicate or near-duplicate questions in a bank (common after course restores or imports) look like repeats and defeat any "unseen" logic, because the system counts them as different questions.
- Separate banks per difficulty or point value are the standard workaround for unequal papers.

### Admins
- No specific complaint threads found. Likely concerns, unverified: users and pools needing a shared definition of "seen", and behaviour changing for in-flight quizzes after a deploy.

### Compliance auditors
- No sourced auditor complaints found. Reasoned concerns, unverified: they need to reconstruct exactly which questions each learner was served in each attempt, and to see why a given selection was made. A deterministic or logged rule helps. A pure-random draw cannot be replayed.

## Pitfalls to design for (derived from the above)
1. Pool exhaustion: once everything has been seen k times, the rule must tie-break at random within the least-seen tier. Moodle's docs treat repeats as expected, so users will not be surprised by this as long as it is documented.
2. Tiering: within a tier pick at random, and only dip into the next tier for the shortfall. This matches the idea.md wording.
3. Difficulty skew: preferring unseen questions can push learners toward harder, or toward newer, questions if those are the unseen ones. Expect educator complaints about unequal papers across learners.
4. Edited questions: a question edited materially after being served may still count as "seen". Unverified in the sources. Decide whether edits reset the count.
5. Deleted or retired questions: seen counts for deleted questions should not block selection or break the audit trail.
6. Added questions: new questions are unseen and will be favoured immediately, so learners may see all the new ones first.
7. Duplicates: authors' copy-pasted questions defeat the rule.
8. What counts as "served": a question shown in an abandoned or unsubmitted attempt probably counts as seen. Complaint risk if it does not.
9. Concurrent or double-started attempts can race on counts.
10. Count scope: per learner, per quiz (or per pool shared across quizzes). Unspecified in the sources.

## Sources
- https://moodle.org/mod/forum/discuss.php?d=236679
- https://docs.moodle.org/en/Random_question_type
- https://tracker-old.moodle.org/browse/MDL-6340 (title only, from search results)
- https://community.canvaslms.com/t5/Canvas-Question-Forum/Retaking-quiz-with-randomized-test-bank-questions/m-p/504710
- https://community.canvaslms.com/t5/Idea-Conversations/New-Quizzes-Allow-random-questions-with-no-repeats/m-p/495711
- https://teaching.usask.ca/articles/2025-03-04-randomizing-canvas-quizzes-using-item-banks.php
- https://teaching.pitt.edu/resources/how-to-create-random-quizzes-in-canvas/
- https://peer.asee.org/33228.pdf
- https://community.adobe.com/questions-567/captivate-quiz-random-questions-repeating-on-retakes-212318

status: ok
