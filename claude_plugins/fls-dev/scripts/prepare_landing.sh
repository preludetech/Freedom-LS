#!/bin/sh
# Rebuilds, then checks that every extracted package is fit to land. Run from
# the project root, before the test run that lands a branch.

set -eu

"$(dirname "$0")/rebuild_after_rebase.sh" "$@"

# The xpkg plugin, at the project's `xpkg directory` key, holds the check; a
# project with no extracted packages leaves the key blank.
xpkg_dir="$("$(dirname "$0")/config_value.sh" "xpkg directory")"
if [ -n "$xpkg_dir" ]; then
    # The venv's own interpreter: `uv run` would re-sync first and replace a
    # linked package worktree with the locked copy before the check saw it.
    .venv/bin/python "$xpkg_dir/scripts/check_package_pins.py" \
        --project . --lock uv.lock --landing
fi
