# Performance: guns on soldiers

Full matches put 16 bots on screen, and each bot carries a gun. On the Samsung A21s (Mali-G52) those guns were the largest remaining cost: the gun models are 3k to 45k triangles each and split into 2 to 15 meshes, and the optic on top adds another 3 to 6 meshes. Every mesh is its own draw call. This page explains what the game does about it.

## Three versions of every third-person gun

`render.drawGunBare` draws the guns that bots, remote players and riders hold. It picks one of three versions by how many pixels the gun covers on screen (`gfx.pixelSize`: gun length divided by distance and the size of one pixel). Zoom and screen resolution are therefore included.

| Gun on screen | Gun drawn | Optic drawn |
|---|---|---|
| 32 px or more | `Art.bare`: the full model, merged into one draw | `optic_bare`: the full optic, one draw |
| 16 to 32 px | `Art.lods[0]`: simplified, one draw, no texture | `optic_lods[0]`: simplified, one draw |
| under 16 px | `Art.lods[1]`: simplified more, one draw | none |

A 0.7 m rifle on the A21s (720 px tall screen) switches at about 10 m and 20 m. On a taller screen it switches further away, so it always happens at the same size in pixels.

The thresholds are `gunart.full_pixels` and `gunart.optic_pixels`. On Android you can change them live for testing:

```
adb shell setprop debug.df.gunpx 0         # never simplify
adb shell setprop debug.df.gunpx 100000    # always simplified
adb shell setprop debug.df.opticpx 0       # keep the optic at every distance
adb shell setprop debug.df.gunpx "''"      # back to the defaults (32 and 16)
```

The game rereads them every 2 seconds.

Guns lying on the ground keep using `Art.body`, the original model with all its meshes. The first-person viewmodel draws `Art.view`, `Mid_<name>.vm12.glb`: the same model reduced to about 12k triangles by `tools/meshlod/gunnear.py` (`NEAR_TARGET=12000 NEAR_SUFFIX=vm12`), with every mesh, material and texture kept, at the same scale, centre and orientation. Most source guns are 20k to 30k triangles, and side by side at 1600x720 the 12k version looks the same. While reloading, the viewmodel switches back to `Art.body` because the reload animation moves the magazine or bolt mesh on its own. `adb shell setprop debug.df.vmlod 0` (or `DF_VMLOD=0`) draws the full model again for A/B.

## One draw per gun (`src/client/merge.zig`)

`merge.one(model, stem)` returns a copy of a model with all meshes merged into one mesh and one material. It never changes or frees the source model.

- Each mesh's material colour is multiplied into its vertex colours. The lit shader multiplies vertex colour, material colour and texture, so the result is the same.
- If several materials have textures, their textures are put side by side into one atlas texture (2, 3, 4 or 8 tiles), and each mesh's texture coordinates are moved into its tile. Meshes without a texture point at a white tile.
- On Android the textures are ETC2 files (`<gun>.m<N>.etc`). `etc.atlas` builds the atlas by copying the compressed 4x4 blocks, mip level by mip level, so the pixels are exactly the original ones. When one tile has alpha and another does not, the opaque tiles get a fully opaque alpha block. Mip levels stop where a tile would get smaller than 4x4.
- On desktop the textures are read back with `LoadImageFromTexture` and copied into an RGBA image.
- It gives up and returns the source model unchanged when the merge is not safe: texture coordinates outside 0 to 1, tiles of different sizes, more than 8 textures, more than 65535 vertices, or (Android) a texture that has no `.etc` file.

Melee weapons (blades) also get a merged copy, but no simplified versions; they are small already.

## Simplified guns (`tools/gunlod.sh`)

```
tools/gunlod.sh
```

This writes `Mid_<name>.lod1.glb`, `.lod2.glb` and the same for `Optic_*.glb` next to the source files in `src/client/assets/guns/`. Rerun it after changing or adding a gun model, and commit the new files.

