#!/usr/bin/env bash
# Recreate the staged MifBlender drum assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function drum_job() {
    nice -n 15 taskset -c "${DRUM_CORE:-9}" "$@"
}
function drum_blender() {
    drum_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(013 013-medium 013-high)
drum_job python "$source_dir/paint013.py"
drum_blender "$source_dir/build013.py" -- "${tiers[@]}"
drum_job python "$source_dir/check013.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
drum_job python "$source_dir/review013.py"
