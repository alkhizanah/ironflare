"""Tamped alpine snow fort. Run from the repo with run.sh 018 018-medium 018-high."""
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
from finish import material, patch

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
spec = json.loads((ROOT/'spec.json').read_text())['018']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

# Stations are half a block apart along a 280 degree wall. At every other
# station a vertical seam crosses the face. Alternating courses start at the
# preceding block's midpoint, stepping inward from the two open ends.
FLOOR = -.06643
LEVELS = [FLOOR,.325,.683,1.035]
ANGLES = [-50,-28,-4,21,43,67,90,114,136,158,184,207,230]


def point(p):
    coords.append(tuple(p))
    return len(coords)-1


def face(indices,tex,blend):
    polys.append(indices)
    uvs.extend(tex)
    colors.append('powder')
    smooths.append(blend)


def station(i,j,inner,t):
    angle = (ANGLES[i]+1.46*sin(3.15*j+1.61*i+t*2.96))*pi/180
    if i in (j,12-j):
        # Tamping rounds the two exposed upper corners of each step.
        angle += (1 if i==j else -1)*.048*t**5
    def height(k):
        if k==0:
            return FLOOR
        uneven = .019*sin(i*2.41+k*2.2+inner*.78)+.012*cos(i*2.06+k*.73)
        return LEVELS[k]+uneven-.032*(k==3 and i%2==0)
    rng = Random(7007+41*i+j*197+int(inner)*292)
    z = (1-t)*height(j)+t*height(j+1)
    at_joint = (i-j)%2==0
    # The compressed first course flares into a continuous foot. Both sides of
    # every horizontal seam share the same geometry, including the hidden side.
    s = -1 if inner else 1
    size = (.925 if inner else 1.440)-.101*z
    size += .017*sin(i*4.8+j*.41+inner)+rng.uniform(-.009,.009)
    if at_joint:
        size -= .040*s
    if t==0 and not j:
        size += s*.061
    elif t==1:
        size -= s*(.074 if j==2 or i in (j,12-j) else .027)
    else:
        size += s*rng.uniform(.014,.031)
        z += rng.uniform(-.017,.017)
    x = size*cos(angle)
    y = (size-.157)*sin(angle)-.071-.064*max(0,sin(angle))
    return V((x,y,z))


