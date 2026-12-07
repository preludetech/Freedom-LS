# Panel Framework Configuration

<!-- The command that runs the host's `manage.py`. `resources/init_steps.md` and the update command
     run it. -->
- Manage command: uv run python manage.py

<!-- The command that runs the host's tests. The update command reads it. -->
- Test command: uv run pytest freedom_ls/educator_interface freedom_ls/base/tests/invariants freedom_ls/accounts/tests/test_allauth_pages.py -m "not playwright and not ci_only and not weasyprint and not dev_tooling"

<!-- The command that rebuilds the host's stylesheet. The components-and-templates skill and the
     update command read it. -->
- Tailwind build command: npm run tailwind_build

<!-- The host skill for its own test fixtures. The testing-panels skill reads it. -->
- Testing skill: fls-dev:testing

<!-- The host skill that names the icon set. The host-contract skill reads it. -->
- Icon skill: fls-dev:icon-usage

<!-- The host skill that names the storage aliases. The actions-and-bulk-actions skill reads it. -->
- File storage skill: fls-dev:file-storage

<!-- The host skill that names the verbs on its buttons. The actions-and-bulk-actions and
     dialogs-and-quick-view skills read it. -->
- Vocabulary skill: fls-dev:domain-glossary

<!-- The host skill for the host's own panel rules. The panel-framework skill reads it. -->
- Host panel skill: fls-dev:panel-framework
