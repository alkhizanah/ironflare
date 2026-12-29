"""Isolated Blender comparison. Run from the repository root with -- METHOD 001 [001-medium 001-high].
The original prop envelope fixes every camera, including the game baseline.
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(os.environ.get("IRONFLARE_REVIEW", Path.home() / "ssd/ironflare/rebuild323"))
SPECS = json.loads((ROOT / "spec.json").read_text())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_cameras import ANGLES, CUSTOM

METHOD, *NAMES = sys.argv[sys.argv.index("--") + 1:]
FOLDER = ROOT / METHOD


def inventory(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    triangles = 0
    for instance in graph.object_instances:
        obj = instance.object
        if obj.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT') or obj.hide_render:
            continue
        mesh = obj.to_mesh()
        triangles += sum(len(poly.vertices) - 2 for poly in mesh.polygons)
        points.extend(tuple(instance.matrix_world @ v.co) for v in mesh.vertices)
        obj.to_mesh_clear()
    if not points:
        raise ValueError('Empty model')
    return dict(triangles=triangles, lo=list(map(min, zip(*points))), hi=list(map(max, zip(*points))))


def setup(scene, stem):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    if os.environ.get('IF_HIP') == '1':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'HIP'
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == 'HIP' and 'RX 6600' in device.name
            if device.use:
                print('Using', device.name, flush=True)
                scene.cycles.device = 'GPU'
    scene.cycles.samples = int(os.environ.get('IF_SAMPLES', 8))
    scene.cycles.use_denoising = True
    if scene.cycles.device == 'GPU':
        # Reuse the scene between camera angles. Prefiltering the low-sample
        # auxiliary passes was more expensive than tracing a cleaner image.
        scene.render.use_persistent_data = True
        scene.cycles.samples = max(32, scene.cycles.samples)
        scene.cycles.denoising_quality = 'FAST'
        scene.cycles.denoising_prefilter = 'NONE'
        scene.cycles.denoising_input_passes = 'RGB_ALBEDO'
        # The hundreds of retained studio angles are lossless PNGs. Level
        # 10 produced uncompressed scanlines even on the blank backdrops.
        scene.render.image_settings.compression = 60
    scene.cycles.max_bounces = 3
    scene.cycles.transparent_max_bounces = 16
    scene.render.use_sequencer = scene.render.use_compositing = False
    scene.render.film_transparent = scene.render.use_border = False
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = int(os.environ.get('IF_WIDTH', 840))
    scene.render.resolution_y = round(scene.render.resolution_x * .8)
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .14
    if stem in ('059', '064', '065', '074', '076'):
        # Match saturated safety paint under the same studio lights.
        # AgX desaturates even the diffuse midtones of this bright enamel.
        # Use the same display transform for the original and all 12 studies.
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = -.5
    scene.view_settings.gamma = 1
    for obj in list(scene.objects):
        if obj.type in ('CAMERA', 'LIGHT'):
            bpy.data.objects.remove(obj, do_unlink=True)
    scene.world = bpy.data.worlds.new('Winter fill')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.78, .86, 1., 1.)
    bg.inputs['Strength'].default_value = 1.04
    sun = bpy.data.objects.new('Day', bpy.data.lights.new('Day', 'SUN'))
    scene.collection.objects.link(sun)
    sun.data.energy = 3.15
    sun.data.angle = .24
    sun.data.color = (1., .931, .846)
    sun.rotation_euler = Vector((.72, .45, -.92)).to_track_quat('-Z', 'Y').to_euler()
    # The thin leading edge of the snow bank casts a false black line if
    # suspended above the floor. Keep a tiny clearance to avoid z-fighting.
    # The rack's origin is buried 2 cm below its feet. Set the studio
    # surface at the actual sole height without moving any vertices.
    floor_z = SPECS[stem]['lo'][2] - .00005 if stem in ('005','007','012','015','021','034','038','060','068') else -.006
    if stem == '032':
        # The origin is at sheave height. The entire suspended span sags
        # below it. Keep floor shadows away from both cables.
        floor_z = -4
    # The 58 m tower needs over 1.1 km of floor at a 3 degree pitch.
    # Its shallow elevation otherwise shows the edge through the lattice.
    floor_width = 3400 if stem == '053' else 1500
    bpy.ops.mesh.primitive_plane_add(size=floor_width, location=(0, 0, floor_z))
    floor = bpy.data.materials.new('Snow gray')
    floor.diffuse_color = (.43, .46, .51, 1)
    bpy.context.object.data.materials.append(floor)
    cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Lens'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.clip_end = 3200 if stem == "053" else 1200
    return cam


def render(name):
    stem, _, tier = name.partition('-')
    spec = SPECS[stem]
    limit = int(spec['cap'] * {'': 1, 'low': 1, 'medium': 1.5, 'high': 2}[tier])
    path = FOLDER / (name + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    stats = inventory(scene)
    stats.update(cap=limit, asset=spec['asset'])
    print('MEASURED', stats, flush=True)
    (FOLDER / (name + '.stats.json')).write_text(json.dumps(stats, indent=2))
    if stats['triangles'] > limit:
        raise ValueError(f"{name} exceeds {limit} triangles")
    cam = setup(scene, stem)
    low, high = Vector(spec['lo']), Vector(spec['hi'])
    if stem not in ('032','068'):
        low.z = max(0., low.z)
    center = (low + high) / 2
    w, d, h = high - low
    for tag in os.getenv('IF_VIEWS', 'front,rear').split(','):
        yaw, tilt = map(math.radians, CUSTOM.get(stem, {}).get(tag, ANGLES[tag]))
        direction = Vector((math.sin(yaw)*math.cos(tilt), -math.cos(yaw)*math.cos(tilt), math.sin(tilt)))
        elevation = tag in ('entry','back','left','right') or tilt > 1.56
        cam.data.type = 'ORTHO' if elevation else 'PERSP'
        cam.data.lens = 67
        span = abs(math.cos(yaw))*w + abs(math.sin(yaw))*d
        depth = abs(math.sin(yaw))*w + abs(math.cos(yaw))*d
        cam.data.ortho_scale = max(1.25*(h*math.cos(tilt)+depth*math.sin(tilt)), span)*1.12
        if stem == '001':  # Existing baseline framing.
            cam.data.ortho_scale = max(1.25*h, d if tag in ('left','right') else w)*1.12
        distance = max(math.hypot(w, d), h*1.25) * (2.48 if stem == '001' else 2.35)
        if elevation and tilt > 0:
            # A shallow parallel view can start *below* the floor along
            # the lower edge. Back the near plane up along the same ray.
            # This keeps the orthographic projection and scale unchanged.
            bottom = .4 * cam.data.ortho_scale * math.cos(tilt)
            distance = max(distance, (bottom - h / 2) / math.sin(tilt) + .15)
            cam.data.clip_end = max(cam.data.clip_end, distance + 2 * max(w,d,h))
        if stem == '213':
            distance *= 1.18
        if stem in ('009', '010', '013', '025', '034', '037', '044'):
            distance *= 1.15
        if stem == '038' and tag in ('entry', 'back'):
            # Look over the bow so all five deck boards are visible.
            cam.data.type = 'PERSP'
            cam.data.lens = 99
            distance = 2.67
        if (stem in ('037','039') or int(stem) >= 51) and not elevation:
            # Frame the same original envelope for all comparison renders.
            # A narrow, upright or very deep prop can cross the lower edge
            # of the perspective frame even when its centre fits.
            right = Vector((math.cos(yaw), math.sin(yaw), 0))
            up = direction.cross(right)
            tan_half = cam.data.sensor_width / (2 * cam.data.lens)
            for x in (-w/2, w/2):
                for y in (-d/2, d/2):
                    for z in (-h/2, h/2):
                        corner = Vector((x,y,z))
                        projected = max(abs(corner.dot(right)), 1.25*abs(corner.dot(up)))
                        distance = max(distance, corner.dot(direction) + 1.07*projected/tan_half)
        if stem == '004' and tag == 'entry':
            # A level orthographic view collapses the cable wheel to a line.
            # Keep the same eye height and framing for every comparison.
            cam.data.type = 'PERSP'
            distance = max(w, 1.25*h)*2.46
            tilt = math.asin((1.6-center.z)/distance)
            direction = Vector((0., -math.cos(tilt), math.sin(tilt)))
        if stem == '032' and tag in ('entry', 'back'):
            # Look along the haul line like the two end-on photographs.
            # Parallel projection hides the sag and the sleeve profiles.
            cam.data.type = 'PERSP'
            cam.data.lens = 42
            cam.location = (0, -10.4 if tag == 'entry' else 10.4, 5.3)
            tilt = (math.atan2(5.3, 10.4 - d/2) + math.atan2(5.3, 10.4 + d/2)) / 2
        else:
            cam.location = center + direction * distance
        # Retain the chosen heading even at the pole, where track-to has no
        # defined up vector. The tow handle must point right in plan view.
        cam.rotation_euler = (math.pi / 2 - tilt, 0., yaw)
        scene.render.filepath = str(FOLDER / (name + '-' + tag + '.png'))
        bpy.ops.render.render(write_still=True)


for arg in NAMES:
    render(arg)
