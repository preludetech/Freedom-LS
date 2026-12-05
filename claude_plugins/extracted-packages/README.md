# extracted-packages plugin (`xpkg`)

Develops a library beside the project that installs it. For a project managed with uv and git whose
extracted packages each live in their own repo. The plugin carries nothing specific to a project:
the packages are listed in `.claude/xpkg/config.md`.

Directory: `extracted-packages`. Manifest name: `xpkg`. Namespace: `/xpkg:*`, `Skill(xpkg:*)`.

## How it works

- A host branch that changes a package gets a **paired worktree**: a package worktree and branch
  named after the host branch, installed editable into the host environment.
- A host branch without one runs the release its lock file records.
- While the work is in progress the host is pinned to the pushed package commit, so the remote test
  run and every other worktree get the same package code.
- Before the host branch lands, the package branch is merged into the package's main branch, the
  package's own tests run, a release is tagged and pushed, and the host is pinned to it.

## What's inside (counted from disk)

### Skills (1)

`extracted-packages`, invoked by description: the lifecycle, the `UV_NO_SYNC` rule, a rebase that
conflicts on a pin, and how to register a package.

### Commands (4)

| Command | What it does |
|---|---|
| `init` | Wires this plugin into a project |
| `start_package <package>` | Creates the paired worktree for the current branch and links it |
| `sync_pin` | Pushes each paired package branch and pins the host to its commit |
| `finish_packages` | Releases each changed package, pins the host to the release, removes the paired worktree. Runs as a hook (`mode: hook`) or by hand |

### Scripts (5)

| Script | What it does |
|---|---|
| `packages.py` | Reads the config. `list`, `get`, `worktree`, `links`, `pin` |
| `link_packages.sh` | Sourced by the project's own rebuild script after `uv sync`. Links every paired worktree and exports `UV_NO_SYNC=1`. The caller sets `XPKG_SCRIPTS` to the scripts directory first |
| `start_package_worktree.sh` | Creates, sets up and links one paired worktree |
| `pin_package.sh` | Rewrites one package's git ref in `pyproject.toml` and re-locks |
| `check_package_pins.py` | Fails when an installed package is not the locked commit; `--landing` also fails on a pin that is not a release tag or a remaining paired worktree. Run with the project environment's own interpreter |

### Resources (1)

`launcher_editing` is the procedure for editing `claude.sh` (with `<MAY_CREATE>` false). It is a
copy of the one each other plugin's init carries: diff them when you change one.

## Wiring a project

1. Run `/xpkg:init`.
2. Register each package: "Registering a package" in the skill.
3. Source `link_packages.sh` from the script that rebuilds the environment, after its `uv sync`.
4. Run `check_package_pins.py --landing` in whatever runs before a branch lands.
5. Run `/xpkg:finish_packages` before a branch lands. Init adds it to an existing
   `.claude/sdd/config.md` as a finish hook; a project without one runs it by hand.

Depends on no other plugin.
