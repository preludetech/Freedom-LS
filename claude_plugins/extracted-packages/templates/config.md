# Extracted Packages Configuration

<!-- One `### <distribution name>` section per extracted package, under `## Packages`. The name is
     the one the project's pyproject.toml and uv.lock use. Keys:

     - Repo: absolute path to the package's bare repo, whose worktrees sit inside it. A machine
       path: it normally goes in config.local.md.
     - Main branch: the branch releases are cut from. Blank means `main`.
     - Setup: a command run once in a new package worktree.
     - Tests: the command that runs the package's own tests, from a package worktree.
     - Release guide: a file inside the package repo that says how to cut a release.
     - Link worktree: a worktree name that every host branch links, instead of the worktree named
       after the host branch. For a package still being set up on its main branch. -->

## Packages
