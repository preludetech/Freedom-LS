# ds init: extra steps

## 1. Outstanding actions

- Review `.claude/ds/config.md`: the base URL, the dev credentials, the Alpine CSP-build flag and
  the two admin flags. The file and `<plugin>/README.md` say what each key means.
- When `$(git rev-parse --git-path hooks/pre-commit)` does not contain
  `Installed by django-stack install_pre_commit_hook.sh`: run
  `<plugin>/scripts/install_pre_commit_hook.sh`, ideally from the project's per-worktree setup
  script. It makes a plain `git commit` run the pre-commit hooks in every worktree.
