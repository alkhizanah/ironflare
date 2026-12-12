# Building a character from reference views

The SWAT operator (`operator_build.py`, `operator_paint.py`) was rebuilt this way. The game still
loads it as `swat`; the pipeline calls it `operator` until `install.sh` copies it in.

## Files

| File | Job |
| --- | --- |
| `panels.json` | which reference image is which view, ground row, matte thresholds |
| `refcrop.py` | crops every view, normalises it to one height and ground line, writes `ref/<view>.png` and `ref/<view>_matte.png` |
| `gate.json` | camera layout and the registration pose (arms down, legs apart) used to compare the T-pose model with the reference stance |
| `silhouette.py` | Blender: renders orthographic silhouettes of a GLB from front, back, left (camera at -X) and right |
| `compare.py` | body gate: IoU, reference-only and model-only percent, 10 band widths, red/blue diff images |
| `headgate.py` | head gate: the same on the top 14.2 percent of the height (helmet, cups, goggles, mask) |
| `posefit.py` | Blender: searches the registration pose (arm angle, elbow, stance) that best fits the reference |
| `clay.py` | Blender: clay or textured close-ups at the reference crop's scale for side-by-side checks |
| `dump_posed.py` | Blender: writes rest and registration-posed vertex positions of the model (same order as the GLB) |
| `project.py` | projects the reference views through their fitted cameras onto the posed mesh and bakes them into the UV atlas (depth test, normal-weighted blend, reference matte, large-scale studio shading flattened, cobalt saturation trim); texels no camera sees keep the painted texture |
| `posed.py` | Blender: exports a static copy in the registration pose for in-game checks |
| `neutral.sh`, `neutral_cut.py` | in-game captures of the posed copy through `DF_ASSET` (same pose and camera as the references) with an empty-plate pass for the matte, composited on navy |
| `colorstats.py` | mean luminance and saturation per colour class (uniform, black gear, tan, white), reference against game |
| `cycle.sh` | build, AO, paint, gate, project, pack, install and neutral shots in one go |
| `build.sh` | `build`, `ao`, `paint`, `gate` stages (wraps `../opbuild.sh`) |
| `install.sh` | copies the painted result as `swat.*` into an assets or `share/ironflare/characters` folder |
| `shots.sh` | in-game captures: home menu, 1.6 m and 3 m showcase views, 10 m, LOD1, LOD2, tint test, first person, bike, car |
| `ref/`, `ref_set5/`, `ref_sheet1/` | crops and mattes of the current (2048 px), earlier five-view and first turnaround references |

## Workflow

1. Look at every reference image. Mark which are clean orthographic views (front, back, side
   left, side right) and which are concepts or close-ups.
2. Fill `panels.json` (file, ground row = lowest sole row, `down` to halve big images) and run
   `python3 refcrop.py`. Check the mattes: helmet included, floor shadow excluded, gaps between
   arms and torso open. `python3 -c` a red overlay if unsure.
3. Copy the nearest existing recipe (`<name>_build.py`, `<name>_paint.py`). Build parts with
   `opkit.py` (`tube`, `box`, `pouch`, `pad`, `slab`, `band_ring`). Weights: `body_gear`, `legs`,
   `rigid:<bone>`, `boot:<side>`, `glove:<side>`. Head parts must start with a name in
   `swat3_head.PARTS` so they are lifted 12 mm (the floating head gap). Keep the skeleton from
   `soldier.glb`; never move bones.
4. `CHARROOT=~/.cache/df-patches/operator/chars ./build.sh build gate`. Read the numbers and
   `$CHARROOT/<name>/gate/diff_*.png`, `head_*.png`. Write the mismatch as numbers, change the
   constants, repeat. Use `posefit.py` once to register the stance; only geometry changes after that.
5. `./build.sh ao paint`. The painter takes base colours per part, adds painted layers (weave,
   facets, seams, stitching, bevels, wear, AO) and writes a 2048 JPEG (desktop), a 1024 ETC2
   (`.m1.etc`, Android), the recolour mask (`.mask.png`/`.etc`: R uniform, G gear, B gloves and
   boots; tan accents and patches are left out so they never recolour) and `vmhands_swat.*`.
6. Project: `dump_posed.py`, `project.py`, then `python3 ../operator_paint.py pack <projected.png>` (or `cycle.sh <tag>`). Geometry has to match the reference first: projected detail on a missing or misplaced part smears.
7. `./install.sh <out>/share/ironflare/characters`, then `./shots.sh <out> <dir>` with a build
   from `zig build --release=fast -p <out>`. Judge only these in-game shots.
8. Phone: build the APK with `-Dandroid --release=fast`, run the 16-bot desert bench on the A21s
   through `tools/phonelock.sh` and `perfwork/run2.sh` (old and new APK, interleaved), and keep
   the FPS and RAM gates.

## Limits worth knowing

- The game's skeleton is in T-pose; references stand in A-pose. The gates compare after posing
  arms and legs with `gate.json`, so arm and hand mismatches are partly pose, not shape.
- Check the reference views against each other first (mirror one side view onto the other): the
  SWAT set agrees only at IoU 0.71 between its two side views, so no symmetric model can pass 0.9
  on both.