- `tools/meshlod/gunlod.py` reads every mesh of the gun, multiplies vertex colour, material colour and the texture colour under each vertex into one vertex colour, then simplifies with meshoptimizer (the same code as the prop LODs in `tools/meshlod/meshlod.py`).
- The allowed error is a share of the gun's size: 0.4% for lod1 and 1.2% for lod2 (`GUN_ERRORS="0.004 0.012"`). At the pixel sizes where they are used, that is less than a third of a pixel.
- `tools/meshlod/png.py` decodes the textures (plain Python and numpy, no extra packages).
- Only `Mid_*` guns get versions; the bayonet and blades are a few hundred triangles.
- The game loads the files with the same scale, centre and orientation as the full model (`gunart.measure` and `gunart.place`), so they line up exactly.

The simplified guns have no texture, so painted details (stripes, small decals) become vertex colours. At 32 px and less, those details are a pixel or two wide anyway.

## Soldiers

Soldiers wear one of eleven operators from `soldier.looks`: swat, hazmat, storm, helm, crimson_ronin, diver, ember_nomad, ironclad, neon_gunslinger, neon_revenant, signal. Each is one skinned mesh with one material, so each soldier is still one draw. Every operator shares the old soldier's skeleton, so the animations load once from `characters/soldier.glb` and drive all of them.

To add an operator (the loaded mask in `soldier.Rig` holds up to 16):

1. Put its files from the table below, plus `vmhands_<name>.jpg` and `.etc`, in `src/client/assets/characters/`.
2. Raise `settings.character_count` and add a `colors_<name>` line in `settings.fields`.
3. Add its file name and title to `soldier.looks` and `soldier.look_names`, and its theatre to `profileview.theatres`. The build fails until all of them match the count.

Append new operators at the end: players and servers send the index. An index the game does not know is drawn as the first operator.

