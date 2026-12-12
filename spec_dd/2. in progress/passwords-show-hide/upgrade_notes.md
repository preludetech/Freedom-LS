---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/account/signup.html
  - freedom_ls/accounts/templates/accounts/widgets/show_hide_password.html
requires_settings_change: true
changed_settings:
  - ACCOUNT_FORMS  # optional: without the new entries the allauth pages have no show/hide button
  - UNFOLD  # optional: without LOGIN.form and STYLES the admin login has no show/hide toggle
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: passwords-show-hide

## Breaking changes

None. Nothing is removed or renamed, and no system check enforces the new settings. A project that
skips the settings below keeps working, but its password inputs get no show/hide button.

## Manual steps

1. **`ACCOUNT_FORMS`.** FLS now ships allauth forms that give every password input a show/hide
   button. If your settings define `ACCOUNT_FORMS` themselves, add the new entries next to your
   `signup` entry:

   ```python
   ACCOUNT_FORMS = {
       "signup": "freedom_ls.accounts.forms.SiteAwareSignupForm",
       "login": "freedom_ls.accounts.forms.AccountLoginForm",
       "set_password": "freedom_ls.accounts.forms.AccountSetPasswordForm",  # pragma: allowlist secret
       "reset_password_from_key": "freedom_ls.accounts.forms.AccountResetPasswordKeyForm",  # pragma: allowlist secret
       "reauthenticate": "freedom_ls.accounts.forms.AccountReauthenticateForm",
       "change_password": "freedom_ls.accounts.forms.AccountChangePasswordForm",  # pragma: allowlist secret
   }
   ```

   If you point any of these keys at your own form class instead, subclass the FLS form, or add
   `freedom_ls.accounts.forms.ShowHidePasswordFormMixin` as the first base class, to keep the button.

2. **`UNFOLD`.** The admin login gets Unfold's own password toggle through FLS's
   `freedom_ls.accounts.forms.AdminLoginForm`, plus a stylesheet that hides Edge's built-in reveal
   eye so only one eye shows. Merge these two keys into your project's `UNFOLD` dict:

   ```python
   from django.templatetags.static import static

   UNFOLD = {
       # ...your existing keys...
       "LOGIN": {"form": "freedom_ls.accounts.forms.AdminLoginForm"},
       "STYLES": [lambda request: static("accounts/css/admin_password_toggle.css")],
   }
   ```

   If you already set `LOGIN.form` to your own form, swap its password widget for
   `unfold.widgets.UnfoldAdminPasswordToggleWidget` the way `AdminLoginForm` does.

3. **Templates.** If you override `account/signup.html`, re-apply one change: each field's error
   paragraph now carries `id="{{ field.auto_id }}_error"`. The new widget template
   `accounts/widgets/show_hide_password.html` draws the button; override it only to restyle the
   button.

4. **Tailwind.** The widget template uses new utility classes. Rebuild your Tailwind bundle so it
   includes them.

5. **Icons.** Two semantic icons are new, `show_password` and `hide_password`, mapped in every
   built-in icon set. Nothing is required. You can restyle them through `SEMANTIC_ICONS_OVERRIDES`.
