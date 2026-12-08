# Research: best practices for a DRY, orienting, role-aware user manual

Spec: improve-user-docs-plugin. Topic: `best_practices`.

Method note: Diataxis, Google style guide (procedures), Write the Docs principles and the DITA conref spec were fetched and read. GitLab's availability page held no roles guidance. Points marked "(from background knowledge)" were not re-fetched, so verify them before quoting.

## 1. Findings by question

### 1.1 Topic-based authoring and reuse
- DITA splits content into concept (what and why), task (steps) and reference (look-up facts). Each topic stands alone and is reused by link or by content reference (conref), not by copy. (DITA conref: https://docs.oasis-open.org/dita/dita/v1.3/errata02/os/complete/part3-all-inclusive/archSpec/base/conref.html)
- Diataxis says a how-to guide covers one goal. It holds action only and links to explanation and reference instead of embedding them. Do not list every option: "refer to" the reference. (https://diataxis.fr/how-to-guides/)
- Write the Docs principles "Unique" (avoid overlapping content across sources) and "ARID" (minimise repetition, accept some restating where it helps). They match the idea's "DRY, but clarity first". (https://www.writethedocs.org/guide/writing/docs-principles/)
- "Every Page is Page One" (Mark Baker) says readers land on a page from search, not from the start of a manual. Each page must therefore say who it is for, what it covers and what it assumes. It must also link what it assumes. (https://everypageispageone.com/, from background knowledge)
- GitLab asks that every topic be a concept, task, reference or troubleshooting type. It rejects topics of one or two sentences and pages made only of links. (https://docs.gitlab.com/development/documentation/topic_types/) Implication: a shared flow page such as "navigate to the educator interface" must be a real task page with enough content, not a stub.

### 1.2 Repeat or link prerequisite navigation
- Google: "give only the best method, and link to earlier procedures instead of repeating them." Where several procedures sit under one page, restate the context ("In X, ...") at the start of each. (https://developers.google.com/style/procedures)
- Google also says to tell the reader up front what they need, so they can prepare.
- The Write the Docs "Cumulative" principle says to put prerequisites first. (same URL as above)
- Microsoft and Atlassian style (from background knowledge): link to the prerequisite, and keep the one clause that places the reader ("From the Educator interface, ...").
- Resulting rule of thumb: link the flow, and keep a short in-line anchor of where the step happens. This matches answer 2 in answers.md (one linked step, no repeated screenshots).

### 1.3 Orienting the reader on each screen
- Google: "where before what", naming the page or tool first, then the action. State the goal before the action ("To start a document, click..."). (https://developers.google.com/style/procedures)
- Google: add an introductory sentence only when it gives context the heading does not. Avoid "above" and "below". Add a screenshot when a control is hard to find.
- Diataxis keeps explanation out of how-to guides because it interrupts the work. The tension with the idea is resolved by keeping orientation to one short sentence per screen and sending longer material to a concept page. (https://diataxis.fr/how-to-guides/)
- Common pattern (Microsoft and Atlassian, from background knowledge): a one-sentence screen lead-in such as "The **Content** tab lists every topic in the course. Here you can ...", placed before the action, only on the first appearance of a screen.
- Write the Docs "Skimmable": lead with the key concept, use descriptive headings. (https://www.writethedocs.org/guide/writing/docs-principles/)

### 1.4 Role and permission matrices
- DITA and Diataxis treat a roles-by-capability table as reference: look-up facts, one place, linked from tasks. (https://diataxis.fr/how-to-guides/ for the "link to reference" rule)
- Established pattern (GitLab, Atlassian, Slack, GitHub: from background knowledge): one canonical permissions reference page, a table with rows of capability and columns of role. Task pages state the minimum role in one line and link to the canonical page.
- GitLab's availability-details page covers tier and offering only, not roles. It says to place such details at the top of the topic. (https://docs.gitlab.com/development/documentation/styleguide/availability_details/) The same "top of the page" position fits the idea's request for a table near the top.
- Note the design difference. The idea asks for a per-page table with Role | Can do this, where roles are rows. That is a "who can do this" table. The canonical all-permissions page would be capability by role. Both can be generated from the same permission source, so they cannot drift.

### 1.5 DRY but readable
- Write the Docs: "Consider incorrect documentation to be worse than missing documentation." Repeated text drifts out of date, which is the real cost of repetition. (https://www.writethedocs.org/guide/writing/docs-principles/)
- Repeat only: (a) the one-line anchor, (b) the minimum role, (c) a short definition of a term where it is first used on a page. Link everything longer.
- Single-sourcing (DITA conref) is the tool-level answer. For plain Markdown the equivalent is a shared page plus a link, since includes are unavailable.

## 2. Concrete rules the page standard could adopt

1. **Shared flow pages.** Any step sequence that opens more than one task page gets its own task page: for example `navigate-to-educator-interface`, `view-course-content`. It lives once. Task pages link it and do not copy its steps or screenshots.
2. **Threshold.** Extract a flow when the same two or more steps appear on three or more pages. The shared page must have a goal, steps and a result. It must not be a stub.
3. **One linked step.** The task page's first step is a single numbered line naming the destination, then a link: "Open the course's **Content** tab (see How to view course content)." The link text is the target page title.
4. **Before you start** lists the shared flow once if the reader must have done it. The in-step link and the prerequisite link may both appear. Do not restate the substeps.
5. **Orientation line.** Before the first action on each new screen, one sentence says what the screen shows or is for ("This page lists ..."; "Here you can configure ..."). It gives the purpose and not a restatement of the click. Limit: one sentence, about 20 words. Skip it when the screen was already introduced in the previous step.
6. **Context before action.** Keep "On the **X** page, select **Y**". For a step that starts a new heading, restate the screen in the step.
7. **Roles table near the top (educator pages).** Place it straight after the intro line and **Who this is for**, headed "Who can do this". Columns: Role | Can do this. One row per role, Yes or No, plus a short note when access is partial. Build the rows from the permission source named in `source_files`. If a role has no row, the page is incomplete.
8. **Minimum role in one line.** **Who this is for** names the lowest role or permission needed. It links to the canonical permissions page and does not explain the permission model.
9. **One canonical permissions page.** "How to give a staff role" (task) plus a concept page of capability by role. Per-permission pages shrink to what that permission unlocks and link to the canonical page. This follows answer 3 in answers.md.
10. **Say what the reader sees without access.** The page for a gated screen says what appears when the reader lacks the permission (a "needs permission" control) and names the permission. The text lives once, on that shared page, with a link from others.
11. **Allowed repetition.** Repeat only a one-line anchor, a role line, or a first-use term gloss. Anything longer than two sentences that appears on two pages moves to a shared or concept page. The existing "One technical page per audience" rule extends this to navigation.
12. **Page-one test.** Each page must work alone for a reader who lands from a link: it names the audience, the role, the starting screen and the prerequisites in its first screenful.
13. **Refresh and check.** When a page is rewritten, a grep or check step lists any step sequence of two or more steps that appears on two pages, as a candidate shared flow. This catches new duplication during refresh.

## 3. Risks
- Over-linking breaks the reader's flow. Keep to one link per shared flow per page and describe the destination in the link text.
- Stub shared pages conflict with GitLab's "no one or two sentence topics" rule. Merge a very short flow into its parent concept page instead.
- Orientation sentences can grow into explanation, which Diataxis warns interrupts action. Cap them at one sentence and send longer text to a concept page.

## 4. References
- Diataxis, how-to guides: https://diataxis.fr/how-to-guides/
- Google developer documentation style guide, procedures: https://developers.google.com/style/procedures
- Write the Docs, docs principles: https://www.writethedocs.org/guide/writing/docs-principles/
- GitLab docs topic types: https://docs.gitlab.com/development/documentation/topic_types/
- GitLab availability details: https://docs.gitlab.com/development/documentation/styleguide/availability_details/
- OASIS DITA 1.3 content reference: https://docs.oasis-open.org/dita/dita/v1.3/errata02/os/complete/part3-all-inclusive/archSpec/base/conref.html
- Every Page is Page One (not fetched): https://everypageispageone.com/
- Microsoft Writing Style Guide (not fetched): https://learn.microsoft.com/en-us/style-guide/welcome/

status: ok
