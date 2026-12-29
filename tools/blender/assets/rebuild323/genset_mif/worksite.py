"""Mesh, material and packing helpers for the three site props, 059–061."""

import bpy
from mathutils import Vector as V
from pathlib import Path
import json
import os
import sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))


def reset(stem):
    global name, tier, points, cache, faces, corners, flags, slots, mats, folder
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory=os.environ["TMPDIR"]
    name=stem
    tier=["", "-medium", "-high"].index(stem[3:])
    folder=Path(os.environ["TMPDIR"])/("mif-site"+stem[:3])
    points,cache,faces,corners,flags,slots,mats=[],{},[],[],[],[],{}
    return tier


def material(key, rough=.8, metal=0., mask=False):
    m=bpy.data.materials.new(SPEC[name[:3]]["asset"].split("/")[-1]+" | "+key)
    m.use_nodes=True
    t=m.node_tree
    img=t.nodes.new("ShaderNodeTexImage")
    img.location=(-420,240)
    img.image=bpy.data.images.load(str(folder/(key+(".png" if mask else ".jpg"))))
    img.image.pack()
    bs=t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Specular IOR Level"].default_value=.035 if key=="Enamel" else .17
    t.links.new(img.outputs["Color"],bs.inputs["Base Color"])
    if mask:
        m.surface_render_method='DITHERED'
        alpha=t.nodes.new('ShaderNodeMath')
        alpha.operation='GREATER_THAN'
        alpha.inputs[1].default_value=.50
        alpha.location=(-190,-70)
        t.links.new(img.outputs['Alpha'],alpha.inputs[0])
        t.links.new(alpha.outputs[0],bs.inputs['Alpha'])
    return m.name


def face(vertices, mat, normal=None, uv=None, smooth=False):
    p=list(map(V,vertices))
    n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
    assert n.length>.5, p
    if uv is None:
        u=(p[1]-p[0]).normalized()
        v=n.cross(u)
        uv=[(x.dot(u),x.dot(v)) for x in p]
        a,b=map(min,zip(*uv))
        c,d=map(max,zip(*uv))
        uv=[(.01+.98*(x-a)/(c-a),.01+.98*(y-b)/(d-b)) for x,y in uv]
    if normal is not None and n.dot(normal)<0:
        p.reverse()
        uv=list(reversed(uv))
    row=[]
    for v in p:
        k=tuple(v)
        if k not in cache:
            cache[k]=len(points)
            points.append(k)
        row.append(cache[k])
    faces.append(row)
    slots.append(mats.setdefault(mat,len(mats)))
    corners.append(uv)
    flags.append(smooth)


def count():
    return sum(len(f)-2 for f in faces)


def export(options):
    spec=SPEC[name[:3]]
    cap=int(spec['cap']*(1+.5*tier))
    print(name, count(), cap, list(mats))
    assert count()<=cap, count()
    for fn,bound in ((min,'lo'),(max,'hi')):
        actual=V(list(map(fn,zip(*points))))
        print(bound,actual)
        assert (actual-V(spec[bound])).length<.0001,actual
    result=op_create_mesh({
        'name':spec['asset'].split('/')[-1].title(),
        'vertices':[list(v) for v in points], 'faces':faces, 'uvs':{'Surface':corners},
        'materials':[material(key,*options.get(key,())) for key in mats],
        'materialIndices':slots, 'smooth':flags})
    assert not result.get('zeroAreaFaces'),result
    mesh=bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==count()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
        export_image_format='AUTO',export_yup=True,export_animations=False)
