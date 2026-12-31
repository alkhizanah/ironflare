# Ironflare visual overhaul

The comparison starts at `9d3b7f671c02f15fec4420f4cf8b7b7a02b218d6`. Rebuilding that revision produced a 143,864,602-byte Android release. Its SHA-256 is `8ea8871313c6953688331b124bbb38e435ebb17bf6676456f047446757019854`. The older locally installed build and its hashes are separately preserved at the path in `zig-out/visual-overhaul/baseline.path`.

## Environment and roster rollout

The main checkout includes the art pass for ten combat arenas and nine race courses. Frontier storefronts use wood boards and joinery, Islands uses limewash and shutter panels, and Construction containers use pressed flutes, welded edges and dust near the ground. The Japanese shopfronts use cedar, slate, fabric and enamel. Repeated boards, freight panels, market fascias and race structures have had decorative lettering removed from both textures and meshes. Corner chevrons and finish markings remain visible on the road.

The weapon pass covers 30 selectable weapons. The comparison set contains an equipped first-person view for every weapon and four aimed views. All 101 edited weapon and attachment GLBs retain their position, normal, UV and index streams. Their 147 primitives contain 608,783 triangles. The offline character pass adds surface details to the existing bodies, sleeves and far cards across all 12 outfits. The vehicle pass covers 28 car and motorcycle assemblies, including wheels, glass, trim and paint.

The four comparisons below document the earlier artistic checkpoint. The package sizes and hardware timings further down describe the builds identified in their respective sections. Full-roster, all-map release acceptance requires measurements from the newly assembled release.

### Galaxy A21s release check

Revision `786285fe` completed one three-minute round on each of the 19 maps at the shipped adaptive settings. The physical Galaxy A21s presented 56 minutes and 59.7 seconds of measured gameplay in total. The offline field comprised 16 participants in combat and 11 in racing.

Presented frame rate averaged 59.584–59.934 FPS per map. Frame-time p99 ranged from 16.738 to 16.770 ms. Peak sampled proportional-set size was 124.4 MB on Japan Race. Android reported thermal status zero throughout. Desert Race missed 63 refreshes and had a 1% low of 37.79 FPS. Across the 19 windows, presentation held for 275 refreshes beyond the expected interval. The sample shows near-60 FPS average on every map, with intermittent pacing drops.

The APK was 151,578,377 bytes, an increase of 7,713,775 bytes over the 143,864,602-byte original. Its SHA-256 is `ada386f883bfd1d33aebdf1647adca03e147694d1976965a3a4379662f6bf88a`. Per-map data and raw traces are under `/home/siduck/ssd/tmp/ironflare/benchmark-a21s/final-180s-ada386f883bfd1d3`. This owner-requested check covered the updated build only. The desktop and original-build measurements below describe earlier revisions.

## Four visual demonstrations

The current review compares the original release to one integrated Linux build with the four authored assets. Each image below pairs two full 1280×720 game frames. The camera, FOV, simulation step, capture frame, outfit, paint and display settings match within each pair. The raw PNG, capture settings and executable digest for each side are in `zig-out/visual-overhaul/art-demos`.

| Gameplay view | Art direction | Remaining visual limitation |
| --- | --- | --- |
| [Islands waterfront](../zig-out/visual-overhaul/art-demos/review/islands.png) | Irregular limestone replaces the rectangular paving. Painted door and shutter panels, whitewash, stone courses and flowering facades break up the town. Two moving samples of a baked wave slope catch light along the quay. | The open quay repeats its paving across a large area. A straight dark line remains visible underwater. |
| [Trevita in a moving chase view](../zig-out/visual-overhaul/art-demos/review/trevita.png) | The silver shoulders frame a dark woven engine deck. Baked vent recesses and louvres give the deck depth as the car turns. | The bold deck shape survives at chase distance. The weave and wheel finish read mostly in closer views. |
| [SWAT at four metres](../zig-out/visual-overhaul/art-demos/review/swat.png) | Blue fabric panels separate from the dark carrier, knee shells and helmet. The visor catches the light and the webbing crosses the vest. | The visor and upper body carry the improvement. The boots and lower-leg shapes remain heavy in shade. |
| [Liner in first person](../zig-out/visual-overhaul/art-demos/review/scout.png) | A graphite receiver, olive furniture and molded panel recesses divide the first-person model into recognizable materials. The new sleeve appears alongside it. | The optic fills much of the central view. The strongest surface changes are on the receiver and stock at lower right. |

