# Handoff: update_content_from_repos-1-repo-ownership

## implement_plan

- **Files:** `freedom_ls/content_engine/admin.py:59` is `ContentRepoAdmin`, the only page QA can see: the Django admin at `/admin/freedom_ls_content_engine/contentrepo/`. It holds the token widget (`ContentRepoForm`, line 30) and the delete block (`get_deleted_objects`, line 88, built from `_live_row_counts`, line 16).
- **Files:** `freedom_ls/content_engine/models/content_repos.py:41` has `ContentRepo` and its validators, and line 80 has `ContentOwnership`. `freedom_ls/content_engine/retirable.py` now holds `RETIRABLE_MODELS`.
- **Files:** `content_save.py`: `_content_repo_named` (2685) resolves `--content-repo`, `_refuse_foreign_owned` (1652) refuses rows another repo owns, `_claim_rows` (2171) records ownership, and `_retire_missing` (2196) is scoped to the repo.
- **Decisions:** `ContentRepoAdmin` inherits `AuditedAdminMixin` through `SiteAwareModelAdmin`, which main added. It sets no `audit_value_fields`, so audit entries name a changed token field but never hold its value.
- **Decisions:** `test_admin_registry.py` excludes `ContentRepo` from `CONTENT_MODELS` in the comprehension, with a comment saying why.
- **Decisions:** `ContentRepoForm.__init__` takes untyped `*args, **kwargs`, as `webhooks/forms.py` does, because mypy rejected the plan's `object` annotations.
- **Decisions:** the view-only admin test narrows the `staff_client` user, because the import-linter contract bans `accounts.factories` in `content_engine` tests.
- **Gotchas:** the repo-scoped save tests from the first batch pass `allow_course_retire=True`. They were written before the course-retire guard was scoped to the repo. Removing the flag is optional.
- **Gotchas:** fake token strings in tests need `# pragma: allowlist secret` or `# noqa: S105` to get past pre-commit.
- **Tests:** tests: passed · summary: full: 23901 passed, 0 failed, 123 skipped in 602.0s · full-run: recorded 2e396b603
- **Next:** QA the content repo admin: add, edit and delete; check the stored token never appears on the page; check delete is refused while the repo owns live rows; check another site's repos are not listed. A view-only staff user should see "Set" or "Not set" in place of the token.
