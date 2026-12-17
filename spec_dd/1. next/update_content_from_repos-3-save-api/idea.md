# Save a content repo through the API

Spec 3 of 3 in the Content repos effort. Read the "Content repos" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

An API key with a new scope starts a save of a named content repo from a given branch and gets the
save run back. A second endpoint returns that run's status and outcome.

## Why

The owner wants a script or a CI job to be able to save content without a person in the admin.
What calls the endpoint, and when, is up to them.

## What is settled

- The endpoints use the existing `ApiKeyAuthentication` (a key is bound to its site's host) and
  a new `ApiScope` for saving content.
- Start: a POST naming the content repo, with an optional branch (default: the repo's default
  branch) and an optional allow-retiring-courses flag (default: off). It creates the same save run
  as `update_content_from_repos-2-save-from-admin` and answers 202 with the run's id.
- Starting while a save run is pending or running on the site is refused with 409.
- Status: a GET for a save run returns its status, branch, commit, summary counts and error.
- A tight throttle scope of its own, far below `API_THROTTLE_RATE`.
- The run and the audit log entry record the API key's name as the starter, since there is no
  user.
- The endpoints are documented through drf-spectacular and meet `api/tests/invariants/`.

## Open until the spec

- How the content repo is named in the URL (name or id).

## Out of scope

- CI workflow files, staging-to-prod promotion and GitHub webhooks.

## Resources

- `research_platform_hooks.md` section 2 in `update_content_from_repos`.
