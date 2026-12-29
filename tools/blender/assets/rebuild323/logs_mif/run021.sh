#!/usr/bin/env bash
# Recreate the staged MifBlender logs assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function logs_job() {
    nice -n 15 taskset -c "${LOGS_CORE:-0}" "$@"
}
function logs_blender() {
    logs_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(021 021-medium 021-high)
logs_job python "$source_dir/paint021.py"
logs_blender "$source_dir/build021.py" -- "${tiers[@]}"
logs_job python "$source_dir/check021.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
logs_job python "$source_dir/review021.py"
