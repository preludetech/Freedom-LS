#!/bin/sh
# config_value.sh <key>
# Prints the value of the `- <key>: <value>` bullet in .claude/fls-dev/config.md, read from the
# current directory. Prints nothing when the file or the key is absent, or the value is blank.
set -eu

key="${1:?usage: config_value.sh <key>}"
config=".claude/fls-dev/config.md"

if [ -f "$config" ]; then
    sed -n "s/^- $key:[[:space:]]*//p" "$config" | sed 's/[[:space:]]*$//' | head -n 1
fi
