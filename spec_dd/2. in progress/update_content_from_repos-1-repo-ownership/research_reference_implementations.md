# Research: how reference implementations record source ownership and scope pruning

Extends `spec_dd/1. next/update_content_from_repos/research_comparable_systems.md`, which covered auth, triggers and run records. This file covers only ownership, scoped pruning, adoption and conflicts. Terms in quotes belong to the system named.

Provenance: Argo CD tracking and Helm `--take-ownership` were fetched live. Everything else is from knowledge of public docs and is marked (verify) where least certain.

## 1. Per system

### Argo CD (fetched)
- Concept: an Application "manages" resources. Ownership is recorded on each resource by a "tracking method": `annotation` (default, `argocd.argoproj.io/tracking-id`), `label` (`app.kubernetes.io/instance`), or `annotation+label` (label informational only).
- Pruning: scoped by the tracking marker. A sync with prune deletes only resources the Application tracks that are no longer in git. Resources tracked by another Application, or with no marker, are not touched.
- Why annotation beat label: other tools (Helm charts, operators) write the same label, "confusing Argo CD about the owner". A dedicated, namespaced key avoids clashes. Lesson: use an owner column that only this feature writes.
- Cross-instance clashes: `installationID` adds a second annotation so two Argo CD instances do not claim one another's resources. Lesson: owner identity needs a scope beyond the name (here, the site).
- Conflict: a resource already tracked by another Application is reported as a sync problem (a "SharedResourceWarning", verify), not silently re-owned.
- Adoption: not stated in the fetched page. In practice an unmarked live object is "adopted" by being applied and gaining the annotation (verify).
- https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/

### Flux (verify)
- Concept: a Kustomization "owns" what it applied. Ownership is a label pair `kustomize.toolkit.fluxcd.io/name` and `/namespace` on each object, plus an inventory (a list of object refs) in the Kustomization status.
- Pruning: `prune: true` deletes objects in the inventory that the new build no longer contains. Scope is the inventory, so nothing outside it is deleted. This is a "ownership table" design: a list held on the owner, not (only) a column on the row.
- Conflict: server-side apply field ownership ("managedFields" / field manager) means a second owner changing the same field gets a conflict error unless forced.
- Escape hatch: `kustomize.toolkit.fluxcd.io/prune: disabled` annotation on an object opts it out of pruning. Lesson: a per-row "never prune" flag is a known need.
- https://fluxcd.io/flux/components/kustomize/kustomizations/

### Helm
- Concept: a "release" owns its resources. Helm 3 stamps `meta.helm.sh/release-name`, `meta.helm.sh/release-namespace` annotations and the label `app.kubernetes.io/managed-by: Helm` (verify key names).
- Conflict: installing a chart whose object already exists and lacks matching annotations fails with an "invalid ownership metadata" error naming the object and the annotation mismatch (verify exact text). This is the closest match to the spec's refusal, which names the row and its owner.
- Adoption: explicit and opt-in. Manually add the annotations, or (newer Helm) `--take-ownership`: "if set, install will ignore the check for helm annotations and take ownership of the existing resources" (fetched). Default is refuse.
- Pruning: upgrade deletes only objects recorded in the previous release manifest (stored in the release secret). Scope is the release record, not a cluster-wide scan.
- https://helm.sh/docs/helm/helm_install/ , https://helm.sh/docs/helm/helm_upgrade/

### Terraform (verify)
- Concept: "state" per "workspace"/backend lists every resource the configuration manages. There is no per-object owner mark; the state file is the ownership table.
- Pruning: destroy-on-removal is scoped to what state holds. Objects not in state are invisible.
- Adoption: pre-existing real objects are not touched until imported (`terraform import`, or an `import` block). Creating something that already exists fails with an "already exists" error. Default is refuse, adoption is explicit and per object.
- Lesson: unowned objects are inert until a deliberate act claims them.
- https://developer.hashicorp.com/terraform/language/state , https://developer.hashicorp.com/terraform/language/import

### Kubernetes garbage collection (verify)
- Concept: `metadata.ownerReferences` on a dependent points to its owner (kind, name, uid). An owner has no list of dependents; the link is a column-like field on the child. Deleting the owner cascades to dependents ("foreground", "background", or "orphan" policies).
- Lesson: the "orphan" policy is the precedent for the spec's rule that deleting a repo is refused or leaves rows unowned. Here the owner answered: refuse while live rows exist.
- https://kubernetes.io/docs/concepts/architecture/garbage-collection/

### Open edX course import (`import_from_xml`) (verify)
- Concept: the unit of ownership is the course key (`org/course/run`). Import is "into a course", replacing that course's content wholesale. Content from other courses is never in scope, so there is no cross-source conflict model.
- Pruning: importing OLX into an existing course key replaces the course's blocks. Blocks absent from the archive are removed from that course. Scope is the course, which is a hard container boundary rather than an owner column.
- Git import (`git_add_course`) maps one repo to one course directory. One repo, one course. It does not support several repos feeding one course.
- Lesson: Open edX avoids the problem by making the container the owner. FLS cannot, since several repos load into one site, and a repo holds many courses.
- https://github.com/openedx/edx-platform , https://docs.openedx.org/en/latest/

### Moodle and Canvas course import (verify)
- Moodle "restore" and Canvas "Import Content" both merge a package into a chosen course. Moodle offers "Merge the backup course into this course" versus "Delete the contents of this course and then restore". Canvas offers "Overwrite assessment content with matching IDs" and tracks the "migration_id" of each item so a re-import updates rather than duplicates.
- Concepts: Canvas's `migration_id` is a per-source stable identifier stored on each object. It is identity, not ownership: it answers "same item as last time?", not "whose is it?". Items without a match are left alone; Canvas never prunes on import.
- Lesson: "merge" mode (no prune) and "replace" mode (prune) are separate, user-chosen. FLS's whole-site save is replace; repo-scoped is replace within an owner.
- https://canvas.instructure.com/doc/api/content_migrations.html , https://docs.moodle.org/en/Course_restore

