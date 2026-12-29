#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
pedbar="$path"/pedbar_dfkit
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$pedbar"/build.py -- 067 067-medium 067-high
nice -n 15 taskset -c 2 python "$pedbar"/check.py
nice -n 15 taskset -c 2 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$pedbar"/verify_blends.py
"$path"/render-gpu.sh dfkit 067 067-medium 067-high
nice -n 15 taskset -c 2 python "$pedbar"/patches.py
