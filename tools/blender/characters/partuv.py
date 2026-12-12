import json
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1]
body = bpy.data.objects["Body"]
mesh = body.data
names = body["pids"].split(",")
pid = [0] * len(mesh.polygons)
mesh.attributes["pid"].data.foreach_get("value", pid)
uv = mesh.uv_layers["UVMap"].data
faces = [[names[pid[p.index]], [[uv[k].uv[0], uv[k].uv[1]] for k in p.loop_indices]] for p in mesh.polygons]

json.dump(faces, open(out, "w"))
print("PARTUV", len(faces))