### Hugo / Netlify CMS (Decap) multi-source content (verify)
- Hugo "modules" mount several sources into one virtual file system. Mounts have a `source` and `target`; the later mount wins on a path clash (union file system, last wins). No ownership record, and no pruning, as the output is rebuilt from scratch.
- Decap CMS has "collections", each mapped to a folder; a file belongs to the collection whose folder holds it. Ownership is by path, not by a stored mark.
- Lesson: build-time systems resolve clashes by precedence order because they rebuild everything. A persistent DB with incremental sync must instead record owner, which is the spec's situation. Precedence ("last wins") is exactly the silent overwrite the spec forbids for `File` paths.
- https://gohugo.io/hugo-modules/configuration/#module-configuration-mounts , https://decapcms.org/docs/collection-types/

### Django fixture and sync packages (verify)
- `loaddata` is upsert by primary key with no pruning and no owner. Objects not in the fixture stay.
- `django-import-export` and `django-fixture-magic` likewise have no source ownership. `django-sync-models`-style packages key on a natural key and never delete.
- `django-modeltranslation`-style and `django-treebeard` packages are irrelevant here.
- Wagtail "import-export" and `wagtail-transfer` record source identity: wagtail-transfer keeps an `IDMapping` table (source site, model, source id, local id) so repeated transfers update the same local object. This is an "ownership/identity table keyed by row" design, and the only Django precedent found that stores origin in a separate table.
- Lesson: no Django package found does repo-scoped pruning. The nearest is the mapping table in wagtail-transfer.
- https://docs.djangoproject.com/en/stable/ref/django-admin/#loaddata , https://wagtail.github.io/wagtail-transfer/

## 2. Cross-cutting patterns

| Question | Common answer | Systems |
|---|---|---|
| Where is the owner recorded? | Either a mark on the object (column/label/annotation/ownerReference) or a list on the owner (state, inventory, release manifest). | Mark: Argo CD, Helm, k8s GC, Canvas. List: Terraform, Flux (also marks), Helm manifest. |
| What scopes the prune? | Only objects the owner recorded. Never "everything not seen". | Argo CD, Flux, Helm, Terraform |
| Pre-existing unowned objects | Left alone by prune. Writing over one is either refused until an explicit adopt step (Helm, Terraform) or silently claimed on apply (Argo CD, verify). | |
| Object owned by another owner | Refuse and name both the object and the other owner (Helm), or warn and do not re-own (Argo CD). Never silent overwrite except last-wins build systems (Hugo). | |
| Owner identity | Name plus a scope qualifier (namespace, installationID, workspace). | Flux, Argo CD, Terraform |
| Opt-out of prune | A per-object marker. | Flux `prune: disabled`, Argo CD `Prune=false` sync option (verify) |
| Deleting the owner | Cascade, orphan or refuse. | k8s GC offers all three |
| Per-owner run record | Status or history on the owner. | Flux status, Helm release history, Terraform state serial |

## 3. Bearing on the spec

1. Column versus table (the open question). Mark-on-object (a nullable FK column on each retirable model) matches Argo CD, Helm and ownerReferences, and makes the retire sweep a plain filter `owner=repo`. A table or inventory matches Terraform and Flux and suits objects you cannot alter. FLS controls its models, and `File` identity is `(site, file_path)`, so a column fits. Only wagtail-transfer's `IDMapping` argues for a table, and it exists to serve foreign ids FLS does not have.
2. Unowned rows are inert to a repo-scoped prune. Every prune-by-owner system behaves so. This matches the spec.
3. Adoption. The spec lets a repo claim a row by saving it, which is Argo CD-like. Helm and Terraform instead refuse until an explicit adopt. The spec's choice is simpler but makes the first repo to save a path claim any unowned row. This is a decision to state in the spec, since no content repo option such as Helm's `--take-ownership` is planned.
4. Refusal message. Helm's precedent: name the object and what owns it. The spec already says so. Refuse before writing anything, as Helm does at the pre-flight check, so a refused save leaves no partial state.
5. Whole-site save leaves owners unchanged (the answer given). No reference system has an owner-blind apply, except Moodle/Canvas merge, which also leaves untouched items alone. Argo CD would re-stamp. The spec's choice is the conservative one.
6. Delete of an owner while it owns rows: refuse (answered). The k8s "orphan" analogue is the alternative the owner rejected.
7. Owner identity: name unique per site, matching the Argo CD `installationID` and Flux namespace lessons that a bare name is not unique enough across scopes. Site-aware models already give this.
8. A per-row "never prune" flag (Flux) is a known add-on. It is out of scope here; mention only to say it was seen and not taken.

## URLs
- https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/
- https://helm.sh/docs/helm/helm_install/
- https://fluxcd.io/flux/components/kustomize/kustomizations/
- https://developer.hashicorp.com/terraform/language/state
- https://developer.hashicorp.com/terraform/language/import
- https://kubernetes.io/docs/concepts/architecture/garbage-collection/
- https://github.com/openedx/edx-platform
- https://canvas.instructure.com/doc/api/content_migrations.html
- https://docs.moodle.org/en/Course_restore
- https://gohugo.io/hugo-modules/configuration/
- https://decapcms.org/docs/collection-types/
- https://docs.djangoproject.com/en/stable/ref/django-admin/#loaddata
- https://wagtail.github.io/wagtail-transfer/

status: ok
reason: two sources fetched live (Argo CD, Helm); the rest written from knowledge and marked verify
