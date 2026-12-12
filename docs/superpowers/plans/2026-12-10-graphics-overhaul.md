# Graphics overhaul: 14 maps, cars, weapons

**Goal:** every combat and race map, every car and weapon looks finished, at no FPS cost on the Galaxy A21s.

**Spec:** `~/Downloads/Ironflare_Fable_Graphics_Overhaul.html` plus the owner's messages of Dec 10 2026 (road like the reference video, race maps filled and distinct, FPV drone mode in parallel).

**Reference:** NFS Hot Pursuit Remastered "Seacrest Tour" recording in `~/`. Frames in the session scratchpad. Lessons only, no assets copied.

## What the reference does (studied from full-size frames)

- **Road:** near-black charcoal, darker polished wheel paths, paler dusty edge, crisp white edge lines, double yellow centre, long tar seams and patches that run along the road, a broad sheen toward the horizon, gravel shoulder that fades into the verge.
- **Roadside is never empty:** continuous guardrail or fence, utility poles and wires at a steady rhythm, chevron boards on every bend, a wall of trees or a rock cut within 10 m, buildings in clusters.
- **Depth:** three layers at all times: roadside, a ridge or tree line 100 to 300 m away, hazy mountains behind.
- **Each region is its own place:** lake forest, snow pass with switchbacks, dry canyon freeway with tunnels, palm beach.

## What is wrong today (measured)

- All seven race routes come from one generator and are the same rounded rectangle, about 1 km, on nearly flat ground (`tools/tracks/roadkit/combat_circuits.py`).
- Roadside props: one every 12 m on one side (`src/shared/maps/circuits.zig` `build`). Hills are smooth blobs with no rock, cuts or tree lines.
- Road is mid-grey with a cracked-mud pattern, no wheel paths, no edge dust, no centre double line.

## Budget rule (what "0 FPS cost" means here)

- Road, lighting, materials, cars, weapons: same meshes, same draw calls, same texture sizes. Shader changes add no texture fetches, branches or varyings on the phone path.
- Filling race maps does need more prop instances. They come from kinds each map already ships, drawn through the existing instanced, culled, LOD and impostor path. Cap per race map: submitted triangles and draw calls per frame at or below Forest Race today, which already holds 60 on the A21s.
- No new texture files unless an existing one is replaced at the same size. APK growth stays inside the 10 MB overhaul cap.
- Every stage ends with an A21s A/B in one session (FPS, p99, PSS) before it is called done.

## Stages

### 1. Baseline
Chase-cam frames at four lap points for 7 race maps, two views for 7 combat maps, car and weapon gallery, per-frame triangles and draws. Saved under `zig-out/overhaul/base`.

### 2. Road (shared by all race maps)
- Files: `src/client/matlib.zig` (asphalt and road wear layers), `src/client/models.zig` (`raceAsphalt`, markings), `src/client/trackside.zig` and `gfx.zig` road look uniforms.
- Charcoal base, wheel-path polish, edge dust tinted per map, tar seams along the road, double yellow centre and solid white edges on the existing marking quads, horizon sheen from the existing spec term.
- Check: side-by-side with reference frames at the same camera height on every race map.

### 3. Race maps: new routes, terrain and dressing
- Files: `tools/tracks/roadkit/combat_circuits.py`, `src/shared/maps/circuits.zig`, `src/shared/maps/forest_race.zig`, PVS tables.
- Each map gets its own route shape and relief:

| Map | Route | Scenery |
|---|---|---|
| Forest Camp | lakeside sweepers, timber bridge | tree walls both sides, log fences, camp clearings |
| Alpine | climb, stacked hairpins, long descent | snow banks, rock cuts, pines, ski pylons crossing the road |
| Frontier Town | fast canyon straights, one tight mine bend | strata walls close to the road, main street drive-through, poles |
| Islands | coast road on a cliff shelf, village chicane | stone parapets, sea on one side, terraces and mills above |
| Construction | stop-start yard circuit, container lane | hoarding walls, crane overhead, precast stacks, cones |
| Suburb | street grid with 90 degree turns | continuous shopfronts, lamps, blossom rows |
| Research Lab | flowing campus ring, glass esplanade | hedges, bollards, dishes, banners |

- Dressing is authored in sections per map (wall, rail, pole line, chevrons on bends, clusters), not random scatter.
- Checks: lap test for bots (`lap.py`, `pace.py`), nothing floating, sightlines, triangle cap, PVS regenerated.
- Online: routes are shared data, so the race server must be redeployed with the client.

### 4. Lighting and colour (all 14)
Neutral daylight per the brief: sky, sun, ambient and reflection agree; no orange wash; per-map sun and sky parameters only.

### 5. Combat maps (7)
Per map, the brief's direction: ground transitions, rock and cliff material, facade depth, clutter grouped with purpose, water and shoreline. Existing meshes, painted layers and vertex colours.

### 6. Cars and weapons
Material audit of the import path (normals, roughness and metal packing, glass). Paint clear coat, glass, rims, rubber; metal, polymer and fabric on weapons. Shared rules, no per-car hacks.

### 7. Delivery
28 map captures, car sheet, weapon and character close-ups, before and after at matched cameras, A21s numbers. Then the owner's approval gate from the brief.

## Models
Fable: art direction, shaders, road, route design, review of every frame. Opus agents: one race map each once stage 2 and the first map are approved as the pattern, and the combat maps. Sonnet: captures, contact sheets, ledgers.

## FPV drone mode (separate plan)
Not started: needs the owner's answer on what the mode is before design.
