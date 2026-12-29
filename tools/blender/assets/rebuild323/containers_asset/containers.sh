#!/usr/bin/env bash
# From project root, run "bash tools/blender/assets/rebuild323/containers_asset/containers.sh".
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6
out=$HOME/ssd/ironflare/rebuild323/asset
dir=$(dirname "$0")
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$out" "$TMPDIR/containers_asset323"
if [[ $# -eq 0 ]]; then set -- 047 047-medium 047-high 048 048-medium 048-high 049 049-medium 049-high; fi
runner=(nice -n 15 taskset -c 3)
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$dir/coatings.py" "$@"
"${blender[@]}" -P "$dir/containers.py" -- "$@"
for id do
    case "$id" in 04[789]) cap=902;; 04[789]-medium) cap=1353;; 04[789]-high) cap=1804;; *) exit 2;; esac
    for fmt in blend glb; do
        report="$out/$id.$fmt.audit.json"
        if [[ -e "$report" ]]; then mv "$report" "$TMPDIR/containers_asset323/$id.$fmt.$(date +%s).audit.json"; fi
        "${blender[@]}" -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$id.$fmt" \
          --output "$report" --max-triangles "$cap" --require-uv
    done
done
"${blender[@]}" -P "$dir/roundtrip.py" -- "$@"
"${runner[@]}" python -B "$dir/verify.py" "$@"
"$dir/../render-gpu.sh" asset "$@"
"${runner[@]}" python -B "$dir/verify.py" "$@" --review
