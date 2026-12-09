# Research: reference implementations of "least-seen-first" random question selection

Question: how do other LMSs draw N questions from a pool so that later attempts prefer questions the learner has not been served?

## Summary

| System | Prefers unseen/least-seen? | Notes |
|---|---|---|
| Moodle | Yes, in core (random question loader) | Closest match to our idea. Count per question, bucket by count, shuffle inside bucket, take lowest bucket first. |
| ILIAS | Yes, option "Prefer least used questions" | Same tiered idea. Accepted as a 100% version with no percentage setting. |
| Canvas (Classic groups, New Quizzes item banks) | No | Independent random draw per attempt. Previous attempts ignored. Repeats are a known complaint. |
| Open edX (library content / randomized content block) | No | Selection is persisted per learner. No "unseen" logic found. |
| Blackboard (random blocks, question sets) | No evidence | Random per student. Advice is to make the pool bigger than the number drawn. |
| TalentLMS | Not determined | Searches returned nothing. |

Moodle's algorithm is the direct precedent for the idea in `idea.md`.

## Moodle (the reference algorithm)

Source: `question/classes/bank/random_question_loader.php` (read via a mirror of master; see URLs). Moodle's developer docs page on the random question type describes only the older shuffle-and-exclude behaviour and says nothing about usage.

Class docblock, quoted:
- "we will always return a question from among those elegible that has been used the fewest times."
- "within one instantiation of this class, we will never return a given question more than once"

How "used" is counted:
- The loader is built with a `qubaid_condition` (a set of question usages, that is, the attempts to count) and an optional `$usedquestions` seed.
- A finder method returns `questionid => prevusecount`, counting rows in the question attempts table that match the usage condition. The count is per question, over those attempts. The finder sorts ascending by count ("increasing (count previous uses)").
- The finder has deprecated `get_questions_from_categories_with_usage_counts()` and `..._and_tags_with_usage_counts()` (deprecated in 4.3 and delegating).
- From memory, not verified in the fetched pages: the quiz passes a usage condition covering the current user's attempts at that quiz, so the count is per learner per quiz. Verify against `mod/quiz` before relying on it.
- The finder only returns questions that are "ready", the highest version of each question bank entry, and top-level (no subquestions).

Selection algorithm:
1. Load candidates for a category (cached per category, subcategory flag, tag ids).
2. Skip any id already in `$recentlyusedquestions` (questions picked earlier in this same paper).
3. Group the rest into buckets keyed by prior use count: `$idsbyusecount[count][]`.
4. `shuffle()` each bucket once, at load time.
5. `ksort()` buckets so the lowest count is first.
6. `get_next_question_id()` takes the first id of the first (lowest-count) bucket and calls `use_question()`.
7. `use_question()` removes the id from every cached bucket and drops buckets left empty. So when the lowest bucket runs out, the next call falls through to the next-lowest count automatically.

Properties worth copying:
- Tie-breaking is uniform random within a count tier (one shuffle, then sequential pop).
- The fall-through to higher tiers is implicit and needs no special case. It gives exactly "unseen, then seen once, then seen twice, and so on".
- Within one paper a question is never repeated.
- Randomness is applied at load, not per pick, so later picks in the same paper are cheap.

Subcategories and grouping:
- A random slot has a category plus an "include subcategories" flag. With the flag set, the pool is the category and all descendants (`question_categorylist`). Cache keys differ per (category, flag, tags).
- Counting is per question, not per category or per group. The pool is flattened before tiering.
- Several random slots in one quiz share the same loader, so `recentlyusedquestions` prevents the same question being drawn by two slots in one paper.

Reset behaviour: none found. Counts accumulate over all counted attempts. There is no "all seen, start again" step, because the tiering handles it: once every question has count k, they all sit in the same bucket and are drawn randomly again.

Related tracker item: MDL-6340 "force unique/unseen questions in quiz retakes". The request is for a 100-question pool, 25 per attempt, four attempts covering all 100 with no repeats. I could not load the tracker, so its resolution is unknown. The loader above is how core now behaves for random slots. Moodle docs say a retake draws different random questions from earlier attempts, which fits the loader.

Related caveat: the quiz setting that makes every attempt by the same student reuse the same questions (an admin option, off by default) defeats randomisation across attempts.

## ILIAS

Source: ILIAS Feature Wiki page on "rated question selection" / "Prefer least used questions" (a proposal page with discussion).
- Usage count: "simply counts how many times a question has already been processed", via an extra table or a database query. It is framed per learner and per earlier test pass.
- Original proposal (2011): with probability 0.7, draw from the least-used set; otherwise draw at random.
- 2013 plan: compute the minimum frequency y. Draw n questions randomly from those with frequency y. If fewer than n exist, draw the rest randomly from the higher-frequency group.
- Decision (30 Sep 2013): accept a "100% version" with no percentage setting, as a checkbox "Prefer least used questions". Info text: questions are used a second time only after all others have been used once.
- Order of the questions within the paper is always random.
- Tie-breaking: random within the frequency group. Pools and question groups, and reset: not addressed on the page. A comment notes a pool may hold several weight groups, which complicates picking.
- The wiki also notes that plain random selection makes it very likely a learner has not seen every question in the pool even after several passes. This is the problem in `idea.md`.
- Caveat: the page is a feature proposal. I did not confirm the shipped default (on or off).