def strip(j,inner,lower):
    # Take one revolution of dfkit's lathe, cut at the entry and deform its
    # paired quads into the jamb, inner surface and outer surface of the wall.
    count = 13-2*j
    ts = ((0,.82,1) if tier==1 or (not tier and j==2) else
          (0,.19,.81,1) if tier==2 else (0,1))
    stock = k.lathe('Packed course',[(1,t) for t in ts],segments=count)
    rows = []
    for r,t in enumerate(ts):
        row = {}
        for a in range(count):
            i = a+j
            v = stock.data.vertices[r*count+a]
            assert abs(v.co.z-t)<.0001
            row[i] = lower[i] if r==0 and lower else point(station(i,j,inner,t))
        rows.append(row)
    for f in stock.data.polygons:
        if len(f.vertices)!=4:
            continue
        ids = [divmod(v,count) for v in f.vertices]
        a,b = min(v[1] for v in ids),max(v[1] for v in ids)
        if b-a!=1:
            continue
        if inner:
            ids.reverse()
        block = a//2
        # The exposed western flank is more densely compressed. Keep its
        # grain distinct from the fresh, sheltered snow on the inside.
        if not inner and 2*block+j>=8:
            tile = 12+j
        else:
            tile = 3*j+(block+int(inner))%3
        # Mirroring alternate forms avoids repeated abrasion on neighbouring blocks.
        tex = []
        for r,i in ids:
            u = (i-block*2)*.5
            if (block//3+inner+j)%2:
                u = 1-u
            tex.append(patch(tile,u,ts[r]))
        face([rows[r][i+j] for r,i in ids],tex,.62 if inner else .74)
    mesh = stock.data
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    return rows,ts


def wall():
    lo,li = {},{}
    for j in range(3):
        outer,ts = strip(j,False,lo)
        inside,_ = strip(j,True,li)
        # The exposed ends are real rising steps. The six jambs close the shell.
        for i in (j,12-j):
            for r in range(len(ts)-1):
                ids = [inside[r][i],outer[r][i],outer[r+1][i],inside[r+1][i]]
                tex = [patch(3*j+(i+j)%3,u,t) for u,t in
                       ((0,ts[r]),(1,ts[r]),(1,ts[r+1]),(0,ts[r+1]))]
                if i!=j:
                    ids.reverse()
                    tex.reverse()
                face(ids,tex,.70)
        lo,li = outer[-1],inside[-1]
        for i in range(j,12-j):
            if j==2 or i in (j,11-j):
                start = ((i-j)%2)*.5 if j==2 else 0
                end = start+.5 if j==2 else 1
                face([lo[i],lo[i+1],li[i+1],li[i]],
                     [patch(9,start,0),patch(9,end,0),patch(9,end,1),patch(9,start,1)],.65)
            if j==0:
                face([inside[0][i],inside[0][i+1],outer[0][i+1],outer[0][i]],
                     [patch(11,0,0),patch(11,1,0),patch(11,1,1),patch(11,0,1)],.12)


def pack(which):
    # Low loose snow buttresses the threshold and back. A broad shallow floor
    # sits just above grade, tapering into the wall instead of exposing a rim.
    x,y,w,d,h,phase = [(-.667,-.982,.605,.414,.335,-pi/2),
                       (-.182,1.140,.591,.356,.327,pi/2),
                       (.005,-.119,1.18,1.064,.062,-pi/2)][which]
    floor = which==2
    n = [(6,6,9),(9,9,9),(10,10,9)][tier][which]
    profile = [(1,0),(.684,.614),(0,1)]
    if floor:
        profile = [(1,0),(0,1)] if not tier else [(1,0),(.63,.8)]
    stock = k.lathe('Windblown powder',profile,n)
    ids,tex = [],[]
    rng = Random(6357+which)
    for v in stock.data.vertices:
        row,i = divmod(v.index,n)
        a = i*2*pi/n+phase
        scale = profile[row][0]*rng.uniform(.934,1.077)
        level = profile[row][1]
        base = -.013 if floor else FLOOR
        elevation = h*level*rng.uniform(.86,1.17) if level else base
        p = V((x+cos(a)*scale*w,y+sin(a)*scale*d,elevation))
        if not floor:
            if row:
                p.y += (.034 if not which else .027)
                p.x += .047*cos(2*a)
            elif i==0:
                p.y = (-1.39354,1.49604)[which]
        ids.append(point(p))
        tex.append(patch(10+int(floor),.5+.406*(p.x-x)/w,.5+.403*(p.y-y)/d))
    for f in stock.data.polygons:
        ind = list(f.vertices)
        mapping = [tex[i] for i in ind]
        if not floor and len(ind)==4:
            # Unroll the steep packed faces independently of the crown.
            repeat = max(1,n//3)
            col = (ind[0]%n)%repeat
            mapping = [patch(10,(col+u)/repeat,v) for u,v in ((0,.02),(1,.02),(1,.93),(0,.93))]
        face([ids[i] for i in ind],mapping,.92 if f.normal.z>-.5 else .2)
    mesh = stock.data
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(mesh)


def fort():
    wall()
    for i in range(3):
        pack(i)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['018', '018-medium', '018-high'].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    fort()
    limit = int(spec['cap']*(1+tier*.5))
    count = sum(len(p)-2 for p in polys)
    print('BUDGET', tag, count, limit, flush=True)
    if '--measure' in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new('Packed snow wall')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Fort '+tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name='Grain').data.foreach_set('uv', [x for pair in uvs for x in pair])
    mesh.update()
    normals = [f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal,smooths[i]).normalized() for i,f in enumerate(mesh.polygons) for j in f.loop_indices]
    mesh.normals_split_custom_set(normals)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene['recipe'] = 'alpine/fort'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
