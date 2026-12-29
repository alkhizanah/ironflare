"""MifBlender mesh recipe for construction/box_{blue,green,red}.

Run paint.py with Python, then build.py in background Blender with the
requested stems after --, e.g. 047 047-medium 047-high.
"""
import sys
from pathlib import Path
from math import sin,cos,tau
import bpy
from mathutils import Vector as V

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path.home()/"ssd/ironflare/mif-test/blender-user/scripts/addons"))
from MifBlender.ops_create import op_create_mesh
from layout import TMP,OUT,UNITS,METAL,SIZES,TILES,FITTINGS

X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
RECT = [(0,0),(1,0),(1,1),(0,1)]


def material(label, filename, rough, spec):
    mat=bpy.data.materials.new(label)
    mat.use_nodes=True
    tree=mat.node_tree
    bs=tree.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Specular IOR Level'].default_value=spec
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(TMP/(filename+'.jpg')))
    tex.image.pack()
    tex.location=(-520,200)
    tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    return mat.name


def face(coords, tile, local=RECT, smooth=False):
    if tile in FITTINGS:
        tile+=number
    a,b,w,h=TILES[tile]
    mat=int(tile in METAL)
    wide,high=SIZES[mat]
    ids=[]
    for p in coords:
        key=tuple(round(t,6) for t in p)
        if key not in lookup:
            lookup[key]=len(verts)
            verts.append(list(key))
        ids.append(lookup[key])
    assert len(ids)==len(set(ids))==len(local), (ids,coords,tile)
    faces.append(ids)
    uvs.append([[(a+.5+u*(w-1))/wide,1-(b+.5+(1-v)*(h-1))/high] for u,v in local])
    indices.append(mat)
    shading.append(smooth)


def quad(c,u,v,tile,uv=RECT):
    face([c+u*(a-.5)+v*(b-.5) for a,b in RECT],tile,uv)


def pad(c,u,v,inset,tile,edge=None,sides="0123",uv=RECT):
    # c is the outside face. Its edges return toward the surface below.
    a=[c+u*(i-.5)+v*(j-.5) for i,j in RECT]
    n=u.cross(v).normalized()*inset
    face(a,tile,uv)
    for k in sides:
        i=int(k)
        j=(i+1)%4
        face([a[j],a[i],a[i]-n,a[j]-n][::1 if inset>0 else -1],edge or tile)