The Islands authoring sources are two generated colour sheets in `tools/blender/islandkit`. The bake quilts the paving, pads atlas borders and maps the existing mesh surfaces onto the atlas. To reproduce it, extract the Islands props from `19860028` into a separate directory and pass it to `harbour.py --input`, with `--output src/client/assets/props/islands --textures src/client/assets/textures`. Both generation prompts are in the review folder. The game loads a mipmapped JPEG on Linux and an ETC2 mip chain on Android. The wave slope is embedded once. All 63 GLBs modified for these four demonstrations retained their previous position, normal and index streams.

The shared material layout draws on Morten Olsen's trim-sheet workflow. The car and character use offline surface bakes to keep material separation visible on their existing meshes. The harbour palette and placement of painted joinery draw on photographs of Naoussa. [Insomniac trim texturing talk](https://gdcvault.com/play/1022323/The-Ultimate-Trim-Texturing-Techniques) · [Adobe mesh baking](https://experienceleague.adobe.com/en/docs/substance-3d/bakers/getting-started/software-interface/substance-3d-painter) · [Greek National Tourism Organisation photograph](https://archivecollections.visitgreece.gr/entities/photo/b0843049-0348-4109-a20f-d42aa6f972a4).

The signed art-demo APK is 145,251,261 bytes (+1,386,659 versus the original). SHA-256 is `be7e8bd63ece1cf18316d36cdfc1278b855c6a2639477f6caf901cdb27c775ae`. The native Linux archive is 274,347,159 bytes (+1,960,720 versus the identically packaged native original). Both fit the additional 10 MB allowance. The desktop comparison uses executable `09706151e17247ce741532a6f46c19c1fe87c99f2bfb73fd8b019e48607e010c`.

## Earlier renderer pass

The following map coverage, performance measurements and release hashes describe the preliminary renderer build. The four new art demonstrations require a separate A21s gameplay measurement after the artistic rollout.

### Rendering and art

| Subject | Finding and change |
| --- | --- |
| Buildings and props | The scene shader applied an extra directional factor to building albedo, rotated away from the actual shadow direction. Removing it lets the map sun and the shadow map agree. Foliage receives more sky fill. The material library bakes less stippling into joinery, cloth and leaves than into exposed masonry. Its existing content fingerprint invalidates older material caches. |
| Terrain and water | The shared ground atlas now carries broken wind ripples in its sand channel. Asphalt retains aggregate and edge wear with less high-frequency contrast. The wheel-mark blend now uses defined `smoothstep` bounds. The shallows on Islands transition into deeper green-blue water with smaller wave highlights. The existing sampling, foam and shoreline masks supply this detail. |
| Vehicles | The gameplay shader reads roughness, metalness and ambient occlusion from the R/G/B channels of its existing mask. AO now attenuates ambient fill separately from direct sun. Paint and glass reflect the map horizon and sky. Glass strengthens toward glancing angles, with restrained sun glints on paint. The garage retains its dedicated studio lighting. |
| Characters | Each of the 12 outfits has an equipment mask and four skinned meshes. `tools/blender/characters/material_finish.py` bakes equipment weight into the existing vertex-color alpha by sampling triangle centers in the original UVs. The shader uses that weight on skinned meshes to distinguish gear from cloth and boots even with a custom tint. The bake is repeatable and leaves vertex RGB and the three selectable tint regions intact. |
| Weapons and attachments | Held guns, optics, gear and sleeves use the existing atlas and material assignments. The first-person and lean-out passes now give the metal and sleeve materials different sheen, retaining baked recess detail. The gallery covers every selectable combat weapon with its equipped attachments. |
| Effects | Impacts and eruption dust use the local ground palette. Changes use the existing particles, lifetime and draw paths. |
| Visibility | The original installed visibility tables failed the current world hash. The regenerated tables load on all 19 maps. An independent bake from the original executable produced byte-identical tables on every map. |
| Geometry | Four desktop motorcycles exceeded 30,000 triangles at middle detail in the original. `gsxr`, `dt125`, `fz16` and `xdiavel` now fit using the existing wheel choices and two revised middle-detail bodies. All 28 vehicles are included in both platform ledgers. |

