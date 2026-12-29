#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6
here=$(dirname "$0")
if [[ $# == 0 ]]; then set -- 073 073-medium 073-high; fi
run=(nice -n 15 taskset -c 5)
"${run[@]}" python -B "$here/paint.py"
"${run[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 -P "$here/build.py" -- "$@"
bash "$here/../render-gpu.sh" dfkit "$@"
if [[ $# == 3 ]]; then "${run[@]}" python -B "$here/check.py"; fi
