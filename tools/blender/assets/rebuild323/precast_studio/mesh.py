"""Small static mesh, per-loop authored UVs and one packed image per surface."""

from functools import lru_cache

import bpy
import numpy as np
from mathutils import Vector as V
from paint import maps


class Mesh:
    def __init__(self):
        self.points = {}
        self.faces = []
        self.uv = []
        self.norm = []
        self.slots = []
        self.keys = list(maps)

    def face(self, pts, key, tex=None, ns=None):
        self.faces.append(tuple(self.points.setdefault(tuple(v), len(self.points)) for v in pts))
        self.slots.append(self.keys.index(key))
        self.uv.extend(tex if tex is not None else [(0, 0), (1, 0), (1, 1), (0, 1)])
        n = (V(pts[1]) - V(pts[0])).cross(V(pts[2]) - V(pts[0])).normalized()
        self.norm.extend(ns if ns is not None else [n] * len(pts))

    def finish(self, spec, tier):
        xyz = np.array(list(self.points))
        n = sum(len(f) - 2 for f in self.faces)
        print(n, "tris", xyz.min(0), xyz.max(0), flush=True)
        assert n <= spec["cap"] * (2 + tier) // 2, n
        assert np.allclose(xyz.min(0), spec["lo"], atol=0.0005)
        assert np.allclose(xyz.max(0), spec["hi"], atol=0.0005)
        mesh = bpy.data.meshes.new(spec["asset"])
        mesh.from_pydata(list(self.points), [], self.faces)
        mesh.update()
        assert not mesh.validate(verbose=True)
        for key in self.keys:
            mesh.materials.append(material(key))
        mesh.polygons.foreach_set("material_index", np.asarray(self.slots, np.int32))
        mesh.polygons.foreach_set("use_smooth", np.ones(len(self.faces), bool))
        uv = mesh.uv_layers.new(name="Panel UV")
        uv.data.foreach_set("uv", np.asarray(self.uv, np.float32).ravel())
        mesh.normals_split_custom_set(self.norm)
        ob = bpy.data.objects.new(spec["asset"].split("/")[-1].title(), mesh)
        bpy.context.scene.collection.objects.link(ob)
        return {"triangles": n, "materials": self.keys}


@lru_cache(None)
def swatch(key):
    return np.clip(maps[key][0](), 0, 255).astype("uint8")


def material(key):
    rgb = swatch(key)
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), "f")
    px[:, :, : rgb.shape[-1]] = rgb / 255
    masked = rgb.shape[-1] == 4
    im = bpy.data.images.new(key, width=w, height=h, alpha=masked)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nt = mat.node_tree
    bs = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = im
    tex.location = (-530, 230)
    nt.links.new(tex.outputs[0], bs.inputs["Base Color"])
    if masked:
        clip = nt.nodes.new("ShaderNodeMath")
        clip.operation = "GREATER_THAN"
        clip.inputs[1].default_value = 0.5
        clip.location = (-277, -170)
        nt.links.new(tex.outputs[1], clip.inputs[0])
        nt.links.new(clip.outputs[0], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = maps[key][1]
    bs.inputs["Specular IOR Level"].default_value = maps[key][2]
    return mat