The scene shader in `src/client/gfx.zig` uses a display-referred lighting approximation for gameplay. The studio car renderer has its own linear lighting calculation, and the photographic sky has a dedicated transfer curve. The changes retain the existing framebuffer formats, material packing and normal-map conventions. The package adds no downloaded art or external asset payloads.

## Distant scenery and vehicle effects

Boardwalk and Islands share distant headlands. Frontier Town and Highway have layered mesas, Alpine has snow-covered ridges, and Forest Camp has wooded foothills. `tools/tracks/horizons.py` projects an offline height field into four transparent strips, lights its slopes from the same azimuth as the map sun, and builds the Android mip chain. The sky mesh samples one shared 1024×256 atlas across the visible horizon. The ordinary animated clouds, sun, water and routes retain their existing behavior. The authored atlas adds 59,261 bytes as an Android package entry and 349,542 bytes of ETC2 data before package compression. Rebuilding both the PNG and ETC2 atlas twice produced matching SHA-256 hashes. The first atlas lookup produced a dashed arc above the terrain. The corrected sky enclosure provides continuous longitude across its texture seam and uses a transparent border between atlas rows. It submits 192 triangles in the existing sky draw, down from 2,208. An opaque ridge can skip cloud shading behind it. Across five matched 1280×720 views, the cloud and former arc regions differed from the preceding corrected sky by at most one eight-bit channel level. The paired images are in `dome-captures`.

The local-space vehicle overlay in `src/client/nitrofx.zig` uses the existing charge, shockwave and taillight functions. For the uncharged low-intensity effect, all visible colour comes from the rear lamps. `src/client/vehicleart.zig` builds bounded index lists for the middle and far models during loading. They share the source position and normal buffers. A face is omitted only when all three vertices are outside the lamp's support on the same side. Charge and shockwave still draw the full original shape. Across the 52 eligible asset LODs the lists remove 60.6–95.5% of lamp triangles, with a median reduction of 73.4%. The fleet estimate is roughly 607 KB of additional GPU indices if every vehicle is loaded. The precise on-device GPU allocation counter is unavailable.

The desktop comparison repeated the same race clock, speed, tier, camera and field of view. The vehicle and exhaust pixels matched exactly for yellow, charged yellow, orange and shock in the wide rear-quarter view. The blue rear-quarter mean absolute difference was 0.000523 on an eight-bit channel and the largest difference was five levels. `nitro-equivalence/comparison.csv` contains the full-frame and cropped results alongside the stock self-repeat. The car-overlay prototype that allocated new vertex buffers failed its desktop smoke test and was excluded before phone testing.

## Map coverage

| Venue | Combat | Racing | Lighting and surface cues |
| --- | --- | --- | --- |
| Frontier Town | `desert` | `desert_race` | Warm mineral bounce, weathered painted timber and less regular sand |
| Islands | `islands` | `islands_race` | Cooler shade on white plaster, limestone paving and a quieter shoreline |
| Alpine | `alpine` | `alpine_race` | Blue skylight, snow bounce and readable shaded timber |
| Boardwalk | `coast` | `coast_race` | Sea haze, warm direct sun and subdued pavement bounce |
| Construction | `construction` | `construction_race` | Concrete and earth midtones against brighter machinery |
| Suburb | `japan` | `japan_race` | Soft street shadows and restrained noise on painted and planted surfaces |
| Forest Camp | `forest` | `forest_race` | Ground bounce and directional fill tuned separately for the forest and race road |
| Highway | `racing` | `highway_race` | Separate highway lighting presets give cars and asphalt a shared horizon |
| Research Lab | `lab` | `lab_race` | Cooler fill across concrete, glazing and planted areas |
| Sci-Fi | `scifi` | — | Night-market palette preserves separation between dark surfaces and signs |

## Reproduction and evidence

