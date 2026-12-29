#!/usr/bin/env bash
# Run from the Ironflare repository root. With no arguments this rebuilds all three A-frame tiers.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right}
dir=$(dirname "$0")
root=/home/siduck/ssd/ironflare/rebuild323
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$root/asset" "$TMPDIR/alpine_asset"
if [[ $# -eq 0 ]]; then set -- 001 001-medium 001-high; fi
blender_job() {
  nice -n 12 taskset -c 6,7 blender -b -t 2 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 12 taskset -c 6,7 python "$dir/paint.py"
blender_job -P "$dir/build.py" -- "$@"
for key in "$@"; do
  case "$key" in
    001) cap=887;;
    001-medium) cap=1387;;
    001-high) cap=1850;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$root/asset/alpine_asset_$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/alpine_asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$root/asset/$key.$fmt" \
      --output "$report" --max-triangles "$cap" --require-uv
  done
done
"$dir/../render-gpu.sh" asset "$@"
