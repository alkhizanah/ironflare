#!/bin/sh
set -e
src=${CHARROOT:-$HOME/.cache/df-patches/operator/chars}/${NAME:-operator}/new
dst=$1
n=${NAME:-operator}
for f in .glb .lod1.glb .lod2.glb .m1.etc .mask.png .mask.etc .parts; do
	cp "$src/$n$f" "$dst/swat$f"
	rm -f "$dst/swat$f.zst"
done
for f in .jpg .etc; do
	cp "$src/vmhands_swat$f" "$dst/vmhands_swat$f"
	rm -f "$dst/vmhands_swat$f.zst"
done
echo "installed $n as swat into $dst"
