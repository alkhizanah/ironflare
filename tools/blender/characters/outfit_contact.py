"""Bake short-range Cycles occlusion in the original character UVs."""

import argparse
from pathlib import Path
import sys

import bpy
import numpy as np


def bake(model, output, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(model))
    scene = bpy.context.scene
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    body = max(meshes, key=lambda obj: len(obj.data.polygons))
    # glTF import also creates a mesh for the armature's display widgets.
    for obj in meshes:
        if obj != body:
            bpy.data.objects.remove(obj, do_unlink=True)
    for obj in scene.objects:
        if obj.type == "ARMATURE":
            obj.data.pose_position = "REST"

    scene.render.engine = "CYCLES"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.seed = 0

    material = bpy.data.materials.new("Contact shadow bake")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    occlusion = nodes.new("ShaderNodeAmbientOcclusion")
    occlusion.inputs["Distance"].default_value = 0.065
    emission = nodes.new("ShaderNodeEmission")
    surface = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(occlusion.outputs["AO"], emission.inputs["Color"])
    material.node_tree.links.new(emission.outputs["Emission"], surface.inputs["Surface"])

    body.data.materials.clear()
    body.data.materials.append(material)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body

    image = bpy.data.images.new("Contact", size, size, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.generated_color = (1, 1, 1, 1)
    target = nodes.new("ShaderNodeTexImage")
    target.image = image
    nodes.active = target
    result = bpy.ops.object.bake(type="EMIT", margin=12, use_clear=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"contact bake failed for {model.name}: {result}")

    pixels = np.empty(size * size * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    # Blender images start at the bottom. glTF UVs and Pillow start at the top.
    values = pixels.reshape(size, size, 4)[::-1, :, 0]
    if not np.isfinite(values).all() or values.max() < 0.95 or values.min() > 0.90:
        raise ValueError(f"unexpected occlusion range for {model.name}")
    np.save(output, values.astype(np.float16))
    print(f"{model.stem}: baked 65 mm contact shading", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("size", type=int)
    parser.add_argument("names", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for name in args.names:
        bake(args.source / (name + ".glb"), args.output / (name + ".npy"), args.size)
