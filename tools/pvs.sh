#!/usr/bin/env bash
set -eu

prefix=${1:-zig-out}
out=src/client/assets/pvs
maps=(desert islands alpine construction japan forest lab forest_race
      desert_race islands_race alpine_race construction_race japan_race lab_race)

for map in "${maps[@]}"; do
    DF_MAP="$map" DF_MUTE=1 DF_PVSGEN="$out" "$prefix/bin/ironflare"
done
