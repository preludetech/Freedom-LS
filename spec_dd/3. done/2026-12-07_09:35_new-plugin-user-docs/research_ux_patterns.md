# Research: UX patterns for user-manual pages read as markdown

Scope note: only the pages listed under References were fetched. The fetch tool returns text only, so
screenshot placement and captions on Slack, Google and Moodle are reported where the text showed them
and marked "not visible" where it did not. The Canvas page fetch was truncated. Anything about Canvas
beyond its title wording is not verified.

## What the fetched help centres show

- **Google Classroom Help, "About Classroom"**: a landing page, not a task page. It has one short intro
  paragraph, then "What can you do with Classroom?" as **per-role bullet lists** (Teachers, Students,
  Guardians, Education leaders, Administrators). Each bullet is an action phrase that links to its own
  article. It also has bold "Tip:" notes, a short "cannot do" list for limited roles, a "Related topics"
  list, and a numbered sidebar ("1 of 17"). There are no steps or screenshots on it.
- **Slack Help, "Send and read messages"**: the H1 is a plain verb phrase, not "How to". Breadcrumb above
  it. One short intro with inline links defining terms. H2s are one task each ("Send or schedule
  messages", "Read new messages"). Numbered steps with **bold UI labels** and icons named in words
  ("paper plane icon"). Desktop and mobile get separate step lists. Bold "**Tip:**" and "**Note:**"
  paragraphs. Related articles appear as inline links. It has **no prerequisites section** and **does not
  show the sender and the recipient as separate views**. It covers only the acting user.
- **Moodle Docs, "Assignment activity"**: a short "What is the X?" intro, then a numbered "How is it set
  up?" section, then **role-split sections "Student view" and "Teacher view"** on one page. Each has
  bullet steps and one screenshot. The grading screenshot carries numbered callouts. A "Note:" callout
  and a "More information" link list close it. Breadcrumb and activity sidebar give navigation.
- **Canvas Instructor Guide**: question-style titles ("How do I ...?"). Only the title was verified.
- **Microsoft Style Guide, step-by-step instructions** (authoring rules): one instruction per step, but
  short same-place steps may be combined. Name where the action happens before the action ("On the
  **Design** tab, select **Header Row**"). Start steps with an imperative verb, use complete sentences,
  and include the finishing action (**OK**, **Save**). Keep a procedure to what fits on one screen. An
  intro sentence must add something beyond the heading. Use parallel headings. A single step is a bullet,
  not a numbered list. It warns that `Menu > Go To > Folders` shortcuts can confuse screen readers.

## Patterns concrete enough for a page template

- **Title**: a task phrase naming the outcome. Slack and Google use "Send and read messages" with no
  "How to". Canvas uses a "How do I ...?" question. The idea's "How to ..." is a safe middle. Use
  parallel wording across all pages (every title starts with a verb).
- **Intro line**: one sentence, not a repeat of the title (Microsoft rule). Say what the reader achieves
  and, as Google does, who it suits. Define any product term inline with a link.
- **Before you start**: the three fetched centres do not use one, so it is a design choice, not a
  convention. Keep it as a short bullet list of links to prerequisite pages, and drop the section when
  empty rather than writing "None".
- **Step granularity**: one action per numbered step, naming the place first. Combine only trivial
  same-screen actions. Finish with the saving action. Aim for 3 to 8 steps. Split the page when a flow
  runs longer. Slack splits by task (H2 per task). Bold UI labels exactly as on screen. Name icons in
  words.
- **Screenshot placement**: Moodle puts one image per role section. The idea asks for one per step, which
  is more generous than any fetched centre, so keep it for non-technical readers and allow a step with
  no screenshot where nothing changes on screen. Put the image directly under its step, indented so
  it stays inside the list item.
- **Captions**: no fetched centre showed captions, so this is not an observed convention. Use an italic
  line under each image that names the acting user and the screen, e.g. `*Educator staff: the new
  message form.*`. Alt text should say the same, since GitHub renders alt text when an image fails.
- **Result / "What happens next"**: Microsoft says to include the completing action. Add a one-sentence
  result after the last step ("The learner now sees ..."), then link the next page in the flow.
- **Related pages**: Google ends with "Related topics" as a bullet list of links, and Moodle with "More
  information". Use one `## Related pages` list at the end, each link with a short reason.
- **Callouts**: all fetched centres use only two kinds, Tip and Note, as bold-labelled paragraphs. Keep to
  those two. GitHub's own guidance is to use alerts sparingly, one or two per page, never back to back
  and never nested.
- **Per-role landing pages**: Google's role-grouped bullet list of linked actions is the model. One index
  per role listing tasks as verb phrases, grouped by area, each linking to its page. The top index links
  only to the role indexes. Add "what this role cannot do" only where a role's limits confuse readers.
- **Navigation**: the centres use breadcrumbs and a sidebar, which plain markdown cannot supply. In
  markdown, put a one-line breadcrumb at the top (`[Manual](../index.md) > [Educator](index.md)`) and a
  "Related pages" list at the bottom. Add a "Part 2 of 3" line on multi-page flows (Google's "1 of 17"
  idea).
- **Two users interacting**: none of the three fetched centres do it. Slack, the closest, documents only
  the acting user. Moodle's nearest approach is two sections on one page, "Student view" and "Teacher
  view". The idea's choice of one page per role, ordered by what happens, is therefore a new pattern.
  Concrete suggestions:
  - Open each page with a line such as "This is part 2 of 3 of sending a message. You are the
    educator staff member."
  - Give a short flow table on the first page (step, who acts, page link).
  - End each page with "What happens next" naming who acts next and linking their page.
  - Caption every image with the acting user.
  - Where the other user's view is a single glance, a Moodle-style "Student view" subsection is an
    acceptable alternative to a new page.

## What renders well in plain GitHub-flavoured markdown

- Numbered lists with an indented image under each step, relative image paths (GitHub recommends
  relative links for repo images), bold labels, tables, relative `.md` links, and breadcrumb lines.
- `> [!NOTE]` and `> [!TIP]` alerts render on GitHub, but elsewhere they degrade to a plain blockquote
  showing the literal `[!NOTE]`. A bold "**Note:**" blockquote renders the same everywhere, and is the
  safer choice for pages that may be read in an editor.
- Image width and numbered callouts drawn on screenshots (as Moodle does) need `<img>` HTML or an image
  editor. Prefer plain `![alt](path)` and keep to one image per step.
- No sidebar, tabs, collapsible per-device variants or "Was this helpful?" widgets. Use separate H2
  sections (Slack's Desktop and Mobile) and skip the widget.
- Anchors to headings work, but heading renames break them silently. Prefer links to whole pages.

## Gaps to settle in the spec

- Whether "Before you start" is dropped when empty.
- Caption format and whether alt text duplicates it.
- Whether a one-glance second-user view lives as a subsection or as its own page.
- Canvas conventions are unverified. Re-fetch before quoting them.

## References

Fetched in this session:
- https://support.google.com/edu/classroom/answer/6020279
- https://slack.com/help/articles/201457107-Send-and-read-messages
- https://docs.moodle.org/405/en/Assignment_activity
- https://learn.microsoft.com/en-us/style-guide/procedures-instructions/writing-step-by-step-instructions
- https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- https://community.instructure.com/t5/Instructor-Guide/How-do-I-add-an-assignment-to-a-course/ta-p/700 (fetched, but the page came back as a different article, "How do I manually create groups in a group set?", and truncated. Title style only.)

status: ok
