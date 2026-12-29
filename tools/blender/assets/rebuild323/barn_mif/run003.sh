#!/usr/bin/env bash
# Recreate the staged MifBlender barn assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function barn_job() {
    nice -n 15 taskset -c "${BARN_CORE:-10}" "$@"
}
function barn_blender() {
    barn_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(003 003-medium 003-high)
barn_job python "$source_dir/paint003.py"
barn_blender "$source_dir/build003.py" -- "${tiers[@]}"
barn_job python "$source_dir/check003.py"
barn_blender "$source_dir/../render.py" -- mif "${tiers[@]}"
