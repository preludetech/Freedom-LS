# Best practices: organisation configuration through the educator interface

Scope note: web research was light (two searches). Items marked (unverified) come from general knowledge, not a fetched source.

## 1. Cascading settings: data model and resolution

- Established pattern (GitLab "cascading settings", Google Admin, Optimizely, Brainboard): each level stores either a value or "no value"; the effective value is the nearest ancestor with a value; a level can also lock a setting so lower levels cannot override it.
  - GitLab development docs: https://docs.gitlab.com/development/cascading_settings/
  - Hierarchical configuration inheritance pattern: https://configcraft.readthedocs.io/en/latest/01-Hierarchy-Configuration-Inheritance-Pattern/index.html
  - Brainboard (Organization -> Project -> Environment, reset when set at current level, lock): https://docs.brainboard.co/settings/overview
- Modelling recommendation: nullable column = inherit (NULL means "use default"), non-null = explicit override. Use a separate explicit flag only when NULL is itself a valid value (for example a nullable "reply-to" or a boolean needing three states). For booleans use a nullable BooleanField, not a default False. GitLab's approach also stores a lock flag per setting for ancestor enforcement; only add this if the spec asks for it (unverified for FLS needs).
- Resolution: one resolver function that walks the chain (Site -> Organisation -> Cohort -> Learner, plus course registration) and returns a value plus its source level, e.g. `ResolvedSetting(value, source)`. Keep a single implementation and test it per level. Avoid copying values down to children (copy-on-create drifts when the parent changes).
- Query cost: resolve by select_related over the chain, and resolve all settings for a level in one pass, to avoid N+1 queries on list pages.
- Provenance: return the source object from the resolver so the UI can say "Inherited from Organisation: Acme". Optimizely and Google Admin show the inherited state and the source level.
  - https://support.optimizely.com/hc/en-us/articles/4413199993997-Restore-setting-defaults
  - https://support.google.com/a/answer/9539295
- Site-aware multi-tenancy: the Site level is the root default and should be editable only by superusers or site staff, with the Organisation level below it.

## 2. Form UX for override and reset

- Pattern across products: per-field control with two states, "Inherit" and "Override". Show the inherited value (read-only or greyed) with its source. Windows Terminal's cascading-settings spec proposes "Overrides Base layer" help text and a per-control reset icon with tooltip "Reset": https://cdn05042023.gitlink.org.cn/folkslinux/windows-terminal/src/branch/main/doc/specs/%231564%20-%20Settings%20UI/cascading-settings.md
- SolidWorks highlights changed options and offers "Revert to Global/Group Settings": https://help.solidworks.com/2023/English/SolidWorks/Install_Guide/c_inheritance_global_group_settings.htm
- GitLab Organizations design issue on setting inheritance: https://gitlab.com/gitlab-org/gitlab/-/issues/427693
- Recommendations:
  - Toggle per field ("Use inherited value (Organisation: X)" checkbox or segmented control). Unchecking enables the input, pre-filled with the inherited value.
  - Reset must set the field to NULL server-side. A disabled input is not submitted, so use an explicit hidden or checkbox field such as `<field>__inherit`, not the absence of a value.
  - With HTMX, reset can swap only the field row (return 422 on validation errors per project convention) and re-render the inherited value and source.
  - Mark overridden fields visibly and give a keyboard-accessible reset button with an accessible name that includes the field label.
  - When the parent value changes, children that inherit change too. Show a count of "N cohorts override this" on the parent (optional).

## 3. Delegated tenant administration and permissions

