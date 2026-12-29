#!/usr/bin/env bash
# Build all three ibc tiers and inspect the standard review views.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_WIDTH=800 IF_VIEWS=front,rear,entry,back,left,right IF_SAMPLES=6
dir=tools/blender/assets/rebuild323/ibc_studio
tiers=(062 062-medium 062-high)
nice -n 15 taskset -c "${IBC_CORE:-6}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$dir/build.py" -- "${tiers[@]}"
"$dir/../render-gpu.sh" studio "${tiers[@]}"
nice -n 15 taskset -c "${IBC_CORE:-6}" python "$dir/check.py"
