#!/usr/bin/env bash
# Run from repository root with the local MifBlender checkout installed.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
here="$(dirname "$0")"
ids=(024 024-medium 024-high)
cpu=(nice -n 15 taskset -c 1)
"${cpu[@]}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$here/outcrop.py" -- bake
"${cpu[@]}" python "$here/paint.py"
"${cpu[@]}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$here/outcrop.py" -- "${ids[@]}"
"$here/../render-gpu.sh" mif "${ids[@]}"
"${cpu[@]}" python "$here/verify.py" "${ids[@]}"
"${cpu[@]}" python "$here/measure.py"
