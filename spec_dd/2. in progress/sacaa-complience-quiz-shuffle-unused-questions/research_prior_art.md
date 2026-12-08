# Research: prior art for least-seen-first quiz draws

Question: what has already been tried, here or elsewhere, and what happened?
Labels: (c) read from a file in this repo; (w) web page read or search summary; (i) inference. No shell was available, so `git log` was not run; history comes from spec files and the current code.

## Here (FreedomLS)

1. **The ask was first raised, then cut as "not too complicated" only.** `spec_dd/3. done/2026-11-24_17:39_sacaa-compliance/idea.md` l.15 (c): "if it's not too complicated, try to first draw questions the user has not seen, or seen recently". The parent was split into four specs (`spec-order.md` in the same folder), and the pool spec took only the plain draw.
2. **Ruled out of the pool spec, deliberately.**
   - `spec_dd/3. done/2026-11-24_10:32_sacaa-compliance-3-question-pools/research_best_practices.md` l.36 (c): excluding previously seen questions "needs history and shrinks the effective pool, so it is a later feature; the spec need only say retakes are independent."
   - `.../research_known_complaints.md` l.41 (c): "No 'unseen first' rule, and none is wanted (out of scope)." The open item recorded was authoring guidance on pool size vs N.
   - `.../research_prior_art.md` l.41, l.78 (c): a retake's difference "is only as strong as the pool/N ratio"; a draw of all items is only a reorder. Docs should say a retake may repeat questions, and QA should cover a failing learner's retake getting a fresh draw. `.../research_ux_patterns.md` l.75 (c): do not promise "all new questions" in the UI.
   - `.../research_reference_implementations.md` s6 point 7 (c): only Moodle's loader, and a proposed ILIAS option, prefer unseen; "If SACAA needs 'no repeats on retake', that is a separate rule." This idea is that rule.
3. **Maths already worked out.** `.../research_best_practices.md` l.31, l.77 (c): expected retake overlap is about N/M of the paper (N²/M questions); M >= 2N is a sound warning threshold (inference). Least-seen-first removes this overlap until the pool is exhausted, then degrades to the tiers.
4. **What the code does today.** `freedom_ls/form_engine/served_paper.py` (c): `build_served_paper(form)` takes only the form, not the learner. `_drawn_units` uses `_scope_rng(seed, f"draw:{page.id}")` and `rng.sample(range(len(units)), min(page.draw, len(units)))`, then sorts indices to keep authored order. The generator is scoped per page, so shuffle knobs and edits to other pages do not change a draw for the same seed; the docstring promises this. The stored lists are the record, not the seed (comment at the end of `build_served_paper`). Consequence (i): a tiered draw needs the learner (or their earlier served papers) passed in, and it must keep the per-page scoped RNG and the `1 <= draw <= units` rule. A draw above the unit count already serves every unit.
5. **Draw units are groups, not only questions.** `shuffle_units` / `units.py` and the pool idea (c): a draw unit is a keep-together group or a lone question. This is why answers.md's "highest count in the group" rule is needed; no outside system has this problem (see the note on Open edX and QTI below).
6. **The served paper is the "seen" record.** `sacaa-compliance-1-served-paper-record` (c) persists pages and children per sitting and never rewrites it; answers.md already defines "seen" as served on any earlier paper (including abandoned or timed-out sittings). The pool spec's `research_known_complaints.md` l.46 (c) lists "deleting a drawn question after attempts began is not covered" as open. Related for counts: `sacaa-compliance-content-versions-and-access-2-retire-removed-content` (done) retires removed content, so history can reference question ids that no longer exist or are no longer live (i); counts for those must be ignored without error.
7. **Memorisation concern already recorded.** `spec_dd/3. done/2026-11-21_11:09_sacaa-compliance-2-shuffle/research_randomization_ux_integrity.md` l.193, l.251 (c): a published question set means later cohorts memorise answers, not knowledge; shuffling limits the benefit of memorising a sequence. Least-seen-first works the other way: it makes a repeat-sitting learner see more of the bank sooner, so a learner who retakes enough can see the whole bank. Whether that matters for SACAA is a spec decision (i).
8. **Retake QA exists.** `.../sacaa-compliance-3-question-pools/3. frontend_qa.md` Test 5 (c): "a retake draws afresh, and another learner gets their own draw". It asserts at least one page differs; that test would need rewriting to assert the unseen-first outcome with small pools.

Deferred, not rejected: nothing in the repo says the feature is wrong, only that it needs history and was left for later.

## Elsewhere

### Moodle (the only shipping precedent)

