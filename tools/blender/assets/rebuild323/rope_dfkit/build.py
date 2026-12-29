"""DFKit Alpine rope. Run from repo root via run.sh 032 032-medium 032-high."""
import sys
sys.dont_write_bytecode = True
from math import pi, sin, cos
from random import Random
from pathlib import Path
import json
import bpy
from mathutils import Vector as V
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2]/'kit')]
import dfkit as k
from finish import material

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['032']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

# These local stations feed the existing fit() in src/client/alpinelift.zig.
# Retain its endpoints and 40 cm midspan sag. The two middle rings bracket
# the horizontal tangent. The longitudinal axis becomes -Z in the glTF.
END=6.01196
GAUGE=1.79869
RUN=(-END,-4.66,-3.31,-1.94,-.557,.557,1.94,3.31,4.66,END)


def height(y):
    return -.4 if abs(y)<.6 else .4*((y/END)**2-1)


def tube(xc, stations, segments, sleeve):
    stock=k.lathe('Swage' if sleeve else 'Haul',[(1,y) for y in stations],segments)
    data=stock.data
    base=len(coords)
    # Bend the kit's circular cross-sections normal to the measured wire.
    # Keep the crimp coaxial with its underlying polygonal span.
    shift=pi/2 if segments==7 else (.19 if segments==4 else .08)
    angles=[j*2*pi/segments+shift for j in range(segments)]
    rx,rz=(.04497,.0442) if sleeve else (.03139,.02815)
    sx=rx/max(abs(cos(a)) for a in angles)
    sz=rz/max(abs(sin(a)) for a in angles)
    run=RUN[1]-RUN[0]
    for v in data.vertices:
        i,j=divmod(v.index,segments)
        y=stations[i]
        if sleeve:
            slope=abs(height(RUN[1]))/run
            z=(abs(y)-END)*slope
            slope*=1 if y>0 else -1
        else:
            slope=.8*y/(END**2)
            z=height(y)
        normal=V((0,slope,-1)).normalized()
        coords.append(tuple(V((xc+sx*cos(angles[j]),y,z))+normal*(sz*sin(angles[j]))))
    for f in data.polygons:
        ids=list(f.vertices)
        polys.append([base+i for i in ids])
        cap=abs(f.normal.z)>.999
        colors.append('swage' if sleeve else ('ends' if cap else 'haul'))
        smooths.append(0 if cap else (.82 if sleeve else .99))
        wrap={0,segments-1} <= {i%segments for i in ids}
        for i in ids:
            a,b=divmod(i,segments)
            if cap:
                uv=(.5+.48*cos(angles[b]),.5+.48*sin(angles[b]))
            else:
                u=1 if wrap and b==0 else b/segments
                v=a if sleeve else (stations[a]+END)/.347
                uv=(u,v)
            uvs.append(uv)
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def construct():
    for sign in (-1,1):
        tube(sign*GAUGE,RUN,4+tier*2,False)
        for direction in (-1,1):
            y=direction*5.19495
            tube(sign*GAUGE,(y-.17981,y+.17981),(4,6,7)[tier],True)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['032', '032-medium', '032-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    construct()
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Rope')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Rope '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name='Surface').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/rope'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
