# Lighting

All world surfaces go through one lit shader in `src/client/gfx.zig` (`lit_fs_light`). Light is:

```
light = fill + sunLight * ndl + 0.06 * up
fill  = mix(groundFill, skyFill, n.y * 0.5 + 0.5)
```

- `sunLight` is the direct sun. `ndl` is already darkened by the static sun shadow map.
- `skyFill` lights faces that look up, `groundFill` faces that look down. Walls get the average.
- Occlusion is baked into colours, not computed: the ground's in the ground map (below), props'
  and buildings' in their vertex colours (`propao.zig`).

Nothing here costs a pass, a texture or a branch per frame. There are no reflections, no specular
highlights, no bloom and no screen-space effects.

## Per-map values

Each map sets them in its `palette` (`src/shared/maps/api.zig`, `Palette`):

| field | default | what it does |
|---|---|---|
| `sun_light` | 0.5, 0.48, 0.44 | direct sun colour and strength |
| `sky_fill` | 0.7, 0.73, 0.8 | fill from the sky, on faces that look up |
| `ground_fill` | 0.56, 0.59, 0.66 | fill bounced from the ground, on faces that look down |
| `ao` | 0 | strength of the baked sky occlusion, 0 turns the bake off |
| `haze` | 0 | sky-tinted distance haze (aerial perspective) and the richer sky, 0 keeps the old fog and sky |

The defaults are the old hard-coded values, so a map that sets nothing looks as before.

How to tune a map:
- A real sunny day has a sun about two to three times stronger than the sky fill. A fill close to
  the sun makes shadows faint and the map flat.
- Keep the sum `sky_fill + 0.06 + sun_light * sun_dir.y` close to the old one (about 1.1), so
  sunlit ground keeps its brightness and only the shade changes.
- Warm sun, cooler sky fill. Never use these to shift a map's hues: they set light, the palette
  colours stay as they are.

Suburb (`japan.zig`): `sun_light` 0.9, 0.82, 0.68, `sky_fill` 0.58, 0.62, 0.7, `ground_fill`
0.57, 0.53, 0.48, `ao` 0.7, `haze` 1.1. The sun is warm and the sky fill
blue, so shade reads cool and sunlit walls warm; `ground_fill` is warm because it stands for light
bounced off sunny ground onto the undersides of things.

## Haze and sky

With `haze` above 0, the fog colour becomes the sky's horizon colour: a little bluer than
`fogColor`, warmer when the camera looks towards the sun and cooler when it looks away
(`hazeColor` in `gfx.zig`, worked out once per frame on the CPU). The fog starts at 15 m instead
of 60 m and is denser, so far buildings and hills lose contrast and take on the sky's colour, and
the skyline melts into the sky instead of standing against it. The sky uses the same colour for its
horizon, plus a lighter band along it, a wider warm glow around the sun and softer cloud edges.
The lit shader does exactly the same work as before: only uniform values change.

## Baked prop occlusion and grime (`src/client/propao.zig`)

Each prop and building can ship `<name>.ao` next to its LOD0 `.glb`: a version byte (2), then
one byte per vertex. The high 4 bits are how much sky the vertex sees within 1.4 m, the low 4
bits are grime: splash dirt on the lowest 0.8 m of walls and rain streaks under anything that
overhangs within 3 m (sills, balconies, eaves, roof edges). At load:

- LOD0's vertex colours are multiplied by `1 - 0.6 * (1 - seen)` and by a warm grime tint
  (a neutral, slightly cool 0.76, 0.77, 0.8 at full grime, times 0.3 and halved on white surfaces), never below 0.62 in total, then re-uploaded.
- Every lower LOD reads its own baked file (`<name>.lod1.ao`, `<name>.lod.ao`, ...), whose values
  were taken from the nearest LOD0 vertex facing the same way, so LODs match LOD0. If a LOD file
  is missing, the same nearest-vertex search runs at load (a sorted cell index over LOD0, built
  only then). Reading the files instead of searching cut the Suburb load by 1.6 s on the A21s.

