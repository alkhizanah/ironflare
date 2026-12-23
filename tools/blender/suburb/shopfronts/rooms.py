"""Model the Suburb shop interiors at full detail and render each shop window.

blender -b -P rooms.py -- <papers directory> <output directory> <shop> [samples]

One metre is one unit, x runs along the street, y into the shop, z up. The
window opening is 3.0 by 2.45 m at y = 0. The picture keeps that opening
exactly, so it maps onto the existing glass quad.
"""
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy

WIDE, TALL = 3.0, 2.45
EYE, AWAY = 1.45, 6.5


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def node_material(name, colour, rough=0.6, metal=0.0, bump=0.0, scale=40.0, stretch=(1, 1, 1), vary=0.0, glow=0.0, coat=0.0):
    known = bpy.data.materials.get(name)

    if known:
        return known

    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    linear = tuple((c / 255) ** 2.2 for c in colour) + (1,)
    shader.inputs["Base Color"].default_value = linear
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Coat Weight"].default_value = coat

    if glow:
        shader.inputs["Emission Color"].default_value = linear
        shader.inputs["Emission Strength"].default_value = glow

    if bump or vary:
        place = tree.nodes.new("ShaderNodeTexCoord")
        mapping = tree.nodes.new("ShaderNodeMapping")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        mapping.inputs["Scale"].default_value = stretch
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 6
        tree.links.new(place.outputs["Object"], mapping.inputs["Vector"])
        tree.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

        if bump:
            relief = tree.nodes.new("ShaderNodeBump")
            relief.inputs["Strength"].default_value = bump
            relief.inputs["Distance"].default_value = 0.01
            tree.links.new(noise.outputs["Fac"], relief.inputs["Height"])
            tree.links.new(relief.outputs["Normal"], shader.inputs["Normal"])

        if vary:
            ramp = tree.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = 0.3
            ramp.color_ramp.elements[1].position = 0.7
            ramp.color_ramp.elements[0].color = tuple(c * (1 - vary) for c in linear[:3]) + (1,)
            ramp.color_ramp.elements[1].color = tuple(min(c * (1 + vary), 1) for c in linear[:3]) + (1,)
            tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])

    return material


def timber(name, colour, along="z", rough=0.55):
    stretch = {"x": (0.6, 14, 14), "y": (14, 0.6, 14), "z": (14, 14, 0.6)}[along]

    return node_material(f"{name}_{along}", colour, rough, bump=0.25, scale=5, stretch=stretch, vary=0.35)


def tiles(name, colour, size, joint=(150, 145, 135), gloss=0.18, vary=0.12):
    known = bpy.data.materials.get(name)

    if known:
        return known

    material = node_material(name, colour, gloss, coat=0.4)
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    place = tree.nodes.new("ShaderNodeTexCoord")
    turn = tree.nodes.new("ShaderNodeMapping")
    brick = tree.nodes.new("ShaderNodeTexBrick")
    linear = [(c / 255) ** 2.2 for c in colour]
    turn.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    brick.offset = 0
    brick.inputs["Scale"].default_value = 1
    brick.inputs["Brick Width"].default_value = size[0]
    brick.inputs["Row Height"].default_value = size[1]
    brick.inputs["Mortar Size"].default_value = 0.0035
    brick.inputs["Color1"].default_value = tuple(c * (1 - vary) for c in linear) + (1,)
    brick.inputs["Color2"].default_value = tuple(min(c * (1 + vary), 1) for c in linear) + (1,)
    brick.inputs["Mortar"].default_value = tuple((c / 255) ** 2.2 for c in joint) + (1,)
    tree.links.new(place.outputs["Object"], turn.inputs["Vector"])
    tree.links.new(turn.outputs["Vector"], brick.inputs["Vector"])
    tree.links.new(brick.outputs["Color"], shader.inputs["Base Color"])
    relief = tree.nodes.new("ShaderNodeBump")
    relief.invert = True
    relief.inputs["Strength"].default_value = 0.6
    relief.inputs["Distance"].default_value = 0.004
    tree.links.new(brick.outputs["Fac"], relief.inputs["Height"])
    tree.links.new(relief.outputs["Normal"], shader.inputs["Normal"])

    return material


def finish(item, material, bevel=0.0):
    item.data.materials.append(material)

    if bevel:
        edge = item.modifiers.new("edge", "BEVEL")
        edge.width = bevel
        edge.segments = 3

    return item


def box(low, high, material, bevel=0.004):
    size = [b - a for a, b in zip(low, high)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(low, high)])
    item = bpy.context.object
    item.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    return finish(item, material, min(bevel, min(size) * 0.4))


def lathe(x, y, z, outline, material, steps=40):
    mesh = bpy.data.meshes.new("lathe")
    verts = [(r * math.cos(2 * math.pi * k / steps), r * math.sin(2 * math.pi * k / steps), h) for r, h in outline for k in range(steps)]
    faces = [(i * steps + k, i * steps + (k + 1) % steps, (i + 1) * steps + (k + 1) % steps, (i + 1) * steps + k) for i in range(len(outline) - 1) for k in range(steps)]
    mesh.from_pydata(verts, [], faces)
    mesh.shade_smooth()
    item = bpy.data.objects.new("lathe", mesh)
    item.location = (x, y, z)
    bpy.context.collection.objects.link(item)

    return finish(item, material)


def rod(a, b, radius, material):
    from mathutils import Vector

    start, end = Vector(a), Vector(b)
    way = end - start
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=way.length, location=(start + end) / 2)
    item = bpy.context.object
    item.rotation_euler = way.to_track_quat("Z", "Y").to_euler()
    item.data.shade_smooth()

    return finish(item, material)


