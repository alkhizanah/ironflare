#!/usr/bin/env bash
here=$(cd "$(dirname "$0")" && pwd)
for i in $(seq 1 120); do a=$(free -m | awk '/Mem/{print $7}'); [ $a -gt 4000 ] && break; sleep 30; done
cd /home/siduck/ssd/bike18
out=${OUT:-/home/siduck/ssd/bike18/full/nightrod}
env BIKE=nightrod BIKE_LENGTH=2.38 TYRE=caucho AXLES="-0.8638,0.3319,0.3262;0.8264,0.3303,0.3303" ISLAND_HALF=0.12 WHEEL_REACH=1.04 LAMP=vidrio BAKE_THREADS=6 \
  FORK=axis FORK_HEAD="0.40,0.95" FORK_RAKE=0.593 FORK_NEAR=pasta FORK_GUARD=0.45,0.76 FORK_HUB=0.95 "$@" \
  nice -n 10 blender -b --factory-startup --python "$here/bikeprep.py" -- ~/ai/models/picks/bikes/18-night-rod/src/scene.gltf $out > ${LOG:-prep.log} 2>&1
grep -E "^SPLIT |FORK|SOURCE|ERROR metres|AXLES|ISLAND|RING|SPLITMAT|Traceback|Error" ${LOG:-prep.log} | cut -c1-600
