# Research: best practices for least-seen-first question draws

## Summary

Least-seen-first is a sound, simple form of item-exposure control. It is the deterministic cousin of the exposure-control methods in the testing literature. Most of those methods target adaptive tests, so only the principles carry over. I found no public SACAA, ICAO, EASA or FAA rule that dictates a draw algorithm for a question pool. Treat regulator points below as unverified.

## Findings

1. **Item-exposure control aims to stop any item being over-used and to use the whole pool.**
   - Randomesque picks at random among a small set of best candidates. It gives low maximum exposure but can leave about 30% of the pool unused.
   - Sympson-Hetter caps per-item exposure with probabilities. It controls the maximum rate but uses the pool poorly.
   - Progressive-restricted methods improve pool use.
   - Sources: https://repositories.lib.utexas.edu/handle/2152/11922?show=full, https://www.ets.org/research/policy_research_reports/publications/report/1993/hxkn.html
   - Implication: least-seen-first with a random tie-break within each count tier gives the full pool use that capped-probability methods lack. It is also easy to audit.

2. **Two properties to preserve.**
   - Randomness within a tier. Do not pick the same "first N" of a tier each time, or learners can predict papers.
   - Fair difficulty and coverage. A draw that ignores blueprint, topic or difficulty can make papers unequal. If the quiz has a topic or section structure, draw per section or tier within it, not across the whole pool. This is established test-assembly practice and is not specific to any one source.

3. **Retake rotation.**
   - The widely used approach is to serve unseen items first on retakes, then recycle. This matches the idea.
   - Once the pool is exhausted, the "seen N times" tiers act as an automatic recycling policy. This is the intended behaviour.
   - Edge cases:
     - A pool that has fewer questions than N.
     - A pool that is only slightly bigger than N. Papers then overlap heavily, so tell authors the pool should be several times N to benefit.

4. **Define "seen" as served.** Counting served-but-unanswered questions as seen (as decided in answers.md) is conservative and protects exposure. It also stops learners from refreshing or abandoning a sitting to scout questions. Record the served paper, not the answers, as the source of truth, so counts are auditable.

5. **Grouped items (passages or testlets).**
   - Items sharing a stimulus must be treated as one unit (a testlet). Serve the whole group or none of it, and keep the group's order stable.
   - Exposure is counted per unit.
   - Take care with the slot count. A group larger than the remaining slots must either be skipped for a later tier or be allowed to overshoot N. Decide this explicitly.
   - Testlet exposure research: https://repositories.lib.utexas.edu/handle/2152/11922?show=full
   - The "highest count in the group" rule chosen in answers.md is conservative and consistent with this.

6. **Regulator context (SACAA and others).**
   - SACAA publishes exam administration details at https://www.caa.co.za/industry-information/personnel-licensing/examinations/. The Civil Aviation Regulations have retesting provisions, for example Part 63.01.13 (https://api.acts.co.za/civil-aviation-act-2009/nr425_63_01_13_retesting_.php) and Part 64.02.3 (cabin crew theory). The search snippets did not show the wording, so I could not confirm what they require. Anyone relying on them should read the full text.
   - Australia's CASA requires re-training before a failed exam is re-sat and a report after repeated failures (https://www.casa.gov.au/licences-and-certificates/pilots/pilot-and-flight-crew-exams/after-exam/what-happens-if-you-fail-exam). This is a policy on retake gating, not on the draw.
   - I found nothing from EASA, ICAO or FAA on avoiding repeat questions on a retake.
   - Practical expectation: regulators and auditors care that papers are traceable. Keep a record of which questions were served on each sitting, and that the draw rule is deterministic and documentable.

## Recommendations for the spec

- Tier by served count, then random within each tier. Fill N slots from the lowest tier first.
- Count served, not answered, across all sittings for the quiz, including after restarts. This is already decided.
- Treat each keep-together group as one unit with a count of its most-seen member. Decide the overflow rule when a group does not fit the remaining slots.
- Use a persisted record of served questions per sitting as the single source of truth for counts. Check whether this record already exists.
- Test:
  - Tier ordering.
  - Pool smaller than N.
  - Exactly N.
  - Group overflow.
  - Counts carried over after a restart.
- Document for authors that the pool should be larger than N, preferably by several times, for real rotation to occur.
- Confirm SACAA's retake and question-bank expectations directly with the SACAA Examinations Department before claiming compliance.

## Gaps

No authoritative source found for regulator rules on question-bank rotation. The web search covered exposure control mostly for adaptive tests.

status: ok
