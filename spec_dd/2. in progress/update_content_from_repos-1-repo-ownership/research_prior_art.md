# Research: prior art for content repo ownership and the encrypted token

Question: what has already been tried for this, here or elsewhere, and what happened?

Limits: this worker had no shell, so `git log` was not run. Findings come from `spec_dd/` files, a grep of the code, and three web searches (search summaries only, pages not opened). Claims marked (unverified) rest on search snippets or memory.

## 1. Here: what was built, and what was never tried

### Nothing has tried repo ownership
- No spec, idea or code in `spec_dd/1. next/`, `2. in progress/` or `3. done/` records an owner on content rows. `research_content_save.md` section 3 (parent research) states it: "None on content rows." Nothing was built, reverted or rejected for this. This spec is the first attempt.
- Parent research weighed six options. In order: a nullable `content_repo` FK on all 12 retirable models; an ownership table keyed by row; deriving ownership from `ContentSave` history (not possible, since rows have no link to a save); loading every repo of the site in one save; `retire_missing=False` (stopgap, never retires); per-site separation. That research leans to "one table keyed by row uuid (+ `File` path) with a repo FK", which this idea leaves open.

### What the retire work settled (the code this spec changes)
Spec: `spec_dd/3. done/2026-11-26_09:02_sacaa-compliance-content-versions-and-access-2-retire-removed-content/1. spec.md`. Decisions that still bind this spec:
- `_retire_missing` sweeps every live row of the site that the run did not see. It was written for "one run covers the site's whole source". The multi-repo case was not designed for.
- The only multi-repo protection is the course guard (`_refuse_course_retire`, `--allow-course-retire`). The parent research calls it "a partial safety net": it covers courses only, not topics, forms, questions, articles, files or categories.
- `save_content_to_db` gained `retire_missing: bool = False` and `allow_course_retire: bool = False`. The command always passes `retire_missing=True`. Callers other than the command stay additive. A repo-scoped path can follow the same opt-in shape.
- Each row retires by its own absence, with no cascade. `retired_at` is a column on the abstract `BaseContent`, on `QuestionOption` and on `File`, added with no backfill. Precedent for "column on each model": the retire spec put one column on 12 models through one abstract base plus two copies, with one `AddField` migration per app. It also created `RetirableQuerySet` and `RetirableManager` as the shared hook. An owner column could ride on the same classes. The cost the retire spec accepted is that `File` and `QuestionOption` need separate declarations.
- One `retired_at` timestamp per run makes "what did this save retire" one query. An owner scoped sweep keeps that property.
- Retire-driven signals (`course_retirement_changed`, progress recompute) scale with the rows retired. A wrongly retired repo means a bulk recompute, then a reverse on the next save (parent research section 2). Ownership scoping prevents this.
- The retire spec's upgrade notes warn that the first `content_save` against an existing site "retires every row it does not find, hand-made and QA rows included". This idea's "existing rows start with no owner and a repo-scoped save never retires them" is the same hazard handled the other way round. That is a departure from today and needs an upgrade note.
- Out of scope in the retire spec: "a lock between overlapping `content_save` runs". Parent research section 6 confirms there is still no lock. Ownership does not fix concurrent runs. Two repo saves on one site can still race on `(site, slug)` and `File` constraints. Spec 2 (save-from-admin) must deal with it.

### Content-save-safety spec
`spec_dd/3. done/2026-11-22_10:30_sacaa-compliance-content-versions-and-access-1-content-save-safety/`. It built the clean-commit check, dulwich read-only helpers, several paths per run and the `ContentSave` / `ContentSaveSource` records. `ContentSaveSource.repo_path` and `commit` exist, but no repo identity. Nothing reads them yet. Adding a nullable repo FK to `ContentSave` extends rather than replaces. The answers file decides that deleting a repo keeps the save and loses the link, so the FK is `SET_NULL`.

