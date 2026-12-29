"""Build the three construction props using DFKit components and per-face projections."""
import bpy,os,sys,json,importlib
sys.dont_write_bytecode=True
from pathlib import Path
from mathutils import Vector as V
from math import sin,cos,tau
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'kit')]
import dfkit as df

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
D=Path(os.environ['TMPDIR'])/'site_dfkit323'
SPECS=json.loads((ROOT/'spec.json').read_text())
Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]

def orient(j):
    global X,F
    X=[V((1,0,0)),V((0,1,0)),V((-1,0,0)),V((0,-1,0))][j]
    F=X.cross(Z)

def p(x,d,z):
    return X*x+F*d+Z*z

def face(points,key,uv=UV,smooth=False,reverse=False):
    assert len(points)==len(uv)
    x,y,w,h=art.RECT[key]
    ids=[]
    for pt in points:
        a=tuple(pt)
        if a not in lookup:
            lookup[a]=len(verts)
            verts.append(a)
        ids.append(lookup[a])
    assert len(ids)==len(set(ids))
    faces.append(ids[::-1] if reverse else ids)
    attrs.append((art.role(key),smooth))
    uvs.extend([((x+1.8+(w-3.6)*u)/art.N,1-(y+1.8+(h-3.6)*(1-v))/art.N) for u,v in (uv[::-1] if reverse else uv)])

def count():return sum(len(f)-2 for f in faces)
def section(a,b,c,d):return [(a,c),(b,c),(b,d),(a,d)]
def panel(l,r,d,b,t,k,uv=UV):face([p(x,d,z) for x,z in section(l,r,b,t)],k,uv)

def consume(ob,key,mask='flrtbu',keys=None,deform=None,mapper=None,sm=False):
    # Fit projections to DFKit polygons before any lean or profile deformation.
    me=ob.data
    pts=[v.co.copy() for v in me.vertices]
    ranges=[(min(row),max(row)) for row in zip(*pts)]
    for poly in me.polygons:
        normal=poly.normal
        axis=max(range(3),key=lambda i:abs(normal[i]))
        letter=['lr','fu','bt'][axis][int(normal[axis]>0)]
        if letter not in mask and not (sm=='hood' and letter=='b' and poly.center.z>1.71):continue
        tile=(keys or {}).get(letter,key)
        coords=[pts[i] for i in poly.vertices]
        ax,ay=((1,2),(0,2),(0,1))[axis]
        if mapper:
            uv=mapper(letter,coords,normal,tile)
        else:uv=None
        if uv is None:
            def sc(pt,i):
                a,b=ranges[i]
                return (pt[i]-a)/(b-a)
            uv=[(1-sc(pt,ax) if letter in 'lu' else sc(pt,ax),sc(pt,ay)) for pt in coords]
        face([deform(pt) if deform else p(pt.x,-pt.y,pt.z) for pt in coords],tile,uv,sm is True and letter not in 'tb')
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)

def box(l,r,back,front,b,t,key,mask='flrtbu',keys=None,bev=0,deform=None,mapper=None):
    assert l<r and back<front and b<t,(key,l,r,back,front,b,t)
    ob=df.box(key,(r-l,front-back,t-b),((l+r)*.5,-(back+front)*.5,b))
    if bev:df.chamfer(ob,bev,mid=False)
    consume(ob,key,mask,keys,deform,mapper)

def lathe(x,d,profile,n,key,sm=False):
    ob=df.lathe(key,profile,n,(x,-d,0))
    consume(ob,key,'flrtu',sm=sm)

def shader(name,metal,rough,im):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.location=(-530,230)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Specular IOR Level'].default_value=.01 if name=='Golden enamel' else .135
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if name=='Fines':
        nt.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
        m.surface_render_method='DITHERED'
        m.use_backface_culling=True
    return m

def cutout(path):
    # Explicit glTF cutout, matching the binary coverage of the packed PNG.
    import struct
    src=path.read_bytes()
    n=struct.unpack_from('<I',src,12)[0]
    doc=json.loads(src[20:20+n])
    for mat in doc['materials']:
        mat.update(alphaMode='MASK',alphaCutoff=.5)
    raw=json.dumps(doc,separators=(',',':')).encode()
    raw+=b' '*(-len(raw)%4)
    rest=src[n+20:]
    path.write_bytes(src[:8]+struct.pack('<II',20+len(raw)+len(rest),len(raw))+b'JSON'+raw+rest)

def save(key):
    global tier,verts,faces,attrs,lookup,uvs,unit,art
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    unit=key[:3]
    art=importlib.import_module('paint'+unit)
    spec=SPECS[unit]
    tier=('', '-medium','-high').index(key[3:])
    verts,faces,attrs,lookup,uvs=[],[],[],{},[]
    orient(0)
    code=(here/('model'+unit+'.py')).read_text()
    exec(compile(code,str(here/('model'+unit+'.py')),'exec'),globals())
    cap=int(spec['cap']*(1+tier*.5))
    print('TRI',key,count(),'/',cap,flush=True)
    assert count()<=cap
    for which,fun in [('lo',min),('hi',max)]:
        assert all(abs(fun(coords)-lim)<.0002 for coords,lim in zip(zip(*verts),spec[which])),(which,[fun(c) for c in zip(*verts)])
    me=bpy.data.meshes.new(spec['asset'])
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True)
    im=bpy.data.images.load(str(D/(unit+art.EXT)))
    im.pack()
    for material in art.MATS:me.materials.append(shader(*material,im))
    layer=me.uv_layers.new(name='Surface atlas')
    layer.data.foreach_set('uv',[v for pair in uvs for v in pair])
    for poly,(role,smooth) in zip(me.polygons,attrs):
        poly.material_index=role
        poly.use_smooth=smooth
    me.update()
    ob=bpy.data.objects.new(spec['asset'],me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    print('DFKit',df.stats(ob))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,export_image_format='AUTO',export_yup=True)
    if unit=="060":cutout(OUT/(key+".glb"))
for key in sys.argv[sys.argv.index('--')+1:]:save(key)
