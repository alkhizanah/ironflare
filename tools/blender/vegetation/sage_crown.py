"""Final Blender shaping pass on the 52-face silver_sage export.

blender -b --factory-startup --threads 1 --python-exit-code 1 \
    -P tools/blender/vegetation/sage_crown.py -- SOURCE_GLB STAGING_DIRECTORY

Save an editable Blender plant and publish only packed positions and custom
normals into the staged GLB. The shoot bases also drive the near LOD branches
in src/client/understory.zig. Keep the wood face order and narrow UVs intact.
"""
import json
from math import radians, sin, cos
from pathlib import Path
import shutil
import struct
import sys

import bmesh
import bpy
from mathutils import Vector

# Four scaffold branches with independent crotches and two pairs of shoots.
# The fifth shoot grows on older wood below the fork. Units are millimetres,
# in game XYZ (Y up). The last two fields of each spray are span and yaw.
BOUGHS = (
    ((-33, -33, -21), (-66, 49, -35),
     ((-132, 83, -63), (-318, 283, -92, 170, 69), (-221, 321, 19, 154, -24)),
     ((-90, 121, -64), (-121, 427, -149, 195, -153), (-178, 323, -174, 147, -48)),
     (-206, 191, 37, 165, 40)),
    ((-6, -33, -10), (23, 70, -2),
     ((111, 108, 38), (304, 381, 45, 210, 108), (329, 259, 93, 175, -47)),
     ((42, 140, -27), (123, 476, -7, 223, 46), (213, 424, -74, 196, 149)),
     (188, 272, -114, 187, 76)),
    ((-30, -33, 15), (-49, 42, 49),
     ((-112, 80, 85), (-253, 193, 140, 156, -120), (-98, 305, 154, 189, 24)),
     ((26, 101, 68), (156, 387, 169, 195, -18), (235, 306, 149, 182, 125)),
     (104, 216, 104, 168, -39)),
    ((-4, -33, -27), (15, 42, -61),
     ((100, 118, -87), (296, 313, -165, 179, 65), (203, 399, -162, 176, -135)),
     ((-41, 89, -114), (-168, 222, -223, 156, -41), (35, 377, -172, 199, 167)),
     (-70, 202, -156, 137, 6)),
)


def unpack(src):
    raw = bytearray(src.read_bytes())
    size, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20 + size])
    prim, = doc['meshes'][0]['primitives']
    assert doc['materials'][prim['material']]['name'] == 'plants'

    def field(name, kind, count, stride):
        acc = doc['accessors'][prim['indices'] if name == 'indices' else prim['attributes'][name]]
        view = doc['bufferViews'][acc['bufferView']]
        assert (acc['componentType'], acc['count'], view.get('byteStride', stride)) == (kind, count, stride)
        start = 28 + size + view.get('byteOffset', 0) + acc.get('byteOffset', 0)
        return memoryview(raw)[start:start + stride * count]

    position = field('POSITION', 5122, 116, 8)
    normal = field('NORMAL', 5120, 116, 4)
    tex = field('TEXCOORD_0', 5123, 116, 4)
    tris = list(struct.iter_unpack('<3H', field('indices', 5123, 156, 2)))
    scale = doc['nodes'][0]['scale']
    assert scale[0] == scale[1] == scale[2]
    pts = [Vector(p) for p in struct.iter_unpack('<3hxx', position)]
    uv = [(u / 65535, v / 65535) for u, v in struct.iter_unpack('<2H', tex)]
    return raw, position, normal, tris, scale[0], pts, uv


def blender(p):
    return Vector((p[0], -p[2], p[1]))


def game(p):
    return Vector((p[0], p[2], -p[1]))


