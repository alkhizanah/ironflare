"""Packed material definitions shared by the Studio construction props."""
from pathlib import Path
import os

cache = Path(os.environ['TMPDIR']) / (spec['asset'].split('/')[-1] + '_studio')
features = {}
FULL = [(0.002,0.002),(0.998,0.002),(0.998,0.998),(0.002,0.998)]

def texture(key):
    mat = bpy.data.materials.new(spec['asset'].split('/')[-1]+' · '+key)
    mat.use_nodes = True
    mat.use_backface_culling = True
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.location = -490, 220
    img = bpy.data.images.load(str(cache / (key + '.png')))
    tex.image = img
    img.pack()
    p = mat.node_tree.nodes['Principled BSDF']
    rough, metal = features.get(key, (.83,0.))
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Specular IOR Level'].default_value = .13
    mat.node_tree.links.new(tex.outputs['Color'], p.inputs['Base Color'])
    if img.channels == 4 and key in ('Fines','Dust'):
        gate = mat.node_tree.nodes.new('ShaderNodeMath')
        gate.operation = 'GREATER_THAN'
        gate.inputs[1].default_value = .4
        gate.location = -255, -165
        mat.node_tree.links.new(tex.outputs['Alpha'], gate.inputs[0])
        mat.node_tree.links.new(gate.outputs[0], p.inputs['Alpha'])
    return mat


def tris():
    return sum(len(f)-2 for f in faces)


def cross_section(w, h, b=0):
    w, h = w*.5, h*.5
    if not b:
        return [(-w,-h),(w,-h),(w,h),(-w,h)]
    return [(-w+b,-h),(w-b,-h),(w,-h+b),(w,h-b),(w-b,h),(-w+b,h),(-w,h-b),(-w,-h+b)]
