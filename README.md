


<div align="center">

![Ironflare](docs/images/logo.png)

# Ironflare

A fast stylised FPS with vehicles, aircraft and swords, built in Zig with raylib for Linux, Windows, macOS and Android.

![Ironflare gameplay on Android](docs/images/gameplay.webp)



## Racing mode (WIP)

- You can use weapons
  
 

 

https://github.com/user-attachments/assets/a859e3ea-aa82-4244-aa6b-381a6b65cfa0





</div>

# Communities
- Discord https://discord.gg/rem7qYxSqA

## Build

All platforms need Zig 0.17.1, zstd, and Python 3.12 or newer with pip. Run every command from the repository root.

### Linux

On Debian or Ubuntu:

```sh
sudo apt install zstd libgl-dev libx11-dev libxrandr-dev libxinerama-dev libxi-dev libxcursor-dev libxext-dev
zig build -p zig-out
./zig-out/bin/ironflare
```

Install `clang`, `lld` and `llvm` too: the build then spreads the optimiser over every CPU thread, which takes about 30 seconds instead of several minutes. The game runs at the same speed either way. Without them, or with `-Dquick=false`, the standard Zig compiler does the work.

### Windows

Build it on Linux. Releases are made this way:

```sh
zig build -Drelease -Dtarget=x86_64-windows-gnu -Dcpu=x86_64_v2 -p zig-out/windows
```

Copy the whole `zig-out/windows` folder to the Windows PC and run `bin\ironflare.exe`.

### Android

Build it on Linux with JDK 17 on `PATH`. The SDK folder needs `ndk/` (27.3.13750724), `build-tools/` (35.0.1) and `platform/` (android-35). The default folder is `~/.local/opt/android`; use `-Dandroid_sdk=<path>` for another one.

```sh
zig build -Dandroid -Drelease -p zig-out
adb install -r zig-out/ironflare.apk
```

### macOS

Build it on an Apple silicon Mac with Xcode installed:

```sh
brew install zstd
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
zig build --fork <raylib folder> -Dmacos-sdk="$SDKROOT" -Drelease -Dcpu=apple_m1 -p zig-out
tools/macos/package.sh
```

`<raylib folder>` is a checkout of the raylib commit in `build.zig.zon`, patched to use the macOS SDK. The Build step in `.github/workflows/macos.yml` has the commands that prepare it. The last command makes `ironflare.app` and a `.dmg`.

### Build notes

When lighting or Android textures need to be generated, the build first checks for Pillow, NumPy and etcpak. If any are missing, it uses pip to install the pinned wheels from `tools/etcgen-requirements.txt` into `.zig-cache/asset-python/`. This leaves system Python unchanged. The first install needs network access or a populated pip cache. For an offline build, you can also prepare a virtual environment in advance and pass `-Dpython=/path/to/venv/bin/python`.

Local builds compress assets lightly to save time. Release builds (`-Drelease-number`) use the strongest compression, which takes minutes; add `-Dsmall` to get the same download size locally.

On Linux, the game uses `libturbojpeg.so.0` when available to load weapon textures, menu backgrounds and map previews faster. It falls back to raylib automatically. After the first launch, Ironflare reuses about 3 MiB of generated materials in `$XDG_CACHE_HOME/ironflare/matlib.bin` (normally `~/.cache/ironflare/matlib.bin`). You can safely delete this file.

Local builds never bake lighting. They use the baked light at hand and name the maps whose light is older than the map. Refresh those with `zig build lighting`.

`zig build lighting` runs a hidden Linux desktop client to bake map lighting, reflection probes and ground textures, three maps at a time (`LIGHTING_JOBS` changes that). It uses your X display or, on a headless machine, Xvfb with xauth and Mesa llvmpipe. Software rendering can take much longer. Android also generates ETC2 textures. Use `-Dpython=<path>` to select the interpreter.

Generated lighting lives in the `lighting-cache/` directory, with input and output hashes per map. Changing a map or one of its props outdates only the maps that use it. Changing ground textures or the lighting baker outdates all of them. Other code changes never do. If you change how maps are lit at midday in `gfx.zig`, `render.zig`, `skies.zig` or the shaders, raise `VERSION` in `tools/lighting.py`. Run `python3 tools/lighting.py --map japan` to prepare one map, or `python3 tools/lighting.py --check` to verify all maps without rendering. Use `-Dassets=false` for executable-only desktop builds with an existing install.

Release CI bakes each missing map once on Linux and shares the results across client targets. For a local build on another OS, copy `lighting-cache/` from a Linux build of the same sources first. Linux x86-64 also uses the pinned Pillow wheel to encode full-resolution textures and ships its AVIF decoder with the game. Releases of both Linux and Android use the small package settings. Use `-Dcompact=false` for the original desktop image formats. The Linux download must stay under 400 MB and the signed APK under 250 MB, using decimal units. Install `libdeflate-gzip` for release APKs.

## Credits

Models used under CC BY 4.0 and modified for the game, by:
- DanielZhabotinsky
- Sidramax
- symetrik_games
- roh3d
- nabeelashrafphotography
- carlcapu9
- spartanmelon
- MadCatD
- S1Priv
- s0h1o9b
- anathlyst
- sharkycat109
- MrTjk
- vloneswrldx
- ehab60252
- UneebPlazs
- ddiaz-design
- Lambo_SC04
- kamijokhio11
- duanesmind
- TastyTony
- irons
- joshuawatt811
- Frostoise
- bumstrum
- Mince
- milinam2002
- valterjherson1
- Rohit3Dasset
- Artem.Goyko
- pasquill
- tnnv
- soidev
- FlukierJupiter
- yudhamfr
- junglebird
- Polyfork

CC0 assets by:
- Quaternius
- Kenney
- AurynSky
- ambientCG
- Poly Haven
