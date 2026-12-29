#!/usr/bin/env bash
# Recreate the staged MifBlender mast assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
source_dir="$(cd "$(dirname "$0")" && pwd)"
function mast_job() {
    nice -n 15 taskset -c "${MAST_CORE:-5}" "$@"
}
function mast_blender() {
    mast_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(023 023-medium 023-high)
mast_job python "$source_dir/paint023.py"
mast_blender "$source_dir/build023.py" -- "${tiers[@]}"
mast_job python "$source_dir/check023.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
