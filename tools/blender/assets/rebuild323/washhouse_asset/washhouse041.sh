#!/usr/bin/env bash
# From project root, run "bash tools/blender/assets/rebuild323/washhouse_asset/washhouse041.sh".
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6 IF_HIP=0
out=$HOME/ssd/ironflare/rebuild323/asset
dir=$(dirname "$0")
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$out" "$TMPDIR/washhouse_asset323"
if [[ $# -eq 0 ]]; then set -- 041 041-medium 041-high; fi
runner=(nice -n 15 taskset -c 3)
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$dir/washhouse041_art.py"
"${blender[@]}" -P "$dir/washhouse041.py" -- "$@"
for id do
    case "$id" in 041) cap=2300;; 041-medium) cap=3453;; 041-high) cap=4604;; *) exit 2;; esac
    for fmt in blend glb; do
        report="$out/$id.$fmt.audit.json"
        if [[ -e "$report" ]]; then mv "$report" "$TMPDIR/washhouse_asset323/$id.$fmt.$(date +%s).audit.json"; fi
        "${blender[@]}" -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$id.$fmt" \
          --output "$report" --max-triangles "$cap" --require-uv
    done
done
"$dir/../render-gpu.sh" asset "$@"
"${blender[@]}" -P "$dir/washhouse041_roundtrip.py" -- "$@"
"${runner[@]}" python -B "$dir/washhouse041_check.py" "$@"
