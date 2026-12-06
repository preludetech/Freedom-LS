# xpkg init: extra steps

## 1. Add the finish hook

If `.claude/sdd/config.md` has a `## Finish Hooks` section whose list is empty, add the bullet
`- Package release: xpkg:finish_packages`. It is a skill name. A non-empty list stays as it is.
If the file exists without that section, list "add `- Package release: xpkg:finish_packages` to
the list of skills the project runs before a branch lands" as an outstanding action. Without the
file, the project runs `/xpkg:finish_packages` by hand.

## 2. Report the packages

Run `python3 <plugin>/scripts/packages.py list`. Outstanding actions:

- a non-zero exit, with its output;
- when it printed nothing: "register each extracted package: follow 'Registering a package' in
  `Skill(xpkg:extracted-packages)`";
- for each package with no `Repo` in either config file: "set `Repo` for `<package>` in
  `.claude/xpkg/config.local.md`";
- "set `UV_NO_SYNC=1` for this project's worktrees: see 'Keeping the link' in
  `Skill(xpkg:extracted-packages)`".