def paper(path, x, y, z, height, tilt=0.0, glow=0.0, rough=0.8):
    image = bpy.data.images.load(str(path), check_existing=True)
    width = height * image.size[0] / image.size[1]
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x, y, z), rotation=(math.pi / 2, tilt, 0))
    item = bpy.context.object
    item.scale = (width, height, 1)
    material = node_material(f"paper_{Path(path).stem}_{glow}", (255, 255, 255), rough)
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.image = image
    tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])

    if glow:
        tree.links.new(picture.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = glow

    return finish(item, material)


def lamp(x, y, z, watts, size=0.2, colour=(1.0, 0.70, 0.40), aim=None):
    data = bpy.data.lights.new("lamp", "AREA" if aim else "POINT")
    data.energy = watts
    data.color = colour

    if aim:
        data.shape = "RECTANGLE"
        data.size, data.size_y = size
    else:
        data.shadow_soft_size = size

    item = bpy.data.objects.new("lamp", data)
    item.location = (x, y, z)

    if aim:
        item.rotation_euler = aim

    bpy.context.collection.objects.link(item)

    return item


def shell(depth, wall, floor, ceiling):
    box((-1.5, depth, 0), (1.5, depth + 0.1, TALL), wall, 0)
    box((-1.6, 0.02, 0), (-1.5, depth, TALL), wall, 0)
    box((1.5, 0.02, 0), (1.6, depth, TALL), wall, 0)
    box((-1.6, 0.02, -0.1), (1.6, depth, 0), floor, 0)
    box((-1.6, 0.02, TALL), (1.6, depth, TALL + 0.1), ceiling, 0)


def aluminium(colour):
    painted = node_material("aluminium", colour, 0.32, 0.35, bump=0.03, scale=60)

    return painted, painted


def front(frame, kick, sill=0.62, slats=True, lattice=False):
    along, up = frame if isinstance(frame[0], bpy.types.Material) else (timber("frame", frame, "x"), timber("frame", frame, "z"))

    box((-1.5, -0.05, 0), (-1.44, 0.05, TALL), up)
    box((1.44, -0.05, 0), (1.5, 0.05, TALL), up)
    box((-0.04, -0.06, 0), (0.04, 0.05, TALL), up)
    box((-1.44, -0.05, 1.96), (1.44, 0.05, 2.03), along)
    box((-1.44, -0.05, 2.39), (1.44, 0.05, TALL), along)
    box((-1.44, -0.05, 0), (-0.04, 0.06, 0.04), along)

    for left, back in ((-1.44, -0.01), (-0.76, 0.025)):
        right = left + 0.72
        near, far = back - 0.018, back + 0.018
        box((left, near, 0.04), (left + 0.055, far, 1.96), up)
        box((right - 0.055, near, 0.04), (right, far, 1.96), up)
        box((left + 0.055, near + 0.003, 0.04), (right - 0.055, far, 0.14), along)
        box((left + 0.055, near + 0.003, 0.60), (right - 0.055, far, 0.66), along)
        box((left + 0.055, near + 0.003, 1.90), (right - 0.055, far, 1.96), along)
        box((left + 0.055, back - 0.006, 0.14), (right - 0.055, back + 0.006, 0.60), up, 0)

        for i in range(8 if slats else 0):
            x = left + 0.09 + i * 0.0745
            box((x, near + 0.004, 0.14), (x + 0.022, back, 0.60), up, 0.003)

    brass = node_material("brass", (176, 134, 62), 0.3, 1.0)
    box((-0.80, -0.040, 0.98), (-0.775, -0.022, 1.16), brass)

    box((0.04, -0.03, 0), (1.44, 0.05, sill), kick, 0)
    box((0.02, -0.075, sill), (1.46, 0.06, sill + 0.05), along)
    box((0.72, -0.03, sill + 0.05), (0.76, 0.03, 1.96), up)

    for i in range(17 if lattice else 0):
        x = 0.10 + i * 0.079
        box((x, -0.03, sill + 0.05), (x + 0.020, 0.0, 1.96), up, 0.003)


def stool(x, y, seat, chrome):
    lathe(x, y, 0, ((0.17, 0), (0.17, 0.015), (0.03, 0.03), (0.022, 0.05), (0.022, 0.60), (0.12, 0.62)), chrome)
    lathe(x, y, 0.62, ((0.0, 0.0), (0.155, 0.0), (0.17, 0.02), (0.17, 0.06), (0.14, 0.085), (0.0, 0.09)), seat)
    lathe(x, y, 0.62, ((0.172, 0.022), (0.175, 0.03), (0.172, 0.04)), chrome)


def bowls(x, y, z, count, material, radius=0.095):
    for i in range(count):
        lathe(x, y, z + i * 0.022, ((0.045, 0), (0.05, 0.012), (radius * 0.8, 0.045), (radius, 0.078), (radius * 0.97, 0.078), (radius * 0.75, 0.047)), material)


def bottle(x, y, z, body, cap, height=0.24, radius=0.034):
    lathe(x, y, z, ((0, 0), (radius, 0.003), (radius, height * 0.62), (radius * 0.45, height * 0.78), (radius * 0.4, height)), body)
    lathe(x, y, z + height, ((radius * 0.45, 0), (radius * 0.45, 0.018), (0, 0.02)), cap)


def pendant(x, y, z, shade, watts):
    bulb = node_material("bulb", (255, 214, 150), 0.4, glow=22)
    cord = node_material("cord", (22, 20, 18), 0.7)
    rod((x, y, z + 0.13), (x, y, TALL), 0.005, cord)
    lathe(x, y, z, ((0.165, 0.0), (0.15, 0.03), (0.07, 0.10), (0.03, 0.13), (0.03, 0.15), (0, 0.15)), shade, 48)
    lathe(x, y, z - 0.012, ((0, -0.03), (0.028, -0.02), (0.038, 0.01), (0.02, 0.05), (0.0, 0.06)), bulb)
    lamp(x, y, z - 0.06, watts, 0.05)


def ramen(papers):
    random.seed(4)
    cream = node_material("cream", (222, 200, 160), 0.85, bump=0.15, scale=60, vary=0.06)
    floor = tiles("floor", (74, 64, 58), (0.2, 0.2), (42, 38, 34), 0.35)
    floor.node_tree.nodes["Mapping"].inputs["Rotation"].default_value = (0, 0, 0)
    beams = timber("ceiling", (92, 62, 40), "y")
    glazed = tiles("glazed", (36, 88, 84), (0.075, 0.075), (120, 122, 112), 0.12, 0.28)
    white = tiles("white", (226, 222, 208), (0.1, 0.1), (168, 160, 146))
    steel = node_material("steel", (196, 196, 192), 0.26, 1.0, bump=0.04, scale=30, stretch=(1, 1, 12))
    chrome = node_material("chrome", (214, 214, 212), 0.12, 1.0)
    red = node_material("red_vinyl", (186, 34, 26), 0.32, bump=0.05, scale=90)
    hinoki = timber("hinoki", (206, 150, 92), "x", 0.35)
    panel = timber("panel", (148, 92, 52), "z", 0.5)
    lacquer = node_material("lacquer", (168, 30, 22), 0.2, coat=0.6)
    china = node_material("china", (238, 234, 224), 0.18, coat=0.5)
    blue = node_material("blue_china", (54, 88, 142), 0.2, coat=0.5)
    dark = node_material("soy", (34, 18, 12), 0.15, coat=0.6)
    amber = node_material("amber", (128, 66, 20), 0.12, coat=0.7)
    green = node_material("green_glass", (40, 92, 52), 0.12, coat=0.7)
    enamel = node_material("enamel", (28, 70, 58), 0.25, coat=0.6)

    front((128, 80, 48), glazed)
    shell(3.0, cream, floor, beams)

    for x in (-1.0, -0.33, 0.33, 1.0):
        box((x - 0.04, 0.05, 2.33), (x + 0.04, 3.0, TALL), timber("beam", (84, 54, 34), "y"))

    box((-1.5, 2.985, 0), (1.5, 3.0, 1.32), white, 0)
    box((-1.5, 2.96, 1.32), (1.5, 3.0, 1.36), panel)

    box((-0.62, 1.38, 0), (1.5, 1.46, 0.98), panel, 0)

    for i in range(27):
        x = -0.60 + i * 0.079
        box((x, 1.362, 0.10), (x + 0.050, 1.385, 0.94), panel, 0.006)

    box((-0.66, 1.18, 0.98), (1.5, 1.62, 1.03), hinoki, 0.012)
    box((-0.62, 1.60, 1.03), (1.5, 1.66, 1.20), hinoki, 0.008)
    box((-0.64, 1.56, 1.20), (1.5, 1.80, 1.225), hinoki, 0.008)

    for x in (-0.38, 0.16, 0.70, 1.24):
        stool(x, 0.88, red, chrome)

    for x in (-0.12, 0.98):
        lathe(x, 1.42, 1.03, ((0, 0), (0.035, 0), (0.038, 0.10), (0.032, 0.10), (0.032, 0.02)), lacquer)

        for k in range(9):
            lean = random.uniform(-0.018, 0.018), random.uniform(-0.018, 0.018)
            rod((x + lean[0] * 0.4, 1.42 + lean[1] * 0.4, 1.05), (x + lean[0], 1.42 + lean[1], 1.225), 0.0028, hinoki)

        bottle(x + 0.10, 1.44, 1.03, dark, lacquer, 0.13, 0.026)
        bottle(x + 0.17, 1.45, 1.03, amber, china, 0.12, 0.024)
        lathe(x + 0.24, 1.43, 1.03, ((0, 0), (0.03, 0), (0.034, 0.05), (0.02, 0.07), (0, 0.075)), china)

    bowls(0.44, 1.40, 1.03, 1, china, 0.11)
    broth = node_material("broth", (150, 86, 34), 0.12, coat=0.7)
    lathe(0.44, 1.40, 1.09, ((0, 0), (0.098, 0)), broth)

    for x, count, material in ((0.02, 5, china), (0.26, 6, blue), (0.62, 4, china), (1.18, 6, china), (1.40, 5, blue)):
        bowls(x, 1.68, 1.225, count, material)

    box((-0.10, 2.35, 0), (1.5, 2.98, 0.86), steel, 0.01)
    pot = ((0, 0), (0.17, 0), (0.18, 0.02), (0.18, 0.36), (0.19, 0.37), (0.17, 0.37), (0.17, 0.05))
    lathe(0.24, 2.62, 0.88, pot, steel, 64)
    lathe(0.72, 2.62, 0.88, pot, steel, 64)
    lathe(0.72, 2.62, 1.25, ((0.185, 0), (0.18, 0.02), (0.04, 0.05), (0.03, 0.08), (0, 0.085)), steel, 64)
    box((0.0, 2.30, 1.78), (1.5, 2.98, 1.98), steel, 0.01)
    box((0.0, 2.29, 1.75), (1.5, 2.33, 1.79), chrome, 0.006)

    for i in range(6):
        x = 0.98 + i * 0.075
        rod((x, 2.92, 1.42), (x, 2.92, 1.68), 0.006, steel)
        lathe(x, 2.90, 1.38, ((0, 0), (0.03, 0.01), (0.034, 0.03)), steel)

    rod((0.92, 2.93, 1.69), (1.45, 2.93, 1.69), 0.008, chrome)

    box((-1.46, 2.74, 1.40), (-0.14, 2.98, 1.43), panel)
    box((-1.46, 2.74, 1.74), (-0.14, 2.98, 1.77), panel)

    for i in range(11):
        x = -1.40 + i * 0.115
        bottle(x, 2.86, 1.43, (amber, green, dark, green)[i % 4], (china, lacquer)[i % 2], random.uniform(0.21, 0.27), 0.036)

        if i % 2:
            bottle(x, 2.86, 1.77, (green, amber)[i % 3 == 0], china, 0.22, 0.034)
        else:
            bowls(x, 2.86, 1.77, 3, (china, blue)[i % 4 == 0], 0.055)

    box((-1.5, 1.9, 0), (-1.46, 2.7, 1.9), panel, 0)
    box((-1.42, 2.5, 0), (-0.55, 2.98, 0.9), panel, 0.01)
    box((-1.44, 2.46, 0.9), (-0.52, 2.98, 0.93), hinoki, 0.006)
    lathe(-1.18, 2.72, 0.93, ((0, 0), (0.10, 0), (0.12, 0.05), (0.12, 0.17), (0.09, 0.22), (0.05, 0.24), (0, 0.245)), lacquer, 48)
    bowls(-0.82, 2.70, 0.93, 7, china, 0.10)

    for i in range(8):
        paper(papers / f"menu_{i}.png", -0.50 + i * 0.262, 1.90, 1.80, 0.36, glow=0.10)

    box((-0.66, 1.885, 1.985), (1.5, 1.915, 2.015), panel, 0.004)

    paper(papers / "poster_dumpling.png", 1.23, 0.012, 0.98, 0.42)
    paper(papers / "poster_noodles.png", -0.40, 0.040, 1.24, 0.42)

    for x in (-0.95, -0.05, 0.85):
        pendant(x, 1.20, 1.76, enamel, 17)

    strip = node_material("tube", (255, 226, 176), 0.5, glow=14)
    box((0.1, 2.36, 1.735), (1.4, 2.40, 1.75), strip, 0)
    lamp(0.75, 2.50, 1.72, 20, (1.3, 0.1), aim=(0, 0, 0))
    lamp(0.0, 1.9, 2.30, 34, (2.6, 0.8), aim=(0, 0, 0))
    lamp(-0.7, 0.75, 2.30, 14, (1.4, 0.5), aim=(0, 0, 0))


def lights(tubes, watts, colour=(1.0, 0.86, 0.68)):
    glow = node_material("tube", (255, 236, 206), 0.5, glow=11)

    for y in tubes:
        box((-1.2, y - 0.03, TALL - 0.06), (1.2, y + 0.03, TALL - 0.03), glow, 0)
        lamp(0, y, TALL - 0.08, watts, (2.4, 0.12), colour, aim=(0, 0, 0))


def shelves(low, high, levels, board, back=None):
    (x0, y0, z0), (x1, y1, z1) = low, high

    for x in (x0, x1 - 0.03):
        box((x, y0, z0), (x + 0.03, y1, z1), board)

    if back:
        box((x0, y1 - 0.01, z0), (x1, y1, z1), back, 0)

    heights = [z0 + 0.06 + (z1 - z0 - 0.08) * i / levels for i in range(levels + 1)]

    for z in heights:
        box((x0, y0, z - 0.02), (x1, y1, z), board, 0.003)

    return heights


def goods(x0, x1, y, z, room, colours, kinds="box", gap=0.012):
    x = x0

    while True:
        wide = random.uniform(0.07, 0.15) if kinds == "box" else random.uniform(0.018, 0.042)
        tall = room * (random.uniform(0.55, 0.9) if kinds == "box" else random.uniform(0.62, 0.93))

        if x + wide > x1:
            return

        colour = random.choice(colours)
        shell_ = node_material(f"goods_{colour}", colour, 0.45, coat=0.2 if kinds == "box" else 0)
        deep = 0.12 if kinds == "box" else 0.15
        box((x, y - random.uniform(0, 0.015), z), (x + wide, y + deep, z + tall), shell_, 0.003)

        if kinds == "box":
            label = node_material("label", (240, 232, 214), 0.5)
            box((x + wide * 0.18, y - 0.018, z + tall * 0.42), (x + wide * 0.82, y - 0.01, z + tall * 0.72), label, 0)
        elif random.random() < 0.6:
            title = node_material("title", (226, 202, 150), 0.5)
            box((x + wide * 0.25, y - 0.018, z + tall * 0.52), (x + wide * 0.75, y - 0.012, z + tall * 0.84), title, 0)

        x += wide + gap


PACK = ((196, 62, 44), (232, 222, 200), (44, 96, 112), (176, 120, 70), (214, 168, 96), (120, 52, 40), (92, 110, 84), (236, 236, 230))
SPINES = ((112, 46, 34), (44, 74, 88), (196, 178, 140), (70, 58, 46), (142, 96, 56), (222, 212, 188), (52, 66, 54), (150, 62, 44))


def blob(material, at, turn, size):
    """A small ball that shares one mesh per material."""
    name = f"blob_{material.name}"
    mesh = bpy.data.meshes.get(name)

    if mesh is None:
        mesh = bpy.data.meshes.new(name)
        shape = bmesh.new()
        bmesh.ops.create_uvsphere(shape, u_segments=10, v_segments=6, radius=1)
        shape.to_mesh(mesh)
        shape.free()
        mesh.shade_smooth()
        mesh.materials.append(material)

    item = bpy.data.objects.new(name, mesh)
    item.location, item.rotation_euler, item.scale = at, turn, size
    bpy.context.scene.collection.objects.link(item)


def plant(x, y, z, size, petals=None, stems=26):
    leaf = node_material("leaf", (62, 104, 48), 0.5, vary=0.35, scale=9)
    bloom = petals and node_material(f"bloom_{petals}", petals, 0.55, vary=0.2, scale=30)

    for _ in range(stems):
        turn, lean = random.uniform(0, 2 * math.pi), random.uniform(0.1, 0.62) * size
        top = (x + math.cos(turn) * lean, y + math.sin(turn) * lean, z + size * random.uniform(0.7, 1.15))
        rod((x, y, z), top, 0.0035, leaf)

        for _ in range(3):
            along = random.uniform(0.35, 0.95)
            at = [a + (b - a) * along for a, b in zip((x, y, z), top)]
            blob(leaf, at, (random.uniform(0, 3), random.uniform(0, 3), 0), (size * 0.17, size * 0.07, size * 0.02))

        if bloom:
            for k in range(5):
                around = 2 * math.pi * k / 5
                at = (top[0] + math.cos(around) * size * 0.06, top[1] - 0.01, top[2] + math.sin(around) * size * 0.06)
                blob(bloom, at, (0, 0, 0), (size * 0.075,) * 3)


def balls(x0, y0, x1, y1, z, radius, colour, rise=0.0):
    skin = node_material(f"skin_{colour}", colour, 0.35, vary=0.22, scale=14, coat=0.25)
    rows, columns = max(int((y1 - y0) / (radius * 1.9)), 1), max(int((x1 - x0) / (radius * 2)), 1)

    for i in range(rows):
        for k in range(columns):
            px, py = x0 + radius + k * (x1 - x0 - 2 * radius) / max(columns - 1, 1), y0 + radius + i * radius * 1.9
            bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=radius * random.uniform(0.9, 1.06), location=(px + random.uniform(-0.1, 0.1) * radius, py, z + rise * (py - y0) + random.uniform(0, 0.4) * radius))
            bpy.context.object.data.shade_smooth()
            finish(bpy.context.object, skin)


