"""005 trail seat, three matched tiers. Run larch.py first with Python + Pillow,
then blender -b -t 1 --factory-startup -P bench.py -- 005 005-medium 005-high.
"""
import json
import math
import random
import sys
from pathlib import Path
import bpy
from mathutils import Matrix,Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as K
from bench_layout import WORK,OUT,RECT,SIDE,SHELVES,PANELS,STILES,RAILS,LEAN

SPEC=json.loads((OUT.parent/'spec.json').read_text())['005']
RX=Matrix.Rotation(LEAN,4,'X')
MAT={'stone':'Hewn granite','iron':'Blackened strap','strap':'Blackened strap',
     'bolt':'Zinc bolt','snow':'Snowpack'}
SHADES={'Hewn granite':(.92,0,.015),'Blackened strap':(.53,.56,.003),
        'Zinc bolt':(.38,.64,.001),'Snowpack':(.85,0,.006),'Larch':(.7,0,.006)}


def begin(stem):
    global tier,facets,limit
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
    tier=['005','005-medium','005-high'].index(stem)
    limit=int(SPEC['cap']*(1+.5*tier))
    facets=[]


def face(points,chart,coords,soft=False):
    x,y,w,h=RECT[chart]
    uv=[((x+2+u*(w-4))/SIDE,(y+2+v*(h-4))/SIDE) for u,v in coords]
    facets.append((points,MAT.get(chart,'Larch'),uv,soft))


def dispose(ob):
    me=ob.data
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.meshes.remove(me)


def source_faces(ob):
    for p in ob.data.polygons:
        points=[ob.data.vertices[i].co.copy() for i in p.vertices]
        yield points,p.normal.copy()
    dispose(ob)


def major(n):
    return max(range(3),key=lambda i:abs(n[i]))


def cut_board(i,transform):
    back=i>2
    w,d,h=(1.94,.055,.11) if back else (1.98,.16,.07)
    if tier==0:
        u,v=d/2,h/2
        c=.009 if back else .011
        outline=[(-u+c,-v),(u-c,-v),(u,-v+c),(u,v-c),(u-c,v),(-u+c,v),(-u,v-c),(-u,-v+c)]
        ob=K.sweep('eased timber',outline,w)
        ob.data.transform(Matrix.Rotation(math.pi/2,4,'Z'))
    else:
        ob=K.box('larch',(w,d,h),(0,0,-h/2))
        K.chamfer(ob,.008 if back else .011)
    for pts,n in source_faces(ob):
        axis=major(n)
        if axis==0:
            # Crosscut: different spatial frequencies from the running grain.
            uv=[(.5+p.y/d,.5+p.z/h) for p in pts]
            chart='end%d'%i
        else:
            a=3-axis
            broad=(axis==1 if back else axis==2 and n.z>0)
            chart=('b' if broad else 'edge')+str(i)
            uv=[(.5+p.x/w,.5+p[a]/(h if a==2 else d)) for p in pts]
            if axis==2 and n.z<0:
                uv=[(1-u,v) for u,v in uv]
        face([transform@q for q in pts],chart,uv)


def steel_y(z):
    # The back of each slat bears directly against the strap's sloping front.
    return .3229+(z-.992)*math.tan(-LEAN)


def bolt(xf,r=.017,back=False):
    # Convex button caps with the washer and rust stain baked into the board.
    n=(7,7,8)[tier] if back else (7,8,8)[tier]
    profile=[(r,-.001),(0,.009)]
    if tier==2 and not back:
        profile.insert(1,(r*.76,.006))
    ob=K.lathe('carriage bolt',profile,n)
    for pts,normal in source_faces(ob):
        if normal.z<-.5:continue
        uv=[(.5+p.x/(2*r),.5+p.y/(2*r)) for p in pts]
        face([xf@p for p in pts],'bolt',uv,True)


