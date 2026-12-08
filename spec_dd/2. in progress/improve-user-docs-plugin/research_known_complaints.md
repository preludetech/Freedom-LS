# Research: known complaints about end-user manuals and help centres

Spec: improve-user-docs-plugin. Topic: known_complaints.
Evidence is mostly practitioner articles and forum threads. I found no large independent survey. Vendor-written sources are flagged. Each search was a single pass, so this is a sample, not a full review.

## 1. Complaints that support the idea

### Outdated screenshots and steps
- Readers get frustrated matching an old screenshot to a changed interface. Screenshots are also harder to update than text.
  - https://clickhelp.com/clickhelp-technical-writing-blog/problems-with-technical-documentation/
  - https://blog.screensteps.com/14-examples-of-bad-documentation
- Capterra reviewers of ScreenSteps describe one UI update forcing edits to thousands of screenshots across hundreds of articles. https://www.capterra.com/p/130536/ScreenSteps/reviews/
- A WordPress plugin forum user said the docs showed options that do not exist on the real page, so the tutorial could not be followed. https://wordpress.org/support/topic/unintuitive-expensive-outdated/
- Once readers meet one wrong step, they stop trusting the whole manual. https://medium.com/level-up-web/problems-with-technical-documentation-ca1a1bb7b28
- Implication: put one screenshot only where it removes doubt, not one per step. Regenerate screenshots from the browser run. Record when each page was last checked against the live app.

### "Click here, click there" with no context
- ScreenSteps advises against making readers hunt around the screen because a step was skipped. https://blog.screensteps.com/14-examples-of-bad-documentation
- A Computerworld writer found that common, simple tasks were not easy to find in vendor docs. https://www.computerworld.com/article/1491965/the-unhelp-files-when-documentation-fails.html
- Overview screenshots of every window are criticised as overkill. See the clickhelp article above.
- Implication: each page opens with a sentence saying where the reader is and what the page is for. Steps say what the reader should see afterwards. This matches the idea's "this page shows..." requirement.

### Repeated boilerplate
- No source I found complains about boilerplate by that name. The relevant material is the single-sourcing and topic-based authoring literature, which treats repeated procedures as a maintenance problem.
  - https://www.tcworld.info/e-magazine/column/from-monolithic-to-modular-documentation?type=98
  - https://docs.idmod.org/idm_standards/docs_guidance/topic-types/ (topics link to related topics instead of repeating them)
- A repeated procedure in 30 pages means 30 places go stale. The same drift shows up in the screenshot complaints above.

### Permissions: not knowing if you are allowed, and scattered permission info
- Moodle's own FAQ says "What is my role here?" is the wrong question and the right one is "What are my permissions here?" https://docs.moodle.org/en/Roles_FAQ
- A university teaching blog says staff are baffled by the many roles and privileges in Moodle. https://teltales.port.ac.uk/tag/roles
- Moodle's docs warn that conflicting permissions give surprising results (ALLOW beats PREVENT in one context, lower contexts override higher ones, Prohibit is the exception). https://docs.moodle.org/en/Override_permissions
- Canvas Community admins say Instructure documents permissions poorly and that two PDFs must be read together. They also say some permissions cannot be removed from Teacher-based roles and that built-in roles do not match their names (a "Grader" is a reduced TA). Role behaviour also varies by institution.
  - https://community.canvaslms.com/t5/Higher-Ed-Users/Granular-Permission-Changes-Impact-on-Existing-Roles/m-p/486741/highlight/true
  - https://community.canvaslms.com/docs/DOC-13963-67952830770
- Many universities publish their own role tables, which suggests the vendor docs leave a gap. Examples:
  - https://canvas.jhu.edu/faculty-resources/canvas-course-role-permissions/
  - https://lms.tamu.edu/canvas-roles
  - https://www.humboldt.edu/canvas-lms/canvas-roles-and-permissions
