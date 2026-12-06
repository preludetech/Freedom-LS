#!/bin/bash
# collect_images.sh — Move one manual page's captures into the images directory under their final names.
# Usage: collect_images.sh <source-dir> <images-dir> <stem> <step> [<step> ...]
#        collect_images.sh --set-aside <source-dir> <name>
#
# --set-aside moves every capture in <source-dir> into its subfolder <name>, out of the way
# of a later collect. <name> matches [a-z0-9-]+.
#
# <stem> is <audience>-<page-slug>. A capture is a regular *.png file directly inside
# <source-dir>; symlinks and every other file stay where they are. Captures are taken in the
# order they were written (modification time, then name). The n-th capture becomes
# <stem>-<NN>.png, where NN is the n-th <step> zero-padded to two digits. The caller passes
# step numbers because a step may have no capture.
#
# Both directories are relative to the project root and must resolve inside it. The script
# is allow-listed with arbitrary arguments, so a wrong argument must not move other files.

set -euo pipefail

# The Bash tool does not reliably export CLAUDE_PROJECT_DIR. The git work tree is the
# project root; outside one there is no safe default, so the script stops.
if [ -z "${CLAUDE_PROJECT_DIR:-}" ]; then
  CLAUDE_PROJECT_DIR="$(git rev-parse --show-toplevel 2>/dev/null)" || {
    echo "Error: CLAUDE_PROJECT_DIR is unset and the working directory is not a git work tree" >&2
    exit 1
  }
fi

SET_ASIDE_NAME=""
if [ "${1:-}" = "--set-aside" ]; then
  if [ "$#" -ne 3 ]; then
    echo "Usage: collect_images.sh --set-aside <source-dir> <name>" >&2
    exit 1
  fi
  SET_ASIDE_NAME="$3"
  if [[ ! "$SET_ASIDE_NAME" =~ ^[a-z0-9-]+$ ]]; then
    echo "Error: name must match [a-z0-9-]+: '$SET_ASIDE_NAME'" >&2
    exit 1
  fi
  # The collect arguments are filled so one code path below reads the captures.
  set -- "$2" "$2/$SET_ASIDE_NAME" "set-aside" "1"
fi

if [ "$#" -lt 4 ]; then
  echo "Usage: collect_images.sh <source-dir> <images-dir> <stem> <step> [<step> ...]" >&2
  exit 1
fi

SOURCE_ARG="$1"
IMAGES_ARG="$2"
STEM="$3"
shift 3
STEPS=("$@")

# Resolved with realpath so the prefix test compares like with like when the root
# path itself contains a symlink.
PROJECT_ROOT="$(realpath "$CLAUDE_PROJECT_DIR")"

inside_project() {
  [[ "$1" == "${PROJECT_ROOT}/"* ]]
}

# An absolute path is refused outright: joining it to the root would turn /tmp into
# <root>//tmp and pass the prefix test.
resolve_inside_project() {
  local label="$1" value="$2" resolved
  if [[ "$value" == /* ]]; then
    echo "Error: ${label} must be relative to the project root" >&2
    exit 1
  fi
  resolved="$(realpath -m "${PROJECT_ROOT}/${value}")"
  if ! inside_project "$resolved"; then
    echo "Error: ${label} must be inside the project root" >&2
    exit 1
  fi
  printf '%s\n' "$resolved"
}

SOURCE_DIR="$(resolve_inside_project "source-dir" "$SOURCE_ARG")"
IMAGES_DIR="$(resolve_inside_project "images-dir" "$IMAGES_ARG")"

if [[ ! "$STEM" =~ ^[a-z0-9-]+$ ]]; then
  echo "Error: stem must match [a-z0-9-]+: '$STEM'" >&2
  exit 1
fi

for step in "${STEPS[@]}"; do
  if [[ ! "$step" =~ ^[0-9]{1,2}$ ]] || [ "$((10#$step))" -lt 1 ]; then
    echo "Error: step must be a number from 1 to 99: '$step'" >&2
    exit 1
  fi
done

if [ ! -d "$SOURCE_DIR" ]; then
  echo "Error: source-dir is not a directory: $SOURCE_DIR" >&2
  exit 1
fi

# Oldest first, ties broken by name. The records are NUL-separated so a name with spaces
# survives intact.
CAPTURES=()
while IFS= read -r -d '' line; do
  CAPTURES+=("${line#*$'\t'}")
done < <(find "$SOURCE_DIR" -maxdepth 1 -type f -name '*.png' -printf '%T@\t%f\0' | sort -z -t $'\t' -k1,1n -k2,2)

if [ -n "$SET_ASIDE_NAME" ]; then
  if [ "${#CAPTURES[@]}" -gt 0 ]; then
    mkdir -p "$IMAGES_DIR"
    for capture in "${CAPTURES[@]}"; do
      mv -f -- "$SOURCE_DIR/$capture" "$IMAGES_DIR/$capture"
    done
  fi
  exit 0
fi

if [ "${#CAPTURES[@]}" -ne "${#STEPS[@]}" ]; then
  echo "Error: ${#STEPS[@]} step(s) given but ${#CAPTURES[@]} capture(s) found in $SOURCE_DIR" >&2
  exit 1
fi

mkdir -p "$IMAGES_DIR"

for index in "${!CAPTURES[@]}"; do
  number="$(printf '%02d' "$((10#${STEPS[$index]}))")"
  target="${STEM}-${number}"
  # A compressor may have re-saved an older capture in another format; remove it so
  # only the new capture is linked.
  for stale in "$IMAGES_DIR/${target}".*; do
    if [ -e "$stale" ] && [ "${stale##*.}" != "png" ]; then
      rm -- "$stale"
    fi
  done
  mv -f -- "$SOURCE_DIR/${CAPTURES[$index]}" "$IMAGES_DIR/${target}.png"
  echo "${IMAGES_DIR#"${PROJECT_ROOT}/"}/${target}.png"
done
