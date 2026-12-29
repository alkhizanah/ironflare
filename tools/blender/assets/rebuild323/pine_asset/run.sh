#!/usr/bin/env bash
# Run from the Ironflare root. Optional tier arguments limit exploratory passes.
set -eu
export TMPDIR=/home/siduck/ssd/tmp OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DF_MUTE=1
export IF_VIEWS=${IF_VIEWS:-front,rear,entry,back,left,right} IF_WIDTH=800 IF_SAMPLES=6
here=$(dirname "$0")
studio=zig-out/environment-review/studio-trials/asset/repo/codex/blender-asset-studio
out=$HOME/ssd/ironflare/rebuild323/asset
job=$TMPDIR/if-pine027-asset
mkdir -p "$job" "$out"
if [[ $# == 0 ]]; then set -- 027 027-medium 027-high; fi
runner=(nice -n 15 taskset -c "${IF_CPU:-4}")
blender=("${runner[@]}" blender -b -t 1 --factory-startup --disable-autoexec --python-exit-code 1)
"${runner[@]}" python -B "$here/paint.py"
"${blender[@]}" -P "$here/build.py" -- "$@"
if [[ $# == 3 ]]; then
    for name do
        case "$name" in 027) cap=3856;; 027-medium) cap=5784;; 027-high) cap=7712;; *) exit 2;; esac
        for kind in blend glb; do
            report="$out/$name.$kind.audit.json"
            if [[ -e "$report" ]]; then mv -- "$report" "$job/$(date +%s%N)-$name.$kind.audit.json"; fi
            "${blender[@]}" -P "$studio/scripts/audit_blender_asset.py" -- --input "$out/$name.$kind" \
                --output "$report" --max-triangles "$cap" --max-materials 1 --max-texture-edge 2048 --require-uv
        done
    done
    "${runner[@]}" python -B "$here/check.py" --geometry
fi
bash "$here/../render-gpu.sh" asset "$@"
if [[ $# == 3 ]]; then "${runner[@]}" python -B "$here/check.py"; fi
