#!/usr/bin/env bash
# Recreate the staged MifBlender fence assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
source_dir="$(cd "$(dirname "$0")" && pwd)"
function fence_job() {
    nice -n 15 taskset -c "${FENCE_CORE:-5}" "$@"
}
function fence_blender() {
    fence_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(014 014-medium 014-high)
fence_job python "$source_dir/paint014.py"
fence_blender "$source_dir/build014.py" -- "${tiers[@]}"
fence_job python "$source_dir/check014.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
