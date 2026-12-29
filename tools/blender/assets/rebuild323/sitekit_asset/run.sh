#!/usr/bin/env bash
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1 IF_WIDTH=800 IF_SAMPLES=6
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right}
dir=$(dirname "$0")
out=/home/siduck/ssd/ironflare/rebuild323/asset
scratch="$TMPDIR/sitekit_asset"
mkdir -p "$scratch"
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
cpu=(nice -n 15 taskset -c 6)
blender_job() {
  "${cpu[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1 "$@"
}
id=$1
case "$id" in
  062) base=468;; 063) base=1338;; 064) base=726;;
  074) base=704;; 075) base=910;; 076) base=144;; *) exit 2;;
esac
if [[ $# -eq 1 && -z "${PILOT:-}" ]]; then set -- "$id" "$id-medium" "$id-high"; fi
"${cpu[@]}" python "$dir/paint.py" "$id"
blender_job -P "$dir/build.py" -- "$@"
if [[ -z "${PILOT:-}" ]]; then
  blender_job -P "$dir/check_source.py" -- "$@"
  for key in "$@"; do
    case "$key" in
      "$id") cap=$base;; "$id-medium") cap=$((base*3/2));; "$id-high") cap=$((base*2));;
    esac
    for fmt in blend glb; do
      report="$out/$key.$fmt.audit.json"
      if [[ -e $report ]]; then mv "$report" "$scratch/$key.$fmt.$(date +%s).audit.json"; fi
      blender_job -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$key.$fmt" --output "$report" --max-triangles "$cap" --require-uv
    done
  done
fi
"$dir/../render-gpu.sh" asset "$@"
if [[ -z "${PILOT:-}" ]]; then "${cpu[@]}" python "$dir/check.py" "$id"; fi
