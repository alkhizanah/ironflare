#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
spruce="$path"/spruce_dfkit
nice -n 15 taskset -c 2 python "$spruce"/sprays.py
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$spruce"/build.py -- 036 036-medium 036-high
nice -n 15 taskset -c 2 python "$spruce"/check.py
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$spruce"/verify_blends.py
"$path"/render-gpu.sh dfkit 036 036-medium 036-high
nice -n 15 taskset -c 2 python "$spruce"/patches.py
