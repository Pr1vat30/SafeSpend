#!/bin/sh
# Rigenera SVG e PNG delle figure del RAD. Richiede python3 e rsvg-convert.
set -e
cd "$(dirname "$0")"
run() { # nome comando...
  n=$1; shift
  [ -n "$ONLY" ] && [ "$n" != "$ONLY" ] && return 0
  (cd src && "$@" "../svg/$n.svg")
  rsvg-convert -z 2.5 "svg/$n.svg" -o "png/$n.png"
  echo "$n"
}
ONLY=$1
for f in spec/SD_*.puml; do n=$(basename "$f" .puml); run "$n" python3 seqdiag.py "../$f"; done
for f in spec/AD_*.puml; do n=$(basename "$f" .puml); run "$n" python3 actdiag.py "../$f"; done
for f in $(ls src/fig_*.py 2>/dev/null); do n=$(basename "$f" .py); n=${n#fig_}; run "$n" python3 "fig_$n.py"; done
