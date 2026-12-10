# Research: visible admin UI changes, django-unfold 0.87.0 to latest

Scope: user-visible changes QA or the user manual (admin screenshots) might notice. Admin UI bugs are out of scope per answers.md. I did not diff templates. This comes from the GitHub release notes only. Notes for 0.88 to 0.97.1 were not retrieved. The latest release seen was 0.112.0, so check what `uv lock` resolves.

## Likely to change screenshots

- **Changelist table (0.102.0, 0.103.0):** redesigned table, row headers removed, `nowrap` removed, simpler table styling. Every changelist screenshot (Users and others) will look different.
- **Sidebar (0.104.0, 0.109.0, 0.112.0):** new item spacing, subnavigation (0.109.0), a sidebar rail with new hover states and a new open/close icon (0.112.0). The sidebar button icon in screenshots will change.
- **Header (0.104.0, 0.102.0):** the site dropdown width changes, the site version shows as plain text, and there is a command-open shortcut and a shortcuts list.
- **Command palette (0.98.0, 0.102.0):** search is the default mode, with new result spacing.
- **Horizontal filters (0.105.0):** redesigned. Filter panel, modal and choice-filter backgrounds were fixed in 0.100.0 and 0.101.0.
- **Forms (0.105.0, 0.107.0, 0.108.0):** redesigned add-link button and simpler WYSIWYG. Related modals are new. Popup/modal theming follows the automatic theme.
- **Actions (0.111.0):** new action-row and submit-line variants. Changelist action state is restored after navigation (0.108.0). The action bar position at the bottom was fixed (0.98.0).
- **Scrollbars (0.101.0):** simplified globally.

## Behaviour changes

- **Filters:** filters are preserved after delete (0.101.0), and an invalid filter now shows a warning (0.111.0). This matters for the force-delete-a-user flow, which runs a changelist action and a delete.
- **Forms:** inline `hide_title` is renamed `show_title` (0.104.0, breaking). Check whether FLS admin classes use it. Uncompressed fields are no longer supported (0.103.0, breaking). Django-modeltranslation is deprecated (0.102.0).
- **Dark mode:** the dashboard is fixed in dark mode (0.105.0).
- **Responsive:** mobile fixes for fieldset tabs, horizontal filters and sticky headers (0.109.0), and the mobile sidebar close icon (0.112.0). No 1280px layout change was listed. The 0.98.0 sidebar bug may or may not persist, and is out of scope.

## Suggested checks

- Regenerate the admin screenshots in docs/user_manual (for example `admin-force-delete-a-user-*.png`), because most will differ visually.
- Grep FLS admin code for `hide_title`.

## Sources

- https://github.com/unfoldadmin/django-unfold/releases (0.105.0 to 0.112.0)
- https://github.com/unfoldadmin/django-unfold/releases?page=2 (0.97.2 to 0.104.1)

status: ok
