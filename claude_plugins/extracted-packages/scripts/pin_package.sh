#!/bin/sh
# pin_package.sh <package> <ref>
# Points the host's requirement for <package> at <ref> (a tag or a commit) and
# re-locks. <ref> must already be pushed: the lock is resolved from the remote.
set -eu

package="${1:?usage: pin_package.sh <package> <ref>}"
ref="${2:?usage: pin_package.sh <package> <ref>}"

python3 "$(dirname "$0")/packages.py" pin "$package" "$ref"
uv lock
