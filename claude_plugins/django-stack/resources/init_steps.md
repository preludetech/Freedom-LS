# ds init: extra steps

## 1. Install the wrapper scripts

For each file in `<plugin>/templates/wrapper_scripts/` with no file of that name in
`.claude/ds/scripts/`: copy it there, replace `__PLUGINS_ROOT__`, and `chmod +x`. A script already
there stays as it is.

A wrapper finds the plugin at `<project root>/<PLUGINS_ROOT>/claude_plugins/django-stack`.
`__PLUGINS_ROOT__` becomes `<plugin>` with that trailing `claude_plugins/django-stack` removed, or
`.` when nothing is left. For a plugin installed anywhere else, set `PLUGIN_DIR` in each new
wrapper to `<plugin>` instead.

Done when every template has a script of its name in `.claude/ds/scripts/`.

## 2. Outstanding actions

- Review `.claude/ds/config.md`: the base URL, the dev credentials, the Alpine CSP-build flag and
  the two admin flags. The file and `<plugin>/README.md` say what each key means.
- When `$(git rev-parse --git-path hooks/pre-commit)` does not contain
  `Installed by django-stack install_pre_commit_hook.sh`: run
  `<plugin>/scripts/install_pre_commit_hook.sh`, ideally from the project's per-worktree setup
  script. It makes a plain `git commit` run the pre-commit hooks in every worktree.
