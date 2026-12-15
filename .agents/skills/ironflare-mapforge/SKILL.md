---
name: ironflare-mapforge
description: Draft, validate, stage and integrate an Ironflare combat map from local kits. Use for new combat levels, Mapforge recipes, prop baking and map budget comparisons. Racing circuits use the separate track tools.
---

# Mapforge

Work at the Ironflare repository root. Read AGENTS.md and CLAUDE.md, then the local ironflare-performance skill before adding content. Use ironflare-assets for new props. Follow the current user's testing instructions.

## Start a draft

Choose a kit with the architecture and materials closest to the brief. The six kits are alpine, construction, desert, forest, islands and japan. Use the actual kit names printed by the catalog. Keep the edited JSON as the source of the layout.

```bash
export TMPDIR="$HOME/ssd/tmp"
draft=$(mktemp -d "$TMPDIR/mapforge.XXXXXXXX")
python3 tools/mapforge.py catalog
python3 tools/mapforge.py catalog forest
python3 tools/mapforge.py new timber_gap "$draft/map.json" --kit forest
python3 tools/mapforge.py validate "$draft/map.json" --json
python3 tools/mapforge.py build "$draft/map.json" --out "$draft/stage"
```

The stage contains timber_gap.zig, layout.svg and report.json. Use `preview "$draft/map.json" --out "$draft/layout.svg"` for just the plan. Add `--force` to refresh your own generated files. Keep work in a durable project location when the user wants to retain the recipe.

## Author the level

- Replace the starter's symmetric routes and repeated perimeter groups with a layout specific to the requested place. Decide what a player should recognize from each approach. Place one dominant landmark and smaller silhouettes at turns. Keep at least two ways through the central area. Walk the sightlines in both directions.
- Coordinates are metres in [x,z]. Yaw is in degrees. Solid axis-aligned buildings require quarter turns. A prop can reference another kit as `kit/name`. Define a cluster once in `prefabs` and place it with `instances`. Vary orientation and spacing where it makes sense. Use `collision: "kit"` by default. Check the supplied building footprint, entrance and roof against the model.
- Choose flat terrain for a strict street grid or rolling for open land. Lanes paint the ground. They do not flatten slopes or carve openings. Use authored spots on clear ground, with vehicle approaches away from cramped corners. Omitted groups use the engine's automatic spots.
- Inspect the SVG and resolve clearance warnings in context. Check the densest neighborhood in report.json at eye level. The selected byte total includes reusable kit files. The local triangle estimate assumes all nearby props use LOD0. Neither is a measured frame or release size.
- Match grain direction, surface scale and contact shade to the existing kit. Keep plaster cleaner than stone, position stains at contacts, preserve highlights on glass and check color in both sun and shade. Reuse materials, mip chains and LODs. Save fine detail in existing texture space.

## Stage a custom prop when needed

Use a trusted dfkit Blender recipe that writes to OUT. Set BLENDER_BIN to a working Blender executable if the system installation is unavailable.

```bash
python3 tools/mapforge_bake.py tools/blender/assets/jerrycan.py \
  --out "$draft/can" --max-tris 1000 --max-bytes 150000
```

The caps above suit this example. The tool bakes vertex AO for compatible meshes, preserves authored LODs, generates a far LOD when supported and checks the staged files. Preview images are separate. Check for skipped AO and avoid double baking. A new asset still needs a kit entry, UVs, collision and a material review before the catalog can use it.

## Integrate and verify

For a requested playable map, copy the generated Zig definition into src/shared/maps, append its enum value in src/shared/terrain.zig without shifting existing IDs, and import it in src/shared/maps/registry.zig's all struct. Keep the recipe alongside the authoring tools. Resolve exhaustive switches, inspect mesh and terrain material selection for the new ID, and check the map selector. The generated definition starts with ready set to false. Check the active map list in tools/pvs.sh and tools/rebake.sh when including a new tag. Regenerate visibility and baked terrain after integration.

Build from the repo with `zig build -Drelease -p zig-out`. Capture the landmark from opposite approaches and check the most crowded lane, hardest shadow, widest vista and spawn approaches with the game's own screenshot hooks. Verify collision, contact shadows, LOD changes and route readability in full-size frames. Use a real game frame for the map picker. Enable the map only after review.

## Compare in-game views

`inspect` captures 28 angles across the eight combat and racing maps from installed desktop builds. It uses hidden, muted 1600 × 900 screenshots with a fixed simulation seed. Keep both prefixes available so each capture uses its own installed assets.

```bash
export TMPDIR="$HOME/ssd/tmp"
python3 -B tools/mapforge.py inspect --list
python3 -B tools/mapforge.py inspect --prefix "$before_prefix" --out "$review/before" --jobs 3
python3 -B tools/mapforge.py inspect --prefix "$after_prefix" --out "$review/after" \
  --jobs 3 --reference "$review/before"
```

Open `$review/after/index.html` to compare the matching views. It links to the full-size PNGs and uses local relative paths. Use repeatable `--map` and `--view` flags to narrow the capture. Supply `--views` for a custom list of `view-id x,y,z,yaw,pitch` lines. Racing maps can use `grid` in place of the coordinates. The command honors the caller's X11 display and authentication. Use `--reference-view` to match a PNG whose filename differs from the view ID.

```bash
python3 -B tools/mapforge.py inspect --prefix "$after_prefix" --out "$review/suburb" \
  --view japan-greenhouse --reference "$HOME/feedback" \
  --reference-view 'japan-greenhouse=suburb/Twin Greenhouses in a Spring Suburb-1.png'
```

## Compare budgets

Compare like-for-like builds with these commands. Take the first snapshot and save the original signed APK before any asset edits.

```bash
python3 tools/mapforge_budget.py snapshot --out "$draft/before.json"
# Repeat after edits with --out "$draft/after.json".
python3 tools/mapforge_budget.py geometry "$draft/before.json" "$draft/after.json"
python3 tools/mapforge_budget.py apk "$draft/before.apk" zig-out/ironflare.apk
```

Both comparisons default to zero growth. Check runtime procedural geometry and submitted triangles separately. Report missing device measurements as unverified.