Build Linux with `zig build -Drelease -p zig-out` and Android with `zig build -Drelease -Dandroid -p zig-out`. The raw comparison lives under `zig-out/visual-overhaul`. Full-size original and updated game frames and their camera settings are in `dome-final-captures/{before,after}`. Side-by-side images are in `dome-final-captures/review`. `dome-final-captures/gallery` contains outfit lineups, sun/shade swatches, cars, motorcycles and first-person weapons. Camera and executable identity are recorded alongside each frame. The exact Linux build produced 25 main pairs, 70 gallery frames, five additional paired gallery scenes and two paired aim-down-sights scenes. The latter show the Scout Carbine reflex sight and Marksman optic in game, under `dome-final-captures/ads/review`. The bike LOD comparison uses a fixed 14 m camera.

- `tools/visual_capture.py` captures the same scene IDs on an original and updated installation with the game's screenshot hook. `--gallery all` includes the whole asset gallery.
- `tools/visual_ledger.py` inventories actual APK and installed desktop assets, including archives, geometry, textures, per-pass vehicle choices and byte totals. Its `--help` describes the inputs. `ledger/dome/summary.json` and `ledger/dome/desktop/summary.json` hold the per-platform inventory. Live scene draws have separate measurements.
- `tools/visual_desktop_bench.py` collects capped and uncapped engine intervals at native 1920 × 1080. It selects Mesa's default adapter (`--dri-prime 0`), which is the integrated GPU on the test PC. Check the renderer in `summary.csv` on other machines. The original RX 6600 XT report used `--dri-prime 1`. Hidden-window engine intervals measure app cadence. The A21s collector measures actual game-surface presentation timestamps separately.
- `tools/visual_bench.py` stages signed measurement wrappers with the original game libraries and assets, mutes audio, and records Android measurements with Perfetto. `measurement/README.md` contains the complete commands and phase definitions. The `session.json` in each run records package hashes, power, settings and device identity.

The collector obtains FPS from consecutive SurfaceFlinger presentation timestamps. Low FPS figures invert the mean interval in the slowest 1% or 0.1% of a sample. Percentiles use nearest rank. A late frame counts once for each skipped refresh period. PSS and RSS are distinct Android memory metrics. Queue-to-acquire latency includes scheduling and pipeline waits. The A21s GLES timer path returned zero for scene intervals, so GPU execution time is unavailable.

## Performance changes from the device investigation

Forest Camp's starting grid missed refreshes on the original release at fixed 1360×612. Its ordinary mobile preset also used adaptive resolution on both builds. The fixed-scale result measures like-for-like rendering, and the default-preset run measures the experience with the shipped scaler enabled. The shipped Forest Camp uses the map's forest prop kit and its route. The older scanned T6 cutout experiment in `docs/performance.md` measured different geometry.

- Gameplay vehicle bodies and axles reuse program, matrix and material bindings across their existing mesh draws. The ordinary raylib path handles stereo, the studio shader and meshes without VAOs. In alternating A/B and B/A trials with fixed geometry this removed 0.23–0.26 ms of CPU time in the starting-grid window. The mean presented rate improved from 57.66–57.73 to 58.06–58.20 FPS. Both versions missed refreshes. `measurement/a21s-alternate` contains the raw runs.
- The regular sky shader can grade a pre-tone-mapped panorama directly. The HDR path retains the inverse tone curve. Procedural opaque surfaces use vertex color and the existing material layers, allowing the shader to omit the default white texture sample and the unused mesh normal map.
- Several vehicle LODs included a stationary wheel under the separate turning wheel. The engine already collapsed those wheel triangles onto a single index. The loader now removes zero-area repeated-index triangles before building its render and shadow lists, preserving each surviving triangle and its winding. It records the pre-compaction count for the original LOD thresholds. This also avoids vertex work, particularly on some motorcycle rosters.
- Reordering vehicle triangle indices offered less than 0.1% improvement in an offline cache simulation of 28 race grids, so the game keeps the authored order. The simulation cannot measure GPU execution time.

Regenerating visibility made a previously hidden interaction measurable on Islands. Omitting a cell too early could suppress its occluders or leave its prop LOD history stale. Three repeatable views then gained one draw. `src/client/propart.zig` now keeps the original occluder and LOD decisions and applies the cell's visibility when submitting instances. At fixed step the same binary using the original stale or regenerated tables had zero extra draws or higher reported 1,000-triangle bins across 4,050 aligned views on Islands, Forest Camp Racing and Frontier Town. `ledger/pvs-lod-ab/aligned-frames.csv` records every comparison.

