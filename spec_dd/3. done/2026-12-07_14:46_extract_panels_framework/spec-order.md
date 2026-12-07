Archived from the spec roadmap on 2026-12-07, when the last of its specs finished.

## Panel framework extraction

Priority: 🔴 High

The panel framework moves into its own installable package, because another Django project needs it. Parent: `extract_panels_framework`.

### In progress



**Notes**
- Specs touching `educator_interface`, `comms`, `reports` or `learner_management` rebase onto `extract_panels_framework-5-package-and-install` once it changes the import prefix.
- Decided: a public repo at `preludetech/django-panel-framework`, owned by Prelude Technologies, released by git tag; no PyPI and no submodule.
- Decided: MIT licence, copyright Prelude Technologies. The repo takes no outside contributions for now and keeps bundled third-party licence notices (Heroicons, MIT).
- Decided: app label `panel_framework` starting from a clean `0001`, and no data is migrated. FLS pins it with a PEP 508 git URL in `[project].dependencies`.
- Decided: multi-site stays. A settings-declared site resolver defaults to `get_current_site`.
- Assumed: there is no shared core package. If one turns out to be needed, stop and say so. The package ships overridable primitives, and the host schedules the bulk-run sweep.
- Open: the uv editable-install spike (`extract_panels_framework-5-package-and-install`).
- The other project must not install the package before `extract_panels_framework-5-package-and-install`.
- References: `research_packaging_and_distribution.md` and `research_coupling_audit.md`, both in the parent.
