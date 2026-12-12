#!/bin/sh
set -eu

install=$1
download=$2
pid=$3
installed_name=$4

exec >> "$download/install.log" 2>&1

# Wait for the game to release its files before swapping the install.
attempt=0
while kill -0 "$pid" 2>/dev/null; do
    attempt=$((attempt + 1))
    [ "$attempt" -lt 60 ] || exit 1
    sleep 1
done

mode=$(uname -s)
case "$mode" in
    Linux)
        root=$install
        executable="$install/bin/$installed_name"
        assets="$install/share/$installed_name"
        [ -x "$executable" ] && [ -d "$assets" ] || exit 1
        ;;
    Darwin)
        root=$(dirname "$install")
        [ -x "$install/Contents/MacOS/$installed_name" ] || exit 1
        ;;
    *) exit 1 ;;
esac

lock="$root/.ironflare-update-lock"
mkdir "$lock"
stage=
mounted=0
committed=0
cleanup() {
    result=$?
    trap - EXIT HUP INT TERM
    set +e
    if [ -n "$stage" ]; then
        if [ "$mounted" = 1 ]; then
            hdiutil detach "$stage/image" || exit 1
        fi
        if [ "$committed" = 0 ]; then
            if [ -e "$stage/old-app" ]; then mv "$stage/old-app" "$install" || exit 1; fi
            if [ -e "$stage/old-assets" ]; then
                if [ -e "$assets" ]; then mv "$assets" "$stage/rejected-assets" || exit 1; fi
                mv "$stage/old-assets" "$assets" || exit 1
            fi
            if [ -e "$stage/old-bin" ]; then mv "$stage/old-bin" "$executable" || exit 1; fi
        fi
        rm -r "$stage"
    fi
    rmdir "$lock"
    if [ "$committed" = 1 ]; then
        rm -r "$download"
    else
        case "$mode" in
            Linux) "$executable" </dev/null >/dev/null 2>&1 & ;;
            Darwin) open "$install" ;;
        esac
    fi
    exit "$result"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
stage=$(mktemp -d "$root/.ironflare-update.XXXXXXXX")

case "$mode" in
    Linux)
        payload="$download/payload"
        if [ -f "$download/ironflare-linux-x86_64.tar.gz" ]; then
            tar -xzf "$download/ironflare-linux-x86_64.tar.gz" -C "$stage" bin/ironflare share/ironflare
            payload=$stage
        fi
        [ -x "$payload/bin/ironflare" ] && [ -d "$payload/share/ironflare" ] || exit 1
        # Keep a copy of the old binary while the game assets are replaced.
        cp -p "$executable" "$stage/old-bin"
        mv "$assets" "$stage/old-assets"
        if ! mv "$payload/share/ironflare" "$assets"; then exit 1; fi
        if ! mv "$payload/bin/ironflare" "$executable"; then
            mv "$assets" "$stage/rejected-assets"
            exit 1
        fi
        committed=1
        "$executable" </dev/null >/dev/null 2>&1 &
        ;;
    Darwin)
        if [ -f "$download/ironflare-macos-arm64.dmg" ]; then
            mkdir "$stage/image"
            hdiutil attach "$download/ironflare-macos-arm64.dmg" -nobrowse -readonly -mountpoint "$stage/image"
            mounted=1
            ditto "$stage/image/ironflare.app" "$stage/new-app"
            hdiutil detach "$stage/image"
            mounted=0
        else
            mv "$download/payload" "$stage/new-app"
        fi
        codesign --verify --deep --strict "$stage/new-app"
        mv "$install" "$stage/old-app"
        mv "$stage/new-app" "$install"
        committed=1
        open "$install"
        ;;
esac
