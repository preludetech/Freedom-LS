# Research: best practices for content repo ownership

Scope: established practice for the challenge in `idea.md`, tied to this repo where it matters. Web sources are cited. Items from general knowledge, with no source found, are marked "(no source)".

## 1. Recording ownership per row: column vs ownership table

Recommendation: a nullable FK column `content_repo` on each of the 12 `RETIRABLE_MODELS`.

Why:
- The sweep is `_base_manager.filter(site=site, retired_at__isnull=True)` per model. With a column it becomes one extra `.filter(content_repo=repo)`, with no join and no content-type lookup. The ownership check on write is a read of the row `save_with_uuid` already fetches.
- A real FK gives referential integrity and the `on_delete` semantics in section 3. A generic table keyed by (content type, object id) cannot: Django's `GenericForeignKey` has no database constraint, no cascade and no `PROTECT`. The Django contenttypes docs themselves say generic relations lose database-level integrity and need extra queries. (no source fetched; well-known property of `GenericForeignKey`.)
- A separate ownership table can use a real FK to the repo, but the row side is still a (model label, uuid) pair with no FK. Orphans appear when rows are hard-deleted, and every sweep needs a join or a subquery. It does remove 12 migrations and the touch on 12 models, which is its one advantage.
- `File` identity is `(site, file_path)`, not a uuid. A table keyed by uuid needs a special case for it. A column needs none.
- Many nullable columns added together is a cheap migration. Adding a nullable FK with no default is a metadata-only change in PostgreSQL 11+, and it does not rewrite the table. (no source.) Existing rows start null, which is exactly the "unowned legacy" state in `idea.md`, so there is no backfill.

How to keep 12 columns from becoming 12 copies of code:
- Put the field and the ownership helper on the shared base that the `RETIRABLE_MODELS` already use (the `retired_at` mixin, if one exists), as a concrete mixin or concrete base. `CLAUDE.md` says no abstract base classes unless asked, so confirm with the existing `retired_at` code before adding one. Django requires `related_name` on FKs defined on abstract models (see section 6), which a mixin would need to set with `%(class)s` interpolation.
- Index: with `site` always in the filter, an index on `(site, content_repo)` per model is plausible, but the tables are small. Skip it unless a measurement says otherwise. (no source.)
- Keep one place that decides "can this repo write this row": `owner is None or owner == repo` is allowed, anything else is refused. The same predicate serves uuid rows and `File` rows.

Provenance pattern from outside Django: sync tools that scope pruning to what they own (Kubernetes `kubectl apply --prune` with a label selector, Argo CD with a tracking label/annotation, Terraform state per workspace) all stamp each managed object with an owner marker and prune only objects carrying it. Objects without the marker are left alone. This matches the "unowned legacy rows are never retired" rule. (no source fetched; general knowledge of those tools.)

## 2. Soft-delete scoping

- Scope the sweep by the owner column and the live filter together: `site=site, content_repo=repo, retired_at__isnull=True`, minus `ledger.seen`. Never widen on a null owner.
- Soft-delete tooling (django-safedelete, django-model-utils `SoftDeletableModel`) scopes deletion to the object, not to a source. None of them has an "owner" notion, so the scoping here is custom. That is expected, not a gap. (no source.)
- Un-retire and claim happen in the same write: the row written by a repo gets `retired_at=None` and `content_repo=repo`. A row owned by another repo is refused before any write, including a retired row owned by another repo (the existing slug-collision check already counts retired rows).
- Refuse all clashes up front, collect them, and report every one, rather than failing on the first. The whole run is one `atomic` block, so a refusal rolls back cleanly. This is consistent with `_refuse_slug_collisions`.
- Course-retire guard: count only courses where `content_repo=repo`. Legacy unowned courses are not counted, because the sweep will not touch them either.
- Whole-site save (no option): leaves the owner untouched, per `answers.md`. The sweep stays site-wide as today. Do not let a whole-site save change owners, or the provenance becomes meaningless.
- Signals: `course_retirement_changed` is sent per course with a retire or un-retire. A repo-scoped sweep reduces the retired set, so receivers need no change.

## 3. `on_delete`: PROTECT for owners, SET_NULL for history

