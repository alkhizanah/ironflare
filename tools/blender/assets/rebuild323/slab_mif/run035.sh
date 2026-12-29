#!/usr/bin/env bash
# Recreate the staged MifBlender slab assets and all review views from the repo root.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
source_dir="$(cd "$(dirname "$0")" && pwd)"
function slab_job() {
    nice -n 15 taskset -c "${SLAB_CORE:-1}" "$@"
}
function slab_blender() {
    slab_job blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
tiers=(035 035-medium 035-high)
slab_job python "$source_dir/paint035.py"
slab_blender "$source_dir/build035.py" -- "${tiers[@]}"
slab_job python "$source_dir/check035.py"
"$source_dir/../render-gpu.sh" mif "${tiers[@]}"
slab_job python "$source_dir/review035.py"
