#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
prefix=${PREFIX:-$root/zig-out}
out=${BAKE_OUTPUT:-$prefix/bake}/textures
mkdir -p "$out"
jobs=${JOBS:-4}
maps=(desert islands alpine construction japan forest forest_race desert_race)

if [ "${1:-all}" != all ]; then
    maps=("$1")
fi

raw=$(mktemp -d "${TMPDIR:-$HOME/ssd/tmp}/ironflare-ground.XXXXXXXX")
trap 'rm -rf "$raw"' EXIT

bake() {
    local map=$1
    local dir=$raw/$map

    mkdir -p "$dir"
    env DISPLAY="${DISPLAY:-:1}" DF_MAP="$map" DF_TOD=midday DF_LINEUP= DF_NOHUD=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_POST=0 \
        DF_GROUNDGEN="$dir" nice -n 19 "$root/tools/gamelock.sh" timeout "${BAKE_TIMEOUT:-7200}" env HOME="${BAKE_OUTPUT:-$HOME}" "$prefix/bin/ironflare" > "$dir/log.txt" 2>&1 || true

    if [ ! -f "$dir/${map}_lit.rgba" ]; then
        echo "rebake: $map produced no bake, last log lines:"
        tail -5 "$dir/log.txt"

        return 1
    fi

    mv "$dir/${map}_lit.rgba" "$raw/"

    case "$map" in
        desert_race|forest_race)
            if [ ! -f "$dir/${map}_road_lit.rgba" ]; then
                echo "rebake: $map produced no road lightmap, last log lines:"
                tail -5 "$dir/log.txt"

                return 1
            fi

            mv "$dir/${map}_road_lit.rgba" "$raw/"
            ;;
    esac
}

running=0
failed=0
pids=()

for map in "${maps[@]}"; do
    bake "$map" &
    pids+=($!)
    running=$((running + 1))

    if [ $running -ge "$jobs" ]; then
        wait -n || failed=1
        running=$((running - 1))
    fi
done

while [ $running -gt 0 ]; do
    wait -n || failed=1
    running=$((running - 1))
done

[ $failed -eq 0 ] || { echo "rebake: at least one map failed"; exit 1; }

"${PYTHON:-python3}" "$root/tools/rebake.py" "$raw" "$out"
