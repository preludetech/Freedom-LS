# Content maintainers triage course content comments

Spec 2 of 4 in the Course content comments effort. Read the "Course content comments" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

Someone has to work through the comments educators leave on course content. This spec gives that person a role and a list.

- **A `content_maintainer` site role.** It is granted per site through `SiteRoleAssignment`. `site_admin` also holds its permission. It is not per organisation or course, because a course can have several owning organisations or none.
- **A "Content comments" section in each organisation's educator interface.** To a content maintainer it lists every comment on the site, whatever course it is on. This follows the Audit log, where a site admin sees site-level entries inside each organisation.
- **Filters** by course, kind, status and age.
- **Columns:** the child's title, course, kind and reason, status, age, the changed or retired marker from `educator-interface-course-content-comments-1-comment-on-content`, and the source `file_path`. A course-wide comment shows the course's `file_path`.
- **Resolve and reopen.** Resolving takes a short required note. Reopening is allowed at any time. Both record who and when. Nothing resolves on its own.
- **Reading a comment.** Opening a row shows the thread. The maintainer can reply there; replying itself comes from `educator-interface-course-content-comments-1-comment-on-content`.
- **Resolved comments are hidden by default** in this list and in the preview lists and counts from `educator-interface-course-content-comments-1-comment-on-content`. A toggle shows them. Outline counts count open comments only.
- **CSV export** of the list through the panel framework's table export (`get_export_columns`), narrowed by the filters on screen.
- **Audit entries** under the noun `content_comment` for resolve, reopen and export. The verbs follow the glossary: `exported` exists, and `resolved` and `reopened` are added to the verb table.

## Why

Authors work in a git repo outside FLS and are not FLS users. Educators' comments only help if someone reads them, decides what is fixed and tells the educators it is done. Without a named role and a list, comments pile up unseen. Resolved comments must leave the view, or the list stops being a to-do list.

## What is settled

- The triager is a new site-wide role, not course staff and not site admins alone. No course-scoped role exists, and `can()` has no course scope.
- The educator interface has no site-wide page, so the list is a section inside each organisation (`organisations/<slug>/...`), not a new top-level page.
- Only content maintainers and site admins resolve and reopen. Educators comment and reply but do not resolve.
- There are no notifications. The `fls-dev:notifications` skill defaults to no, and the triage list and outline counts are the signal.
- Educators of every organisation that sees a course see all its comments. Triage widens that to the whole site for maintainers.
- Resolve and reopen carry the note as the audit entry's `reason`. An entry names an organisation or is site-level: the spec picks which for a maintainer's action, since a course may have several owners or none.
- The API and webhook children (`educator-interface-course-content-comments-3-comments-api`, `educator-interface-course-content-comments-4-comment-webhooks`) resolve and reopen through the logic built here, so it must not live only in a view.

## Open until the spec

- How a site admin grants `content_maintainer`. No site-role UI may exist today. The in-progress `bugs-noticed-while-onboarding-1-staff-roles` reworks the staff role dialogs and collides with this spec. The spec decides between waiting for its Edit roles dialog, a Django admin grant, or a site-role screen, and adds the matching `assign_*` permission.
- Whether ordinary educators see the Content comments section at all, limited to courses visible to their organisation. Recommended: maintainers only, since educators already see comments in previews and outline counts.
- The exact reason and kind labels in the filters, once `educator-interface-course-content-comments-1-comment-on-content` fixes the lists.
- Which age buckets the age filter offers.
- Whether a resolved comment's note shows in the previews or only in the triage thread.

## Out of scope

- Notifications of any kind, including to the commenter when a comment resolves.
- Course-scoped or organisation-scoped maintainers.
- A "copy as a GitHub issue" export.
- Educators resolving their own comments.
- The model, replies, entry points, previews, counts and markers (`educator-interface-course-content-comments-1-comment-on-content`).
- The API (`educator-interface-course-content-comments-3-comments-api`) and webhooks (`educator-interface-course-content-comments-4-comment-webhooks`).
- Editing content in FLS.

## Resources

- `spec_dd/1. next/educator-interface-course-content-comments-2-content-maintainer-triage/research_roles_sharing_notifications.md`: roles, course shares, notifications, audit log.
- `spec_dd/1. next/educator-interface-course-content-comments/research_api_webhooks_export.md`: section 3 on CSV export.
- `spec_dd/1. next/educator-interface-course-content-comments/research_content_feedback_patterns.md`.
- `spec_dd/2. in progress/bugs-noticed-while-onboarding-1-staff-roles/idea.md`: the colliding role dialogs.
- Skills: `fls-dev:educator-interface`, `fls-dev:panel-framework`, `panel-framework:tables-and-filters`, `fls-dev:notifications`, `fls-dev:domain-glossary`.