### Encrypted token: one working precedent
- `freedom_ls/webhooks/models.py` `WebhookSecret.encrypted_value = EncryptedTextField()` (from `django-fernet-encrypted-fields`, `encrypted_fields.fields`). Spec: `spec_dd/3. done/2026-03-18_13:49_webhook-translation-layer/`. Managed through the Django admin with a custom `WebhookSecretForm`. `docs/product/security-and-data-handling.md` (about line 175) calls it the only application-level encryption at rest.
- The key setup: `config/settings_base.py` line ~688-703 sets `SALT_KEY = _webhook_salt` (from `WEBHOOK_ENCRYPTION_SALT`). The library derives Fernet keys from `SECRET_KEY` plus `SALT_KEY` through PBKDF2.
- Past failure worth knowing: the base setting silently fell back to a hardcoded string when the env var was unset in production (`spec_dd/3. done/2026-07-19_07:52_more-deploy-preparation/research_app_infra_coupling.md`). The fix (same spec) added `fls_defaults.require_webhook_encryption_salt()` and `config/settings_prod.py` line 61 reassigns `SALT_KEY` from it. `freedom_ls/deployment/tests/test_settings_defaults.py` asserts that wiring. Any new encrypted field inherits both. Rotating `SECRET_KEY` or the salt makes every stored token unreadable, and the same holds for webhook secrets today. Nothing in the repo documents a rotation story (unverified, not searched).
- Rejected precedent: `app_authentication` was deleted in `spec_dd/3. done/2026-08-30_08:06_final_pre_deploy_db_structure_cleanup/` because `Client.api_key` was a plaintext, queryable, admin-visible `CharField`. The spec said any credential model needs "a fresh model built on `EncryptedTextField` (or a hashed-key scheme)". The token here must therefore not be `CharField`, not be shown in the admin changelist, and not be queryable.
- The `WebhookSecret` admin form is the pattern for "set or replace, never render". Check how it handles a blank submission (keep versus clear) before copying.
- Parent research (`research_platform_hooks.md` line 74) already asks for a write-only credential field in the admin form and "no credential in git error output". The second part belongs to spec 2, but a stored token needs `repr`/`__str__`/admin `list_display` that never include it.

## 2. Elsewhere: known failures of whole-scope pruning and shared ownership

### Argo CD (pruning tied to tracking labels)
- Sources: https://argo-cd.readthedocs.io/en/release-3.0/user-guide/resource_tracking/ , https://github.com/argoproj/argo-cd/issues/8683 , https://github.com/argoproj/argo-cd/pull/18961 , https://issues.redhat.com/browse/RFE-4006 .
- Legacy label tracking: operators and Helm charts copy Argo CD's tracking label onto the objects they generate, so Argo CD thinks it owns them, reports out of sync and can prune them.
- Annotation tracking records the owning app plus the object's name, namespace, group and kind. An annotation that doesn't name the object it sits on means the object neither affects sync status nor is pruned.
- Issue #8683 reports objects with a non-self-referential annotation still marked for pruning. How it was fixed was not confirmed. PR #18961 proposing annotation tracking as the default was still a draft.
- Lesson: an owner marker that is just a copyable value is not safe. Record the owner together with the row's own identity, and make "no owner" mean "never prune". That matches this idea's rule that a row no repo owns is never retired by a repo-scoped save.

### Flux (pruning from an inventory)
- Sources: https://v2-7.docs.fluxcd.io/flux/components/kustomize/kustomization/ , https://oneuptime.com/blog/post/2026-03-13-how-to-troubleshoot-unexpected-resource-deletion-by-flux-pruning/view .
- Each Kustomization keeps an inventory of what it applied. Pruning deletes inventory entries missing from the source, so scope is what that Kustomization applied, never the whole cluster. The annotation `kustomize.toolkit.fluxcd.io/prune: disabled` opts one object out.
- The search found nothing on two Kustomizations claiming one object. From memory (unverified): they can fight over it and one prunes what the other expects. This is the same risk as two repos holding the same `File` path. The idea's "refuse to write a row another repo owns" is the stricter answer.
- Lesson: the Flux design is the inventory (owner set recorded per run) pattern, close to the "ownership table" option. The sweep covers the repo's own prior set, minus what it saw now.