Nothing runs per frame and nothing is added to the shader. A file is ignored when its version or
vertex count does not match.

Baking: `DISPLAY=:1 DRI_PRIME=1 tools/propao.sh <map> [prefix]` runs the game hidden with
`DF_PROPAO`, ray traces every LOD0 the map loads (48 rays per vertex, a grid over the triangles,
a ground plane at the model's base, one ray straight up for streaks) and copies the files into
`src/client/assets/props/<kit>/`, LOD files included. Rebuild afterwards so they get packed.
Rebake when a model or its LODs change. All maps: 1257 files, 2.1 MB raw (0.6 MB in the APK).

## Material layers

`matlib.zig` paints its layers at startup, so they cost no download. The layers are painted in
parallel on the job workers (`jobs.each`, one layer per task). On Android the painted array is
cached in `/data/data/com.dronefire.game/cache/matlib.bin`, stamped with `matlib.key()` (a hash of
probe pixels from every painter and the weather pass), so later launches load it in about 30 ms
instead of painting for 0.65 s. Any change to a painter changes the stamp and repaints once.

The texture array holds one slice per layer. The vertex alpha still stores the layer code
(slice / 64 for layers below 32 at even codes, layers 32 and up at odd codes), and the shader maps
the code back to its slice, so no empty slices are stored.

Repainted for close range (2 to 5 m):
- plaster: trowel strokes, hairline cracks, streaks, faint repairs
- concrete: pores, formwork seams, tie holes, streaks
- stucco and adobe: broad smooth plaster with patchy rough relief, a few cracks, patches where the
  render fell off and shows brick (`fallen`), straw in adobe
- wood boards and planks: grey weathering, board splits, paint chips (`weathered`)
- metal: short scratches, streaks; shingles: streaks
- snow: wind ripples and sparkle; fabric: weave and folds
- corrugated metal: faint streaks, rust only at the base and near the fixings

Layers 32 and up are new and sit in the odd texture slices (`matlib.slice`): leaf (32), straw
(33), pvcell (34), netmesh (35) and needle (36, conifer sprays). The vertex alpha stores
slice / 64, and 1.0 means no layer. Foliage (`.tree` and `.bush` groups) uses layered mode 4,
which softens the layer contrast. `textures/ground.png` was repainted by `tools/groundtex.py`
(pebbly dirt in G, sand ripples in B).

`weather` then adds on top of every layer except layer 0 (the macro layer) and the glass layers:
25% more contrast around the layer's own mean, tile-scale stains, mottling, grain and specks. The
layered prop shader mixes in layer 0 at an 8 m tile (0.4 for buildings, 0.45 for street props), so
tile repeats break up. Layer 0 is sampled through its own sampler object: bilinear, no
anisotropy, since it is a soft 8 m pattern.

## Baked sky occlusion (`src/client/skyao.zig`)

Once per map load, the first frame bakes how much of the sky each ground texel can see:

The bake runs while the loading screen shows "Lighting the map", before the first frame.

1. For 12 directions spread over the sky (a spiral from straight up down to about 12 degrees),
   it renders the static scene (props at their far LOD, `Renderer.coarse`) into a 1024 depth
   target of its own (`Renderer.depthTarget`, swapped
   in with `swapStatic` and freed afterwards) through `Renderer.beginStatic` and
   `render.statics`, exactly like the sun shadow. It never touches the static sun shadow map:
   sharing it left buildings near black on Mali when the bake ran over a large map (Highway).
2. After each one it draws the ground chunks from straight above into a render target the size of
   the ground map, testing each texel against that shadow map and adding up what it sees
   (additive blend, weighted by the angle to the ground).
3. It reads the target back once, divides seen by total, blurs it by two texels and stores
   `1 - (1 - seen) * ao` in the ground map's alpha.

The ground map's alpha also holds the shoreline code for water, and every value below 44 means
plain land to `seaSurface`. So the occlusion is packed into 0 to 43 on land texels only, and shore
and water texels keep their code (and no occlusion). `groundSurface` already reads the ground map,
so the occlusion comes from the same texture fetch: ground under trees, between buildings, under
awnings and at the foot of every wall gets darker. The new ground map replaces the old one, so
there is no extra texture.

Cost: no per-frame cost. About 0.7 s more load on the A21s (it was 2.5 s with 24 directions at
2048 and full-detail props).

Debug:
- `DF_NOSKYAO=1` skips the bake.
- `DF_AODUMP=file.png` writes the baked occlusion as a grey image.
- `DF_NOPROPAO=1` skips the prop occlusion and grime at load.

## Measured on the Samsung A21s (Suburb bench, same session, alternating builds)

| build | run avg | 16-bot match avg | memory | load |
|---|---|---|---|---|
| HEAD (old lighting) | 59.86-59.94 | 58.40-58.80 | 90.3-90.6 MB | 6.7-6.8 s |
| current shared look + Suburb values | 59.81-59.88 | 57.95-58.32 | 92.3-92.4 MB | 8.4 s |

Open: the match average is still 0.3 to 0.6 FPS lower. Each piece measured alone (ground AO,
haze, prop AO, light uniforms) is below the noise. Compiling the per-map values into the shader as
constants did not close it either, so the light values stay uniforms. Load is 1.7 s longer: the
matlib weather pass and the LOD transfer.

## Light uniforms

`sunLight`, `skyFill` and `groundFill` are vec4 uniforms set in `setLit`. Their w carries the fog
start, the ground AO bias and the ground AO scale. `sunAz` carries the sun's horizontal direction
for the sky.

## Other GPU savings in the lit path

- Models whose texture has no alpha (RGB, ETC1 and ETC2 RGB, DXT1, the default white texture) and
  whose colour alpha is 255 draw with `lit_open`, the lit shader without the alpha `discard`
  (`Renderer.litFor`). On Mali a `discard` forces late depth testing and turns off forward pixel
  kill. Guns, soldiers and vehicles use it; alpha textures and glass keep the cut shader.
  `lit_open` gets every uniform `lit` gets (`litPair` and the paired locations). A21s Suburb
  16-bot match: 58.19 to 58.35 with the cut shader, 59.43 to 59.53 with `lit_open`.
- The viewmodel draws with `glDepthRange(0, 0.05)` instead of clearing depth mid-pass.
- The static shadow sampler is mediump and skips the perspective divide (the light is
  orthographic).

## Look rules for every map

- Nothing near black. Shaded walls and ground sit at about 45 to 60% of their sunlit value, with
  detail kept in the darks.
- Clear light, mid and dark groups in each scene. Streets and cover read at a glance, and players
  stand out against the background.
- Natural hues at moderate saturation. Warm light against slightly cool grey shade, never
  blue-black. No muddy greys and no candy colours.
- Contrast comes from value and temperature, not from crushed blacks.
- Map colour fields (fog_color, zenith, tints) may change when it makes a scene more realistic.

## Tried and dropped

- Darkening the ground map colour itself: the ground shader picks grass, dirt and sand detail by
  colour, so darker texels switched to the wrong detail pattern.
- Occlusion on the lower 2.5 m of props (a second ground-map fetch in the prop shader): it read
  well at wall bases but cost about half a frame per second in the 16-bot match on the A21s.
- Haze worked out per pixel (view direction against the sun), a filmic S-curve on the lit colour
  and a per-pixel contact term from `localY`: together about 4 FPS in the 16-bot match on the
  A21s (54.4 against 58.5). The haze is now per frame and the other two are gone.
- A separate `seaMap` texture for the shoreline when the ground map's alpha holds occlusion.
  Replaced by packing both into the one alpha.
