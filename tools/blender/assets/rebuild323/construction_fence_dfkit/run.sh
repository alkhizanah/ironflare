#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
construction_fence="$path"/construction_fence_dfkit
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$construction_fence"/build.py -- 055 055-medium 055-high
nice -n 15 taskset -c 2 python "$construction_fence"/check.py
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$construction_fence"/verify_blends.py
"$path"/render-gpu.sh dfkit 055 055-medium 055-high
nice -n 15 taskset -c 2 python "$construction_fence"/patches.py
