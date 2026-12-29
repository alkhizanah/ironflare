#!/usr/bin/env bash
# Example: bash tools/blender/assets/rebuild323/scaffolding_dfkit/run.sh 074
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6
out=$HOME/ssd/ironflare/rebuild323/dfkit
dir=$(dirname "$0")
mkdir -p "$out" "$TMPDIR/scaffolding323"
id=$1
if [[ $# == 1 ]]; then set -- "$id" "$id-medium" "$id-high"; else shift; fi
runner=(nice -n 15 taskset -c 3)
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$dir/paint$id.py"
"${blender[@]}" -P "$dir/build.py" -- "$@"
"${blender[@]}" -P "$dir/roundtrip.py" -- "$@"
"${runner[@]}" python -B "$dir/verify.py" "$@"
if [[ "${BUILD_ONLY:-0}" == 1 ]]; then exit 0; fi
"$dir/../render-gpu.sh" dfkit "$@"
"${runner[@]}" python -B "$dir/verify.py" "$@" --review | tee "$out/$id.review.txt"
