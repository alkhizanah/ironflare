"""DFKit Alpine probe. Run from repo root via run.sh 028 028-medium 028-high."""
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
spec = json.loads((ROOT/'spec.json').read_text())['028']
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]

def component(stock, transform, coat, blend=.08, cylinder=False):
    """Transplant a dfkit primitive, assigning a face projection or cylindrical wrap."""
    data = stock.data
    pts = [v.co.copy() for v in data.vertices]
    lo = list(map(min,zip(*pts)))
    hi = list(map(max,zip(*pts)))
    offset = len(coords)
    coords.extend(tuple(transform(p)) for p in pts)
    for f in data.polygons:
        ids = list(f.vertices)
        mat = coat(f) if callable(coat) else coat
        normal = f.normal
        polys.append([offset+i for i in ids])
        colors.append(mat)
        cap = abs(normal.z)>.999
        smooths.append(.025 if cap else blend)
        if cylinder and not cap:
            from math import atan2
            rot = [(atan2(pts[i].y,pts[i].x)/(2*pi))%1 for i in ids]
            if max(rot)-min(rot)>.5:
                rot = [u+1 if u<.5 else u for u in rot]
            for i,u in zip(ids,rot):
                uvs.append((u,(pts[i].z-lo[2])/(hi[2]-lo[2])))
        else:
            # Planar UV projection on end caps and flat pieces.
            a = 1 if abs(normal.x)>.75 else 0
            b = 1 if abs(normal.z)>.75 else 2
            for i in ids:
                u,v = (.003+.994*(pts[i][j]-lo[j])/max(hi[j]-lo[j],1e-7) for j in (a,b))
                uvs.append((u,v))
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def rod(a,b,r,coat,n=3,smooth=.71):
    a,b = V(a),V(b)
    delta = b-a
    rot = Z.rotation_difference(delta.normalized())
    component(k.prism('Member',n,r,delta.length,rotate=180/n),lambda p:a+rot@p,coat,smooth,True)


def loop():
    # The loop faces -Y and closes on a short crimp above the probe.
    p=V((-.06,.02,1.577))
    n,m=[(12,4),(16,4),(16,5)][tier]
    base=len(coords)
    for j in range(n):
        d=X*cos(j*2*pi/n)+Z*sin(j*2*pi/n)
        for h in range(m):
            a=2*pi*h/m
            coords.append(tuple(p+d*(.050+.0177*cos(a))-Y*.018*sin(a)))
    for j in range(n):
        for h in range(m):
            ids=[(j,h),(j+1,h),(j+1,h+1),(j,h+1)]
            polys.append([base+(a%n)*m+b%m for a,b in ids])
            colors.append('rims')
            smooths.append(.91)
            uvs.extend([(a/n,b/m) for a,b in ids])


def tools():
    n=6+tier
    rod((-.06,.02,.34),(-.06,.02,1.526),.021,'alloy',n,.94)
    for i,z in enumerate([.62,.92,1.22,1.52]):
        rod((-.06,.02,z-.021),(-.06,.02,z+.021),.029,'red' if i%2==0 else 'black',n-1,.67)
    loop()
    axis=V((.225,0,.97436))
    lateral=V((axis.z,0,-axis.x))
    base=V((.286,-.2,.506))
    def point(x,y,z):
        return base+lateral*x+axis*z+Y*y
    rod(point(0,0,-.018),point(0,0,.454),.029,'shaft',n,.91)
    for sign in (-1,1):
        rod(point(0,0,.424),point(sign*.092,0,.587),.025,'grip',n-1,.81)
    rod(point(-.108,0,.59),point(.108,0,.59),.028,'grip',n-1,.78)
    plate=[(-.135,-.343),(.135,-.343),(.157,-.079),(.098,0),(-.101,0),(-.157,-.079)]
    # A shallow pressed scoop, with two clipped shoulders, leaning back into the cut.
    stock=k.sweep('Blade',plate,.021)
    component(stock,lambda p:point(p.x,p.y-.173*p.z,p.z),'blade')
    rod(point(0,-.018,.013),point(0,.017,-.235),.032,'black',n-1,.69)
    for sign in (-1,1):
        rod(point(sign*.092,-.018,-.044),point(sign*.092,.026,-.044),.013,'alloy',5+tier,.65)
        if tier:
            rod(point(sign*.079,-.008,-.102),point(sign*.079,.033,-.282),.007,'black',3+tier)
    if tier==2:
        rod(point(0,0,.414),point(0,0,.449),.033,'grip',8,.68)


def snow(points, rings, n, blend, bank=False):
    # Preserve the closed DFKit bands, replacing regular circles with surveyed sections.
    stock=k.lathe('Broken snow',[(1,z) for z in range(rings)]+[(0,rings)],n)
    data=stock.data
    base=len(coords)
    assert len(data.vertices)==len(points)
    coords.extend(points)
    for f in data.polygons:
        ids=list(f.vertices)
        polys.append([base+i for i in ids])
        centroid=sum((V(points[j]) for j in ids),V())/len(ids)
        cut=bank and -.32<centroid.x<.457 and centroid.y<-.128 and centroid.z>0
        colors.append('cut' if cut else 'snow')
        smooths.append(.46 if cut else blend)
        a,b,c=[V(points[i]) for i in ids[:3]]
        normal=(b-a).cross(c-a)
        i,j=[axis for axis in range(3) if axis!=max(range(3),key=lambda k:abs(normal[k]))]
        if cut:
            # Wrap the cut across its rim so fractured edges fade into loose snow.
            uvs.extend([(.45+points[m][0],.18+points[m][2]*1.58) for m in ids])
        else:
            uvs.extend([(points[m][i]*1.58,points[m][j]*1.58) for m in ids])
    bpy.data.objects.remove(stock,do_unlink=True)
    bpy.data.meshes.remove(data)


