---
description: Update the six operator and integrator docs in docs/product/ when a shipped feature changes what they say
allowed-tools: Read, Glob, Grep, Write, Edit, Bash, Skill, Agent
---

Update `docs/product/` for the feature just implemented, **if** it changed something one of the six docs below states or should state. Most features do not, and for those the correct output is no edit.

Inputs from the caller: `<spec-dir>`, `<todo-path>`, and `mode: hook`, passed as `Skill` args
when another command runs you as a hook. Without `mode: hook` you are standalone. In hook mode you
still commit your own work.

`<sdd>` is the `sdd directory` value under `## Plugins` in `.claude/fls-dev/config.md`. Write a script path as that value gives it, with no `./` prefix.

## Purpose and audience

These six docs are the only targets:

| Doc | A feature touches it when it changes |
|---|---|
| `configuration-and-extension.md` | a setting, a theming or branding hook, a replaceable backend or policy, the conformance suite |
| `deployment.md` | what a host must run, schedule, store or install |
| `security-and-data-handling.md` | a security control, who can reach protected data, the personal data stored, its retention or erasure |
| `multi-tenancy-and-isolation.md` | what is scoped to a site, or what an organisation decides |
| `webhooks.md` | an outbound event, its payload, signing or delivery |
| `roadmap.md` | something half-built, finished, or deliberately left out |

`README.md` there is their index. **Never create another doc in `docs/product/`.** How a feature works for the person using it belongs in the user manual, which its own documentation hook updates; a feature that only changes that needs no edit here.

The readers are operators, downstream integrators and security reviewers. They need to know *what is required, configurable, protected or missing*, not how it is implemented.

Write to that audience and at that altitude:

- Describe capabilities and configuration surfaces in prose. Name a setting when it is the configuration entry point; do not document its internal schema.
- **A typical feature update is a few sentences, and many features warrant none.** Gauge depth by the *altitude* defined above, not by the file's existing depth: some sections are over-detailed, and where you touch one, trim it toward the audience.
- **Default to a sentence or two inside an existing section.** A new `## ` section has to earn its place: it needs a capability a reader would scan the contents list for. Match the neighbouring sections' *shape* (paragraph length, bullets, bolded lead-ins) even though you do not match their depth.
- **Do not** dump code blocks, settings dictionaries, or registry contents; enumerate every field or option in a table; narrate internal mechanics, resolution order, or fallbacks; describe where things sit on the page or how they are styled and formatted; or restate anything covered elsewhere — link instead.

<!-- Any change to the litmus test must be mirrored into the worker bullets in Step 2. -->

**Altitude litmus test.** A sentence that *any* prong catches fails; rephrase it into plain product language, move it to its proper home, or cut it:

- *Symbols.* It names a Python/Django symbol — a view or URL route name, a model, method, field, an ORM type, or an internal status constant (e.g. `BLOCKED`/`READY`). The **only** code symbols that belong in these docs are **the name of a setting** an operator sets, or an author-facing content option — named in prose, never schema-dumped. A settings *key* qualifies; a *value* that might be put in one does not, so system-check and error IDs (`app_label.E001`), dotted import paths, permission codenames and internal event names are symbols however operator-adjacent they feel. A management command is nameable only when running it *is* the capability (`manage.py db_worker`, `content_save`) — never as a way of saying when internal machinery fires.
- *Mechanics.* It narrates *how* something is configured or behaves internally — specific tuning parameters (regions, checksums, timeouts, sampling rates, retry counts, TTLs), fallback/resolution behaviour beyond a single clause, or explicit-choice edge cases ("can instead opt into X via Y"). State the capability and its default, then stop; link the rest.
- *Wrong artifact.* It tells the reader to **do** something — change an entry in a setting, run a command, add an app, re-apply an override — or it only makes sense to someone upgrading from a previous version. Product docs describe the product as it stands today, not the transition: "is new", "after upgrading", "before X was introduced", "existing deployments" and "data from before this release" all fail. Route it and do not mirror it here: upgrade, migration and breaking-change content → `/update_upgrade_notes`; course-authoring guidance → `/update_claude_plugin_fls_content`.
- *Feature behaviour.* It describes what a learner or educator sees or does, or how a page is laid out. That is the user manual's job.

**Worked before/after** (the recurring failure mode — infrastructure prose with no symbols in it, so the symbol prong alone misses it):

> ❌ **Before (too low):** "…media files are stored via S3-compatible object storage, configured specifically for Cloudflare R2 (region, checksum, and compatibility settings suited to R2 rather than plain S3). Object storage is enabled by setting the storage bucket name via environment variable; if unset, the application falls back to local filesystem storage. Media is private by default: file links are time-limited signed URLs (one hour by default, configurable)… A deployment can instead opt into public, edge-cacheable serving via a custom domain, but that is an explicit choice."
>
> ✅ **After (right altitude):** "…media files are served from S3-compatible object storage (Cloudflare R2), enabled by setting the storage bucket environment variable; without it, media falls back to local filesystem storage. Media is **private by default** — links are time-limited signed URLs rather than permanently public, so application-gated course files aren't exposed to anyone who obtains a link. See [security and data handling](./security-and-data-handling.md)."
>
> *What was cut and why:* the R2-vs-S3 tuning settings, "one hour by default, configurable," and the custom-domain opt-in — all *mechanics*. What stays: the capability, the one config entry point (the bucket env var) with a one-clause fallback, and the reviewer-relevant posture (private-by-default), linked for the rationale.

