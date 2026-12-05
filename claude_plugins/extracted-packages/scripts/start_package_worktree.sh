#!/bin/sh
# start_package_worktree.sh <package>
# Creates the package worktree paired with the current host branch, sets it up
# and links it into the host environment. Safe to run twice.
set -eu

package="${1:?usage: start_package_worktree.sh <package>}"
scripts="$(dirname "$0")"

repo="$(python3 "$scripts/packages.py" get "$package" Repo)"
if [ -z "$repo" ]; then
    echo "No Repo is configured for $package in .claude/xpkg/config.local.md or config.md." >&2
    exit 1
fi
main_branch="$(python3 "$scripts/packages.py" get "$package" "Main branch")"
if ! worktree="$(python3 "$scripts/packages.py" worktree "$package")"; then
    echo "This branch pairs with no $package worktree: it is detached or named like the package's $main_branch branch." >&2
    exit 1
fi
branch="${worktree#"$repo"/}"

if [ ! -e "$worktree" ]; then
    if git -C "$repo" show-ref --verify --quiet "refs/heads/$branch"; then
        git -C "$repo" worktree add "$worktree" "$branch"
    else
        git -C "$repo" worktree add -b "$branch" "$worktree" "$main_branch"
    fi
    setup="$(python3 "$scripts/packages.py" get "$package" Setup)"
    if [ -n "$setup" ]; then
        (cd "$worktree" && sh -c "$setup")
    fi
fi

uv pip install --no-deps -e "$worktree"
echo "Linked $package from $worktree. UV_NO_SYNC=1 must be set, or the next uv run restores the locked copy."
