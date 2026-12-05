#!/bin/bash
# check_manual.sh — Print one line per problem found in a user manual directory.
# Usage: check_manual.sh <manual-dir>
#
# <manual-dir> is relative to the project root, or absolute, and must resolve inside the
# project root. Exit 0 with no output when the manual is clean, 1 with the problem lines,
# 2 for a bad argument or a blank image size limit. The checks live in check_manual.py,
# which needs only python3.

set -euo pipefail

# The Bash tool does not reliably export CLAUDE_PROJECT_DIR. The git work tree is the
# project root; outside one there is no safe default, so the script stops.
if [ -z "${CLAUDE_PROJECT_DIR:-}" ]; then
  CLAUDE_PROJECT_DIR="$(git rev-parse --show-toplevel 2>/dev/null)" || {
    echo "Error: CLAUDE_PROJECT_DIR is unset and the working directory is not a git work tree" >&2
    exit 2
  }
fi

if [ "$#" -ne 1 ]; then
  echo "Usage: check_manual.sh <manual-dir>" >&2
  exit 2
fi

PROJECT_ROOT="$(realpath "$CLAUDE_PROJECT_DIR")"

if [[ "$1" == /* ]]; then
  MANUAL_DIR="$(realpath -m "$1")"
else
  MANUAL_DIR="$(realpath -m "${PROJECT_ROOT}/$1")"
fi

if [[ "$MANUAL_DIR" != "${PROJECT_ROOT}/"* ]]; then
  echo "Error: manual-dir must be inside the project root" >&2
  exit 2
fi

if [ ! -d "$MANUAL_DIR" ]; then
  echo "Error: manual-dir is not a directory: $MANUAL_DIR" >&2
  exit 2
fi

exec python3 "$(dirname "$0")/check_manual.py" "$PROJECT_ROOT" "$MANUAL_DIR"
