import bmesh
import bpy
import numpy as np
from mathutils import Vector

YELLOW = (0.95, 0.78, 0.09)
scene = bpy.context.scene
objects = {o.name: o for o in scene.objects}


def world_points(o):
    return np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices])


def drop(o):
    print("DROP", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons))
    bpy.data.objects.remove(o)


def islands(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    groups = []

    for f in bm.faces:
        if f.index in seen:
            continue

        stack = [f]
        seen.add(f.index)
        group = []

        while stack:
            g = stack.pop()
            group.append(g.index)

            for e in g.edges:
                for n in e.link_faces:
                    if n.index not in seen:
                        seen.add(n.index)
                        stack.append(n)

        groups.append(group)

    bm.free()

    return groups


def delete_faces(o, faces):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def face_centres(o):
    m = o.matrix_world

    return np.array([tuple(m @ p.center) for p in o.data.polygons])


steer = objects["bone_wheel_F_steer"].matrix_world
pivot = steer.translation.copy()
axis = (steer.to_3x3() @ Vector((0, 1, 0))).normalized()

if axis.z < 0:
    axis = -axis

print("STEER pivot", tuple(round(v, 4) for v in pivot), "axis", tuple(round(v, 4) for v in axis))
scene["mark_pivot"] = list(pivot)
scene["mark_pivot_up"] = list(pivot + axis * 0.3)

for name in list(objects):
    o = objects[name]

    if o.type != "MESH":
        continue

    if "_Motion" in name or "licenseplate" in name or name.startswith("lights_brakes"):
        drop(o)

o = objects["lights_position_front_and_back_glows_Material.004_0"]
centres = face_centres(o)
beam = [f for g in islands(o) for f in g if centres[g, 1].min() < -0.86]
print("BEAM faces", len(beam), "of", len(centres))
delete_faces(o, beam)

o = objects["glasses_glass__0"]
centres = face_centres(o)
covers = [f for g in islands(o) if centres[g, 2].max() < 1.0 for f in g]
print("LAMP COVERS faces", len(covers), "of", len(centres))
delete_faces(o, covers)
glass = bpy.data.materials.new("gsx_glass")
glass.use_nodes = True
principled = [n for n in glass.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
principled.inputs["Base Color"].default_value = (0.004, 0.0045, 0.006, 1)
o.data.materials[0] = glass


def image_array(img):
    w, h = img.size
    px = np.empty(w * h * img.channels, np.float32)
    img.pixels.foreach_get(px)

    return px.reshape(h, w, img.channels)


def new_image(name, rgb):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    flat = np.ones((h, w, 4), np.float32)
    flat[..., :3] = rgb
    img.pixels.foreach_set(flat.ravel())
    img.pack()

    return img


def base_image(m):
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and "baseColor" in n.image.name:
            return n

    return None


def to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def surface(m, rough, metal):
    nt = m.node_tree
    b = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    uv = base_image(m).inputs["Vector"].links[0].from_socket if base_image(m).inputs["Vector"].links else None

    for socket, values, label in ((b.inputs["Roughness"], rough, "rough"), (b.inputs["Metallic"], metal, "metal")):
        for link in list(socket.links):
            nt.links.remove(link)

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = new_image(f"{m.name}_{label}", np.repeat(values[..., None], 3, -1))
        tex.interpolation = "Closest"

        if uv is not None:
            nt.links.new(uv, tex.inputs["Vector"])

        nt.links.new(tex.outputs["Color"], socket)


paint_mat = bpy.data.materials["Material.001"]
base = base_image(paint_mat)
px = image_array(base.image)
cc = None

for n in paint_mat.node_tree.nodes:
    if n.type == "TEX_IMAGE" and n.image and "clearcoat" in n.image.name:
        cc = image_array(n.image)

h, w = px.shape[:2]
ch, cw = cc.shape[:2]
ys = (np.arange(h) * ch // h)[:, None]
xs = (np.arange(w) * cw // w)[None, :]
mask = np.clip((cc[ys, xs, 0] - 0.3) / 0.4, 0, 1)
srgb = px[..., :3] if base.image.colorspace_settings.name != "sRGB" else px[..., :3]
lum = srgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
white = lum > 0.25
shade = np.clip(lum / max(float(np.median(lum[(mask > 0.5) & white])), 1e-3), 0.25, 1.1)
yellow = np.array(YELLOW, np.float32) * shade[..., None]
lin = srgb if base.image.colorspace_settings.name != "sRGB" else srgb
painted = lin * (1 - mask[..., None]) + yellow * mask[..., None]
out = px.copy()
out[..., :3] = painted
base.image.pixels.foreach_set(out.ravel())
base.image.update()
base.image.pack()
print("PAINT mask", round(float(mask.mean()), 3), "colourspace", base.image.colorspace_settings.name, "is_float", base.image.is_float)
sat = (srgb.max(-1) - srgb.min(-1)) / np.maximum(srgb.max(-1), 1e-3)
silver = (lum > 0.32) & (sat < 0.18) & (mask < 0.5)
rough_paint = np.where(mask > 0.5, 0.1, np.where(silver, 0.22, 0.3)).astype(np.float32)
metal_paint = np.where(mask > 0.5, 0.0, np.where(silver, 0.85, 0.0)).astype(np.float32)
surface(paint_mat, rough_paint, metal_paint)

matte = paint_mat.copy()
matte.name = "gsx_matte"
rough_matte = np.where(mask > 0.5, 0.1, np.where(silver, 0.3, 0.55)).astype(np.float32)
surface(matte, rough_matte, metal_paint)

for name in ("chassis_chassis_mate_Material.001_0",):
    objects[name].data.materials[0] = matte

detail = bpy.data.materials["Material.002"]
px2 = image_array(base_image(detail).image)[..., :3]
lum2 = px2 @ np.array([0.2126, 0.7152, 0.0722], np.float32)
sat2 = (px2.max(-1) - px2.min(-1)) / np.maximum(px2.max(-1), 1e-3)
bright = np.clip((lum2 - 0.12) / 0.3, 0, 1)
warm = (sat2 > 0.3) & (lum2 > 0.08)
metal2 = np.clip(np.where(warm, 0.8, bright * 0.9), 0, 1).astype(np.float32)
rough2 = np.clip(0.5 - 0.28 * bright - np.where(warm, 0.15, 0), 0.18, 0.6).astype(np.float32)
surface(detail, rough2, metal2)

for o in [o for o in scene.objects if o.type == "MESH"]:
    o["spin"] = 0

for name, value in (("Wheel_F_rims_Material.002_0", 1), ("Wheel_F_tyres_Material.003_0", 1), ("Wheel_B_rims_Material.002_0", 2), ("Wheel_B_tyres_Material.003_0", 2)):
    objects[name]["spin"] = value

for name in ("skinned_mesh_chassis_Material.001_0", "skinned_mesh_details_Material.002_0"):
    o = objects[name]
    centres = face_centres(o)
    groups = islands(o)
    front = [f for g in groups if centres[g, 1].mean() < 0.0 for f in g]
    back = [f for g in groups if centres[g, 1].mean() >= 0.0 for f in g]
    fork = o.copy()
    fork.data = o.data.copy()
    fork.name = name.replace("skinned_mesh", "steer")
    scene.collection.objects.link(fork)
    delete_faces(fork, back)
    delete_faces(o, front)
    fork["spin"] = 3
    print("STEER part", fork.name, len(front), "faces, kept", len(back))

total = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scene.objects if o.type == "MESH")
print("PRE total triangles", total)
