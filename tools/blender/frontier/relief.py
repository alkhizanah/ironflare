"""Bake modelled Frontier surface relief into the existing colour atlas.

Run with Blender. Pass the material name and the output PNG after --.
The high-resolution mesh is a source for the bake and stays out of the game.
Place the grayscale PNGs side by side as relief.png in this directory, in the
order listed below. Then run the usual Frontier atlas bake.
"""

from pathlib import Path
import sys

import bpy
import numpy as np


SIZE = 256
SURFACES = {
    "wood": (0, 0, .017),
    "teal": (1, 0, .014),
    "cream": (2, 0, .014),
    "red": (3, 0, .014),
    "adobe": (0, 1, .012),
    "masonry": (1, 1, .027),
    "shake": (2, 1, .021),
    "tin": (3, 1, .014),
    "strata": (0, 2, .035),
    "rock": (1, 2, .030),
    "ore": (2, 2, .026),
    "ribs": (3, 2, .012),
    "pear": (0, 3, .007),
    "canvas": (2, 3, .009),
    "iron": (3, 3, .007),
}


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def blur(image, scale):
    frequency = 2 * np.pi * np.fft.fftfreq(len(image))
    kernel = np.exp(-.5 * (frequency[:, None] ** 2 + frequency[None, :] ** 2) * scale ** 2)
    return np.fft.ifft2(np.fft.fft2(image) * kernel).real


def tile_height(name):
    if name == "shingle_laps":
        return shingle_height()

    sheet = bpy.data.images.load(str(Path(__file__).with_name("surfaces.jpg")))
    width, height = sheet.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    sheet.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    x, y, depth = SURFACES[name]
    indices = np.linspace(5, 250, SIZE).round().astype(int)
    tile = pixels[height - (y + 1) * SIZE + indices[:, None], x * SIZE + indices, :3]
    value = tile @ np.array([.2126, .7152, .0722])
    diffuse = blur(value, 7.0)
    relief = blur(value, 1.4) / np.maximum(diffuse, .05)
    low, high = np.percentile(relief, [10, 90])
    relief = smooth(low, high, relief)
    grain = (value - blur(value, 2.2)) / np.maximum(diffuse, .05)
    return depth * (relief * .8 + np.clip(grain, -.24, .24) * .55)


def shingle_height():
    # Five samples of a single roof course. Each has roughly twenty cut
    # shakes across it, with bevels, splits and different butt thicknesses.
    rng = np.random.default_rng(1951)
    height = np.zeros((SIZE, SIZE), np.float32)
    for row in range(5):
        top, bottom = row * SIZE // 5, (row + 1) * SIZE // 5
        seams = np.linspace(-3, SIZE + 3, 23)
        seams[1:-1] += rng.uniform(-3.2, 3.2, len(seams) - 2)
        y, x = np.mgrid[top:bottom, 0:SIZE]
        local_y = (y - top) / (bottom - top - 1)
        for left, right in zip(seams, seams[1:]):
            corner = .56 * np.sin(local_y * 4.2 + rng.uniform(0, 8))
            edge = np.minimum(x - left - corner, right - x + corner)
            bevel = smooth(-.25, 2.4, edge)
            taper = .012 + rng.uniform(.005, .016) * local_y
            fissure = np.exp(-((x - (left + right) * .5) * 1.5) ** 2) * smooth(.5, 1, local_y)
            height[top:bottom] = np.maximum(height[top:bottom], bevel * (taper - fissure * .0025))
    return height


def source(height):
    count = SIZE
    lateral = np.linspace(0, 1, count)
    vertices = [(u, v, float(height[j, i])) for j, v in enumerate(lateral) for i, u in enumerate(lateral)]
    points = [j * count + i for j in range(count - 1) for i in range(count - 1)]
    faces = [(i, i + 1, i + count + 1, i + count) for i in points]
    mesh = bpy.data.meshes.new("High-resolution relief")
    mesh.from_pydata(vertices, [], faces)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    obj = bpy.data.objects.new("High-resolution relief", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def bake(name, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    detail = source(tile_height(name))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(.5, .5, 0))
    plane = bpy.context.object
    plane.name = "Atlas bake plane"
    material = bpy.data.materials.new("Bake target")
    material.use_nodes = True
    plane.data.materials.append(material)
    image = bpy.data.images.new("Tangent-space relief", SIZE, SIZE, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.nodes.active = node
    detail.select_set(True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=.065,
                        max_ray_distance=.12, normal_space="TANGENT", margin=3)

    pixels = np.empty(SIZE * SIZE * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    normals = pixels.reshape(SIZE, SIZE, 4)[:, :, :3] * 2 - 1
    light = np.array([-.46, .42, .78])
    directional = normals @ light - light[2]
    relief = np.clip(.5 + directional * .65, .15, .85)
    rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    rgba[:, :, :3] = relief[:, :, None]
    shade = bpy.data.images.new(f"{name} relief", SIZE, SIZE, alpha=False)
    shade.colorspace_settings.name = "Non-Color"
    shade.pixels.foreach_set(rgba.ravel())
    shade.filepath_raw = str(output)
    shade.file_format = "PNG"
    shade.save()


if __name__ == "__main__":
    name, output = sys.argv[sys.argv.index("--") + 1:]
    bake(name, Path(output))
