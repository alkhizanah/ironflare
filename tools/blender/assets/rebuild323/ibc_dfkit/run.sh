#!/bin/bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
path=tools/blender/assets/rebuild323
dir="$path"/ibc_dfkit
if [[ $# = 0 ]];then set -- 062 062-medium 062-high;fi
nice -n 15 taskset -c 3 python "$dir/paint.py"
blender_ibc() {
    nice -n 15 taskset -c 3 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$@"
}
blender_ibc "$path"/ibc_dfkit/build.py -- "$@"
"$path"/render-gpu.sh dfkit "$@"
nice -n 15 taskset -c 3 python "$dir/verify.py" "$@"
