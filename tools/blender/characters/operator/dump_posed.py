import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1 :]
SRC, DST = argv[0], argv[1]
sys.argv = [sys.argv[0], "--", SRC, "/tmp", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate.json")]

import silhouette as sil

bpy.context.preferences.edit.use_global_undo = False
arm, meshes = sil.load()
ob = meshes[0]
rest = np.array([ob.matrix_world @ v.co for v in ob.data.vertices], np.float32)
sil.pose(arm)
dg = bpy.context.evaluated_depsgraph_get()
ev = ob.evaluated_get(dg)
me = ev.to_mesh()
posed = np.array([ev.matrix_world @ v.co for v in me.vertices], np.float32)
np.savez(DST, rest=rest, posed=posed)
print("DUMP", len(rest), len(posed))