**Worked before/after #2** (the other recurring failure — a backend-only change written up as a feature, with upgrade instructions attached):

> ❌ **Before (too low):** a new `## Boot-Time System Checks` section — 186 words in two unbroken paragraphs — added to *Configuration and Extension* for a change that registered two Django checks. It said they "run automatically on every `manage.py check`, `runserver`, and `migrate`", set out which condition is an error and which a warning and why, and closed by instructing any deployment silencing `freedom_ls_course_access.E001` to "move that entry to `freedom_ls_course_access.E002`".
>
> ✅ **After (right altitude):** the same heading over ~100 words — "Some wiring mistakes are caught without opting in to anything: FLS reports them when the application starts, rather than letting them surface later as a broken page for a learner." — then two short bullets naming what stops start-up and what only warns, and a closing line that a deployment can silence one individually and that removing an FLS app removes its checks with it.
>
> *What was cut and why:* the check IDs and the three-command list — *symbols*; an ID is a settings **value**, not the name of a setting, and the commands were cited to say when machinery fires, not as something anyone runs. The error-vs-warning rationale and the which-backends-are-exempt rule — *mechanics*. The whole `E001`→`E002` paragraph — *wrong artifact*: it is an upgrade instruction, and the identical text already existed in the feature's `upgrade_notes.md`, which owns it. The `## ` heading survived only because it names something an evaluator scans the contents list for; everything under it still had to earn its place, and most of it did not. Note that `SILENCED_SYSTEM_CHECKS` would have been *allowed* (it is the name of a setting) and was dropped anyway, because the sentence works without it. **Allowed is not the same as worth writing.**

**The spec names topics, not depth.** A spec's documentation section lists what a doc should mention. The altitude rules above decide how much of it to write, and they win: a spec bullet carrying model names, migration history or edge cases becomes one plain sentence, or none.

**Last gate: would a reviewer cut it?** For each sentence you are about to add, name the reader who acts differently for having read it. If you cannot, cut it. If that empties the edit, write nothing: "no change needed" is a normal, correct outcome, and padding a doc to justify having run is a defect. When torn, write less and link to the authoritative detail (the code, the spec, or another doc).

## Fan-out recipe (shared)

This command runs at **depth 0** and fans work out to subagents.

1. **Start the work; don't ask permission for it.** Never ask whether to research, scan or fan out: spawn the workers. Subagents cannot ask the user, so bake into each prompt everything the worker needs from what the user said and what is on disk. Never ask what a worker or the code will answer.
2. **One output path per unit.** Durable artifacts keep their real names; intermediate outputs go in `.sdd-work/` at the project root, named `<doc>.md`.
3. **Resume scan.** Skip any unit whose output file already exists and ends with `status: ok`; spawn only missing/not-ok units.
4. **One worker per unit**, in parallel, via the `Agent` tool with `subagent_type: "sdd:sdd-worker"`. Pass the exact output path and the baked-in inputs. Never one worker looping over the batch.
5. **Collect structured returns:** `ok` → done; `failed` → retry the same unit (≤2 attempts, include the prior error); `blocked` → supply the listed `needs` from the source, the code or another unit's output if they can; if they can't, record the doc as failed and report why. Otherwise re-spawn a fresh worker with the original brief + answers.
6. **Synthesis is a separate step** — read the output *files* (pass paths, never dump contents into the prompt) and apply edits to the real docs.
7. **Clean up on success.** Once all edits are applied, delete this command's own scratch files **by name** — never the `.sdd-work/` directory itself, which is shared with every other SDD command. Step 4 has the exact invocation.

## Step 0: Pre-step rebase

Read `<sdd>/commands/protected/pre_step_rebase.md` and follow its steps (skip this in hook mode).

## Step 1: Decide whether any doc changes — and which

In hook mode `<spec-dir>` is the input; otherwise resolve it the way `pre_step_rebase.md`'s "Inputs from the caller" line says. Read its `1. spec.md` and `2. plan.md` to understand what the feature added or changed.

**Relevance gate: apply before naming any doc.** A doc is affected only if the feature changed something the table above gives it: a requirement, setting, control, event or stated limitation that has moved. New learner or educator behaviour, internal refactors, test-only work, error-reporting plumbing, developer ergonomics and pure upgrade mechanics fail the gate even when they are the entire point of the feature. Content that fails the gate usually has a proper home — route it per the *wrong artifact* prong above rather than mirroring it here.

Output a list of `(doc_file, change_summary)` pairs, one per doc that passes the gate, with a one-sentence description of what a reader of that doc can now do differently. **The list may be empty**; for most features that is the expected result. If it is empty, state in one sentence why none of the six docs is affected and where the content belongs instead, then skip to Step 4.

