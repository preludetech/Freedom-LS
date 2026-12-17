# Save a content repo from the admin

Spec 2 of 3 in the Content repos effort. Read the "Content repos" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

On a content repo's admin page, staff press a button, give a branch (any name, prefilled with
the repo's default branch), and FLS clones that branch and saves it as that content repo. The save
runs in the background. The repo's page lists its save runs with their outcome.

## Why

Today content reaches a live site by copying it onto the server and running `content_save`
by hand. Staff need to save whatever branch they choose, whenever they choose, without server
access.

## What is settled

- The button is an Unfold detail action on the content repo admin, with a confirmation step in the
  pattern of `ApiKeyAdmin`'s revoke view. The confirmation takes the branch and an "allow
  retiring courses" choice, off by default.
- Any branch name is accepted. There are no environments, tags or promotion between deployments.
- A save run is a new site-aware record: content repo, branch, the commit saved, who started it,
  status (pending, running, succeeded, failed), start and finish times, the save's summary
  (created, updated, retired and un-retired counts) and the error. Only one pending or running save
  run is allowed per site, enforced in the database as `GeneratedReport` does.
- The work is a `@task()` on the database-backed queue, following `reports/tasks.py`: primitive
  arguments, an explicit `site_id`, and the run closed as failed in a `finally`. A housekeeping
  sweep in `deployment/housekeeping.py` marks orphaned running save runs failed.
- Each run makes a fresh shallow clone of the branch into a temporary directory with dulwich over
  HTTPS, using the repo's token, and deletes it afterwards. No `git` binary is needed and no
  clone directory is configured.
- The token never appears in run errors, logs or Sentry: it is never embedded in a URL that an
  error could echo.
- The save is repo-scoped (`update_content_from_repos-1-repo-ownership`) with `generate_uuids`
  off, so content without uuids is refused with a message saying to add them and commit.
- A failed clone or a refused save leaves the live content as it was.
- `save_content_to_db` returns its report as data for the run record. The terminal output of
  `content_save` does not change.
- Each finished run writes an audit log entry with the repo as target, giving branch, commit and
  counts. New actions are registered in `FLS_AUDIT_ACTIONS`.

## Open until the spec

- Whether the run keeps the full save output as a log or only the summary and error.

## Out of scope

- The API (`update_content_from_repos-3-save-api`).
- SSH keys, GitHub Apps and GitHub webhooks.
- Saving a branch automatically when it changes.

## Resources

- `research_platform_hooks.md` (sections 3, 4, 5 and 6), `research_content_save.md` (sections
  4 and 6) and `research_comparable_systems.md` (sections 2 and 5) in `update_content_from_repos`.
