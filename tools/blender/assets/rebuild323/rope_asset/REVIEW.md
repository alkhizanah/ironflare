# Suspended haul ropes

The original two-rope geometry, its fitted bounds and the span fitting transform in src/client/alpinelift.zig govern the rope layout. The owner’s #032 note and Atlas 035 set the visibility and hardware requirements. The 032-rope turnaround supplies the finish of the spiral strands and gunmetal swages. There is no additional concept generation.

The two closed meshes share the 1.799 m authoring half-gauge. The game fits this to the 1.82 m sheave centers and scales the support by 1.3. Each tube continues to a clean bare end after both inline swages. The original slight endpoint overlap is retained. Use local Blender with the Asset Studio audit because no Blender MCP server is installed. Review every angle for gaps and inspect the entry view for end-grain detail. The limits are 208/312/416 triangles.

## Review

The first cable finish was too pale. Warming the galvanized steel, deepening the grooves and darkening the swages brought the two entry-view sample differences from 15.8 mean absolute RGB levels on the old mesh to 5.7, 5.2 and 7.0. Low shows a small change in slope at each chord. The connections are continuous and both endpoints of each cable meet the lateral sheave datum after the game transform. The exported tubes pass closed-edge checks. Both lines retain coverage in the six side renders after 4× and 8× area reduction at four subpixel offsets. These are static studio checks. Motion and in-game antialiasing remain untested.
