#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1 IF_WIDTH=800 IF_SAMPLES=6
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right,roof}
dir=$(dirname "$0")
root=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$root" "$TMPDIR/alpine_asset_akja"
if [[ $# -eq 0 ]]; then set -- 002 002-medium 002-high; fi
blender_job() {
  nice -n 15 taskset -c 3 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 3 python "$dir/akja_paint.py"
blender_job -P "$dir/akja.py" -- "$@"
for key in "$@"; do
  case "$key" in
    002) cap=408;;
    002-medium) cap=612;;
    002-high) cap=816;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$root/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/alpine_asset_akja/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$root/$key.$fmt" --output "$report" --max-triangles "$cap" --require-uv
  done
done
nice -n 15 taskset -c 3 python "$dir/akja_verify.py" "$@"
blender_job -P "$dir/../render.py" -- asset "$@"
