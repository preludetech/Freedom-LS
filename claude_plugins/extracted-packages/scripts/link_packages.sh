#!/bin/sh
# Sourced, not executed: the export below has to reach the caller's later
# `uv run` calls, which would otherwise re-sync and replace the links.
# The caller sets XPKG_SCRIPTS to this directory first, since a sourced POSIX
# script cannot find its own path.
set -eu

xpkg_links="$(python3 "$XPKG_SCRIPTS/packages.py" links)"

if [ -z "$xpkg_links" ]; then
    echo "No paired package worktree for this branch: the locked copies stay in use."
else
    while IFS= read -r xpkg_link; do
        uv pip install --no-deps -e "$xpkg_link"
    done <<XPKG_LINKS
$xpkg_links
XPKG_LINKS
    export UV_NO_SYNC=1
fi
# No `exit`: it would end the script that sourced this one.
