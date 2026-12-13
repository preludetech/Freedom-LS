#!/usr/bin/env bash
# Run mutmut with the settings in [tool.mutmut]. Arguments are passed on to `mutmut run`.
#
# One child only: with 8 children about 400 mutants that one child kills time out instead, and
# which ones time out changes from run to run. nice and ionice keep a run of several hours from
# slowing the rest of the machine. ionice is Linux-only, so it is skipped where it is missing.
set -euo pipefail

cd "$(dirname "$0")/.."
run=(uv run mutmut run --max-children 1 "$@")
if command -v ionice >/dev/null; then
    exec nice -n 19 ionice -c3 "${run[@]}"
fi
exec nice -n 19 "${run[@]}"
