#!/bin/sh
# Rigenera SVG e PNG (3x) di tutte le figure dell'SDD. Richiede python3 e rsvg-convert.
set -e
cd "$(dirname "$0")"
mkdir -p svg png
for f in src/fig*.py; do
  n=$(basename "$f" .py)
  [ -n "$1" ] && [ "$n" != "$1" ] && continue
  (cd src && python3 "$(basename "$f")" "../svg/$n.svg")
  rsvg-convert -z 3 "svg/$n.svg" -o "png/$n.png"
  echo "$n"
done
