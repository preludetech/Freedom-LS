#!/bin/sh
# Base FLS development setup — shared across all FLS implementations.
# Project-specific steps go in the wrapper script at the project root.
# Run from the project root.

# Ensure all submodules are present and up to date (concrete implementations
# pull FLS and the plugin in as submodules).
git submodule update --init --recursive

# Every worktree shares one pre-commit hook. Keep it a shim that runs pre-commit from whichever
# worktree is committing, so a plain `git commit` runs the hooks everywhere.
ds_dir="$("$(dirname "$0")/config_value.sh" "ds directory")"
if [ -z "$ds_dir" ]; then
    echo "Set \`ds directory\` under ## Plugins in .claude/fls-dev/config.md." >&2
    exit 1
fi
"$ds_dir/scripts/install_pre_commit_hook.sh"

"$(dirname "$0")/rebuild_after_rebase.sh"

# Apply migrations. `--no-sync`: the rebuild has just synced, and a second sync would
# replace a linked package worktree with the locked copy.
uv run --no-sync manage.py migrate

# Load the city list, where the project installs the app that holds it.
if uv run --no-sync manage.py help load_cities >/dev/null 2>&1; then
    uv run --no-sync manage.py load_cities
fi
