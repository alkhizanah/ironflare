import bpy, sys
import numpy as np
from mathutils import Matrix, Vector
args = sys.argv[sys.argv.index("--")+1:]
src, out = args[0], args[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
obs = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
gun = obs["RPG7_RPG7_0"]
rocket = obs["rocket_RPG7Rocket_0"]
def world(o):
    return np.array([o.matrix_world @ v.co for v in o.data.vertices])
g = world(gun)
front = g[:, 1].min()
ring = g[(g[:, 1] < front + 0.004) & (np.abs(g[:, 0]) < 0.04)]
centre = np.array([0.0, front, (ring[:, 2].max() + ring[:, 2].min()) / 2])
muzzle_r = (ring[:, 2].max() - ring[:, 2].min()) / 2
r = world(rocket)
mid = r.mean(0)
w, v = np.linalg.eigh(np.cov((r - mid).T))
axis = v[:, -1]
t = (r - mid) @ axis
rad = np.linalg.norm((r - mid) - np.outer(t, axis), axis=1)
lo_t, hi_t = t.min(), t.max()
bins = np.linspace(lo_t, hi_t, 61)
prof = np.array([rad[(t >= a) & (t < b)].max() if ((t >= a) & (t < b)).any() else 0 for a, b in zip(bins, bins[1:])])
head_hi = prof[-15:].max() > prof[:15].max()
if not head_hi:
    axis = -axis; t = -t; lo_t, hi_t = -hi_t, -lo_t
    prof = prof[::-1]
centres = (bins[:-1] + bins[1:]) / 2 if head_hi else -((bins[:-1] + bins[1:]) / 2)[::-1]
print("PROFILE", np.round(prof, 4).tolist())
print("muzzle radius", round(muzzle_r, 4), "front", round(front, 4), "centre z", round(centre[2], 4))
inner = muzzle_r * 0.85
seat = None
for c, p in zip(centres, prof):
    if p > inner and c > lo_t + (hi_t - lo_t) * 0.3:
        seat = c; break
print("seat", seat, "len", hi_t - lo_t)
rot = Vector(axis).rotation_difference(Vector((0, -1, 0))).to_matrix().to_4x4()
seat_point = Vector(mid + axis * seat)
m = Matrix.Translation(Vector(centre)) @ rot @ Matrix.Translation(-seat_point)
rocket.matrix_world = m @ rocket.matrix_world
q = world(rocket)
print("rocket after", np.round(q.min(0), 3), np.round(q.max(0), 3))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLTF_SEPARATE", export_texture_dir="textures", export_yup=True, export_image_format="AUTO")