Django docs (https://docs.djangoproject.com/en/5.2/ref/models/fields/):
- `PROTECT` raises `ProtectedError` (an `IntegrityError` subclass) and prevents deleting the referenced object.
- `RESTRICT` is similar, but allows the delete if the protected rows are also removed in the same operation through a `CASCADE` path.
- `SET_NULL` sets the FK to null, needs `null=True`.
- `on_delete` creates no SQL constraint. Django emulates it in Python, so a raw SQL or `QuerySet._raw_delete` bypasses it.

Applied here:
- Rows -> repo: `ForeignKey(ContentRepo, on_delete=PROTECT, null=True, blank=True)`. `PROTECT` fits better than `RESTRICT`, since nothing cascades from the repo to rows.
- Subtlety: `answers.md` says deletion is refused only while LIVE rows are owned. `PROTECT` refuses on ANY referencing row, retired ones included. Two ways to meet the answer:
  1. Override `ContentRepo.delete()` / the admin's `has_delete_permission` / `delete_model` to check live rows and, when none are live, null out `content_repo` on the retired rows first (`update(content_repo=None)`), then delete. Keep `PROTECT` on the column as the backstop for any other delete path.
  2. Use `SET_NULL` on the row columns and enforce "no live rows" in a `pre_delete` signal or in `delete()`. Weaker: any code path that forgets the check silently orphans live rows.
  Prefer 1. Also note that `QuerySet.delete()` from the admin "delete selected" action does not call `Model.delete()`, so override `delete_queryset` too, or the check is skipped. The admin delete confirmation page lists protected objects and blocks the delete when `ProtectedError` is raised, which gives staff a readable message for free. (The admin behaviour is from general knowledge; no source fetched.)
- `ContentSave.content_repo`: `ForeignKey(ContentRepo, on_delete=SET_NULL, null=True, blank=True)`, so history survives and loses only the link. Because the link is then lost, consider copying the repo's name onto the save at save time (a denormalised `content_repo_name` char field) so the history still says which repo it was. This is a design call for the spec, not something `answers.md` settles. (no source.)
- Deleting a repo still leaves retired rows with a null owner, which looks the same as legacy rows. That is acceptable: null means "no repo claims this", and a later repo may claim it by uuid.
- `related_name`: use `"+"` on the 12 row FKs if the reverse accessors are not needed (docs: https://docs.djangoproject.com/en/5.2/ref/models/fields/). The check "no live rows owned" is then done with explicit per-model queries over `RETIRABLE_MODELS`. Alternatively give the FKs a shared `related_name="owned_%(class)s_set"` through a mixin so one loop over `_meta.related_objects` finds them. Pick one, and write a test that fails if a retirable model lacks the column (guards the 12-model drift).

## 4. Storing the token: encrypted fields in Django

State of this repo: `freedom_ls/webhooks/models.py:434` already uses `encrypted_fields.fields.EncryptedTextField` (django-fernet-encrypted-fields). `config/settings_base.py:688-703` derives Fernet keys from `SECRET_KEY` + `SALT_KEY` with PBKDF2, `SALT_KEY` comes from a webhook salt, and `settings_prod.py:61` requires it from the environment. A test in `deployment/tests/test_settings_defaults.py` asserts prod wires `SALT_KEY`. Reuse this, as `idea.md` says. Do not add a second library.

Package notes (https://pypi.org/project/django-fernet-encrypted-fields/):
- Set a random `SALT_KEY`. Keys derive from `SECRET_KEY` plus `SALT_KEY`.
- Rotation: the package describes turning `SALT_KEY` into a list. Existing records are re-encrypted by loading and re-saving each model instance. The search result did not say which list entry encrypts new writes (the first is the usual convention for Fernet `MultiFernet`; confirm in the package source before relying on it).
- Related package djfernet (https://djfernet.readthedocs.io/en/latest/) rotates with a `FERNET_KEYS` list, newest first, with old keys still decrypting. Do not mix the two mechanisms up.

Practices that apply:
- An encrypted column cannot be filtered, ordered or uniquely constrained in SQL (ciphertext is non-deterministic). Do not query by token. Check "has a token set" with `bool(value)` in Python, or add a nullable `token_set_at` / boolean if a list view must show it without decrypting. (no source.)
- Rotation: any rotation is a data migration that loads and re-saves every `ContentRepo`. Ship a small management command, or document the steps, since a `SALT_KEY` or `SECRET_KEY` change without a re-save leaves old rows undecryptable. `SECRET_KEY` rotation affects the webhooks field too, so one rotation procedure should cover both models. State the procedure in the spec's docs or leave it to the existing webhooks docs if they have one.
- Never log the token, never put it in `ContentSave`, in an exception message or in a clone URL stored in the DB. When a later spec clones with the token, pass it through an HTTP auth header or a credential helper, not by embedding it in the URL. Remote URLs embedding a token end up in `.git/config` and in process listings. (no source.)
- Token scope: GitHub fine-grained personal access tokens can be limited to specific repositories with read-only `Contents` permission. Use that wording in the admin help text. They expire, so a `token_expires_on` date is an optional extra; do not build it unless requested (`CLAUDE.md`: do not build unrequested functionality).
- The token is per site (site-aware model). Staff of one site must not be able to read another site's repos. `SiteAwareModelAdmin` already scopes the queryset; the spec should test that cross-site access is a 404.

## 5. Write-only token field in the admin

Django has no built-in "write-only secret" model field. The closest are the user password field (a read-only hash display, `ReadOnlyPasswordHashWidget`) and the standard `forms.PasswordInput`. Search results (https://forum.djangoproject.com/t/hide-password-field-on-django-admin-dashboard/13336, https://code.djangoproject.com/ticket/16845) show that listing a secret in `readonly_fields` leaks the stored value, and that the custom `ModelForm` route is the usual answer. No page confirmed the exact pattern below. It follows from how Django widgets work.

Pattern:
1. Exclude the real field (`token`) from the form's `fields`. Add a non-model form field, e.g. `new_token = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False), strip=True)`. `PasswordInput` renders no `value` attribute unless `render_value=True`, which is the default's opposite, so the page source never contains the secret even on a re-rendered, invalid form. Also set `autocomplete="new-password"` so browsers do not autofill saved credentials.
2. In `clean()` / `save_model()`: if `new_token` is non-empty, set `obj.token = new_token`. If empty on edit, keep the stored value. On create, decide whether a token is required (`idea.md` lists it as held, not as required; a public repo needs none).
3. Show only a status in place of the value: `"Token set"` / `"No token"`, from a `readonly_fields` method that returns text and does not decrypt-and-mask. Do not show the last 4 characters; fine-grained tokens have a short, structured prefix and partial reveals are of little use here.
4. A way to clear it: a separate `clear_token` `BooleanField`. Without it, staff cannot remove a leaked token other than by replacing it.
5. Keep the model field out of `list_display`, `search_fields`, `list_filter` and the admin change-log message. Django's admin log message lists changed field names, not values, so `new_token` as a non-model field is not even listed. Verify with a test.
6. Tests: GET the change form and assert the token string is not in the response content; POST an invalid form and assert the same; POST with an empty `new_token` and assert the stored token is unchanged; POST with a new token and assert it is replaced and the DB column is not the plaintext.
7. Do not return the token from any serializer, `__str__`, `__repr__` or `model_to_dict`. Override `__repr__` only if the field shows up there. (no source.)

## 6. Naming conventions

- Model: `ContentRepo` (matches the "content repo" term in the vocabulary and `idea.md`). Check `domain_vocabulary.md` for the canonical name before fixing it.
- Owner FK on rows: `content_repo`. Same name on `ContentSave`. A single name across 13 models makes the shared predicate and filters uniform.
- Fields on `ContentRepo`: `name` (unique per site, via `UniqueConstraint(fields=["site", "name"])`, named per the repo's constraint-naming convention such as `unique_content_repo_name_per_site`), `clone_url`, `branch`, `content_path` (default `""` for the repo root), `token` (`EncryptedTextField`, `blank=True`). Do not name the field `password` or `secret` in a way that suggests it is not a credential, and do not call the branch field `default_branch` unless it really is the default and not the only one.
- HTTPS-only: validate `clone_url` with `URLValidator(schemes=["https"])` and reject userinfo (a user name and token written before the host), so the token cannot be pasted into the URL where it would be stored in plaintext. (no source.)
- `related_name`: Django requires it on FKs defined in abstract models, and `%(class)s` interpolation is the documented approach (https://docs.djangoproject.com/en/5.2/ref/models/fields/). `related_name="+"` suppresses the reverse accessor.
- CLI option: `--content-repo NAME` on `content_save`, looked up as `ContentRepo.objects.get(site=site, name=name)` (site-aware manager, name is unique per site). Refuse an unknown name with a `CommandError` that lists the site's repo names. Follow the existing `--allow-course-retire` and `--generate-uuids` style (long flags, kebab-case). The option takes the name, not the pk, since names are what staff see.
- Refusal text: follow the existing `_refusal` style: name the row (model, uuid or `file_path`, title) and the owner repo's name, and say what to do ("the row belongs to content repo X; remove it there or retire it first"). Collect all refusals into one message.
- App: model lives with the content models in `content_engine` unless a new app is already planned; `ContentSave` is there (`models/content_saves.py`), and the FK from `ContentSave` to the repo stays inside one app, which avoids a cross-app migration dependency.
- Migrations: one migration creating `ContentRepo`, then the nullable FK additions (all 13 in one migration or per-app migrations, in dependency order). Never edit existing migrations (`CLAUDE.md`).

## 7. Risks worth putting into the spec

- Drift: a 13th retirable model added later without the column silently stays whole-site-swept. Add a test asserting every `RETIRABLE_MODELS` member has `content_repo`.
- Claiming by uuid: a repo claims any unowned row whose uuid it saves, including another repo's legacy content that was copied. This is the intended "repo claims the rows it saves" rule, but say so in the user docs.
- Moving content between repos: uuid in repo B for a row owned by A is refused. The author's path is: delete or retire in A (so A's save retires it), then B can claim it only once the row is unowned. But a retired row is still owned by A, so B is refused too. The spec needs an answer: either A's retire releases the owner (set `content_repo=None` on retire), or a retired row is claimable by anyone. This is the largest open design point in the ownership model. Releasing the owner on retire is the simplest, but it makes un-retire by A treat the row as unowned, which is fine, since A claims it again.
- Whole-site save while repos exist: it keeps owners, and its sweep retires rows of every repo. That is "behaves as today", but staff using both modes can retire repo-owned rows. State it in the docs update to `about-loading-course-content.md`.
- `File` rows: the clash is on `(site, file_path)`, where `file_path` is relative to the source path. Two repos with `images/a.png` are refused. The stored object key is `content_engine/{stem}{pk}{ext}`, so refusal protects the stored file too.
- Concurrency: no per-site save lock exists (research section 6). Two repo-scoped saves of different repos can run at once and touch disjoint rows, which is safe except for the `(site, slug)` and `File` constraints. The lock belongs to spec 2, but spec 1 should not make it harder.
- Order of the unique-name check: `UniqueConstraint(site, name)` plus a form-level `validate_constraints` message, so a duplicate gives a field error, not a 500.

## Sources

- https://docs.djangoproject.com/en/5.2/ref/models/fields/ (`on_delete` PROTECT/RESTRICT/SET_NULL, `related_name`, `related_query_name`)
- https://pypi.org/project/django-fernet-encrypted-fields/ (SALT_KEY, rotation by list and re-save)
- https://djfernet.readthedocs.io/en/latest/ (related package, FERNET_KEYS rotation)
- https://forum.djangoproject.com/t/hide-password-field-on-django-admin-dashboard/13336 (custom ModelForm and widget for admin password fields)
- https://code.djangoproject.com/ticket/16845 (read-only password hash display in the admin)
- Repo: `freedom_ls/webhooks/models.py:434`, `config/settings_base.py:688-703`, `config/settings_prod.py:61`, `spec_dd/1. next/update_content_from_repos/research_content_save.md`

status: ok
reason: covered all five topics; web sources cover on_delete and encrypted-field rotation, the admin write-only pattern rests on Django widget behaviour and general practice, marked where unsourced