def shape(mesh, uv, verts):
    # Work on the actual Blender split mesh. Each branch has its own UV
    # island. Edits within that island leave the painted alpha and AO intact.
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    up = Vector((0, 1, 0))
    smooth = {}
    tags = {}

    def put(index, point, n, tag):
        assert index not in smooth
        bm.verts[index].co = blender(point * .001)
        smooth[index] = blender(n.normalized())
        tags.setdefault(tag, []).append(index)

    def wood(face, foot, fork, girth, yaw, tag):
        tri = [v.index for v in bm.faces[face].verts]
        assert max(uv[i][0] for i in tri) - min(uv[i][0] for i in tri) < .02
        tang = (fork - foot).normalized()
        side = tang.cross(Vector((cos(yaw), 0, sin(yaw)))).normalized()
        for index, s in zip(tri, (-1, 1, 0)):
            p = foot + side * (s * girth) if s else fork
            put(index, p, .76 * up + side * (.57*s) + .28 * tang, tag)

    def spray(face, foot, end, tag):
        a, b, c = [v.index for v in bm.faces[face].verts]
        x, y, d = [v.index for v in bm.faces[face + 1].verts]
        assert (x, y) == (a, c) and abs(uv[a][0] - uv[b][0]) > .15
        tip = Vector(end[:3])
        yaw = radians(end[4])
        along = (tip - foot).normalized()
        across = Vector((cos(yaw), 0, sin(yaw)))
        side = (across - along * across.dot(along)).normalized()
        # Slight twist along the blade keeps low opposing sprays from
        # disappearing together. Seat the twig within the older wood.
        base = (side + along.cross(side) * (.23 if face % 2 else -.29)).normalized()
        for i, center, axis, s in ((a, foot, base, -.355), (b, foot, base, .355),
                                   (c, tip, side, .5), (d, tip, side, -.5)):
            p = center + axis * (s * end[3])
            radial = Vector((p.x, 0, p.z)).normalized()
            put(i, p, up * (.94 if i in (c, d) else .73) + .47 * radial + .22 * axis * s, tag)

    for i, (start, elbow, left, right, low) in enumerate(BOUGHS):
        start, elbow = Vector(start), Vector(elbow)
        yaw = .43 + i * 2.4
        j = i * 13
        tag = f'Bough {i + 1}'
        wood(j, start, start.lerp(elbow, 1.45), 16 - i % 2, yaw, tag)
        for k, (tip, leader, side) in enumerate((left, right)):
            first = j + 1 + k * 5
            tip = Vector(tip)
            wood(first, elbow, elbow.lerp(tip, 1.26), 8.8, yaw + (-.66 if k else .76), tag)
            spray(first + 1, elbow.lerp(tip, .964), leader, tag)
            spray(first + 3, elbow.lerp(tip, .58), side, tag)
        spray(j + 11, start.lerp(elbow, .51), low, tag)

    assert len(smooth) == len(bm.verts)
    # Fit only once in local space. Keep the planting socket, bounds, and
    # original scale used by the compressed position stream.
    extent = lambda rows: [(min(r[k] for r in rows), max(r[k] for r in rows)) for k in range(3)]
    old = extent(verts)
    new = extent([v.co for v in bm.verts])
    for v in bm.verts:
        for k, ((lo, hi), (a, b)) in enumerate(zip(old, new)):
            v.co[k] = lo + (v.co[k] - a) * (hi - lo) / (b - a)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    return [smooth[i] for i in range(len(smooth))], tags


def main(source, dest):
    assert source.resolve() != (dest / 'sage.glb').resolve()
    raw, pos, norm, tris, scale, points, uv = unpack(source)
    verts = [blender(p * scale) for p in points]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new('Silver sage, 52 triangles')
    mesh.from_pydata(verts, [], tris)
    obj = bpy.data.objects.new('Frontier sage', mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    normals, tags = shape(mesh, uv, verts)
    assert not mesh.validate() and [tuple(f.vertices) for f in mesh.polygons] == tris
    for name, indices in tags.items():
        obj.vertex_groups.new(name=name).add(indices, 1.0, 'REPLACE')
    mesh.shade_smooth()
    mesh.normals_split_custom_set_from_vertices(normals)
    chart = mesh.uv_layers.new(name='Runtime sage sheet')
    for loop in mesh.loops:
        u, v = uv[loop.vertex_index]
        chart.data[loop.index].uv = (u * 256/96, 1 - (v - .25)*320/128)
    # Pack the existing game atlas for a self-contained editable source.
    mat = bpy.data.materials.new('Silver sage')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(source.parents[2]/'textures/frontier_sage.png'))
    tex.image.pack()
    tex.location = (-470, 200)
    shader = nodes.get('Principled BSDF')
    links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    links.new(tex.outputs['Alpha'], shader.inputs['Alpha'])
    shader.inputs['Roughness'].default_value = .91
    mesh.materials.append(mat)
    for i, vert in enumerate(mesh.vertices):
        struct.pack_into('<3h', pos, 8*i, *(round(c / scale) for c in game(vert.co)))
        struct.pack_into('<3b', norm, 4*i, *(round(c * 127) for c in game(normals[i])))
    new = list(struct.iter_unpack('<3hxx', pos))
    for k in range(3):
        for fn in (min, max):
            assert fn(p[k] for p in new) == fn(p[k] for p in points)
    dest.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / 'sage.blend'), compress=True)
    (dest / 'sage.glb').write_bytes(raw)
    shutil.copyfile(source.with_suffix('.ao'), dest / 'sage.ao')
    print('Sage:', len(mesh.vertices), 'vertices,', len(tris), 'triangles,', len(raw), 'bytes')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    main(*[Path(a).resolve() for a in args])
