---
requires_migrations: true
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-complience-quiz-shuffle-unused-questions

## Breaking changes

None. `build_served_paper` in `freedom_ls/form_engine/served_paper.py` takes a new optional
`served_counts` argument; existing callers that pass only the form keep the old random draw.

## Manual steps

Run `manage.py migrate`. The one migration, `freedom_ls_form_engine.0033_alter_formpage_draw`,
only changes the help text on `FormPage.draw` and touches no data.

Behaviour change, no action needed: on a quiz page with `draw` set, a learner's re-sit now gets
the questions or groups they have been served least, at random among equals, instead of a plain
random draw.