- Implication: this supports the idea's two permission asks. One concept page lists every organisation permission, and each educator page has a roles table near the top. The Moodle FAQ framing says to phrase it as "which permission do I need", not only "which role". The Canvas complaints say to avoid describing a permission in several places with slightly different wording.

### AI or auto-generated documentation
- Reported failures: hallucinated endpoints and flags, polished but generic filler, unsupported claims, inconsistent terminology, and omitted required steps (a missing auth header in one example). Sources are mostly docs vendors, so treat them as opinion.
  - https://www.gitbook.com/blog/fix-ai-generated-documentation
  - https://document360.com/blog/ai-generated-documentation-review-checklist/
  - https://dev.to/anoop_kumar_paul/the-difference-between-bad-ai-docs-and-useful-ai-docs-914
  - https://idratherbewriting.com/blog/whats-wrong-ai-webinar-recording (practitioner discussion)
- MDN's AI Help was criticised in 2023 for confident wrong answers and for having no correction process. https://www.theregister.com/2023/07/03/mozilla_developer_network_adds_ai/
- A CX piece, written by a help-centre vendor, says that when teams traced "hallucinations", the source articles were usually outdated. https://customerthink.com/six-help-center-problems-that-quietly-sabotage-cx-and-undermine-ai-powered-support/
- Implication: the agent should write only what it has seen in the browser run, use one term per concept (the project's domain vocabulary), and leave out filler. Where it could not verify something, it should say so and not guess. Pages need an owner or check step so wrong text gets corrected.

## 2. Complaints that pull against the DRY goal

### Link-hopping versus self-contained tasks
- SUSE's move from monolithic guides to modular topics: the old guides had so many cross-links that users got lost in redirects. The new topics had fewer cross-references. https://www.tcworld.info/e-magazine/column/from-monolithic-to-modular-documentation?type=98
- Counterweight: Google's and DITA guidance say a topic should stand alone and be long enough to make sense by itself, and should also link to related topics. https://developers.google.com/tech-writing/two/large-docs and https://www.informit.com/articles/article.aspx?p=1745125
- Grafana task topics put prerequisite tasks in a "Before you begin" section with links, then give the numbered steps. https://grafana.com/docs/writers-toolkit/structure/topic-types/task/
- idratherbewriting argues readers also need narrative workflow pages that connect separate topics, and favours longer topics with shorter tables of contents.
  - https://idratherbewriting.com/2013/09/12/narrative-workflow-topics-helping-users-connect-the-dots-among-topics/
  - https://idratherbewriting.com/2008/09/22/leaning-towards-longer-topics-and-shorter-tocs/
- Related findability complaint: long pages that need heavy scrolling, and poorly organised docs. See the clickhelp article above.

### How to balance
These are my suggestions from the sources, not findings from them.
1. Extract a shared flow (for example navigate-to-educator-interface) only when it is a real prerequisite. Link to it once, in a "Before you begin" line, and do not make it a step in the middle of the task.
2. A reader should be able to finish a task page without opening a second page. Links are for prerequisites and "see also", never for a required step.
3. If a shared flow is one or two short steps (for example "open the Educator interface from the menu"), a one-line inline restatement may be clearer than a link. Reserve a separate page for flows of roughly three or more steps, or ones used by many pages.
4. Cap the depth: a task page links to at most one level of prerequisites, and prerequisite pages do not link on to further prerequisites.
5. The concept page for permissions is the single source for what each permission means. Task pages say which permission they need (one line plus the roles table) and link to the concept page. They do not re-explain it.
6. Make the "what you will see without the permission" case (the [needs permission] button) a short note on the task page and not a link-out. That is the moment a reader is most confused, and a link there is the hop they will resent.
7. Shared flow pages are the likeliest place for a stale screenshot to mislead many pages at once, so the agent should re-verify them first on each update run.

## 3. Gaps
- No survey data on how often each complaint occurs.
- No direct forum threads on link-hopping. The evidence is the SUSE case study and style guides.
- The Moodle and Canvas evidence is indirect (FAQs, community posts, university guides).

status: ok
