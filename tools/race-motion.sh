#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    echo "usage: tools/race-motion.sh <ironflare executable> <output directory>" >&2
    exit 2
fi

binary=$(realpath "$1")
if [[ ! -x "$binary" || ! -f "$binary" ]]; then
    echo "Expected an executable game at $binary" >&2
    exit 2
fi
mkdir -p "$2"
out=$(mktemp -d "$(realpath "$2")/race-motion.XXXXXX")
cd "$(dirname "$0")/.."
display=()
if [[ -z ${DISPLAY:-} ]]; then
    display=(xvfb-run -a)
fi

script='p0.5@21@-3.6@34,x1.4,p4@132@3.6@36,p8@220@0@32,k8.5@0.75@0.65'
echo "Replay logs: $out"
printf 'render_hz\ttarget_time_s\tframe_time_s\tforward_m_s\tyaw_rad\tyaw_rate_rad_s\n' > "$out/handling.tsv"
for rate in 30 45 60 90 120 144; do
    step=$(awk -v rate="$rate" 'BEGIN {printf "%.10f", 1/rate}')
    count=$((13 * rate))
    log="$out/$rate.log"
    tools/gamelock.sh "${display[@]}" env DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 \
        DF_NOBRAWL=1 DF_MAP=forest_race DF_RACE_CAR=0 DF_WIN=480x218 DF_STEP="$step" \
        DF_DRIVEKEYS=999,0 DF_DRIVELOG="0,$count" DF_RUSHLOG=1 DF_NITRO="$script" \
        timeout 120s "$binary" > "$log" 2>&1 || { tail -20 "$log" >&2; exit 1; }

    awk -v count="$count" -v rate="$rate" '
        $1 == "DRV" {
            frames++
            for (t = 9; t <= 12; t++) {
                gap = $5 - t
                if (gap < 0) gap = -gap
                if (!(t in nearest) || gap < nearest[t]) {
                    nearest[t] = gap
                    sample[t] = $5 "\t" $6 "\t" $8 "\t" $10
                }
            }
        }
        END {
            if (frames != count) {
                print "Expected " count " drive frames at " rate " Hz, got " frames > "/dev/stderr"
                exit 1
            }
            for (t = 9; t <= 12; t++) print rate "\t" t "\t" sample[t]
        }' "$log" >> "$out/handling.tsv"

    events="$out/$rate.events"
    awk '$1 == "RUSH" && $4 == "from=10" && ($3 == "launch" || $3 == "spin" || $3 == "land") {
        print
        hits[$3]++
    } END {exit !(hits["launch"] == 2 && hits["spin"] == 1 && hits["land"] == 2)}' "$log" > "$events" || {
        echo "Incomplete stunt sequence at $rate Hz. See $log" >&2
        exit 1
    }
    if [[ $rate != 30 ]]; then
        diff -u "$out/30.events" "$events"
    fi
done
cat "$out/30.events"
echo "All six render rates produced the same stunt events."