def pipe(c,r,h,n,tile="zinc",caps=False):
    loop=[c+V((r*cos(i*tau/n),r*sin(i*tau/n),-h*.5)) for i in range(n)]
    for i,p in enumerate(loop):
        q=loop[(i+1)%n]
        face([p,q,q+Z*h,p+Z*h],tile,[(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],True)
    if caps:
        for s in [-1,1]:
            ring=loop if s<0 else [q+Z*h for q in loop]
            ring=ring[::s]
            face(ring,tile,[(.5+.47*(q.x-c.x)/r,.5+.47*(q.y-c.y)/r) for q in ring])


def pressing(c,u,v,tile,count,depth,shoulder,flat):
    n=u.cross(v).normalized()
    stations=[(0,0)]
    for i in range(count):
        for x,d in ((shoulder,0),(flat,depth),(1-flat,depth),(1-shoulder,0)):
            stations.append(((i+x)/count,d))
    stations.append((1,0))
    for (a,da),(b,db) in zip(stations,stations[1:]):
        p=c+(a-.5)*u+n*da
        q=c+(b-.5)*u+n*db
        face([p-v*.5,q-v*.5,q+v*.5,p+v*.5],tile,[(a,0),(b,0),(b,1),(a,1)])


def casting(c,u,v,slot):
    # Six- or eight-sided elongated aperture with inset black throat. The
    # vertical holes retain their baked profiles on the distant tiers.
    if not slot:
        quad(c,u,v,"socket")
        return
    n=u.cross(v).normalized()
    def pt(x,y):
        return c+u*x+v*y
    rx,ry=(.32,.233) if n.z>.8 else (.214,.31)
    xy=[(-rx*.55,-ry),(rx*.55,-ry),(rx,-ry*.49),(rx,ry*.49),
        (rx*.55,ry),(-rx*.55,ry),(-rx,ry*.49),(-rx,-ry*.49)]
    if tier==0:xy=[(-rx*.62,-ry),(rx*.62,-ry),(rx,0),(rx*.62,ry),(-rx*.62,ry),(-rx,0)]
    hole=[pt(x,y) for x,y in xy]
    rim=[pt(i-.5,j-.5) for i,j in RECT]
    offset=n*.032
    def planar(a):
        face(a,'slot' if n.z>.8 else 'socket',[(.5+(p-c).dot(u)/u.length_squared,.5+(p-c).dot(v)/v.length_squared) for p in a])
    for i in range(4):
        j=(i+1)%4
        a,b=[(0,1),(1,3),(3,4),(4,0)][i] if tier==0 else (i*2,i*2+1)
        if tier==0 and i%2:
            planar([rim[i],rim[j],hole[a+1]])
            planar([rim[i],hole[a+1],hole[a]])
            planar([rim[j],hole[b],hole[a+1]])
        else:
            planar([rim[i],rim[j],hole[b],hole[a]])
        if tier:
            planar([rim[j],hole[(b+1)%8],hole[b]])
    for i,p in enumerate(hole):
        q=hole[(i+1)%len(hole)]
        face([p,q,q-offset,p-offset],"shadow")
    face([p-offset for p in hole],"bore",[(.5+x,.5+y) for x,y in xy])


def frame():
    # Exterior corner posts and corner castings support the stacking load.
    for a in (-1,1):
        for b in (-1,1):
            c=V((2.935*a,1.139*b,1.295))
            for normal,u,d,tile in ((X*a,Y*a*.178,.092,'jamb' if a>0 else 'post'),
                                    (Y*b,-X*b*.184,.089,'post')):
                quad(c+normal*d,u,Z*2.27,tile)
                quad(c-normal*d,-u,Z*2.27,'post')
            for s in (-1,1):
                t=c+Z*s*1.215
                casting(t+X*a*.100,Y*a*.186,Z*.16,tier==2 or tier==1 and s==1)
                casting(t+Y*b*.093,-X*b*.2,Z*.16,tier==2 and s==1)
                if s==1: casting(t+Z*.08,X*.2,Y*.186,True)
                else:quad(t-Z*.08,X*.2,-Y*.186,'casting')
                if tier:quad(t-Z*s*.08,X*.2,-Y*s*.186,'casting')
                if s==1:quad(t-X*a*.1,-Y*a*.186,Z*.16,'casting')
                if s==1:quad(t-Y*b*.093,X*b*.2,Z*.16,'casting')
    for s in (-1,1):
        # Top and bottom rails have returns over the ends of each pressing.
        along=-X*s
        depth=Y*s
        roll=[(b,1-a) for a,b in RECT]
        for z,h in ((.089,.156),(2.49,.125)):
            t=V((0,1.218*s,z))
            quad(t-depth*.063+Z*h*.5,along*5.696,-depth*.126,'rail',roll)
            if z>1 or tier:quad(t-depth*.063-Z*h*.5,along*5.696,depth*.126,'rail',roll)
            if z>1:
                quad(t,along*5.696,Z*h,'rail',roll)
                quad(t-depth*.126,-along*5.696,Z*h,'rail',roll)
            else:
                # Split the sill around two genuine fork pockets.
                def web(a,b,lo,hi):
                    uv=[((y+.078)/.156,.5-x/5.696) for x,y in ((a,lo),(b,lo),(b,hi),(a,hi))]
                    quad(t+along*(a+b)*.5+Z*(lo+hi)*.5,along*(b-a),Z*(hi-lo),'rail',uv)
                for a,b in ((-2.848,-1.58),(-1.22,1.22),(1.58,2.848)):
                    web(a,b,-.078,.078)
                for p in (-1.4,1.4):
                    web(p-.18,p+.18,.057,.078)
                    web(p-.18,p+.18,-.078,-.057)
                    pad(t+along*p-depth*.122,along*.36,Z*.114,-.122,'bore','shadow',sides='0123' if tier else '02')
        for d in (-1,1):
            c=V((2.616*d,(1.224 if tier==2 else 1.232)*s,2.132))
            pad(c,along*.245,Z*.163,.115,'vent','post',sides='0123' if tier else '2')
            if tier==2:
                for j in (-1,0,1):
                    quad(c+Z*j*.039+depth*.004,along*.218,Z*.015-depth*.008,'fold')
        # Fixed-end rail and cargo-door header have different jamb depths.
        for z,h in ((.089,.156),(2.49,.125)):
            c=V((-3.014 if s<0 else 2.979,0,z))
            pad(c,Y*s*2.108,Z*h,.115,'sill' if s>0 else 'rail','post',sides='02',uv=RECT if s>0 else roll)
    quad(V((0,0,.049)),X*5.88,-Y*2.26,'shadow')


def doors():
    # Inset backs and folded returns around the rubber seal.
    quad(V((2.874,0,1.294)),Y*2.132,Z*2.292,'black')
    for s in (-1,1):
        y1,y2=sorted((.031*s,1.015*s))
        uv=[(.5+y/2.1,z) for y,z in ((y1,0),(y2,0),(y2,1),(y1,1))]
        pad(V((2.912,.523*s,1.295)),Y*.984,Z*2.186,.04,'door','post',uv=uv)
        if tier:
            pad(V((2.929,.055*s,1.295)),Y*.047,Z*2.19,.02,'post',sides='13')
            pad(V((2.940,.989*s,1.295)),Y*.066,Z*2.20,.033,'jamb',sides='13')
        for z in (.655,1.772):
            pad(V((2.946,.531*s,z)),Y*.876,Z*.091,.036,'strap','fold',
                sides='0123' if tier==2 else '02',uv=[(v,1-u) for u,v in RECT])
        for z in (.367,1.294,2.187):
            pad(V((3.036,1.073*s,z)),Y*.157,Z*.114,.127,'hinge','post',sides='0123' if tier else '2')
            if tier==2:
                pipe(V((3.038,1.073*s,z)),.021,.136,4,'zinc',True)
    if tier:
        pad(V((2.886,0,1.295)),Y*.026,Z*2.235,.013,'black','black',sides='13')
    for s in (-1,1):
        for r in (.252,.706):
            y=r*s
            pipe(V((3.005,y,1.295)),.031,2.395,[5,8,10][tier])
            for sign in (-1,1):
                # Each cam ends inside a forged keeper, flanked by two
                # bolted guide saddles on each door leaf.
                z=1.295+sign*1.207
                pad(V((3.055,y,z)),Y*.134,Z*.070,.077,'keeper','oxide',sides='0123' if tier else '02')
                z=1.295+sign*1.015
                pad(V((3.047,y,z)),Y*.153,Z*.114,.137,'saddle','oxide',sides='0123' if tier else '02')
                if tier==2:
                    pad(V((3.054,y,z)),Y*.077,Z*.124,.022,'sleeve','oxide',sides='13')
                    quad(V((3.0555,y,1.295+sign*1.203)),Y*.062,Z*.069,'keeper',
                         [(.265+.47*u,v) for u,v in RECT])
            reach=.327 if r<.5 else .22
            z=1.095
            pad(V((3.05,y+s*reach*.5,z)),Y*reach,Z*.043,.044,'lever','oxide',sides='02')
            pad(V((3.06,y,z)),Y*.12,Z*.126,.072,'pivot','oxide',sides='0123' if tier else '02')
            pad(V((3.055,y+s*.153,z)),Y*.062,Z*.148,.144,'catch','oxide',sides='13' if tier else '')
            if tier:
                pad(V((3.06,y+s*.153,z)),Y*.08,Z*.037,.016,'lever','shadow',sides='02')
    # Riveted safety plates on both the pressed fixed wall and the left door.
    for sign in (-1,1):
        c=V((-3.01 if sign<0 else 2.928,-.873*sign,.804))
        pad(c,Y*.205*sign,Z*.248,.091 if sign<0 else .017,'plate','oxide',sides='0123' if tier else '')


def build(key):
    global faces,verts,indices,uvs,shading,lookup,tier,number
    number,_,level=key.partition('-')
    tier=['','medium','high'].index(level)
    colour=UNITS[number][0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    faces,verts,indices,uvs,shading,lookup=[],[],[],[],[],{}
    def cost():
        return sum(len(f)-2 for f in faces)
    for s in (-1,1):
        pressing(V((0,1.127*s,1.297)),X*(-s*5.70),Z*2.268,'wall' if s<0 else 'opposite',13,.073,.156,.32)
    pressing(V((-2.937,0,1.297)),-Y*2.116,Z*2.268,'fixed',5,.061,.154,.32)
    pressing(V((0,0,2.507)),X*5.87,Y*2.258,'roof',9,.038,.161,.25)
    print(key,"panels",cost())
    frame()
    print(key,"with frame",cost())
    doors()
    cap=(902,1353,1804)[tier]
    print(key,"total",cost(),cap,flush=True)
    if '--count' in sys.argv:return
    assert cost()<=cap
    mats=[material('Container | '+colour,number,.77,.07),material('Container | galvanised fittings','hardware',.76,.12)]
    res=op_create_mesh(dict(name='Dry freight / '+colour,vertices=verts,faces=faces,
        uvs={'Freight':uvs},materials=mats,materialIndices=indices,smooth=shading))
    assert not res.get('zeroAreaFaces'),res
    ob=bpy.data.objects[res['name']]
    ob.data.calc_loop_triangles()
    assert len(ob.data.loop_triangles)==cost()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',
                              export_yup=True,export_animations=False)


for stem in sys.argv[sys.argv.index('--')+1:]:
    if not stem.startswith('--'):
        build(stem)
