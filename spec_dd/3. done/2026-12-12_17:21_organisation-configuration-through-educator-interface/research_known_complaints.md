# Research: known complaints about tenant/organisation self-serve branding and cascading settings

Scope: what users complain about in comparable systems (Moodle, Canvas, GitLab, Discourse, Open edX, Slack) when settings cascade and admins upload logos. Findings come from web search result summaries. I did not open every thread in full, so quotes are short and the evidence level is marked on each one.

## 1. Cascading settings: confusing inheritance and which level wins

- **GitLab: the UI hides where a value comes from.** GitLab's developer docs on cascading settings say the database stores `nil` for "inherit", but the UI and API show the inherited value. An admin therefore cannot tell which groups inherit and which override. Changing the parent updates only the groups still at `nil`. Groups with an explicit value are silently skipped. https://docs.gitlab.com/development/cascading_settings/
- **GitLab: override is one-way.** Issue 349226 reports that once a subgroup overrides an inherited setting it cannot go back to inheriting. The proposed fix is a tri-state (true, false, inherit). This is the "no reset" complaint. https://gitlab.com/gitlab-org/gitlab/-/issues/349226
- **GitLab: planned remedy.** The Organizations design asks for a visual indicator showing which level a setting is inherited from. https://handbook.gitlab.com/handbook/engineering/architecture/design-documents/organization/settings and https://gitlab.com/gitlab-org/gitlab/-/issues/427693
- **Canvas: override masks later parent changes.** A Canvas Community post on Mastery Paths says an unlocked setting defaults from the parent. Once a sub-account or course changes it, the new value is used from then on. https://community.canvaslms.com/t5/The-Product-Blog/Mastery-Paths-Settings-Update/m-p/531194
- **Canvas: inheritance is inconsistent between feature options, roles and account settings.** An idea post asks for account settings to work like permissions, with on/off/lock/use-default per setting. It also asks that "UI is clear which settings have been inherited vs. overridden". https://community.canvaslms.com/t5/Canvas-Themes/Bring-account-settings-inheritance-into-parity-with-feature/idi-p/552893
- **Canvas: locks.** Child accounts can see locked settings but cannot change them. Admins who do not want sub-account admins changing things have to go back and lock settings. https://community.canvaslms.com/t5/Canvas-Question-Forum/How-are-your-account-s-and-sub-accounts-structured/m-p/645603 and https://canvas.screenstepslive.com/m/4214/l/1545761-how-do-i-set-details-for-a-canvas-consortium-account
- **Open edX: several layers, precedence only in code docs.** The logo lookup order is site configuration override, then Django settings, then default image. Separately, MFE pages are branded through a different mechanism (`@edx/brand`), so a logo set in one layer does not change what another layer renders. https://docs.openedx.org/projects/edx-platform/en/ulmo/references/docstrings/lms/lms.djangoapps.branding.html and https://discuss.openedx.org/t/mfe-branding-using-brand-openedx/10646

## 2. "My change isn't taking effect": caching and stale values

- **Moodle: theme/logo changes need a cache purge.** MDL-39178 asks for automatic cache clearing after theme setting changes. MDL-55445 tests logo uploads and includes a manual purge step. MDL-71268 was a bug where the RSS feed logo kept the old image. https://tracker-old.moodle.org/browse/MDL-39178 , https://tracker-old.moodle.org/browse/MDL-55445 , https://tracker-old.moodle.org/browse/MDL-71268
- **Discourse: logo not updating after upload.** https://meta.discourse.org/t/logo-not-updating-on-site-after-new-file-uploaded/327705
- **WordPress: same pattern, repeated.** https://wordpress.org/support/topic/sites-logo-is-not-updating
- **Takeaway (my inference):** users read a stale logo as "my save failed". Show the saved state and use a changing URL for the file (for example a content hash or version), so browsers and CDNs refetch.

## 3. Logo uploads: dark backgrounds, transparency, slots

- **Discourse: dark-mode logo not applied.** Users uploaded a dark-scheme logo and still saw the light one. Causes found in the threads were the dark-mode setting being off, separate mobile logo slots, and time-based auto-switching. https://meta.discourse.org/t/dark-mode-logo-doesnt-work/364468 and https://meta.discourse.org/t/logo-upload-problem/367667
- **Discourse: no dark logo gives an unreadable default.** The transparent default logo is illegible on a dark theme. https://meta.discourse.org/t/default-logo-on-dark-theme-is-not-visible/74991 and https://meta.discourse.org/t/discourse-logo-is-very-hard-to-see-on-dark-themes/199496
- **Discourse: transparent upload turned into a white JPEG** in the admin form (reported as a bug). https://meta.discourse.org/t/transparent-site-logos/357467
- **Takeaway (my inference):** with separate light-background and dark-background logos, say which background each is for. Show a preview on both backgrounds. Define the fallback when only one is uploaded. Keep PNG transparency.
- **Not found:** I found no solid thread on "SVG not allowed" or on blurry or wrong-size uploads. The search did not return them. Treat SVG rejection and sizing as common knowledge, not as sourced here. SVG is also a security question (scripts inside the file), so any support needs a sanitising decision.

## 4. Permissions and audit

- **Slack and audit trails.** Slack's audit logs are an Enterprise-only feature with filters by actor and action. I found no complaint thread about missing logging of notification-setting changes. https://docs.slack.dev/reference/audit-logs-api/methods-actions-reference/ . Treat "lack of audit trail" as an unsourced risk for FLS, not a documented complaint.
- **Canvas permissions.** Who can edit account settings is its own permission (`manage_account_settings`). https://canvas.ubc.ca/doc/api/file.permissions_manage_account_settings.html . Sub-account admin guide: https://teamdynamix.umich.edu/TDClient/30/Portal/KB/Article/12139/Canvas-Sub-Account-Admin-Guide
- **Support staff losing the ability to fix things.** I found no direct complaint. The closest thing is the Canvas lock behaviour, where a child admin cannot change a locked value even when they know it is wrong. This is also a gap in the sources.

## 5. Implications for the spec (prose from the findings above)

1. For every setting, show the effective value and the level it comes from (site, organisation, cohort, learner, course enrolment). GitLab and Canvas both have asks for this.
2. Make "inherit / use default" an explicit state, separate from "set to the same value as the parent". Without it an override masks later default changes, and override is one-way (GitLab 349226).
3. When a parent value changes, tell the admin how many lower levels override it and so will not change.
4. Make reset-to-inherited a per-setting action available at every level.
5. After a logo save, make the new file visible straight away. Use a versioned URL and show the saved file.
6. For logos, state which background each is for, preview on both, keep transparency, and define the one-logo fallback.
7. Keep support staff able to see and edit every level. State who can edit each level, and show read-only values with the reason rather than hiding them.
8. Record who changed what and when, at least as a minimal history per setting.

status: ok