Note one difference from Moodle: ILIAS's fall-through draws "the rest" at random from all higher-frequency questions as one group, where Moodle takes the next-lowest tier strictly. `idea.md` asks for the strict tier-by-tier version (unseen, then once, then twice), which is Moodle's.

## Canvas

- Classic Quizzes question groups and New Quizzes item banks ("Random" option, with a count) draw at random for each attempt.
- A Canvas community answer says Canvas "does not use the list of previous questions when determining which questions to give for the current attempt". Another reply says Classic Quizzes never guaranteed a completely different set per attempt.
- Learners report repeats; also reports of repeats within one quiz in New Quizzes. The standard advice is a larger bank.
- New Quizzes has no direct equivalent of Classic question groups (pick N of M from a bank per group), according to forum replies.
- Grouping, tie-breaking and reset: not applicable, since no usage is tracked.

## Open edX (Randomized Content Block / library content)

- Author sets a source library, an optional problem type filter and `max_count`. The LMS picks a random subset of size `max_count` per learner.
- The chosen children are stored in per-learner state (a `selected` field), so the same learner sees the same subset. The code comment says this is kept so student data is not lost. A design spec says the selection is not reshuffled if the pool and `max_count` are unchanged, a removed block is dropped from learners' selections, and the selection is topped up if it falls short of `max_count`.
- A "reset" via attempts or a re-draw that avoids previously selected children: not found. I could not read `ItemBankMixin` / `library_tools`, so this is unconfirmed.
- Lesson: persisted selection is a different model, one fixed draw per learner, and does not answer our question.

## Blackboard Learn

- Random blocks draw from pools; question sets can draw from pools and other tests. Draws are random per student.
- No documented avoidance of questions from previous attempts. University advice: draw fewer than the pool size to get a different set each time.

## TalentLMS

- Searches returned nothing. Not determined.

## Takeaways for the spec

1. Moodle and ILIAS both count prior serves per question per learner. Moodle counts rows of question attempts in the learner's earlier attempts, which for us would be questions served on earlier attempts (served, not answered, if the idea means "served").
2. Moodle's tiering design is strictly lowest count first, shuffled within a tier, and fall-through when a tier is exhausted. This matches `idea.md` exactly.
3. Excluding questions already chosen in the current paper is a separate guard (`recentlyusedquestions`) and is needed when several slots or groups share a pool.
4. Neither system has a reset. Counts only grow, and the tiering naturally returns to random once all counts are equal. Specify explicitly whether our counts include in-progress or abandoned attempts, and whether retired or edited questions keep their counts.
5. If our pool has sub-groups (like Moodle subcategories), decide whether tiers are computed over the flattened pool (Moodle) or per group.
6. Canvas, Open edX and Blackboard give no precedent for this feature; they are the "plain random" baseline.

## References

- Moodle random question loader (mirror of master): https://git.interlegis.leg.br/ILB/moodle/src/branch/master/question/classes/bank/random_question_loader.php
- Moodle random question type (dev docs): https://docs.moodle.org/dev/Random_question_type
- Moodle question finder (4.5 stable, `question/engine/bank.php`): https://raw.githubusercontent.com/moodle/moodle/MOODLE_405_STABLE/question/engine/bank.php
- Moodle MDL-6340 (not loadable): https://tracker-old.moodle.org/browse/MDL-6340
- Moodle forum on repeated questions: https://moodle.org/mod/forum/discuss.php?d=257898
- ILIAS Feature Wiki, "Prefer least used questions": https://docu.ilias.de/go/wiki/wpage_1373_1357
- Canvas community, item bank repeats: https://community.canvaslms.com/t5/Canvas-Question-Forum/Item-Bank-Random-option-keeps-using-exact-same-questions/m-p/567097
- Canvas community, multiple attempts with random questions: https://community.canvaslms.com/thread/41947
- Open edX Randomized Content: https://openedx.atlassian.net/wiki/spaces/OEPM/pages/3945234802/Randomized+Content
- Open edX docs: https://docs.openedx.org/en/open-release-sumac.master/educators/concepts/exercise_tools/randomized_content.html
- Blackboard Random Block: https://help.blackboard.com/Learn/Instructor/Original/Tests_Pools_Surveys/Reuse_Questions/Random_Block
- Blackboard Question Sets: https://help.blackboard.com/Learn/Instructor/Original/Tests_Pools_Surveys/Reuse_Questions/Question_Sets

status: ok
