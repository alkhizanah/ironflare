#!/usr/bin/env bash
# From project root, run "bash tools/blender/assets/rebuild323/patrol_asset/patrol025.sh".
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
out=$HOME/ssd/ironflare/rebuild323/asset
dir=$(dirname "$0")
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$out" "$TMPDIR/patrol_asset323"
if [[ $# -eq 0 ]]; then set -- 025 025-medium 025-high; fi
runner=(nice -n 15 taskset -c 3)
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$dir/patrol025_art.py"
"${blender[@]}" -P "$dir/patrol025.py" -- "$@"
for id do
    case "$id" in 025) cap=1439;; 025-medium) cap=2158;; 025-high) cap=2878;; *) exit 2;; esac
    for fmt in blend glb; do
        report="$out/$id.$fmt.audit.json"
        if [[ -e "$report" ]]; then mv "$report" "$TMPDIR/patrol_asset323/$id.$fmt.$(date +%s).audit.json"; fi
        "${blender[@]}" -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$id.$fmt" \
          --output "$report" --max-triangles "$cap" --require-uv
    done
done
"$dir/../render-gpu.sh" asset "$@"
"${blender[@]}" -P "$dir/patrol025_roundtrip.py" -- "$@"
"${runner[@]}" python -B "$dir/patrol025_check.py" "$@"
