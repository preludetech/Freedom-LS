#!/usr/bin/env bash
# Run mutmut with the settings in [tool.mutmut]. Arguments are passed on to `mutmut run`.
#
# One child only: with 8 children about 400 mutants that one child kills time out instead, and
# which ones time out changes from run to run. nice and ionice keep a run of several hours from
# slowing the rest of the machine.
set -euo pipefail

cd "$(dirname "$0")/.."
exec nice -n 19 ionice -c3 uv run mutmut run --max-children 1 "$@"
