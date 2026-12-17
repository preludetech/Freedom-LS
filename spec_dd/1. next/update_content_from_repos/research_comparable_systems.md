# Research: how comparable systems pull content from git

> Sections 3 and 4 (triggering from CI, staging-to-prod promotion) are out of scope: the owner ruled
> out CI/CD and promotion. A save names any branch; the API is only a trigger.

Caveat: written from knowledge of each product's public docs, with no live fetches in this run. URLs point at the doc pages to confirm against before the cut hardens. Claims marked (verify) are the least certain.

## 1. Comparable systems

| System | Repo auth | Push or pull | Status and log | Failure behaviour |
|---|---|---|---|---|
| Open edX git import (`git_add_course`, sysadmin "Git Import", OLX) | Server's own git binary and SSH keys, or HTTPS URL with credentials. Nothing stored per repo. | Pull: an operator button or management command. An optional GitHub webhook to a `gitreload` endpoint re-pulls on push. | The sysadmin page shows the git import log text. | The log shows the error. It does not guarantee atomicity: a bad import can leave a partly updated course (verify). |
| Read the Docs | GitHub/GitLab/Bitbucket app (OAuth or GitHub App) for hosted repos. SSH deploy key for generic git. | Push: webhook per project, with an optional secret. Pull: manual "Build version" button, and an API v3 build trigger with a token. | Build list with a full log and a pass/fail per build. | A failed build leaves the previous successful build live. Strong precedent. |
| GitBook Git Sync | GitHub App or GitLab integration, scoped to chosen repos. | Two-way, event driven. Sync on push and on edit. | A sync status panel with errors. | A failed sync is reported and the published content is unchanged. Conflicts are surfaced. |
| Mintlify | GitHub App. | Push to the deploy branch auto-deploys. An API trigger exists for updates (verify). | Dashboard deployment list with status. | A failed build does not replace the live site. |
| Netlify and Vercel | GitHub App per repo. | Push webhook. Also deploy hooks: a secret URL that you POST to. | Deploy list with logs and a state per deploy. | Atomic deploys: a failed build never goes live. One-click rollback or "publish deploy". Netlify can "lock" publishing. |
| Decap CMS | Editor logs in with GitHub OAuth. Commits go through the git host API. | Not a pull system. The CMS writes to git and the site builder rebuilds. | None of its own. | Not applicable. |

Takeaways:
- Hosted tools use a GitHub App or OAuth. Self-hosted tools such as Open edX lean on the server's git credentials.
- The pattern worth copying is "build, validate, then swap". Read the Docs, Netlify and Vercel all keep the old content live on failure. Open edX's weaker behaviour is a known pain.
- Every system keeps a list of past runs, each with a status and a log.
- Webhook push is the default trigger. A manual button and an authenticated API are the fallbacks.

URLs:
- https://docs.openedx.org/en/latest/ (search "git import", "gitreload"), https://github.com/openedx/edx-platform (`lms/djangoapps/dashboard/git_import.py`)
- https://docs.readthedocs.com/platform/stable/webhooks.html
- https://docs.readthedocs.com/platform/stable/guides/importing-private-repositories.html
- https://docs.readthedocs.com/platform/stable/api/v3.html
- https://docs.gitbook.com/getting-started/git-sync
- https://www.mintlify.com/docs/settings/github
- https://docs.netlify.com/configure-builds/build-hooks/
- https://docs.netlify.com/site-deploys/overview/
- https://vercel.com/docs/deploy-hooks
- https://decapcms.org/docs/backends-overview/

## 2. Authenticating to private GitHub repos from a server

| Option | Setup effort | Expiry and rotation | Scope | Client |
|---|---|---|---|---|
| Deploy key (SSH) | Generate a keypair per repo and paste the public key into the repo settings. Read-only by default. | No expiry. Rotation is manual. | Exactly one repo. GitHub refuses to reuse a key across repos, so N repos means N keys. | Needs SSH. dulwich shells out to the `ssh` binary by default, or uses paramiko. A `git` binary is not required with dulwich. Private keys must be stored and written to a temp file. |
| Fine-grained PAT | Create it under a person's account. Choose the repos, with Contents: read-only. | Maximum lifetime is bounded (up to a year), and an org can require approval or cap lifetime. It silently breaks on expiry. It is tied to a person, so it dies when they leave. | One token can cover several repos. | HTTPS with basic auth (token as password). Pure Python, with no `git` or `ssh` binary. |
| GitHub App (installation token) | Highest: register the app, generate a private key, sign a JWT, then exchange it for an installation token. | Tokens last about 1 hour and are minted on demand. No personal ownership. | Per installation and per repo. | HTTPS with `x-access-token:<token>`. Pure Python. |

Fit for a small team running several deployments:
- Deploy keys are the lowest-privilege choice but scale badly: one key per repo per deployment, plus an `ssh` dependency and key files on disk.
- A fine-grained PAT is quick to set up, works over HTTPS and fits any HTTPS git host. Its weaknesses are expiry and personal ownership.
- A GitHub App is the best long-term answer but is GitHub-only and costs the most to build.

