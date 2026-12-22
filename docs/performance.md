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

Soldiers wear one of the thirteen characters in `soldier.looks`. Each is one skinned mesh with one material, so each soldier is still one draw. PC draws 10k triangles close up, phones load the 5k `<name>.phone.*` files, and both step down to 2k, 1k and 500. A character keeps the pose it was modelled in: `<name>.fit` holds one matrix per bone that maps that pose onto the shared skeleton, so the mesh and its texture are never bent or re-baked. The animations load once from `characters/soldier.glb` and drive all of them.

To add an operator (the loaded mask in `soldier.Rig` holds up to 16):

1. Put its files from the table below, plus `vmhands_<name>.jpg` and `.etc`, in `src/client/assets/characters/`.
2. Raise `settings.character_count` and add a `colors_<name>` line in `settings.fields`.
3. Add its file name and title to `soldier.looks` and `soldier.look_names`, and its theatre to `profileview.theatres`. The build fails until all of them match the count.

Append new operators at the end: players and servers send the index. An index the game does not know is drawn as the first operator.

| File | What |
|---|---|
| `characters/<name>.glb` | LOD0, about 11.6k triangles, with the 2048 base JPEG for desktop |
| `characters/<name>.lod1.glb`, `.lod2.glb` | about 3k and 1k triangles, no texture (they borrow LOD0's) |
| `characters/<name>.m1.etc` | the base texture for Android: ETC2 at 1536 with mips |
| `characters/<name>.mask.png`, `.mask.etc` | part mask for player colours: R uniform, G gear, B gloves and boots |
| `characters/<name>.parts` | the mean brightness of each masked part (three floats) |

Meshy exports go through `tools/blender/characters/meshy/rigfit.py`. Characters that only exist as a front and back picture are built with `tools/blender/characters/fromimage` (`free.py`, `seal.py`, `shape.py`, `unwrap.py`, `paint.py`) from a TripoSG mesh. `tools/blender/characters/faces.py` draws the head portraits in `ui/faces.png`, and `register.py` adds a character to the roster.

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
- a code: the ground layer index times 16 plus a 0 to 15 detail weight. The weight is the layer's contrast, lowered where pave or snow covers it. Layers 14 and 15 use footway and road grain. Maps that can never emit either layer skip that shader branch.

## Files

`tools/rebake.sh <map|all>` writes, for each map, into `src/client/assets/textures/`:

| file | contents | size |
|---|---|---|
| `<map>_lit.etc` | the lit colour, ETC2 RGB, 1024x1024 with mips | 0.7 MB (0.3 to 0.56 MB after the APK's zstd) |
| `<map>_lit.bin.zst` | 2048x2048 code bytes after a 12-byte header (size, key) | 18 to 123 kB |

The high bit of the size word marks an expanded-chroma lightmap. Suburb uses this encoding to reduce colour patches on neutral paving. Its RGB channels store three times their distance from the mean before ETC2 compression. The shader reverses that linear transform after filtering. The remaining 31 bits hold the classifier width. Existing unflagged files retain their original RGB interpretation.

The two racing maps also ship a separate `<map>_road_lit.etc` and a header-only `<map>_road_lit.bin.zst`. The offline baker averages the rough asphalt sun reflection over eight shallow viewing directions. This is an approximation for dry midday asphalt. Moving casters still sample the dynamic shadow atlas. Their shadow colour comes from the upward sky irradiance evaluated once per map.

Keep the matching colour and code files together in Git. Release builds package these files directly.

```
zig build --release=fast -p zig-out
tools/rebake.sh all          # or one map: tools/rebake.sh japan
```

The script queues one hidden midday game per map through `tools/gamelock.sh`. `JOBS` limits the queue and `GAME_SLOTS` limits simultaneous game processes. Each game renders its lighting into `DF_GROUNDGEN` and exits. The script checks the outputs before `tools/rebake.py` compresses them.

## Refreshing a changed map

After moving scenery or changing the terrain, rebuild the desktop game and refresh visibility and lighting together. For Suburb, Desert and Islands, run the following with the same Python dependencies as the ground baker. Set `PYLIB` to the directory containing `etcpak` if it is outside the system Python installation.

```sh
zig build -Drelease -p zig-out
tools/pvs.sh zig-out japan desert islands
tools/bake.sh japan --lighting
tools/bake.sh desert --lighting
tools/bake.sh islands --lighting
```

The visibility tool updates both world cells (`.bin`) and prop masks (`.props`) on these maps. Without map arguments it refreshes all maps. Rebuild the game after generating assets to package the new files.

The lighting pass samples 512 directions for ground occlusion and 768 for the directional light volume offline. It captures reflection probes with the previous probes disabled, then renders the ground using the new sky and occlusion textures. It leaves shared mesh AO files alone. The sample counts do not change texture dimensions or per-frame shader loops. Running `tools/rebake.sh` alone reuses the installed sky and occlusion data.

## When to rebake

The key in the `.bin` header is a hash of the map's ground paint, its terrain heights on a 64x64 grid and the terrain layer settings in `terrainlib.zig`. When the game finds a file whose key does not match, it logs `GROUND: baked ground file is stale` and bakes at load instead (about the same picture, it costs load time). Rebake after changing a map's terrain, ground paint, terrain layers, the terrain shader, the sun, or anything that casts static shadows onto the ground (props, buildings). The key does not cover props, so after moving props rebake by hand.

## At load

Android loads valid midday files (`GROUND: loaded <map> in N ms` in logcat). Other environments, missing or stale data, and normal desktop rendering use a 2048x2048 render target at load (`GROUND: baked <map> in N ms`). Frontier Racing falls back to live terrain shading. The racing road shader also falls back to live lighting if the road files are unavailable. On desktop, `DF_LITFILE=1` tests packaged lighting when the matching ETC2 and classifier files are staged beside the other textures. `debug.df.nobake=1` / `DF_NOBAKE=1` turns the baked ground off and draws terrain with the full shader.

## Android program cache

Large GLES programs can spend seconds linking on a Mali-G52. The Android renderer caches driver binaries in the app cache directory and logs a `SHADER: cache hit` when a program is restored. The cache key includes the final vertex and fragment sources, the GPU and the driver version. Change the seed in `programcache.zig` if the engine changes pre-link attribute bindings. A restored program needs fresh attribute and uniform locations. Keep the default locations in sync with raylib's `LoadShaderFromMemory`.

The cache holds at most 256 entries with a 128 KiB payload cap per entry. Unsupported drivers, a missing cache directory, malformed files and failed links fall back to the GLSL source. Record the first launch after changing shaders separately from replays. A fresh app process can still have warm driver and app caches.

Mobile races prepare the full-screen colour grading variants, lens flare and vehicle boost material at race start. A violet boost can bypass the colour lookup table and need several programs in a few frames. When checking for hitches, look for shader links between the first and last measured frames. A fast average can hide a long frame on the first boost.

In dry daylight the scenery programs can omit inactive rain and lamp calculations. Clear air and distance haze use different variants. Foliage still uses the alpha-tested depth pass. Only batches with no range fade or complementary cards can skip the screen coverage mask.

## Android packed geometry

Android's asset packer rearranges selected GLB streams before Zstandard compression. DFI1 stores deltas for 16-bit triangle indices in blocks of up to 512 entries. DFI2 can also group the two zero padding bytes of each 8-byte quantized VEC3 at the end of the range. The final table lists offsets and counts in little-endian order. The high count bit identifies a padded range. The GLB length field excludes the table.

`src/client/pack.zig` validates the entire table, restores the streams in place and returns the original GLB length to the loader. The same path handles members of prop archives. `tools/assetcheck.sh` compares restored bytes. Keep the packer, runtime decoder and checker in sync. Loose files and desktop builds retain standard GLBs. When refreshing Android assets, ship the corresponding native library with them.

Android vehicle archives contain only grouped body LODs and far meshes. The packer leaves preview models, textures and metadata individually accessible. Each inflated vehicle archive is limited to 3 MiB including tar headers and padding. Larger groups stay separate. Check both the first garage preview and loading all the vehicle parts when changing this grouping.

## Android prop detail levels

The prop loader reads each `.lods` file in order. Each numeric error corresponds to one numbered mesh. An optional `mobile` token starts an Android-only suffix. Desktop stops there, and the token consumes no mesh number. For example, `0.03569 mobile 0.10556` loads the first level on both platforms and the second only on Android. The same projected error test and hysteresis select the level at runtime. The Suburb allowlist for levels 6 and 7 matches the filename without its kit directory or extension.

Count the instances at each level and include repeated passes before changing geometry. In Forest Race a distant boulder with 169 triangles accounted for about 25,000 triangles per frame across the measured route and match. The Android distance variants bring the boulder to 61 triangles, the small rock to 26, and the fallen tree to 184. Their closer meshes remain available. Each retained vertex keeps its source texture coordinates, normal, colour and ambient occlusion byte. Rebuild the matching `.ao` alongside any changed vertex order.

The Forest kit uses Android-only distance meshes for grass tufts (180 → 139 triangles) and ferns (136 → 124). Both keep the original vertex attributes and matching baked occlusion values at retained vertices. The first level is mobile-only, so these files start with `mobile`. A simplified mesh can lose a long thin blade even when the simplifier reports a small error.

Run `tools/meshlod/check_surface.py` with NumPy and the same `MESHOPT_LIB` as the mesh generator. It tests both directions between the original and reduced surfaces in model units. If all three corners of one triangle lie within tolerance of the same target triangle, convexity puts the entire source triangle within tolerance. Otherwise the tool subdivides it. An unresolved result at the subdivision limit fails the check. These tolerances allow for the 12% LOD hysteresis by dividing the stored error by 1.12 and rounding down.

```sh
kit=src/client/assets/props/forest
python3 tools/meshlod/check_surface.py "$kit/tuft.glb" "$kit/tuft.lod1.glb" 0.01964
python3 tools/meshlod/check_surface.py "$kit/fern.glb" "$kit/fern.lod1.glb" 0.0324
```

Use [Android’s geometry guide](https://developer.android.com/games/optimize/geometry) for silhouette and screen coverage checks. The [meshoptimizer simplification guide](https://meshoptimizer.org/#simplification) explains how vertex attributes and protected seams affect the result. Confirm that each level loads, compare full-size gameplay frames around transitions and time the uninstrumented build on the A21s. Run `bash tools/assetcheck.sh zig-out/ironflare.apk` to check the packed assets against the checkout.

## Screen mobile shaders before a phone run

Build the Android release and point `MALIOC` at Arm's Mali Offline Compiler
if it is outside your PATH. The tool uses the compiler's JSON performance
report. It reads the GLES sources from the packaged ARM64 library, inserts
the shared lighting code and uses the same weather flags as `sceneShader`.
The generic model shaders keep their runtime weather branches. The hand
program follows the scenery weather mode.

```sh
zig build -Dandroid -Drelease -p zig-out
python3 tools/mali_scene.py zig-out/ironflare.apk
python3 tools/mali_scene.py --mode hazy
python3 tools/mali_scene.py --mode weather
python3 tools/mali_scene.py --stage vertex
```

Add `--link` to an APK fragment run to check each selected program
with `glslangValidator` before measuring it. This catches vertex and
fragment interface mismatches that separate stage reports can miss.
For instance, `python3 tools/mali_scene.py --link --shader 'wall-*'`
checks both shadow filters for clear weather. Use `--mode hazy` and
`--mode weather` to cover the other two lighting configurations.

Run `python3 tools/mali_scene.py --link --lighting-bypass` for the
offline control. It returns the textured base colour after the material
layers and before model and scenery lighting. It skips shaders without
that lighting stage. This also lets the compiler remove unused inputs and
reads, so the difference includes more than lighting arithmetic. The
diagnostic exists only in the analysis tool.

For quick comparisons, extract a program once from a current APK. Use a
fresh directory for each export. Copy the assembled GLSL, edit the copy
and compare both files directly. No rebuild or device is needed between
edits. Repeat `--shader` to select multiple names or quote a glob such as
`'wall-*'`. Standalone inputs need distinct filenames and a shared stage.

```sh
export TMPDIR="$HOME/ssd/tmp"
work=$(mktemp -d "$TMPDIR/ironflare-shaders.XXXXXXXX")
python3 tools/mali_scene.py --shader view-open --export "$work/clear"
cp "$work/clear/view-open.frag" "$work/candidate.frag"
# Edit candidate.frag before comparing.
python3 tools/mali_scene.py --source "$work/clear/view-open.frag" "$work/candidate.frag"
```

Apply promising edits to the renderer, then check the rebuilt APK again.
An offline report cannot measure actual overdraw, runtime branch frequency,
frame pacing or FPS.

The default mode is clear combat lighting on Mali-G52. Compare the same
named rows before and after a change. The table shows work registers,
occupancy, spill bytes and longest-path cycles for arithmetic, load/store,
varying interpolation and texture sampling. It covers the model, first-person,
prop and foliage fragment programs, including the wall and fade variants.
The three general instancing fallbacks keep their runtime branches. The
two dry baked ground programs omit pebbles. Alpine also omits pavement.
`ground-suburb-bank` includes the wet bank path used when a chunk's
bounds extend below the waterline. The packed first-person material is
specific to clear weather and uses the rigid vertex program.
Keep these flags in sync with `terrainShader` and `terrainlib.setFor`.

Use `--stage vertex` to check rigid meshes, the three-joint hand rig,
animated models, instanced scenery, walls and shadow casters. The model
shader includes a runtime skinning branch. Its longest path assumes all four
joint matrices are fetched, even if the mesh uses fewer influences.
On the G52, malioc reports position and varying work separately. The
vertex rows have no fragment interpolation pipeline, shown as a dash.
Weather flags apply only to fragment programs.
The presence of a shader in the APK does not tell you how often it runs.
Check the cost of the complete frame on the A21s at fixed scale 1.00.

## Suburb at native resolution on the A21s

The 16 December 2026 comparison used the same simulation path and fixed
1600 × 720 rendering. Each launch measured 900 route frames with 15 bots
and 450 match frames with 16 bots, after 120 warm-up frames per phase.
The first and last normal runs bracket the temporary shader and draw
switches. Match times are calculated from average FPS.

| Diagnostic | Route FPS | Match FPS | Match mean ms | Match p95 ms |
|---|---:|---:|---:|---:|
| Normal | 42.38 | 41.28 | 24.22 | 31.95 |
| Mipmapped bilinear on ordinary props | 42.50 | 41.48 | 24.11 | 31.68 |
| Solid colour on non-leaf scenery | 54.22 | 52.71 | 18.97 | 25.12 |
| Unlit textured scenery | 50.82 | 49.52 | 20.19 | 26.39 |
| Bypass material shadow tests | 46.71 | 45.53 | 21.96 | 29.20 |
| Skip cutout colour batches | 44.68 | 44.39 | 22.53 | 29.53 |
| Native scene texture | 45.15 | 44.46 | 22.49 | 28.49 |
| Force blending on | 38.47 | 37.73 | 26.50 | 34.21 |
| Normal repeat | 42.40 | 41.34 | 24.19 | 32.09 |

The shadow test kept the baked ground and shadow rendering. The cutout
test kept the depth prepass. Removing shading can also remove texture reads
and vertex outputs. These savings overlap. The solid-colour test still
exceeded the 16.67 ms budget.

Sixteen samples of the original opaque pass confirmed framebuffer zero,
no MSAA, blending off, depth writes on and LEQUAL depth testing. The main
prop stream contained 51 to 211 of 1,668 instances. It uses one upload
per frame across both batch lists and rotates three buffers. The route
already uses cell visibility, per-instance visibility masks, occluders,
frustum tests and projected error for LOD.

In separate G52 counter captures, median fragment overdraw on the route
was 1.37× on Suburb and 1.20× on Alpine. Non-fragment queue utilisation was
36.1% and 21.2% respectively. The sample-cull rate was higher on Alpine
(23.5% versus 18.9%). Compare these with submitted triangles and actual
frame times before changing any mesh budgets.

### Full-resolution scene buffering

On the SM-A217F, Suburb now reuses the two existing scene targets at
scale 1.00. The renderer discards the offscreen depth attachment, copies
the completed colour buffer with a nearest framebuffer blit, and draws
the HUD on the display. Other devices, maps and lower scales retain their
previous paths. The adaptive resolution policy is unchanged.

On the same diagnostic APK, direct rendering averaged 41.45 FPS in the
match. The texture copy reached 44.14, an opaque texture copy reached
44.37 and the framebuffer blit reached 44.68. All paths used a 1600 × 720
viewport, 24-bit depth and zero multisamples. The ordinary blended copy
darkened previously composited effects. With the blit, 74 of 6,912,000
pixels across six fixed-wind frame pairs changed by more than eight levels
in any RGB channel. The comparison includes the HUD clock.

Two endurance runs repeated the 450-frame camera path with continuous
16-bot simulation after the route and warm-up. Only the test packages
looped the match and logged window results.

| Path | Match frames | Seconds | FPS | Mean ms | First 4,500 FPS | Last 4,500 FPS | Peak sampled PSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | 36,450 | 900.03 | 40.50 | 24.69 | 41.88 | 37.59 | 157.99 MiB |
| Buffered | 40,050 | 912.63 | 43.88 | 22.79 | 44.55 | 42.49 | 158.28 MiB |

Throughput uses cumulative window numbers and elapsed time. One intermediate
window summary was missing from the buffered log. Deduplicated SurfaceFlinger
presentation timestamps covered 36,391 and 40,039 intervals respectively,
giving 40.49 and 43.88 displayed FPS. Intervals over 25 ms fell from 47.22%
to 36.41%. Display p95 remained 33.43 ms. Both runs slowed after roughly ten
minutes. Android thermal status remained zero in the 30-second samples.
The cause of the slowdown is unresolved.

### Signed builds

The control used one launch. The buffered build used two. FPS uses total
frames divided by time, percentile columns average the reported percentiles
and PSS uses the largest end sample in each group.

| Path | Phase | FPS | Mean ms | Median ms | p95 ms | 1% low FPS | Triangles | PSS MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | Route | 42.26 | 23.66 | 23.47 | 30.97 | 26.69 | 107,247 | 144.4 |
| Direct | Match | 41.48 | 24.11 | 23.96 | 31.67 | 28.05 | 111,194 | 144.4 |
| Buffered | Route | 45.40 | 22.03 | 21.63 | 27.94 | 30.55 | 107,285 | 146.5 |
| Buffered | Match | 44.59 | 22.42 | 22.23 | 28.05 | 31.20 | 111,217 | 146.5 |

The packaged assets and shader estimates matched. The small increase in
reported submissions was 38 triangles on the route and 23 during the
match, under 0.04% in each case. The measured draw counts stayed at 92
and 94. No meshes, culling rules, LOD thresholds or draw distances changed.

### Suburb model and wall costs at native resolution

On 17 December, the first control on the Galaxy A21s ran the Suburb match
at 44.87 FPS (22.29 ms). Hiding scenery brought it to 58.24 FPS. Hiding
first-person geometry alone brought it to 54.15 FPS. Removing just the
lighting from the rigid first-person meshes in a separate shader test
saved 2.68 ms against that build's control. Each test used the same camera,
simulation and fixed scale of 1.00. These savings overlap.

The Android renderer keeps the original mesh detail, shadow samples,
baked lighting and view distance. Three changes target that workload.

- The first-person hand rig always supplies joints 0, 1 and 2 in that
  order. Read their matrices directly and keep the same weights and
  inverse-transpose normal transform. The generic program handles custom
  outfit tints, cutouts, normal maps and missing rig or shader data.
- At load time, put indexed first-person triangles into 32 depth bins
  along local −Z. The sort is stable within a bin. The mesh retains the
  same vertices, winding, triangles and draw calls. There is no per-frame
  sorting or extra depth pass.
- The static Suburb wall shader skips wind and atlas-coordinate decoding.
  The existing layer mask still selects painted surfaces. Atlas finishes
  and lit panes use the general path.

On Mali-G52, the Offline Compiler estimated 2 load/store cycles for hand
position work and 19 for varying work, down from 19 and 36 on the general
skinning path. Estimated occupancy rose from 50% to 100% for both vertex
stages. The clear hand fragment shader used 15.47 arithmetic cycles on
the longest path, versus 37.67 for the general opaque model shader. The
wall position and varying estimates changed from 2.00 and 8.50 arithmetic
cycles to 0.92 and 6.92. These are static estimates.

| Temporary test | Route FPS | Match FPS | Match mean ms | Match p95 ms |
|---|---:|---:|---:|---:|
| Control | 45.33 | 44.50 | 22.47 | 28.20 |
| Three-joint hands | 46.15 | 45.47 | 21.99 | 27.79 |
| 32 depth bins | 45.83 | 45.02 | 22.21 | 27.92 |
| Static wall shader | 46.09 | 45.16 | 22.14 | 27.69 |
| Tighter occluder depths | 45.26 | 44.50 | 22.47 | 28.08 |
| Control repeat | 45.37 | 44.47 | 22.49 | 28.38 |

The occlusion trial removed 15 of 111,217 triangles per match frame and
left FPS unchanged. The renderer retains its original occlusion test.

#### Signed build and sustained comparison

The signed control ran once and the updated APK ran twice. The table
uses total frames divided by elapsed time, averages the per-run p95 and
1% low figures, and takes the highest end-of-run PSS from dumpsys.

| Build | Phase | FPS | Mean ms | p95 ms | 1% low FPS | PSS MiB |
|---|---|---:|---:|---:|---:|---:|
| Before | Route | 45.49 | 21.98 | 27.70 | 30.87 | 146.43 |
| Before | Match | 44.87 | 22.29 | 27.99 | 31.10 | 146.43 |
| After | Route | 47.41 | 21.09 | 26.94 | 31.52 | 145.60 |
| After | Match | 46.46 | 21.52 | 27.40 | 32.52 | 145.60 |

Both builds submitted 107,285 triangles in 92 draws on the route and
111,217 in 94 draws during the match. The packaged assets matched by
SHA-256. The APK grew by 4,207 bytes. In six pairs of fixed-wind frames,
90 of 6,912,000 pixels differed by more than eight levels in any RGB
channel. One changed by 81 levels. These captures cover midday.

A separate instrumented build repeated the same 450-frame path as the
earlier endurance test, with 16 bots in continuous simulation. Elapsed
time excludes loading, warm-up and the initial route.

| Renderer | Seconds | Frames | FPS | Mean ms | First 4,500 FPS | Last 4,500 FPS | Peak sampled PSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Buffered | 912.63 | 40,050 | 43.88 | 22.79 | 44.55 | 42.49 | 158.28 MiB |
| Buffered with three changes | 911.14 | 41,850 | 45.93 | 21.77 | 46.52 | 44.39 | 157.74 MiB |

SurfaceFlinger recorded 41,805 intervals at 45.92 displayed FPS.
The final display poll ended 0.80 seconds before the game timer. Both
runs have complete display samples for the first 15 minutes. The update
was ahead in all 15 minutes, ending at 44.18 versus 42.35 displayed FPS
in minute 15. Intervals over 25 ms went from 36.41% to 30.40%. Display p95 was
33.42 ms. At native resolution the updated build still needs to save
4.82 ms per frame for 59 FPS and 5.10 ms for 60 FPS.

### Suburb wall lighting and draw order

The next A21s comparison kept the native 1600 × 720 target, 16 bots and
the same camera path. It used the following changes on mobile Suburb.

- Pack sky visibility and prop height into the spare components of the
  two wall lighting vectors. Keep material and sign textures. Only the
  one-sided architecture shader without window lighting uses this layout.
- Put fully opaque instances at the front of mixed building batches.
  The existing fade shader handles the remaining instances. The shared
  transform stream still uploads once per frame.
- Draw opaque first-person geometry before scenery so the depth buffer
  can reject covered fragments. Restore world projection and depth range
  before culling. Draw flashes after the world. The previous order still
  handles post-processing, launchers, third-person views and vehicles.

The Mali-G52 compiler estimated 6.70 arithmetic and 2.38 interpolation
cycles on the longest clear wall fragment path, down from 6.97 and 2.62.
For its vertex varying pass, the load/store estimate fell from 32 to 27
cycles. The vertex position estimate changed from 0.92 to 1.00 arithmetic
cycles. All 109 fragment and vertex combinations across the three weather
configurations linked with glslangValidator. No spill was reported.

Each short test measured 450 frames after the route and warm-up. The
reference for the culling and flat-ground tests already packs the wall
data. The draw-order tests also separate the opaque instances.

| Change | Match FPS | Mean ms | Triangles | Draws |
|---|---:|---:|---:|---:|
| Original wall shader | 46.42 | 21.54 | 111,217 | 94 |
| Packed wall data | 47.25 | 21.16 | 111,217 | 94 |
| Culling reference | 47.48 | 21.06 | 111,217 | 94 |
| Cull back-facing building triangles | 47.61 | 21.00 | 106,857 | 94 |
| Separate opaque instances | 47.94 | 20.86 | 111,217 | 98 |
| Ground reference | 47.44 | 21.08 | 111,217 | 94 |
| Merge flat ground patches | 47.55 | 21.03 | 106,472 | 94 |
| Draw-order reference | 47.91 | 20.87 | 111,217 | 98 |
| Foreground first | 48.97 | 20.42 | 111,217 | 98 |
| Draw-order reference repeat | 47.89 | 20.88 | 111,217 | 98 |

The match gained little from the extra index ranges or second ground
mesh. Both were dropped. In another test the foliage depth pass raised
the match from 42.68 to 47.96 FPS. An additional building depth pass
reduced it to 46.35 FPS.

To isolate lighting cost, temporary shaders returned the textured base
colour before lighting. The reference ran at 47.96 FPS, the wall bypass
at 54.46, the rigid foreground bypass at 53.51, and all five model and
scenery bypasses together at 59.66. The baked ground was still active.
These tests change the image, and their savings overlap. The signed APK
contains none of these overrides.

#### Where lighting work runs

| Stage | Work and limits |
|---|---|
| Offline | Build the ground light field, ambient occlusion, directional visibility and reflection data. The APK checks compare the assets by SHA-256. |
| Map load | Reuse the prebuilt material layers and mipmaps. Load linked programs from the driver cache when compatible. |
| Environment changes | Select clear, hazy or weather shaders. Retain the shared irradiance coefficients, light colors, fog and weather inputs. Keep the static shadow cache tied to the lighting and scene state. |
| Frame | Update the camera, shadow transforms and moving casters. Cull using the existing visibility tests. The foliage depth pass stays enabled. |
| Visible object | Submit transforms and material masks once through the existing instance stream. Split a mixed batch only at the opaque boundary. |
| Material | Select the packed foreground program only for opaque, non-emissive Suburb surfaces with a combined occlusion, roughness and metalness map in clear weather. Retain the fallback for other materials and failed links. |
| Vertex | Transform positions and shadow coordinates at high precision. For suitable architecture, read sky visibility and evaluate broad irradiance and BRDF terms. Pack the values into existing interpolators. |
| Fragment | Retain material textures, normal detail, contact shading, static and moving shadow comparisons, sharp highlights, reflections, tone mapping and fog. |

The near shader reuses the normalized perturbed normal. Its far fade
begins at 120 metres and the foreground projection ends at 50 metres.
It retains the texture-driven roughness and metalness. In the split-sum
BRDF the two fitted coefficients add to `1 - 0.55 * roughness`. This
cancels the view-dependent terms in that sum only. The two coefficients
still contribute separately to the Fresnel response. The shader folds
the constant half-pi factor into the direct light term and uses a bounded
polynomial for the two sky lookup angles. The reflection and probe
samples, mip selection and shadow taps remain in place.

Suburb terrain groups that touch the water level use a different shader
from dry ground. The guarded variant checks wet banks first. On the
remaining fully rough surfaces the grazing term contains a zero factor.
Clamping matches the dry path and avoids a linear-to-display round trip.
The old exponents multiply to 0.9999, so this can change rounding. The
two guarded trials measured 49.65 and 49.52 FPS against 49.33 and 49.43.
Across six paired captures its largest channel difference was 6/255.
Other roughness values use the full correction.

#### Shader evidence

Run `python3 tools/mali_scene.py --mode clear --link` against the APK in
`zig-out`. Use `--mode hazy` and `--mode weather` for the other conditions,
`--stage vertex` for vertex costs and `--lighting-bypass` for the offline
diagnostic. The bypass retains material sampling and exits before sky
occlusion. The tool reconstructs shader strings from the APK, links
the selected vertex and fragment sources with glslangValidator and
passes them to Arm Mali Offline Compiler for the G52.

A separate phone build saved the game's own linked GLES programs with
`glGetProgramBinary`. Each shader was matched by hashing its assembled
source. Mesa's Bifrost disassembler decoded the fragment blocks of the
A21s driver's MPB2 programs. Counts below exclude NOPs and auxiliary
blocks and include both sides of branches. These counts describe the
driver output. The number of operations executed varies by pixel.

| Clear fragment program | Non-NOP operations | Log | Exp | Texture | Branch |
|---|---:|---:|---:|---:|---:|
| Packed wall data | 285 | 6 | 6 | 5 | 10 |
| Wall lighting bypass | 83 | 0 | 0 | 3 | 3 |
| General rigid foreground | 856 | 16 | 18 | 12 | 15 |
| Material specialization before fitting reflection angles | 780 | 13 | 15 | 11 | 11 |
| Rigid lighting bypass | 11 | 0 | 0 | 1 | 0 |
| Packed foreground with fitted angles | 744 | 13 | 15 | 11 | 11 |
| Scenery before material specialization | 2,126 | 14 | 17 | 33 | 31 |
| Scenery after material specialization | 1,876 | 14 | 17 | 28 | 30 |

Six separate material-mask captures measured visible wall coverage from
11.58% to 74.82% of the native screen. Rigid foreground coverage ranged
from 2.16% to 2.94% and hands from 1.04% to 1.67%. These are lower bounds
after HUD drawing. They cannot count fragments rejected by depth or
overwritten during rendering. For example, varying the shading on the
whole foreground also changes register pressure and branch execution.

A separate GL trace sampled eight match frames with no capture calls.
The driver saw 162.5 draws, 434.5 program changes including unbinds,
1,270.5 uniform writes, 3 location lookups, 369.75 texture binds, 40.25
buffer subdata calls and one buffer data call per frame on average.
This includes shadows, UI and compositing. The game's narrower scene
counter reports 98 draws. Each trace sample had one native blit and
six framebuffer binds. There were no readbacks or finish calls in
those samples. Avoiding unbinds in raylib fell to 48.84 and 48.77 FPS
against 49.02 and 48.92. The signed build keeps the existing binding
path and the previously measured native double buffer.

A more aggressive vertex lighting trial reached 50.07 FPS. It changed
146,740 pixels by more than eight levels at the near wall. That version
and alternatives that interpolated the diffuse or specular result were
discarded. One building alone had 1,346 triangles out of 4,000 with
different vertex normals. Assigning one orientation to every triangle
in a building would lose visible surface detail.

#### Scenery materials on Suburb

The phone trace exposed a separate opaque mesh program. It ran an
average of 10.25 draws per sampled match frame. Its diagnostic base-color
path measured 54.88 FPS against 49.44 with full lighting. The difference
includes changes in control flow, texture access and register allocation.
It cannot be added to the wall and foreground bypass deltas.

Six native mask captures put visible coverage for that program between
effectively zero and 16.25%. In the highest-coverage frame 97.4% of its
identified pixels had roughness one and metalness zero. As with the other
masks, these counts omit occluded pixels and include quantization error.

In clear weather without lamps, Suburb routes terrain separately. The
opaque mesh program can omit the detail 1 terrain branch. It still
handles the water surface, wet banks and textured detail 5 patches.
On fully rough nonmetals with no asphalt or road sheen, the factor
multiplying the view-dependent term of `splitSum` is zero. The shader
uses constant indirect coefficients and simplifies the Smith visibility
denominator to `ndl + nv`. It keeps the per-pixel GGX distribution,
Fresnel term, occlusion, sun visibility and material response. Other
materials take the original lighting path.

| Clear solid fragment path | ALU | Load/store | Varying | Texture | Registers | Occupancy |
|---|---:|---:|---:|---:|---:|---:|
| Original | 33.67 | 0 | 2.00 | 10.50 | 64 | 50% |
| Specialized | 26.33 | 0 | 2.00 | 8.00 | 64 | 50% |
| Diagnostic base color on specialized path | 16.00 | 0 | 1.12 | 6.00 | 64 | 50% |

The G52 estimates above describe the longest compiled path. The two
bracketing phone runs measured 49.72 and 49.71 FPS. Omitting unused
terrain code alone gave 50.06 twice. The guarded lighting variant gave
50.58 and 50.78, saving 0.38 ms per match frame on average. Replacing
the remaining GGX evaluation gave 50.56 and offered no additional gain.

#### Foreground shader and hardware counters

The clear packed foreground program contained 744 non-NOP
operations, 11 texture operations and 11 branches. The G52 offline
estimate for the longest fragment path fell from 20.83 to 17.83
arithmetic cycles with the same 5.50 texture and 1.88 varying cycles.
Both versions used 64 work registers at 50% estimated occupancy. Neither
spilled. The wall shader used 31 registers at 100% estimated occupancy.
All 109 lit combinations and 88 offline bypass combinations linked
across three weather configurations without reported spills.

The comparison below uses the median of the half-second samples wholly
inside the 16-bot segment. Arm libGPUCounters ran in separate APKs
containing the original or updated game library and a sampling wrapper.
There were 17 reference samples and 16 updated samples.
The G52 reported one core. Counters overlap in time and cannot be added.

| Counter | Reference | Updated |
|---|---:|---:|
| Core utilization | 99.05% | 98.77% |
| Fragment queue utilization | 98.36% | 97.61% |
| Non-fragment queue utilization | 39.73% | 40.35% |
| Overdraw | 1.24× | 1.23× |
| Early depth/stencil test rate | 64.14% | 63.66% |
| Early depth/stencil kill rate | 20.85% | 21.45% |
| Arithmetic utilization | 53.76% | 55.14% |
| Texture utilization | 25.84% | 27.85% |
| Varying utilization | 15.42% | 15.16% |
| External bus read stall rate | 0.19% | 0.22% |

The fragment queue stayed busy across both builds. The low external read
stall rate gives little reason to reduce texture quality. A diagnostic
switch to approximate the display transfer saved 0.178 ms in one order
and cost 0.073 ms in reverse. The original power curve remains enabled.
The A21s now keeps an explicit High setting at native resolution and
defaults to native benchmark scale. Explicit lower presets still work.

#### Visual checks

Separate capture builds used identical scene clocks, fixed wind and
simulation frames 310, 311, 714, 960, 1280 and 1480. The 60 pairs cover
eight Suburb environments and two Islands environments for the shoreline.
Both sides used 1600 × 720. The aggregate RGB mean absolute error was
0.00807 of 255. Mean luma SSIM across non-overlapping 8 × 8 blocks was
0.9999604 and the lowest frame scored 0.99981561. Across 69,120,000
pixels, 14,352 differed by more than eight levels on at least one
channel and 489 differed by more than 24. The largest cluster occurred
around player labels on the Galaxy night frame. These measurements include
HUD and timer changes. The average difference between adjacent-frame
changes at frames 310 and 311 was 0.00960 levels. This samples movement
but does not test every possible camera path.

#### Signed release comparison

The A21s ran the original build, the updated build twice, then the
original again. Each APK passed signature verification. Comparing the
uncompressed entries by SHA-256 found that only the arm64 game library
changed outside the signing metadata. The reference and updated builds
used the same 1600 × 720 scale, camera sequence, lighting and game data.
The 900-frame route and 450-frame 16-bot segment each followed 120
warm-up frames. The tables use elapsed time for equal frame counts.
Percentiles are means of the two per-run percentiles.

| Workload | Run 1 FPS | Run 2 FPS | Combined FPS | Mean ms | Median ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original route | 47.37 | 47.38 | 47.37 | 21.11 | 20.74 | 26.85 | 29.76 |
| Updated route | 51.54 | 51.48 | 51.51 | 19.41 | 18.96 | 24.76 | 27.87 |
| Original match segment | 46.66 | 46.54 | 46.60 | 21.46 | 21.13 | 27.30 | 29.87 |
| Updated match segment | 50.59 | 50.79 | 50.69 | 19.73 | 19.41 | 24.81 | 27.58 |

The match segment saved 1.73 ms per frame. Average scene submissions
changed from 94 to 98 draws and stayed at 111,217 triangles. The route
changed from 92 to 96 draws with 107,285 triangles in both builds.
These short samples still miss the 16.67 ms target.

A separate GL trace confirmed a 1600 × 720 EGL surface and viewport.
After the sustained and live tests, the signed release was reinstalled.
Its two final short match segments ran at 50.44 and 50.64 FPS.
The installed APK matched the release SHA-256 and all 33 benchmark
properties were empty after testing.

#### Warm-device measurements

A release-optimized timing build repeated the 450-frame camera sequence
with a continuous simulation. The benchmark advances the simulated
clock by 1/45 second per frame, keeps 16 active bots and does not run
the normal round clock. The following comparison uses the same measured
window definition as the previous sustained run. The updated build also
records per-frame timing in a fixed buffer and writes it after measurement.
Capture and hardware counter builds run separately.

| Suburb, native High | Previous | Updated |
|---|---:|---:|
| Measured seconds | 911.14 | 911.00 |
| App frames | 41,850 | 45,450 |
| App FPS | 45.93 | 49.89 |
| Mean frame time | 21.77 ms | 20.04 ms |
| SurfaceFlinger FPS | 45.92 | 49.89 |
| Display p95 | 33.42 ms | 33.41 ms |
| Display intervals above 25 ms | 30.40% | 20.10% |
| First 4,500 frames | 46.52 FPS | 50.83 FPS |
| Last 4,500 frames | 44.39 FPS | 47.95 FPS |
| Peak sampled PSS | 157.74 MiB | 160.84 MiB |
| Highest sampled Android thermal status | 0 | 0 |

SurfaceFlinger timestamps were deduplicated and limited to the
measured portion. The update was faster in all 15 complete minutes.
Of 45,433 displayed intervals, 9,133 exceeded 25 ms. Rounding each
interval to the nearest number of 60 Hz refreshes gives an estimated
9,151 missed refresh opportunities. The mean frame budget deficit was
3.38 ms. Across the last 4,500 frames it grew to 4.19 ms.

| Updated measurement, ms | Mean | Median | p95 | p99 |
|---|---:|---:|---:|---:|
| App frame | 20.04 | 19.62 | 25.75 | 28.88 |
| Display interval | 20.05 | 16.69 | 33.41 | 33.46 |
| Main-thread CPU through scene submission | 12.92 | 12.93 | 17.06 | 19.31 |
| Wall time over that work | 14.15 | 14.20 | 18.53 | 20.91 |
| Frame completion including HUD and swap | 5.80 | 5.57 | 11.71 | 14.25 |
| Simulation | 1.36 | 1.19 | 2.73 | 4.05 |
| Scene submission | 8.74 | 8.62 | 12.62 | 14.65 |

The rows overlap. Main-thread CPU uses the thread CPU clock and excludes
worker execution. Frame completion includes HUD work, driver calls,
presentation and query handling. Between the first and last 4,500 frames
its mean rose from 5.18 to 7.02 ms, while the main-thread CPU measurement
fell from 13.16 to 12.62 ms. The samples cannot establish a cause for
the slowdown. Android reported thermal status zero throughout.

The driver advertised 64-bit timestamp and elapsed queries. With
asynchronous timestamp reads and disjoint checks, 463 of 464 two-second
log samples reported 0.00 ms for the entire scene. Those timestamps
are unreliable. No elapsed GPU times are inferred from them or from
CPU submission measurements.

Across 101 repetitions, the slowest 30-frame section was frames
1350–1379, where the camera looks into the center of the map. It took
25.11 ms on average with about 139,858 triangles and 111 scene draws.
Frames 1560–1589 took 16.41 ms with 75,658 triangles and 73 draws.
The heavier section also spent 15.07 ms of main-thread CPU time before
frame completion. The difference includes both geometry and screen
coverage. These timings alone do not isolate the contribution of each.

#### Full offline round

A separate release-optimized build used scripted movement and camera
input, ordinary respawns and the live match clock through the results
screen. The app recorded 32,491 frame intervals in a ten-minute round.
The first interval was 550.11 ms and included the transition into play.
That sample had 15 active bots. All 32,490 later samples had 16. The
app statistics include the transition. The display window starts with
the round clock and spans about 599.5 seconds.

| Metric | Mean FPS | Mean ms | Median ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|---:|
| App | 54.15 | 18.47 | 17.91 | 23.33 | 27.00 |
| Display | 54.19 | 18.45 | 16.69 | 33.39 | 33.45 |

This round averaged 91,372 triangles and 75 scene draws per frame.
Its camera path differed from the sustained route, which averaged
109,838 triangles and 94 draws. Across 32,461 displayed intervals,
3,428 exceeded 25 ms. Peak sampled PSS was 157.35 MiB and thermal
status stayed at zero. The live round still exceeded the 60 FPS app
budget by 1.80 ms on average. There is no paired original build for
this separate round.

### Suburb structure meshes and street lighting

The 17 December follow-up used the Galaxy A21s (SM-A217F) at 1600 × 720,
with the previous fully lit build as the control. The same 900-frame
route and 450-frame match segment used 15 and 16 bots respectively. Both
included a separate 120-frame warm-up. Frame times below are calculated
from equal-length trials.

Removing terrain and local structures together in a diagnostic raised the
match from 50.71 to 57.72 FPS. Omitting terrain alone produced 51.17 FPS.
The two tests change the pixels exposed behind those meshes. That
difference pointed to the structure meshes. Neither test isolates their
GPU time.

Suburb generates its structures from boxes. Equal corners on adjacent
triangles can reuse the same transformed vertex. At map load the existing
mesh indexer compares the exact position, normal, tangent, texture
coordinates and colour. It preserves material seams and triangle order
within each piece. Before separating the road markings, the nine local
meshes went from 51,324 submitted vertex entries to 32,768 unique entries
plus 51,324 16-bit indices. These counts describe stored attributes.
Actual vertex invocations depend on the GPU cache.

The Suburb shader skips highway, gravel and racing paint branches. Its
ordinary material IDs 0–15 encode as even numbers. The street marking
code is 26 and still samples the underlying surface for worn paint. A
separate program handles dry, fully rough, nonmetallic structure meshes
without painted markings in clear conditions without lamps. It retains
the direct highlight, baked occlusion, detail textures and both shadow
tests. The original solid program handles other materials, soft shadow
modes and failed shader links. Ground, water, foliage depth and the
native blit keep their previous paths.

The mesh builder groups markings after the other surfaces in each mobile
Suburb chunk. A mixed final piece uses the complete shader if the chunk
runs out of slots. The smaller bounds of the separate pieces let the
existing visibility checks reject some additional triangles. The asset
files, triangle topology, texture filtering and LOD settings are
unchanged.

| Short match experiment | FPS, first / repeat | Mean ms | Triangles | Draws |
|---|---:|---:|---:|---:|
| Original structure meshes | 50.60 / 50.41 | 19.80 | 111,217 | 98 |
| Share identical vertices | 51.75 / 51.75 | 19.32 | 111,217 | 98 |
| Remove unused race material paths | 51.31 / 51.54 | 19.45 | 111,217 | 98 |
| Both changes and inactive window code removed | 52.50 / 52.51 | 19.05 | 111,217 | 98 |
| Indexed street shader control | 52.51 / 52.44 | 19.06 | 111,217 | 98 |
| Dedicated street lighting, including paint | 53.17 / 53.06 | 18.83 | 111,217 | 98 |
| Split contiguous paint ranges | 52.31 / 52.31 | 19.12 | 110,766 | 116 |
| Shared paint shader in the final comparison | 53.19 / 53.09 | 18.82 | 111,217 | 98 |
| Group markings last within each chunk | 53.55 / 53.51 | 18.68 | 111,062 | 103 |

In the last two rows, the order was reversed for the second trial. The
candidate had p95 frame times of 23.38 and 23.43 ms and p99 of 25.42 and
25.38 ms. Its 900-frame route measured 54.37 and 54.51 FPS. This leaves
2.01 ms per frame to recover in the short match. The signed comparison
and longer measurements below use separate runs.

The culling experiment used the general solid shader. On unindexed
meshes, rejecting planar backfaces reached 51.52 and 51.49 FPS against
50.57 and 50.35. On indexed meshes, combining face and frustum tests
reduced submissions to 102,143 triangles and 97 draws. The match ran at
52.64 and 52.80 FPS against 52.75 and 52.65. The extra index updates and
visibility tests were dropped.

The Mali-G52 compiler estimated 26.33 arithmetic, 2.00 varying and 8.00
texture cycles on the original clear solid fragment shader's longest
path. The corresponding estimates for the street shader including paint
were 17.33, 1.62 and 7.50. Both used 64 registers with 50% estimated
occupancy. Grouping the paint reduced the ordinary street path to 11.37
arithmetic, 1.00 load/store, 1.62 varying and 5.00 texture cycles. It
used 32 registers at 100% estimated occupancy. The diagnostic base-colour
path for this shader took 1.70 arithmetic cycles. All 110 fully lit and
89 diagnostic shader pairs linked across the three weather
configurations. Mali Offline Compiler reported zero spills.

The separate foreground test that reduced registers from 64 to 32 ran at
50.05 and 50.01 FPS versus 50.63 and 50.65 for the control. The reduced
register count alone did not improve this workload.

Separate capture builds produced 48 full-size image pairs, six frames in
each of eight environments. Ten pairs matched exactly. Including the
clock and player labels, mean absolute channel error was 0.00376 on the
0–255 scale. Mean SSIM was 0.999974 and the minimum was 0.999079. 4,318
of 55,296,000 pixels differed by more than eight levels in at least one
channel. The largest differences occurred on the clock and overlapping
player labels. The mean absolute difference between adjacent frame
changes at frames 310 and 311 was 0.00209. These samples cover specific
camera positions and a short motion interval.

Arm libGPUCounters sampled the final renderer independently of the timing
runs. Across 15 half-second samples within the match segment, median core
utilization reached 98.62%, fragment queue utilization 96.33% and
non-fragment queue utilization 34.33%. The earlier renderer measured
98.77%, 97.61% and 40.35% respectively. Median fragment overdraw changed
from 1.23 to 1.17. Queue activity overlaps and cannot be converted
directly into elapsed GPU time.

#### Signed builds and sustained results with grouped markings

The Galaxy A21s ran both signed releases in A/B then B/A order at
1600 × 720, High, scale 1, full lighting. Only the native game library
changed among the packaged game files. Both trials of the new release
reached 53.68 FPS in the short 16-bot match. The mean saving there was
1.12 ms per frame. The route and match have different camera paths.

| Workload | Before | Grouped markings |
|---|---:|---:|
| Signed route, FPS | 51.57 / 51.49 | 54.61 / 54.54 |
| Signed match, FPS | 50.67 / 50.58 | 53.68 / 53.68 |
| Signed match, mean ms | 19.75 | 18.63 |
| Sustained test, displayed FPS | 49.89 | 52.75 |
| Sustained test, mean app frame | 20.04 ms | 18.96 ms |
| Sustained display intervals over 25 ms | 20.10% | 13.55% |
| Ten-minute round, displayed FPS | 54.19 | 55.95 |

The release-optimized endurance build completed 107 consecutive
450-frame windows in 912.74 seconds. The camera repeated while
simulation continued with 16 bots. Throughput fell from 53.72 FPS in
the first 4,500 frames to 50.93 FPS in the last 4,500. Peak sampled PSS
was 156.26 MiB and the highest sampled Android thermal status was 0.
Across 48,147 presented intervals, 6,523 exceeded 25 ms. The estimated
number of missed refreshes was 6,555. The mean deficit against 60 Hz
was 2.29 ms per frame.

| Endurance timing, ms | Mean | Median | p95 | p99 |
|---|---:|---:|---:|---:|
| App frame | 18.96 | 18.44 | 24.13 | 26.92 |
| Display interval | 18.96 | 16.69 | 33.40 | 33.45 |
| Main-thread CPU through submission | 12.71 | 12.69 | 16.73 | 18.63 |
| Wall time through submission | 14.17 | 14.25 | 18.22 | 20.28 |
| Frame completion including HUD and swap | 4.72 | 4.20 | 10.21 | 12.61 |

CPU time overlaps GPU execution. The driver returned zero for a scene
timestamp interval, so no GPU duration is reported. The slowest 30-frame
section, frames 1350–1379, averaged 23.68 ms with 140,008 triangles and
117 scene draws. Frames 1560–1589 averaged 16.49 ms with 75,365 triangles
and 75 draws.

In a separate ten-minute offline round with scripted movement and the
ordinary game clock, the app recorded 33,543 intervals at 55.90 FPS.
The first sample included the transition into play with 15 bots. All
subsequent samples had 16. Peak sampled PSS was 153.05 MiB. Of 33,531
displayed intervals, 2,380 exceeded 25 ms. Median, p95 and p99 were
16.69, 33.37 and 33.43 ms respectively. The mean display interval of
17.87 ms exceeded the 60 Hz budget by 1.21 ms.

#### Moving constant street lighting to vertices

The Suburb chunk builder emits boxes whose triangles have one normal
per face. The clear, dry, opaque street program now evaluates sky
irradiance and the clamped sun cosine in the vertex shader. The four
values travel together as a flat varying. They depend on the current
environment and normal, so they stay constant across each triangle even
when it fills the screen. The fragment shader still evaluates the
position-dependent sky visibility, texture layers, bounce occlusion,
both shadow comparisons and view-dependent highlight. The street
program is selected only when the static shadow filter is off or uses
one tap. The general shader retains the soft filter.

| Short match on the A21s | First FPS | Reverse FPS | Mean ms |
|---|---:|---:|---:|
| Instrumented control | 53.53 | 53.48 | 18.69 |
| Per-face lighting | 54.01 | 54.00 | 18.52 |
| Per-face material and projected coordinates | 53.69 | 53.76 | 18.61 |
| Both with reordered bounce occlusion | 53.85 | 54.09 | 18.53 |
| Signed control with grouped markings | 53.56 | 53.58 | 18.67 |
| Signed per-face lighting | 54.09 | 53.89 | 18.52 |

The simpler change saved 0.145 ms in the signed match comparison and
0.136 ms on the 900-frame route. The same 111,062 triangles and 103
scene draws were submitted in each short match. The two signed route
runs increased from 54.22 and 54.56 FPS to 54.79 and 54.80.

Mali Offline Compiler put the longest street fragment path at 9.20
arithmetic, 1.00 load/store, 1.88 varying and 3.50 texture cycles, with
32 registers, 100% estimated occupancy and no spills. The vertex
varying pass rose from 18 to 20 load/store cycles. The combined
experiment reduced fragment arithmetic further to 8.50 cycles but
raised the vertex varying pass to 22 load/store cycles and 57 registers.
It gave no additional match improvement.

Other experiments retained the existing renderer. Selecting prebuilt
index lists for 64 camera regions per piece removed 5,370 triangles
per frame. It cost 3,952,704 bytes of index data and averaged 53.46 FPS
against 53.56 for its control. The pose comparison found at least
1,281 identical bone palettes between shadow and colour draws. Reusing
them saved about 0.03 ms in the match and cost about as much on the
route. Deferring generic instance uniforms, reusing prop bindings and
removing unused vertex outputs also failed to improve both workloads
in both orders.

The comparison against grouped markings alone used six native frames
in each of eight environments. Of 48 image pairs, 18 matched exactly.
Mean absolute channel error was 0.00268 on a 0–255 scale. Mean SSIM was
0.999977 and the minimum was 0.999082. Across the 55,296,000 pixels,
1,676 differed by more than eight levels in any channel. The largest
differences were in player labels and the HUD clock. The six midday
frames had a maximum difference of six levels. The adjacent-frame
comparison gave a mean absolute difference of 0.00279 across environments.

#### Sustained test with per-face lighting

The native A21s run completed 108 consecutive windows with 16 bots.
Across 48,600 frames in 916.02 seconds, app throughput was 53.06 FPS and
SurfaceFlinger reported 53.05 FPS. The mean displayed interval was
18.85 ms, 2.18 ms over budget. Of 48,568 measured display intervals,
6,284 exceeded 25 ms, down from 13.55% to 12.94%. The estimate of missed
refreshes was 6,301. Peak sampled PSS was 161.83 MiB and the highest
sampled Android thermal status was 0.

| Timing, ms | Mean | Median | p95 | p99 |
|---|---:|---:|---:|---:|
| App frame | 18.85 | 18.31 | 24.04 | 26.72 |
| Display interval | 18.85 | 16.69 | 33.40 | 33.46 |
| Main-thread CPU through submission | 12.66 | 12.63 | 16.68 | 18.61 |
| Wall time through submission | 14.15 | 14.25 | 18.18 | 20.20 |
| Frame completion including HUD and swap | 4.63 | 4.07 | 10.14 | 12.57 |

The first 4,500 frames averaged 54.10 FPS, falling to 51.21 over the
last 4,500. Main-thread CPU time decreased from 12.91 to 12.33 ms while
frame completion grew from 3.99 to 5.83 ms. The latter includes the HUD
and presentation waits. GPU timestamp queries still returned invalid
zero intervals. Frames 1350–1379 took 23.58 ms on average with about
140,119 submitted triangles and 117 scene draws. Frames 1560–1589
took 16.49 ms with 75,349 triangles and 75 draws.

The ten-minute round with scripted input and the ordinary game clock
averaged 56.62 app FPS and 56.66 displayed FPS. Displayed intervals
averaged 17.65 ms, leaving 0.98 ms to recover for 60 Hz. The p50, p95
and p99 intervals were 16.69, 33.34 and 33.43 ms. Of 33,900 presented
intervals, 1,952 exceeded 25 ms (5.76%). Peak sampled PSS was 158.03 MiB.
All but one of 33,973 app samples had 16 bots. The round included the
initial transition into play. Live rounds vary with simulation timing.
They averaged 87,982 triangles before and 88,434 after the change, both
with 76 scene draws. Use the signed fixed-route trials above to isolate
the shader change.

In a separate counter run, 14 half-second samples inside the match
had median core utilization of 98.90%, fragment queue utilization of
97.07%, non-fragment queue utilization of 34.43% and fragment overdraw
of 1.25×. Arithmetic utilization was 57.55%, texture utilization 30.21%
and the external read stall rate 0.21%. These counters indicate heavy
fragment work. They do not establish a hard FPS ceiling or allocate the
remaining frame time to individual shaders.

All 110 lit and 89 diagnostic shader pairs linked across the three
weather configurations. The signed production APK matched the signed
candidate byte for byte. After reinstalling it on the A21s, the route
measured 54.75 FPS and the short match measured 53.98 FPS. The installed
SHA-256 matched the build and all 33 benchmark overrides were clear.

#### Estimating one full-screen pass

Run `python3 tools/mali_scene.py --mode clear --link --a21s-mhz 1000` to
see both path estimates for a single 1600 × 720 pass at an assumed 1 GHz.
The tool takes the highest cycle cost among parallel pipelines on each
path, multiplies by 1,152,000 pixels and divides by the assumed cycles
per millisecond. It assumes one G52 core and one invocation per pixel.
The measured median GPU active count was about 499.5 million cycles per
half-second sample. Frequency varies during gameplay.

| Single-pass estimate | Short path | Long path |
|---|---:|---:|
| One-sided wall | 4.76 ms | 7.72 ms |
| Street without markings, grouped paint | 8.06 ms | 13.09 ms |
| Street without markings, per-face lighting | 6.76 ms | 10.60 ms |
| Packed rigid foreground | 12.13 ms | 20.54 ms |

Real draws have different screen coverage. The calculation also omits
filtering cost beyond the compiler model, cache stalls, quad helpers,
overdraw, vertex processing, compositing, CPU work and presentation. Use
the table to compare shader variants. Only timed runs on the physical
A21s can establish gameplay FPS.

#### Skip direct highlights that contribute zero

The direct GGX term includes both the clamped sun cosine and shadow
visibility. The clear Suburb street shader now evaluates its view
vector and direct highlight only when both are positive. The Android
packed foreground, hands, prop and foliage paths make the same test
around the direct lobe. The indirect split-sum response, reflection,
ambient occlusion, material texture samples and shadow filters retain
their original inputs. The generic solid shader now uses the existing
mobile color-grade check, which keeps black-point adjustment and omits
the other operations only when all map grades have neutral settings.

These Mali-G52 arithmetic cycles come from the signed APKs. A branch
can improve the shortest path and increase the cost of a lit pixel.
All 110 fully lit and 89 diagnostic shader pairs linked in the clear,
hazy and weather configurations without spilling registers.

| Clear fragment | Before short / long | After short / long | Registers before / after |
|---|---:|---:|---:|
| Unpainted street | 5.87 / 9.20 | 3.92 / 9.03 | 32 / 32 |
| Rigid foreground | 10.53 / 17.83 | 9.33 / 18.17 | 64 / 64 |
| Hands | 11.17 / 15.47 | 10.25 / 16.00 | 64 / 62 |
| Flat static prop | 7.08 / 10.30 | 5.87 / 10.58 | 32 / 32 |
| One-sided wall | 4.13 / 6.70 | 4.13 / 6.70 | 31 / 31 |

The Galaxy A21s ran the signed builds in both orders at 1600 × 720,
scale 1.00. They differed only in the native game library. The short
match kept all 16 bots, 111,062 triangles and 103 scene draws on
average. Each pair below gives the forward and reverse results.

| Suburb | Before FPS | After FPS | Mean ms before | Mean ms after |
|---|---:|---:|---:|---:|
| 900-frame route | 54.80 / 54.85 | 55.23 / 55.40 | 18.240 | 18.078 |
| 450-frame match | 53.89 / 53.99 | 54.33 / 54.53 | 18.539 | 18.372 |

The foreground guard on its own lost 0.065 ms in the match. Together
the guards saved 0.095 ms. The grade change alone saved 0.053 ms.
The signed comparison above measures the combination directly.
Changing the opaque instance order, using oriented bounds to rank
batches and sorting into finer depth bands gave inconsistent results.
Extruding the camera frustum toward the sun removed 774 shadow
triangles and one draw per match frame but cost 0.012 ms on average.
These experiments kept the original foliage depth pass.

The fixed-wind capture builds produced 48 pairs across eight lighting
environments. Mean absolute RGB error was 0.00256 on the 0–255 scale,
mean SSIM was 0.999995 and the lowest SSIM was 0.999945. Including the
HUD, 3,301 of 55,296,000 pixels changed by more than eight levels in
any channel. The largest differences were in the clock and player
label regions. The mean absolute error in frame-to-frame changes
between 310 and 311 was 0.00266. These six views per environment do
not cover every possible camera motion.

In the 916.30-second replay, 49,050 match frames averaged 53.53 FPS
in the app. SurfaceFlinger recorded 49,048 intervals at 53.53 FPS,
up from 53.05. Mean presented time fell from 18.85 to 18.68 ms.
Median, P95 and P99 presentation intervals were 16.69, 33.39 and
33.45 ms. Intervals longer than 25 ms fell from 12.94% to 11.95%.
Peak sampled PSS was 166.71 MiB and the maximum reported thermal
status was zero. The first and last 4,500 frames averaged 54.56
and 51.66 FPS. The final average was still 2.01 ms over budget.

The slowest 30-frame section, frames 1350–1379, improved from 23.58
to 22.89 ms. It averaged 140,260 triangles and 117 scene draws.
Across the whole replay, the main thread averaged 12.60 ms of CPU
time. Frame completion including the HUD and swap averaged 4.49 ms.
The GPU timestamps were unusable, so these figures cannot isolate GPU
execution time.

With the new shaders, grouping streets before terrain and finishing
with markings averaged 54.74 FPS in three short match runs versus
54.58 with the existing order. The route lost time in two of those
three pairs. The production renderer keeps the original ordering.

A separate counter build sampled 98.91% median shader core utilization,
96.50% fragment queue utilization and 34.83% non-fragment queue
utilization during the match. Fragment overdraw was 1.25×, arithmetic
utilization 56.70%, texture utilization 30.56% and external read
stall rate 0.20%. These overlapping counters indicate heavy fragment
work. They do not establish a hardware ceiling.

The ten-minute gameplay rounds use scripted controls and the normal
game clock. The second pair reversed the build order. The table shows
the trials in launch order. Visibility and character activity varied.

| Gameplay round | Displayed FPS | Mean interval (ms) | Over 25 ms | Triangles per frame |
|---|---:|---:|---:|---:|
| Previous, pair 1 | 56.66 | 17.65 | 5.76% | 88,434 |
| Updated, pair 1 | 56.15 | 17.81 | 6.69% | 90,493 |
| Updated, pair 2 | 56.72 | 17.63 | 5.67% | 88,173 |
| Previous, pair 2 | 56.10 | 17.82 | 6.80% | 91,426 |

Pooling display intervals gives 56.38 FPS before and 56.43 FPS
after. The gain on the repeated path did not translate into a
consistent full-round win. The updated build needed another 1.05 ms
per frame on average in gameplay and 2.01 ms on the repeated path
to reach 60 FPS. Neither workload sustained 60 FPS.

The production APK matched the timed release candidate byte for byte.
After reinstalling it on the A21s, the route measured 55.18 FPS and
the short match measured 54.52 FPS. The installed SHA-256 matched the
build and all 33 benchmark overrides were clear.

#### Suburb street highlights and shadow edges, 17 December 2026

On the Galaxy A21s (SM-A217F, Mali-G52), the combined signed build
averaged **54.98 FPS** in the short match, up from **54.45 FPS**.
The scene stayed at 1600 × 720, scale 1.00, with full lighting, all
16 bots, 111,062 submitted triangles and 103 scene draws per match
frame on average. The signed APKs had identical assets. Only
`lib/arm64-v8a/libmain.so` changed outside the signature.

The two changes in `src/client/gfx.zig` share the existing programs.

- In `SUBURB_STREET`, unit roughness makes the GGX distribution
  constant at 1/π. For normalized light and view directions, the
  view dot half-vector is `sqrt(max(0, (1 + dot(V, L)) / 2))`. This
  keeps the angle-dependent Fresnel term, visibility, highlight cap,
  material textures and occlusion. Decode the even layer codes emitted
  for Suburb's ordinary boxes directly. Revisit that decoding if
  these draws ever include layers above 31. Painted pieces still
  use the original program.
- In the GLES single-tap static shadow path, the existing smoothstep
  already gives the texture sample zero weight outside the XY boundary.
  Retain the depth rejection and the same edge fade. The multi-tap
  path keeps its original checks. Moving shadow filtering is unchanged.

The signed run order was control, street, shadow, combined, then the
reverse. The table gives both orders. Mean times use the same number
of frames per run. These short measurements come from the game.

| Build | Route FPS | Match FPS | Route mean ms | Match mean ms |
|---|---:|---:|---:|---:|
| Previous release candidate | 55.39 / 55.24 | 54.46 / 54.44 | 18.078 | 18.366 |
| Street only | 55.46 / 55.39 | 54.62 / 54.25 | 18.042 | 18.371 |
| Shadow edge only | 55.55 / 55.54 | 54.52 / 54.51 | 18.003 | 18.344 |
| Combined | 55.58 / 55.53 | 55.18 / 54.78 | 18.000 | 18.189 |

The combined version saved 0.078 ms per route frame and 0.177 ms
per match frame. The street-only change lost time in the reverse
match. Measure combinations directly.

Run `python3 tools/mali_scene.py zig-out/ironflare.apk --mode clear --link`
with `MALIOC` set to the Arm compiler. Repeat with `--mode hazy` and
`--mode weather`. Add `--lighting-bypass` for the offline diagnostic.
The following numbers are G52 longest-path estimates from the
actual release sources. Both shaders had 100% estimated occupancy
and zero spills. All values except registers are cycles.

| Clear fragment | ALU before → after | Load/store | Varying | Texture | Registers |
|---|---:|---:|---:|---:|---:|
| Street | 9.03 → 8.13 | 1.00 | 1.88 | 3.50 | 32 |
| One-sided wall | 6.70 → 6.63 | 0.00 | 2.38 | 2.50 | 31 |

**Experiments left out.** Each row compares a diagnostic APK with its
own control in both orders. Positive values are time saved in ms.
Keep the current two scene targets, foliage depth pass and HUD order.

| Experiment | Route | Match | Observation |
|---|---:|---:|---|
| Three scene targets | +0.007 | −0.056 | Match regressed |
| Three moving shadow atlases | −0.025 | −0.020 | Both regressed |
| Four targets and atlases | −0.013 | +0.045 | Route regressed |
| View-dependent prop index lists | −0.012 | +0.010 | 69.4 MiB of additional indices cut 5,753 submitted triangles but saved little time |
| Interleaved UV, normal and color | −0.020 | −0.020 | No gain with separate positions |
| Interleave positions too | −0.289 | −0.306 | Both regressed |
| 48 × 48 half-float irradiance cubemap per face | +0.025 | +0.056 | One match lost time despite fewer ALU cycles |
| HUD before native blit | −1.822 | −1.875 | Both regressed |
| Same HUD order without a destination clear | −1.858 | −2.030 | Both regressed |

For the sky cache, arithmetic on the packed gun fell from 18.17 to
17.67 cycles and hands from 16.00 to 15.37. Each gained 0.50 texture
cycles. The normal-mapped prop variant also fell from 100% to 50%
estimated occupancy. The release uses the original sky coefficients.

**Visual comparison.** Both capture builds fixed wind time and took
six native frames in each of eight environments. The archived HUD
had a different safe inset, so the reference was recaptured on the
same phone. All reported metrics include the HUD. Across 48 pairs
the mean absolute RGB difference was 0.00424 on a 0–255 scale, mean
SSIM was 0.999956 and the lowest SSIM was 0.999066. The 6,467 pixels
with a channel difference above eight were confined to clock and
player-label regions. The average error in frame-to-frame changes
between frames 310 and 311 was 0.00183. This samples one route and
one adjacent frame pair per environment.

The [local comparison page](http://100.100.87.57:8742/optimize/#native14)
has the pairs, magnified crops, difference views, individual test
results and compiler statistics.

#### All-map lighting candidates, 19 December 2026

Use Suburb's 18.12 ms as the first comparison for slower maps. Keep the
faster maps ahead of it and aim for 16.67 ms everywhere. These are archived
Galaxy A21s short matches with 16 bots, 1600 × 720 at scale 1.00, before
this round of changes. The fresh control APK matched the December 18
`wide3.apk` byte for byte. Only the older `wide2` run covers Islands and
Alpine. Neither racing map has a matching phone result.

| Map | Build | FPS | Mean ms | Median ms | P95 ms | P99 ms | Gap to 60 FPS, ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Construction | wide3 | 52.58 | 19.02 | 18.34 | 25.15 | 27.70 | 2.35 |
| Forest | wide3 | 54.94 | 18.20 | 17.53 | 23.15 | 26.19 | 1.54 |
| Suburb | wide3 | 55.20 | 18.12 | 17.84 | 22.12 | 24.51 | 1.45 |
| Desert | wide3 | 57.62 | 17.36 | 17.19 | 20.90 | 23.20 | 0.69 |
| Islands | wide2 | 59.18 | 16.90 | 16.69 | 19.83 | 23.18 | 0.23 |
| Alpine | wide2 | 59.68 | 16.76 | 16.64 | 19.83 | 22.14 | 0.09 |

Construction needs 0.90 ms and Forest needs 0.09 ms to match Suburb's
average. The small Forest gap warrants repeated runs. Mean times are
1000 / average FPS. The archived GPU timer fields are empty.

**Offline trials.** The following numbers are Mali Offline Compiler
2026.7 estimates for Mali-G52, in longest-path arithmetic cycles per
fragment for clear conditions. Each row compares the corresponding
release APK shader before and after specialization. The renderer already
skipped some branches at run time. Removing them can shorten the
compiler's longest path without saving that much work on screen.

| Program | Control | Candidate |
|---|---:|---:|
| Construction and Alpine solid meshes | 32.67 | 17.00 |
| Forest solid meshes | 31.00 | 17.67 |
| Desert solid meshes | 35.67 | 17.67 |
| Islands solid meshes | 32.67 | 17.67 |
| Forest race solid meshes | 31.00 | 24.67 |
| Desert race solid meshes | 34.33 | 25.50 |
| Suburb streets | 8.13 | 8.08 |
| Suburb general solids | 24.67 | 24.67 |
| Dry baked ground, Alpine and both Forest maps | 3.30 | 3.00 |
| Dry baked ground, Construction, Islands and Suburb | 3.75 | 3.70 |
| Dry baked ground, Desert | 4.70 | 4.50 |
| Unlayered normal-mapped architecture, hard shadows | 14.25 | 13.13 |
| Unlayered flat wall, hard shadows | 6.63 | 5.42 |
| Unlayered flat foliage after depth, hard shadows | 10.67 | 9.75 |

1. `gfx.zig` keeps terrain detail mode 1 in the terrain programs.
   Removing just that branch with the grade change took Construction's
   general solid shader from 32.67 to 25.00. Removing the unreachable
   racing and worn-paint paths brought it to 17.00. The map load check
   keeps the general path for custom layers, routes and painted markings.
   Suburb keeps its existing worn paint. Its fully rough street lighting
   remains specific to Suburb.
2. `propart.zig` checks all meshes sharing a material before dropping CPU
   vertex data. Missing colors or any alpha below 255 keep the original
   layer logic. Forest tents need it. The offline asset scan found unit
   alpha on primitives accounting for 104,707 of 105,207 stored Forest
   triangles across LODs, versus 36 of 95,879 in Construction. These
   counts are independent of visibility and include mutually exclusive
   LODs. The unlayered hard-shadow architecture shader uses 32 registers
   instead of 54, raising estimated occupancy from 50% to 100%.
3. Baked terrain uses reciprocal material means computed at uniform bind.
   A simulation of one million half-precision channel samples found
   994,295 identical rounded values and 5,705 differing by one 8-bit
   level before later shading. All nine million tested classifier
   coordinates agreed. Moving the black-point clamp after scaling
   matched every finite nonnegative half value at both black points.
4. A separate build sends the original 16 floats as a matrix uniform for
   a single layered flat wall. Larger batches still fetch instance data.
   Position cost drops from 5.00 to 1.17 estimated cycles and the varying
   pass from 29 to 22. The latter uses 30 registers instead of 53.
   Measure the cost of extra program switches and per-draw uniform
   writes on Construction before adopting this change.

Use `python3 -B tools/mali_scene.py zig-out/ironflare.apk --mode clear --link`
and repeat with `hazy` and `weather`. Use `--stage vertex` for vertex
estimates and `--lighting-bypass` to isolate the shared lighting tail
offline. The tool now distinguishes the sky-occlusion vertex programs,
uses each map's material and water flags, and includes the racing roads.

The signed combined APK passed 199 full-light and 158 bypass GLSL link
checks. The compiler reported no spills. Longest-path arithmetic dropped
in 104 of 199 comparisons and held steady in the others. Construction's
shortest solid path moved from 8.63 to 7.92 cycles. All 15 specialized
combat solid cases added one load/store cycle. Nine normal-mapped
programs gained up to 0.084 shortest-path arithmetic cycles. Their
controls could branch around normal sampling even though these draws
always bind a normal texture. No occupancy estimate dropped.

Only `lib/arm64-v8a/libmain.so` changed in the signed APK payload. The
combined APK grew by 2,522 bytes. The local test set in
`~/ssd/ironflare/a21s-native16/` includes `control.apk` (e58489a4371f),
`fragment/final.apk` (065e775041d2) and `final.apk` (e9ef7fe9368d).
The [comparison page](http://100.100.87.57:8742/optimize/#native16)
includes the per-program CSVs for both path lengths.

**Device verification pending.** The session was restricted to offline
shader work. No candidate has measured FPS, memory, image comparisons
or a sustained result yet. The extra ten mobile programs per scenery
set could increase startup time and resident memory. Compare the control,
fragment-only and combined builds on the A21s in alternating order.
Check full-resolution motion and weather pairs, then run the best
visually equivalent build for at least 20 minutes. The foliage depth
pass, map contents, simulation, lighting, shadows and resolution settings
are unchanged.

#### Flat structure lighting and the 10 ms target, 19 December 2026

10 ms is a stretch goal for frame processing. A 60 Hz display still presents
a frame every 16.67 ms at full speed. The older wide3 Suburb short match
averaged 18.12 ms between frames and 14.63 ms from frame start to the
CPU timing marker before EndDrawing. That span can include driver stalls.
GPU timing was unavailable. Neither the previous offline candidate nor
this one has a phone measurement yet.

The new build specializes clear, dry, opaque structure chunks on Alpine,
Construction, Desert, Forest and Islands. Their boxes and bevel triangles
have a single normal per face. The vertex stage evaluates sky irradiance
and the sun cosine once per vertex and sends them as flat values. The
fragment stage retains the original GGX calculation, position-dependent
sky visibility, material detail, bounce occlusion and both shadow maps.
The shader handles only fully rough nonmetallic surfaces using the default
layer mapping. Paint, rain, lamps, fog, custom layers, racing and filtered
static shadows keep their existing paths. Suburb keeps its original street
shader. Each eligible map loads one extra program and submits the same
draws. The vertex varying pass increases from 18 to 20 load/store cycles.

| Isolated structure test | Longest arithmetic cycles | Ideal short / long pass, ms |
|---|---:|---:|
| Dry with hard shadows and no window lights | 15.97 | 9.12 / 18.39 |
| Also fix detail, roughness and metallic values | 9.67 | 7.39 / 11.14 |
| Also decode the even material codes directly | 9.53 | 7.39 / 10.98 |
| Also use flat face lighting, signed candidate | 8.42 | 6.11 / 9.70 |
| Existing Suburb street, unchanged | 8.08 | 4.45 / 9.31 |

The first three rows are isolated compiler experiments. The previous
general solid programs used 63–64 registers and 17.00–17.67 longest-path
arithmetic cycles. The five specialized programs each use 32 registers.
The pass estimates assume 1 GHz and one invocation for each of 1,152,000
pixels. Real frames have different branch coverage, geometry, overdraw,
memory traffic and other passes. These figures cannot establish 10 ms
gameplay. Reproduce with `tools/mali_scene.py --link --a21s-mhz 1000
--shader '*-structure' --shader solid-suburb-street`.

The shared lighting code also drops two redundant operations where the
starting occlusion is exactly one. It keeps the previous combination for
terrain, contact sediment and other surfaces with existing occlusion.
Preprocessing verified this was the only change in 75 existing shader
pairs. The other 124 pairs were unchanged. All 204 lit and 163 diagnostic
pairs linked. Mali-G52 reported lower longest-path arithmetic for 69 lit
comparisons, no increases and no spills. Sending linear sunlight as an
extra uniform raised the packed foreground estimate from 17.83 to 18.00.
Reordering normal reconstruction raised the unlayered architecture estimate
from 13.13 to 13.30. Neither experiment is in the candidate.

The signed control and candidate have SHA-256 prefixes `e9ef7fe9368d`
and `3963612ff5f4`. Only the native library changed. See the
[offline comparison](http://100.100.87.57:8742/optimize/#native17)
for the CSVs. Measure native A21s gameplay and check moving full-size
frames before accepting this build.

#### Racing materials and the 14 ms compiler budget, 19 December 2026

The budget applies to the longest shader path for a hypothetical screen
of 1,152,000 fragments on one G52 core at an assumed 1 GHz. This gives
12.15 cycles on the busiest pipeline. Each row represents a separate
experiment. The old general shader includes branches that a given mesh
may never take, so the difference between columns cannot be subtracted
from a measured frame time.

| Eligible draw | Previous hard / soft, ms | Candidate hard / soft, ms |
|---|---:|---:|
| Suburb street without paint, clear | 9.31 / 28.42 | 9.31 / 10.41 |
| Alpine and Construction structures, clear | 9.70 / 19.58 | 9.70 / 10.75 |
| Desert, Forest and Islands structures, clear | 9.70 / 20.35 | 9.70 / 10.75 |
| Frontier Town race roadside, clear | 29.38 / 29.38 | 11.33 / 12.44 |
| Forest Camp roadside, hazy | 29.95 / 29.95 | 12.58 / 13.63 |

At map load the renderer compiles the single-tap or tent-filtered
surface shader according to the shadow setting. A different filter
selected during play falls back to the general shader. Both versions
retain dynamic shadows. The soft variants use 46 registers on Suburb,
60 on other combat structures, 32 on clear racing roadsides and 60 on
hazy roadsides. The single-tap versions use 32. The main racing surface
keeps its existing baked lighting at midday, with estimates of 3.23 ms
for Frontier Town race and 4.38 ms for Forest Camp.

The race chunk builder checks all three material bytes of every
triangle before upload. Mixed or unknown encodings and chunks containing
paint, asphalt or the special Frontier bank keep the old path.
Qualifying chunks still sample the gravel blend, material textures,
occlusion and shadows. Forest Camp keeps its midday fog. In isolation,
fixing the dry material constants on Frontier Town race gave 26.30 ms. Excluding
the highway branches gave 19.20 ms. Keeping worn paint gave 15.71 ms.
Excluding it only on verified chunks brought the estimate to 11.33 ms.

For near race vehicles the loader checks for tangent-space overrides.
The APK contains 21 body texture sets with both base maps, of which
10 have no overrides. The source directory includes seven more sets
that are absent from both APKs.
Those parts still sample the object-space normal and apply its normal
matrix. The compiler eliminates the derivative-based tangent frame.
Opaque paint went from 11.23 to 8.26 ms in clear conditions and from
12.77 to 9.83 ms with haze. The corresponding cutout estimates went
from 11.87 to 8.83 and from 13.06 to 10.18 ms. Vehicles with overrides
retain their material-specific normal handling. The distant shader,
geometry, assets and resolution are unchanged.

Reproduce the report with the release APK and the G52 compiler.
Repeat with `--mode clear` and `--mode weather` for the other tables.

```sh
python3 -B tools/mali_scene.py zig-out/ironflare.apk --mode hazy --link --a21s-mhz 1000 --budget-ms 14
```

The 14 ms pass budget is exceeded by 41 of 92 clear, 44 of 79 hazy and
62 of 73 weather cases, including general fallbacks. These are separate
compiler cases with different coverage. The packed first-person weapon
models at 20.54 ms and hands at 17.95 ms for a full screen. Their
previously observed visible coverage in Suburb was under 3% each.
The estimates omit hidden fragments, external memory traffic, geometry,
CPU work, presentation and other passes.

The control APK starts with SHA-256 `3963612ff5f4` and the signed candidate
with `d2cc5e8c03d8`. Only the native library changed. The old 224 lit
fragment sources matched after preprocessing, and vertex sources matched
byte for byte. All 244 lit and 177 diagnostic pairs linked. Mali Offline
Compiler reported zero spills. The 20 added lit cases had lower longest
arithmetic estimates than their respective previous programs.
The [compiler reports](http://100.100.87.57:8742/optimize/#native18)
include both filter settings and all three environments. Actual frame
time, program-switch cost, visual equivalence and sustained performance
on the Galaxy A21s remain unverified for this candidate.

#### Shadow coverage and a 12 ms shader budget, 19 December 2026

Each table cell gives single-tap / soft-shadow times in modeled ms for
one screen of fragments at 1600 × 720 and 1 GHz. The two candidate
columns are alternative programs for the same draw. They never run in
sequence. Only profiling on the A21s can tell us how often each runs
and whether the extra program changes help frame pacing.

| Surface | Previous | Full shadow checks | Static interior |
|---|---:|---:|---:|
| Suburb street | 9.31 / 10.41 | 8.93 / 9.89 | 7.87 / 8.93 |
| Alpine, Construction, Desert, Forest and Islands structures | 9.70 / 10.75 | 9.37 / 10.33 | 8.29 / 9.41 |
| Frontier Town roadside | 11.33 / 12.44 | 10.94 / 11.94 | 9.89 / 10.98 |
| Forest Camp roadside with fog | 12.58 / 13.63 | 11.90 / 12.83 | 10.85 / 11.75 |

The renderer tests the world-space bounds of eligible, untransformed
chunks against the same orthographic matrices used by the vertex shader.
It expands the box by four static texels and five dynamic texels to cover
the maximum normal offsets of 3.7 and 4.5 texels. The extra program is
eligible only inside the full-weight static region, with depth inside the
atlas and no possible overlap with the moving-shadow projection. An
inactive dynamic map also satisfies the last condition. The program keeps
the selected static filter. It drops the edge fade and moving-shadow
sample only where their results are already known. Any ambiguous box
keeps the normal checks. No meshes or casters are removed.

One extra program loads per eligible map. Both chunk paths check static
shadow and ground resources on the CPU and use the default white solid
material. The foggy roadside program evaluates visibility after ambient
lighting, preserving the fog density, height response and forward scatter.
The clear path uses the existing smooth edge fade to give samples outside
the static atlas zero weight. It can sample beyond the edge in cases
where the previous shader returned early. This and the extra CPU bounds
test need a phone comparison. Some shortest-path estimates also rose. For example,
the soft Suburb street changed from 4.45 to 4.95 ms on the short path
as the ground and shadow availability checks moved to the CPU.
See the [short and long path data](http://100.100.87.57:8742/props/optimize/a21s19/selected.csv).

Two trials were rejected. Using the flat-wall GGX identity on smooth
track shoulders does not account for the clamped normal at grazing
angles. Factoring the bounce occlusion polynomial changed eight out of
330,000 synthetic half-precision RGB channels by more than one 8-bit
level, with a maximum difference of six. The release candidate retains
the original polynomial and per-pixel GGX response. Reversing the tone
curve mix alone differed by at most one level in the same synthetic
test. These arithmetic checks cannot replace full-size visual comparisons.

The signed control and candidate start with SHA-256 `d2cc5e8c03d8` and
`bec66590017d`. Only the native library changed. The 224 unaffected lit
shader cases matched after preprocessing. All 264 lit and 197 diagnostic
pairs linked with no compiler-reported spills. In 250,000 randomized
projection tests, every one of the 115,628 admitted boxes passed a
separate expanded-corner check. These counts test the bounds logic and
say nothing about how much screen area qualifies during a match.

Run `python3 -B tools/mali_scene.py zig-out/ironflare.apk --mode hazy --link --a21s-mhz 1000 --budget-ms 12`.
Only the soft-shadow Forest Camp roadside case with both shadow maps
exceeds 12 ms in the table. Across the entire shader library, including
other materials and fallback cases, 47 of 108 clear, 52 of 83 hazy and
70 of 73 weather cases exceed that threshold. All 40 affected lit cases
improved their longest arithmetic path. No occupancy estimate decreased.
The [full compiler reports](http://100.100.87.57:8742/optimize/#native19)
include fallback programs and weather cases above 12 ms. Gameplay FPS,
memory, image equivalence and sustained frame times remain unmeasured
for this candidate.

#### Whole-frame analysis from archived A21s captures

The shader pass budgets above cannot predict gameplay FPS. Arm's
[compiler limitations](https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/accelerating-shader-programs-with-mali-offline-compiler-7)
include sampler state, uniform values and cache misses. For an entire
frame, [Performance Advisor](https://developer.arm.com/tools-and-software/performance-advisor)
can report GPU and CPU cycles per frame from a Streamline capture.
Use [Android presentation intervals](https://developer.android.com/games/optimize/framerate)
to check how often the player actually gets a new frame.

The following commands use saved A21s logs offline. The first command
pairs a monotonic replay log with overlapping dumps from the same game
layer. The optional hardware counters come from a **separate** short
run. The second command needs only a short match log with wall-clock
timestamps. Neither command runs the game.

```sh
p="$HOME/ssd/ironflare/a21s-native13"
python3 -B tools/a21s_frames.py "$p/duration-japan.long" "$p/duration-japan.latency" --pmu-log "$p/pmu13-japan.log"
python3 -B tools/a21s_frames.py "$HOME/ssd/ironflare/a21s-native15/w3-japan-japan.log"
```

The [SurfaceFlinger source](https://android.googlesource.com/platform/frameworks/native/%2B/master/services/surfaceflinger/FrameTracker.cpp)
gives the columns in desired, presented and ready order. Count each
actual presentation once. Exclude pending entries and uncompleted loops.
Reject gaps between snapshots. The native12 recording stops about 525 ms
early and fails this coverage check. Ready-to-ready intervals describe
buffer production cadence. They cannot isolate GPU execution time.

| Full-light Suburb replay | Seconds analyzed | Intervals | Displayed FPS | Mean ms | P95 ms | Over 25 ms |
|---|---:|---:|---:|---:|---:|---:|
| native13, 109 loops | 916.30 | 49,048 | 53.53 | 18.68 | 33.39 | 5,859 |
| native14, 71 completed loops before interruption | 582.11 | 31,948 | 54.88 | 18.22 | 33.38 | 2,932 |

These captures differ in duration and build. They are useful for
locating slow sections, and cannot establish an A/B improvement.
The two windows below accounted for 3,418 of 5,859 long intervals
(58.3%) in native13 and 1,861 of 2,932 (63.5%) in native14. Together
they covered about 27% of presentation intervals in both captures.
The analyzer assigns intervals by their ending presentation time.
Queued frames can shift the boundary relative to the application markers.

| Suburb replay markers | native13 presented ms | native14 presented ms | wide3 short app ms | PMU13 active Mcycles/frame | PMU13 external read MB/frame | PMU13 overdraw |
|---|---:|---:|---:|---:|---:|---:|
| 1140–1200 | 17.42 | 17.09 | 16.82 | 16.13 | 31.25 | 1.22× |
| 1200–1260 | 21.03 | 20.12 | 20.58 | 20.97 | 41.42 | 1.16× |
| 1320–1380 | 21.01 | 20.47 | 19.82 | 20.27 | 37.30 | 1.65× |

Four G52 counter captures (PMU10–13) agree on the rankings. External
reads peaked at 41.1–41.5 MB/frame between markers 1200 and 1260.
Overdraw peaked at 1.64–1.66× between 1320 and 1380. Inspect texture and
attachment traffic in the former and overlapping shaded surfaces in
the latter. Read volume alone cannot establish a bandwidth stall.
The [G52 counter guide](https://arm-software.github.io/libGPUCounters/mali-g52_counter_reference.html)
defines GPU active cycles as including stalled work. The samples are
device-wide and about 500 ms apart. The analyzer prorates deltas by
time overlap and time-weights gauges. These are window estimates.
Avoid converting them to an exact per-draw or GPU frame duration.

Among seven complete 60-frame windows in the archived short matches,
the largest app intervals were 20.92 ms in Construction (1140–1200),
20.63 in Forest (1140–1200), 20.58 in Suburb (1200–1260), 19.37 in
Desert (1260–1320), 17.50 in Islands (1380–1440) and 17.17 in Alpine
(1200–1260). Islands and Alpine used wide2, the rest wide3. Short logs
lack a closing marker for the last 30 frames. No matching racing or
native19 measurement was available.

The archived wide3-era SurfaceFlinger dump lists
[`EGL_ANDROID_get_frame_timestamps`](https://registry.khronos.org/EGL/extensions/ANDROID/EGL_ANDROID_get_frame_timestamps.txt).
On a future instrumented run, check support per timestamp on the game
surface, enable timestamps and record the frame ID before swapping.
Read rendering-complete and display-present timestamps asynchronously
on later frames. Skip invalid entries and retry pending ones. This can
associate queued buffers with actual presentation. An advertised
extension alone does not establish support for every timestamp.

#### Phone-free shader regression check

Run `~/ssd/ironflare/a21s-native19/offline/check` on the owner's machine
after building. It compares `zig-out/ironflare.apk` with the saved native19
APK and updates `offline/latest.json`. An optional APK path replaces
the candidate. Native19 is a fixed shader reference. Its sustained FPS
and appearance have yet to be verified on the phone.

For a portable comparison, set `MALIOC` to the Arm compiler and put
`glslangValidator` on PATH. The first argument is the reference.
The candidate defaults to `zig-out/ironflare.apk`. The example uses
the archived wide3 reference and an existing output directory.

```sh
p="$HOME/ssd/ironflare"
python3 -B tools/a21s_compare.py "$p/a21s-native15/wide3.apk" \
    --json "$p/a21s-native19/offline/report.json"
python3 -B tools/a21s_compare.py "$p/a21s-native15/wide3.apk" \
    --reuse "$p/a21s-native19/offline/report.json" --strict
```

All three environments, both race maps and combat programs extracted
by `mali_scene.py` are included by default. Use `--mode clear` for a
narrower check. The tool links each unique vertex/fragment pair and
compiles each stage for Mali-G52. Reuse requires matching source hashes,
tool versions, core and report format. The JSON includes stage hashes,
register use, occupancy, spills and both paths' pipeline counts. The
strict check exits 1 on new or missing variants, spills, reduced occupancy,
missing path costs or higher peak cycles on either path. Inspect individual
pipeline shifts in the JSON. CPU changes, draw routing, fragment counts,
assets, cache misses and visual equivalence are outside this check.

The wide3 to native19 comparison took 15.14 seconds cold and 0.32 seconds
with all 448 inputs reused. Both reports were byte-identical. Changing
the reference to native18 reused 263 of 495 inputs and took 7.91 seconds.
Of 209 shared compiler variants, 105 lowered longest-path cost. Seven
increased shortest-path cost, including Suburb street (3.92 → 4.30 cycles,
while the longest path fell from 8.13 to 7.75). The other 77 variants
were new. No candidate spilled. The strict check flagged this comparison
and passed the native19 self-comparison.

**Can these costs forecast whole frames?** The six native7 Suburb masks
supply visible pixel counts for walls, packed foreground, hands and fully
rough nonmetal detail-5 surfaces as a street proxy. For each view the
tool sums the change in peak cycles times the visible pixels in each class.
Negative means less modeled work. These masks miss hidden work, include
only four classes and predate changes to material selection.

To backtest a simple prediction, assume 1 GHz, one invocation per visible
pixel and the longest path everywhere. Average the first four views for
the route and the last two for the match. Compare predicted savings with
the archived route and match deltas for native13 combined, native14 street,
native14 fade, native14 combined and wide2 to wide3. The first four used
paired runs. The last comparison used single runs. The ten observations
share controls and were evaluated without fitting any weights.

| Prediction | Mean absolute error in the change (ms) |
|---|---:|
| Assume no change | 0.084 |
| Visible pixels × longest path | 0.073 |
| Visible pixels × shortest path | 0.062 |

The street-only match illustrates the limit. The longest-path estimate
predicted a 0.076 ms saving while the phone lost 0.005 ms. The native13
combined match gained 0.167 ms while the same estimate predicted a
0.001 ms loss. The tool therefore reports modeled work in millions of
cycles and leaves FPS unestimated. See `offline/backtest.csv` next to
the archived reports. Use native A21s presentation data for acceptance.

#### Suburb clear street check with lighting resources available

A fresh uncached G52 comparison of wide3 (`e58489a4371f`) against
native19 (`bec66590017d`) flagged the short path in the single-tap
street shader. In wide3 the compiler can take an early exit with zero
texture cycles. In native19, `Renderer.chunkLightingReady` checks the
ground textures, transform and shadow mode before selecting this program.
An ineligible draw uses the general renderer.

For an offline diagnostic, extract the wide3 clear `solid-suburb-street`
fragment and link each trial with its own original vertex shader. Remove
only the indicated early returns of 1.0 for `groundXf.z < 0.5` or
`staticShadow < 0.5`. This specializes resource availability at compile
time. The shipped wide3 binary still contains those branches.

| Single-tap fragment | Shortest cycles | Longest cycles |
|---|---:|---:|
| wide3 as shipped | 3.917 | 8.133 |
| wide3 with only shadow availability assumed | 3.917 | 8.033 |
| wide3 with only ground availability assumed | 4.467 | 8.033 |
| wide3 with both available | 4.467 | 8.000 |
| native19 with full shadow checks | 4.300 | 7.750 |
| native19 with bounds proving static interior | 4.300 | 6.833 |

With both resources available and full shadow checks, the four-class
visible-work estimate decreased on both paths in all six archived
views. None of those masks covers the two slow windows at 1200–1260
and 1320–1380. No conclusion about sustained FPS follows from this
test. The raw comparison and diagnostic remain separate in
`a21s-native19/offline/suburb-*.json`. No APK was modified.

#### December 19 A21s retest of native19 on Suburb

On the SM-A217F at 1600 × 720 and 60 Hz, both fully lit builds used
scale 1.00 throughout the timed replay. Each ran the 900-frame route
followed by the 450-frame `full_match` sample with 16 bots, 103 draws
and 111,062 submitted triangles per frame. The app mean is 1000 divided
by its FPS. The last three columns use actual SurfaceFlinger presentation
timestamps from the game layer during the match sample.

| Build | Route FPS | Match FPS | Mean ms | App p95 / p99 ms | Presented FPS | Presented p95 ms | Intervals >25 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| native19 first | 56.09 | 55.43 | 18.041 | 22.27 / 24.17 | 55.35 | 33.37 | 8.28% |
| wide3 | 55.77 | 54.95 | 18.198 | 22.29 / 24.58 | 54.80 | 33.39 | 9.38% |
| native19 repeat | 56.03 | 55.29 | 18.086 | 22.40 / 25.41 | 55.13 | 33.38 | 8.71% |

The two native19 samples averaged 18.064 ms, 0.135 ms below the single
wide3 sample and 1.397 ms above the 60 Hz budget. One separate v102
release run intervened between native19 first and wide3. This short
sequence cannot establish a repeatable speedup or sustained performance.
End PSS ranged from 149 to 160 MiB. GPU timer data was unavailable.
The two slow windows persisted on native19. Frames 1200–1260 averaged
20.62 and 20.67 ms, and 1320–1380 averaged 19.63 and 19.52 ms.

In an offline experiment on the same clear shaders, replacing the
floating-point layer selection in `src/client/gfx.zig` with integer bit
operations changed G52 longest-path arithmetic cycles from 6.58 to
6.50 for walls, 10.42 to 10.33 for static props and 10.53 to 10.42 for
foliage. Street cost rose from 7.75 to 7.80. Specializing the street
decode for even layer codes and using equality tests yielded 7.67.
The pairs linked and work register counts stayed unchanged. No variant
improved the short path. These are compiler estimates only. The shipped
decode is unchanged pending evidence of a device and visual win.

The local archive under
`~/ssd/ironflare/a21s-native19/suburb-phone-20261219-063926/`
contains APK hashes, runtime scale logs, frame timestamps, memory and
thermal samples, `summary.json`, `layer.json` and `even.txt`. The phone's
original APK hash was verified after restoration and test overrides
were cleared.

#### December 19 Suburb lighting profile on the Galaxy A21s

The first two full-light controls ran at 55.20 and 55.42 FPS in the
450-frame, 16-bot match segment. All timed frames used scale 1.00 on
the 1600 × 720 SM-A217F. The instrumented APK samples Arm libGPUCounters
every 200 ms. Its original and wrapped versions have identical game
libraries. The diagnostic switches select compile-time shader branches
before loading a map. The full-light preprocessed sources for the packed
gun, hands, flat wall and unlayered flat foliage matched native19.

In the first control, GPU core utilization averaged 98.76% during the
reload and 99.31% while aiming. The fragment queue was busy 96.16% and
96.05% respectively. Non-fragment queue utilization was 38.11% and
34.64%. The reload averaged 40.65 MB of external reads per frame, but
the external read stall rate was 0.21%. Overdraw reached 1.70× during
aiming versus 1.20× during reload. The data points to fragment shading.
It cannot attribute GPU time to an individual Zig draw call.

The tables show changes in elapsed time when the test APK bypassed
one path. Each reference is the mean of the adjacent controls. Positive
deltas indicate lower time or fewer GPU cycles. Reload covers markers
1200–1260 and aim covers 1320–1380. The counter estimates prorate the
samples at each boundary. GPU counters are device-wide. The app times
include presentation backpressure and the 60 Hz ceiling. Comparing a
single bypass with two controls establishes a priority for investigation.
The results overlap and cannot be summed.

| Shader returning textured base color | Match FPS | Mean ms | Saved ms | Reload saved ms | Aim saved ms | Reload saved Mcycles/frame | Aim saved Mcycles/frame |
|---|---:|---:|---:|---:|---:|---:|---:|
| One-sided architecture | 58.64 | 17.053 | 1.027 | 2.700 | 1.609 | 2.971 | 2.496 |
| Packed first-person gun | 58.37 | 17.132 | 0.948 | 2.934 | 0.626 | 3.225 | 0.918 |
| Foliage | 57.42 | 17.416 | 0.664 | 1.367 | 1.426 | 1.366 | 1.561 |
| Hands | 56.09 | 17.828 | 0.251 | 1.000 | −0.074 | 0.983 | 0.323 |

The GPU programs are selected in `src/client/gfx.zig` by
`Renderer.propShader`, `Renderer.viewmodelMaterial`, `Renderer.leafShader`
and `Renderer.drawHands`. In the gun bypass, unused normal-map processing
was eliminated even though the diagnostic return followed that code.
Malioc reduced the longest-path texture estimate from 4.5 cycles to 0.5.
These switches belong only to the profiling build.

For the component tests, adjacent controls measured 55.42 and 55.11 FPS
(18.095 ms mean). The direct highlight test skipped just the sun-facing
GGX block. The sky reflection test retained the diffuse lighting and
used the existing ambient specular fallback. The normal-map test left
the hand shader unchanged. Shadow generation still ran when testing
the foreground lookup.

| Foreground work bypassed | Match FPS | Mean ms | Saved ms | Reload saved ms | Aim saved ms | Reload saved Mcycles/frame | Aim saved Mcycles/frame |
|---|---:|---:|---:|---:|---:|---:|---:|
| View-dependent sky reflection including `reflectedSky` | 56.46 | 17.712 | 0.383 | 1.117 | 0.167 | 1.144 | 0.485 |
| Gun normal texture and tangent frame in `lit_fs_normal` | 55.98 | 17.864 | 0.231 | 0.850 | 0.150 | 0.802 | 0.139 |
| Direct highlight including `ggxD` | 55.78 | 17.928 | 0.167 | 0.517 | 0.417 | 0.606 | 0.179 |
| `sunShadow` lookup | 55.66 | 17.966 | 0.129 | 0.450 | 0.417 | 0.542 | 0.250 |

The two aiming controls differed by 0.40 ms. Small differences there
need replication. Skipping a shader block can change register allocation
and which texture reads remain live. These are whole-frame deltas for
a specific workload. No exclusive GPU function timer was available.

The four profiled controls averaged 55.24 app FPS. SurfaceFlinger
measured 55.02–55.25 presented FPS over the same match segments,
with p95 of 33.37–33.39 ms. Between 8.48% and 8.93% of intervals
exceeded 25 ms. The phone reported thermal status zero at both ends
of the controls. These short runs do not establish sustained performance.

The last four switches use the existing draw controls in
`src/client/render.zig`. Each control on either side ran the full scene.
The elapsed-time differences include changes in occlusion and driver
work. The prop test reaches the presentation ceiling, so active cycles
show more of the difference than app frame time.

| Work omitted | Match FPS | Mean ms | Saved ms | Reload saved ms | Aim saved ms | Reload saved Mcycles/frame | Aim saved Mcycles/frame |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Props.draw` and footings | 59.94 | 16.683 | 1.439 | 4.025 | 3.084 | 7.809 | 6.476 |
| `drawForeground` and associated effects | 58.88 | 16.984 | 1.139 | 3.625 | 1.534 | 4.838 | 2.363 |
| `drawChunks` | 58.30 | 17.153 | 0.970 | 1.758 | 2.151 | 1.816 | 2.571 |
| `drawSoldiers` and gait updates | 56.99 | 17.547 | 0.576 | 1.441 | 0.483 | 1.425 | 0.707 |

The local archive is `~/ssd/ironflare/a21s-native20/`. See
`suburb-profile.csv` for the seven complete windows in each of the 16
runs, `check-profile.log` for the component shader checks and
`summary.json` for the presentation intervals. Run
`python3 tools/a21s_frames.py ~/ssd/ironflare/a21s-native20/a0.log`
to reanalyze a control directly. The analyzer accepts both monotonic
and wall-clock logcat timestamps and rejects a mixture of clocks.

A full-light midday specialization for the gun and hands lowered
longest-path G52 arithmetic estimates from 17.83 to 15.92 and from
15.58 to 13.13 cycles. The two native match tests ran at 55.12 and
55.47 FPS versus 55.43 and 55.29 for native19. The change lost
0.022 ms on average. Across 16 separately captured pairs, every pixel
below the first 120 rows differed by at most seven levels per channel.
The variant was dropped for lack of a speedup.

#### CPU samples from the 16-bot replay

A separate release-optimized Android build used `-Dkeep-symbols`.
Android Simpleperf recorded `task-clock:u` at 1 kHz with
`--app com.dronefire.game`. The report filters the recording to the
monotonic timestamps of match frame 1140 and the results marker. The
render thread was identified by the thread ID on the game markers.
Several thread names in the file refer to that same ID.

Of 8,691 user-mode samples across the app, 6,112 came from the
render thread. Of those, 53.60% were in `libGLES_mali.so`, 36.57% in
`libmain.so` (including raylib), and 5.71% in libc. The driver library
also accounted for 53.33% of render-thread samples in the reload and
53.36% during aiming. This samples active CPU execution. Sleeping,
waiting for presentation and GPU execution require other measurements.

| Function | Match share of render-thread samples | Reload | Aim |
|---|---:|---:|---:|
| `rlVertex3f` | 3.48% | 3.56% | 3.42% |
| `cstatep_build_uniforms_samplers_images` | 3.32% | 3.44% | 3.08% |
| `propart.Props.drawWhere` | 3.11% | 3.21% | 2.74% |
| `nav.Pool(4).get` | 3.08% | 3.10% | 4.22% |
| `memcpy` | 2.75% | 2.75% | 2.51% |
| `gles_buffer_slave_sync` | 2.39% | 2.41% | 1.71% |
| `gles_vertexp_prepare` | 2.14% | 2.41% | 2.96% |

The largest process-wide symbol was the audio resampler at 6.25%.
AudioTrack ran on its own thread. The hottest game-code symbols
contain inlined code. Mapping instruction samples with llvm-addr2line
attributed some of `drawWhere` to worker synchronization and occlusion.
Within `nav.Pool(4).get`, 49 samples landed on the jump pad loop and
35 on the predecessor check in `Field.update`. The archive contains
`cpu1.data`, matching symbols, time filters and per-window reports.
Use the symbol build only with its matching samples.

To reproduce the function list with the NDK host Simpleperf binary on
the path, use the matching data, symbols, thread ID and time filter.

```sh
cd ~/ssd/ironflare/a21s-native20
simpleperf report -i cpu1.data --symfs symbols --sort symbol \
  --include-tid 12644 --filter-file cpu1-match.filter
```

#### Full-light shader trials on Suburb

Two more release APKs specialized the clear shaders in
`src/client/gfx.zig`. Only objects entirely within the static atlas
bounds could skip its border check. Both retained the moving shadow
lookup. The wall shader also used the known facing on single-sided
draws. Each APK was timed twice. Screenshot capture ran separately.

| Shader | G52 longest-path arithmetic cycles before → after | Match FPS | Mean ms |
|---|---:|---:|---:|
| Flat hard-shadow wall | 6.58 → 5.83 inside, 6.42 otherwise | 55.21, 55.09 | 18.132 |
| Flat hard-shadow foliage | 9.75 → 9.20 inside | 55.08, 55.36 | 18.109 |

The optimized interior fragments had no spills and 100% estimated
occupancy. Neither delivered a repeatable frame-time improvement.
Both experiments were reverted. The original foliage depth pass
and original lighting shaders remain in use.

For 16 pairs of 1600 × 720 captures per trial, mean absolute RGB
error on a 0–255 scale was 0.00191 for walls and 0.00492 for foliage.
The differences above eight levels were in the clock and, for
foliage frame 714, an overlapping bot name and health label. See
`wall-pixels.txt`, `leaf-pixels.txt` and `leaf-714-crop.png` in the archive.
These are short clear-weather tests. The benchmark steers the player,
refills health and ammunition and maintains the combat population.
A timed segment does not cover a complete unscripted match.

#### Caching bot navigation on the A21s

In `src/shared/nav.zig`, each cell now stores a byte describing which
of the eight adjacent cells can enter it. The map scan builds the byte
after the row below becomes available. This preserves one-way drops,
blocked corners and jump pads. If the allocation fails, expansion
computes the mask on demand. Each running field also records the
earliest pending pad cost to avoid scanning the list before it is due.
The cache adds at most 40,000 bytes per grid.

A differential test compared the previous and cached fields across
240 generated grids and 28,874 update budgets, including the allocation
fallback. Queue order, distance fields, pending pad costs and completion
steps matched. The repository tests cover predecessor direction, corners
and delayed pads. To run them, use `zig test src/shared/nav.zig`.

Two native19 runs preceded four cache runs and a third native19 run
followed them. The table averages each run's reported metrics. All
match segments averaged 16 bots, 103 draws and 111,062 triangles.
Thermal status was zero at each start and end. See `navigation.csv`
for per-run results.

| Build | Route FPS | Match FPS | Mean ms | Simulation ms | CPU ms | App median / p95 / p99 ms | Presented FPS | Presented p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| native19 | 56.02 | 55.27 | 18.092 | 1.187 | 14.57 | 17.81 / 22.59 / 24.38 | 55.17 | 33.39 |
| Navigation cache | 55.96 | 55.23 | 18.107 | 0.918 | 14.56 | 17.79 / 22.33 / 24.57 | 55.14 | 33.39 |

Simulation dropped by 0.269 ms (23%) in combat and 0.193 ms on the
route. All four cache runs were below all three controls for simulation.
The 0.015 ms increase in mean frame time falls within the run-to-run
spread. CPU submission can include driver waits. The cache saves
simulation work without a demonstrated improvement in presentation.
The cached build averaged 146.6 MiB end PSS and was 1.44 ms over the
60 Hz frame budget. These short samples cannot establish sustained FPS.

For the cache build, 16 full-size pairs against native19 had mean
absolute RGB error 0.00510 out of 255. Six were byte-identical in RGB.
Differences above eight levels were confined to the HUD clock and
bot labels at 714 and 1340. The mean absolute error in frame-to-frame
change was 0.00020 for 310–311 and 0.00286 for 1234–1235. The archive
contains the source frames, side-by-side pairs, 20× difference images
and the separately signed, timed `nav.apk` (SHA-256 prefix `20d9f459e7b6`).
Screenshot readbacks ran in a separate build.

#### Skipping sky reflections below the blend boundary

In `reflectedSky` the sky texture has zero weight below the lower
edge of its smoothstep. An experimental return of `irrDown` there
reduced G52 shortest-path arithmetic estimates from 9.33 to 7.13
cycles for the gun and 10.17 to 7.00 for the hands. The gun's longest
path rose from 17.83 to 18.00. All four affected shader pairs extracted
from the release APK linked and compiled. See `horizon.json`,
`checkgate.log` and `horizon.csv` in the archive.

| Trial | Route FPS | Match FPS | Match mean ms | Reload ms | Aim ms | Presented FPS |
|---|---:|---:|---:|---:|---:|---:|
| Cache control, nav4 | 55.94 | 55.26 | 18.096 | 20.550 | 19.717 | 55.14 |
| Sky test 1 | 56.16 | 55.32 | 18.077 | 20.600 | 19.667 | 55.26 |
| Sky test 2 | 56.10 | 55.29 | 18.086 | 20.617 | 19.583 | 55.14 |
| Cache control, nav5 | 55.99 | 55.16 | 18.129 | 20.617 | 19.850 | 55.02 |

These are the four relevant timed runs. The native19 reverse control
and separate screenshots occurred between nav4 and the first sky test.
The mean advantage was 0.031 ms, smaller than the 0.033 ms difference
between the two cache controls. Reload time increased by 0.025 ms.
The experiment remains outside the release build. A shader shortcut
can affect only part of the 0.383 ms isolated by bypassing the entire
reflection path.

The 16 native pairs comparing the sky test against the cache build
averaged 0.00547 absolute RGB error on a 0–255 scale. The largest
differences again occurred around the clock and bot labels. The
per-frame summary is in `horizon-visual.txt`.

#### December 19 native Suburb rendering experiments

The control is the navigation cache release (SHA-256 prefix
`20d9f459e7b6`). The Galaxy A21s ran the same native 1600 × 720,
60 Hz route and 450-frame combat segment at scale 1.00. The combat
control averaged 16 bots, 103 scene draws and 111,062 submitted
triangles. Reload covers markers 1200–1260 and aim covers 1320–1380.
The raw logs, APK hashes, source comparisons and `suburb.csv` are
in `~/ssd/ironflare/a21s-native21`.

Use `python3 tools/a21s_frames.py --short RUN.log RUN.latency` with
a single monotonic replay log and the corresponding SurfaceFlinger
layer samples. The results marker closes the last 30 frames. The
tool drops duplicate display timestamps from overlapping polls.
For example, base4 has 448 measured presentation intervals, 40 longer
than 1.5 refresh periods. This measures display timing. Submission
time, GPU execution and presentation can overlap.

| Test | Combat FPS | Mean ms | Decision |
|---|---:|---:|---|
| Controls 1 and 2 | 55.51 / 55.34 | 18.043 | Reference for presentation tests |
| Skip touch overlay | 55.45 | 18.034 | Diagnostic only |
| Skip HUD | 54.97 | 18.192 | Diagnostic only |
| Skip native blit | 56.58 | 17.674 | Diagnostic only. The copy is needed for presentation |
| Draw opaque buildings before the foliage depth pass | 55.08 / 55.12 | 18.148 | Reverted. Keep the foliage depth pass and original order |
| Controls 3 and 4 | 55.23 / 55.18 | 18.115 | Reference for shadow tests |
| Skip moving shadow reads | 55.96 | 17.870 | Diagnostic only. Saves 0.245 ms including driver effects |
| Skip moving shadow path | 56.51 | 17.696 | Diagnostic only. Saves 0.419 ms including generation |
| Defer generic instance uniform writes to first draw | 55.25 / 55.45 | 18.067 | Within control variation. Reverted |

The shadow tests overlap. Both static and moving shadows remain enabled.
Two early lookup runs (cube1 and cube2) hit the analytic fallback
because an OpenGL error was already pending before the upload. Their
54.50 and 54.46 FPS do not measure the lookup. A separate instrumented
build checked the error before texture creation and confirmed a nonzero
3D texture on both runs. No screenshot readbacks ran in timed builds.

#### Suburb tone mapping and reload depth order

The first-person gun uses a dedicated mesh until reloading selects
the full model. At load time `gunart.zig` now applies the same stable
32-bin ordering to the indexed Mid models before the magazine and bolt
views share their mesh buffers. No triangles, vertices or draw calls
were removed. The ordering can change the winner of a depth tie.

The other test changed how `gfx.zig` converts lit linear RGB to display
RGB. The 64³ RGB10_A2 volume stores the response of `toneLinear` with
a toe setting of 0.85 followed by `toDisplay`. Its quartic input grid
puts more samples near black. It takes 1 MiB of GPU storage, with
temporary CPU storage released after upload. The cloud texture uses
a different texture target and a different program. Scene lighting,
shadows, material response and grading remain dynamic. Unavailable
textures, other toe or desaturation settings, and RGB values above 4
retain the analytic path. This is an interpolation of the existing
curve and can change rounding.

| Short test | Route FPS | Combat FPS | Mean ms | Reload ms | Aim ms | Presented FPS |
|---|---:|---:|---:|---:|---:|---:|
| Lookup only, three trials | 56.35 | 55.60 | 17.985 | 20.456 | 19.589 | 55.51 |
| Reload only, two trials | 56.23 | 55.96 | 17.872 | 19.850 | 19.725 | 55.82 |
| Before, base6 | 55.78 | 55.41 | 18.047 | 20.500 | 19.633 | 55.25 |
| Combined 1 | 56.46 | 56.30 | 17.762 | 19.583 | 19.367 | 56.17 |
| Combined 2 | 56.24 | 56.08 | 17.832 | 19.750 | 19.583 | 55.94 |
| Include foliage, two trials | 56.41 | 55.84 | 17.908 | 19.784 | 19.592 | 55.71 |
| Combined 3 | 56.40 | 56.00 | 17.857 | 19.950 | 19.467 | 55.82 |
| After, base7 | 56.00 | 55.48 | 18.025 | 20.533 | 19.533 | 55.36 |

The combined APK (`6d15ea34f741`) saved 0.219 ms per frame and
0.756 ms in the reload window against base6 and base7. Average app
p95 improved from 22.46 to 21.68 ms but p99 rose from 23.88 to
24.25 ms. Display p95 remained 33.37 ms. The third lookup-only
trial fell to 55.15 FPS even with the texture bound. The combined
results were more consistent. Including foliage in a second half of
the volume cost 0.091 ms versus the combined mean and was dropped.

The packaged game files matched the control except for libmain.so.
Mali Offline Compiler and glslang checked the clear, hazy and weather
programs. With the analytic fallback still present, longest-path ALU
cycles on the wall, gun and hands rose from 6.58, 17.83 and 15.58 to
6.83, 18.00 and 15.75. A separate source experiment with just the
lookup path estimated 5.30, 16.25 and 13.87 cycles. These are compiler
estimates. The extra dependent read and branch do not benefit every
workload.

Sixteen matching midday frame pairs at 1600 × 720 gave a mean absolute
RGB difference of 0.04942 out of 255 and an average 8 × 8 block luma
SSIM of 0.99981. Four weapon icon pixels per frame, the clock and bot
labels account for all differences above eight levels except two pixels
on the gun in frame 1250 and one in frame 1280. Mean absolute change in
frame-to-frame differences was 0.05373 for 310–311 and 0.07062 for
1234–1235. See `combined-visual.txt`, `combined-pixels.txt` and
`combined-ssim.txt` in the archive. The captures ran separately.

#### Native combat and racing sweep on the SM-A217F

The same phone ran the combined release first and the navigation-cache
control in reverse order. Both used the native 1600 × 720 surface,
scale 1.00, full lighting and the same game assets. Each row below
uses the final 450 frames, following the warm-up and 900-frame route.
Suburb uses the means of the interleaved trials above. The other maps
have one observation per build here. Combat had 16 bots. Racing used
the existing auto-drive workload with 11 competitors in the field.
The infantry counter reads zero in a race. These are short scripted
segments. Differences between single runs need repeat measurements.

| Map | Control FPS | Combined FPS | Combined ms | Presented FPS | Draws | Triangles |
|---|---:|---:|---:|---:|---:|---:|
| Alpine | 59.75 | 59.80 | 16.72 | 59.80 | 76 | 67,405 |
| Construction | 53.10 | 52.99 | 18.87 | 52.97 | 82 | 125,714 |
| Desert | 57.63 | 57.99 | 17.24 | 58.00 | 67 | 108,620 |
| Forest | 56.21 | 56.31 | 17.76 | 56.30 | 84 | 68,647 |
| Islands | 59.80 | 59.66 | 16.76 | 59.67 | 82 | 70,895 |
| Suburb | 55.45 | 56.13 | 17.82 | 55.98 | 103 | 111,062 |
| Frontier Town Racing | 49.93 | 48.65 | 20.55 | 48.66 | 264 | 165,857 |
| Forest Camp Racing | 33.85 | 33.41 | 29.93 | 33.43 | 298 | 292,865 |

The two races ran below the control. The first version enabled the
lookup only on Suburb but the other shaders could still contain a
runtime branch. The next comparisons isolate that cost, the order of
foliage instances and the cost of binding materials and camera matrices.
See the `maps` directory and `maps-report.csv` in the native21 archive.

#### Suburb after warm-up

A separate signed instrumented build (`ea67a79f1683`) used the combined
renderer. It looped the 450-frame camera path with uninterrupted game
simulation, 16 bots and no screenshot capture. The 112 complete loops
covered 50,400 frames in 913.79 seconds. The app averaged 55.16 FPS.
SurfaceFlinger measured 55.15 FPS over 50,398 display intervals. The
display median was 16.69 ms, p95 was 33.38 and p99 was 33.44. Of those
intervals, 4,359 exceeded 1.5 refresh periods (8.65%). Peak sampled PSS
was 172.84 MiB. Android reported thermal status zero throughout.

| Frames | FPS | Mean ms | App p95 ms | App p99 ms | Main thread CPU ms | Simulation ms | EndDrawing and query handling ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| First 4,500 | 56.00 | 17.86 | 21.77 | 23.94 | 12.77 | 0.90 | 3.22 |
| Last 4,500 | 53.30 | 18.76 | 23.78 | 26.32 | 11.93 | 1.06 | 5.34 |
| All 50,400 | 55.15 | 18.13 | 22.51 | 25.06 | 12.40 | 0.97 | 3.97 |

The change began around 600 seconds from the start of the route.
Average submitted triangles rose from 110,351 to 110,895 between the
first and last ten loops. The main thread spent less CPU time before
presentation while elapsed time around presentation increased. GPU
timer queries were unavailable. These measurements cannot distinguish
GPU queue backpressure, frequency changes and display waits. The last
4,500 frames needed another 1.81 ms per frame to reach 59 FPS and
2.10 ms to reach 60. The app counter based on elapsed marker times
and the mean of the individual frame durations differ by 0.01 FPS.
See `duration-windows.csv`, `duration-display.json`, `duration.f32`
and `duration-profile.txt` in the same archive.

#### Forest Camp Racing and Construction on the Mali-G52

Arm libGPUCounters sampled the combined build every 200 ms. The
instrumented APK used the same game library as the uninstrumented
release. The first and last Forest Camp controls bracketed the
diagnostic runs. The following rates use seven complete 60-frame
windows from frame 1140 to frame 1560. FPS and mean frame time use
the full 450-frame segment. Traffic and shaded quads are estimates
from device-wide counters, including passes outside the main view.

| Run | FPS | Mean ms | Active Mcycles/frame | Read MB/frame | Write MB/frame | Shaded quads/frame | Overdraw |
|---|---:|---:|---:|---:|---:|---:|---:|
| Forest Camp first | 33.87 | 29.525 | 28.83 | 61.05 | 36.02 | 1,529,880 | 1.79 |
| Skip scenery | 54.13 | 18.474 | 16.30 | 22.12 | 15.99 | 849,675 | 0.99 |
| Skip terrain chunks | 35.29 | 28.337 | 28.32 | 49.43 | 30.28 | 1,763,802 | 2.06 |
| Skip vehicle draws and related effects | 38.06 | 26.274 | 26.08 | 55.40 | 33.21 | 1,491,907 | 1.75 |
| Forest Camp last | 33.25 | 30.075 | 29.06 | 61.39 | 36.88 | 1,531,406 | 1.79 |
| Frontier Town | 49.4 | 20.243 | 18.23 | 28.34 | 18.58 | 991,714 | 1.16 |
| Construction | 52.57 | 19.022 | 18.31 | 36.77 | 25.55 | 841,993 | 1.10 |
| Construction without scenery | 59.93 | 16.686 | 11.03 | 14.79 | 10.54 | 806,363 | 1.05 |

Removing scenery saved 11.33 ms against the two Forest Camp controls
but still left a 1.53 ms deficit to 59 FPS. Skipping terrain increased
overdraw from 1.79 to 2.06. It removed terrain work and exposed more
of the background. Those savings overlap with the scenery and vehicle
tests. All three switches are diagnostics. None are enabled in the game.

On Forest Camp, the first control recorded 97.31% core utilization,
84.15% fragment queue utilization and 40.07% non-fragment queue
utilization. Partial warps averaged 49.16% and the sample cull rate
averaged 24.76%. External read stalls averaged 0.14%. The last control
was within 0.4 MB/frame of the first on reads.
The counters do not establish an exclusive GPU duration per function.

The optional counters in `tools/a21s_frames.py` report primitive and
shaded-quad counts, external writes and early and late depth activity.
Counter deltas are prorated by sample overlap, percentages by elapsed
time. A counter missing from any sample is omitted. See
`race-counters.csv`, `race-pmu.txt` and the underlying `maps/*.log`.

#### Full-range tone mapping and race terrain submission

The next build sampled the same display transform from a 128³ RGB10_A2
volume. It maps each nonnegative linear component `c` to
`sqrt(c / (c + 4))` before scaling to texel centers. This covers bright
specular values without a per-fragment fallback above 4. The smaller
64³ trial described above used that fallback. Each texel channel depends
on its own input, the minimum and the maximum across RGB. At load time
the worker pool divides the table by maximum channel index. Each worker
evaluates ordered triples and writes all permutations. An exhaustive
test against the direct generator matched all 2,097,152 packed texels.
The volume requires 8 MiB on the GPU and an 8 MiB temporary upload.
Interpolating this table can differ from evaluating the curve directly.

The clear combat programs for walls, street geometry, packed guns and
hands use the table with their fixed 0.85 toe saturation. Haze and
weather keep the analytic curve, as do unsupported uploads and other
desaturation settings. The Mali-G52 offline arithmetic estimates fell
from 6.83 to 5.30 cycles for the opaque flat wall, 8.13 to 6.53 for the
street, 15.75 to 13.80 for hands and 18.00 to 16.30 for the packed
gun. The texture estimate increased by 0.50 cycles on each path.
These estimates apply to individual fragment shaders. The following
times came from the phone.

The race trial reused camera matrices per program and texture bindings
across adjacent terrain chunks, with the same draw order, geometry and
materials. The short sweep below combines that change with the new
table and reload ordering. Each row compares a 450-frame segment at
native 1600×720 against the earlier control. The route column is the
separate 900-frame run. A positive saving means a shorter average
frame. Timing includes normal rendering and presentation.

| Map | Control FPS | Control ms | Route FPS | Match FPS | Match ms | Saved ms | Presented FPS | App p95 / p99 ms | Intervals over 25 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Alpine | 59.75 | 16.736 | 59.91 | 59.93 | 16.686 | 0.050 | 59.94 | 19.53 / 21.38 | 0.00% |
| Islands | 59.80 | 16.722 | 59.35 | 59.81 | 16.720 | 0.002 | 59.80 | 19.86 / 23.13 | 0.22% |
| Desert | 57.63 | 17.352 | 59.09 | 59.02 | 16.943 | 0.409 | 59.02 | 19.61 / 21.24 | 1.56% |
| Forest | 56.21 | 17.790 | 58.32 | 56.91 | 17.572 | 0.218 | 56.89 | 22.05 / 25.12 | 5.35% |
| Suburb | 55.45 | 18.036 | 56.76 | 56.32 | 17.756 | 0.280 | 56.17 | 21.44 / 23.73 | 6.70% |
| Construction | 53.10 | 18.832 | 55.37 | 54.05 | 18.501 | 0.331 | 54.04 | 24.46 / 27.97 | 10.91% |
| Frontier Town Racing | 49.93 | 20.028 | 47.03 | 49.77 | 20.092 | -0.064 | 49.82 | 24.70 / 26.57 | 20.31% |
| Forest Camp Racing | 33.85 | 29.542 | 33.78 | 34.01 | 29.403 | 0.139 | 34.02 | 37.31 / 42.13 | 68.15% |

In forward and reverse runs with the same table, Desert scored 59.03
and 58.65 FPS. Construction scored 54.39 twice, Forest 56.79 and 56.80,
and Suburb 56.21 and 56.19. The Desert result straddles 59. The
differences on the two racing maps relative to the original control
are also small compared with run-to-run variation. The combined sweep
peaked at 209.8 MiB of sampled process PSS on Forest Camp. The signed
APK SHA-256 is `7a5880479edd5d1ddc4522f6975a49941530daa3c9c70d8970cd01a7a69f3353`.
Of 1,593 non-signature entries only the game library changed from the
control. The native21 archive contains `speed-proof.txt`, the three
lighting modes of Mali compiler output and `maps/speed-*`.

Other isolated trials gave the following results. The control, trial
and reverse-order traces are available in `maps-report.csv`.

- Submitting hands before the gun gave 56.00 / 55.96 FPS on Suburb and
  57.75 / 57.59 on Desert. Keep the original order.
- Sorting Forest Camp trees in depth bands gave 33.84 / 33.75 FPS.
  Moving them before terrain gave 32.58 twice. Keep the existing depth
  pass and terrain order.
- Reusing the prop stream state gave 33.59 / 33.69 on Forest Camp and
  49.18 / 50.32 on Frontier Town. The controls were 33.72 and 50.07.
  Discard this change. Reusing only the terrain submission state gave
  34.31 / 34.07 and 49.91 / 50.61 respectively.

The daylight visual check used 16 native frame pairs per map. Mean
absolute RGB error in 8-bit levels was 0.03085 for Suburb, 0.00703
for Forest, 0.03076 for Desert and 0.01817 for Construction. Mean
8×8 luma SSIM was 0.99982, 0.99997, 0.99985 and 0.99993 respectively.
Comparisons included the HUD. Some differences in the capture pairs
were at moving labels, clocks and tied gun surfaces. See the
`range-*-visual.txt` summaries, paired frames and amplified differences
in the native21 archive. Capture runs are separate from timing runs.

For Suburb, another 112 native frame pairs covered the seven non-midday
presets. In each case the reference and trial used the same preset.

| Environment | Mean absolute RGB error, 8-bit levels | Mean 8×8 luma SSIM |
|---|---:|---:|
| Golden hour | 0.021833 | 0.999901 |
| Overcast | 0.027373 | 0.999873 |
| Dawn | 0.024497 | 0.999891 |
| Rain | 0.002481 | 0.999991 |
| Moonlight | 0.001260 | 0.999997 |
| Aurora | 0.001715 | 0.999994 |
| Galaxy | 0.002187 | 0.999992 |

The two largest clusters outside the fixed HUD were the Ironclad
label in dawn frame 1280 and the Neon Gunslin label in rain frame
1365. See `weather-outliers.png` and the `speed-*-count-pixels.txt`
reports in the archive. The numbers include those pixels.

#### Visibility, terrain state and race captures

The `faces` test cached face planes for large, one-sided Construction
meshes and reused a filtered index buffer while the camera stayed
inside a one-metre sphere. The original indices remained available
for all shadow and fallback draws. In trial/control/control/trial
order, the short matches returned 52.89 / 52.98 / 53.51 / 53.09 FPS.
The index filter removed 6,532 of 125,714 submitted triangles per frame
but increased mean time from 18.782 to 18.872 ms. Discard the filter.

For race visual comparisons only, capture builds drove the camera
smoothing and wind with the same simulation clock on both sides.
The timed builds retained normal camera updates and wind. Each race
has 16 full-size pairs. On Forest Camp, 12 pairs were identical and
the other four differed only in the speed readout and its bar. Mean
absolute error was 0.0306 levels and mean luma SSIM was 0.99960. On
Frontier Town, mean absolute error was 0.0585 and mean luma SSIM was
0.99980. Changes over eight levels in a channel were confined to the
pulsing nitro button and speed display. See `race-boxes.txt`,
`race-outliers.png` and the `rtest-*` comparisons.

#### Forest foliage and static material trials

In Forest Camp's diffuse leaf program, removing building tint and
window decoding reduced the compiler's varying-stage arithmetic
estimate from 5.50 to 4.17 cycles and load/store from 30 to 26.
Work registers went from 54 to 48, leaving estimated occupancy at
50%. A separate trial cached the leaf tone curve at its own zero
toe saturation. Diffuse leaf fragment arithmetic fell from 6.47 to
5.37 cycles, texture cost rose from 1.50 to 2.00 and varying cost
remained 1.50. Both variants linked in all three scene modes.

| Trial | Forest Camp FPS | Forest Camp mean ms | Forest combat FPS | Decision |
|---|---:|---:|---:|---|
| Controls | 34.00 / 33.77 | 29.512 | 56.67 / 56.63 | Keep |
| No building tint branch on diffuse leaves | 34.00 / 33.53 | 29.618 | Unchanged shader | Revert |
| Separate leaf tone table | 33.65 / 33.79 | 29.657 | 56.61 / 56.77 | Revert |

The separate leaf volume required an extra 8 MiB and showed no
repeatable match improvement. Both trials preserved the depth pass,
wind and tree count. See `foliage-control-resumed.log`, `sprig-*`
and `canopy-*` in native21.

The independent static prop experiment reused the existing 0.85
curve in clear `STATIC_PROP` variants. These shaders declare zero
sway, so their toe setting is constant. It required no extra volume
and left foliage unchanged. The Mali-G52 hard-shadow opaque fragment
estimates changed from 10.42 to 9.03 arithmetic cycles for flat
props, 14.13 to 12.70 for normal-mapped props and 13.08 to 11.80
for unlayered normal-mapped props. Each added 0.50 texture cycles.

| Map | Control FPS | Trial FPS | Control mean ms | Trial mean ms | Saved ms |
|---|---:|---:|---:|---:|---:|
| Suburb | 56.41 / 56.20 | 56.87 / 56.69 | 17.761 | 17.612 | 0.149 |
| Construction | 54.26 / 54.27 | 54.49 / 54.49 | 18.428 | 18.352 | 0.076 |
| Forest | 56.67 / 56.77 | 56.79 / 56.74 | 17.631 | 17.617 | 0.014 |

The trial ran first and last. Draw counts and submitted triangle
counts matched on all three maps. The Forest difference is smaller
than the variation between controls. See `static-result.txt`,
`maps/trim*` and `maps/stock[12]*`.

#### Desert endurance with the full-range table

Before the static prop trial, the combined build ran 53,100 measured
frames with 16 bots in 916.051 seconds. Mean frame time was 17.251 ms
(57.97 FPS). The median, p95 and p99 were 16.981, 21.022 and 23.850 ms.
The first and last 4,500 frames averaged 58.65 and 56.79 FPS. Main
thread CPU time averaged 10.93 ms, with 0.83 ms of simulation.
Sampled process PSS peaked at 162.61 MiB and Android thermal status
remained zero. The driver exposed no usable GPU timer result.

One logcat loop marker was missing (103 of 118). The strict marker
parser rejected the trace. The independent binary frame log contained
all 53,100 records and agreed with the elapsed start and end times.
The 53,078 captured SurfaceFlinger intervals exclude the last 356 ms.
They averaged 57.97 FPS, with 3.37% over 1.5 refresh intervals and
a p99 of 33.41 ms. No missing marker or display interval was filled
in. See `soak-desert/complete-frames.json` and `end-summary.py`.

#### Render thread samples on both race tracks and Construction

Simpleperf recorded the optimized native build with symbols using the
user-mode task clock at 1 kHz. The three captures began 3.5–7.4 seconds
before the measured match and ended 4.3–13.2 seconds after it. Filter
each recording to the thread ID on the raylib frame markers and the
monotonic time from frame 1140 to the benchmark result. See the raw
recordings, filters, symbol tables and `coverage.txt` in the native21
`profile` directory. Separate runs without sampling determine FPS.

| Share of active render-thread samples | Forest Camp | Frontier Town | Construction |
|---|---:|---:|---:|
| Filtered samples | 9,614 | 7,654 | 5,668 |
| All of libGLES_mali.so | 55.37% | 59.60% | 55.19% |
| propart.Props.drawWhere | 5.13% | 1.45% | 2.22% |
| cstatep_build_uniforms_samplers_images | 4.38% | 3.74% | 3.37% |
| gles_buffer_slave_sync | 2.67% | 2.68% | 1.31% |
| memcpy | 2.57% | 4.43% | 3.39% |
| gles_vertexp_prepare | 2.51% | 2.10% | 1.98% |
| propart.Props.pickInstances | 2.21% | 0.37% | 0.44% |
| rlVertex3f | 1.53% | 2.14% | 3.79% |

The driver total includes individual driver functions in this table.
Sampling excludes time spent sleeping or waiting for presentation.
These are CPU samples, and they do not measure shader execution time.
In Forest Camp, 130 samples in `drawWhere` mapped to copying visible
transforms to the instance stream. Another 78 mapped to normalizing
the eye direction for camera-facing tree cards. The source locations
come from the unstripped game library and llvm-addr2line. See
`cpu-forest_race-lines.txt`.

#### Checking static props and the Construction visibility bake

The static material release rebuilt to identical bytes, with SHA-256
`80df865198b1e7f84a844e6694c5e8c72173cf15edbc5b55ea55e98106c5355f`.
The APK signature verified. The asset audit checked eight maps, 351
placed kinds and 2,604 files with zero problems. Only libmain.so
changed among the 1,593 non-signature APK entries relative to the
navigation control. The release uses the original gameplay clock.

The table covers 16 native daylight pairs per combat map. All pixels
including HUD elements contribute to both metrics. See
`rigid-comparison.log`, `rigid-crops.png` and the per-map paired
frames and 20× differences in the native21 archive.

| Map | Mean absolute RGB error, 8-bit levels | Mean 8×8 luma SSIM |
|---|---:|---:|
| Suburb | 0.03144 | 0.999823 |
| Forest | 0.00702 | 0.999973 |
| Construction | 0.01872 | 0.999931 |
| Desert | 0.03260 | 0.999842 |
| Islands | 0.02423 | 0.999901 |
| Alpine | 0.01772 | 0.999924 |

A separate experiment generated per-instance visibility data for
Construction and Forest. Construction went from 125,714 to 119,971
triangles and from 82 to 80 draws. Two trials reached 54.57 and 54.93
FPS. The overall image error was just 0.00284 levels. Magnified
differences nevertheless showed part of a distant orange barrier
missing through a gap at frame 1325 and through another opening at
frame 1365. The sampled visibility data cannot guarantee visibility
through narrow gaps, so it stays out. See `seen-outliers.png`. Forest
went from 68,647 to 68,443 triangles with no repeatable frame time
benefit at 56.68 and 56.79 FPS. Its extra data stays out too.

#### Packed transforms and the signed Android build

A worker-pool trial partitioned the instance copy and camera-facing
card updates by prop kind after counting the visible instances. The
threads wrote disjoint ranges of the existing stream, preserving the
batch order. In trial/control/control/trial order, Forest Camp measured
34.05 / 34.15 / 34.22 / 34.41 FPS. The trial lost the first comparison,
and its mean CPU elapsed time through submission increased from 24.05
to 24.17 ms. Leave this change out. See `pack-report.log`.

The signed static prop release ran the following short matches at
native resolution after the paired experiments. Controls are the
same navigation build used for the earlier full-range table. This
table reports all maps from one uninterrupted sweep. Positive
remaining time is the reduction needed to reach 59 FPS.

| Map | Control FPS | Route FPS | Match FPS | Mean ms | Remaining ms | Presented FPS | App p95 / p99 ms | PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Alpine | 59.75 | 59.87 | 59.93 | 16.686 | 0 | 59.93 | 19.11 / 22.28 | 150.6 |
| Islands | 59.80 | 59.38 | 59.77 | 16.731 | 0 | 59.80 | 19.54 / 22.38 | 146.6 |
| Desert | 57.63 | 59.15 | 59.12 | 16.915 | 0 | 59.14 | 19.74 / 20.85 | 142.5 |
| Forest | 56.21 | 58.44 | 56.78 | 17.612 | 0.663 | 56.77 | 22.15 / 24.54 | 145.8 |
| Suburb | 55.45 | 56.72 | 56.35 | 17.746 | 0.797 | 56.28 | 21.75 / 23.65 | 152.6 |
| Construction | 53.10 | 55.16 | 54.38 | 18.389 | 1.440 | 54.37 | 23.80 / 27.22 | 142.6 |
| Frontier Town Racing | 49.93 | 47.00 | 49.89 | 20.044 | 3.095 | 49.93 | 24.66 / 26.43 | 199.8 |
| Forest Camp Racing | 33.85 | 33.92 | 33.94 | 29.464 | 12.515 | 33.89 | 37.47 / 40.36 | 211.8 |

The two race deltas relative to the navigation control fall within
run-to-run variation. Relative to an ideal 16.667 ms frame, Forest
Camp still needed 12.80 ms and Frontier Town needed 3.38 ms. See
`maps/static-*`, `rigid-proof.txt`, `rigid-promotion.sha256`,
`rigid-rebuild-signature.log` and `rigid-assetcheck.log` in native21.

#### Endurance and complete races on the A21s, 19 December 2026

Two of the eight maps cleared a 59 FPS average for at least 15 minutes.
The short Desert result did not hold over the longer run. All timings
below come from the SM-A217F at 1600 × 720, scale 1, 60 Hz and full
lighting. The phone reported thermal status 0 throughout the samples.
That status alone cannot rule out changes in GPU frequency.

The release sweep above used the signed game APK. For the longer runs
the same renderer and assets ran in release-optimized measurement APKs.
These added thread clocks, in-memory frame records and longer benchmark
durations. Combat repeats the 450-frame camera segment after warm-up
and the route, with continuous simulation and 16 bots in every recorded
frame. Each race follows the automated driver through the results state.
Those races finished in under 15 minutes and do not establish sustained
performance. Timing and image capture were separate.

| Map | Frames | Seconds | FPS | Mean ms | App p95 / p99 ms | Main CPU ms | Presented p95 ms | Late intervals | Needed for 59 / 60 FPS in ms | Peak PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Alpine | 54,900 | 917.3 | 59.849 | 16.709 | 19.10 / 21.40 | 10.92 | 16.76 | 0.13% | 0 / 0.042 | 161.2 |
| Islands | 54,450 | 913.3 | 59.620 | 16.773 | 19.74 / 23.36 | 10.71 | 16.76 | 0.50% | 0 / 0.106 | 159.7 |
| Desert | 53,100 | 915.1 | 58.023 | 17.234 | 20.97 / 23.77 | 10.95 | 16.78 | 3.27% | 0.285 / 0.568 | 157.6 |
| Forest | 52,200 | 912.9 | 57.179 | 17.489 | 21.27 / 23.28 | 11.34 | 16.84 | 4.81% | 0.540 / 0.822 | 161.2 |
| Suburb | 50,400 | 910.0 | 55.385 | 18.055 | 22.48 / 25.06 | 12.37 | 33.38 | 8.17% | 1.106 / 1.389 | 164.1 |
| Construction | 49,500 | 916.8 | 53.992 | 18.521 | 24.33 / 27.05 | 11.80 | 33.38 | 10.94% | 1.572 / 1.855 | 157.3 |
| Frontier Town Racing | 4,664 | 87.9 | 53.038 | 18.855 | 24.60 / 28.30 | 15.01 | 33.37 | 12.97% | 1.905 / 2.188 | 194.6 |
| Forest Camp Racing | 12,648 | 333.6 | 37.913 | 26.376 | 34.89 / 39.08 | 18.21 | 33.45 | 55.29% | 9.427 / 9.709 | 217.0 |

The main CPU column measures active time on the render thread through
submission. It excludes worker threads, sleep and final presentation.
The GPU timer did not provide a valid duration. Late intervals exceed
1.5 display periods in overlapping SurfaceFlinger samples. The complete
presentation histories agree with the app averages within 0.01 FPS.
Desert lost some log messages in loop 56 and Suburb lost the loop 18
summary. The strict log-only parser failed on those traces. The table
uses every binary frame, checked against elapsed time from the first
and last markers, and the independent presentation histories.

For the first and last 4,500 combat frames, Suburb went from 56.30 to
53.69 FPS, Desert from 58.70 to 56.94, Forest from 57.98 to 55.86 and
Construction from 54.93 to 52.67. On Suburb active CPU time fell from
12.72 to 11.85 ms while elapsed time between the end of submission
and the end of the frame rose from 3.13 to 5.14 ms. That interval
includes driver work and waits. It cannot isolate GPU time.

Forest Camp's slowest complete 450-frame block averaged 30.82 FPS with
323,113 submitted triangles and 301 draws per frame. Its fastest block
averaged 43.86 FPS. Active main-thread work alone exceeded the 16.95 ms
budget in 62.66% of frames. On Frontier Town the opening block averaged
47.76 FPS, the fastest reached 59.06 and 22.21% of frames exceeded the
CPU budget. The CPU and GPU workloads overlap, so adding their costs
would overstate the frame time.

See `a21s-all-maps.csv`, `race-blocks.txt`, and each run's
`complete-frames.json`, `duration.proof`, `duration.f32` and
SurfaceFlinger trace in the native21 archive. The final Desert,
Forest and Construction runs are under `rigid-times`. The other
combat runs are in `soak-*` and races in `full-*` at the archive root.

#### Sharing racing road vertices

The preceding endurance table is the control for this experiment.
The trial changed `models.zig` so `finishChunkPiece` called
`Builder.finishIndexed` on both mobile race courses, as it already
did on the combat maps. The
road surface, roadside details and decals came from unindexed triangle
lists. The existing indexer compares all bits of position, normal,
tangent, UV and color. It preserves triangle order and UV seams.
It falls back to the original list above 65,535 input vertices, on
allocation failure or when fewer than 10% of the vertices are shared.
All of this work happens while loading the map.

The indexed trial ran first and last, with the two controls in between.
A second experiment on Forest Camp used the display lookup table on
dry, hazy roadside surfaces and static props. It ran immediately before
the first control and after the second. Each sample below uses the
same 450-frame racing benchmark. Positive savings use the difference
in mean frame time across the two runs.

| Map and path | Route FPS | Match FPS | Mean ms | Saved ms | Match p95 ms |
|---|---:|---:|---:|---:|---:|
| Forest Camp control | 34.12 / 34.11 | 33.95 / 33.73 | 29.551 | 0 | 37.43 / 38.26 |
| Forest Camp indexed | 35.12 / 35.14 | 35.18 / 35.03 | 28.486 | 1.065 | 34.59 / 35.15 |
| Forest Camp haze table | 34.00 / 34.08 | 34.03 / 33.83 | 29.473 | 0.078 | 37.03 / 37.70 |
| Frontier Town control | 47.69 / 46.84 | 50.73 / 49.86 | 19.884 | 0 | 25.07 / 24.99 |
| Frontier Town indexed | 47.82 / 47.79 | 51.00 / 50.92 | 19.623 | 0.261 | 24.34 / 24.73 |

The indexed matches retained 298 draws on Forest Camp and 264 on
Frontier Town. The haze table reduced Mali-G52
roadside arithmetic from 10.33 to 9.08 cycles and raised texture cost
from 3.00 to 3.50. The match difference fell inside control variation,
both route runs slowed, and sampled PSS reached 220.9 MiB. Keep the
analytic haze curve. See `index-result.csv` and `haze-*-fragment.log`.

The indexed comparison used 16 native camera pairs per track, the
identical previous renderer on the reference side, and fixed camera
smoothing and wind in both capture builds only. Across all 32 pairs,
no RGB pixel changed outside the speed display and pulsing nitro
control. Including the HUD, Forest Camp's mean absolute error was
0.01881 levels with luma SSIM 0.999755. Frontier Town's error was
0.03673 levels with SSIM 0.999849. See `road/hud-check.py`,
`road/race-outliers.png` and the paired 1600 × 720 frames in `road/`.

The two-track trial APK rebuilt byte for byte with SHA-256
`bd7b2ad55dc529b09b9680c714ed69f6bcadaa92f97872db8c73d71b10f0dc08`.
The v2 signature and all 2,604 asset checks passed. Only the native
library differed from the navigation control among the 1,593
non-signature package entries. The following full-race tests determine which tracks keep the change.

#### Complete races and the final map selection

The automatic driver reached the finish in 12,648 frames on Forest
Camp. The indexed run took 327.598 s, down from 333.603 s. The gain
of 0.475 ms per frame over the complete race was smaller than the
gain during the opening benchmark. Its active main-thread time alone
still exceeded the 16.949 ms budget for 59 FPS.

Frontier Town's first complete indexed race was 0.272 s slower than
the control. Four additional complete races ran in indexed, control,
control, indexed order. Each completed 4,664 frames. Results were
mixed and the pooled frame time favored the control by 0.024 ms.
Keep the original Frontier Town path and use indexing on Forest Camp.
The table pools frame records within each row.

| Course and path | Complete race FPS | Mean ms | App p95 / p99 ms | Presented FPS | Late intervals | Main CPU ms | Peak PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Forest Camp control | 37.913 | 26.376 | 34.89 / 39.08 | 37.915 | 55.29% | 18.21 | 217.0 |
| Forest Camp indexed | 38.608 | 25.901 | 33.36 / 37.55 | 38.608 | 53.40% | 18.09 | 215.1 |
| Frontier Town control, three runs | 53.151 | 18.814 | 24.59 / 28.19 | 53.152 | 12.73% | 15.01 | 194.7 |
| Frontier Town indexed, three runs | 53.083 | 18.838 | 24.55 / 28.03 | 53.085 | 12.77% | 15.08 | 194.1 |

See `frontier-runs.csv`, `full-frontier.py`, `index-times/full-forest_race`
and `rigid-all-maps.csv` in native21. The older December 1 result of
59.93 FPS used a 450-frame car segment on T6. The local backup records
T6's removal on December 5 in `7e760570` and the addition of
`forest_race.zig` on December 7 in `6a7d1f1f`. The old T6 result
cannot establish the performance of today's Forest Camp course.

The final release APK has SHA-256
`1905511d3e3774547663c4c7a63a24f1b591736cc2b73da555c9c6dfbf31f7d1`.
The rebuild matched the phone APK byte for byte. APK v2 verification,
assetcheck and the Mali-G52 clear, haze and weather shader checks passed.
The six combat maps use the same code as in the endurance table. The
racing selection above changes only the per-map decision to index road
geometry at load time. The longer runs used the corresponding renderer
paths in the timing builds. The short sweep below used the final APK.

| Map | Short control FPS | Final route FPS | Final match FPS | Mean ms | Presented FPS | App p95 / p99 ms | PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Alpine | 59.75 | 59.93 | 59.94 | 16.683 | 59.93 | 18.84 / 19.89 | 148.4 |
| Islands | 59.80 | 59.28 | 59.79 | 16.725 | 59.80 | 19.53 / 22.76 | 150.8 |
| Desert | 57.63 | 59.02 | 58.89 | 16.981 | 58.89 | 19.51 / 21.32 | 146.8 |
| Forest | 56.21 | 58.45 | 56.79 | 17.609 | 56.77 | 21.80 / 25.09 | 151.3 |
| Suburb | 55.45 | 56.72 | 56.70 | 17.637 | 56.53 | 21.40 / 24.69 | 156.2 |
| Construction | 53.10 | 55.28 | 54.49 | 18.352 | 54.49 | 23.66 / 27.52 | 147.5 |
| Frontier Town Racing | 49.93 | 47.72 | 50.02 | 19.992 | 50.02 | 24.67 / 27.28 | 190.2 |
| Forest Camp Racing | 33.85 | 35.10 | 34.59 | 28.910 | 34.60 | 36.77 / 39.50 | 206.3 |

All eight runs in this sweep used the same APK digest, scale 1.00,
a 1600 × 720 surface and a 60 Hz display. Each combat match had 16 bots.
The game reports race opponents separately from combat bots. A route
covers 900 frames and a short match covers 450. The control column
uses the earlier navigation control. Very small differences, such as
Islands and Frontier Town, are within run-to-run variation.

The combined results are in `a21s-all-maps.csv` under
`~/ssd/ironflare/a21s-native21/`. The file includes original and final
short match timings, the longer runs with the selected renderer paths,
presentation timing and the gaps to the 59 and 60 FPS budgets. See
`maps/release21-*` for traces and device verification. Only Alpine
and Islands averaged at least 59 FPS over 15 continuous minutes.

The December 1 notes warned that polling the device could introduce
hitches. A separate check launched the same final APK and left ADB idle
during each short replay, reading the benchmark result after a fixed
delay. Without live polling, the app measured 35.01 FPS on Forest Camp
Racing, 50.08 on Frontier Town Racing and 54.30 on Construction. The
changes from the monitored sweep were +0.42, +0.06 and −0.19 FPS.
These single checks cannot rule out individual hitches. They do show
that the large average deficits remain without live polling. See
`no-poll/check-*`. The phone's original APK and results file were
restored and verified by SHA-256. No benchmark overrides remained.

#### Forest Camp Racing visibility on the A21s

A diagnostic build counted non-glass prop instances during frames
1140 through 1589 of the native 1600 × 720 replay. Each worker counted
its own prop kind. The main thread recorded the actual triangle deltas
around the depth and colour draws. These counters are only for finding
work. Separate release builds without the counters determine frame time.

| Stage in `propart.zig` | Mean instances remaining per frame |
|---|---:|
| Eligible instances before `pickCells` | 24,885.00 |
| Cell distance, projected size, frustum and available mesh | 8,194.60 |
| Individual sphere test | 7,605.32 |
| Local occlusion and instance visibility | 7,605.32 |
| Precomputed cell visibility | 7,491.18 |
| LOD selection and coverage | 7,351.90 |
| Final mesh frustum test including wind | 7,092.66 |
| After submitting both sides of LOD transitions | 7,096.99 |

The selection rejected 71.5% of eligible instances before transition
pairs. This fraction does not describe triangle or pixel rejection.
The precomputed visibility row was available on all 450 frames.
The local software occlusion buffer had usable occluders on zero
frames. The course supplies no eligible solid occluders to that path.
Using tree bounds as solid walls would hide scenery visible between
branches.

The selected props cost 121,974 colour triangles and 44,695 depth
triangles per frame. The largest contributor was `forest/pine_hp.glb`
with 72,330 across all detail levels and both passes. Its most distant
level alone averaged 5,421 camera-facing trees. Each tree used four
triangles in each of two passes, or 43,366 triangles per frame together.
Boulders contributed 17,969 and fallen logs 16,838. These counts
include submissions that the GPU clips or rejects on depth.

See `~/ssd/ironflare/a21s-native22/` for the diagnostic patch,
`maps/probe-forest_race.log`, `breakdown.csv`, experimental patches,
release hashes and per-run captures. Each timing comparison used
trial, control, control, trial order and the same 900-frame route
followed by a 450-frame measured segment. The control is the indexed
Forest Camp release above. All trials kept the foliage depth pass.

| Experiment | Control FPS | Trial FPS | Control ms | Trial ms | Saved ms | Fewer triangles/frame |
|---|---:|---:|---:|---:|---:|---:|
| Far clip plane after LOD selection | 35.075 | 35.030 | 28.511 | 28.547 | −0.037 | 5,642 |
| Hillside check with live height sampling | 35.105 | 34.829 | 28.486 | 28.711 | −0.225 | 7,403 |
| Cached terrain rows and tighter rotating tree bounds | 34.995 | 35.179 | 28.576 | 28.426 | 0.149 | 9,401 |
| One visible index range per terrain or road mesh | 35.000 | 35.060 | 28.572 | 28.523 | 0.049 | 5,243 |
| Cached hillside and far-plane checks before fetching tree matrices | 35.035 | 35.530 | 28.543 | 28.145 | 0.398 | 12,646 |

The table uses equal-length runs, averaging frame time before converting
back to FPS. The cached terrain row uses a replacement reverse pair.
The original second control (`slopebase2`) drew 226 batches and 228,491
triangles instead of 298 and about 292,850. Its paired trial (`slopeb`)
also ran a different approach with 245 draws instead of 309. Both traces
remain in the log. The matched runs saved time in only one direction.

The first two trials raised CPU elapsed time through submission. Both
stay out. The index range trial skipped offscreen groups at each end of
an existing indexed draw. Over the full 12,648-frame race it reduced
triangles from 212,295 to 208,084 per frame. Frame time went from 25.9011
to 25.8893 ms (38.608 to 38.626 FPS). Active main-thread time rose from
18.093 to 18.175 ms. The tiny change did not justify carrying the extra
bounds and renderer state. See `span-times/full-forest_race/`.

The tree trial tests only the most distant camera-facing mesh. It
updates LOD history first. At load time, `models.chunkAt` stores five
rows of vertex heights per axis for complete 28 × 28 terrain patches.
The bounded cache reserves 580 KiB. Only high-detail patches actually
drawn in the current frame contribute to the test. The renderer never
uses coarse mesh seams, skirts or tree canopies as opaque surfaces.

For each horizontal direction interval, the test finds an earlier
grid edge where the ray is above the terrain and a later edge where
it is below. Both must be in the same continuous patch. The entire
rotating tree, including wind displacement, must lie behind a crossing
in every interval it overlaps. Otherwise the tree stays in the draw.
The camera far plane comes from the current projection matrix. Neither
test changes the projection, visibility distance, lighting or depth pass.

A separate geometry test exercised the same Zig code on 240,000
synthetic bounds. An independent double-precision ray check confirmed
crossings for 1,702,998 sampled rays through 94,611 rejected bounds.
It also checked empty bins, partial treetops, bases and objects in
front. See `test-ridge.zig` and `ridge-checks.log`. These tests
complement the A21s visual comparisons.

#### Forest Camp culling with the camera guard

The game can move the camera away from the gameplay eye during a
close-up. Enable terrain occlusion only with matching eye positions,
a single view, the main mobile race pass and fresh visibility data.
Keep the original path for other maps and cameras. The guarded
version (`vista`) reduced the short segment from 292,841 to 280,204
triangles per frame, with 298 draws in both cases. It reached 35.56
and 35.29 FPS against 35.23 and 35.23. Mean frame time fell from
28.385 to 28.229 ms. The mean of the two app p99s rose from 38.46 to
39.60 ms, so this was not a consistent tail-latency improvement.

In 16 paired 1600 × 720 captures, 13 frames were identical. In the
remaining three, differences were confined to the speed or nitro HUD.
No scenery pixels changed outside those windows. Including the HUD,
mean RGB error was 0.014947 levels and 8 × 8 luma SSIM was 0.999784.
See `vista-visual.txt`, `vista-hud.txt`, the full-size pairs and 20×
differences. The comparison covered the daylight course and two
consecutive frame pairs. It does not cover all cameras and weather.

The first guarded race saved all 12,648 app frame times and averaged
38.90 FPS. The host recorder stopped during the race and was restarted.
The presentation analyzer rejected the gap. The table uses fresh,
uninterrupted control and guarded races from `ref-repeat` and
`vista-repeat`, each with 12,648 app frames and 12,647 display intervals.
Both completed with thermal status 0. GPU timer queries were unavailable.

| Full race | FPS | Mean ms | App median / p95 / p99 ms | Presented FPS | Late intervals | Active main CPU ms | Tris/frame | Peak PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Indexed control | 38.619 | 25.894 | 25.54 / 33.19 / 37.43 | 38.62 | 53.43% | 18.087 | 212,294 | 215.99 |
| Guarded culling | 38.798 | 25.775 | 25.48 / 33.10 / 37.21 | 38.80 | 52.73% | 18.169 | 206,797 | 216.68 |

Keep the guarded tree test. Across the repeat it saved 0.119 ms per
frame, with a small increase in active main-thread time. Submissions
fell by 5,497 triangles per frame over the race. The slowest 45 frames
averaged 28.05 FPS against 28.63 in the control. Cutting submissions
alone did not close the gap to 16.667 ms. The guarded release APK was
`bd4c9c329291fcb9add6965d0d5d364df9eb5314f4b44a6d062d14b3d4726eb6`.
Only libmain.so changed among non-signature entries before the
separate course edit below.

#### Forest Camp without the five roadside houses

This is a requested course edit, separate from the visibility changes.
The washhouse, hip-roof house, ranger house, A-frame and log cabin
had no collision. Comparing generated placement lists showed that
all 24,880 other entries kept their positions, angles, scales and
collision types. The lookout, woodshed, lean-to and docks remain.
The Forest combat map and Frontier Town were unchanged.

Rebuilt ground, road, sky visibility, AO and nine reflection probes.
The bake now places the nine probes along the circuit. The regenerated
45 × 45 visibility grid matched the previous grid byte for byte.
The signed APK changed only the native library and 16 course lighting
files outside the signature. It shrank by 392,130 bytes. The asset
check found zero problems across eight maps and 2,604 files.

The house-free build measured 35.79 and 35.63 FPS around a 35.61 FPS
guarded control on the A21s. Mean frame time changed from 28.082 to
28.004 ms. Draws fell from 298 to 296 and submissions from 280,198
to 277,687 triangles per frame. This small timing difference needs
to be considered alongside normal run variation. The 16 full-size
daylight pairs include the intentional scenery and lighting changes.
Mean RGB error was 0.856 levels with mean 8 × 8 luma SSIM 0.99266.
See `no-houses/{before,after}.txt`, `no-houses/package-diff.txt`,
`no-houses/visual.txt` and the `clearcamp-forest_race` comparisons
under `~/ssd/ironflare/a21s-native22/`.

The full race with both changes completed 12,648 frames in 323.63 s.
The game averaged 39.081 FPS (25.588 ms), with median / p95 / p99
frame times of 25.31 / 32.90 / 36.79 ms. SurfaceFlinger recorded
12,647 intervals at 39.082 FPS, 51.75% late. The run averaged 224.55
draws and 204,469 triangles per frame. Peak sampled PSS was 212.5 MiB
and thermal status stayed at 0. The mean active main thread took
17.94 ms, already above a 16.67 ms budget. No reliable GPU timer
was available. Across these single full-race comparisons the two
changes together saved 0.306 ms against the indexed control, leaving
8.92 ms to recover for 60 FPS. This race took about 5.4 minutes.
See `clearcamp-repeat/full-forest_race/complete-frames.json`.
The uninstrumented release SHA-256 is
`72d7f654b2d587b1e79b97fbf7cae643e75724d794cc22d8db4eb55230ed8381`.

#### Forest Camp prop LOD audit on the A21s

The diagnostic build used the same packed assets as the house-free
release. It recorded 450 frames of the busy segment at 1600 × 720
with scale 1.00. Prop selection reduced 24,880 non-glass placements
to 5,511 instances per frame before transition pairs (77.85% culled).
The 5,516 submitted instances after transitions cost 113,137 colour
and 38,383 depth triangles. Other geometry brings the total to
about 278,000 on this segment. The full race average is lower.

| Prop | Mean instances/frame | Triangles per instance from near to far in colour | Share at last level | Triangles/frame across both passes |
|---|---:|---|---:|---:|
| Single pine | 4,088.2 | 3,391 → 961 → 470 → 16 → 4 | 93.96% | 59,706 |
| Boulder | 217.1 | 713 → 540 → 169 → 61 | 81.68% | 17,969 |
| Fallen tree | 84.4 | 449 → 269 → 184 | 84.21% | 16,838 |
| Pine cluster | 467.4 | 5,228 → 2,506 → 1,083 → 16 | 100.00% | 14,958 |
| Grass tuft | 83.1 | 180 → 139 | 99.88% | 11,557 |
| Rock | 389.7 | 131 → 51 → 26 | 88.74% | 11,354 |
| Fern | 79.5 | 136 → 124 | 98.59% | 9,877 |

Every fifth frame the probe projected all eight corners of each
selected mesh's bounds using its submitted transform and the active
camera. The larger of projected width and height measures the span
before clipping and wind. It does not measure visible pixels. The
90 sampled frames averaged 39,978 triangles for props spanning less
than 16 pixels. Of those, 39,945 (99.92%) already used the last mesh
in the signed APK, including props with a single mesh. Forcing earlier
switches among the packaged levels has little room to help this group.

At that size the probe still counted about 42 tufts, 30 fallen trees
and 14 ferns per sampled frame. In contrast, all sampled single pines
using the first three mesh levels spanned at least 128 pixels. The
four-triangle pine averaged 3,841 instances across the 450 frames,
compared with 5,421 before the culling and course edits. Each of those
trees also submits four depth triangles. Keep the foliage depth pass.

The probe covered instanced non-glass props. Terrain has its own
chunk levels. Track and roadside mesh chunks have visibility tests
without the same prop LOD chain. See `no-houses/lod/phone-audit.patch`,
`packed.csv`, `breakdown.csv`, `sizes.csv` and `footprint.csv`, plus
`maps/lodprobe-forest_race.log` in the native22 archive. The diagnostic
APK and its timing are excluded from release comparisons.

#### Additional Forest Camp distance mesh trials

Twelve offline candidates covered tufts, ferns and fallen trees.
`tools/meshlod/check_surface.py` tested the complete surfaces in both
directions. Nine missed their requested tolerance. The 103-triangle
fern missed parts of the original by at least 0.1955 model units for
a requested 0.04. The 106-triangle tuft and 158-triangle log passed
only after relaxing their respective test bounds to 0.08 and 0.25.
The three passes at the original bounds saved five triangles on a
tuft or increased the count over the current final mesh. None of
these trials changed the game's geometry or switching thresholds.
See `no-houses/lod/trials/{surface,adjacent,relaxed-surface}.log`.

A separate test merged only byte-identical vertices on the last grass
and fern levels. The tuft went from 349 to 329 vertices and the fern
from 367 to 341. The signed APK differed only in the forest archive.
Decoding its packed meshes confirmed all 789 indexed corners retained
the same position, normal, colour, UV where present, and AO byte.

| Short segment, run order | FPS | Mean ms | App p95 / p99 ms | Presented FPS | PSS MiB |
|---|---:|---:|---:|---:|---:|
| Merged A | 35.64 | 28.058 | 35.02 / 38.21 | 35.68 | 202.6 |
| Control A | 35.72 | 27.996 | 35.38 / 38.58 | 35.69 | 202.7 |
| Control B | 35.60 | 28.090 | 35.48 / 38.62 | 35.60 | 202.6 |
| Merged B | 35.91 | 27.847 | 34.21 / 37.31 | 35.88 | 202.3 |

Fifteen of sixteen native-resolution frame pairs were identical.
Frame 1234 differed only in the speedometer digits. Mean RGB error
was 0.0056 levels and mean luma SSIM 0.999907. The mean saving of
0.090 ms did not repeat in both orders. Restored the original LOD
files and kept the house-free release. See the `weld*` entries in
`maps-report.csv`, the paired captures and `no-houses/lod/trials/`.

#### Testing a 100k–120k triangle target on Forest Camp

The previous house-free A21s race already contained 170 consecutive
frames under 120,000 submitted triangles. That stretch averaged
103,912 triangles and 23.94 ms (41.77 FPS). Across the whole race,
670 frames between 100,000 and 120,000 averaged 24.34 ms (41.08 FPS).
These frames span different camera positions, road sections and vehicle
loads. They show why a triangle budget alone cannot predict 60 FPS.
They do not measure the effect of changing geometry in one fixed view.

The 450-frame busy segment in the house-free release logged about
52k world triangles, 151k scenery triangles and 66k in the vehicle
section per frame. The last figure includes about 57k inside the
vehicle loop. These are rounded counters with overlapping subgroups.
The full race uses the unrounded total from each frame.

Two independent tests kept native 1600 × 720, lighting, foliage depth,
gameplay, draw distance and mesh LOD thresholds fixed. Each used
trial / control / control / trial order, the same 900-frame route
and the same 450-frame busy segment. Average frame times weight each
frame equally. Each APK differed from the previous release only in
`libmain.so` outside signing metadata. All four runs for each test
used 296 draws per frame on the busy segment.

| Trial | Control FPS | Trial FPS | Control / trial ms | Saved ms | Control / trial tris | Peak trial PSS MiB |
|---|---|---|---:|---:|---:|---:|
| Terrain occlusion for additional props | 35.77 / 35.59 | 35.98 / 35.99 | 28.027 / 27.789 | 0.238 | 277,664 / 271,041 | 202.7 |
| Directional car body indices | 35.82 / 35.75 | 35.75 / 35.96 | 27.945 / 27.890 | 0.054 | 277,673 / 274,328 | 204.9 |

The first test extended the existing distant-tree check to other
non-glass props. The renderer tests the selected mesh's vertical
extent and a conservative horizontal radius padded for wind. It keeps
both meshes during transitions and skips this test when reusing
visibility or moving the camera away from the culling eye. It uses
the terrain already submitted and adds no GPU pass or per-frame
allocation. The mean of the two app p99 values changed from 37.47
to 37.48 ms. The gain is in mean time, with little effect on the tail.

The vehicle trial appended four index ranges to an opaque body mesh
at load time. Each omitted only faces pointing away from every eye
position in a bounded sector. The complete mesh remained available
for other views. Independent geometry tests checked 494,056 extreme
camera positions for the excluded faces. This trial lost one timing
pair. Reverted it despite saving 3,345 triangles per busy frame.

For each trial, 14 of 16 full-size daylight frame pairs were identical.
The other two differed only in the speedometer. Mean 8 × 8 luma SSIM
was 0.999755 for terrain occlusion and 0.999725 for car indices. The
matches used timed builds without the screenshot hooks.

The wider prop check also completed a 12,648-frame race. Submissions
fell from 204,469 to 200,040 triangles per frame. Mean frame time
fell from 25.588 to 25.430 ms (39.081 to 39.324 FPS). App median /
p95 / p99 were 25.20 / 32.45 / 36.59 ms. SurfaceFlinger reported
39.325 FPS over 12,647 intervals, 51.12% late. Peak sampled PSS
was 214.4 MiB with thermal status 0. The active main thread alone
averaged 17.91 ms. GPU timer queries remained unavailable. In the
longest uninterrupted stretch below 120k, 187 frames averaged 98,677
triangles, 23.36 ms and 42.81 FPS. The full race lasted 321.64 s,
shorter than a 15-minute thermal test.

#### Keeping more than one blocking slope per direction

The next test preserved the widest terrain interval and tracked an
additional interval reaching higher up the hillside. Only overlapping
intervals can be combined. The combined interval uses the farther of
the two depths so every ray through a rejected prop must cross terrain
before reaching the prop. Gaps, partial intersections and objects in
front stay visible. Independent checks of two separate patches covered
1,716,840 sampled rays through 95,380 rejected bounds.

Compared directly with the wider prop check, the two-slope test
reduced the busy segment from 271,031 to 264,992 triangles and from
296 to 295 draws per frame. The paired results were 36.24 vs 36.17
and 36.19 vs 36.09 FPS, saving 0.065 ms on average. Mean short-run
app p99 worsened from 36.67 to 38.32 ms. Peak trial PSS was 203.3 MiB.
In the comparison with the original house-free release, 14 of 16
native daylight frames were identical. All differences in the other
two were in the speedometer. Mean RGB error was 0.0151 levels and
mean luma SSIM 0.999785. These checks do not cover every weather
condition or camera.

| A21s full race at scale 1.00 | Tris/frame | FPS | Mean ms | Median / p95 / p99 ms | Presented FPS | Late intervals | Peak PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| House-free control | 204,469 | 39.081 | 25.588 | 25.31 / 32.90 / 36.79 | 39.082 | 51.75% | 212.50 |
| Additional props | 200,040 | 39.324 | 25.430 | 25.20 / 32.45 / 36.59 | 39.325 | 51.12% | 214.40 |
| Additional props and second slope | 198,682 | 39.334 | 25.424 | 25.13 / 32.61 / 36.71 | 39.335 | 50.76% | 214.11 |

Keep both terrain changes. The second check consistently removed
submissions, but its additional 0.006 ms in the full race is too
small to establish a separate speed gain. All three races finished
12,648 frames and recorded 12,647 presentation intervals at thermal
status 0. The combined change reduced mean frame time by 0.164 ms
and triangles by 2.83% versus the control. The 60 FPS gap is still
8.76 ms. Active main CPU time averaged 18.07 ms. Even the 780 frames
with 100,000 to 119,999 submissions averaged 24.03 ms (41.61 FPS).
The 100k–120k race average and sustained 60 FPS remain unmet.

The signed release SHA-256 is
`cc4e478a370d802366ac0935e421c333c692a7cc8129e262fde8e685578a9295`.
The rebuilt APK matched the short-test APK exactly. The full races
used separate timing builds. See `~/ssd/ironflare/a21s-native23/`
for the three experimental patches, `maps-report.csv`, `counts.txt`,
`low-repeat`, `skyline-repeat`, frame pairs, geometry checks, release
and signatures. The house-free baseline is in the native22 archive.

#### Isolating Forest Camp lighting after terrain culling

The A21s ran a single release-optimized diagnostic APK in the order
full, all three bypasses, foliage, vehicles, other props, all three
bypasses, full. Each replay used native 1600 × 720 at scale 1.00,
the same race and the same packed assets. The table measures the
450 busy frames after the 900-frame route. It is separate from the
12,648-frame full race above. The two repeated rows use mean frame
times. The savings overlap.

| Shading replaced by textured base colour | Route FPS | Busy FPS | Busy ms | Saved ms | Presented FPS |
|---|---:|---:|---:|---:|---:|
| None | 35.72 / 35.73 | 36.06 / 36.29 | 27.644 | — | 36.07 / 36.32 |
| Foliage programs | 38.65 | 39.41 | 25.374 | 2.269 | 39.46 |
| Vehicle programs | 38.28 | 38.59 | 25.913 | 1.730 | 38.61 |
| Other specialized prop programs | 38.16 | 38.50 | 25.974 | 1.670 | 38.52 |
| All three | 44.27 / 44.37 | 44.16 / 44.63 | 22.526 | 5.118 | 44.19 / 44.63 |

The probe kept texture colour, cutout tests, transitions, foliage depth,
baked ground, road and draw order. It bypassed the remaining material,
lighting, shadow reception and fog calculations in the selected programs.
The compiler could also eliminate unused vertex work, varyings and
uniforms. These are whole-frame differences, not GPU timer readings
for individual lighting operations. The driver supplied no GPU timer.
All seven runs averaged 295 draws and 264,976–265,007 triangles in
the busy segment. Peak sampled PSS was 209.0 MiB and thermal status
stayed at zero. The combined diagnostic still exceeded 16.667 ms by
5.859 ms. No bypass is enabled in gameplay.

The first probe read a switch updated by frameStats after program
creation. Discarded those runs. The second read the property at link
time and checked all three families and their requested mask in each
startup log. Its SHA-256 was
`4887d6a4ff2480038cf2b8d8b87d67bc968d8de246e136dd0466f9765276131c`.
The source, traces, shader reports and checks are in
`~/ssd/ironflare/a21s-native24/`. Reproduce the compiler comparison
on the normal APK with these two commands.

```sh
python3 tools/mali_scene.py zig-out/ironflare.apk --mode hazy --link
python3 tools/mali_scene.py zig-out/ironflare.apk --mode hazy --link --race-albedo
```

The offline comparison matched all 34 distinct diagnostic fragment
sources after whitespace normalization across 46 program names for
each of clear, hazy and weather. The hazy hard-shadow foliage colour
pass went from 6.47 to 0.21 arithmetic cycles, 1.50 to 0.50 varying
cycles and 1.50 to 0.50 texture cycles. Open object-space car paint
went from 8.53 to 0.29 arithmetic cycles and 53 to 20 work registers.
These Mali-G52 longest paths say nothing about how many fragments
actually run each branch.

#### Forest Camp full-lighting trials

Each row used a separate release build in trial, control, control,
trial order. The control was the two-slope APK ending in `9295`. Each
trial kept all assets, shading inputs, shadow filters, depth passes,
draw distance and race opponents. Draw counts remained at 305 on
the route and 295 on the busy segment. GPU timer queries returned no
valid time. The app timings include presentation waits.

| Change | Busy control FPS | Busy trial FPS | Control → trial ms | Busy ms saved | Route ms saved |
|---|---:|---:|---:|---:|---:|
| Share sun projection | 36.38 / 36.39 | 36.62 / 36.44 | 27.484 → 27.375 | 0.109 | −0.012 |
| Skip proven inactive foliage layers | 36.44 / 36.21 | 36.43 / 36.35 | 27.529 → 27.480 | 0.049 | 0.098 |
| Set fallback lighting on first use | 36.14 / 35.94 | 36.26 / 36.16 | 27.747 → 27.617 | 0.130 | −0.036 |
| Shared projection and first use | 36.04 / 36.14 | 36.20 / 36.30 | 27.709 → 27.586 | 0.122 | 0.367 |

The Forest Camp diffuse foliage shader in `src/client/gfx.zig`
uses the same high-precision view displacement projected on the sun
for backlighting and atmospheric scattering. The shader keeps separate
distance guards and the original nonlinear response, rim fade, shadow
sampling and material detail. The race always supplies height fog
parameters via the palette or `depthLook`. The hazy hard-shadow colour
pass went from 6.47 to 6.08 arithmetic cycles and 32 to 29 work
registers. Varying and texture estimates stayed at 1.50 each. The soft
variant went from 7.33 to 7.03 arithmetic cycles. All three weather
families linked and compiled with the same shader count.

The separate layer trial used `markUnlayered` in `propart.zig` and
specialized the depth-equal foliage shader for materials with unit
vertex alpha. The hard-shadow longest path fell to 5.80 arithmetic
and 1.00 texture cycles. One timing pair lost by 0.01 FPS and the
existing dynamic branch can already skip the texture. Rejected this
extra variant before visual testing.

The first-use trial moved the two generic cutout lighting uploads
from `Renderer.begin` to the first fallback draw in `instShader`.
It reused the existing per-view caches and left normal material
updates intact. Specialized draws already set their own lighting.
Combined, both changes saved 0.118 ms on average in the busy
SurfaceFlinger samples. The app p99 was mixed at 36.91 / 38.18 ms
versus 38.18 / 37.51 ms for the two controls.

The daylight visual runs captured 16 matched native frames per
candidate, separately from timing. The shared projection averaged
0.01017 levels of RGB error and 0.999876 luma SSIM. Combined error
was 0.00483 and SSIM 0.999946. Outside the speed and nitro rectangles
the two candidates were identical to each other. Both differed from
the original in 34,745 pixels across all frames, by at most two levels
out of 255 per channel. Larger differences were in the speedometer.
These comparisons cover daylight on this course only.

| 12,648-frame complete race | FPS | Mean ms | App median / p95 / p99 ms | Presented FPS | Late intervals | Main CPU ms | Peak PSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Two-slope control | 39.334 | 25.424 | 25.13 / 32.61 / 36.71 | 39.335 | 50.76% | 18.07 | 214.11 |
| Shared sun projection | 39.608 | 25.248 | 24.97 / 32.29 / 36.51 | 39.609 | 50.00% | 17.91 | 213.53 |
| Shared projection and first use | 39.571 | 25.271 | 24.99 / 32.31 / 36.35 | 39.571 | 49.90% | 17.90 | 212.42 |

Keep the shared projection alone. The extra first-use change did
not demonstrate an incremental full-race improvement. Each complete
race had 12,647 captured presentation intervals and thermal status 0.
The 0.176 ms difference from the prior full race is small and based
on one complete race per build. The selected run lasted 319.33 s.
It missed the 60 FPS target by 8.581 ms per frame on average. It
does not establish sustained performance for 15 minutes.

On the selected build the render thread spent over 16.667 ms of
active CPU time in 8,065 of 12,648 frames (63.77%). This uses the
thread CPU clock from the start of the loop through submission.
Simulation averaged 1.01 ms. The 885 frames below 120k triangles
averaged 139 draws, 15.25 ms active main CPU and 41.90 FPS. The
1,990 frames at or above 250k averaged 288 draws, 20.92 ms active
main CPU and 33.55 FPS. These groups also differ in visibility,
materials and screen coverage. They cannot establish a triangle
limit. The remaining 4,583 frames with active main CPU within
budget averaged 42.70 FPS. CPU and GPU work overlap.

See `~/ssd/ironflare/a21s-native24/` for `pairs.txt`, `budget.txt`,
`maps-report.csv`, `axial-repeat`, `combined-repeat`, the paired frames,
difference images and reproducible shader checks. The release APK
used for the paired trials has SHA-256
`de387351d4b444c2da7ace7f5a82b2c6eddf53b357994d08c0c746501c86cb42`.
Full races and screenshots used separate instrumented builds.

#### Forest Camp stage ladder with Mali counters, 19 December 2026

All runs used the SM-A217F at 1600 × 720, scale 1.00, thermal status 0,
on the fixed Forest Camp replay. Counter builds wrap the same release
library with Arm libGPUCounters (commit `438edc2d`) and sample every
250 ms. Values are medians of samples wholly inside busy frames
1140–1589, divided by frames, in millions. GPU cycles are active
cycles. The stage APK ends in `9947458d`. The diagnostic prop probe
(`pdiag`, never shipped) gates prop selection, depth prepass, opaque
colour, cutout colour and late footings, and masks prop groups and
LOD levels through startup properties that the log confirms.

| Stage | Mask | Busy FPS | GPU | Fragment | Non-fragment | Tiler | Read MB | Write MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Target | 1 | 59.94 | 1.79 | 1.75 | 0.03 | 0.02 | 0.4 | 0.1 |
| Sky | 3 | 59.93 | 9.17 | 9.16 | 0.04 | 0.03 | 1.5 | 3.4 |
| Terrain | 7 | 59.92 | 10.72 | 10.63 | 0.57 | 0.60 | 7.9 | 8.3 |
| Road | 15 | 59.93 | 9.56 | 9.40 | 0.60 | 0.65 | 7.4 | 8.2 |
| Roadside | 31 | 59.90 | 10.38 | 10.15 | 0.98 | 1.06 | 10.1 | 9.1 |
| World | 63 | 59.89 | 10.20 | 9.87 | 0.98 | 1.03 | 9.9 | 9.2 |
| Cars | 127 | 59.89 | 12.25 | 11.29 | 2.25 | 2.35 | 16.1 | 12.4 |
| Riders | 255 | 59.97 | 12.68 | 11.52 | 2.56 | 2.68 | 16.9 | 12.8 |
| Shadows | 511 | 59.94 | 13.44 | 12.64 | 2.69 | 2.76 | 17.5 | 12.8 |
| Props | 1023 | 36.79 | 25.89 | 22.43 | 9.30 | 9.40 | 54.0 | 30.5 |

Stages 2–9 held refresh with no late intervals. Stage 10 is the first
real miss and repeated at 36.8–37.1 FPS with 56% late intervals,
282 draws and 260k triangles. Stage 7 and 8 route averages dipped to
59.5–59.8 at the route start only.

Every GPU-bound run in this session delivered between 0.91 and
1.00 billion active GPU cycles per second (busy FPS times cycles per
frame), for example 25.89 M × 36.79, 19.90 M × 50.05 and 17.34 M ×
56.50. None exceeded that, although the kernel table lists 1105 and
1196 MHz. The G52 therefore runs at about 1.0 GHz under this load, and
60 FPS allows at most about 16.7 M active cycles per frame.

The probe split stage 10 as follows. Masks are probe phase, groups and
levels; trees are group bit 1, levels 8 and 9 are impostors and
camera-facing cards.

| Probe | Busy FPS | GPU | Non-fragment | Rasterized quads | Shaded quads |
|---|---:|---:|---:|---:|---:|
| Stage 9 | 59.95 | 13.37 | 2.66 | 0.80 | 0.70 |
| Selection and upload only | 59.80 | 14.54 | 2.6 | 0.8 | 0.7 |
| Plus cutout depth prepass | 56.50 | 17.34 | 3.60 | 2.06 | 1.25 |
| Plus opaque colour | 43.37 | 21.81 | 7.58 | 2.1 | 1.3 |
| All prop passes | 36.92 | 25.93 | 9.35 | 2.94 | 1.31 |
| Trees only | 46.08 | 21.56 | 5.27 | 2.94 | — |
| Everything except trees | 49.70 | 19.00 | 6.65 | 0.83 | — |
| Levels 8–9 only | 50.02 | 19.90 | — | — | — |
| Levels 0–7 only | 45.23 | 20.98 | — | — | — |

Non-tree props (boulders, rocks, logs, ferns, tufts) are vertex-bound.
They add about 4 M non-fragment cycles while adding almost no
rasterized quads, and 42% of all primitives were culled as smaller
than a sample. Their meshes carry 2.3–3.0 vertices per triangle
because UVs and colours differ at each corner, so no vertices can be
shared. The Mali Offline Compiler reports 28 load/store cycles per
vertex for the scenery varying shader, about 2 per output, against
5 arithmetic cycles. Trees are raster-bound: they add 2.1 M rasterized
quads, about 3.7 foliage layers per covered pixel across the depth
prepass and the depth-equal colour pass.

| Diagnostic or candidate | Order | Busy FPS | GPU | Result |
|---|---|---:|---:|---|
| No trees, control | — | 49.95 | 19.09 | Reference for the next three |
| No trees, non-tree props one LOD coarser | — | 51.19 | 18.52 | Saves 0.6 M; most are on their last mesh already |
| No trees, non-tree props with the depth-only shader | — | 56.36 | 16.47 | Shader work, not triangle count, dominates |
| Both | — | 56.81 | 16.12 | |
| Cached sky cube (`debug.df.skycube 1`) | C T T C | 36.34 / 36.34 → 37.49 / 37.10 | — | About 0.7 ms; not yet visually checked on this course |
| Mediump normal, tint and height outputs | C T T C | 36.62 / 36.32 → 36.49 / 36.49 | 26.72 → 26.91 | No change in cycles or bus writes; rejected |

The driver already stores those outputs at the fragment shader's
precision, so declaring them mediump in `lit_inst_vs` changes nothing.

With the depth prepass alone (no prop colour at all and no opaque
props), the frame needs 17.34 M cycles and runs at 56.5 FPS. That is
already above the 16.7 M budget before any foliage or rock is shaded.
The colour passes add another 8.6 M. Shader-only savings cannot close
the remaining 10 M cycles: the earlier lighting bypass of foliage,
vehicles and specialized props together reached only 44 FPS. With the
current geometry, coverage and 4× MSAA, Forest Camp Racing cannot reach
60 FPS on this GPU by optimizing the existing passes alone.

Evidence is in `~/ssd/ironflare/a21s-native26/`: `cs1219204254-counters.txt`,
`cm-counters.txt`, `cg1219203636-counters.txt`, `mv1219210708-counters.txt`,
the run logs, `pdiag.py`, `pdiag2.py`, `pmu.py` and the exported shaders.
The release control is `de387351…` and the counter wrapper is
`profile/run.cpp`.

#### Forest Camp far-prop thinning trial, 20 December 2026

Candidate `thin` (propart drops a hashed share of placements farther than `debug.df.thinr` metres from the road, keeping `debug.df.thin`; render only, Forest Camp Racing only, not in the source tree). Busy-segment match FPS, one session, thermal 0. The LOD knob sweep before it (lodtol 2 +0.7 FPS, racelod 1, ftol 16, lodpx 150 and the combination neutral or worse) is in the same evidence folder.

| Run | Match FPS | Triangles |
|---|---|---|
| off | 36.64 | 265k |
| keep 50% beyond 60 m | 38.27 | 247k |
| keep 30% beyond 60 m | 38.87 | 240k |
| keep 15% beyond 60 m | 39.55 | 235k |
| keep 50% beyond 30 m | 39.08 | 238k |
| keep 15% beyond 30 m | 41.80 | 220k |

Even removing 85% of everything beyond 30 m from the road leaves 220k triangles and 41.8 FPS. The prop cost sits in the first 30 m of the road, not in the far forest. Not adopted.

#### Forest Camp per-prop triangle log, 20 December 2026

Candidate `kinds` logs per-kind drawn instances and triangles per LOD level every 300 frames (colour pass only). Average over five race windows, triangles per frame: pine_hp 24.4k (about 3,000 to 4,400 distant cards and 200 impostors, a few full trees), fallen 15.9k (about 90 at L2), boulder 13.6k (about 220 at L3), tuft 11.4k (about 100 at L1, 139 tris each), fern 10.4k (about 90 at L1), rock 9.9k (about 440 at L2), fence 6.7k, pines 4.9k, the rest under 3k each. Props total about 103k of the 265k frame triangles. Earlier probes put the props at 12.5 M GPU cycles of the 25.9 M frame: depth prepass of cutouts about 3.9 M, opaque colour about 4.5 M, cutout colour about 4.1 M. The instanced vertex shader costs about 28 load/store cycles per vertex for its outputs, and these meshes run 2.3 to 3 vertices per triangle, so about 250k vertices of props and prepass cost roughly 7 M cycles before pixel shading.

#### Packed prop varyings, 20 December 2026

Candidate `pack` (GLES only): the instanced lit vertex shader writes four packed outputs (world position plus coverage, normal plus height, static shadow plus dynamic x, uv plus dynamic yz) and a window-light float instead of eight. The fragment side unpacks them into globals at the start of main. malioc on Mali-G52: varying shader load/store 27 to 21 cycles on the shortest path, 30 to 23 on the longest. Phone, Forest Camp busy segment: pack 36.94, control 36.42 and 36.55 (the second pack run was cut by a timeout). No shader errors. Gain about 0.4 FPS, inside noise. Varying stores are not what limits the props. Not adopted.

#### Forest Camp: CPU and GPU are both over budget, 20 December 2026

Diagnostic build `pdiag`, trees only (`propgroups 1`): all levels 43.7 FPS, without levels 0 to 2 45.5, levels 8 and 9 only 45.9, level 8 only 47.1, level 9 only 47.9, levels 8 and 9 prepass only 49.4. With the prop system running and nothing drawn (`propgroups 0`, or `propphase 1`): 48.5 FPS, against 59.9 for the stage ladder without props. The prop system itself costs frame time before it draws anything.

`cpu_ms` in the bench JSON includes the vsync and buffer wait (15.2 ms with only the render target), so it does not show CPU load. `/proc/<pid>/task/<tid>/schedstat` over 5 s of the race: the main thread is on CPU 98% of the time, the four job threads 2% each, the Mali driver threads 16% and 11%, AudioTrack 11%. simpleperf with a `-Dkeep-symbols` build (cycles, main thread): 53% in libGLES_mali (uniform and sampler setup, buffer sync, vertex prepare, draw), 33% game code, 11% kernel and libc. Game code: propart drawWhere (prepareBatches inlined) 12.6%, pickInstances 8.1%, memcpy 7.0%, render.drawChunks 5.6%, rlVertex3f 4.8%, Ridge.hidden 3.0%, driving.insideProp 2.9%, Vorbis decoding about 6% (music decode on the main thread). Draws per stage: terrain 91, world 119, after cars, riders and shadows 241, after props 282, full 295.

Forest Camp at 60 FPS therefore needs the main thread cut from about 26 ms to under 16 ms (driver work per draw first, then the prop picking and uploads) and the GPU cut from about 26 M to under 16.7 M cycles. The far tree cards and impostors are the largest GPU item.

#### Forest Camp at reduced render scale, 20 December 2026

Control APK with a fixed `debug.df.scale` (runner copy that accepts a non-native scale), busy-segment match FPS: 1.00 about 36.5, 0.85 39.45, 0.70 42.85, 0.50 34.54 (draws 290, triangles 237k). The December 16 published stable ran at 0.70 (1120 × 504) on a lighter course. Lower resolution does not bring the current Forest Camp near 60: the main thread (about 23 ms) is the limit once the pixel load drops. Adaptive resolution alone cannot reach 60 here.

#### Forest Camp CPU and driver trials, 20 December 2026

Busy-segment match FPS on the SM-A217F, thermal 0, trial and control alternated in one session. None of these candidates is in the source tree; they live in `~/ssd/ironflare/a21s-native25/<tag>/`.

| Candidate | Scale | Trial | Control | Result |
|---|---|---:|---:|---|
| raylib batch ring 32 × 1024 instead of 8 × 2048 (`ring`) | 1.00 | 36.87, 36.99 | 36.22, 36.34 | +0.6, small |
| GL state cache: program, uniform values, texture, VAO (`glc`) | 1.00 | 36.50 | 36.56, 36.56 | No change |
| Same plus lazy texture and VAO unbinds flushed before each draw | 1.00 | 36.56 | 36.65, 36.54 | No change |
| Parallel prop staging and nearest-depth ordering (`par`, first version) | 1.00 | 36.59 | 36.71, 36.57 | No change |
| Race HUD off (`skip 128`) | 1.00 | 35.64 | 36.55 | No change |
| All cars on the merged distant model (`carlod 3`) | 1.00 | 36.88 | 36.55 | No change |
| Batch buffers orphaned on upload plus parallel, cell-balanced prop picking and staging (`combo`) | 0.70 | 48.43, 48.20 | 41.14, 41.87 | +6.8 |
| `combo` with the HUD off | 0.70 | 49.89 | 48.60 | +1 |
| `combo` with props off | 0.70 | 59.79 | 48.60 | Props are the remaining 3.7 ms |
| `combo` with all cars on the distant model, or the distant model below 40 or 80 px | 0.70 | 48.47, 48.48, 47.88 | 49.00 | No change |

The first GL cache build reported 57 FPS with black frames. Its forwarding helper cached one function pointer per signature in a function-local `struct { var ptr }`. Zig deduplicates such types by their captured values, so every GL function with the same signature shared one pointer and `glLinkProgram` called `glUseProgram`. Capturing the name inside the struct fixed it. `src/client/wingl.zig` (Windows) uses the same pattern, so `glGenFramebuffers` and `glGenRenderbuffers`, `glDeleteFramebuffers` and `glDeleteRenderbuffers`, and `glBindFramebuffer` and `glBindRenderbuffer` share pointers there. Fixing the Windows loader is separate work.

At native resolution the frame is GPU-bound at about 26 M active cycles, so no CPU change moves it. At scale 0.70 it is CPU-bound: the in-game log shows `cpu` 17–20 ms and `swap` under 3 ms. Control at 0.70 with props off reaches only 49, against 57.2 at native, which shows the CPU floor. A main-thread call-graph profile at native (`simpleperf --call-graph dwarf`, symbol build) gave:
- non-instanced `glDrawElements`: 29.5%, half of it car draws
- `drawCarLayer`: 22.7%
- `rlDrawRenderBatch`: 18%, with `glBufferSubData` copy-on-write of the in-flight batch VBO at 9%
- race HUD: 13.5%
- prop drawing: 13.3%
- terrain chunks: 9.1%

Orphaning the batch buffers removed the copy-on-write. Cars issue about 180 draws per frame for 11 cars, about 16 each even at the far LOD, and take 5–7 ms. Forcing fewer car draws did not change the frame rate at 0.70 in this session.

malioc (Mali-G52, `tools/mali_scene.py` on the `combo` APK): Forest Camp's leaf shaders cost 5.3 to 7.3 cycles on the longest path at 100% occupancy (`leaf-diffuse-*`). Prop shaders cost 9 to 17 cycles. So the tree cost comes from how many leaf fragments are drawn, not from shader maths. Candidate `thin` adds `debug.df.treekeep` (the share of trees kept farther than `debug.df.treenear` metres, default 30, from the road; deterministic per position) to measure how much tree count is worth.

malioc full-screen model (`--a21s-mhz 1000`, 1600 × 720, one fragment per pixel, longest path):

| Shader | ms |
|---|---:|
| `leaf-diffuse` (race trees) | 6.1–8.4 |
| `foliage-*` | 11.2–18.6 |
| `prop-static-*` | 10.4–15.7 |
| `prop-normal-*` | 18–20.4 |
| generic `instance-*` fallback | 36.5–45.3 |
| `solid-forest-race-roadside` | 8.5–10.5 |
| `road-baked-forest-race` | 2.9 |

Any prop that `leafShader` or `propShader` rejects (sway 0 on a cutout, alpha set, roughness other than 0.9, metallic other than 0) lands on the generic shader at 3–7 times the cost. The `thin` candidate also logs `shtally` (triangles per frame on leaf, lean and fallback programs) and `shfall` (fallback reasons) to show this on the phone.

#### Forest Camp thinning and car draw trials, 20 December 2026

Phone runs, busy-segment match FPS, thermal 0. Candidates live in `~/ssd/ironflare/a21s-native25/<tag>/`.

| Candidate (all include `combo`) | Scale | FPS |
|---|---|---:|
| `thin`, all trees | 1.00 | 36.90 |
| `thin`, half of the trees farther than 30 m from the road | 1.00 | 39.46 |
| `thin`, a quarter | 1.00 | 41.69 |
| `thin`, a quarter | 0.70 | 52.05 |
| `thin`, none beyond 30 m | 0.70 | 53.79 |
| `thin`, none beyond 15 m (looks bare) | 0.70 | 56.48–57.51 |
| `thin2`, ground cover (tufts, ferns, bushes) also cut | 0.70 | +0.4 to +1 |
| `thin`, prop LOD knobs `lodpx` 250, `lodtol` 3, `ftol` 20, `minpx` 48 | 0.70 | 52.16–52.67, no change |
| `grove`, trees kept in 70 m value-noise groves, 35% beyond 20 m | 0.70 | 51.82–52.35 |
| `grove` with HUD off | 0.70 | about +1.5 |
| `grove` with `fx` 2 or 3 (car and dynamic shadow passes off) | 0.70 | +0.7, noise |
| `wi2`, far-car wheels batched into one instanced prop draw per wheel model | 0.70 | 52.38–52.45 against 51.75 |

The `shtally` counters show no prop draws on the generic instanced shader (fallback 0), so the expensive `instance-*` program is not in use. Per-kind counters at 0.70: about 1030 pine instances a frame (mostly cards), tufts and ferns 18.6k triangles at their last LOD, rocks, boulders, logs and the fence 6–7k each.

NFS Hot Pursuit reference (49 frames across the whole video): dense pine forest appears only in the opening lake stretch, in groves set back from a wide shoulder. The rest is open terrain, rock, snow, freeway and night roads. `grove` matches that look; clearing all trees beyond 15 m looked bare.

At 0.70 with groves the frame is CPU-bound: `cpu` about 17.5 ms, cars 5.6 ms. Mobile cars have no merged distant model (`distant` is null on every kind), so `carlod 3` changed nothing. Bodies are 2–7 meshes (one kind has 25), and wheels are 4 copies of 1–5 meshes each. The call graph puts 75% of car time in `glDrawElements`, mostly in the Mali driver rebuilding uniforms and samplers for every draw. Batching far wheels removed 29 draws for 0.4 ms but drew wheels with the wrong matrix layout (black shards beside the player). Rejected.

#### Merged far cars and Frontier Town Racing at 0.70, 20 December 2026

Phone runs, busy-segment match FPS, thermal 0, scale 0.70. All candidates include `combo` (ring buffer orphaning and parallel prop staging).

| Candidate | Map | FPS | Car draws | Car ms |
|---|---|---:|---:|---:|
| `combo` | Frontier Town Racing | 53–60 per 2 s sample, about 57 | | 5.1–5.7 |
| `ck` (`combo` with car counters) | Forest Camp | 48.45 | 112–128 | 3.40 |
| `fd` (merged far cars) | Forest Camp | 49.95 | 68–72 | 2.35 |
| `ck`, `carkind 3` (one car program for every race car) | Forest Camp | 48.79 | | |
| `fd`, `carkind 3` | Forest Camp | 49.82 | | |
| `ck` | Frontier Town Racing | 58.13 | 111 | 3.9 |
| `fe` (`fd` plus size threshold), threshold 0 | Frontier Town Racing | 58.08 | | |
| `fe`, `carwhole 60` | Frontier Town Racing | 58.89 | | |
| `fe`, `carwhole 95` | Frontier Town Racing | 58.85 | | |
| `fe`, `carwhole 95` | Forest Camp | 49.49 | | |

`fd` builds a merged distant model per car at load on mobile: the `body.lod2` meshes plus two front and two rear `wheel.far` copies placed at rest, joined per material index. Wheel materials already point at the body's textures by index, so the result is lossless apart from wheel spin, steering and suspension. The car is drawn with one draw per material once its body reaches LOD 2. Draws drop from 12 to 5 (trevita), 24 to 7 (vayanne), 14 to 7 (chiron), and 38 to 26 (w1). `fe` also uses the merged model for rivals between LOD 1 and the `carwhole` pixel size.

Forcing every race car onto one car program (`carkind 3`) changed nothing, so program switches are not the cost; the per-draw cost is.

Frontier Town Racing at 0.70 is within 1–2 FPS of 60 and CPU-bound: `cpu` 15.4–16.1 ms with `scene` about 10 ms, so about 5 ms of each frame is spent outside the 3D scene.

#### HUD, shadow pass and native check, 20 December 2026

| Candidate | Map | Scale | FPS |
|---|---|---|---:|
| `tm` (`fe` plus frame split timers), `carwhole 95` | Frontier Town Racing | 0.70 | 58.53–58.54 |
| `hc` (`tm` plus cached touch-pack crate icon) | Frontier Town Racing | 0.70 | 58.67–59.10 |
| `sd` (`hc` plus fast depth path for shadow-phase models), `depthfast 0` | Frontier Town Racing | 0.70 | 59.07–59.29 |
| `sd` | Frontier Town Racing | 0.70 | 59.17–59.33 |
| `sd` | Forest Camp | 0.70 | 50.15 |
| `sd`, prop prepass off | Forest Camp | 0.70 | 43.24 |
| `sd`, groves (`treekeep 0.35`, `treenear 20`) | Forest Camp | 0.70 | 54.18 |
| `sd`, groves, prepass off | Forest Camp | 0.70 | 49.15 |
| `sd` | Frontier Town Racing | 1.00 | 56.40 |
| `sd` | Forest Camp | 1.00 | 36.91 |
| `sd`, groves | Forest Camp | 1.00 | 41.97 |

Frame split on Frontier Town Racing at 0.70 (`tsplit`, ms): sim 0.6, sim-to-scene 1.5–2.1 (car shadow pass, audio, camera), scene 9.5–10.7, BeginDrawing plus scene blit 1.2–2.4, HUD 1.25 (0.58 with `hc`), touch 0.1. Scene plus blit stays about 12 ms, so the blit segment is mostly waiting for the window buffer. The touch-pack crate icon was painted with five scissored rounded rectangles every frame, ten batch flushes; `hc` paints it once into a render texture and draws one quad, with identical pixels at rest.

The call graph on Frontier Town Racing at 0.70 put 27% of the main thread in car draws, 9% in `hud.raceHud`, 5% in drivers, and 8% in `drawModelLit`, almost all of it the car shadow pass going through `DrawMesh` per mesh. The remaining slow frames (about 1.2%) are in the first ten seconds, when all ten cars are close together (car draws 75–110, drivers up to 36).

The prop depth prepass stays on: turning it off costs 7 FPS at 0.70 on Forest Camp. At native, Forest Camp stays GPU-bound (swap 4–6 ms).

#### Forest Camp scenery density at native, 20–21 December 2026

Candidates `ns` and `ns2` (`sd` plus density switches in the shared map builder, `src/shared/maps/circuits.zig` `plant` and `woodland.zig` `populate`). Each switch raises the clump-cover threshold of a stand after the stand has drawn all its random numbers, so the result keeps the densest clumps of today's placements and opens clearings between them. All four Forest Camp stands and the woodland are render-only `scenery`, so collision does not change. Stands: 0 roadside clutter (tufts, ferns, rocks, logs, boulders, margin 2.3 m), 1 rocks and pines (5.5–29 m), 2 pines (13–72 m), 3 far pines (beyond 43 m). Busy-segment match FPS at scale 1.00, thermal 0.

| Stand 0 | Stand 1 | Stand 2 | Stand 3 | Woods | Sky cube | FPS | Triangles |
|---:|---:|---:|---:|---:|---|---:|---:|
| 0 | 0 | 0 | 0 | 0 | | 37.44 | 272k |
| 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | | 39.44 | 256k |
| 0.35 | 0.35 | 0.35 | 0.35 | 0.35 | | 41.45 | 237k |
| 0.5 | 0.5 | 0.5 | 0.5 | 0.5 | | 47.29 | 206k |
| 0.65 | 0.65 | 0.65 | 0.65 | 0.65 | | 51.71 | 183k |
| 0.5 | 0.5 | 0.85 | 0.85 | 0.85 | | 49.62 | 197k |
| 0.85 | 0.85 | 0.5 | 0.5 | 0.5 | | 54.73 | 163k |
| 0.85 | 0.85 | 0.85 | 0.85 | 0.85 | | 56.88 | 154k |
| 1 | 0.4 | 0.4 | 0.5 | 0.5 | | 50.37 | 180k |
| 0.85 | 0.45 | 0.45 | 0.6 | 0.6 | | 51.62 | 176k |
| 0.9 | 0.6 | 0.5 | 0.7 | 0.8 | | 54.17 | 167k |
| 0.85 | 0.6 | 0.85 | 0.85 | 0.85 | | 55.12–55.55 | 162k |
| 0.85 | 0.6 | 0.85 | 0.85 | 0.85 | on | 57.14 | 162k |
| 0.85 | 0.7 | 0.85 | 0.85 | 0.85 | on | 57.57 | 159k |

The near stands cost the most: cutting stands 0 and 1 hard gives 54.7, cutting only the far ones 49.6. All stands at 0.85 leaves the shoulders bare. Keeping stand 1 at 0.6–0.7 keeps pines and rocks beside the road and reads as an open alpine highway, close to the NFS reference. The cached sky cube (`skycube 1`) adds 1.6 FPS and looks the same in side-by-side frames. A 36 s phone recording of the last row is in `~/ssd/ironflare/a21s-native26/video/` (50.5 FPS while recording, because of the encoder).

#### Forest Camp roadside camp removed and trees put back, 21 December 2026

Candidate `ns3` is `ns2` without the woodshed, rack and lean-to features near 21% of the lap (`circuits.zig` forest venue). Removing them changes the map layout, so the shipped visibility table and ground bake no longer match. The first `ns3` build ran at 39.4 instead of 57.9 with the same settings, because the phone logged "baked ground file is stale" and fell back to a slower ground path (swap 10.4 ms instead of 4.6). Regenerating `forest_race.bin` (PVS) and the `forest_race_lit` and `forest_race_road_lit` bakes for the candidate fixed it. Run the generator binary from `zig-out/bin`: from any other folder it loads no models, and the bake and PVS come out wrong without an error. A control bake of the unchanged map from `zig-out/bin` matched the repo files byte for byte.

| Stand 0 | Stand 1 | Stand 2 | Stand 3 | Woods | racedetail | FPS |
|---:|---:|---:|---:|---:|---:|---:|
| 0.85 | 0.7 | 0.85 | 0.85 | 0.85 | 36 | 57.85 |
| 0.9 | 0.5 | 0.5 | 0.6 | 0.6 | 36 | 55.06 |
| 0.9 | 0.5 | 0.5 | 0.6 | 0.6 | 8 | 56.03 |
| 0.9 | 0.6 | 0.6 | 0.7 | 0.7 | 8 | 57.29 |

All with `carwhole 95` and `skycube 1`, native scale. `racedetail 8` moves pines to the far impostor card sooner and pays for most of the extra trees. A phone recording of the 56.03 row is in `~/ssd/ironflare/a21s-native26/video/forest-native2.mp4`.

#### Forest Camp layout and race optimisations moved into source, 21 December 2026

The tested `tc` layout is now the source default for Forest Camp Racing: stand thinning 0.9, 0.5, 0.5, 0.6 and woodland thinning 0.6 as per-venue `thin` values, so other circuits are unchanged. The roadside woodshed, rack and lean-to, the wall tents, kiosk and table row and the camp clutter row at the start are gone. The lookout and docks stay. `forest_race.bin` and the `forest_race_lit` and `forest_race_road_lit` bakes were regenerated with `tools/pvs.sh` and `tools/rebake.sh` from the same build.

The race client changes from the measured candidates also ship: merged distant rival cars (default `debug.df.carwhole` 95 px), the cached photo sky on mobile by default, race detail radius 8, threaded prop picking, the depth-only shadow model path, cached crate tile, and VBO orphaning for the ring batch. The profiling splits used to find them (`tsplit`, `carsplit`, `shtally`) were left out.

#### Forest Camp roadside trees, 23 December 2026

The roadside planting in `forest_race_dress.zig` took Forest Camp Racing from 56 to 50.5 FPS on the A21s. The cost is overlapping leaf cards, not triangles. Three changes brought it back to 55.6 while driving (old game 56.4) and 59.9 in the crowded phase (old game 57.6), two runs each:

- `tools/pvs.sh` had not been run after the layout changed, so both race maps logged `pvs ... loaded 0` and drew everything.
- The leaf textures of that kit use bilinear mip-nearest filtering on phones (+0.7 FPS).
- `circuits/forest_race_buried.bin` lists 330 trees that cost much and show little. Regenerate it after changing the planting: empty the file, build, run the game with `DF_MAP=forest_race DF_BURIED=<csv>`, then `tools/thin.py <csv> src/shared/maps/circuits/forest_race_buried.bin 0.1 0.12` and build again. The last number caps how much of the visible trees any 35 m area may lose.
