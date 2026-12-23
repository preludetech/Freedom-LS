---
description: Update the agent docs in docs/product/ when a shipped feature changes what they say
allowed-tools: Read, Glob, Grep, Write, Edit, Bash, Skill, Agent
---

Update `docs/product/` for the feature just implemented, **if** it changed something one of the five docs below states or should state. Most features do not, and for those the correct output is no edit.

Inputs from the caller: `<spec-dir>`, `<todo-path>`, and `mode: hook`, passed as `Skill` args
when another command runs you as a hook. Without `mode: hook` you are standalone. In hook mode you
still commit your own work.

`<sdd>` is the `sdd directory` value under `## Plugins` in `.claude/fls-dev/config.md`. Write a script path as that value gives it, with no `./` prefix.

## Purpose and audience

These five docs are the only targets:

| Doc | A feature touches it when it changes |
|---|---|
| `configuration-and-extension.md` | a setting, a theming or branding hook, a replaceable backend or policy, the conformance suite |
| `deployment.md` | what a host must run, schedule, store or install |
| `security-and-data-handling.md` | a security control, who can reach protected data, the personal data stored, its retention or erasure |
| `multi-tenancy-and-isolation.md` | what is scoped to a site, or what an organisation decides |
| `webhooks.md` | an outbound event, its payload, signing or delivery |

**Never create another doc in `docs/product/`.** How a feature works for the person using it belongs in the user manual, which its own documentation hook updates; a feature that only changes that needs no edit here.

The readers are agents planning and writing code. They can open any file, so a doc earns its place with what the code does not show on its own.

The standard is `PROJECT-DOCS.md` in the `writing:writing-for-agents` skill. Test every sentence:

- A fact one file shows becomes a link by path and symbol. Settings and their defaults link to `freedom_ls/<app>/config.py`.
- A rule across apps, a reason, a gotcha, an invariant or an order of steps is written.
- A sentence an agent would not act on is cut.

Write in the present tense, about the code as it stands. A doc line matching the standard's lint pattern fails `tests/test_project_docs_lint.py`.

**Default to a sentence or two inside an existing section.** A new `## ` section has to earn its place with a topic an agent would search for.

Some text belongs somewhere else:

- *Wrong artifact.* Upgrade, migration and breaking-change content goes to `/update_upgrade_notes`. Course-authoring guidance goes to `/update_claude_plugin_fls_content`.
- *Feature behaviour.* What a learner or educator sees or does, and how a page is laid out, goes to the user manual.
- *Open work.* It goes in an idea file under the `Spec root` named in `.claude/sdd/config.md`.

A copied settings table, before and after:

> Before: a table of `EMAIL_MAX_ATTEMPTS`, `EMAIL_RETRY_DELAYS`, `EMAIL_OUTBOUND_RETENTION_DAYS` and the other mail settings, with each default.
>
> After: "Queued mail needs both the worker, which sends it, and housekeeping, which enqueues overdue messages again and deletes expired ones. Retry and retention settings: `MailSettings` in `freedom_ls/mail/config.py`."

One file narrated, before and after:

> Before: "In production, saving a webhook endpoint requires HTTPS, resolves the hostname and rejects private, loopback and link-local addresses."
>
> After: "The SSRF check (`WebhookEndpoint._validate_url_ssrf` in `freedom_ls/webhooks/models.py`) runs when an endpoint is validated, not at delivery, which resolves the host again. DNS rebinding is unguarded."

**The spec names topics, not depth.** A spec's documentation section lists what a doc should mention. The test above decides how much of it to write, and it wins: a spec bullet listing settings or fields becomes a link, or nothing.

**Last gate: would a reviewer cut it?** For each sentence you are about to add, say what an agent working on the code does differently for having read it. If it does nothing differently, cut it. If that empties the edit, write nothing: "no change needed" is a normal, correct outcome, and padding a doc to justify having run is a defect. When torn, write less and link to the code or another doc.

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

**Relevance gate: apply before naming any doc.** A doc is affected only if the feature changed something the table above gives it: a requirement, setting, control, event or stated limitation that has moved. New learner or educator behaviour, internal refactors, test-only work, error-reporting plumbing, developer ergonomics and pure upgrade mechanics fail the gate even when they are the entire point of the feature. Content that fails the gate usually has a proper home: route it there, as Purpose and audience lists, rather than mirroring it here.

Output a list of `(doc_file, change_summary)` pairs, one per doc that passes the gate, with a one-sentence description of what an agent reading that doc now has to do differently. **The list may be empty**; for most features that is the expected result. If it is empty, state in one sentence why none of the five docs is affected and where the content belongs instead, then skip to Step 4.

## Step 2: Draft updates (fan-out)

Apply the fan-out recipe: one `sdd:sdd-worker` **per affected doc**, each writing its draft to `.sdd-work/<doc>.md` (e.g. `.sdd-work/deployment.md`). Resume = skip units whose scratch file already ends `status: ok`.

For each worker, bake in:

- The path to the scratch file it must write (`.sdd-work/<doc>.md`).
- The path to the real doc it is drafting an update for (`docs/product/<doc>.md`).
- The change summary from Step 1: what an agent reading this doc now has to do differently.
- The paths to the spec and plan files (pass as paths; the worker reads them directly).
- Instruction to write **only the new or replaced prose**, marked with where it goes (which existing section it joins, or the heading it replaces) — never a full rewrite. Unaffected sections are noted as unchanged, not restated.
- Instruction to end the scratch file with `status: ok` on success, `status: failed` + `reason:` on failure, `status: blocked` + `needs:` if inputs are missing. **A draft whose entire body is `No change needed — <one-line reason>` is a success and ends `status: ok`.**

Accuracy rules that every worker must follow (bake these into each prompt):

- Facts only. Base every statement on the spec, the plan, and code that exists. Do not guess, infer optimistically, or be creative.
- State absence plainly. Where a capability is absent, manual, or half-built, say so in the present tense.
- No duplication. The canonical statement of a fact lives in exactly one doc body; other docs link to it.
- Last gate. For every sentence, say what an agent working on the code does differently for having read it; if nothing, cut it. If that empties your draft, write `No change needed — <one-line reason>` and `status: ok`. That is a correct and expected outcome. Never manufacture an edit to fill the slot.
- Before drafting, read the "Purpose and audience" section of `${CLAUDE_PLUGIN_ROOT}/commands/update_product_docs.md`. It holds the test each sentence must pass.
- Plain Markdown only — no cotton components, no custom widgets.

## Step 3: Synthesise — apply edits to the real docs

Read each `.sdd-work/<doc>.md` **by path**. A draft whose body is `No change needed` is a completed unit — record it and move on; do not open the real doc, and do not re-derive an edit for it. If Step 1's list was empty, or every draft came back `No change needed`, this step applies no edits at all; note that and go to Step 4. For each draft that does carry content, apply it to the real `docs/product/<doc>.md`:

- Use `Edit` for targeted section updates.
- Preserve all unchanged sections exactly. In a section you touched, removing or trimming prose that fails the test is in scope; incidental rewrites elsewhere are not.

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