The art reference was the owner's gameplay recording and character reference, compared with published Asphalt Legends gameplay images for paint, glazing and road readability. The existing game provides its own models and skies. [Asphalt Legends gallery](https://asphaltlegends.com/) · [Android texture guidance](https://developer.android.com/games/optimize/textures) · [glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) · [Android frame pacing](https://developer.android.com/games/sdk/frame-pacing)

The side-view vehicle capture hook originally aimed the camera sideways while culling distant terrain against the chase camera. This exposed a gap underneath the Forest Camp pine stand in the original bike photograph. The hook now supplies the actual render view for culling. `shadow-trial-captures/review/bike-rider.png` shows the repaired hillside from the same camera. The production chase camera uses its usual view.

The room, input and netcode suites ran 376 tests. Of these, 373 passed, two were skipped and one failed. The server's jump-pad test expects two to four pads on Sci-Fi and found zero. Running the same test against the archived original source reproduced the failure. Its output is in `original-server-test.log` alongside `engine-tests.log`. Introducing jump pads would change the original map's gameplay.

## Physical phone measurements

The Galaxy A21s SM-A217F ran Android 15 with a Mali-G52 and a 1600×720 landscape display. On the private LAN, one human slot plus nine server bots provides the requested ten-player combat case. Offline combat normally fills 15 bots, and the dedicated crowded benchmark adds 16 bots in addition to the player. The standard race roster fills 11 slots. In online racing, `src/shared/raceroom.zig` caps human entrants at eight. With bots enabled, `balance` in `src/server/raceroom.zig` fills every remaining seat in the 11-vehicle grid. Neither supported configuration offers a ten-entrant race.

The dedicated loading profile sampled the process's own `smaps_rollup` every 125 ms while it loaded Islands and then Forest Camp. Peak proportional-set size on the rebuilt original was 96.69 MB on Islands and 145.80 MB after the race cars loaded. On the combined visual build it was 103.19 MB and 136.39 MB respectively. Peak measured proportional memory including proportional swap was 137.99 MB in that build. Android's `/proc/status` separately reported a 662.45 MB RSS high-water mark. Its high file-backed RSS differed from contemporaneous `smaps_rollup` RSS, which peaked at 184.71 MB. The project defines its 300 MB budget in terms of PSS in `.claude/skills/ironflare-performance/SKILL.md`. The sampled PSS met that budget. The independently reported RSS high-water mark exceeded 300 MB on both builds. `measurement/a21s-memory-{original,combined}` contains the raw samples, named loading stages and both accounting methods. Room temperature was unavailable.

At fixed 1360×612, the normal Forest Camp car grid went from 56.82–56.94 to 58.40–58.47 presented FPS across two alternating original/combined pairs. Held refreshes fell from 44–46 to 21–22, concentrated in the opening 140 measured frames. The 11-bike grid improved from 55.08–55.14 to 56.37–56.50 FPS. The total submitted triangles in its opening window fell from about 200,752 to 169,506. At the same fixed resolution Islands held 59.93 FPS with zero missed refreshes on all eight measured normal/crowded warm-transition windows. Its map transition took 1.44–1.47 seconds originally and 1.38–1.45 seconds on the combined build. Full diagnostic results including percentile tails are in `measurement/a21s-combined-{forest,bikes,islands-warm}`.

A separate experiment welded bit-identical positions for vehicle shadows and reordered their triangles for post-transform cache locality. The trial preserved the exact position triples and winding of 571,565 triangles. Despite lower simulated vertex workload, it did not improve measured car or bike pacing consistently. The release retains only reuse of the existing opaque motorcycle shadow batches. The experimental optimizer is excluded from the shipped runtime.

The selected renderer uses the lower-triangle sky enclosure and the lamp index lists. In a direct warm A/B comparison at 1360×612, the Forest Camp car grid presented 59.019 FPS (13 missed refreshes) on both the lamp-only and updated builds. Both second windows had 59.273 FPS and five misses. In reverse-order bike tests the updated build reached 56.500 FPS (51 misses) versus 56.691 FPS (48 misses) with the lamps alone. Both second windows reached 59.669 FPS and missed two refreshes. Against the rebuilt original's 55.08–55.14 FPS bike grid and 56.82–56.94 FPS car grid, the updated build improved both opening windows. It still misses the 60 FPS target in those windows. See `measurement/a21s-dome-{car,bike}` for the paired physical samples.

