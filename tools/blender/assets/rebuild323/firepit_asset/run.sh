#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1 IF_WIDTH=800 IF_SAMPLES=6
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right}
dir=$(dirname "$0")
root=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$root" "$TMPDIR/firepit_asset"
if [[ $# -eq 0 ]]; then set -- 016 016-medium 016-high; fi
blender_job() {
  nice -n 15 taskset -c 7 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 7 python "$dir/paint.py"
blender_job -P "$dir/firepit.py" -- "$@"
for key in "$@"; do
  case "$key" in
    016) cap=1115;;
    016-medium) cap=1672;;
    016-high) cap=2230;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$root/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/firepit_asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$root/$key.$fmt" --output "$report" --max-triangles "$cap" --require-uv
  done
done
nice -n 15 taskset -c 7 python "$dir/verify.py" "$@"
"$dir/../render-gpu.sh" asset "$@"
