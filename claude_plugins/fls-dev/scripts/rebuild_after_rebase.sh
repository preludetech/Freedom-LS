#!/bin/sh
# Rebuilds generated assets a rebase can make stale: dependencies, then the
# compiled Tailwind CSS. Also ensures the fls_dev role and this worktree's
# per-branch databases exist, since a rebase can be the first thing run in a
# freshly created worktree. Run before the test suite so pytest-playwright or
# a browser never sees pre-rebase output. Run from the project root.

set -eu

uv sync
# `uv sync` replaced any linked package worktree with the locked copy. The
# xpkg plugin, at the project's `xpkg directory` key, links them again; a
# project with no extracted packages leaves the key blank.
xpkg_dir="$("$(dirname "$0")/config_value.sh" "xpkg directory")"
if [ -n "$xpkg_dir" ]; then
    # shellcheck disable=SC2034 # read by the sourced script, which cannot find its own path
    XPKG_SCRIPTS="$xpkg_dir/scripts"
    # shellcheck disable=SC1090,SC1091 # the path is only known at run time
    . "$xpkg_dir/scripts/link_packages.sh"
fi
npm i
npm run tailwind_build
"$(dirname "$0")/dev_db_init.sh"