def barber(papers):
    random.seed(11)
    wall = node_material("cream", (226, 218, 200), 0.85, bump=0.1, scale=60, vary=0.05)
    floor = tiles("floor", (150, 140, 124), (0.3, 0.3), (92, 86, 78), 0.3, 0.10)
    floor.node_tree.nodes["Mapping"].inputs["Rotation"].default_value = (0, 0, 0)
    white = tiles("white", (222, 218, 206), (0.1, 0.1), (158, 152, 140))
    teal = tiles("teal", (44, 98, 112), (0.1, 0.1), (140, 146, 142), 0.12, 0.2)
    chrome = node_material("chrome", (214, 214, 212), 0.12, 1.0)
    leather = node_material("leather", (146, 44, 32), 0.32, bump=0.08, scale=80)
    counter = timber("counter", (156, 104, 62), "x", 0.35)
    mirror = node_material("mirror", (206, 216, 216), 0.03, 1.0)
    china = node_material("china", (238, 234, 224), 0.18, coat=0.5)
    amber = node_material("amber", (138, 74, 26), 0.12, coat=0.7)
    blue = node_material("tonic", (48, 104, 120), 0.12, coat=0.7)
    front(aluminium((196, 190, 178)), teal, slats=False)
    shell(2.6, wall, floor, wall)
    box((-1.5, 2.585, 0), (1.5, 2.6, 1.02), white, 0)
    box((-0.75, 2.30, 0.80), (1.5, 2.6, 0.85), counter, 0.01)

    for x in (-0.38, 0.42, 1.16):
        box((x - 0.29, 2.56, 0.98), (x + 0.29, 2.6, 1.80), counter, 0.012)
        box((x - 0.26, 2.55, 1.01), (x + 0.26, 2.565, 1.77), mirror, 0)
        lathe(x + 0.18, 2.42, 0.85, ((0, 0), (0.04, 0), (0.05, 0.06), (0.046, 0.06)), china)

        for i in range(5):
            bottle(x - 0.24 + i * 0.072, 2.46, 0.85, (amber, blue, china)[i % 3], chrome, random.uniform(0.13, 0.21), 0.026)

    for x in (0.02, 0.92):
        lathe(x, 1.62, 0, ((0.27, 0), (0.27, 0.03), (0.07, 0.07), (0.06, 0.38), (0.16, 0.42)), chrome, 48)
        box((x - 0.28, 1.36, 0.42), (x + 0.28, 1.88, 0.58), leather, 0.06)
        box((x - 0.26, 1.32, 0.56), (x + 0.26, 1.46, 1.16), leather, 0.06)
        box((x - 0.13, 1.33, 1.18), (x + 0.13, 1.43, 1.34), leather, 0.04)

        for side in (-1, 1):
            box((x + side * 0.32 - 0.04, 1.42, 0.72), (x + side * 0.32 + 0.04, 1.86, 0.78), leather, 0.02)
            rod((x + side * 0.32, 1.5, 0.45), (x + side * 0.32, 1.5, 0.73), 0.016, chrome)

    box((-1.42, 1.5, 0.40), (-0.92, 2.5, 0.48), leather, 0.03)

    for y in (1.6, 2.4):
        rod((-1.2, y, 0), (-1.2, y, 0.4), 0.02, chrome)

    pole(-1.28, 0.42)
    lights((0.9, 2.0), 40, (1.0, 0.90, 0.76))
    plant(1.30, 0.30, 0.72, 0.34, stems=18)
    lathe(1.30, 0.30, 0.58, ((0, 0), (0.07, 0), (0.10, 0.15), (0.09, 0.15)), china)