### Terraform (one object in two states)
- Sources: https://developer.hashicorp.com/terraform/language/state/refactor , https://discuss.hashicorp.com/t/terraform-recreate-the-same-resource-with-different-state-file/54225 , https://discuss.hashicorp.com/t/one-state-file-for-multiple-deployments-with-similar-configuration/41134 .
- Terraform has no check that stops one real object entering two state files. Community posts describe one configuration planning to destroy an object the other still uses, and two configurations sharing a state removing each other's resources on each apply. Those are forum accounts, not official docs.
- The official remedy is explicit transfer: `removed` blocks with `destroy = false`, `import` blocks, or `terraform state rm`. Ownership moves by a deliberate step.
- Lesson: this supports "refuse, naming the row and the owner" over silent overwrite. It also raises a gap in this idea: how does a row move between repos, such as when content is split? The idea refuses writes to a row another repo owns and has no stated hand-over step. That is an open question for the spec (for example, an explicit reassign command, or a staff action to clear the owner).

### GitHub fine-grained PAT (for the credential)
- Parent research `research_comparable_systems.md` section 2 covers it, with doc URLs: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens . Weaknesses: silently breaks on expiry, and dies when its owner leaves. It recommended an optional "expires on" field so the UI can warn. This idea stores only the token. Whether to add an expiry date field now (cheap, avoids a later migration) is open.

## 3. Implications for the spec

1. This is new ground here. No past attempt exists to learn from, so the retire spec's structure is the closest guide.
2. Both ownership designs have precedent. Column per model matches the retire spec's `retired_at`, with abstract base, `QuestionOption` and `File` handled separately, and one migration per app. An ownership table matches the Flux inventory. A column is also simpler to query inside the sweep (`filter(content_repo=repo)`). The table avoids touching 12 models but adds joins and needs `File` keyed by path. Decide in the spec.
3. Safe defaults from other systems that agree with the idea: unowned means never pruned (Argo CD); a repo's sweep is scoped to what it owns (Flux); refuse rather than overwrite a row owned elsewhere (Terraform).
4. Gap: no hand-over path for a row between repos. Raise in the spec.
5. Gap: no lock on overlapping saves. Not for this spec, but record it for spec 2.
6. Whole-site saves leave owners unchanged (answers file), so a whole-site save followed by a repo save works. The first repo-scoped save claims only rows it writes, so rows it saved earlier as part of a whole-site save are not retired by it until it has claimed them.
7. Token: reuse `EncryptedTextField`, `SALT_KEY` and the `WebhookSecret` admin form pattern. Add no new setting. Keep it out of `list_display`, `__str__`, repr and exception text. Note in the upgrade notes that losing the salt makes tokens unreadable.
8. Docs to update: `docs/user_manual/reference/about-loading-course-content.md` ("one load covers the whole site"), the retire spec's `docs/user_manual/author/retire-course-content.md`, `docs/product/content-editing-workflow.md`, `docs/product/security-and-data-handling.md` (a second encrypted-at-rest field), and the glossary entry for "content repo".

Sources:
- https://argo-cd.readthedocs.io/en/release-3.0/user-guide/resource_tracking/
- https://github.com/argoproj/argo-cd/issues/8683
- https://github.com/argoproj/argo-cd/pull/18961
- https://issues.redhat.com/browse/RFE-4006
- https://v2-7.docs.fluxcd.io/flux/components/kustomize/kustomization/
- https://oneuptime.com/blog/post/2026-03-13-how-to-troubleshoot-unexpected-resource-deletion-by-flux-pruning/view
- https://developer.hashicorp.com/terraform/language/state/refactor
- https://discuss.hashicorp.com/t/terraform-recreate-the-same-resource-with-different-state-file/54225
- https://discuss.hashicorp.com/t/one-state-file-for-multiple-deployments-with-similar-configuration/41134
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens

status: ok
reason: written from spec_dd files, a code grep and web search summaries; git log not run (no shell available)
