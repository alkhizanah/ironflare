#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
here="$(dirname "$0")"
nice -n 12 taskset -c 5 python "$here/paint.py" "$@"
nice -n 12 taskset -c 5 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$here/build.py" -- "$@"
nice -n 12 taskset -c 5 blender -b -t 1 --factory-startup --python-exit-code 1 -P "$here/../render.py" -- mif "$@"
