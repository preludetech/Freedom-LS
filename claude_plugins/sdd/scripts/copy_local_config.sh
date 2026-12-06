#!/usr/bin/env bash
# Copies the gitignored local settings of one checkout into another, so a new worktree starts with
# them. A file already present in the target is left as it is, so running it twice copies nothing.
#
# Usage: copy_local_config.sh <source checkout> <new worktree>
set -euo pipefail

source_dir="$1"
target_dir="$2"

# These files are gitignored, so a new worktree never gets them from git.
for file in "$source_dir"/.claude/settings.local.json "$source_dir"/.claude/*/config.local.md; do
  [ -f "$file" ] || continue
  relative="${file#"$source_dir"/}"
  [ -e "$target_dir/$relative" ] && continue
  mkdir -p "$(dirname "$target_dir/$relative")"
  cp "$file" "$target_dir/$relative"
  echo "copied $relative"
done
