#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
blender_mast() {
    nice -n 15 taskset -c 6 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
blender_mast "$path"/mast_dfkit/build.py -- "$@"
"$path"/render-gpu.sh dfkit "$@"
