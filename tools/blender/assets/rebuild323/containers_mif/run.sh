#!/usr/bin/env bash
# Run from the repository root. The same two albedo atlases are packed into each tier.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
src="$(dirname "$0")"
cpu=(nice -n 15 taskset -c "${IF_CPU:-6}")
"${cpu[@]}" python3 "$src/paint.py"
stems=(047{,-medium,-high} 048{,-medium,-high} 049{,-medium,-high})
"${cpu[@]}" blender -b -t 1 --factory-startup --python-exit-code 1 -P "$src/build.py" -- "${stems[@]}"
export IF_WIDTH=800 IF_VIEWS=front,rear,entry,back,left,right IF_SAMPLES=6
for key in 047 048 049; do
    "$src/../render-gpu.sh" mif "$key" "$key-medium" "$key-high"
done
"${cpu[@]}" python3 "$src/check.py"
"${cpu[@]}" python3 "$src/measure.py"
