# Authors' tooling reads and resolves content comments over the API

Spec 3 of 4 in the Course content comments effort. Read the "Course content comments" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

An API key holding the new content comment scopes lets a content author's own tooling work the
comments on a site's course content without opening the educator interface. The key lists
comments with their replies, reads one, posts a reply, resolves a comment with a note and
reopens it. It never creates a top-level comment.

## Why

Authors often work in the content's git repository, outside FLS. A script there can pull open
comments with their `file_path`, fix the content, then resolve the comment with a note saying
what changed. The CSV export from `educator-interface-course-content-comments-2-content-maintainer-triage`
is a manual download; this is the repeatable route.

## What is settled

- The API lives in `api/v1/`, built with Django REST Framework like the existing endpoints. It
  uses `ApiKeyAuthentication`, keyset paging, the `updated_since` filter, the per-key throttle and
  drf-spectacular.
- List: comments with their replies, keyset paged on `updated_at`, with `updated_since` and
  filters for course, kind and status. A comment's `updated_at` moves on every reply, resolve and
  reopen, so a polling client sees all of them. Detail: one comment.
- Write actions: post a reply, resolve (the note is required) and reopen. No endpoint creates a
  top-level comment and none deletes a comment. Resolved comments stay as rows with a status.
- Read and write are separate `ApiScope` members, each with a migration on `ApiKey.scopes`. A
  read-only integration cannot resolve. Neither scope can save content, and the content save
  scope cannot read comments.
- Keys are site-wide and have no user. A key sees every comment on its site, across
  organisations. No restriction of a key to one course or organisation is added.
- The key's name is recorded as the actor of a reply, resolve or reopen. A comment's replies and
  resolution therefore need an actor that is a key name when there is no user.
- Reply, resolve and reopen over the API call the same service functions as the educator
  interface. Audit entries are written the same way: site-level entries, with the key name as
  actor.
- Field names match the webhook payloads of `educator-interface-course-content-comments-4-comment-webhooks`:
  `id`, `course_id`, `content_type`, `content_id`, `file_path`, `kind`, `reason`, `status`, plus
  whatever else this spec adds. That spec reuses them, so they are fixed here once.
- This spec and `update_content_from_repos-3-save-api` both build the first writable API
  viewset base and add an `ApiScope` member. Whichever lands first defines the writable base, the
  convention that the key's name is the actor and the drf-spectacular write documentation. The
  other reuses them and does not redefine them. Its migration depends on the first one's.
- `docs/api.md` and the OpenAPI schema document the endpoints, scopes and the actor convention,
  and the endpoints meet `api/tests/invariants/`.

## Open until the spec

- The exact scope names.
- Whether writes get a tighter throttle than the 600 a minute per key, and what it is.
- Response shapes, and whether replies are a nested list on the comment or an endpoint of their
  own.

## Out of scope

- Creating a top-level comment through the API.
- Keys limited to one course or organisation, or bound to a user.
- Webhooks (`educator-interface-course-content-comments-4-comment-webhooks`), the CSV export and
  the triage list (`educator-interface-course-content-comments-2-content-maintainer-triage`).
- Reporting deleted comments. There are none to report.

## Resources

- `research_api_webhooks_export.md` in `spec_dd/1. next/educator-interface-course-content-comments/`,
  sections 1, 4 and 5.
- `docs/api.md`
- `spec_dd/1. next/update_content_from_repos-3-save-api/idea.md`
