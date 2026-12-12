#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
recipe="$root/tools/blender/assets/night_market"
export ATLAS="${ATLAS:-$HOME/.cache/df-patches/night-market/atlases}"
export OUT="${OUT:-$root/src/client/assets/props/night_market}"
export BPYLIB="${BPYLIB:-$HOME/.cache/battle/bpylib}"

python3 "$recipe/atlas.py" "$ATLAS"
nice -n 19 "$root/tools/blenderlock.sh" blender -b -t 2 --factory-startup \
    --python-exit-code 1 --python "$recipe/build.py"
ETC_MAX="${ETC_MAX:-512}" python3 "$root/tools/etcpack.py" "$OUT"
du -sh "$OUT"
