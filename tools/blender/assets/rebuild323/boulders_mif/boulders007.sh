#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
src=tools/blender/assets/rebuild323/boulders_mif
if [[ $# -eq 0 ]]; then set -- 007 007-medium 007-high; fi
nice -n 15 taskset -c 8 python "$src/minerals.py"
nice -n 15 taskset -c 8 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/outcrop.py" -- "$@"
tools/blender/assets/rebuild323/render-gpu.sh mif "$@"
