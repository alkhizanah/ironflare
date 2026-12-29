#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1 IF_WIDTH=800 IF_SAMPLES=6
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right}
dir=$(dirname "$0")
root=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$root" "$TMPDIR/bag_asset"
if [[ $# -eq 0 ]]; then set -- 044 044-medium 044-high; fi
blender_job() {
  nice -n 15 taskset -c 3 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 3 python "$dir/paint.py"
blender_job -P "$dir/bag.py" -- "$@"
for key in "$@"; do
  case "$key" in
    044) cap=180;;
    044-medium) cap=270;;
    044-high) cap=360;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$root/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/bag_asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$root/$key.$fmt" --output "$report" --max-triangles "$cap" --require-uv
  done
done
nice -n 15 taskset -c 3 python "$dir/verify.py" "$@"
"$dir/../render-gpu.sh" asset "$@"
