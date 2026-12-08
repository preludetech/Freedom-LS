# Research: how reference help centres handle shared navigation, orientation and roles

Spec: `improve-user-docs-plugin`. Date: 2026-12-08.

Items marked "verified" were quoted from a fetched page. Items marked "not verified" come from general knowledge, because the fetch failed (Canvas returned 410, GitHub's contributing docs 404, Atlassian's permissions URL 404 on the first try).

## 1. GitLab docs (strongest match)

Source: https://docs.gitlab.com/user/permissions/ and https://docs.gitlab.com/user/project/issues/managing_issues/

- **Role requirement (verified).** Each task page opens with a **Prerequisites** block. It states the role: "You must have the Planner, Reporter, Developer, Maintainer, or Owner role for the project." The role sits above the steps, so the reader learns whether they can do the task before they start.
- **One page for all roles (verified).** The Permissions page opens with "Roles define a user's permissions in a group or project." and "Users with administrator access have all permissions and can perform any action." Its role table has two columns, Role and Description, and states its order: "Roles are ordered from the fewest permissions to the most." The same page holds the feature-by-role matrix.
- **Navigation (verified).** Steps use the pattern location, then action, then bold label. Example: "In the top bar, select Search or go to and find your project." and "In the left sidebar, select Plan > Work items". The first step of every page re-states the path, using a short `>` chain. The docs do not link a shared "go to your project" page. The path is short enough to repeat.
- **Metadata line (verified).** Pages open with "Tier: ..." and "Offering: ...", which tell the reader at once whether the page applies to them.

## 2. GitHub Docs

Source: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners

- **Opening line (verified).** A one-sentence statement of what the thing is: "You can use a CODEOWNERS file to define individuals or teams that are responsible for code in a repository."
- **Permissions (verified).** Stated inline as a fact, not in a table: "The people you choose as code owners must have write permissions for the repository." Procedure pages often open with a "Who can use this feature?" box. This is not verified here.
- **Shared navigation (not verified).** GitHub's docs are built from "reusables", single-source text snippets included by name in many articles. One example is the repository-settings navigation, which is one snippet shared by hundreds of pages. The authoring page on reusables returned 404 (https://docs.github.com/en/contributing/writing-for-github-docs/using-reusables), so I could not quote it. The idea is a DRY include. It is not a link to a separate page, so the reader still sees every step in place.

## 3. Google Workspace Admin help

Source: https://knowledge.workspace.google.com/admin/users/assign-specific-admin-roles (formerly https://support.google.com/a/answer/9807615)

- **Role requirement (verified).** One line at the top of a task: "You must be signed in as a super administrator for this task." Another task says "Requires having the appropriate User management privilege."
- **Navigation (verified).** One compact breadcrumb per task: Menu, then Account, then Admin roles. The path is repeated on each page as a single line. There is no linked "open the Admin console" page.
- A separate page lists the admin roles and privileges. Task pages link to it for the full set.

## 4. Atlassian (Confluence Cloud)

Source: https://support.atlassian.com/confluence-cloud/docs/what-are-confluence-cloud-permissions-and-restrictions/

- **Structure (verified).** This overview has no tables. It splits permissions into three levels (global permissions, space permissions, content restrictions) and says who manages each: "Set by Confluence administrators", "managed by space admins". It then explains how the levels interact, for example that a view restriction blocks a user even if they have space-level view permission.
- Other Atlassian pages (not verified) do use permission matrices, such as the Jira permissions list. The lesson that holds here is to state who sets each level, and what overrides what.

## 5. Moodle Docs

Source: https://docs.moodle.org/en/Capabilities

- **Roles (verified).** The page defines the term: "A role is a collection of permissions defined for the whole system that you can assign to specific users in specific contexts." It splits the detail into subpages: Permissions (the capability list) and Override permissions.
- **Per-feature permissions (not verified).** Each Moodle feature page usually ends with a line naming the capability and the default roles that hold it. The full list lives once, on the central Capabilities page.
- This is the closest model for a "one page covering all organisation roles" that feature pages link to.

## 6. Canvas LMS guides

