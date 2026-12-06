#!/bin/sh
# Rebuilds generated assets a rebase can make stale: dependencies, then the
# compiled Tailwind CSS. Also ensures the fls_dev role and this worktree's
# per-branch databases exist, since a rebase can be the first thing run in a
# freshly created worktree. Run before the test suite so pytest-playwright or
# a browser never sees pre-rebase output. Run from the project root.

set -eu

uv sync
# `uv sync` replaced any linked package worktree with the locked copy. The
# project's `Package link script` key names the script that links them again;
# a project with no extracted packages leaves it blank.
link_script="$("$(dirname "$0")/config_value.sh" "Package link script")"
if [ -n "$link_script" ]; then
    # shellcheck disable=SC2034 # read by the sourced script, which cannot find its own path
    XPKG_SCRIPTS="$(dirname "$link_script")"
    # shellcheck disable=SC1090 # the path is only known at run time
    . "$link_script"
fi
npm i
npm run tailwind_build
"$(dirname "$0")/dev_db_init.sh"
