# QA report: content repo ownership

Result: every test in `3. frontend_qa.md` passed. No bugs were found, and there were no design tests.

## Methodology

I drove the Django admin in a browser against a dev server on port 8682. I ran the `content_save` command between browser steps, as the plan asks. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. The screenshots folder also holds browser-tool `.yml` snapshots and `.log` console files. They are not linked.

The desktop pass (1920x1080) covered Tests 1 to 6. A mobile pass (375x812) covered Tests 1 and 5. A light tablet pass (768x1024) covered the change page and the change list.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `content_engine` admin, models, migration, `retirable.py`, `content_save` and the factories
- the `danger_content_delete` dev command and its test
- the admin registry invariant test
- the spec `.md` files (Rule 4 fired on these)

Nothing was skipped. The only UI is the Django admin, so the mobile and tablet passes were light, covering only the admin pages.

## Smoke gate

Passed. Pages loaded: `http://127.0.0.1:8682/` and `http://127.0.0.1:8682/admin/freedom_ls_content_engine/contentrepo/`.

## Design check

No design states tested.

## Layout probe

Every row was clean, with no flags.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /admin/ | ![](screenshots/page-2026-12-20T07-13-23-980Z.png) | clean |
| 1.2 | desktop | /admin/freedom_ls_content_engine/contentrepo/add/ | ![](screenshots/page-2026-12-20T07-13-36-742Z.png) | clean |
| 1.4 | desktop | /admin/freedom_ls_content_engine/contentrepo/ | ![](screenshots/page-2026-12-20T07-13-51-837Z.png) | clean |
| 2.3 | desktop | /admin/freedom_ls_content_engine/contentrepo/add/ | ![](screenshots/page-2026-12-20T07-14-45-434Z.png) | clean |
| 3.1 | desktop | /admin/freedom_ls_content_engine/contentrepo/<id>/change/ | ![](screenshots/page-2026-12-20T07-15-04-795Z.png) | clean |
| 3.2 | desktop | /admin/freedom_ls_content_engine/contentrepo/<id>/history/ | ![](screenshots/page-2026-12-20T07-15-14-755Z.png) | clean |
| 3.6 | desktop | /admin/freedom_ls_content_engine/contentrepo/<id>/change/ | ![](screenshots/page-2026-12-20T07-15-52-030Z.png) | clean |
| 5.1 | desktop | /admin/freedom_ls_content_engine/contentrepo/<id>/delete/ | ![](screenshots/page-2026-12-20T07-16-48-158Z.png) | clean |
| 5.2 | desktop | /admin/freedom_ls_content_engine/contentrepo/ (bulk delete) | ![](screenshots/page-2026-12-20T07-17-07-890Z.png) | clean |
| 5.4 | desktop | /admin/freedom_ls_content_engine/contentrepo/<id>/delete/ | ![](screenshots/page-2026-12-20T07-17-24-966Z.png) | clean |
| 5.7 | desktop | /admin/freedom_ls_content_engine/contentrepo/ | ![](screenshots/page-2026-12-20T07-18-28-514Z.png) | clean |
| 6.2 | desktop | /courses/workplace-safety-essentials-2/1/ | ![](screenshots/page-2026-12-20T07-18-59-644Z.png) | clean |
| 1.2 | mobile | /admin/freedom_ls_content_engine/contentrepo/add/ | ![](screenshots/page-2026-12-20T07-19-24-788Z.png) | clean |
| 1.5 | mobile | /admin/freedom_ls_content_engine/contentrepo/ | ![](screenshots/page-2026-12-20T07-19-35-325Z.png) | clean |
| 5.1 | mobile | /admin/freedom_ls_content_engine/contentrepo/<id>/delete/ | ![](screenshots/page-2026-12-20T07-19-52-981Z.png) | clean |
| 3.1 | tablet | /admin/freedom_ls_content_engine/contentrepo/<id>/change/ | ![](screenshots/page-2026-12-20T07-20-11-617Z.png) | clean |
| 1.3 | tablet | /admin/freedom_ls_content_engine/contentrepo/ | ![](screenshots/page-2026-12-20T07-20-17-639Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Empty dev DB: ran `create_demo_data --yes` and `content_save demo_content DemoDev`. Created a view-only staff user `viewer.staff@yourbrand.test` (only `view_contentrepo`). Created committed temp git repos in `/tmp/fls-content-repos-21TfNN`: `repo-a` (`a1.md`, `a2.md`) and `repo-b` (`b1.md`). | `sdd:qa-data-helper` | none |
| Retired Topic B2 (`653eb01c-6da2-4f32-97cf-35b609e4d789`) on DemoDev by setting `retired_at`, as Test 5.6 asks | `sdd:qa-data-helper` | none |
| Enrolled `demodev@email.com` in Workplace Safety Essentials (free) to open a topic in Test 6.2 | browser (test step) | none |
| Clean-up: deleted the view-only staff user (pk 73) and the temp dir. `content_save demo_content DemoDev` retired the QA topics. Left-over Repo A and Repo B were deleted in the admin. 0 ContentRepo rows remain. | `sdd:qa-data-helper` | none |

## Bug status

There are no bugs.

## General notes

What passed, by test:

- **Test 1** (register a repo): the Content engine group lists only Content repos. The add form defaults the branch to `main`, masks the token and has no Site field. The change list shows "Set" and "Not set" correctly. The empty content path shows Django's `-` marker.
- **Test 2** (refused input): every case gave an error on the named field, and nothing was saved. For `git@example.com:org/x.git` and `https://[`, the browser blocks the submit first. With browser validation bypassed, the server returns "Enter a valid URL." and there is no server error page.
- **Test 3** (token hidden): neither `qa-token-aaa` nor `qa-token-bbb` appeared in the source of any page. That covers the edit page, the change list, History and the audit log entries. The view-only user sees read-only fields and no Save or Delete button. A direct load of the delete URL gives a 403.
- **Test 4** (two repos do not disturb each other): all steps passed. Saving a file owned by Repo A under Repo B is refused, and the refusal names the topic, its uuid and Repo A.
- **Test 5** (deleting a repo): all steps passed. A repo with live topics cannot be deleted, singly or in bulk. A repo that owns only retired topics can be deleted. A retired topic moves to the repo that saves it.
- **Test 6** (content without a repo): the whole-site `content_save` retired 3 topics with no error. The course list still shows 23 courses, and the demo topic renders.

Observations with no action attached:

- **The "Currently:" line on an invalid add-page submit (Test 2.3).** After a rejected submit, the admin's URL widget prints a "Currently: <link>" line under the Clone URL field. The line contains the invalid URL as typed, credentials included. This is the stock admin URL widget, not the error text. It shows on the add page, where nothing is stored, so the spec's rule about storage holds. The error text itself does not repeat the URL.
- **Stock wording on the cannot-delete page (Test 5.1).** The page uses Django's stock phrase "would require deleting the following protected related objects", then lists lines such as "Repo A repo: 2 live topics". The spec chose this wording in its `get_deleted_objects` section.
- **Mobile change list (1.5).** The table scrolls sideways inside its own box (a 621px table in a 341px wrapper). The page itself does not overflow.

Difficulties and gaps:

- **No front-end check.** It was skipped because `handoff.md` has no `qa-base` line. This is the first QA run on this spec.
- **First 1.1 screenshot.** An earlier shot (`page-2026-12-20T07-13-17-011Z.png`) caught the debug toolbar open before prep. It was retaken and is not linked.
- **Dev server restart.** The server's background task hit the 10-minute tool limit during Test 5. It was restarted on the same port, and the badge was re-checked.
- **Mobile Test 5.** I re-created Repo A and Repo B for this pass. Saving `repo-b` as Repo B was refused, because B2 now belongs to Repo A. That refusal is correct. The mobile bulk-delete refusal page (5.2) has a screenshot, `page-2026-12-20T07-20-00-514Z.png`, but no layout record: ![](screenshots/page-2026-12-20T07-20-00-514Z.png)
- **Other test shots.** The Test 3.2 and 5.1 screenshots appear in the Layout probe table above. The remaining images are the ones in that table.

status: ok · reason: report rendered, 0 bugs documented
