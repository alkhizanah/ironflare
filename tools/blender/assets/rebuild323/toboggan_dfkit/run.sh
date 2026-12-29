#!/usr/bin/env bash
# Build all three toboggan tiers and inspect the standard review views.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_WIDTH=800 IF_VIEWS=front,rear,entry,back,left,right IF_SAMPLES=6
dir=tools/blender/assets/rebuild323/toboggan_dfkit
tiers=(038 038-medium 038-high)
nice -n 15 taskset -c "${TOBOGGAN_CORE:-6}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$dir/build.py" -- "${tiers[@]}"
"$dir/../render-gpu.sh" dfkit "${tiers[@]}"
nice -n 15 taskset -c "${TOBOGGAN_CORE:-6}" python "$dir/check.py"
