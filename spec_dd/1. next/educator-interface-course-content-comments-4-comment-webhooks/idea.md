# Webhooks announce content comment changes

Spec 4 of 4 in the Course content comments effort. Read the "Course content comments" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

A site webhook endpoint can subscribe to four events on content comments: one added, one replied
to, one resolved and one reopened. Each fires whether the change was made in the educator interface
or over the API, and carries enough in its payload for a receiver to act on it without calling
back. The typical use is an author's body template that opens or updates a GitHub issue in the
content repo.

## Why

Authors work in their git repo, outside FLS. Counts on the outline and the triage list only help
someone who is already in FLS. A webhook pushes the comment to where the author works, so feedback
on a course reaches the repo that can fix it.

## What is settled

- Existing infrastructure is unchanged. Endpoints are configured in the Django admin by site staff
  and are site-scoped; signing, retries and the template transform in `freedom_ls/webhooks/` stay
  as they are. This spec adds event types and sample payloads, not a new delivery mechanism.
- Four event types use the noun `content_comment`. Their codes are the same strings as the audit
  actions that `educator-interface-course-content-comments-1-comment-on-content` (add, reply) and
  `educator-interface-course-content-comments-2-content-maintainer-triage` (resolve, reopen)
  add, including the glossary verbs they settle: one vocabulary, one string per change. This spec adds
  no verb of its own. The vocabulary invariant test keeps the glossary,
  the audit actions, the webhook event types, their samples and the audit README table in step.
- The events fire on commit, from the same service functions that write the audit entries. A
  comment changed through the API fires the same event as one changed in the educator interface,
  because both go through those functions. Nothing in the API spec needs to call the webhooks.
- The payload `data` is a flat dict of scalars. It shares field names with the API in
  `educator-interface-course-content-comments-3-comments-api`: `id`, `course_id`, `content_type`,
  `content_id`, `file_path`, `kind`, `reason`, `status`. It adds the course title, the child's
  title, the actor's name and the note or reply text where they fit the event.
- `course_id` is always present. Endpoints cannot subscribe per course, so a receiver that wants
  one course filters on it, or filters in its body template.
- Every comment on the site fires, across organisations. There is no per-organisation filtering.
- Every event type has a sample payload, as every existing type does.
- There are no notifications beyond webhooks (a cut assumption). The webhook is for tooling, not
  people.

## Open until the spec

- Whether reply and note text goes in the payload or only an id the receiver looks up over the API.
- Payload size limits for long comment text, and whether to truncate.

## Out of scope

- Webhook endpoints scoped to a course or organisation, or configured by educators.
- Notifications to educators or maintainers by email or in the interface.
- Changes to delivery, signing, retries or the circuit breaker.
- An event for a comment becoming stale because the content changed.
- Receiver-side tooling: the GitHub issue template is an author's own configuration.

## Resources

- `research_api_webhooks_export.md` in the parent `educator-interface-course-content-comments/`
  (sections 2 and 5).
- `freedom_ls/webhooks/`
- `freedom_ls/audit_log/README.md`
