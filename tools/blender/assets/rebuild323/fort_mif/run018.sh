#!/usr/bin/env bash
# Recreate the staged MifBlender fort assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
source_dir="$(cd "$(dirname "$0")" && pwd)"
function fort_job() {
    nice -n 15 taskset -c "${FORT_CORE:-1}" "$@"
}
function fort_blender() {
    fort_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(018 018-medium 018-high)
fort_job python "$source_dir/paint018.py"
fort_blender "$source_dir/build018.py" -- "${tiers[@]}"
fort_job python "$source_dir/check018.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
