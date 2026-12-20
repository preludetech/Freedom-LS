---
requires_migrations: true
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: update_content_from_repos-1-repo-ownership

## Breaking changes

None. `content_save` without `--content-repo` behaves as before: it retires every live row of
the site that the source lacks.

## Manual steps

- Run `manage.py migrate`. Migration
  `freedom_ls_content_engine.0023_contentrepo_contentownership_and_more` adds the `ContentRepo`
  and `ContentOwnership` models and a nullable `content_repo` foreign key on `ContentSave`.
- No new setting. `ContentRepo.token` is encrypted with django-fernet-encrypted-fields, the
  same way webhook secrets already are, so it uses your existing `SECRET_KEY` and `SALT_KEY`
  (`WEBHOOK_ENCRYPTION_SALT` in production). Changing either one makes stored tokens unreadable
  unless the old `SECRET_KEY` is kept in `SECRET_KEY_FALLBACKS`.
- Optional: to save each content repo on its own, add the repo in the Django admin under content
  repos, then run `content_save <path> <site name> --content-repo <repo name>`. That save owns
  every row it writes, retires only that repo's missing rows, and refuses to write a live row
  another repo owns.
