# Frontend QA report: content repo ownership (second run)

This is the second QA run. It follows the pull-request review, which changed no code. Every test in `3. frontend_qa.md` passed. No bugs were found.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. The run followed the test plan in `3. frontend_qa.md`: desktop (1920x1080) for Tests 1 to 6, then Tests 1 and 5 again at mobile (375x812), plus two tablet (768) checks. Several tests ran `content_save` between browser steps, as the plan describes. Tests with no screenshot were checked on page text, page source or command output.

## Diff scoping

Class: FULL. The changed files include Python, the migration `0023_contentrepo_contentownership_and_more.py`, the admin, models, the `content_save` command, docs and spec files. Rule 4 applies: markdown docs and spec files are not `.py`, so the class is FULL. Nothing was skipped.

## Smoke gate

Pass. Pages loaded: `/` (branch badge `update_content_from_repos-1-repo-ownership` shown) and `/admin/`.

The frontend check was skipped. `git diff --name-only qa-base 3e874c65..origin/main` lists no path, and the branch already contains `origin/main`, so no rebase was needed.

## Design check

No design states tested.

## Layout probe

Every probe came back clean.

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/admin/` | ![](screenshots/page-2026-12-20T11-45-02-524Z.png) | clean |
| 1.2 | desktop | `/admin/freedom_ls_content_engine/contentrepo/add/` | ![](screenshots/page-2026-12-20T11-46-05-280Z.png) | clean |
| 1.4 | desktop | `/admin/freedom_ls_content_engine/contentrepo/` | ![](screenshots/page-2026-12-20T11-46-46-707Z.png) | clean |
| 2.3 | desktop | `/admin/freedom_ls_content_engine/contentrepo/add/` | ![](screenshots/page-2026-12-20T11-47-24-317Z.png) | clean |
| 3.1 | desktop | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/change/` | ![](screenshots/page-2026-12-20T11-47-45-427Z.png) | clean |
| 3.2 | desktop | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/history/` | ![](screenshots/page-2026-12-20T11-48-05-224Z.png) | clean |
| 3.6 | desktop | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/change/` (view-only user) | ![](screenshots/page-2026-12-20T11-48-16-792Z.png) | clean |
| 4.4 | desktop | `/courses/` | ![](screenshots/page-2026-12-20T11-48-55-559Z.png) | clean |
| 5.1 | desktop | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/delete/` | ![](screenshots/page-2026-12-20T11-49-09-804Z.png) | clean |
| 5.3 | desktop | `/admin/freedom_ls_content_engine/contentrepo/` (bulk delete refusal) | ![](screenshots/page-2026-12-20T11-49-24-940Z.png) | clean |
| 5.4 | desktop | `/admin/freedom_ls_content_engine/contentrepo/<repo-c>/delete/` | ![](screenshots/page-2026-12-20T11-49-33-018Z.png) | clean |
| 5.7 | desktop | `/admin/freedom_ls_content_engine/contentrepo/` | ![](screenshots/page-2026-12-20T11-50-21-883Z.png) | clean |
| 6.2 | desktop | `/courses/workplace-safety-essentials-2/1/` | ![](screenshots/page-2026-12-20T11-50-47-275Z.png) | clean |
| 1.5 | mobile | `/admin/freedom_ls_content_engine/contentrepo/add/` | ![](screenshots/page-2026-12-20T11-51-07-072Z.png) | clean |
| 1.5-list | mobile | `/admin/freedom_ls_content_engine/contentrepo/` | ![](screenshots/page-2026-12-20T11-51-16-398Z.png) | clean |
| 5.1 | mobile | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/delete/` | ![](screenshots/page-2026-12-20T11-51-30-813Z.png) | clean |
| 5.2 | mobile | `/admin/freedom_ls_content_engine/contentrepo/` (bulk refusal) | ![](screenshots/page-2026-12-20T11-51-40-329Z.png) | clean |
| 5.4 | mobile | `/admin/freedom_ls_content_engine/contentrepo/<repo-b>/delete/` | ![](screenshots/page-2026-12-20T11-51-48-348Z.png) | clean |
| 1.3 | tablet | `/admin/freedom_ls_content_engine/contentrepo/` | ![](screenshots/page-2026-12-20T11-51-59-436Z.png) | clean |
| 3.1 | tablet | `/admin/freedom_ls_content_engine/contentrepo/<repo-a>/change/` | ![](screenshots/page-2026-12-20T11-52-05-859Z.png) | clean |

## Test results

All tests passed.

### Test 1: register a content repo

- 1.1 pass: the Content engine group holds only Content repos.
- 1.2 pass: default branch is `main`, the token input is `type=password` and masked, and there is no Site field.
- 1.3 pass: the Repo A row shows name, clone URL, `main`, `-` for the empty content path, and Set.
- 1.4 pass: Repo B saved with Not set.
- 1.5 pass (mobile): at 375x812 every field and the three stacked save buttons sit inside the viewport, and document `scrollWidth` is 375.
- 1.5-list pass (mobile): the change list is readable. The stock admin table scrolls sideways inside its own container, and the page `scrollWidth` stays 375.
- 1.3 pass (tablet): all five columns are visible at 768 with no overflow.

### Test 2: refused input

- 2.1 pass: a duplicate name gives "Another content repo already has this name." on Name.
- 2.2 pass: an `http://` URL gives "Use a clone URL that starts with https://." on Clone URL.
- 2.3 pass: `user:password@` and `user@` URLs give "Remove the user name and password from the URL. Put the token in the Token field." A `?token=` URL gives "Remove everything from the ? or # onwards...". The messages never repeat the URL.
- 2.4 pass: `git@` and `https://[`, submitted with browser validation off, give "Enter a valid URL." on Clone URL, HTTP 200, no server error. With validation on, the `type=url` input blocks them in the browser.
- 2.5 pass: `/content` and `../content` give "Use a path inside the repo, with no leading / and no .. in it." on Content path.
- 2.6 pass: a blank name gives "This field is required." on Name. The change list still holds only Repo A and Repo B.

