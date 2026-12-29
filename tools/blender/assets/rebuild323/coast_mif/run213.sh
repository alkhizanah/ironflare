#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=1
here="$(dirname "$0")"
if [[ "$#" -eq 0 ]]; then set -- 213 213-medium 213-high; fi
nice -n 15 taskset -c 5 python "$here/paint213.py"
nice -n 15 taskset -c 5 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 -P "$here/house213.py" -- "$@"
bash "$here/../render-gpu.sh" mif "$@"
if [[ "$*" == '213 213-medium 213-high' ]]; then
    nice -n 15 taskset -c 5 python "$here/check213.py"
fi