## Shipped-preset and fixed-resolution acceptance

The signed Android package is pinned by SHA-256 and tested through a separate measurement launcher. The launcher uses its original native game library and release assets. App settings and saves are isolated. The continuous runs use the shipped adaptive scaler. The repeatable heavy scenes fix the starting 0.85 scale to measure like-for-like work at 1360×612.

The official run directory is `measurement/a21s-official-dome-4f8fcad`. Its `plan.json` identifies every stage and release, including validated original runs imported from the baseline checkpoint. `summary.csv` and `summary.json` contain per-build rows, with paths to raw presented frames, traces and thermal readings. `comparison/paired.csv` places the same map, workload and repetition side by side. Run `python measurement/compare-suite.py measurement/a21s-official-dome-4f8fcad --out measurement/a21s-official-dome-4f8fcad/comparison` from the evidence directory to refresh the comparison.

The first official fixed-resolution map was Frontier Town. Across 130.84 seconds on the original and 130.78 seconds on the update, its normal window improved from 59.020 to 59.066 FPS (78 to 74 missed refreshes). The crowded window held 59.144 FPS and missed 36 refreshes on both builds. Fresh-process load time went from 4.175 to 4.163 seconds. Peak sampled PSS went from 90.28 to 89.91 MB. In ten-player continuous Islands combat, each build ran 1,204.98 seconds in the private match. Presented FPS rose from 59.914 to 59.929. Missed refreshes fell from 24 to seven. The 1% low rose from 57.79 to 59.13 FPS and the 0.1% low from 44.93 to 54.41 FPS. P99 was 16.735 ms originally and 16.737 ms on the updated build. Peak sampled PSS was 100.77 versus 100.85 MB. Reported thermal status remained at zero. AP peak was 46.2°C versus 45.7°C. The original averaged scale 0.8488 and the update held 0.85. A separate original Forest Camp race was interrupted at 984.76 measured seconds. That partial trace is retained outside the 20-minute acceptance comparison.

## Exported geometry

The inventory covers all 1,917 packaged glTF models, including nested archive members. Shipped triangles fell from 3,426,351 to 3,424,223. No individual model gained triangles. Both snapshots contained 4,928,711 exported vertices and 2,771 primitive groups. The following totals include each vehicle's body, interior, glass and full wheel set at the most expensive permitted gameplay choice.

| Vehicle budget across 28 models | Original maximum | Updated maximum | Limit |
| --- | ---: | ---: | ---: |
| Mobile | 14,992 | 14,726 | 15,000 |
| Desktop | 39,001 | 30,000 | 30,000 |

The Android and desktop reports under `ledger/dome` enumerate each asset, texture format, geometry count and in-game vehicle choice. Desktop and phone use different permitted LODs.

Independent diagnostic builds replayed 1,350 views per map across all 19 maps. The original and updated cameras, FOV and simulation times matched bit for bit. Every one of the 25,650 frames submitted fewer engine-tracked triangles. Draw calls fell in 4,846 frames and were unchanged in 20,804. No measured pass gained triangles or calls. Comparing the enclosure by itself against the preceding corrected sky gives exactly 2,016 fewer triangles and the same draw count in every frame. Nominal and observed populations, per-pass counters, renderer hashes and all joined records are in `ledger/dome/exact-frames/{map-phase-summary.csv,proof-summary.json,aligned-frames.csv}`. These are deterministic Linux geometry counters. Device-presented frame times come from the separate A21s runs.

## Release packages

The two builds use the project release pipeline. The original source is `9d3b7f67` and the updated renderer is `19860028`. The APK, Linux binary and asset tree for the updated build are pinned in `zig-out/visual-overhaul/dome`. The in-app Android benchmark prints an older embedded revision (`1e5d995d`) on several incremental builds. The APK SHA-256, native library and packaged asset inventory identify each measured release. Both native Linux archives use identical file selection, gzip settings, ownership and timestamps. Each contains the executable, installed game assets and desktop integration files. These archives target the local x86-64 build.

| Artifact | Original bytes | Updated bytes | Growth |
| --- | ---: | ---: | ---: |
| Android APK | 143,864,602 | 143,948,006 | 83,404 |
| Linux native tar.gz | 272,386,439 | 272,536,638 | 150,199 |
| Linux x86-64-v2 tar.gz | 272,168,809 | 272,317,212 | 148,403 |