| File | What |
|---|---|
| `characters/<name>.glb` | LOD0, about 11.6k triangles, with the 2048 base JPEG for desktop |
| `characters/<name>.lod1.glb`, `.lod2.glb` | about 3k and 1k triangles, no texture (they borrow LOD0's) |
| `characters/<name>.m1.etc` | the base texture for Android: ETC2 at 1024 with mips (0.7 MB in GL) |
| `characters/<name>.mask.png`, `.mask.etc` | part mask for player colours: R uniform, G gear, B gloves and boots |
| `characters/<name>.parts` | the mean brightness of each masked part (three floats) |

SWAT comes from `tools/blender/characters/swat3_build.py` (mesh and LODs), then `swat_ao.py` (occlusion bake) and `swat3_paint.py` (textures, mask, first-person hands). `swat3_head.py` sets how far the head floats above the collar. The other nine each have `<name>_build.py` and `<name>_paint.py` there and are built with `tools/blender/characters/opbuild.sh <name>`, then installed with `opbuild.sh <name> install`.

`tools/charpack.py` makes the same files for a character built by the older `realchar` recipes: add a `(name, source, work)` line to its `CHARACTERS` list (the part mask comes from `parts.json` in each work folder, written by `tools/blender/characters/partuv.py` from `baked.blend`).

Which LOD a soldier uses depends on its height on screen (`gfx.pixelSize`), like the guns:

| Soldier on screen | LOD | On the A21s (720 px tall) |
|---|---|---|
| 240 px or more | LOD0 | nearer than about 3 m |
| 56 to 240 px | LOD1 | about 3 to 13 m |
| under 56 px | LOD2 | further |

A soldier keeps its LOD until the size moves 15% past the threshold (`soldier.hysteresis`), and at most four soldiers use LOD0 at once (`near_cap`). The shadow pass always uses LOD2. Riders in vehicles use the same thresholds (LOD0 at 240 px or more, LOD2 under 56 px) with the 15% hysteresis kept per rider (`Track.level`); a thrown rider has no hysteresis. `adb shell setprop debug.df.riderold 1` gives the old rider pick (LOD0 above 56 px, LOD1 below) for A/B. Every LOD is drawn once off screen on the first frame of a match, so no first-use upload lands mid-fight.

Player colours tint the masked parts in the soldier shader (`lit_fs_tint`): only soldiers with custom colours set the `tinted` uniform, which adds one texture tap for their pixels. Bots cycle through the default look and the few outfits in `soldier.bot_colors`.

Testing on Android, no rebuild:

```
adb shell setprop debug.df.oldchar 1        # draw the old soldier (read at launch for the textures too)
adb shell setprop debug.df.charpx 240       # LOD0 above this many pixels
adb shell setprop debug.df.charfar 56       # LOD1 above this, LOD2 below
adb shell setprop debug.df.charcap 4        # most soldiers at LOD0 at once
adb shell setprop debug.df.charcolors 135   # tint every soldier (hex, one digit per part)
```

A21s, 16-bot match, one APK, alternated in one session (Nov 30 2026). `old` is `debug.df.oldchar 1` (old soldier, no operator textures loaded), `tinted` paints all 16 soldiers with custom colours (worst case; real matches only tint players):

| Map | old FPS (1% low) | new FPS (1% low) | tinted FPS (1% low) | triangles old / new | PSS old / new | load old / new |
|---|---|---|---|---|---|---|
| Suburb | 58.63 (38.9), 58.65 (40.6) | 59.20 (40.8), 59.12 (41.1) | 59.03 (39.2), 59.07 (40.4) | 188k / 184k | 94 to 98 / 96 MB | 7.7 / 7.85 s |
| Alpine | 50.25, 57.09 (hitches) | 59.94 (51.2), 59.92 (53.5) | 54.41 (hitch), 59.92 (53.3) | 131k / 126k | 88.0 / 89.8 MB | 6.1 / 6.35 s |

The Alpine runs with 80 to 160 ms frames happened with the old soldiers too, so they are not the operators. Draw calls are the same (one per soldier).

A21s, Suburb (japan) benchmark, one operator against ten, two APKs alternated three times each in one session (Dec 1 2026). The 16 bots cycle through the loaded operators:

| | SWAT only | Ten operators |
|---|---|---|
| Full match FPS | 59.95, 59.95, 59.95 | 59.95, 59.99, 59.85 |
| Full match 1% low | 43.5, 46.6, 44.4 | 44.7, 45.4, 44.7 |
| Walk-through FPS | 59.94, 59.94, 59.94 | 59.94, 59.41, 59.93 |
| Walk-through 1% low | 49.0, 49.5, 54.6 | 47.5, 32.3 (one 41 ms frame), 53.3 |
| Soldier CPU per frame | 0.72 to 0.78 ms | 0.89 to 0.93 ms |
| Draws | 85 | 85 |
| PSS | 93.6 MB | 96.4 MB |
| Load | 5.25 s | 5.65 s |
| APK | 74.7 MB | 86.3 MB |

The A21s reports no graphics memory, so PSS leaves out the extra operator textures and meshes (about 2 MB per operator going by file sizes, not measured).

## Numbers (Samsung A21s, full match with 16 bots, Nov 29 2026)

Same session, same tree, before and after this change:

| Map | FPS before | FPS after | 1% low before | 1% low after | Triangles before | after | Draws before | after |
|---|---|---|---|---|---|---|---|---|
| Suburb (japan) | 57.3 | 59.1 | 37.9 | 42.8 | 240k | 173k | 136 | 102 |
| Construction | 58.8 | 59.9 | 40.6 | 46.1 | 263k | 162k | 137 | 92 |
| Alpine | 59.9 | 59.9 | 51.5 | 52.7 | 226k | 111k | 163 | 93 |
| Lab | 59.8 | 59.9 | 46.2 | 47.1 | 249k | 158k | 162 | 115 |
| Forest | 59.9 | 59.9 | 48.7 | 54.5 | 202k | 107k | 142 | 84 |
| Islands | 58.6 | 59.9 | 37.7 | 45.8 | 201k | 139k | 137 | 98 |
| Desert | 59.4 | 59.9 | 40.7 | 54.7 | 278k | 180k | 137 | 88 |
| Racing | 59.9 | 59.9 | 50.3 | 48.9 | 139k | 107k | 110 | 87 |
| Coast | 59.7 | 59.9 | 47.4 | 52.4 | 221k | 142k | 150 | 106 |

Memory (PSS in a Suburb full match) went from 86 to 92 MB: the merged third-person copies sit next to the viewmodel's original models, and textured guns keep both their own textures and an atlas.

What is left on Suburb is not the guns. With every gun forced to the smallest version and no optics (`gunpx`/`opticpx` 100000), the full match does not get faster. With soldiers turned off (`debug.df.skip 32`) it reaches 59.9.

The 1% low in a full match is the average of its 5 slowest frames (450 measured frames), so a single missed frame moves it by several FPS. Construction and Forest were each run 7 times: their slowest frames were 18 to 33 ms, and at most one frame per match went over 25 ms. These are single missed vsyncs, not repeated stutters. Logging which gun version each bot used showed no hitch when a gun version was drawn for the first time.

# Prop LOD switching

Players noticed props changing in front of them while walking through Suburb. Causes found in a
recording and in scripted walks (Nov 30 2026):

- Suburb's chain props allowed 1 px of LOD error up to 15 m and 8 px beyond it. At 15 m every
  chain prop jumped several levels in the same frame (an apartment went from 11k to 1.9k
  triangles), so a ring of changes followed the player.
- Small chain props (under about 1 m on the A21s) were culled at exactly 15 m, all at once.
- LODs 2 and up got one flat average of the baked AO and grime, so their shading changed at the
  switch. The shared-look work now transfers AO by nearest vertex to every level.
- `tools/lod.sh` made the far `.lod.glb` with Blender's collapse decimate at 25% of the triangles,
  which blends vertex colours and the layer id in the colour alpha.
- No hysteresis: standing near a threshold flipped the level back and forth.

## What `propart` does now

For chain props (`.lods` ending in `chain`), in `pickInstances`:

| Setting | Default | What it does | Android prop / desktop env |
|---|---|---|---|
| `hysteresis` | 0.12 | a prop keeps its level until the level for a distance 12% nearer or farther differs; culled props also stay 12% longer | `debug.df.lodhyst` / `DF_LODHYST` |
| `near_start`, `near_ramp` | 10, 8 | allowed error grows smoothly from `lod_tolerance` (1 px) at 10 m to `far_tolerance` (8 px) at 18 m, instead of stepping at 15 m, so props move one level at a time | `debug.df.lodnear`, `debug.df.lodramp` / `DF_LODNEAR`, `DF_LODRAMP` |
| `shrink_band` | 0.25 | over the last 25% before its cull distance a chain prop scales down to nothing at its base instead of vanishing | `debug.df.lodshrink` / `DF_LODSHRINK` |

Each instance remembers the level it was drawn with last frame (`Shown`, one byte plus a frame
stamp); an instance that was off screen or occluded starts fresh. The shrink only scales the
instance matrix written to the stream, so it adds no draw, no shader work and no state change.
Every other kit keeps the old per-cell level and cull exactly. Settings are read once at start
(`walkcam.lodSwitch`); `lodhyst=0, lodnear=15, lodramp=0, lodshrink=0` gives the old behaviour.

A21s, Suburb bench, same session (Nov 30 2026), run / 16-bot match:

| build | FPS run / match | 1% low (match) | triangles (match) | draws (match) |
|---|---|---|---|---|
| release (HEAD) | 59.94 / 58.44, 59.94 / 58.77 | 42.2, 44.6 | 174.7k | 102 |
| tree, old LOD rules | 59.61 / 57.18, 59.48 / 57.19 | 40.6, 40.0 | 183.4k | 102 |
| tree, new rules | 59.74 / 57.58, 59.68 / 57.54 | 41.0, 40.1 | 180.4k | 103 |

The tree is slower than the release for other reasons (the shared look). Hysteresis and the
shrink change nothing measurable; the ramp ending at 18 m saves 3k triangles. A ramp from 8 m to
24 m cost 5.5k triangles and 0.7 FPS; from 8 m to 16 m it saved 5.5k but kept 1 px only to 8 m.

Tried and dropped on the A21s (Suburb, 16-bot match):

- Dithered cross-fade (`discard` in the instanced prop shader, both LODs drawn while fading):
  44 / 40 FPS against 59.5 / 57 (run / match). A `discard` anywhere in a shader forces late ZS
  on Mali for every fragment of that shader, and the double draws added 15 draws and 30k
  triangles.
- An alpha-blended single-draw fade-in and fade-out in a late pass with depth writes off: about
  1 FPS and 3 draws lost. Not worth it.

## `tools/lod.sh`

```
tools/lod.sh [props dir ...]
```

Same usage as before, same output (`<name>.lod.glb`, used below `lod_pixels`, 100 px). It now
runs `tools/meshlod/onelod.py`, which reuses `tools/blender/suburb/lodchain.py`'s simplifier
(meshoptimizer with attributes, colour and layer edges protected, UVs reprojected from the
source, crease normals):

- the allowed error is `LOD_ERROR` (default 0.006) times the model's diagonal, so the switch is
  under a pixel where it happens
- models under `LOD_MIN_TRIS` (600) triangles, with more than one mesh or primitive, or with
  quantized glTF-Transform data are skipped and keep whatever `.lod.glb` they had
- when simplifying saves less than 20% (`LOD_KEEP`), the existing file is left alone; it never
  deletes a LOD

## Walk-path tests (`src/client/walkcam.zig`)

```
DF_WALK="160;x,y,z,yaw,pitch;x,y,z,yaw,pitch;..." DF_WALKDIR=out/ ironflare
```

After 150 warm-up frames the camera moves along the points at a fixed step and every frame is
saved to `DF_WALKDIR`. `y` is added to the ground height. The sway clock is fixed to the frame
number, so two builds give the same frames. `DF_WALKTRIS=1` prints prop triangles per frame
instead of saving pictures. `DF_LODREF=1` draws every prop at LOD0 with no size cull (the
reference to diff against). `DF_FIND=<name>` prints where props whose file contains the name
are placed.

## Vehicle triangle budget

- **LOD0 ceiling: 30k triangles per vehicle in total** (body + glass + interior + all 4 wheels as drawn).
  Use the lowest count that looks the same as the source at 3 m; 30k is a ceiling, not a target.
- LOD1 about 35% of LOD0, LOD2 about 12%. Only the nearest 4 vehicles draw LOD0 (`vehicleart.rank`).
- Measured on the A21s (Highway full match, 16 bots, 16 cars in view, 4 at LOD0,
  `~/.cache/df-patches/tribench/RESULTS.md`): 30k 55.6 FPS, 40k 53.9, 50k 52.9. The cost is GPU vertex
  work, about 1.3 FPS per +10k on LOD0.
- Reduce with meshoptimizer's attribute-aware simplifier (`tools/blender/vehicles/fleet/msimp.py`: normals
  and UVs as attributes, UV seams protected, glass borders locked, separate budgets for body, wheels,
  glass and interior) or gltfpack safe mode (`-noq -kn -km -si`). Never Blender Decimate and never
  gltfpack `-sa` on textured meshes: both shred the UVs.


