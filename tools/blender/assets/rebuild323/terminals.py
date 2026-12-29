"""Reopen the fitted lift study and insert the selected terminal GLBs.
Run Blender with -P tools/blender/assets/rebuild323/terminals.py -- lift-fit
after fit_lift.py. The preview is in world space and never exported to the game.
"""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_lift import FIT, ROOT, LINE_X, Z, STATIONS, ROLLER, WIDTH, TIERS

for tier in TIERS:
    bpy.ops.wm.open_mainfile(filepath=str(FIT / f'lift{tier}.blend'), use_scripts=False)
    scene = bpy.context.scene
    cam = scene.camera
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'HIP'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == 'HIP' and 'RX 6600' in device.name
    assert any(d.use for d in prefs.devices)
    scene.cycles.device = 'GPU'
    # A neutral display plinth follows the measured foot heights. This is
    # deliberately independent of the playable terrain and collision mesh.
    profile = [(-23.,STATIONS[0]-10.08),(-7.,STATIONS[0]-10.08)]
    for i in range(1,5):
        profile.extend((Z[i]+delta,STATIONS[i]-ROLLER) for delta in (-1.6,1.6))
    profile.extend([(57.,STATIONS[-1]-10.81),(71.,STATIONS[-1]-10.81)])
    verts,faces=[],[]
    for z,h in profile:
        k=len(verts)
        verts.extend([(LINE_X+x,-z,height) for x,height in
                      [(-8.,-.03),(-8.,h-.0001),(8.,h-.0001),(8.,-.03)]])
        if k:
            faces.extend((k-4+i,k+i,k+i+1,k-3+i) for i in range(3))
    faces.extend([(0,1,2,3),(k+3,k+2,k+1,k)])
    mesh=bpy.data.meshes.new('Foot heights')
    mesh.from_pydata(verts,[],faces)
    deck=bpy.data.objects.new('Lift display plinth',mesh)
    scene.collection.objects.link(deck)
    mesh.materials.append(bpy.data.materials['Snow gray'])
    for method, key, z, h, yaw in [('mif','004',Z[0]-6,STATIONS[0]-10.08,3.14159265359),
                                   ('dfkit','039',Z[-1]+6,STATIONS[-1]-10.81,0)]:
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.import_scene.gltf(filepath=str(ROOT / method / (key+tier+'.glb')), import_pack_images=True)
        obj, = (o for o in bpy.context.selected_objects if o.type == 'MESH')
        obj.name = 'Terminal '+key
        obj.rotation_mode = 'XYZ'
        obj.rotation_euler = (0,0,yaw)
        obj.location = (LINE_X,-z,h)
    def shot(tag, ctr, direction, width, ratio=.55):
        aim = Vector(ctr)
        cam.location = aim + Vector(direction).normalized()*max(width*1.6,7.)
        cam.rotation_euler = (aim-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale = width
        scene.render.resolution_x = 1680 if tag == 'both' else 1050
        scene.render.resolution_y = round(scene.render.resolution_x*ratio)
        scene.render.filepath = str(FIT / ('terminal-'+tag+tier+'.png'))
        bpy.ops.render.render(write_still=True)
    if tier == '-high':
        shot('both',(LINE_X,-24.5,9.9),(1,-.15,.24),97,.38)
    shot('base',(LINE_X+WIDTH,-Z[0]+.24,STATIONS[0]-.08),(1,-.42,.26),1.63,.58)
    shot('top',(LINE_X+WIDTH,-Z[-1]-.36,STATIONS[-1]-.08),(1,.32,.25),1.68,.58)
    bpy.ops.wm.save_as_mainfile(filepath=str(FIT / f'assembled{tier}.blend'),compress=True)
