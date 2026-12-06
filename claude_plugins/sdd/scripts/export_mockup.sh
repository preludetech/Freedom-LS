#!/usr/bin/env bash
# Export a mockup built with drawio_mockup.py.
#
#   export_mockup.sh <source.drawio> <output.drawio.svg>
#
# Writes <output.drawio.svg> (light theme, diagram embedded so draw.io can edit it) and a PNG
# preview beside the source, <source>.png, to Read and check. Both paths must sit under the
# home directory: the snap build of drawio cannot write to /tmp.
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: $0 <source.drawio> <output.drawio.svg>" >&2
    exit 64
fi
src=$1
out=$2
preview="${src%.drawio}.png"

quiet() { grep -v -e inotify -e atk-bridge -e '^$' || true; }

drawio -x -f svg -e -u --theme light --embed-svg-fonts false -b 20 -o "$out" "$src" 2>&1 | quiet
drawio -x -f png --theme light -b 20 -o "$preview" "$src" 2>&1 | quiet
test -s "$out" && test -s "$preview"
# end the file with a newline, as end-of-file linters expect
[[ -z $(tail -c 1 "$out") ]] || printf '\n' >> "$out"
echo "svg: $out"
echo "preview: $preview"
