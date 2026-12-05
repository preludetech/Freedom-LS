#!/bin/sh
# Sourced, not executed: the export below has to reach the caller's later
# `uv run` calls, which would otherwise re-sync and replace the link.
set -eu

# Where the package repo is: the environment, then the project's own config,
# the machine's local file first. Neither PANEL_FRAMEWORK_DIR nor the
# environment's PANEL_FRAMEWORK_REPO needs the config, so it is read only
# without them.
PANEL_FRAMEWORK_REPO="${PANEL_FRAMEWORK_REPO:-}"
if [ -z "$PANEL_FRAMEWORK_REPO" ] && [ -z "${PANEL_FRAMEWORK_DIR:-}" ]; then
    # The Bash tool does not reliably export CLAUDE_PROJECT_DIR. The git work
    # tree is the project root.
    panel_framework_project="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || true)}"
    for panel_framework_config in \
        "$panel_framework_project/.claude/fls-dev/config.local.md" \
        "$panel_framework_project/.claude/fls-dev/config.md"; do
        [ -f "$panel_framework_config" ] || continue
        PANEL_FRAMEWORK_REPO="$(sed -n 's/^- Package repo:[[:space:]]*\(.*[^[:space:]]\)[[:space:]]*$/\1/p' "$panel_framework_config" | head -n 1)"
        [ -z "$PANEL_FRAMEWORK_REPO" ] || break
    done
fi

# Package work happens on the package's main branch, whatever the FLS branch.
panel_framework_dir="${PANEL_FRAMEWORK_DIR:-${PANEL_FRAMEWORK_REPO:+$PANEL_FRAMEWORK_REPO/main}}"

if [ -z "$panel_framework_dir" ]; then
    echo "No panel framework package repo is configured: the locked copy stays in use."
elif [ -f "$panel_framework_dir/pyproject.toml" ]; then
    uv pip install --no-deps -e "$panel_framework_dir"
    export UV_NO_SYNC=1
else
    echo "No panel framework worktree at $panel_framework_dir: the locked copy stays in use."
fi
# No `exit`: it would end the script that sourced this one.