# Race frame pacing (Samsung A21s, Dec 1 2026)

The A21s (Mali-G52, 60 Hz) missed the 1% low target in the 11-rider bike race on T6. Every drop
inside the game was GPU bound: in the slow frames the main thread needs 6 to 10 ms and waits on
the GPU for the rest (`bench slow frame` lines below show `cpu` well under `dt`). Threads cannot
help those frames.

## What changed

- **Race riders use the soldier LOD rules** (`soldier.riderLevel`): LOD0 at 240 px or more,
  LOD1 down to 56 px, LOD2 below, 15% hysteresis per rider. Before, every rider nearer than about
  13 m drew LOD0 (11k triangles), so the packed start grid drew ten of them.
- **Only the four largest vehicles on screen draw LOD0** (`vehicleart.rank`, called once per
  frame from `render.scene`). Others that would pick LOD0 draw LOD1. This was the documented
  vehicle rule; the code had lost it.
- **Trackside shaders run at mediump** (`gfx.mediumShader`), with the UVs still highp. Same
  look, about half the slow frames in the T6 forest view.

Testing on Android, no rebuild:

```
adb shell setprop debug.df.riderold 1    # old rider LOD pick
adb shell setprop debug.df.carcap 99     # no LOD0 cap (default 4)
adb shell setprop debug.df.tsmedium 0    # trackside shaders at highp (read at map load)
adb shell setprop debug.df.skip 131072   # no touch controls; 262144 no HUD
adb shell setprop debug.df.nitroskip 512 # no blasts; 1024 puffs, 2048 embers, 4096 bursts
```