**Recommendation:** model the credential as a username plus secret over HTTPS. A fine-grained, read-only PAT or machine-user token covers GitHub today. The same shape covers GitLab and Bitbucket deploy tokens and app passwords, so the choice is not locked to GitHub. Store the secret encrypted, and never show it again after it is saved. Record an optional "expires on" so the UI can warn before it breaks. Leave SSH deploy keys and GitHub App as later credential types. The client is dulwich over HTTPS, which needs no system binaries. dulwich supports HTTP(S) via urllib3 and SSH via a subprocess or paramiko vendor (verify the current version).

URLs:
- https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
- https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app
- https://www.dulwich.io/docs/ and https://www.dulwich.io/docs/api/dulwich.client.html

## 3. Triggering from CI

Two shapes:
- **GitHub webhook to the app.** GitHub signs the body with HMAC-SHA256 in `X-Hub-Signature-256`. The app verifies it with a constant-time compare against a per-repo secret. Delivery is automatic on push, and GitHub shows its own delivery log and redelivery. The weaknesses are that it fires for any push, it has no notion of "wait for CI to pass", and prod promotion cannot be gated (it is whatever the branch is).
- **GitHub Actions calling an authenticated endpoint** (bearer token, scoped per content repo). The workflow runs after tests or lint, and can pass the exact commit SHA. It can use GitHub Environments (staging, production) with required reviewers, which gives "deliberate" prod for free. The cost is a secret to manage in each repo and a workflow file to write.

Fit for "staging automatically, prod deliberately": an Actions workflow. A push to main runs checks and calls the staging endpoint. A second job is bound to a `production` Environment with required approval, and calls the prod endpoint with the same SHA. A webhook can still serve staging if the team wants zero CI setup. Netlify and Vercel deploy hooks are the same idea: a secret URL that a pipeline POSTs.

URLs:
- https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries
- https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment

## 4. Staging to prod promotion patterns

- **Branch per environment** (`staging`, `main` or `production`). Promotion is a merge or fast-forward. Read the Docs and Mintlify use this: one deploy branch per site. It is simple, and git history records each promotion. It is coarse, because prod gets whatever is on the branch.
- **Tags or releases.** Prod tracks a tag (`v1.4`). Read the Docs treats tags as versions. Promotion is "cut a tag".
- **Pin a commit SHA.** Netlify and Vercel promote an already-built deploy rather than rebuilding. Equivalent here: prod imports exactly the SHA that staging validated. This avoids the case where the branch moved between staging and prod.
- **Manual promotion.** An operator clicks "deploy" or "publish". Netlify's "publish deploy" and Vercel's "promote" work this way.

The system here should accept a ref (branch, tag or SHA) and resolve it to a SHA at import time. Each deployment's content repo then declares what to track, and CI decides what to send.

URLs:
- https://docs.netlify.com/site-deploys/manage-deploys/
- https://vercel.com/docs/deployments/promoting-a-deployment
- https://docs.readthedocs.com/platform/stable/versions.html

## 5. Idempotency and concurrency

Common practice across the systems above:
- One run per project at a time. Read the Docs and Netlify queue or cancel older builds for the same version. Applying the same rule per content repo is simple: a lock row or `select_for_update` on the repo record, or a unique "running" constraint.
- Importing the same SHA twice must be a harmless no-op, or a cheap re-save. Treat "already live at this SHA" as a successful result.
- Every run is a record: SHA, ref, who or what triggered it (button, API, webhook), start and finish times, status, log. The live state is the latest successful run, shown as "Live commit abc1234, saved 2 h ago".
- Do the fetch and validation before touching live content. On failure keep the old content and show the log. This is the Read the Docs and Netlify behaviour.
- Webhook and API calls should return fast (202 plus a run id) and do the work in a background task. Callers poll the run for its status.

## Implications for the cut

1. Core records: a site-scoped content repo (URL, ref, credential) and an import run (SHA, trigger, status, log, timestamps). "Live commit" is derived from the last successful run. Several repos per deployment, each pinned to its own site.
2. Credential: HTTPS username plus encrypted token, with an optional expiry date. Read-only fine-grained PAT is the documented path. Defer SSH deploy keys and GitHub App. Use dulwich, which needs no system `git`.
3. Triggers: a UI button and one authenticated API endpoint (per-repo bearer token) that accepts an optional ref or SHA and returns a run id. Leave a GitHub webhook receiver as a later add-on, since it is the lesser fit for staging-then-prod.
4. Promotion: do not build promotion machinery. Staging and prod are separate deployments, each with its own content repo record. CI promotes by calling prod with the SHA that staging passed, behind a GitHub Environments approval. The API accepting a SHA is the one feature that makes this work.
5. Safety: only one run per repo at a time, fetch into a temp location, validate, then save. A failed run leaves old content live and keeps its log. Re-importing the same SHA is a no-op.
6. Open questions for the cut: does `content_save` currently validate before writing, or can it leave partial state (this decides whether atomicity is a real work item)? How is the credential encrypted at rest? Does the import run in a background worker, and is one available?

status: ok