def pole(x, y):
    chrome = node_material("chrome", (214, 214, 212), 0.12, 1.0)
    bands = [node_material(f"band_{c}", c, 0.25, coat=0.5, glow=0.7) for c in ((236, 232, 224), (190, 50, 38), (236, 232, 224), (40, 92, 124))]
    lathe(x, y, 0.70, ((0, 0), (0.09, 0), (0.09, 0.07), (0.07, 0.10)), chrome)
    lathe(x, y, 1.66, ((0.07, 0), (0.09, 0.03), (0.09, 0.08), (0.03, 0.14), (0, 0.145)), chrome)
    mesh = bpy.data.meshes.new("pole")
    steps, rings = 192, 384
    verts = [(0.068 * math.cos(2 * math.pi * k / steps), 0.068 * math.sin(2 * math.pi * k / steps), 0.88 * i / rings) for i in range(rings + 1) for k in range(steps)]
    faces = [(i * steps + k, i * steps + (k + 1) % steps, (i + 1) * steps + (k + 1) % steps, (i + 1) * steps + k) for i in range(rings) for k in range(steps)]
    mesh.from_pydata(verts, [], faces)

    for band in bands:
        mesh.materials.append(band)

    for i, face in enumerate(mesh.polygons):
        face.material_index = int(((i % steps) / steps * 4 + (i // steps) / rings * 8) % 4)
        face.use_smooth = True

    item = bpy.data.objects.new("pole", mesh)
    item.location = (x, y, 0.79)
    bpy.context.collection.objects.link(item)


def books(papers):
    random.seed(21)
    wall = node_material("cream", (206, 186, 150), 0.85, bump=0.12, scale=60, vary=0.06)
    floor = timber("floor", (112, 76, 48), "y", 0.4)
    wood = timber("case", (112, 70, 42), "z")
    enamel = node_material("enamel", (128, 40, 28), 0.25, coat=0.6)
    front((104, 66, 40), timber("kick", (92, 58, 36), "x"))
    shell(2.8, wall, floor, timber("ceiling", (98, 66, 42), "y"))

    for low, high in (((-1.46, 2.50, 0), (-0.42, 2.78, 2.05)), ((-0.38, 2.50, 0), (0.62, 2.78, 2.05)), ((0.66, 2.50, 0), (1.46, 2.78, 2.05))):
        levels = shelves(low, high, 6, wood, wood)

        for a, b in zip(levels, levels[1:]):
            goods(low[0] + 0.05, high[0] - 0.05, 2.56, a, b - a - 0.02, SPINES, "book", 0.001)

    for x0, x1 in ((-0.30, 0.52), (0.62, 1.44)):
        box((x0, 1.30, 0), (x1, 1.85, 0.78), wood, 0.01)
        box((x0 - 0.03, 1.27, 0.78), (x1 + 0.03, 1.88, 0.81), wood, 0.006)

        for i in range(4):
            for k in range(random.randint(2, 6)):
                x = x0 + 0.03 + i * 0.2
                colour = random.choice(SPINES)
                box((x + random.uniform(0, 0.012), 1.36, 0.81 + k * 0.032), (x + 0.155, 1.60, 0.84 + k * 0.032), node_material(f"goods_{colour}", colour, 0.5), 0.003)

    for i in range(6):
        colour = SPINES[(i * 3) % len(SPINES)]
        x = 0.12 + i * 0.215
        item = box((x, 0.20, 0.72), (x + 0.16, 0.225, 0.95), node_material(f"goods_{colour}", colour, 0.45), 0.003)
        item.rotation_euler = (-0.22, 0, 0)
        cover = box((x + 0.03, 0.186, 0.84), (x + 0.13, 0.198, 0.91), node_material("title", (226, 202, 150), 0.5), 0)
        cover.rotation_euler = (-0.22, 0, 0)

    box((0.04, 0.10, 0.66), (1.44, 0.45, 0.70), wood, 0.004)

    for x in (-0.95, 0.1, 1.05):
        pendant(x, 1.50, 1.84, enamel, 24)

    lamp(0, 1.6, 2.36, 52, (2.6, 1.2), (1.0, 0.76, 0.48), aim=(0, 0, 0))


def store(papers):
    random.seed(33)
    wall = node_material("cream", (228, 224, 212), 0.8, vary=0.04, scale=40)
    floor = tiles("floor", (186, 180, 166), (0.3, 0.3), (132, 126, 116), 0.2, 0.05)
    floor.node_tree.nodes["Mapping"].inputs["Rotation"].default_value = (0, 0, 0)
    steel = node_material("rack", (214, 210, 200), 0.4, 0.3)
    red = node_material("red", (196, 58, 40), 0.3, coat=0.4)
    front(aluminium((150, 146, 138)), red, 0.40, slats=False)
    shell(2.9, wall, floor, wall)
    levels = shelves((-0.30, 2.55, 0), (1.46, 2.88, 1.95), 5, steel, wall)

    for a, b in zip(levels, levels[1:]):
        goods(-0.25, 1.42, 2.62, a, b - a - 0.02, PACK)

    levels = shelves((-0.02, 1.25, 0), (1.46, 1.62, 1.12), 3, steel, wall)

    for a, b in zip(levels, levels[1:]):
        goods(0.03, 1.42, 1.30, a, b - a - 0.02, PACK)

    goods(0.03, 1.42, 1.32, levels[-1], 0.22, PACK)
    dark = node_material("chiller", (54, 58, 60), 0.4)
    box((-1.46, 2.30, 0), (-0.36, 2.88, 2.0), dark, 0.01)
    box((-1.40, 2.285, 1.78), (-0.42, 2.31, 1.95), node_material("chiller_light", (214, 232, 236), 0.4, glow=5), 0)
    lamp(-0.9, 2.35, 1.72, 9, (0.9, 0.1), (0.9, 0.96, 1.0), aim=(0, 0, 0))

    for row in range(4):
        z = 0.28 + row * 0.36
        box((-1.40, 2.29, z - 0.02), (-0.42, 2.34, z), steel, 0)

        for i in range(11):
            colour = random.choice(PACK)
            bottle(-1.36 + i * 0.089, 2.29, z, node_material(f"drink_{colour}", colour, 0.15, coat=0.7), steel, 0.24, 0.035)

    goods(0.08, 1.40, 0.16, 0.46, 0.30, PACK)
    box((0.04, 0.10, 0.42), (1.44, 0.40, 0.46), steel, 0)
    lights((0.7, 1.9), 44, (1.0, 0.93, 0.82))


def greens(papers):
    random.seed(45)
    wall = node_material("cream", (214, 200, 170), 0.85, bump=0.12, scale=60, vary=0.06)
    floor = node_material("floor", (120, 112, 100), 0.7, bump=0.2, scale=30, vary=0.12)
    wood = timber("crate", (182, 134, 84), "x")
    post = timber("frame", (98, 64, 40), "z")
    beam = timber("frame", (98, 64, 40), "x")
    enamel = node_material("enamel", (36, 84, 96), 0.25, coat=0.6)

    for x in (-1.5, 1.42):
        box((x, -0.05, 0), (x + 0.08, 0.05, TALL), post)

    box((-1.42, -0.05, 2.30), (1.42, 0.05, TALL), beam)
    shell(2.8, wall, floor, timber("ceiling", (104, 70, 44), "y"))
    produce = ((206, 58, 40), (222, 128, 44), (120, 150, 60), (196, 158, 70), (92, 58, 92), (184, 44, 40), (226, 196, 120), (88, 126, 58))

    for row, (y, z) in enumerate(((0.18, 0.30), (0.62, 0.52), (1.06, 0.74), (1.50, 0.96))):
        for i in range(4):
            x = -1.38 + i * 0.70
            tilt = 0.10
            box((x, y, z), (x + 0.66, y + 0.02, z + 0.14), wood, 0.004)
            box((x, y + 0.38, z + tilt), (x + 0.66, y + 0.40, z + 0.14 + tilt), wood, 0.004)
            box((x, y, z - 0.02), (x + 0.02, y + 0.40, z + 0.17), wood, 0.004)
            box((x + 0.64, y, z - 0.02), (x + 0.66, y + 0.40, z + 0.17), wood, 0.004)
            box((x, y, z - 0.25), (x + 0.66, y + 0.40, z), wood, 0.004)
            colour = produce[(row * 3 + i * 5) % len(produce)]
            balls(x + 0.03, y + 0.03, x + 0.63, y + 0.37, z + 0.10, random.choice((0.036, 0.045, 0.055)), colour, 0.24)
            paper(papers / f"price_{(row + i) % 4}.png", x + 0.33, y - 0.012, z + 0.10, 0.13)

    levels = shelves((-1.46, 2.42, 1.15), (1.46, 2.78, 2.05), 2, wood)

    for i, z in enumerate(levels[:2]):
        for k in range(7):
            x = -1.26 + k * 0.42
            box((x - 0.18, 2.46, z), (x + 0.18, 2.74, z + 0.12), wood, 0.008)

            if (k + i) % 2:
                plant(x - 0.08, 2.58, z + 0.10, 0.20, stems=16)
                plant(x + 0.08, 2.58, z + 0.10, 0.20, stems=16)
            else:
                balls(x - 0.17, 2.47, x + 0.17, 2.73, z + 0.15, 0.05, produce[(i * 4 + k * 3) % len(produce)], 0.25)

    for x in (-0.95, 0.0, 0.95):
        pendant(x, 1.0, 1.98, enamel, 32)

    lamp(0, 1.3, 2.38, 62, (2.6, 1.4), (1.0, 0.80, 0.54), aim=(0, 0, 0))


def cafe(papers):
    random.seed(57)
    wall = node_material("cream", (196, 160, 116), 0.85, bump=0.12, scale=60, vary=0.08)
    floor = timber("floor", (92, 58, 36), "y", 0.35)
    wood = timber("panel", (112, 66, 38), "z", 0.4)
    top = timber("top", (146, 88, 50), "x", 0.25)
    brick = tiles("brick", (146, 78, 56), (0.21, 0.07), (150, 136, 118), 0.7, 0.22)
    next(n for n in brick.node_tree.nodes if n.type == "TEX_BRICK").offset = 0.5
    velvet = node_material("velvet", (140, 42, 32), 0.7, bump=0.05, scale=70)
    china = node_material("china", (238, 234, 224), 0.18, coat=0.5)
    brass = node_material("brass", (176, 134, 62), 0.3, 1.0)
    chrome = node_material("chrome", (214, 214, 212), 0.15, 1.0)
    glass = node_material("jar", (120, 70, 36), 0.1, coat=0.8)
    shade = node_material("shade", (226, 158, 84), 0.4, glow=2.2)
    front((92, 56, 34), brick, slats=False)
    shell(2.8, wall, floor, timber("ceiling", (80, 50, 32), "y"))
    box((-1.5, 2.78, 0), (1.5, 2.8, 1.05), wood, 0)
    box((-0.2, 2.10, 0), (1.5, 2.20, 1.0), wood, 0)
    box((-0.24, 2.0, 1.0), (1.5, 2.35, 1.05), top, 0.012)
    levels = shelves((-0.2, 2.58, 1.25), (1.46, 2.78, 2.0), 2, top, wood)

    for z in levels[:2]:
        for i in range(12):
            x = -0.10 + i * 0.132

            if i % 3 == 0:
                bottle(x, 2.68, z, glass, brass, 0.2, 0.045)
            else:
                lathe(x, 2.68, z, ((0.02, 0), (0.024, 0.01), (0.044, 0.05), (0.046, 0.075), (0.042, 0.075)), china)

    for x in (0.15, 0.55):
        lathe(x, 2.18, 1.05, ((0.06, 0), (0.06, 0.02), (0.012, 0.03), (0.012, 0.12), (0.055, 0.14), (0.075, 0.20), (0.055, 0.27), (0.03, 0.29), (0.05, 0.38), (0.05, 0.42)), glass, 40)

    box((0.95, 2.08, 1.05), (1.38, 2.34, 1.42), chrome, 0.02)

    for x in (0.42, 1.12):
        lathe(x, 1.05, 0, ((0.17, 0), (0.17, 0.02), (0.03, 0.05), (0.03, 0.70)), brass)
        lathe(x, 1.05, 0.70, ((0, 0), (0.30, 0), (0.31, 0.015), (0.30, 0.03), (0, 0.03)), top, 56)
        lathe(x - 0.08, 1.0, 0.73, ((0, 0), (0.07, 0.004), (0.075, 0.012)), china)
        lathe(x - 0.08, 1.0, 0.74, ((0.02, 0), (0.024, 0.01), (0.042, 0.05), (0.044, 0.07), (0.04, 0.07)), china)
        lathe(x + 0.14, 1.12, 0.73, ((0.05, 0), (0.05, 0.01), (0.008, 0.02), (0.008, 0.16)), brass)
        lathe(x + 0.14, 1.12, 0.87, ((0.10, 0), (0.05, 0.13), (0.04, 0.13)), shade)
        lamp(x + 0.14, 1.12, 0.93, 5, 0.05)

    for x in (0.05, 0.77, 1.42):
        box((x - 0.05, 0.84, 0.42), (x + 0.05, 1.30, 1.02), velvet, 0.04)
        box((x - 0.17, 0.84, 0.36), (x + 0.17, 1.30, 0.46), velvet, 0.03)

    box((-1.44, 1.6, 0.36), (-0.86, 2.7, 0.48), velvet, 0.04)
    box((-1.46, 1.6, 0.48), (-1.34, 2.7, 1.05), velvet, 0.04)

    for x in (-0.95, 0.42, 1.12):
        rod((x, 1.3, 1.78), (x, 1.3, TALL), 0.005, brass)
        lathe(x, 1.3, 1.56, ((0.15, 0), (0.14, 0.06), (0.08, 0.17), (0.02, 0.22), (0, 0.22)), shade, 48)
        lamp(x, 1.3, 1.50, 20, 0.08)

    lamp(0.6, 2.3, 2.36, 34, (1.8, 0.4), aim=(0, 0, 0))
    lamp(0, 1.1, 2.38, 26, (2.4, 1.0), aim=(0, 0, 0))


def flowers(papers):
    random.seed(69)
    wall = node_material("cream", (222, 212, 192), 0.85, bump=0.1, scale=60, vary=0.05)
    floor = tiles("floor", (138, 122, 104), (0.3, 0.3), (92, 84, 74), 0.4, 0.12)
    floor.node_tree.nodes["Mapping"].inputs["Rotation"].default_value = (0, 0, 0)
    wood = timber("panel", (160, 116, 74), "x")
    zinc = node_material("zinc", (156, 160, 158), 0.45, 0.8, bump=0.06, scale=30, vary=0.1)
    clay = node_material("clay", (170, 92, 62), 0.75, bump=0.1, scale=50, vary=0.12)
    enamel = node_material("enamel", (36, 84, 96), 0.25, coat=0.6)
    front((134, 96, 62), tiles("glazed", (44, 98, 112), (0.075, 0.075), (130, 134, 126), 0.12, 0.25), 0.40, slats=False)
    shell(2.6, wall, floor, wall)
    blooms = ((214, 72, 56), (240, 226, 214), (226, 150, 150), (222, 120, 60), (170, 60, 84), (244, 236, 226), (236, 190, 170))

    for step, (y, z) in enumerate(((0.45, 0.28), (0.95, 0.52), (1.50, 0.80))):
        box((-0.05, y, z - 0.04), (1.48, y + 0.42, z), wood, 0.006)
        box((-0.05, y + 0.02, 0), (1.48, y + 0.05, z - 0.04), wood, 0.004)

        for i in range(5):
            x = 0.12 + i * 0.30
            lathe(x, y + 0.2, z, ((0, 0), (0.075, 0), (0.105, 0.22), (0.11, 0.225), (0.10, 0.225)), zinc)
            plant(x, y + 0.2, z + 0.18, 0.30, blooms[(step * 3 + i * 2) % len(blooms)], 17)

    levels = shelves((-1.46, 2.25, 0.5), (1.46, 2.56, 2.05), 3, wood)

    for z in levels[:3]:
        for i in range(8):
            x = -1.28 + i * 0.36
            lathe(x, 2.40, z, ((0, 0), (0.06, 0), (0.085, 0.13), (0.09, 0.15), (0.08, 0.15)), clay)
            plant(x, 2.40, z + 0.12, 0.20, blooms[i % len(blooms)] if i % 3 == 0 else None, 11)

    for x in (-0.95, 0.1, 1.05):
        pendant(x, 1.2, 1.98, enamel, 28)

    lamp(0, 1.3, 2.38, 66, (2.6, 1.3), (1.0, 0.86, 0.66), aim=(0, 0, 0))


def tailor(papers):
    random.seed(81)
    steel = node_material("shutter", (116, 128, 130), 0.5, 0.25, bump=0.05, scale=24, vary=0.10)
    rail = node_material("rail", (78, 86, 88), 0.45, 0.4)
    kerb = node_material("kerb", (112, 108, 100), 0.8, bump=0.2, scale=30, vary=0.1)
    box((-1.6, 0.0, 0), (1.6, 0.10, 0.10), kerb, 0.006)

    for x in (-1.5, -0.03, 1.42):
        box((x, -0.06, 0.08), (x + 0.08, 0.04, TALL), rail, 0.006)

    for i in range(33):
        z = 0.12 + i * 0.077

        for x0, x1 in ((-1.42, -0.03), (0.05, 1.42)):
            box((x0, -0.012, z), (x1, 0.03, z + 0.066), steel, 0.012)
            box((x0, 0.012, z + 0.060), (x1, 0.03, z + 0.080), rail, 0)

    for x in (-0.72, 0.74):
        box((x - 0.12, -0.035, 0.32), (x + 0.12, -0.01, 0.37), rail, 0.01)

    lamp(-0.6, -2.4, 3.2, 95, (2.6, 1.2), (1.0, 0.95, 0.88), aim=(math.radians(52), 0, 0))


ROOMS = {"ramen": ramen, "barber": barber, "books": books, "store": store, "greens": greens, "cafe": cafe, "flowers": flowers, "tailor": tailor}


def shoot(target, samples):
    scene = bpy.context.scene
    camera = bpy.data.cameras.new("eye")
    item = bpy.data.objects.new("eye", camera)
    scene.collection.objects.link(item)
    scene.camera = item
    item.location = (0, -AWAY, EYE)
    item.rotation_euler = (math.pi / 2, 0, 0)
    camera.sensor_fit = "HORIZONTAL"
    camera.sensor_width = 36
    camera.lens = 36 * AWAY / WIDE
    camera.shift_y = (TALL / 2 - EYE) / WIDE

    world = bpy.data.worlds.new("day")
    scene.world = world
    world.use_nodes = True
    sky = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (0.75, 0.86, 1.0, 1)
    sky.inputs["Strength"].default_value = 0.8

    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x = 1536
    scene.render.resolution_y = round(1536 * TALL / WIDE)
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def main():
    papers, target, name, *rest = sys.argv[sys.argv.index("--") + 1:]
    reset()
    random.seed(7)
    ROOMS[name](Path(papers))
    shoot(Path(target) / f"{name}_room.png", int(rest[0]) if rest else 160)


main()
