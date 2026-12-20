# Research: known complaints

Topic: what users commonly complain about with per-source ownership of synced content, scoped pruning, stored repo tokens and admin-registered content repos.

Evidence strength: thin. The searches found docs, a few old tracker tickets and vendor blogs, not many first-hand complaint threads. Each point says what it rests on. Items marked "inference" are mine, not a source's.

## 1. Pruning or deleting another source's objects

- Argo CD tracks each resource to one Application. Without the `FailOnSharedResource` sync option, it applies manifests whatever their owner. With it, the sync fails when another Application already applied the resource. The usual advice is to put shared resources in one dedicated Application with pruning off. Argo CD also has a `Prune=false` annotation to protect single objects. A third-party blog says this also stops deletion when the object leaves the manifest source.
  - Lesson for FLS: the ownership refusal ("refuse to write a row another repo owns") matches Argo's opt-in fail-on-shared mode. Argo's default is silent take-over, and that default is what causes the complaints. Refusing by default is the safer choice.
  - Sources: https://oneuptime.com/blog/post/2026-02-26-argocd-shared-resources-between-applications/markdown ; https://argo-cd.readthedocs.io/en/release-3.0/user-guide/sync-options/ (vendor blog plus official docs).
- Deleting an Application that has the resources finalizer deletes everything it deployed. ApplicationSets added `preserveResourcesOnDeletion` to avoid this.
  - Lesson: removing a source is a destructive act. This supports the settled answer that deleting a content repo is refused while it owns live rows.
  - Source: https://argo-cd.readthedocs.io/en/release-3.0/operator-manual/applicationset/Application-Deletion/

## 2. Objects stuck "owned" by a removed source, and adoption of unmanaged objects

- No first-hand complaint thread found. Inference from the Argo material: once an owner is gone, users want either a way to release the objects or a clear refusal that names them. The settled design (refuse deletion while rows are owned, history keeps the save but loses the link) avoids orphan owners. Unowned existing rows are only claimed on save and never retired by a scoped save. That is the same "do not delete what you did not create" stance as Argo's `Prune=false`.
- Open point for the spec (inference): the refusal on deletion should list the owned rows or give a count. Otherwise staff cannot tell what blocks them. A path to release ownership, for example by re-saving the rows as another repo or whole-site, should be stated or explicitly left out.

## 3. Ownership conflicts on shared paths and silent overwrite

- Moodle: MDL-39765 reports a file in course legacy files not replaced by the backup version in a "merge into current course" restore. The reporter argued a file should never be overwritten during merge, and the ticket was closed "Won't Do". This shows users disagree on overwrite versus keep. Whichever way it goes, the behaviour has to be explicit. Source: https://tracker-old.moodle.org/browse/MDL-39765
- Moodle: MDL-58594, duplicate items skipped instead of duplicated on restore. Fixed. Source: https://tracker-old.moodle.org/browse/MDL-58594
- Moodle: MDL-33430, after a full restore into a new course, file aliases point at new copies, not the originals. This is the cross-reference problem. FLS declares cross-repo path references out of scope, which is consistent. Source: https://tracker-old.moodle.org/browse/MDL-33430
- Moodle: MDL-32598, restoring one kind of backup overwrites course config (names, dates, settings) as a side effect. Source: https://tracker-old.moodle.org/browse/MDL-32598
- No Open edX results were found.
- Lesson: the complaints are about silent partial overwrite and surprising side effects. Refusing two repos that hold `images/a.png`, with a message naming the file and its owner, is the answer the evidence favours.

## 4. Opaque refusal errors

- The Netlify/Decap thread "Please ask your administrator to reissue Git the Gateway token" shows the pattern: a generic error that the poster could not map to a cause, with the fix hidden in a settings page. Source: https://answers.netlify.com/t/please-ask-your-administrator-to-reissue-git-the-gateway-token-error/79880
- Lesson (inference): each refusal should name the row, the owner repo and the action to take. The idea already asks for this on ownership clashes. The same applies to the course-retire guard and to the repo-delete refusal.

