---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django==6.0.8
  - cryptography==50.0.0
  - pyjwt==2.15.0
  - sqlparse==0.6.0
  - urllib3==2.8.0
  - pymdown-extensions==11.0.1
  - pillow==13.0.0
  - weasyprint==70.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: security-ci-checks-pass

## Breaking changes

FLS raises the minimum version of eight runtime dependencies to clear `pip-audit` findings. Four of them are major upgrades: Pillow 12 → 13, cryptography 46 → 50, pymdown-extensions 10 → 11 and WeasyPrint 69 → 70. FLS's own code needed no changes for Pillow, cryptography or pymdown-extensions. If your project pins any of these below the new floor, `uv lock` will fail to resolve until you raise or drop your pin.

WeasyPrint 70 requires `url_fetcher` to be a `weasyprint.urls.URLFetcher` instance, not a plain callable. FLS's report renderer (`freedom_ls/reports/render.py`) now subclasses `URLFetcher`. Any code in your project that calls WeasyPrint with a plain-function `url_fetcher` has to make the same change.

No models, templates, settings or URLs changed.

## Manual steps

1. Upgrade the raised packages together so uv resolves them as one set:

   ```
   uv lock --upgrade-package django==6.0.8 --upgrade-package cryptography==50.0.0 \
     --upgrade-package pyjwt==2.15.0 --upgrade-package sqlparse==0.6.0 \
     --upgrade-package urllib3==2.8.0 --upgrade-package pymdown-extensions==11.0.1 \
     --upgrade-package pillow==13.0.0 --upgrade-package weasyprint==70.0
   uv sync
   ```

2. If your project generates PDFs with WeasyPrint outside FLS, run those code paths after the upgrade.