Source: https://community.instructure.com/t5/Instructor-Guide/How-do-I-add-an-assignment/ta-p/677 (fetch failed with 410, so not verified).

- From general knowledge, each Canvas guide opens with a one-line question title, "How do I ...?", and then a numbered list. The first step is "Open Assignments. In Course Navigation, click the Assignments link." Every guide repeats the "Open <tool>" step. Canvas does not extract it.
- Role notes appear in a short "Notes" box, and permissions are stated on a separate "What are the permissions for each role?" matrix. Treat this as unconfirmed.

## 7. Microsoft Learn

Not fetched. From general knowledge, Learn articles use a "Prerequisites" section and a "Required permissions" statement, such as "You must be a Global Administrator". Navigation is repeated inline as a breadcrumb path ("Select **Settings** > **Org settings**").

## Patterns across the sources

| Concern | Dominant pattern |
| --- | --- |
| Shared navigation | Two approaches. Most sites repeat a one-line breadcrumb in step 1 (GitLab, Google, Microsoft, Canvas). GitHub removes repetition at the source with reusable snippets that render inline. None of them replaces the step with a "go read another page" link. |
| Orientation | One opening sentence says what the thing is or what the page does (GitHub, Moodle). Nothing quoted describes what each screen looks like. FLS would go further than these sources here. |
| Role requirement | Stated at the top as a line or a Prerequisites block, naming the lowest role or permission (GitLab, Google, GitHub). |
| Role table | Lives once on a central permissions page (GitLab, Moodle, Atlassian). Task pages state only the minimum role and link to the central page. GitLab orders roles from fewest permissions to most. |
| Admin override | One sentence on the central page: administrators have everything (GitLab). |

## What the FLS manual should copy

1. **One concept page for all organisation roles**, in `reference/`, modelled on GitLab's Permissions page. It gives a short definition of a role, a table ordered from fewest permissions to most, and a feature-by-role matrix. It also names who can change roles. This meets the idea's request for one page covering all organisation permissions.
2. **A role line in "Who this is for"**, copying GitLab's Prerequisites and Google's one-liner. It names the minimum role and links the roles page. This fits the existing page standard.
3. **A role table near the top of each staff-facing page**, which is the idea's own ask. None of the references do this on task pages: they keep the matrix central. Keep the table short, one row per role with Yes or No, and generate it from the same source as the central matrix so the two cannot drift. This is an FLS choice, not a copy.
4. **Shared flows as pages, linked from "Before you start"**, such as `navigate-to-educator-interface`. Page standard step 6 already requires the first step to open the screen from navigation. Change it to one step that links the shared page, for example "Open the educator interface (see [Navigate to the educator interface](...))". The references show that a compact breadcrumb is acceptable where the path is short. A linked page suits FLS because the sign-in and interface-switch route is several steps long. Keep a one-line breadcrumb in the linking step so the reader need not follow the link.
5. **An orientation sentence at the top of each screen's steps and each major section**, in the form "This page shows ..." and "Here you can ...". Copy the GitHub and Moodle habit of a one-sentence "what this is" opening. Extend it to every screen, since the idea asks for this and the references do not.
6. **"View course content" as its own page**, with a note that a missing permission shows a **[needs permission]** button. This follows the Moodle and GitLab practice of explaining a permission's visible effect once.
7. **Do not copy** prose-only permission explanations spread across feature pages (Atlassian's overview does this). The idea asks for permissions to be collected in one place.

## References

- https://docs.gitlab.com/user/permissions/
- https://docs.gitlab.com/user/project/issues/managing_issues/
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- https://knowledge.workspace.google.com/admin/users/assign-specific-admin-roles
- https://support.atlassian.com/confluence-cloud/docs/what-are-confluence-cloud-permissions-and-restrictions/
- https://docs.moodle.org/en/Capabilities
- https://community.instructure.com/t5/Instructor-Guide/How-do-I-add-an-assignment/ta-p/677 (unfetched)
- https://docs.github.com/en/contributing/writing-for-github-docs/using-reusables (unfetched)

status: ok
