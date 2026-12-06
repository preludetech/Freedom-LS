#!/bin/sh
# start_package_worktree.sh <package>
# Creates the package worktree paired with the current host branch, sets it up
# and links it into the host environment. The branch comes from the Repo, else
# from origin, else it is cut from the package's main branch. Safe to run twice:
# an existing worktree is only linked again.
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

# Exits 0 when origin holds the branch and 1 when it does not, or when the Repo
# has no origin. Any other ls-remote failure stops the script: cutting a new
# branch while origin is unreachable could shadow work already pushed there.
branch_is_on_origin() {
    git -C "$repo" remote get-url origin >/dev/null 2>&1 || return 1
    status=0
    git -C "$repo" ls-remote --exit-code --heads origin "$branch" >/dev/null || status=$?
    case "$status" in
        0) return 0 ;;
        2) return 1 ;;
        *)
            echo "Could not ask origin whether it holds $branch." >&2
            exit 1
            ;;
    esac
}

if [ ! -e "$worktree" ]; then
    if git -C "$repo" show-ref --verify --quiet "refs/heads/$branch"; then
        git -C "$repo" worktree add "$worktree" "$branch"
    elif branch_is_on_origin; then
        # The Repo is bare and may map no remote branches, so the ref is named in full.
        git -C "$repo" fetch origin "refs/heads/$branch:refs/heads/$branch"
        git -C "$repo" worktree add "$worktree" "$branch"
    else
        git -C "$repo" worktree add -b "$branch" "$worktree" "$main_branch"
    fi
    setup="$(python3 "$scripts/packages.py" get "$package" Setup)"
    if [ -n "$setup" ] && ! (cd "$worktree" && sh -c "$setup"); then
        # The branch stays, so the next run checks it out and runs Setup again.
        git -C "$repo" worktree remove --force "$worktree"
        echo "Setup failed for $package, so its new worktree was removed: $setup" >&2
        exit 1
    fi
fi

uv pip install --no-deps -e "$worktree"
echo "Linked $package from $worktree. UV_NO_SYNC=1 must be set, or the next uv run restores the locked copy."
