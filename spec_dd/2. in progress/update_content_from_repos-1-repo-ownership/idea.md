# Content repo ownership

Spec 1 of 3 in the Content repos effort. Read the "Content repos" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

Staff register a site's content repos in the Django admin. Every content row a save writes records
the content repo it came from, and a save for one repo retires only that repo's missing rows.
`content_save` gains an option naming the content repo a checkout is saved as, so the
repo-scoped save is usable before the pull-and-save button exists.

## Why

One concrete project can load several content repos into the same site. Today `_retire_missing`
retires every live row of the site that the run did not see, so saving one repo on its own
retires every other repo's content. Nothing records which repo a row came from, so the sweep has
no way to scope itself.

## What is settled

- A content repo is a site-aware model managed in the Django admin through `SiteAwareModelAdmin`,
  by staff on that site. It holds a name unique per site, the HTTPS clone URL, the default branch,
  and the path inside the repo that holds the content (the repo root by default).
- It also holds a credential: a read-only HTTPS token (a GitHub fine-grained personal access token
  today), stored in an `EncryptedTextField` under the existing `SALT_KEY`. The admin form sets
  or replaces it and never renders the stored value. This spec only stores it;
  `update_content_from_repos-2-save-from-admin` uses it.
- Ownership: every row of the retirable models (`RETIRABLE_MODELS`) records the content repo that
  last saved it. A save made as a content repo sets that owner on every row it writes, and its
  retire sweep covers only rows that repo owns.
- Existing rows start with no owner. A repo claims the rows it saves. A row no repo owns is never
  retired by a repo-scoped save.
- A repo-scoped save refuses to write a row another content repo owns, naming the row and the
  owner. This covers uuid clashes and `File` rows, whose identity is `(site, file_path)`, so
  two repos holding `images/a.png` are refused rather than one silently overwriting the other.
- `content_save` without the new option behaves exactly as today, whole-site retire sweep
  included.
- The course-retire guard (`_refuse_course_retire`, `--allow-course-retire`) applies to a
  repo-scoped save too, counting only the repo's own courses.
- `ContentSave` records the content repo it was made as, when there is one.

## Open until the spec

- Whether ownership is a column on each retirable model or one ownership table keyed by row.
  `research_content_save.md` section 3 weighs both.

## Out of scope

- Pulling from git, background runs and the admin save button
  (`update_content_from_repos-2-save-from-admin`).
- The API (`update_content_from_repos-3-save-api`).
- Cross-repo path references: a course in one repo naming a part in another stays unsupported.

## Resources

- `research_content_save.md` and `research_platform_hooks.md` in `update_content_from_repos`.
- `docs/user_manual/reference/about-loading-course-content.md`, which says one load covers the
  whole site and needs updating.
