"""Build Ironflare's Battle Tank and Strela-1 from their licensed Sketchfab glTF exports."""
from pathlib import Path
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import msimp
import tank_hull

source = Path(os.environ["GROUND_VEHICLE_SOURCE"])
output = Path(os.environ["GROUND_VEHICLE_OUT"])
presets = {
    "battle_tank": {
        "hull": (23600, 11100, 3650),
        "turret": (4700, 2330, 1030),
        "weapon": (1440, 1330, 610),
    },
    "strela": {
        "hull": (16600, 8920, 3550),
        "turret": (1696, 1080, 410),
        "weapon": (5700, 3330, 1260),
        "wheel": (638, 345, 110),
    },
}
lod_names = (".pc", "", ".lod2")


def hardpoints():
    tank_center = Vector((2.363, 0, -1.401))
    tank = Matrix.Scale(7.5 / 9.578, 4) @ Matrix.Rotation(-math.pi / 2, 4, 'Z') @ Matrix.Translation(-tank_center)
    tank_turret = tank @ Vector((2.027, 0, 0.689))
    tank_barrel = tank @ Vector((4.064, 0, 1.376))
    hull_center = Vector((0.039, 0.0235, 0.234))
    strela = Matrix.Scale(6.4 / 19.485, 4) @ Matrix.Translation(-hull_center)
    yaw = Matrix.Rotation(-math.atan2(0.676513, 0.736431), 4, 'Z')
    strela_turret = strela @ Vector((0, 0, 7.0))
    strela_launcher = strela @ yaw @ Vector((-2.374076, 1.593765, 10.168097))
    wheel = strela @ Vector((3.510149, -4.878408, 2.101447))
    return tank, tank_turret, tank_barrel, strela, yaw, strela_turret, strela_launcher, wheel


def rotate_about(pivot, transform):
    return Matrix.Translation(pivot) @ transform @ Matrix.Translation(-pivot)


def prepare(kind):
    folder = "battle-tank" if kind == "battle_tank" else "strela"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source / folder / "scene.gltf"))
    tank, tank_turret, tank_barrel, strela, yaw, strela_turret, strela_launcher, wheel = hardpoints()
    groups = {part: [] for part in presets[kind]}
    for obj in list(bpy.context.scene.objects):
        if obj.type != 'MESH':
            continue
        parent = obj.parent.name
        if kind == "battle_tank":
            if parent in {'tank_low.022', 'tank_low.002', 'tank_low.003', 'tank_low.021', 'tank_low.023'}:
                part = 'weapon'
                pivot = tank_barrel
                level = rotate_about(Vector((4.064, 0, 1.376)), Matrix.Rotation(0.11569, 4, 'Y'))
                matrix = tank @ level
            elif obj.data.materials[0].name == 'Material':
                part, pivot, matrix = 'turret', tank_turret, tank
            else:
                part, pivot, matrix = 'hull', Vector(), tank
        else:
            if parent == 'Wheel_01_11':
                part, pivot, matrix = 'wheel', wheel, strela
            elif parent.startswith(('Wheel_', '9M37_')):
                bpy.data.objects.remove(obj, do_unlink=True)
                continue
            elif parent.startswith(('Tower', 'Radar_Cap', 'Crutch')):
                part, pivot, matrix = 'turret', strela_turret, strela @ yaw
            elif parent.startswith('Launcher'):
                part, pivot = 'weapon', strela_launcher
                level = rotate_about(strela_launcher, Matrix.Rotation(-0.04983, 4, 'X'))
                matrix = level @ strela @ yaw
            else:
                part, pivot, matrix = 'hull', Vector(), strela
        obj.data = obj.data.copy()
        obj.data.transform(Matrix.Translation(-pivot) @ matrix @ obj.matrix_world)
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        groups[part].append(obj)
    for image in bpy.data.images:
        width, height = image.size
        if not width or not height:
            continue
        image_limit = 1536 if "baseColor" in image.name else 1024
        scale = min(1, image_limit / max(width, height))
        if scale < 1:
            image.scale(max(1, round(width * scale)), max(1, round(height * scale)))
            # Pack the scaled pixels so glTF does not copy the unscaled PNG.
            image.pack()
    return groups