## Bench diagnostics (`src/client/bench.zig`)

Set `debug.df.gputime` to `1` before launching the Android app to enable GPU timestamp logging on supported drivers.

During a benchmark, every frame slower than 20.5 ms and every 60th frame logs one line:

```
bench slow frame 1290 dt 20.9 cpu 8.4 tris 327k draws 186 world 154 props 0 cars 169 soldiers 0 fx 2794 vehicles 148 riders 16 sim 0.5 input 0.1 post 0.8 scene 6.6
```

`world`, `props`, `cars`, `soldiers` are thousands of triangles per scene part, `fx` raw
triangles (nitro sprites count 2 per quad), `vehicles` and `riders` split `cars`. `sim`,
`input` (frame start to sim), `post` (sim to scene) and `scene` are main-thread ms. The race
bench is deterministic, so the same frame numbers show the same moment in two runs of one APK.
On desktop, `DF_BENCH_AT=380,1290` saves `at_<frame>.png` at those frames.

Do not poll `dumpsys` on the phone during a measured run: it runs on the cores the main thread
is pinned to and caused 25 to 50 ms hitches in the old runner (`run.sh` polled every 6 s).

## What is left

One view on T6 (race clock about 27 to 29 s, forest hillside right of the track) stays GPU bound
at about 19.6 ms for about 80 frames. The cost is the alpha-tested trackside foliage: with the
cutout pass off, or drawn as opaque cards (test builds), the view holds 16.7 ms. Tried without a
gain: depth prepass for the cutout pass, front-to-back sorted cutout triangles per chunk, cutout
before the terrain, no mip bias, trimming every card triangle to its texture's alpha hull (same
pixels, but five times the cutout triangles made it slower). All remaining options change the
look (fewer or smaller tree cards, one card instead of two on far trees).

