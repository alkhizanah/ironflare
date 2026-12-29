#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=front,rear,entry,back,left,right IF_WIDTH=800 IF_SAMPLES=6
here="$(dirname "$0")"
if [[ "$#" -eq 0 ]]; then set -- 005 005-medium 005-high; fi
nice -n 15 taskset -c "${MIF_CORE:-6}" python "$here/paint.py"
nice -n 15 taskset -c "${MIF_CORE:-6}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$here/build.py" -- "$@"
if [[ "$#" -eq 3 ]]; then nice -n 15 taskset -c "${MIF_CORE:-6}" python "$here/check.py"; fi
bash "$here/../render-gpu.sh" mif "$@"
