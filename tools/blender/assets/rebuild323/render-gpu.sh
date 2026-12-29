#!/usr/bin/env bash
# From the repo root: render-gpu.sh METHOD NNN [NNN-medium NNN-high]
# Acquire the slot before starting Blender, so idle workers consume no VRAM.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 DF_MUTE=1 PYTHONDONTWRITEBYTECODE=1
export IF_HIP=1 IF_WIDTH="${IF_WIDTH:-800}" IF_VIEWS="${IF_VIEWS:-front,rear,entry,back,left,right}"
exec flock "$TMPDIR/ironflare-rebuild323-hip.lock" nice -n 13 blender -b -t 4 --factory-startup --python-exit-code 1 -P "$(dirname "$0")/render.py" -- "$@"
