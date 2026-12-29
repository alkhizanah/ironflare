#!/usr/bin/env bash
# Recreate the staged MifBlender patrol assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function patrol_job() {
    nice -n 15 taskset -c "${PATROL_CORE:-1}" "$@"
}
function patrol_blender() {
    patrol_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(025 025-medium 025-high)
patrol_job python "$source_dir/paint025.py"
patrol_blender "$source_dir/build025.py" -- "${tiers[@]}"
patrol_job python "$source_dir/check025.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
patrol_job python "$source_dir/review025.py"
