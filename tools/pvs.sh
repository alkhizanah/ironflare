#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
prefix=${1:-"$root/zig-out"}
out="$root/src/client/assets/pvs"
maps=(desert islands alpine construction japan forest neon forest_race desert_race neon_race battle_island battle_volcano)
if [ "$#" -gt 1 ]; then
    maps=("${@:2}")
fi

stage=$(mktemp -d "${TMPDIR:-$HOME/ssd/tmp}/ironflare-pvs.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
export DF_MUTE=1 DF_HIDDEN=1 DF_TEST=1 DF_WIN=640x360
for map in "${maps[@]}"; do
    DF_MAP="$map" DF_PVSGEN="$stage" nice -n 19 "$root/tools/gamelock.sh" "$prefix/bin/ironflare"
    test -s "$stage/$map.bin"

    # World and per-instance visibility have separate layout fingerprints.
    if [[ $map == japan || $map == desert || $map == islands || -f "$out/$map.props" ]]; then
        DF_MAP="$map" DF_SEENGEN="$stage" nice -n 19 "$root/tools/gamelock.sh" "$prefix/bin/ironflare"
        test -s "$stage/$map.props"
    fi
done

cp "$stage"/* "$out/"
