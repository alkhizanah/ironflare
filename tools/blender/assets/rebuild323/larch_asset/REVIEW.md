# European larch 019

The project brief and 019 sheet specify a static alpine prop, examined from all sides in six 800 × 640 views per level. Standalone staging is the full scope. No game changes or publishing. The supplied design replaces initial concept generation. Four review cycles and two local repairs are available with no additional image generation. Blender MCP was unavailable, so this uses the installed background Blender and Blender Asset Studio source and import audits.

## Design and acceptance

- Ironflare-323.md item 019 and Atlas 132 require traceable, tapering branches behind broken sprays. Combat-Forest-Camp-03 and Closeup-07-Trees guide foliage and bark. The project pine atlas describes much wider fans and lacks the short larch spurs needed here.
- The 019-larch sheet controls the low pendant left bough, longer right middle arms and gentle single leaning leader. Branches on the reverse are inferred from front and side overlap. The original before/019.blend supplies measured bounds, pivot and grade. Its dark, disconnected blocky crown and pointed root cage are the baseline defects.
- Keep a fluted root collar at grade, bare lower shaft with cinnamon and grey plate bark, bending stem and wood beneath the upper crown. Inspect the bark, individual shoots and irregular open spaces on each tier. The very fine needle rosettes are masked artwork. Overlap between sprays is intentional. Solid branches originate inside the parent at its axis, and sprays grow from the centreline of a specific branch or twig.
- The rebuild323 spec caps evaluated and exported triangles at 3148, 4722 and 6296. Use a single identity mesh with shared, packed albedo and a double-sided mask. Deliver to ~/ssd/ironflare/rebuild323/asset/019* with the standard render-gpu.sh views and Asset Studio audit files. Use the same rig for all revisions, retain rollback files under SSD scratch until accepted, and remove scratch once verified.

## Review 0

The first opposing side and entry tests used Low 2932 and High 6008. Compared against the sheet, silhouette occupation was 9/28/21 percent in the leader/mid/lower crop versus 14/38/32. The lower-left arm was much too bare in the entry and perspective views. On the front the trunk was 160/139/125 against 133/112/96. Keep collar heights, root pivot, leader direction and real branch connections. Add a fork growing off the older left bough and shorten the apparent gaps on other long branches. Broaden, darken and increase the density of the whips, strengthen scale and root contrast. Check fresh views against the same sky and bark masks.

## Review 1

Fresh entry, left and oblique images reveal much better density. The branch group over the low-left fork is connected and the lower and middle sprays now fill approximately 19 and 26 percent of their crops, close to 19 and 25 percent in the sheet. The profile reads at thumbnail scale. The upper arms remain bare near their tips, particularly on the right. The base forms a triangular skirt, and repeated moss in the bark UVs makes a conspicuous band about 1.6 m above grade. Rephase the trunk by measured height, use physical buttresses and grow more pendulous sprays along branch axes. Aim nearer the reference blue levels of 71–72 in olive foliage. Recheck collar and upper gaps on both tiers.

## Review 2

The upper trunk is now clear of the false moss seam, with five grounded flutes and a single chipped, tapering shaft. The Low silhouette fills 14/39/31 percent in the three crown bands against 14/38/32. The highest tier has a wider right shoulder and a comparatively bare leader, with a darker olive than the sheet. Bring the two upper right tips inward, increase the length of the upright central whips, adjust olive midtones and inspect all 18 views after technical checks.

## Review 3 and delivery

All six views of each final variant were checked, including full-size elevation and oblique images. The left bough drops below the other tiers and reverses on the back. The rightward leader shortens in side view. Gaps expose tapering branches going back to collars. The main reaches, fluted base and crown are substantially clearer than in before/019.blend. A few needle sprays seen edge-on appear thinner than in the sheet, particularly toward the top. Reflections, motion and in-game performance are outside this static studio comparison.

Sampled mean sRGB from match.py, using masks within corresponding height bands of the front sheet and studio entry views. Coverage is the fraction below the neutral background cutoff, including the woody skeleton.

| Region | Reference | Low | Medium | High |
| --- | --- | --- | --- | --- |
| Leader | 119 127 76 | 118 127 86 | 115 124 83 | 114 124 82 |
| Middle needles | 105 114 71 | 104 113 72 | 102 112 71 | 102 111 70 |
| Lower needles | 100 109 72 | 104 113 72 | 103 112 71 | 103 112 71 |
| Trunk | 133 112 96 | 137 113 99 | 135 112 97 | 135 111 97 |
| Crown cover, high/middle/low, % | 14/38/32 | 12/38/31 | 14/39/33 | 15/40/33 |

Native and clean reimport audits passed for 3126, 4694 and 6242 triangles. A separate clean reimport of 019-high.glb rendered under the same entry camera had mean absolute channel error 0.032/255 across the frame. The opaque bark region and eight masked needle regions retain a single identical embedded texture across all tiers. The 0.39 mask passes 38.4 percent of the foliage atlas. See 019*.audit.json for the final input hashes.
