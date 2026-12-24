import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "meshy"))
import charts

src, out = sys.argv[sys.argv.index("--") + 1 :]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=src, forward_axis="Y", up_axis="Z")
o = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
o.select_set(True)
bpy.context.view_layer.objects.active = o
charts.unwrap(o, int(os.environ.get("CHARTS", "70")), 0.002)
d = o.data
d.calc_loop_triangles()
L = np.array([t.loops[:] for t in d.loop_triangles])
V = np.array([l.vertex_index for l in d.loops])
U = np.empty(len(d.loops) * 2, np.float32)
d.uv_layers.active.data.foreach_get("uv", U)
P = np.array([v.co[:] for v in d.vertices], np.float32)
np.savez(out, P=np.stack((P[:, 0], P[:, 2], -P[:, 1]), 1), T=V[L], U=U.reshape(-1, 2)[L])
print("UNWRAPPED", len(L))