| Artifact | SHA-256 |
| --- | --- |
| Original APK | `8ea8871313c6953688331b124bbb38e435ebb17bf6676456f047446757019854` |
| Updated APK | `4f8fcad325d556de03a5bbc942bbe17872fb95fe73ce28eff7c2c17421369c15` |
| Original Linux archive | `0a8560e218d7df6cbbef271969b0a6b202c74090e724f60fec58edae82b7fc67` |
| Updated Linux archive | `a61ea35a5e10e5c8152c776277a0b23305469cd365b3463c4ad8f316b39a509b` |
| Updated Linux executable | `84f93dab70ba4722a9641d8ea2a6c7fee96da8d2a7019af53f0cb90cd8ffd6c8` |

All three complete packages fit the 10,000,000-byte growth limit. All 1,057 files in the installed Linux game asset directory were compared with the pinned game data. The native Linux archives and their packaging command are under `linux-packages`. The selected archive is `ironflare-linux-x86_64.tar.gz`. The matching release APK is `zig-out/ironflare.apk`.

The portable Linux archives use the release workflow’s `-Dcpu=x86_64_v2` target, a glibc 2.39 ABI ceiling and local release number 0. The original and updated ELFs both import glibc symbols up to 2.36. The updated archive SHA-256 is `3558d7779e8d1d088c0449165e616b74c919404940099424e5c8036bac178e94`. The original archive SHA-256 is `c8c6713ee7a44a4109bbbe761d87f2f8c0e671f0e418894e6fa0764d5f29fe3c`. Every member was checked against a fresh extraction. The portable and native horizon PNGs differ in compression by 346 bytes and decode to identical RGBA pixels. Commands, manifests and checksums are in `linux-packages/v2`.

## Desktop frame timing

On the RX 6600 XT, the uncapped 900-frame Islands route averaged 1,981–1,982 FPS on the original and 2,020–2,035 on the updated renderer. Its p99 was 0.7 ms in all four runs. The Forest Camp car route went from 1,270–1,275 FPS to 1,376–1,381 FPS, with p99 of 1.0 ms originally and 0.9–1.0 ms after the change. Average engine CPU time on Forest Camp fell from 0.58 to 0.53 ms. The slowest 0.1% on that short route was slower in both updated runs. Each 900-frame sample contributes a single frame to that statistic. Run order was original/updated then updated/original. `dome-desktop-rx/summary.csv` contains all phases, including the crowded runs, and the raw logs are alongside it.


The capped RX 6600 XT covered all 19 maps at 59.84 FPS on both builds. Across all 38 normal and crowded map phases, p95 was 16.7 ms and p99 ranged from 16.7 to 16.8 ms on both builds. Each phase averaged fewer triangles. Draw calls fell in 15 phases and held steady in 23. Mean engine CPU time fell in 31 phases, held steady in six, and rose by 0.03 ms in crowded Highway. The merged desktop table is `desktop-results/dome-paired-summary.csv`. Islands and Forest Camp each had two original/updated pairs. Average engine CPU time fell from 0.46 to 0.405 ms on Islands and from 0.76 to 0.70 ms on Forest Camp.

The integrated Radeon on the Ryzen 5 7600 ran both scenes at 59.84 FPS under the same cap. Its uncapped Islands result went from 432.93 to 444.16 FPS and its p99 fell from 4.4 to 4.3 ms. Forest Camp went from 274.33 to 284.88 FPS and its p99 fell from 5.8 to 5.6 ms. `dome-desktop-igpu/summary.csv` contains those engine timings.


Both GPUs also ran the original and updated executables extracted from the portable archives. Capped Islands and Forest Camp again averaged 59.84 FPS, with p95 at 16.7 ms. Uncapped Islands improved from 1,945 to 1,964 FPS on the RX 6600 XT and from 431 to 455 FPS on the integrated Radeon. Forest Camp improved from 1,226 to 1,328 FPS on the RX 6600 XT and from 280 to 283 FPS on the integrated Radeon. `desktop-results/portable-paired-summary.csv` contains both the normal and crowded windows. These tests used the local Linux host and Mesa drivers. Android results cover only the required Galaxy A21s.
