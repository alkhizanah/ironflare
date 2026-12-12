# Asset size pipeline

The files in `src/client/assets/` are the source. Nobody edits them for size. Every build runs them through one tool, `tools/assetpack/`, and ships the tool's output instead. The source files and the Blender recipes stay exactly as they are.

## What the tool does

`tools/assetpack/main.zig` walks the asset folders and writes a converted copy:

| File | What happens | File in the tool |
|---|---|---|
| `.glb` models | Vertex data stored in smaller standard glTF types (below). On Android, embedded textures that a `.m<N>.etc` file replaces are removed | `glb.zig` |
| `.png` images | Re-compressed without loss: same pixels, better PNG filters and zlib level 9. The tool decodes its own output again and fails the file if a single byte differs | `png.zig` |
| `sky/sky.hdr` | Shrunk 8x per side (2048x1024 to 256x128). The game only reads the sun pixel from it, and each new pixel keeps the brightest original pixel of its 8x8 block, so the sun colour comes out exactly the same | `hdr.zig` |
| `.etc` textures | Copied for Android, left out on desktop (desktop never reads them). Most are not in git: `tools/etcgen.py` rebuilds them from the tracked PNG, JPG and glb sources before packing, following the recipes and checksums in `tools/etcgen.json`; an `.etc` that is tracked is used as is | `main.zig`, `etcgen.py` |
| `props/<kit>/` | Packed into one `props/<kit>.tar.zst` per kit (see below) | `main.zig` |
| other `.glb`, `.gltf`, `.etc`, `.bin`, `.ao` of 4 KB or more | Compressed one by one into `<file>.zst`, kept only when smaller | `main.zig` |
| everything else | Copied unchanged | `main.zig` |

If a conversion fails for any reason, the tool prints `<file>: kept as is (<reason>)` and copies the original file, so a strange file never breaks the build.

### Mesh quantization (`glb.zig`)

This uses the standard glTF extension `KHR_mesh_quantization`. raylib's glTF loader already reads these types, so the game code does not change.

| Attribute | Before | After |
|---|---|---|
| POSITION | 3 x float (12 bytes) | 3 x int16 (8 bytes). The mesh's node gets a scale and offset that turn the integers back into metres |
| NORMAL | 3 x float or 3 x int8 | 3 x int16, normalized (8 bytes) |
| TEXCOORD | 2 x float (8 bytes) | 2 x uint16, normalized (4 bytes), only when every value is between 0 and 1 |
| COLOR | float or uint16 | 4 x uint8 (4 bytes), computed exactly the way raylib converts colours, so the result is identical |
| indices | uint32 | uint16 when every index fits |

Positions are rounded to 1/65535 of the mesh's size: 0.03 mm on a 2 m gun, 0.5 mm on a 30 m building. Normals move by less than 0.01 degree.

Models with skins or animations (the soldier) are only copied: their node transforms belong to the animation, so the tool does not touch them.

Normals become int16, never int8. raylib reads int8 normals through a plain C `char`, and `char` is unsigned on ARM. A normal pointing down would then load as pointing up on Android.

### The packs

Each prop kit folder becomes one standard tar file, compressed with zstd: `props/japan.tar.zst` holds every file of `props/japan/`. A kit's LOD files look a lot like its base models, so compressing them together makes them about 35% smaller than the per-file compression an APK or zip does.

Every other large model, texture and data file is compressed on its own into `<file>.zst` (zstd level 19). zstd packs these 8 to 10% smaller than the APK's deflate or the desktop archive's gzip, and since each file is unpacked alone, nothing extra stays in memory.

Both desktop and Android builds pack by default. The game unpacks with the reference zstd decoder in `third_party/zstd` (C, decompression only), which unpacks faster than zlib inflates the same files, so loading does not get slower. Zig's own `std.compress.zstd` was too slow for this on phones (about 7 MB/s on the A21s's Cortex-A55 cores), which is why Android used to ship loose files.

The APK stores `.zst` files without its own deflate on top (`-0 zst` in `tools/apk.zig`), so nothing is compressed twice.

To pack another folder as one archive, call `packFolder` for it in `main.zig`, after `packProps`. Only pack folders whose files are all loaded together, because the game unpacks the whole archive into memory to read any one file from it. Prop kits fit this: a map loads its kit in one go and `pack.release()` frees it right after.

The build needs the `zstd` program on `PATH`. If it is missing, the tool prints a message and leaves the folder as loose files. The game loads both.

## How the game reads it

`src/client/pack.zig` hooks raylib's file loading (`SetLoadFileDataCallback` and `SetLoadFileTextCallback`), so `LoadModel`, `LoadImage`, `LoadFileText` and the rest work unchanged. For every file:

1. If the loose file exists, read it.
2. Otherwise, if `<file>.zst` exists, unpack and return it.
3. Otherwise look for `<folder>.tar.zst` next to the file's folder, unpack it, list it with `std.tar`, and return the file from memory.

One unpacked archive stays in memory while it is being used. `pack.release()` frees it after the props load, in `main.zig` and `backdrop.zig`. `assets.exists()` checks both places too.

Sounds stay loose because raylib streams music straight from the file. Images (`.png`, `.jpg`) stay loose because they are compressed already.

## Running it

Normal builds run it for you:

```
zig build -Drelease                                   # Linux, into zig-out/
zig build -Drelease -Dtarget=x86_64-windows-gnu       # Windows
zig build -Dandroid -Drelease                         # Android APK
```

Each desktop build deletes `zig-out/share/ironflare` and installs a fresh copy, so files left over from an older build never mix in.

To run the tool by hand on a folder:

```
zig build-exe -O ReleaseFast tools/assetpack/main.zig
./main desktop src/client/assets /tmp/out pack       # or: android, and loose instead of pack
```

## Adding a new asset

Do nothing special. Export the model or image into `src/client/assets/` as usual and build. The tool picks it up. A new prop kit folder under `props/` gets its own `.tar.zst` automatically. A new top-level asset folder also has to be added to `game_assets` in `build.zig`, just like before.

## When an asset looks wrong in a release build

1. Build without the pack: `zig build -Drelease -Dpack=false`. If the problem is gone, it is in the pack. If not, go on.
2. Put the original file next to the converted one. Loose files always win, so copying `src/client/assets/props/foo/bar.glb` to `zig-out/share/ironflare/props/foo/bar.glb` shows the unconverted model. If that fixes it, the conversion is at fault.
3. Run the tool by hand on just that file's folder and read its messages. A file that failed to convert says so and ships unchanged.
4. Compare the two `.glb` files in Blender or another glTF viewer that reads `KHR_mesh_quantization` (Blender does).

## Turning it off

- Pack off, conversion still on: `-Dpack=false`.
- Everything off: in `build.zig`, make `packAssets` return `b.path("src/client/assets")` instead of the tool's output. The game then ships the source files unchanged, the same as before this pipeline, plus a few small extra files from that folder (fonts, icons) that it never reads.
