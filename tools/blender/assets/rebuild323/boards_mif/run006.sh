#!/usr/bin/env bash
# Recreate the staged MifBlender boards assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
source_dir="$(cd "$(dirname "$0")" && pwd)"
function boards_job() {
    nice -n 15 taskset -c "${BOARDS_CORE:-10}" "$@"
}
function boards_blender() {
    boards_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(006 006-medium 006-high)
boards_job python "$source_dir/paint006.py"
boards_blender "$source_dir/build006.py" -- "${tiers[@]}"
boards_job python "$source_dir/check006.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
