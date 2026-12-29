#!/usr/bin/env bash
# Recreate the staged MifBlender cairn assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
source_dir="$(cd "$(dirname "$0")" && pwd)"
function cairn_job() {
    nice -n 15 taskset -c "${CAIRN_CORE:-10}" "$@"
}
function cairn_blender() {
    cairn_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(009 009-medium 009-high)
cairn_job python "$source_dir/paint009.py"
cairn_blender "$source_dir/build009.py" -- "${tiers[@]}"
cairn_job python "$source_dir/check009.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
