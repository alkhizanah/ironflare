#!/bin/sh
set -eu

root=$(cd "$(dirname "$0")/../.." && pwd)
out=${1:-"$root/zig-out"}
app="$root/ironflare.app"
icons="$root/ironflare.iconset"
icon="$root/src/client/assets/icon/icon.png"

rm -rf "$app" "$icons"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$icons"

cp "$out/bin/ironflare" "$app/Contents/MacOS/ironflare"
cp -R "$out/share/ironflare/." "$app/Contents/Resources/"
cp "$root/tools/macos/Info.plist" "$app/Contents/Info.plist"

for size in 16 32 128 256 512; do
    sips -z "$size" "$size" "$icon" --out "$icons/icon_${size}x${size}.png" > /dev/null
    sips -z $((size * 2)) $((size * 2)) "$icon" --out "$icons/icon_${size}x${size}@2x.png" > /dev/null
done

iconutil -c icns "$icons" -o "$app/Contents/Resources/ironflare.icns"
rm -rf "$icons"

vtool -set-build-version macos 11.0 15.0 -replace -output "$app/Contents/MacOS/ironflare" "$app/Contents/MacOS/ironflare"

codesign --force --deep --sign - "$app"

stage="$root/dmg"
rm -rf "$stage" "$root/ironflare-macos-arm64.dmg"
mkdir -p "$stage"
cp -R "$app" "$stage/"
ln -s /Applications "$stage/Applications"
hdiutil create -volname Ironflare -srcfolder "$stage" -ov -format UDZO "$root/ironflare-macos-arm64.dmg"
rm -rf "$stage"
