#!/usr/bin/env bash
# Recreate the staged MifBlender firepit assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function firepit_job() {
    nice -n 15 taskset -c "${FIREPIT_CORE:-4}" "$@"
}
function firepit_blender() {
    firepit_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(016 016-medium 016-high)
firepit_job python "$source_dir/paint016.py"
firepit_blender "$source_dir/build016.py" -- "${tiers[@]}"
firepit_job python "$source_dir/check016.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
firepit_job python "$source_dir/review016.py"