- **Moodle does prefer least-used questions.** `random_question_loader` (MOODLE_405_STABLE) (w, read via fetch of the source): one SQL query returns each eligible question id with a `previous_attempts` count, a correlated `COUNT` over `question_attempts` filtered by `qubaid_condition` (the learner's earlier attempts at this quiz). Ids are grouped into tiers by count, `ksort`ed, and each tier is `shuffle`d once at load; `get_next_filtered_question_id` takes the first id of the lowest tier; `use_question` bumps the count and removes the id from the cache so a single attempt gets no duplicates. The docblock says it "will always return a question from among those eligible that has been used the fewest times." This is exactly the idea's tier-then-random design. Source: https://raw.githubusercontent.com/moodle/moodle/MOODLE_405_STABLE/question/classes/local/bank/random_question_loader.php
- **Caveat on a web search summary.** One search summary claimed Moodle has no "least used" rule. The loader source above contradicts that; treat that summary as wrong. Moodle's user docs do not advertise the behaviour: https://docs.moodle.org/502/en/Random_question_type says only that each attempt is likely to get a new selection.
- **Performance, as observed from the loader code (my reading, the code has no notes on it):** the correlated subquery runs once per candidate question; the whole eligible set is loaded and shuffled in memory to pick one question; cache is per filter hash. Fine for banks of hundreds, costly for thousands. For FLS, the pool is one page's units, so the set is small (i), and counts can come from one query over the learner's earlier `served_paper` rows rather than per-question subqueries.
- **Per-slot draw.** Moodle draws one question per slot, excluding already-chosen ids (`quiz_start_new_attempt()` in `mod/quiz/locallib.php`; `.../research_reference_implementations.md` s1 in the pool spec). FLS draws N in one pass; a within-tier sample must still not exceed N total, and a tier that is only partly needed is sampled randomly (i).
- **Feature request MDL-6340, "force unique/unseen questions in quiz retakes"** (w, search summary only; the tracker page body would not load, so status and resolution are unconfirmed). The reporter's example is a 100-question pool building 25-question quizzes, wanting every retake fully unseen. This is the strict variant (never repeat); the least-seen-first tiers are the soft variant that never fails when the pool runs out. https://tracker-old.moodle.org/browse/MDL-6340 (also https://moodle.atlassian.net/browse/MDL-6340)
- **Related Moodle items.** MDL-34597: "build on previous attempt" fails with Deferred Feedback/adaptive modes (it can pull only missed questions on a retake in 1.9) (w). Forum https://moodle.org/mod/forum/discuss.php?d=257898: retakes returning identical questions when "each attempt builds on last" is set. MDL-42598: a variant seed derived from user id, question and attempt number produced duplicates across duplicated quizzes (https://tracker-old.moodle.org/browse/MDL-42598); lesson (i): derive the draw from stored history, not from a formula of attempt number.
- **Third-party reporting.** The "Random question summary" report plugin lists possible questions and usage stats per random question so authors can spot over-exposed items, without changing selection: https://moodle.org/plugins/quiz_randomsummary (w).

### ILIAS, Open edX, QTI, Canvas

- **ILIAS:** a "least used questions" draw (prefer questions the user had in a previous pass) is only a proposal on the Feature Wiki (w, doc-level): https://docu.ilias.de/go/wiki/wpage_5279_1357 . ILIAS also freezes a random test's question sets once participants exist, to keep results comparable; relevant because editing a pool after sittings changes what counts mean.
- **Open edX `library_content`:** persists the learner's selected ids for the whole course run, tops up, and offers a "Reset Problems" action to redraw. No least-seen logic (c, via pool spec `research_reference_implementations.md` s2). Not a precedent for history across sittings.
- **QTI `selection` and Canvas question groups:** uniform random without replacement per attempt; no history (c, via the same file s3 and `research_question_bank_patterns.md`). QTI and Open edX draw whole sections, but neither has per-unit exposure counts, so the "highest count in the group" rule has no outside precedent; it is an FLS design choice (i).

## Lessons for the spec (all inference)

1. A tiered draw is a proven design (Moodle). The core algorithm is: count per unit, sort by count, take whole tiers while they fit in N, sample randomly within the tier that straddles N.
2. Keep the draw reproducible per page via the existing `_scope_rng(seed, f"draw:{page.id}")` and persist the result in the served paper as today; do not rebuild from history on read.
3. Compute counts in one query over the learner's earlier served papers for the quiz, not per question (Moodle's per-candidate subquery is the cost to avoid). Counts of ids no longer on the page are ignored.
4. Pool smaller than N is already handled (serve all). With tiers, "seen once for everything" simply becomes one tier and behaves like today's uniform draw, so small pools lose nothing.
5. Not-requested items previously flagged but not owned by this spec: pool-size authoring guidance; the "retake may repeat questions" learner wording (should now say fewer repeats, not none); rewriting QA Test 5.
6. Risk to name: a learner who retakes many times can be shown the whole bank, which helps memorisation (point 7 above).

## Reference URLs

- https://raw.githubusercontent.com/moodle/moodle/MOODLE_405_STABLE/question/classes/local/bank/random_question_loader.php
- https://tracker-old.moodle.org/browse/MDL-6340
- https://moodle.atlassian.net/browse/MDL-6340
- https://tracker-old.moodle.org/browse/MDL-34597
- https://tracker-old.moodle.org/browse/MDL-42598
- https://docs.moodle.org/502/en/Random_question_type
- https://moodle.org/mod/forum/discuss.php?d=257898
- https://moodle.org/plugins/quiz_randomsummary
- https://docu.ilias.de/go/wiki/wpage_5279_1357

status: ok
