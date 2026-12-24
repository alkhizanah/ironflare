#!/bin/bash
set -e
if [ $# -lt 2 ]; then
	echo "usage: rebuild.sh <input folder> <output folder> [names]" >&2
	echo "  input holds <name>.glb, <name>.phone.glb, <name>.fit and <name>.mask.png" >&2
	echo "  env: JOBS (3), CARDS=0 skips the far pictures, LODS=0 skips the meshes, WORK, BLENDER, RIG" >&2
	exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
input=$(realpath "$1")
mkdir -p "$2"
out=$(realpath "$2")
shift 2
names=${*:-mint_cyclist olive_sentinel desert_outlaw blue_summit echo havoc abyss tundra thorn dune}
export TMPDIR=${TMPDIR:-$HOME/ssd/tmp} OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

if [ "${LODS:-1}" = 1 ]; then
	printf '%s\n' $names | xargs -P "${JOBS:-3}" -I{} nice uv run -q --with scipy --with numpy --with pillow python3 "$here/fitlod.py" "$input" "$out" {}
fi

if [ "${CARDS:-1}" = 1 ]; then
	posed=${WORK:-$HOME/ssd/tmp/cards}
	mkdir -p "$posed/input"

	for name in $names; do
		cp "$input/$name.glb" "$input/$name.fit" "$input/$name.mask.png" "$posed/input/"
	done

	for name in $names; do
		cp "$out/$name".lod[123].glb "$posed/input/"
	done

	WORK=$posed "$here/cards.sh" "$posed/input" "$out" $names
fi
