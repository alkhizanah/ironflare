#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
blender_boards() {
    nice -n 15 taskset -c 11 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
blender_boards "$path"/boards_dfkit/build.py -- "$@"
blender_boards "$path"/render.py -- dfkit "$@"
