#!/usr/bin/env bash
# Run from the Ironflare root, optionally selecting a subset of 068 068-medium 068-high.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=${IF_WIDTH:-800} IF_SAMPLES=${IF_SAMPLES:-6}
dir=$(dirname "$0")
out=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$out" "$TMPDIR/pilewall_asset"
if [[ $# -eq 0 ]]; then set -- 068 068-medium 068-high; fi
blender_job() {
  nice -n 15 taskset -c 7 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 7 python "$dir/pilewall.py" "$@"
blender_job -P "$dir/pack068.py" -- "$@"
for key in "$@"; do
  case "$key" in
    068) cap=1060;;
    068-medium) cap=1590;;
    068-high) cap=2120;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$out/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/pilewall_asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$key.$fmt" \
      --output "$report" --max-triangles "$cap" --require-uv
  done
done
nice -n 15 taskset -c 7 python "$dir/check068.py" "$@"

if [[ ${IF_PACK_ONLY:-0} == 1 ]]; then exit 0; fi
"$dir/../render-gpu.sh" asset "$@"
nice -n 15 taskset -c 7 python "$dir/compare068.py" "$@"
