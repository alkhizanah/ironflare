#!/bin/sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)
src=$repo/src/client/assets/characters
out=${OUT:-$src}
work=${WORK:-$HOME/.cache/df-patches/char-lods/work}
names=${*:-crimson_ronin diver ember_nomad hazmat helm ironclad neon_gunslinger neon_revenant signal storm swat}

for name in $names; do
	nice -n 10 python3 "$here/glblod.py" "$src" "$out" "$name"
	[ "$out" = "$src" ] || [ -n "${LOD0:-}" ] || cp "$src/$name.glb" "$out/"
	nice -n 10 python3 "$here/../material_finish.py" "$out" "$name" --masks "$src"
	POSES=${POSES:-0} env PATH=/usr/bin:/bin nice -n 10 /usr/bin/blender -b --factory-startup --python-exit-code 1 --python "$here/char_lods.py" -- "$src/soldier.glb" "$out" "$name" "$work/$name" | grep -E "^RENDERED"
	PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib} nice -n 10 python3 "$here/card_pack.py" "$work/$name" "$out" "$name"
done
