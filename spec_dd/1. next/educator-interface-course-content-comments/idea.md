> This idea has been cut into 4 specs. Their order, dependencies, the decisions already taken and
> the assumptions are in the "Course content comments" section of `spec_dd/1. next/roadmap.md`. Start there.
> The text below is the original brief and is kept as written.

We need a good way for educators to give feedback on learning content. They should be able to flag problems and make requests.

Educators read course content in the educator interface (the course outline and its content previews) but don't write it. Authors write it as markdown in a git repo, and `content_save` imports it. Today an educator who spots a typo, a broken link or an outdated example has no way to tell anyone from inside FLS. See `research_content_feedback_patterns.md` for how other platforms handle this.

## Proposed direction

- **Anchor to the child.** An educator leaves a comment on a `Topic`, `Form` (or form page) or `CoursePart` from its Preview, and on the course itself for course-wide points. The comment records the course it was made from, and the educator may quote the text it is about. Most platforms anchor this coarsely, and those that anchor to a text selection lose comments when the text changes.
- **Two kinds, one small reason list.** A *problem* (error, broken link or media, outdated, unclear) or a *request* (a change or addition), plus free text. Platform bugs go elsewhere.
- **Open or resolved.** Resolving takes a short note. Resolved comments are hidden by default and can be reopened.
- **Educators see each other's comments** on a course, so the same problem isn't reported five times.
- **A triage list for whoever maintains the content.** Filter by course, kind, status and age. Each row names the source `file_path`, so a fix in the repo is one step away. Fixes happen in the markdown, never in FLS.
- **Survive re-imports.** Each comment records when it was made against the content. After a `content_save` changes or retires the child, the comment shows "content changed since this comment" and stays open. Nothing resolves on its own.

## What is still open

- Who triages? FLS has no author role. It could be a new permission (a content maintainer role), course staff of an owning organisation, or site staff only.
- Should a comment hold a snapshot of the rendered content or the commit it was made against? Content rows have no version today, and `source_commit` is stored only on `FormQuestionVersion`.
- Notifications: who is told when a comment is added or resolved? Check against the notifications skill.
- Visibility across organisations: a shared course (course share) is seen by several organisations' educators. Do they see each other's comments?
- An export (CSV, or "copy as a GitHub issue") for authors who work outside FLS.

## Out of scope

- Learner feedback and satisfaction surveys (`spec_dd/0. paused/in-app-feedback`).
- Editing content in FLS, or suggestion mode.
- Text-selection anchors that re-attach after edits (Hypothesis-style). Worth revisiting if quoted text proves too loose.