def shoe(x):
    ob=K.box('stone slab',(.26,.473,.42),(x,-.028,0),0,(.932,.89))
    K.chamfer(ob,.028)
    for pts,n in source_faces(ob):
        if n.z<-.99:continue
        # Hand-dressed arrises, frost spalls near the base.
        for p in pts:
            p.x+=.004*math.sin(p.y*42+p.z*29+5*x)
            p.y+=.006*math.cos(p.x*49+p.z*28)
        axis=major(n)
        a,b=[i for i in range(3) if i!=axis]
        def measure(p,k):
            return ((p.x-x)/.32+.5,p.y/.54+.55,p.z/.42)[k]
        uv=[(measure(p,a),measure(p,b)) for p in pts]
        if x<0:uv=[(1-u,v) for u,v in uv]
        face(pts,'stone',uv)
    length=.697/math.cos(LEAN)
    base=Matrix.Translation((x,steel_y(.295),.295))@RX
    ob=K.box('strap',(.085,.036,length))
    if tier==2:K.chamfer(ob,.005)
    for pts,n in source_faces(ob):
        a,b=[i for i in range(3) if i!=major(n)]
        def measure(p,k):
            return (p.x/.085+.5,p.y/.036+.5,p.z/length)[k]
        uv=[(measure(p,a),measure(p,b)) for p in pts]
        face([base@p for p in pts],'strap' if n.y>.995 else 'iron',uv)
    if tier:
        for z in (*RAILS,.348):
            xf=base@Matrix.Translation((0,.018,(z-.295)/math.cos(LEAN)))@Matrix.Rotation(-math.pi/2,4,'X')
            bolt(xf,.015,True)


def drift(x,y,z,rx,ry,h,tilt,n,seed,rings=2):
    """Wind-scoured lenticles with a compressed toe and irregular lobes.
    The underlying wood chart carries the finer particulate margins.
    """
    rng=random.Random(seed)
    coords=[]
    for j in range(n):
        t=math.tau*(j+rng.uniform(-.14,.14))/n
        r=1+.073*math.sin(3*t+seed)+.042*math.sin(5*t)+rng.uniform(-.076,.06)
        coords.append((r*math.cos(t),r*math.sin(t),rng.uniform(-.11,.1)))
    def project(dx,dy,dz):
        return (x+rx*dx,y+ry*dy+tilt*rx*dx,max(0,z+h*dz))
    def patch(pts):
        uv=[(.5+(p[0]-x)/max(2.6*rx,.34),.5+(p[1]-y)/max(2.66*ry,.34)) for p in pts]
        face(pts,'snow',uv,True)
    prev=[]
    for k in range(rings):
        f=k/rings
        radius=(1-f)**.71
        layer=[project(radius*u-.087*f,radius*v+.17*f,(-.045 if k==0 else .88*math.sin(f*math.pi*.59)+j)) for u,v,j in coords]
        if prev:
            for a in range(n):
                b=(a+1)%n
                patch([prev[a],prev[b],layer[b],layer[a]])
        prev=layer
    center=project(-.079,.092,.94)
    for a in range(n):
        patch([prev[a],prev[(a+1)%n],center])


def crest():
    # A narrow rim of snow on the top rail, interrupted short of the exposed end grain.
    count=(9,12,15)[tier]
    last=[]
    for i in range(count):
        f=i/(count-1)
        x=-.957+1.90*f
        z=.955+.055*math.cos(LEAN)
        y=steel_y(.955)-.0455/math.cos(LEAN)-.055*math.sin(LEAN)
        q=(.15 if i in (0,count-1) else .89+.14*math.cos(3*i))
        shoulder=.025*q
        ring=[(x,y-.028*q,z-.007),(x,y-.014*q,z+shoulder*.92),
              (x,y+.011*q,z+shoulder*.87),(x,y+.026*q,z-.007)]
        if last:
            for j in range(3):
                pts=[last[j],ring[j],ring[j+1],last[j+1]]
                face(pts,'snow',[(.5+p[0]*.493,.44+(p[1]-y)*9+(p[2]-z)*3) for p in pts],True)
        last=ring


