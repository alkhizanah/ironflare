


<div align="center">

![Ironflare](docs/images/logo.png)

# Ironflare

A fast stylised FPS with vehicles, aircraft and swords, built in Zig with raylib for Linux and Android.

![Ironflare gameplay on Android](docs/images/gameplay.webp)



## Racing mode (WIP)

- You can use weapons
  
 

 

https://github.com/user-attachments/assets/a859e3ea-aa82-4244-aa6b-381a6b65cfa0





</div>

# Communities
- Discord https://discord.gg/rem7qYxSqA

## Build

On Linux, install Zig, the raylib desktop build dependencies, zstd, and Python 3.12 or newer with pip.

```sh
zig build -Drelease -p zig-out
./zig-out/bin/ironflare
```

When lighting or Android textures need to be generated, the build first checks for Pillow, NumPy and etcpak. If any are missing, it uses pip to install the pinned wheels from `tools/etcgen-requirements.txt` into `.zig-cache/asset-python/`. This leaves system Python unchanged. The first install needs network access or a populated pip cache. For an offline build, you can also prepare a virtual environment in advance and pass `-Dpython=/path/to/venv/bin/python`.

Android needs the SDK and JDK 17 on `PATH`. Run `zig build -Dandroid -Drelease -p zig-out` to produce `zig-out/ironflare.apk`.

Local builds compress assets lightly to save time. Release builds (`-Drelease-number`) use the strongest compression, which takes minutes; add `-Dsmall` to get the same download size locally.

On Linux, the game uses `libturbojpeg.so.0` when available to load weapon textures, menu backgrounds and map previews faster. It falls back to raylib automatically. After the first launch, Ironflare reuses about 3 MiB of generated materials in `$XDG_CACHE_HOME/ironflare/matlib.bin` (normally `~/.cache/ironflare/matlib.bin`). You can safely delete this file.

The first client build runs a hidden Linux desktop client to bake map lighting, reflection probes and ground textures, three maps at a time (`LIGHTING_JOBS` changes that). It uses your X display or, on a headless machine, Xvfb with xauth and Mesa llvmpipe. Software rendering can take much longer. Android also generates ETC2 textures. Use `-Dpython=<path>` to select the interpreter.

Generated lighting lives in the ignored `lighting-cache/` directory. Builds check the inputs and output hashes per map. Changing a map or one of its props rebuilds only the maps that use it. Changing ground textures or the lighting baker rebuilds all of them. Other code changes never trigger a bake. If you change how maps are lit at midday in `gfx.zig`, `render.zig`, `skies.zig` or the shaders, raise `VERSION` in `tools/lighting.py`. Run `python3 tools/lighting.py --map japan` to prepare one map, or `python3 tools/lighting.py --check` to verify all maps without rendering. Use `-Dassets=false` for executable-only desktop builds with an existing install.

Release CI bakes each missing map once on Linux and shares the results across client targets. For a local build on another OS, copy `lighting-cache/` from a Linux build of the same sources first. Linux x86-64 also uses the pinned Pillow wheel to encode full-resolution textures and ships its AVIF decoder with the game. Both Linux and Android use the small package settings by default. Use `-Dcompact=false` for the original desktop image formats and `-Dsmall=false` for quicker local compression. The Linux download must stay under 400 MB and the signed APK under 250 MB, using decimal units. Install `libdeflate-gzip` for release APKs.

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
