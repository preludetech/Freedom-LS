# Idea: the Organisation switcher draws the same initials as the organisation mark

## What

When an organisation has no logo, the educator Organisation switcher shows the same initials as
`<c-organisation-mark>` shows on the learner side. A name with no letters shows the generic icon in
the switcher too, as it does in the mark.

## Why

Today the two disagree. The switcher's tile comes from django-panel-framework's `initials` filter
(`panel_framework/templatetags/panel_tags.py`): the first letters of the label's first and last
words, one letter for a one-word name. `<c-organisation-mark>` uses `Organisation.initials`
(`freedom_ls/organisations/models.py`, built on `freedom_ls.base.initials.two_or_one`): the first
letters of the first two words, the first two letters of a one-word name, and `None` (an icon) when
the name has no letters.

| Name | Switcher | Mark |
| --- | --- | --- |
| Northside | N | NO |
| Acme Corp Ltd | AL | AC |
| 123 | 1 | unknown icon |

An educator who also sees the learner side sees one organisation under two monograms.

## Options to weigh

- A framework hook on `ScopeConfig` (alongside `image_url_of`) that returns a scope's initials, with
  an icon fallback when it returns nothing. FLS sets it to `Organisation.initials`. This is a change
  to django-panel-framework, made through `Skill(xpkg:extracted-packages)`.
- An FLS override of `panel_framework/partials/scope_switcher.html`. Simpler now, but the override
  must be diffed against every later framework release.

## Found by

The pull request review of `user-manual-bugs-open-a-cohort-report-2026-12-09-upstream`. The user chose
to accept the mismatch there and record it here. `claude_plugins/fls-dev/resources/mockup_shells.md`
states the mismatch until this lands.
