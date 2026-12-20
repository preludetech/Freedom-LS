# Educators comment on course content

Spec 1 of 4 in the Course content comments effort. Read the "Course content comments" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

An educator who spots a typo, a broken link or an outdated example can say so from inside FLS, on the content it is about, and see what other educators have already said.

- **A comment** anchors to a course plus one child (a `CoursePart`, `Topic`, `Form` or `FormPage`), or to the course alone for a course-wide point. The child is stored by content type and uuid; the course is a foreign key. Retired children still load, so their comments stay visible.
- **Kind and reason.** A *problem* has one reason from error, broken link or media, outdated, unclear. A *request* has one reason from change, addition. Plus free text, and an optional quote of the text the comment is about.
- **Author and organisation.** The comment records the educator and the organisation they commented from.
- **Content hash.** At comment time the comment stores a hash of the source fields of the child (or the course) as the educator saw them.
- **Status.** Every comment is created open. The field also holds resolved, but resolving belongs to `educator-interface-course-content-comments-2-content-maintainer-triage`.
- **Replies** form a thread under a comment. Any educator who can see the course's content can reply. A reply's author must be either a user or an API key's name, because `educator-interface-course-content-comments-3-comments-api` adds replies from API keys.
- **Entry points.** A Comment action on every outline row's Actions cell (a part has no Preview, so this is its only entry), and in each content Preview. Course-wide comments start from the Course details row and its preview. The action follows the same availability rule as Preview: a quiz preview withheld from a viewer means no comment on it.
- **Reading.** Each preview lists the comments on that content with their replies. Each outline row shows its count of open comments.
- **Visibility.** Every educator who can see the course sees every comment on it, across the owning organisations and those it is shared with. Each comment shows the commenter's name and organisation.
- **Markers.** A comment shows "content changed since this comment" when the hash recomputed from the current content differs from the stored one, and "content retired" when the child's `retired_at` is set. Both leave the comment open.
- **Audit.** Adding a comment and replying each write an audit entry under a new glossary noun `content_comment`. The entry's organisation is the commenter's.

## Why

Educators read course content in the educator interface but do not write it; authors write markdown in a git repo and `content_save` imports it. Today an educator has no route to the author. Showing comments to every educator on the course stops the same problem being reported five times. The markers keep a comment honest after a re-import without resolving anything for anyone.

## What is settled

- Anchor is coarse (the child, not a text selection). A quote is free text typed by the educator.
- Change detection is a hash stored on the comment. `updated_at` is not used: `content_save` bumps it on every run. No per-row commit or version exists, and `content_save` is not changed.
- The hash covers the fields an educator sees (title, subtitle, description, content). A comment on a child placed in several courses records the course it was made from.
- Slugs and `file_path` are not identity; the child's uuid pk is, and it survives re-imports.
- A comment on a course part or any child uses the same gate as Preview, so no comment exists that its author could not have previewed.
- An outline row's count is its open comments; replies are not counted.
- No notifications. The outline counts and the triage list in `educator-interface-course-content-comments-2-content-maintainer-triage` are the signal.
- Only content maintainers resolve, so there is no resolve or reopen action here, and resolved comments are not hidden here.
- Cross-organisation visibility is total: no per-organisation filter on comments.

## Open until the spec

- How a Form's hash walks its pages, text items and questions (retired questions in or out).
- The quote length limit.
- Whether the comment form is a dialog under the panel-framework conventions, and how it sits with the preview's stepping footer.
- The exact audit verbs for add and reply, chosen from the glossary verb table. This spec adds any reply verb the table lacks; `educator-interface-course-content-comments-4-comment-webhooks` reuses the codes.
- How the open count is queried for a whole outline without one query per row.

## Out of scope

- The `content_maintainer` role, triage list, filters, `file_path` column, resolve, reopen, hiding resolved, CSV export: `educator-interface-course-content-comments-2-content-maintainer-triage`.
- API scopes and endpoints: `educator-interface-course-content-comments-3-comments-api`.
- Webhook events: `educator-interface-course-content-comments-4-comment-webhooks`.
- Notifications, learner feedback, editing content in FLS, text-selection anchors, comments on `Activity` or on single form questions.

## Resources

- `research_content_identity_and_previews.md` in this directory: content models, re-import and retirement behaviour, the preview gate, shared courses.
- `spec_dd/1. next/educator-interface-course-content-comments/research_content_feedback_patterns.md`: how other platforms handle this.
- Skills: `fls-dev:educator-interface`, `fls-dev:panel-framework`, `fls-dev:markdown-content`, `fls-dev:domain-glossary`.
