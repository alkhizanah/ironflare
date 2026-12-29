#!/usr/bin/env bash
# Run from the Ironflare root, optionally selecting a subset of 008 008-medium 008-high.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=${IF_WIDTH:-800} IF_SAMPLES=${IF_SAMPLES:-6}
dir=$(dirname "$0")
out=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$out" "$TMPDIR/cabin_asset"
if [[ $# -eq 0 ]]; then set -- 008 008-medium 008-high; fi
blender_job() {
  nice -n 15 taskset -c 4 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 4 python "$dir/cabin.py" "$@"
blender_job -P "$dir/pack008.py" -- "$@"
for key in "$@"; do
  case "$key" in
    008) cap=3904;;
    008-medium) cap=5856;;
    008-high) cap=7808;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$out/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/cabin_asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$key.$fmt" \
      --output "$report" --max-triangles "$cap" --require-uv
  done
done
nice -n 15 taskset -c 4 python "$dir/check008.py" "$@"
"$dir/../render-gpu.sh" asset "$@"