- Authorise by object, not by role alone: check that the user is an admin of this specific organisation (and for lower levels, that the cohort or learner belongs to it). Never trust IDs from URLs without scoping the queryset to the user's organisations (use `get_object_or_404` on a pre-filtered queryset so other tenants' objects return 404).
- Use a membership model with a role per organisation (user, organisation, role) and one permission helper used by every view, and test it. Prefer Django permissions or a small explicit check over scattered `is_staff` tests (unverified).
- Edits allowed at a level should be limited to settings applicable at that level. Site-level settings stay superuser-only.
- Removing settings from Django admin: keep the model registered read-only if staff need support visibility (unverified), otherwise unregister; migrate any admin-only workflows first.
- Test cross-tenant access explicitly (an admin of org A cannot read or write org B's branding or settings).

## 4. Safe image upload for logos

- OWASP File Upload Cheat Sheet: allow-list extensions, validate content type and content (not the client's Content-Type), rename files, limit size, store outside the web root or on separate storage/domain, and do not write custom validation logic when a library exists: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- Django's ImageField advisory: Pillow verification passes a file that starts with a valid PNG header followed by HTML; Django cannot fix this itself. Mitigate by re-encoding images through Pillow, serving with correct Content-Type and `X-Content-Type-Options: nosniff`, and serving uploads from a separate domain or with CSP: https://djangoproject.com/weblog/2013/dec/02/image-field-advisory and https://django.readthedocs.io/en/1.11.x/topics/security.html
- SVG: Pillow cannot parse SVG, and SVG can contain scripts and event handlers. Safest choice is to not accept SVG; accept PNG, WebP, JPEG only. If SVG is required, sanitise server-side (django-filer rewrites SVG stripping scripts and handlers, and rejects HTML by default) and serve with a restrictive CSP, ideally only via `<img>` tags (scripts do not run in `<img>`, but they do when the file is opened directly): https://django-filer.readthedocs.io/en/latest/validation.html
- Practical checklist:
  - Max file size (for example 1-2 MB) enforced in the form and by the web server's request limit.
  - Allow-list formats, check with Pillow `Image.open().verify()` then re-open and re-save (strips metadata and polyglot payloads); cap pixel dimensions to prevent decompression bombs (Pillow's `MAX_IMAGE_PIXELS`).
  - Generate the storage filename (uuid) and path per organisation; never use the user-supplied name.
  - Separate fields for light-background logo, dark-background logo and profile logo, each with its own size/aspect guidance; show a preview on the matching background colour.
  - Replace: delete the old file after the new one saves successfully (on transaction commit), so a failed save never loses the old logo. Remove: clear field and delete file; the UI then falls back to inherited or default branding.
  - Use `FileField` storage cleanup on `transaction.on_commit` rather than in `delete()` signals alone, to avoid orphaned or prematurely deleted files.
  - Short bio: plain text with a length limit, rendered with auto-escaping; if markdown is allowed, sanitise.

## 5. Audit logging of configuration changes

- Record who, when, which organisation/level, which setting, old value, new value (and for inherit/reset, record the transition "override -> inherit"). Log in the same transaction as the change so the log cannot disagree with the data.
- Options: django-simple-history (per-model history rows), django-auditlog, or django-pghistory (trigger-based, captures changes made outside views) (unverified; check current maintenance before choosing). A small explicit `ConfigChange` model written by a single save helper is acceptable when only a few models are involved.
- Store file changes as filename/hash references, not file contents. Make the log append-only and viewable by organisation admins for their own organisation only.
- Capture the acting user and request context (IP optional) via middleware or by passing the user explicitly to the save helper.
- Do not add logging beyond what the spec asks (project convention: no logging unless asked), so confirm audit logging is in scope; it is a data-model audit trail, not application logging.

## 6. Risks and open decisions for the spec

- Whether to support a "locked by parent" flag (GitLab does); it adds a column per setting and UI states.
- SVG: accept or reject.
- Which audit mechanism (library vs small model).
- Behaviour of existing admin-configured data when moving settings to UI (data migration is not needed if the fields stay in place).
- Per-course-registration level: clarify who can edit it (educator vs learner).

## References

- https://docs.gitlab.com/development/cascading_settings/
- https://configcraft.readthedocs.io/en/latest/01-Hierarchy-Configuration-Inheritance-Pattern/index.html
- https://docs.brainboard.co/settings/overview
- https://support.optimizely.com/hc/en-us/articles/4413199993997-Restore-setting-defaults
- https://support.google.com/a/answer/9539295
- https://cdn05042023.gitlink.org.cn/folkslinux/windows-terminal/src/branch/main/doc/specs/%231564%20-%20Settings%20UI/cascading-settings.md
- https://help.solidworks.com/2023/English/SolidWorks/Install_Guide/c_inheritance_global_group_settings.htm
- https://gitlab.com/gitlab-org/gitlab/-/issues/427693
- https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- https://djangoproject.com/weblog/2013/dec/02/image-field-advisory
- https://django.readthedocs.io/en/1.11.x/topics/security.html
- https://django-filer.readthedocs.io/en/latest/validation.html

status: ok