## Numbers

A21s, T6 bike race (`racecar 4`), bench `run` = opening 900 frames, `full` = 450 frames from race
second 19. "Before" is the 03:00 tree, "after" the tree at 06:37 (other agents' gameplay changes are
in both, so the trajectory differs); "fixes off" is the after APK with
`riderold=1 carcap=99 tsmedium=0`.

| Run | run avg | run 1% low | full avg | full 1% low | triangles run / full | PSS MB |
|---|---|---|---|---|---|---|
| before, 3 runs | 57.58, 57.57, 57.57 | 39.5, 39.4, 40.0 | 58.63, 58.76, 58.76 | 34.3, 34.1, 34.4 | 299k / 203k | 113 |
| after, 3 runs | 59.81, 59.80, 59.80 | 51.4, 46.2, 50.0 | 58.25, 58.01, 58.25 | 48.2, 36.2 (one 42 ms CPU hitch), 43.4 | 272k / 277k | 115 |
| after, fixes off | 59.01 | 46.0 | 56.83 | 44.0 | 308k / 313k | 115 |
| shockwaves (`shocks 1`), before / after | 59.11 / 59.69 | 42.2 / 46.5 | 59.94 / 59.94 | 54.8 / 55.1 | 228k / 216k | 113 / 115 |
| T6 car race (`racecar 0`), after | 59.80 | 48.5 | 59.93 | 48.5 | 268k / 195k | 116 |

