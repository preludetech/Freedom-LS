#!/bin/sh
# Rebuilds, then checks that every extracted package is fit to land. Run from
# the project root, before the test run that lands a branch.

set -eu

"$(dirname "$0")/rebuild_after_rebase.sh" "$@"

# The project's `Package pin check` key names the check; a project with no
# extracted packages leaves it blank.
pin_check="$("$(dirname "$0")/config_value.sh" "Package pin check")"
if [ -n "$pin_check" ]; then
    # The venv's own interpreter: `uv run` would re-sync first and replace a
    # linked package worktree with the locked copy before the check saw it.
    .venv/bin/python "$pin_check" --project . --lock uv.lock --landing
fi
