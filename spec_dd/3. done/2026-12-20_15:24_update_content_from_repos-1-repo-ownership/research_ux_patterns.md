# Research: UX patterns for content repo ownership

Scope: the content repo admin form, the refused delete, and the `content_save` terminal output.
Web findings carry URLs. Items marked "from memory" were not re-fetched this session and need a check before the spec relies on them.

## 1. Project conventions that apply

- `claude_plugins/fls-dev/skills/admin-interface/SKILL.md`: the admin class extends `SiteAwareModelAdmin` (Unfold base). `site` is never shown or edited. `SiteAwareModelAdmin` excludes it. Read the ds `admin_unfold.md` and `admin_guardian.md` resources before writing the class.
- The ds admin skill is at `/home/sheena/workspace/control_plane_plugins/plugins/django-stack/skills/admin-interface/SKILL.md`. The `ds/` path in the brief does not exist. It routes to `admin_unfold.md` and `admin_guardian.md`. Register with `@admin.register`, use `fieldsets`, and use `readonly_fields` for generated fields.
- `.claude/skills/brand-guidelines/voice.md` sets the copy rules:
  - Error messages "name the specific problem, suggest a specific fix", with blame left out.
  - Use the plain word for bad news ("Refused", not a softened one). A reason is labelled "Reason".
  - A failure that may have left work half done says so and says how to see what changed before it says to run it again.
  - Help text under a field is one short line. Requirements read as a key-value list.
  - A disabled action shows its reason beside the control.
  - Routine messages end on a full stop.
  - Use "content", not "curriculum".
- Existing precedent for a write-only secret, `freedom_ls/webhooks/forms.py` `WebhookSecretForm` (about line 164):
  - On edit it uses `PasswordInput(attrs={"placeholder": "Enter new value to change"}, render_value=True)`, `required=False`, and `clean_encrypted_value` keeps the stored value when the field is left blank.
  - `render_value=True` puts the stored value in the page HTML. That breaks the "never renders the stored value" rule in this spec, so do not copy it as is.
  - The field is an `EncryptedTextField` (`freedom_ls/webhooks/models.py`), the same type this spec uses.
  - The create form there uses a plain `TextInput`, which also shows the value on screen.

## 2. Write-only secret fields

Observed pattern:

- Django's `PasswordInput` defaults to `render_value=False`, so the value is never in the HTML. The widget exists to stop cleartext values in the page. [Django ticket 3409](https://code.djangoproject.com/ticket/3409), [Django ticket 13787](https://code.djangoproject.com/ticket/13787).
- The convention for "blank means keep" is long established in change forms: "If they are both empty, do nothing (keep the old password)". [django-developers thread](https://groups.google.com/g/django-developers/c/tWp9Bh3gyYU).
- GitHub fine-grained tokens are not re-shown after creation. The token list shows name, expiry and delete. GitHub removes tokens unused for a year. The docs page does not state "shown once". [GitHub docs](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens).
- From memory, not fetched: GitHub Actions secrets, GitLab CI variables, Vercel and Netlify env vars all show the secret as masked dots or hidden. They offer an "Update" or "Edit" action that replaces the value. They show "Updated N days ago" beside it. The value cannot be read back.

Patterns to take:

1. **Set or replace by typing.** The field is empty on every render, including after a validation error elsewhere on the form. With `render_value=False` Django already empties it.
2. **Blank means keep, said once.** Help text (one line): "Leave blank to keep the current token." On create, with no token stored: "Read-only HTTPS token." Do not rely on a placeholder alone, because a placeholder disappears once someone types.
3. **Show state, not value.** Put a read-only status line beside the field with the plain fact: "Token set" or "No token set". Add "Updated 3 Nov 2026, 07:37" if the model records when. Use `<c-datetime>`, which staff-facing pages use for date-times. A "set" indicator is the one thing every service above shows, and it is how staff tell "blank because unset" from "blank because hidden". The spec needs to decide whether to add a `token_updated_at` field. Without one, show only "Token set". Do not build more than that unprompted (project rule: no unrequested functionality).
4. **Clearing is a separate decision.** Blank-keeps means a blank submit cannot remove the token. The settled scope has no "remove" requirement. If clearing is needed, use an explicit "Clear token" checkbox (the Django `ClearableFileInput` model), not an empty submit. Flag as an open question.
5. **Where the state lives.** Render the status through a form-level read-only helper or a `readonly_fields` method (for example `token_status`) on the admin. The encrypted model field itself stays out of `fields`. Use a separate non-model form field such as `new_token` so the stored value is never bound to a widget. That is safer than `render_value=False` on the model field, because `ModelForm` would otherwise load the stored value as `initial`.
6. **Keep the value out of the other admin surfaces.** The change list `list_display`, `search_fields`, the history log (admin `LogEntry` change messages list changed field names only, not values) and `__str__` must not include the token. Exclude the model field from `list_display` and `readonly_fields`. A `readonly_fields` entry for the raw field would print it.
7. **Name the token's job.** The label is "Token" or "Access token", with a one-line help of the kind the voice file wants. Requirements as a key-value list: `Type: read-only HTTPS token (GitHub fine-grained personal access token)`. Scope belongs in the docs.

## 3. Refusal messages that name the object and its owner

Seen in tools that guard shared state:

- Terraform and kubectl name both the resource and the conflicting manager. Kubernetes server-side apply reports a conflict as "conflict with "manager-name" using apps/v1: .spec.replicas", which names the field and the current owner. (From memory.)
- Argo CD tracks ownership with the `app.kubernetes.io/instance` label or the `argocd.argoproj.io/tracking-id` annotation. A resource carries the name of the Application that manages it, and Argo CD surfaces this in the UI. Label collisions with Helm are a known cause of confusing "who owns this" errors, which is the argument for a dedicated ownership field rather than a shared, generic one. [Argo CD resource tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking).

Pattern for `content_save` (voice file: name the problem, suggest the fix, no blame):

```
Refused: topic "Intro to Soil" (uuid 3f2a…) is owned by content repo "biology-content".
This save is as content repo "chemistry-content", so it did not write the row.
Nothing was written.
To move it, save it as "biology-content" or give the row a new uuid.
```

Rules that follow:

- Name the model, the row's human identifier (title or `file_path`) and the owning repo by its name. Add the uuid as a second token for grep. For `File` rows the identifier is `(site, file_path)`, so print the path: "File images/a.png is owned by content repo "biology-content"".
- State the save's own repo ("saving as ...") so the reader sees both sides.
- Report all conflicts in one pass with a count and a limit (for example the first 20, then "and 14 more"). One refusal per run that stops at the first conflict forces a fix-and-rerun loop.
- Say whether anything was written. The voice file requires this when work may be half done. If the refusal comes before any write (a pre-check), say "Nothing was written." The spec should say whether the check runs before the transaction. If it runs inside the transaction and rolls back, the same sentence is true.
- Non-zero exit via `CommandError`, so scripts and CI fail.
- End on a full stop. No stack trace. Do not say "Error:" alone.

Course-retire guard (`_refuse_course_retire`) output, same shape:

```
Refused: this save as content repo "biology-content" would retire 2 courses: "Soil 101", "Rivers".
Check that the path points at the whole content directory.
To retire them anyway, run again with --allow-course-retire.
```

- Count only the repo's own courses, and name the repo, so it is clear why other repos' courses are not mentioned.
- Name the likely cause first (wrong path), then the override. That is the "suggest a specific fix" rule.

## 4. Deletion protection in the Django admin

- Django's admin delete view calls `ModelAdmin.get_deleted_objects`. When `on_delete=PROTECT` objects are in the way, the confirmation page shows "Cannot delete <object>" with the sentence "Deleting the <model> '<object>' would require deleting the following protected related objects:" and a list of them, with no confirm button. The bulk "delete selected" action does the same through the same function. (From memory of `django/contrib/admin/utils.py`; not fetched.) A change list action or detail-page delete therefore needs no custom code if the owned rows hold a `PROTECT` foreign key to the repo.
- Django 6.1 adds `delete_confirmation_max_display` to cap how many related objects the page lists. [Django admin docs](https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.ModelAdmin.get_deleted_objects). A repo can own thousands of rows, so set it (for example 20), or override `get_deleted_objects` to summarise by model ("Topics: 412, Files: 88").
- Fit with the settled answer: "refused until no live rows are owned", and `ContentSave` "loses the link to the repo". That gives `PROTECT` from owned rows and `SET_NULL` from `ContentSave`.
  - A plain `PROTECT` blocks on retired rows too, because PROTECT does not know what "live" means. If retired rows keep their owner, the admin will refuse a delete for rows the user cannot see. Decide which: retired rows lose their owner on retire, or `get_deleted_objects` and `has_delete_permission` are overridden to count live rows only. Flag for the spec.
  - Name the refusal by the plain word and give the way out, in the voice file's words. The stock Django text is acceptable but generic. A custom message from `has_delete_permission` or a `delete_view` override reads better: "Cannot delete content repo "biology-content": it owns 412 live rows (Topics 300, Courses 4, Files 88). Retire or move them first." The way out must be a real action. Check what is possible before the message promises it.
  - Also guard the queryset delete path. `delete_selected` and `QuerySet.delete()` raise `ProtectedError` as well, so a shell or script that deletes a repo gets the exception, not an admin message.
- Disabled-action rule from the voice file: if the Delete button is hidden through `has_delete_permission`, the reason must show beside it. Hiding silently is the pattern to avoid, so prefer letting Django show its "Cannot delete" page.
- On the change form, a read-only line "Owns 412 live rows" gives the reason before the user clicks delete. It reuses the same count as the refusal.

## 5. Showing ownership of a synced object to admins

- Argo CD shows the owning Application as a label on each resource and in the resource tree. Kubernetes shows `managedFields`, with the manager name per field. Both put the owner's name beside the object, never behind a click. [Argo CD resource tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking).
- Pattern for FLS: add a "Content repo" column to the change lists of the retirable models, and a read-only "Content repo" line on their change forms, showing the repo name or a blank/"None" state for rows no repo owns. A `list_filter` on the repo lets staff see everything one repo owns. A repo detail page can carry a count per model.
- Wording: "Content repo", the project's term. "Owner" is fine in the terminal message because the refusal is about ownership. The domain vocabulary file should be checked for the exact UI label before the spec fixes it.
- Rows with no owner show as "None", with no softened label. If that is not clear, use "Not owned by a content repo".
- The owner is read-only in the admin. Setting it by hand would bypass the refusal rule. The settled design lets saves write it.
- `ContentSave` list: show the repo name in a column, blank when the save had none, and still blank after the repo was deleted (the link is `SET_NULL`). A repo's name is lost with the link, so consider whether the history should keep the name as text. That is a spec question, not added here.

## 6. Open UX questions for the spec

1. Is there a way to clear the token, or only replace it?
2. Is a "token last updated" timestamp wanted, or only "Token set"?
3. Do retired rows keep their owner, and so block deletion of the repo, or does only live ownership count?
4. Does the ownership refusal run before any write? (Decides whether the message can say "Nothing was written.")
5. How many conflicts does the terminal output list before it truncates?
6. Does the `ContentSave` history keep the deleted repo's name as text?

## Sources

- [Django ticket 3409](https://code.djangoproject.com/ticket/3409)
- [Django ticket 13787](https://code.djangoproject.com/ticket/13787)
- [django-developers: keep password when both fields blank](https://groups.google.com/g/django-developers/c/tWp9Bh3gyYU)
- [Django admin docs: ModelAdmin, delete_confirmation_max_display](https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.ModelAdmin.get_deleted_objects)
- [GitHub: managing personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [Argo CD resource tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking)

status: ok
reason: Covered project conventions and web sources. GitLab, Vercel and Netlify behaviour, the Django protected-delete text and Kubernetes conflict wording are from memory and marked as such.
