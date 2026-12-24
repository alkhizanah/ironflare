"""Bake the Poly Haven boulder onto each runtime mesh's own UV layout."""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def import_mesh(path):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=str(path))
    mesh, = [ob for ob in bpy.context.selected_objects if ob.type == "MESH"]
    return mesh


def select(active, *others):
    bpy.ops.object.select_all(action="DESELECT")
    for mesh in (active, *others):
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = active


def bake_level(high, source, output, size):
    low = import_mesh(source)
    select(low)
    for layer in list(low.data.uv_layers):
        low.data.uv_layers.remove(layer)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=5 / size)
    bpy.ops.object.mode_set(mode="OBJECT")

    material = bpy.data.materials.new("Baked rock")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    surface = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    surface.inputs["Roughness"].default_value = 0.9
    low.data.materials.clear()
    low.data.materials.append(material)
    select(low, high)

    name = source.stem.replace(".", "_")
    color = nodes.new("ShaderNodeTexImage")
    color.image = bpy.data.images.new(f"{name}_color", size, size, alpha=False)
    nodes.active = color
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})

    normal = nodes.new("ShaderNodeTexImage")
    normal.image = bpy.data.images.new(f"{name}_normal", size, size, alpha=False, is_data=True)
    nodes.active = normal
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")

    links.new(color.outputs["Color"], surface.inputs["Base Color"])
    mapping = nodes.new("ShaderNodeNormalMap")
    links.new(normal.outputs["Color"], mapping.inputs["Color"])
    links.new(mapping.outputs["Normal"], surface.inputs["Normal"])
    select(low)
    bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLTF_SEPARATE", use_selection=True)
    bpy.data.objects.remove(low, do_unlink=True)


def main():
    source, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    high = import_mesh(source)
    corners = [high.matrix_world @ Vector(p) for p in high.bound_box]
    high.location.x -= (min(p.x for p in corners) + max(p.x for p in corners)) / 2
    high.location.y -= (min(p.y for p in corners) + max(p.y for p in corners)) / 2

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.14
    scene.render.bake.max_ray_distance = 0.34
    scene.render.bake.margin = 4
    scene.render.bake.margin_type = "EXTEND"
    for stem, size in (("boulder_01", 512), ("boulder_01.lod1", 256), ("boulder_01.lod2", 128)):
        bake_level(high, output / f"{stem}.glb", output / f"{stem}.gltf", size)


main()