def geometry():
    for x in STILES:shoe(x)
    for j,y in enumerate(PANELS):
        cut_board(j,Matrix.Translation((0,y,.455)))
    for j,z in enumerate(RAILS):
        board=Matrix.Translation((0,steel_y(z)-.0455/math.cos(LEAN),z))@RX
        cut_board(j+3,board)
        for x in STILES:
            bolt(board@Matrix.Translation((x,-.0275,0))@Matrix.Rotation(math.pi/2,4,'X'))
    crest()
    for k,(x,y,rx,ry,h,tilt) in enumerate(SHELVES):
        sides=[(16,20,25),(10,13,16),(9,12,15),(7,9,12)][k][tier]
        drift(x,y,.49,rx*.952,ry*.91,h,tilt,sides,71+k,2)
    drift(.914,.012,0,.193,.196,.118,-.116,(11,14,14)[tier],61,3 if tier else 2)
    if tier:
        drift(-.276,-.133,.49,.09,.014,.009,-.032,7,19,1)
        drift(.272,-.004,.49,.089,.015,.009,.024,7,11,1)
    if tier==2:
        drift(.943,-.089,0,.093,.085,.05,-.053,10,32,1)
        drift(-.896,-.162,.49,.081,.046,.017,.039,8,26,1)
        drift(.435,.114,.49,.055,.031,.012,.04,7,21,1)
        drift(-.296,-.122,.49,.05,.017,.009,-.051,7,58,1)


def shade(name,image):
    rough,metal,relief=SHADES[name]
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    node=nt.nodes['Principled BSDF']
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image;tex.location=(-660,170)
    nt.links.new(tex.outputs['Color'],node.inputs['Base Color'])
    node.inputs['Roughness'].default_value=rough
    node.inputs['Metallic'].default_value=metal
    node.inputs['Specular IOR Level'].default_value=.23
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-276,-170)
    bump.inputs['Distance'].default_value=relief
    bump.inputs['Strength'].default_value=.42
    nt.links.new(tex.outputs['Color'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],node.inputs['Normal'])
    return m


def package(stem):
    verts=[];indices={};faces=[]
    for points,*_ in facets:
        f=[]
        for p in points:
            key=tuple(round(e,6) for e in p)
            if key not in indices:
                indices[key]=len(verts)
                verts.append(Vector(p))
            f.append(indices[key])
        faces.append(f)
    # Only the snow remnant at right and the dusting at the crest set the
    # positive X and Z bounds. Keep the original feet and drainage gaps fixed.
    lo=list(map(min,zip(*verts)));hi=list(map(max,zip(*verts)))
    for p in verts:
        if p.x>.99:p.x=.99+(p.x-.99)*(.1341/(hi[0]-.99))
        if p.z>1.010:p.z=1.010+(p.z-1.010)*(.02583/(hi[2]-1.010))
        p.y=SPEC['lo'][1]+(p.y-lo[1])*(SPEC['hi'][1]-SPEC['lo'][1])/(hi[1]-lo[1])
    mesh=bpy.data.meshes.new('Weathered larch')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new('alpine/bench',mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True);ob['lpm_budget']=limit
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('ALPINE BENCH',stem,stats,flush=True)
    assert stats['tris']<=limit,stats
    assert not mesh.validate(verbose=True)
    img=bpy.data.images.load(str(WORK/'larch.jpg'))
    img.pack()
    uv=mesh.uv_layers.new(name='Plank and edge atlas')
    for name in SHADES:mesh.materials.append(shade(name,img))
    for p,(_,name,coords,soft) in zip(mesh.polygons,facets):
        p.use_smooth=soft
        p.material_index=mesh.materials.find(name)
        for i,t in zip(p.loop_indices,coords):
            uv.data[i].uv=t
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',
        export_image_format='AUTO',export_animations=False,export_yup=True)


if __name__=='__main__':
    for stem in sys.argv[sys.argv.index('--')+1:]:
        begin(stem)
        geometry()
        package(stem)
