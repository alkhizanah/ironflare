#!/usr/bin/env bash
# From the project root, build and verify the three standalone sandbags models.
set -euo pipefail
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6
dir=$(dirname "$0")
root=/home/siduck/ssd/ironflare/rebuild323/asset
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
mkdir -p "$root" "$TMPDIR/if-sandbags073-asset"
if [[ $# -eq 0 ]]; then set -- 073 073-medium 073-high; fi
blender_job() {
  nice -n 15 taskset -c 7 blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
nice -n 15 taskset -c 7 python -B "$dir/paint.py"
blender_job -P "$dir/build.py" -- "$@"
for key in "$@"; do
  case "$key" in
    073) cap=1216;;
    073-medium) cap=1824;;
    073-high) cap=2432;;
    *) exit 2;;
  esac
  for fmt in blend glb; do
    report="$root/$key.$fmt.audit.json"
    if [[ -e $report ]]; then mv "$report" "$TMPDIR/if-sandbags073-asset/$key.$fmt.$(date +%s).audit.json"; fi
    blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$root/$key.$fmt" \
      --output "$report" --max-triangles "$cap" --require-uv
  done
done
if [[ ${IF_PRECHECK:-0} == 1 ]]; then export SKIP_RENDERS=1; else "$dir/../render-gpu.sh" asset "$@"; fi
nice -n 15 taskset -c 7 python -B "$dir/verify.py" "$@"