def mound():
    # Toe, lower edge of the excavated wall, and its jagged lip, counterclockwise.
    sections=[
      ((-.662,-.054),(-.529,-.04,.127),(-.321,-.058,.344)),
      ((-.598,-.267),(-.488,-.234,.132),(-.307,-.182,.327)),
      ((-.449,-.412),(-.411,-.391,.104),(-.249,-.293,.302)),
      ((-.305,-.506),(-.29,-.441,.092),(-.204,-.337,.297)),
      ((-.203,-.521),(-.185,-.42,.038),(-.154,-.265,.313)),
      ((-.069,-.513),(-.159,-.305,.043),(-.088,-.214,.317)),
      ((.129,-.492),(.105,-.283,.045),(.111,-.225,.329)),
      ((.289,-.457),(.266,-.309,.042),(.254,-.236,.288)),
      ((.443,-.361),(.409,-.305,.082),(.365,-.206,.199)),
      ((.532,-.21),(.468,-.176,.113),(.371,-.084,.23)),
      ((.569,-.021),(.462,.002,.134),(.281,.007,.309)),
      ((.464,.293),(.38,.201,.164),(.209,.157,.332)),
      ((.252,.496),(.195,.378,.197),(.099,.248,.366)),
      ((-.067,.628),(-.079,.401,.161),(-.091,.262,.354)),
      ((-.388,.5),(-.301,.374,.174),(-.211,.22,.336)),
      ((-.558,.231),(-.453,.21,.183),(-.316,.119,.339))]
    rings=[[],[],[],[]]
    for i,(toe,knee,lip) in enumerate(sections):
        rings[0].append(V((*toe,-.012)))
        rings[1].append(V(knee))
        rings[2].append(V(lip))
        top=V((-.064,.046,.439)).lerp(V(lip),.53)
        top.z+=Random(i+808).uniform(.008,.057)
        rings[3].append(top)
    if tier:
        rng=Random(241)
        for band in rings:
            for j in reversed(range(16)):
                if tier==1 and j%2: continue
                v=band[j].lerp(band[(j+1)%len(band)],.51)
                v.x+=rng.uniform(-.017,.018)
                v.y+=rng.uniform(-.022,.022)
                if v.z>0: v.z+=rng.uniform(-.022,.019)
                band.insert(j+1,v)
    if tier==2:
        rings[2]=[b+V((.009*sin(i),.008*cos(3*i),.011*cos(i))) for i,b in enumerate(rings[2])]
    rings[0][0].z=-.091
    points=[tuple(p) for band in rings for p in band]+[(-.089,.058,.439)]
    snow(points,len(rings),len(rings[0]),.66,True)


def fragments():
    # Concentrate the displaced material at the right of the excavation.
    blocks=[(.127,-.564,.105,.093,.122),(.373,-.439,.153,.133,.164),
            (.665,-.174,.10,.084,.121),(.481,.376,.140,.115,.128)]
    for k,(x,y,w,d,h) in enumerate(blocks):
        rng=Random(127+k)
        n=4+tier
        pts=[]
        bands=[(.95,-.011),(.94,h*(.69 if not tier else .49))]+([(.67,h*.83)] if tier else [])
        for scale,z in bands:
            for j in range(n):
                a=j*2*pi/n+.25*k+rng.uniform(-.15,.17)
                pts.append((x+scale*w*cos(a)*rng.uniform(.77,1.16),y+scale*d*sin(a)*rng.uniform(.80,1.20),z*rng.uniform(.78,1.12)))
        pts.append((x+w*rng.uniform(-.28,.25),y+d*rng.uniform(-.33,.36),h))
        def fit(q,center,axis,limit,fn):
            return center+(q-center)*(limit-center)/(fn(v[axis] for v in pts)-center)
        if k==0: pts=[(a,fit(b,y,1,-.65699,min),c) for a,b,c in pts]
        if k==2: pts=[(fit(a,x,0,.7648,max),b,c) for a,b,c in pts]
        snow(pts,len(bands),n,.52)
    for j,(x,y,r) in enumerate([(.255,-.545,.029),(.499,-.375,.038),(.622,-.281,.023),(.041,-.581,.018),(.523,-.442,.025),(.291,-.571,.016)][:1+tier*2]):
        snow([(x+r*cos(i*2*pi/4),y+.8*r*sin(i*2*pi/4),-.009) for i in range(4)]+[(x+r*.25,y,.81*r)],1,4,.65)


def construct():
    for fn in (tools,mound,fragments):
        fn()
        print(fn.__name__,sum(len(p)-2 for p in polys))


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ['028', '028-medium', '028-high'].index(tag)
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
    mesh = bpy.data.meshes.new('Probe')
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print('ENVELOPE', lo, hi, flush=True)
    fixed = [tuple(spec['lo'][i]+(p[i]-lo[i])*(spec['hi'][i]-spec['lo'][i])/(hi[i]-lo[i]) for i in range(3)) for p in coords]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new('Probe '+tag, mesh)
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
    bpy.context.scene['recipe'] = 'alpine/probe'
    bpy.context.scene['triangles'] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(tag+'.glb')), export_format='GLB', export_yup=True,
        export_image_format='JPEG', export_jpeg_quality=91, export_animations=False)


if __name__ == '__main__':
    for tag in sys.argv[sys.argv.index('--')+1:]:
        if tag != '--measure':
            build(tag)