### Test 3: the token stays hidden

- 3.1 pass (desktop and tablet): the Token input is empty, the help reads "A token is set. Leave blank to keep it.", and the page source has no `qa-token-aaa`.
- 3.2 pass: changing the branch to `develop` with Token blank leaves it Set. History reads "Changed Default branch."
- 3.3 pass: a blank name with `qa-token-bbb` gives "This field is required." on Name. The token input re-renders empty and `qa-token-bbb` is not in the source.
- 3.4 pass: saved with `qa-token-bbb`, the token shows Set. Neither token appears in the source of the change page, the change list or History. History says "Changed Token." with no value.
- 3.5 pass: Repo B's token help reads "No token is set."
- 3.6 pass: the view-only staff user sees a page titled "View content repo" with read-only fields. Token shows Set, no token is in the source, and there is only a Close button, with no Save or Delete.
- 3.7 pass: the view-only user gets a 403 page on the `delete/` URL. The run then logged back in as admin.

### Test 4: two repos do not disturb each other

- 4.1 pass: `/courses/` holds 23 courses.
- 4.2 pass: `repo-a` as Repo A, then `repo-b` as Repo B, each print "Retired: 0. Un-retired: 0."
- 4.3 pass: `repo-a` as Repo A again prints "Retired: 0."
- 4.4 pass: the course list is unchanged, the same 23 courses.
- 4.5 pass: `--content-repo Nope` raises a CommandError, "Site 'DemoDev' has no content repo named 'Nope'", lists Repo A and Repo B, and exits 1.
- 4.6 pass: `a1.md` copied into `repo-b` and saved as Repo B is refused. The error names "Repo A topic 1", its uuid and "owned by Repo A". The file was removed from `repo-b` and the removal committed.

### Test 5: deleting a content repo

- 5.1 pass (desktop and mobile): Delete on Repo A shows "Cannot delete content repo" with "Repo A repo: 2 live topics" (3 live topics in the mobile re-run), and no confirm button. The wording is stock Django, as the spec chose.
- 5.2 pass (desktop and mobile): bulk delete of A and B is refused. The desktop page lists "Repo A repo: 2 live topics" and "Repo B repo: 1 live topic", and both repos stay listed. In the mobile re-run Repo B owned nothing, so only Repo A's 3 live topics are named.
- 5.3 pass: Repo C was added. Bulk delete of A and C was refused, naming Repo A's 2 live topics, and A and C both stayed listed.
- 5.4 pass (desktop and mobile): Repo C (desktop) and Repo B (mobile, owning nothing) each got a normal "Are you sure" confirmation and were deleted. On mobile both buttons are full width inside 375.
- 5.5 pass: `b1.md` replaced by `b2.md` and saved as Repo B prints "Retired: 1 (Topic 1)." Repo B's delete is still refused, with "1 live topic".
- 5.6 pass: with the `b2` topic retired through the data helper, copying it into `repo-a` and saving as Repo A succeeded with "Un-retired: 1 (Topic 1)."
- 5.7 pass: deleting Repo B showed a confirmation listing the repo and 1 content ownership (the retired b1 topic), then "The content repo "Repo B" was deleted successfully." Only Repo A was left.

### Test 6: content without a content repo still loads

- 6.1 pass: `content_save demo_content DemoDev` with no `--content-repo` printed "Retired: 3 (Topic 3)." (Repo A's a1, a2 and b2) and finished with success.
- 6.2 pass: the course list still holds 23 courses, and the Workplace Safety Essentials topic "Safety on site" renders its text.
- 6.3 pass: Repo A's delete gave a normal confirmation listing 3 content ownerships, then deleted it. Zero content repos remained.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Created view-only staff user `priya.naidoo@yourbrand.test` (pk 75, password `testpass123`) on DemoDev with only `view_contentrepo`, plus a verified EmailAddress | `sdd:qa-data-helper` | none |
| Retired Topic `db022df9` (Repo B topic 2) on DemoDev by setting `retired_at`, for Test 5.6 | `sdd:qa-data-helper` | none |
| Cleanup: deleted the QA staff user `priya.naidoo@yourbrand.test` (pk 75), its EmailAddress and permission link | `sdd:qa-data-helper` | none |
| The test plan's `content_save` runs left topics "Repo A topic 1", "Repo A topic 2", "Repo B topic 1" and "Repo B topic 2" as retired, unowned rows on DemoDev. Every content repo was deleted and the temp git repos in `/tmp` were removed | `content_save` (test plan step) | none |

## Bug status

No bugs. There are no `bug` records, so this table has no rows.

| Bug | Status |
|---|---|
| none | n/a |

## General notes

- Observation, not a bug (same as the first QA report, which the user has already reviewed): the stock admin URL widget prints "Currently: <typed URL>" above the error. The just-typed credentials therefore show on the refused form. Nothing is stored.
- Test 2.4 needed browser validation turned off to reach the server-side check, because the `type=url` input blocks `git@` and `https://[` first. Both paths are covered.
- The mobile Test 5 re-run saw different counts from the desktop run (3 live topics on Repo A, none on Repo B), because the demo-content save in Test 6 had changed what each repo owned. The behaviour matched the spec each time.
- The DemoDev site keeps four retired, unowned topic rows from the test plan (see Data changes).
- Not tested: nothing in the plan was skipped.

status: ok · reason: report rendered, 0 bugs documented
