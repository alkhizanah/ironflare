#!/bin/bash
# From the repository root. An optional list of tier IDs limits a draft run.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right,roof} IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
src=tools/blender/assets/rebuild323/green_mif
if [[ $# -eq 0 ]]; then set -- 106 106-medium 106-high; fi
nice -n 15 taskset -c 6 python "$src/fern106_paint.py"
nice -n 15 taskset -c 6 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/fern106.py" -- "$@"
nice -n 15 taskset -c 6 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/../render.py" -- mif "$@"