def join(objects, part):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = part
    # Imported copies from different object nodes can share the same material.
    used = list(obj.data.materials)
    unique = list(dict.fromkeys(used))
    if len(used) != len(unique):
        mat_indices = [unique.index(material) for material in used]
        polygons = list(obj.data.polygons)
        assignments = [mat_indices[poly.material_index] for poly in polygons]
        obj.data.materials.clear()
        for material in unique:
            obj.data.materials.append(material)
        for poly, index in zip(polygons, assignments, strict=True):
            poly.material_index = index
    return obj


def export(kind, folder, lod):
    objects = prepare(kind)
    total = 0
    for part, budgets in presets[kind].items():
        obj = join(objects[part], part)
        obj.data.calc_loop_triangles()
        if kind == 'battle_tank' and part == 'hull':
            tank_hull.rebuild(obj, source / 'battle-tank', lod)
            obj.data.calc_loop_triangles()
        elif len(obj.data.loop_triangles) > budgets[lod]:
            msimp.reduce(obj, [{
                'name': part, 'tris': budgets[lod], 'error': (0.08, 0.33, 0.75)[lod],
                'options': msimp.PERMISSIVE | msimp.PRUNE, 'protect': False,
            }], uv_weight=5, nrm_weight=0.45)
            obj.data.validate(verbose=False, clean_customdata=False)
            obj.data.calc_loop_triangles()
        amount = len(obj.data.loop_triangles)
        total += amount * (4 if part == 'wheel' else 1)
        # Only the mobile hull, and the tank's turret, own texture data.
        own_textures = lod == 1 and (part == 'hull' or kind == 'battle_tank' and part == 'turret')
        bpy.ops.export_scene.gltf(
            filepath=str(folder / f'{part}{lod_names[lod]}.glb'), use_selection=True,
            export_format='GLB', export_animations=False,
            export_image_format='AUTO' if own_textures else 'NONE',
        )
    limit = (30000, 15000, 6500)[lod]
    print('VEHICLE', kind, lod, total, flush=True)
    assert total <= limit, (kind, lod, total, limit)


def portrait(kind, target):
    parts = prepare(kind)
    _, tank_turret, tank_barrel, _, _, strela_turret, strela_launcher, wheel = hardpoints()
    pivots = ({'turret': tank_turret, 'weapon': tank_barrel} if kind == 'battle_tank' else
              {'turret': strela_turret, 'weapon': strela_launcher, 'wheel': wheel})
    for part, objects in parts.items():
        for obj in objects:
            obj.location = pivots.get(part, Vector())
            if part == 'wheel':
                for side, rear in ((1, True), (-1, False), (-1, True)):
                    instance = obj.copy()
                    bpy.context.scene.collection.objects.link(instance)
                    instance.location = Vector((wheel.x * side, 1.882 if rear else wheel.y, wheel.z))
                    if side < 0:
                        instance.rotation_euler.z = math.pi

    for material in bpy.data.materials:
        if not material.use_nodes:
            continue
        for node in material.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image and 'basecolor' in node.image.name.casefold():
                material.node_tree.nodes.active = node
                break

    scene = bpy.context.scene
    camera = bpy.data.cameras.new("Armor portrait")
    eye = bpy.data.objects.new("Armor portrait", camera)
    scene.collection.objects.link(eye)
    eye.location = (9.2, -14.5, 6.7)
    focus = Vector((0, -0.7 if kind == 'battle_tank' else 0, 1.6))
    eye.rotation_euler = (focus - eye.location).to_track_quat('-Z', 'Y').to_euler()
    camera.type = 'ORTHO'
    camera.ortho_scale = 12.6 if kind == 'battle_tank' else 9.6
    scene.camera = eye
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.film_transparent = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 384
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'Standard'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.studio_light = 'paint.sl'
    scene.display.shading.color_type = 'TEXTURE'
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


if os.environ.get("GROUND_VEHICLE_PORTRAITS"):
    for kind in presets:
        portrait(kind, output / f"{kind}.png")
else:
    for kind in presets:
        folder = output / kind
        folder.mkdir(parents=True, exist_ok=True)
        for lod in range(3):
            export(kind, folder, lod)