## 5. Token expiry

- GitHub fine-grained PATs expire and are revoked automatically at that date. Scripts using them then fail. Users have asked for more expiry options (community discussion 184161). The 2022 launch coverage called enforced expiry "controversial" and gave one year as the maximum, but I did not confirm the current limit on GitHub's own pages. GitHub's own advice for long-term automation is GitHub Apps or Actions. Sources: https://github.com/orgs/community/discussions/184161 ; https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/token-expiration-and-revocation ; https://github.blog/security/application-security/introducing-fine-grained-personal-access-tokens-for-github/ ; https://www.devclass.com/development/2022/10/19/github-fixes-over-broad-token-permissions-with-fine-grained-personal-access-tokens-and-controversial-enforced-expiration/1626486
- Lesson (inference): the typical failure is a sync that works for months and then fails with an auth error nobody connects to expiry. Spec 1 only stores the token. It should still decide whether to record an optional expiry date or "token set on" date on the content repo. Otherwise spec 2 inherits an opaque failure. Spec 2's error message should say "token may have expired".

## 6. Leaked or displayed secrets, and losing the secret when editing the form

- Drupal Apple News module: re-saving the settings form wiped the stored API secret because the field was hidden and submitted blank. This is the exact "lose the secret on edit" failure. Source: https://www.drupal.org/node/3206853 (from the search snippet, not read in full).
- Django's own `password` input does not repopulate stored values, so a naive form submits blank. Django's user admin avoids this with a display-only hash widget. A `ModelAdmin.sensitive_fields` idea was proposed in a Django ticket, and I did not check whether it was merged. Sources: https://code.djangoproject.com/ticket/16845 ; https://forum.djangoproject.com/t/hide-password-field-on-django-admin-dashboard/13336
- Reference design: TOM Toolkit's `EncryptedModelField` keeps the stored value on blank input, replaces it on new input, and has an explicit Clear option. Source: https://tom-toolkit.readthedocs.io/en/latest/customization/encrypted_model_fields.html
- Lesson: the form needs three explicit behaviours: blank keeps, new value replaces, and a separate way to clear. Tests should cover "edit another field, token survives". It also should not show a masked tail or the value in the admin change list, the history `LogEntry` change message, `__str__` or error pages (inference).

## 7. Encrypted-field key loss

- Encrypted fields tied to `SECRET_KEY` become unreadable if the key changes without re-encrypting. Recovery needs the old key. Django's `SECRET_KEY_FALLBACKS` and key lists (django-fernet-encrypted-fields) are the usual rotation route. djfernet warns that losing any key used to save data loses that data. Sources: https://tom-toolkit.readthedocs.io/en/3.0.0/deployment/encryption.html ; https://pypi.org/project/django-fernet-encrypted-fields/ ; https://djfernet.readthedocs.io/en/latest/
- Lesson: the idea uses the existing `SALT_KEY`. The spec should say what staff see when decryption fails (a clear "re-enter the token" state, not a 500) and that rotating `SALT_KEY` invalidates stored tokens. I did not find the exact `SALT_KEY` behaviour in the encrypted-field package FLS uses.

## Summary of design pressures for the spec

1. Refuse by default on ownership clashes. Argo's silent take-over default and Moodle's silent overwrite are the sources of complaints.
2. Make every refusal name the row, the owner and the next step.
3. Block repo deletion while it owns rows and list or count them. Say how ownership is released, or that it is not.
4. Token form: blank keeps, new replaces, explicit clear. Never render or log the value.
5. Plan for expiry and key loss. Consider an optional expiry date field, and handle a decryption failure gracefully.

status: ok
reason: Done. Evidence is thin on first-hand complaints for items 2 and 4. Those points are marked as inference. No Open edX results were found.