The after full segment on T6 contains the forest view above (about 80 frames at 19.6 ms); the
before full segment did not reach it and instead had a wreck burst.

# Baked ground (`tools/rebake.sh`)

Terrain is drawn with one small program (`lit_fs_terrain_baked` in `src/client/gfx.zig`) that reads the lit ground colour from a texture instead of running the full terrain shader for every pixel. Only what depends on the view stays live: the full-resolution detail of the ground layer under the pixel (albedo, normal-map shading and height), pave grain, desert pebbles, a grazing-angle sky reflection, water and fog.

The baked texture holds two things for every texel of the map (about 13 texels per metre on 150 m maps):

- the lit colour: ground paint, layer blend, pave, snow, static sun shadow and sky occlusion, lit as if seen from straight above;
- a code: the ground layer index times 16 plus a 0 to 15 detail weight. The weight is the layer's contrast, lowered where pave or snow covers it. Code 15 means pave, which gets the pave grain instead of layer detail.

## Files

`tools/rebake.sh <map|all>` writes, for each map, into `src/client/assets/textures/`:

| file | contents | size |
|---|---|---|
| `<map>_lit.etc` | the lit colour, ETC2 RGB, 1024x1024 with mips | 0.7 MB (0.3 to 0.56 MB after the APK's zstd) |
| `<map>_lit.bin.zst` | 2048x2048 code bytes after a 12-byte header (size, key) | 18 to 123 kB |

All eight maps together add 4.3 MB to the APK. Commit the files after running the script.

```
zig build --release=fast -p zig-out
tools/rebake.sh all          # or one map: tools/rebake.sh japan
```

It runs one hidden game per map (`DF_GROUNDGEN=<dir> DF_MAP=<map>`), four at a time (`JOBS=4`), each renders the bake exactly as the game would at load and exits, then `tools/rebake.py` compresses the results. All eight maps take about 25 s (78 s one at a time, about 200 MB RAM per game). It stops with the failing map's log if any map produces nothing.

## When to rebake

The key in the `.bin` header is a hash of the map's ground paint, its terrain heights on a 64x64 grid and the terrain layer settings in `terrainlib.zig`. When the game finds a file whose key does not match, it logs `GROUND: baked ground file is stale` and bakes at load instead (about the same picture, it costs load time). Rebake after changing a map's terrain, ground paint, terrain layers, the terrain shader, the sun, or anything that casts static shadows onto the ground (props, buildings). The key does not cover props, so after moving props rebake by hand.

## At load

On Android the game loads the two files (`GROUND: loaded <map> in N ms` in logcat) and never renders the bake. With the files missing, stale or on desktop, it renders the bake into a 2048x2048 render target at load (`GROUND: baked <map> in N ms`). `DF_LITFILE=1` makes the desktop load the files too, to compare them (the desktop install skips `.etc` files, so copy `src/client/assets/textures/*_lit.etc` into `zig-out/share/ironflare/textures/` first).

The program has three optional parts, compiled in only for maps that use them and picked at map load: pave grain (`BAKED_PAVE`, when the code file has pave inside the play area), desert pebbles (`BAKED_PEBBLE`, `terrainlib.even[1] > 0`) and water (`BAKED_SEA`, maps with a sea or lake). With all three the program needs 62 registers on the Mali-G52, which halves occupancy; any two fit in 31. `debug.df.nobake=1` / `DF_NOBAKE=1` turns the baked ground off and draws terrain with the full shader.
