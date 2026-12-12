---
requires_migrations: true
requires_template_review: false
changed_template_paths: []
requires_settings_change: true
changed_settings:
  - INSTALLED_APPS  # optional: swap "allauth.account" for the FLS app config to rename allauth's admin group
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-render-2026-12-09-manual-render-4-upstream

## Breaking changes

None.

## Manual steps

1. Run `manage.py migrate`. `freedom_ls_accounts` gains
   `0008_alter_sitesignuppolicy_options`, which only changes the model's plural name to "site signup
   policies". It alters no table.

2. If your project lists `"allauth.account"` in its own `INSTALLED_APPS`, replace that entry with
   `"freedom_ls.accounts.allauth_config.AllauthAccountConfig"`. Until you do, Site administration
   keeps showing two groups headed **Accounts**: FLS's own and allauth's. With the swap, allauth's
   group is headed **Email addresses**.

   `AllauthAccountConfig` subclasses `allauth.account.apps.AccountConfig` and sets only
   `verbose_name`. The app's name and label stay `allauth.account` and `account`, so allauth's
   migrations, permissions and `ACCOUNT_*` settings are unaffected. No system check enforces the
   swap; a project that skips it still boots.

   A project that takes `INSTALLED_APPS` from `config/settings_base.py` unchanged has nothing to do
   for this step.

The other fixes need no action:

- A cohort admin of a cohort the learner belongs to can now give and revoke extra attempts. The
  capability is still `CHANGE_LEARNER_REGISTRATION`; it is now checked against the learner, not the
  learner's organisation.
- A quiz with no pass mark shows `—` in the educator's Quiz results table, where it showed "None".
- The **Effective deadline policy** lines in the course progress admin use the deadline config
  forms' field labels ("Mark overdue", "Close items") where they showed code names.
