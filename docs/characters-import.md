# Importing a Meshy character

## Commands

```sh
tools/blender/characters/import_meshy.sh ~/Downloads/Meshy_AI_<model>.glb <name>
INSTALL=1 tools/blender/characters/import_meshy.sh ~/Downloads/Meshy_AI_<model>.glb <name> "Display name" "Theatre"
nice -n 10 zig build --release=fast -Dassets=false -p <your out dir>
```

The first line is a dry run into `~/.cache/df-patches/import/<name>/out` and writes
`~/review/import-<name>-poses.png`. Check the sheet, then run the second line to copy the files
into `src/client/assets/characters/` and register the character so it shows up on the
profile's operator row.

Make all the LODs and billboards again for the existing roster with
`tools/blender/characters/lods/build.sh [names]`. `LOD0=5000` first trims LOD0 itself to 5,000
triangles in place, after deleting small floating islands (under 200 triangles whose median
distance to the rest of the mesh is over 6 cm, or under 40 triangles and over 4 cm).
`ISLAND_TRIS` and `ISLAND_GAP` change those limits.

## What to download from Meshy

- Meshy 7, Add Low-Poly, 5k triangle target, PBR textures, GLB.
- A or T pose, facing forward, one character only, no base or floor.
- No face: a helmet, mask or visor, and nothing that joins the head to the body (the pipeline
  cuts a small neck gap, `NECK_GAP`, default 0.012).

## What the script does

1. `tools/blender/pipeline/make_asset.sh --class character`:
   - Scales the model to 1.85 m, stands its feet on the origin and faces it like `soldier.glb`.
   - Fits joints to the mesh and binds it to the 53-bone soldier armature in its T bind pose
     (`humanoid.py`). Weights come from bone heat, with a transfer from the old SWAT mesh as the
     fallback, and are limited to 4 per vertex.
   - Bakes colour, normal and AO, then packs `<name>.glb` (the LOD0 budget is `TRIS`, default
     5000), `<name>.m1.etc` (2048), `.normal.etc`, `.mask.png` and `.mask.etc` (team colour
     parts: uniform, gear, gloves and boots), `.parts` and the first-person hands
     `vmhands_<name>.jpg` and `.etc`.
2. `lods/downsize.py` shrinks the base colour to `TEX` (default 1024: at 3 m in game it looks
   the same as 2048 and needs a quarter of the memory) and writes the matching `.m1.etc`.
3. `lods/glblod.py` builds LOD1, LOD2 and LOD3 (2000, 1000 and 500 triangles) from LOD0 with
   meshoptimizer. The LODs keep LOD0's UVs and skin weights, embed no texture and share LOD0's.
4. `lods/char_lods.py` poses the model with the game's clips and renders the run, crouch, aim
   and reload frames, the LOD wireframes and the 8 billboard views. `lods/card_pack.py` packs the
   views into `<name>.card.png` and `<name>.card.etc` (512x128 ETC2).
5. With `INSTALL=1` and a display name, `register.py` adds the character in three places:
   - `soldier.looks` and `soldier.look_names` in `src/client/soldier.zig`
   - `character_count` and a `colors_<name>` settings field in `src/client/settings.zig`
   - the theatre label in `src/client/profileview.zig`

## Level of detail in game

`src/client/soldier.zig` picks the level by height on screen: LOD0 at 240 px and up, LOD1 from
120, LOD2 from 56, LOD3 from 24, and the billboard below 24 px (`near_pixels`, `mid_pixels`,
`far_pixels`, `card_pixels`; `DF_CHARPX`, `DF_CHARMID`, `DF_CHARFAR`, `DF_CARDPX` override
them). A character with only `.lod1` and `.lod2` keeps the old 240/56 switch.

## Checking it in game

```sh
DF_MAP=construction DF_LINEUP=<look index> DF_SHOWDIST=1.2 DF_SHOT=out.png DF_TEST=1 DF_HIDDEN=1 DF_MUTE=1 <bin>
DF_LOBBY=profile DF_PTAB=1 DF_LOOK=<look index> DF_UISHOT=menu.png DF_TEST=1 DF_HIDDEN=1 DF_MUTE=1 <bin>
```

Use `DF_SHOWDIST=12` and `40` for the far LODs and the billboard. Set `XDG_CONFIG_HOME` to an
empty folder so your own outfit colours do not tint the shots.
