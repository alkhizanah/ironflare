#!/bin/bash
# Run from the repository root, optionally passing one or more tier names.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
src=tools/blender/assets/rebuild323/larch_mif
if [[ $# -eq 0 ]]; then set -- 019 019-medium 019-high; fi
nice -n 15 taskset -c 5 python "$src/paint.py"
nice -n 15 taskset -c 5 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/larch.py" -- "$@"
"$src/../render-gpu.sh" mif "$@"
