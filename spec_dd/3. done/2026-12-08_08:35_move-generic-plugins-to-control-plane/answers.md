# Answers: move-generic-plugins-to-control-plane

Asked by `/sdd:start` before the spec was written.

- Q: FLS's pre-commit and CI run two django-stack scripts (`generate_app_map.py`, `check_test_mirroring.py`), and CI can't see a sibling checkout of control_plane_plugins. How should FLS get them after the move? → A: Leave them out of CI and pre-commit. Only call them from the plugin when needed. CI and pre-commit must not rely on Claude plugins. (asked up front)
- Q: control_plane_plugins already has a `writing` plugin whose `unslop` and `writing-for-agents` differ from `productivity`'s. What happens to `productivity`? → A: Merge it into `writing`: fold in its skills, reconcile the duplicates, retire `productivity`. (asked up front)
- Q: control_plane_plugins is private, and FLS is meant to be installed into other projects. Should someone who only has FLS still get ds/sdd/plugin-base after the move? → A: No. The user runs them on this computer and already has access. Keep the repo private and put the plugins there. (asked up front)
- Q: About 25 test files under FLS's `tests/` cover plugin scripts. Where do they go? → A: Move with the plugins into control_plane_plugins, which gets its own pytest setup. (asked up front)
- Q: First-Class-LMS's `claude.sh` loads ds, sdd and plugin-base from FLS's `claude_plugins/`. Should this spec update First-Class-LMS too? → A: Yes, in this spec: point its `claude.sh` at `$CONTROL_PLANE_PLUGINS`. (asked up front)
- Q: Feature worktrees that branched before the move still have the old `claude_plugins/` folders until they rebase. How should `claude.sh` behave during the cutover? → A: Hard switch on main: `claude.sh` loads only from `$CONTROL_PLANE_PLUGINS`, with no fallback logic. Old worktrees keep their own copies until they rebase. (asked up front)
- Q: After the move, a plugin fix is a change in control_plane_plugins, outside FLS's spec/worktree flow. How should plugin changes be made from now on? → A: Edit control_plane_plugins `main` directly. Fixes reach every FLS worktree and First-Class-LMS on `/reload-plugins`, and CLAUDE.md says plugin bugs are fixed there, not on the FLS branch. (asked while research ran)
