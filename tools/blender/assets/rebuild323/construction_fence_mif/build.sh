#!/bin/bash
# Rebuild a packed Mif scene and GLB for one tier or the complete set.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
src=tools/blender/assets/rebuild323/construction_fence_mif
if [[ $# -eq 0 ]]; then set -- 055 055-medium 055-high; fi
nice -n 15 taskset -c 1 python "$src/paint.py"
nice -n 15 taskset -c 1 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/fence.py" -- "$@"
"$src/../render-gpu.sh" mif "$@"