## Step 2: Draft updates (fan-out)

Apply the fan-out recipe: one `sdd:sdd-worker` **per affected doc**, each writing its draft to `.sdd-work/<doc>.md` (e.g. `.sdd-work/deployment.md`). Resume = skip units whose scratch file already ends `status: ok`.

For each worker, bake in:

- The path to the scratch file it must write (`.sdd-work/<doc>.md`).
- The path to the real doc it is drafting an update for (`docs/product/<doc>.md`).
- The change summary from Step 1 — what a reader of this doc can now do differently.
- The paths to the spec and plan files (pass as paths; the worker reads them directly).
- Instruction to write **only the new or replaced prose**, marked with where it goes (which existing section it joins, or the heading it replaces) — never a full rewrite. Unaffected sections are noted as unchanged, not restated.
- Instruction to end the scratch file with `status: ok` on success, `status: failed` + `reason:` on failure, `status: blocked` + `needs:` if inputs are missing. **A draft whose entire body is `No change needed — <one-line reason>` is a success and ends `status: ok`.**

Accuracy rules that every worker must follow (bake these into each prompt):

- Facts only. Base every statement on the spec, the plan, and code that exists. Do not guess, infer optimistically, or be creative.
- State absence plainly. Where a capability is absent, manual, or half-built, say so.
- No duplication. The canonical statement of a fact lives in exactly one doc body; other docs link to it.
- Right altitude. These docs are for operators, integrators and security reviewers — not API reference, not release notes. Aim for a few sentences. Do NOT gauge altitude by copying the surrounding sections — some existing docs are over-detailed; write to the audience instead. Match the neighbours' *shape* (paragraph length, bullets, bolded lead-ins) but not their depth.
- Altitude litmus test — a sentence fails if **any** prong catches it. (1) *Symbols*: it names a view/URL route, model, method, field, ORM type, or internal status constant. The only code symbols allowed are the **name of a setting** an operator sets, or an author-facing content option. A settings *value* is not the name of a setting, so system-check and error IDs (`app_label.E001`), dotted import paths, permission codenames and internal event names must go; a management command is nameable only when running it *is* the capability, never as a way of saying when internal machinery fires. (2) *Mechanics*: no narration of how something is configured or behaves internally — tuning parameters, fallback behaviour beyond a single clause, explicit-choice edge cases. State the capability and its default, then stop. (3) *Wrong artifact*: nothing that tells the reader to change a setting entry, run a command or re-apply an override, and nothing that only makes sense to someone upgrading — that belongs to `/update_upgrade_notes`, and mirroring it here is a defect, not thoroughness. (4) *Feature behaviour*: nothing about what a learner or educator sees or does, or how a page is laid out; that is the user manual's.
- Structure. Prefer a sentence or two inside an existing section, plus a Summary bullet if the doc has a Summary list. Propose a new `## ` section only for a capability a reader would look for by name in the contents.
- Last gate. For every sentence, name the reader who acts differently for having read it; if you cannot, cut it. If that empties your draft, write `No change needed — <one-line reason>` and `status: ok`. That is a correct and expected outcome — never manufacture an edit to fill the slot.
- Before drafting, read the "Purpose and audience" section of `claude_plugins/fls-dev/commands/update_product_docs.md` for two worked before/after examples.
- Plain Markdown only — no cotton components, no custom widgets.

## Step 3: Synthesise — apply edits to the real docs

Read each `.sdd-work/<doc>.md` **by path**. A draft whose body is `No change needed` is a completed unit — record it and move on; do not open the real doc, and do not re-derive an edit for it. If Step 1's list was empty, or every draft came back `No change needed`, this step applies no edits at all; note that and go to Step 4. For each draft that does carry content, apply it to the real `docs/product/<doc>.md`:

- Use `Edit` for targeted section updates.
- Update the `_Last updated: YYYY-MM-DD_` line to today's date **only on docs you actually edited**.
- Preserve all unchanged sections exactly. Removing or trimming existing over-detailed prose in a section you touched is in scope; incidental rewrites elsewhere are not.

## Step 4: Clean up

Once all doc edits are applied, delete this command's scratch files, listing the **explicit, known paths** (one `.sdd-work/<doc>.md` per worker spawned in the Step 2 fan-out) and letting the wrapper drop the directory once it is empty:

```bash
<sdd>/scripts/delete_sdd_work_files.sh --prune-empty .sdd-work/<doc>.md …
```

`--prune-empty` uses `rmdir`, which only removes an **empty** directory, so a concurrent SDD command's scratch files survive and the prune is skipped with a notice. Never wipe `.sdd-work/` wholesale: other SDD commands share it, and the `security-guard` PreToolUse hook blocks a recursive force-delete.

## Step 5: Commit and push

Delegate to `sdd:sdd-mechanic`: read `<sdd>/resources/commit_and_push.md` and follow its
steps with `<summary>`: `update the product docs`. Tell it to stage the edited files under
`docs/product/`.

If Step 1 concluded no doc changes were needed, there is nothing to stage.
