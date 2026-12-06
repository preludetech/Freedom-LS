#!/bin/sh
# pin_package.sh <package> <ref>
# Points the host's requirement for <package> at <ref> (a tag or a commit) and
# re-locks. <ref> must already be pushed: the lock is resolved from the remote.
# Both steps act on the one project root packages.py resolves.
set -eu

package="${1:?usage: pin_package.sh <package> <ref>}"
ref="${2:?usage: pin_package.sh <package> <ref>}"

scripts="$(dirname "$0")"
root="$(python3 "$scripts/packages.py" root)"

python3 "$scripts/packages.py" --project "$root" pin "$package" "$ref"
uv lock --directory "$root"
