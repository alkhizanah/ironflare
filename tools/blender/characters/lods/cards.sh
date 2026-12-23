#!/bin/bash
set -e
if [ $# -lt 2 ]; then
	echo "usage: cards.sh <input folder> <output folder> [names]" >&2
	echo "  input holds <name>.glb, .lod1-3.glb, .fit and .mask.png; env: WORK, BLENDER, RIG" >&2
	exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
input=$(realpath "$1")
mkdir -p "$2"
out=$(realpath "$2")
shift 2
rig=${RIG:-$here/../../../../src/client/assets/characters/soldier.glb}
work=${WORK:-$HOME/ssd/tmp/cards}
blender=${BLENDER:-$HOME/ssd/tmp/ironflare-image-to-3d/blender-5.0.1-linux-x64/blender}
export TMPDIR=${TMPDIR:-$HOME/ssd/tmp}
py() { uv run -q --with numpy --with pillow python3 "$@"; }
shoot() { env -i PATH=/usr/bin:/bin HOME="$HOME" TMPDIR="$TMPDIR" DISPLAY="${DISPLAY:-:1}" XAUTHORITY="${XAUTHORITY:-$HOME/.local/share/sx/xauthority}" "$@" nice -n 10 "$blender" -b -t 2 --factory-startup --python-exit-code 1 --python "$here/char_lods.py" -- "$rig" "$posed" "$name" "$posed/shots" >"$posed/blender.log" 2>&1 || { tail -5 "$posed/blender.log"; exit 1; }; }

for name in ${*:-mint_cyclist olive_sentinel desert_outlaw blue_summit echo havoc abyss tundra thorn dune}; do
	posed=$work/$name
	mkdir -p "$posed"

	for level in "" .lod1 .lod2 .lod3; do
		py "$here/../meshy/tpose.py" "$input/$name$level.glb" "$input/$name.fit" "$posed/$name$level.glb"
	done

	cp "$input/$name.mask.png" "$posed/"
	shoot CARDS_ONLY=1
	PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib} python3 "$here/card_pack.py" "$posed/shots" "$posed" "$name"
	shoot CARD_MASK_ONLY=1
	PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib} python3 "$here/card_mask.py" "$posed" "$name"
	cp "$posed/$name.card.png" "$posed/$name.card.mask.png" "$posed/$name.card.parts" "$out/"
done
