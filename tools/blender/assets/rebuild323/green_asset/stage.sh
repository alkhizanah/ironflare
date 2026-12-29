#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
base=tools/blender/assets/rebuild323
out=$HOME/ssd/ironflare/rebuild323
audit=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio/scripts/audit_blender_asset.py
runner=(nice -n 12 taskset -c 11)
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$base/green_asset/paint.py" $1
shift
"${blender[@]}" -P "$base/green_asset/build.py" -- "$@"
for id do
    cap=$(python -c "import json; print(json.load(open('$out/spec.json'))['$id']['cap'])")
    report="$out/asset/$id.audit.json"
    if [[ -e "$report" ]]; then mv "$report" "$TMPDIR/green_asset323/$id.$(date +%s).audit.json"; fi
    "${blender[@]}" -P "$audit" -- --input "$out/asset/$id.blend" --output "$report" --max-triangles "$cap" --require-uv
done
"${blender[@]}" -P "$base/render.py" -- asset "$@"
