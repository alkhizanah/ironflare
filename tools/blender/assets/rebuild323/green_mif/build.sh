#!/bin/bash
# From repository root, supply padded IDs or leave empty for the whole set.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
src=tools/blender/assets/rebuild323/green_mif
if [ "$#" = 0 ]; then set -- 106 209 208 224 204 242 246 098 115 133 139; fi
mkdir -p "$TMPDIR/green_mif"
nice -n 12 taskset -c 9 python "$src/pigments.py" "$@"
nice -n 12 taskset -c 9 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/flora.py" -- "$@"
nice -n 12 taskset -c 9 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/../render.py" -- mif "$@"
