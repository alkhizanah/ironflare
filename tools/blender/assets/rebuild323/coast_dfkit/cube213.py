"""Build island house #213 in Blender. Bake surface213.py with system Python first.
Run with -- 213 213-medium 213-high. Each file is a single packed mesh.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Matrix

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build as B
from build import K, face, poly, box, solid, rod, rectangle, edge_ring, local
from layout213 import bays
from plan import OUT, WORK


def strip(x,z,w,h,front,depth,role='lime',tint=1.,cut=.013):
    """Four short bevels on a plaster or timber member, hidden rear omitted."""
    back=rectangle(x,front+depth,z,w,h)
    shoulder=rectangle(x,front+cut,z,w,h)
    lip=rectangle(x,front,z+cut,w-2*cut,h-2*cut)
    edge_ring(back,shoulder,role,tint)
    edge_ring(shoulder,lip,role,tint)
    poly(lip,role,tint)


def wall(side):
    local(side,2.16)
    ops=bays(side)
    B.wall_body(4.32,3.5,ops)
    # The toe has its own weathering uninterrupted through the worn return.
    gaps=[(-2.194,2.194)]
    if len(ops)==2:
        x=ops[0][1]
        gaps=[(-2.194,x-.568),(x+.568,2.194)]
    for left,right in gaps:
        face(left,right,.0,.184,-.034,'wall',.934)
        poly([(left,-.034,.184),(right,-.034,.184),
              (min(2.16,right),0,.228),(max(-2.16,left),0,.228)],'wall',1.02)
    if side==3:
        # A single terracotta-lined scupper on the blind elevation.
        x=1.68
        surround=rectangle(x,-.153,3.148,.144,.109)
        throat=rectangle(x,-.153,3.17,.095,.059)
        end=rectangle(x,-.012,3.17,.095,.059)
        edge_ring(rectangle(x,.002,3.148,.144,.109),surround,'lime',.9)
        edge_ring(surround,throat,'lime',.88)
        edge_ring(throat,end,'iron',.74)
        poly(end,'iron',.12)
    for kind,x,z,w,h in ops:
        if kind=='entry':
            joinery(x,z,w,h,False)
            for s in [-1,1]:
                strip(x+s*(w/2+.042),z,.093,h,-.049,.059,'lime',.93)
            strip(x,z+h,1.274,.139,-.081,.095,'lime',.97,.018)
            B.flashing(x,z,1.306,.214,.155)
            lantern(-.076 if x<0 else .076,2.175)
            vent()
        else:
            joinery(x,z,w,h,True)
            strip(x,z+h,1.046,.122,-.083,.094,'lime',.97)
            B.flashing(x,z+.004,1.056,.164,.109)
            for s in (-1,1):
                butterfly(x,z,w,h,s)


def joinery(x,z,w,h,glass):
    depth=.212 if glass else .172
    front=rectangle(x,0,z,w,h)
    arris=rectangle(x,.025,z+.006,w-.041,h-.029)
    stop=rectangle(x,depth-.042,z+.01,w-.058,h-.047)
    rebate=rectangle(x,depth-.042,z+.057,w-.161,h-.139)
    back=rectangle(x,depth,z+.077,w-.196,h-.173)
    edge_ring(front,arris,'lime',1.)
    edge_ring(arris,stop,'lime',.79)
    edge_ring(stop,rebate,'rail',.615)
    edge_ring(rebate,back,'rail',.47)
    poly(back,'pane' if glass else 'panel',.90 if glass else 1.)
    if glass:
        box('meeting stile',x,depth-.035,z+.044,.053,.052,h-.10,'rail',.58,skip='udb')
        box('transom',x,depth-.021,z+.49*h,w-.149,.035,.038,'rail',.61,skip='lrb')
        if tier:
            for s in [-1,1]:
                box('glazing bead',x+s*.038,depth-.022,z+.076,.013,.028,h-.171,'rail',.78,skip='bdu')
                box('glazing bead',x+s*(w/2-.105),depth-.021,z+.076,.015,.039,h-.17,'rail',.61,skip='bdu')
        if tier==2:
            for s in [-1,1]:
                for b in [.086,h-.105]:
                    box('bottom bead',x+s*.197,depth-.014,z+b,.308,.031,.017,'rail',.82,skip='blr')
        return
    if tier:
        # Recessed fields are mapped from a common door chart, surrounded by
        # separate chamfered bolection mouldings following the same mask.
        bh=h-.173
        bw=w-.196
        for a,b in [(.087,.279),(.336,.505),(.586,.944)]:
            for s in [-1,1]:
                mid=x+s*.216*bw
                base=z+.077+a*bh
                size=(b-a)*bh
                outer=rectangle(mid,depth-.001,base,.308*bw,size)
                rise=rectangle(mid,depth-.017,base+.014,.308*bw-.028,size-.028)
                inner=rectangle(mid,depth-.001,base+.031,.308*bw-.062,size-.062)
                edge_ring(outer,rise,'rail',.78)
                edge_ring(rise,inner,'rail',.56)
        box('door centre',x,depth-.012,z+.072,.016,.024,h-.167,'rail',.42,skip='bdu')
    knob=x+.356
    box('keyhole plate',knob,depth-.008,z+1.138,.058,.018,.148,'iron',.96,skip='b')
    rod((knob,depth-.008,z+1.238),(knob,depth-.057,z+1.238),.024,'brass',1.05,5)
    cap=K.lathe('turned brass knob',[(.024,0),(.039,.014),(.039,.045),(.018,.055)],8 if tier else 5)
    cap.data.transform(Matrix.Translation((knob,depth-.045,z+1.238))@Matrix.Rotation(math.pi/2,4,'X'))
    solid(cap,'brass',1.1)


def butterfly(x,z,w,h,s):
    # A pivot 36mm beyond the outer reveal, with a real daylight gap and independent yaw.
    pivot=x+s*(w*.5+.035)
    yaw=.068 if s<0 else .095
    center=pivot+s*.205
    def pt(t,y,b):
        q=t+center-pivot
        return (pivot+q*math.cos(yaw)+s*(y+.071)*math.sin(yaw),
                -.071-s*q*math.sin(yaw)+(y+.071)*math.cos(yaw),z+b)
    def member(mid,b,width,height,y,deep,tone):
        box('frame',center+mid,y,b+z,width,deep,height,'rail',tone,
            tilt=(Vector((pivot,-.071,z)),-s*yaw),skip='b')
    # Back, outside returns, stiles and 3 horizontal joints of shutter frame.
    a=rectangle(0,0,0,.405,h)
    rear=[pt(xx,-.025,b) for xx,_,b in a]
    front=[pt(xx,-.117,b) for xx,_,b in a]
    edge_ring(rear,front,'rail',.76)
    poly(rear[::-1],'rail',.56)
    for sign in [-1,1]:
        left=.15 if sign>0 else -.2025
        poly([pt(left,-.117,0),pt(left+.0525,-.117,0),pt(left+.0525,-.117,h),pt(left,-.117,h)],'rail',.93)
    for start,end in [(0,.083),(h/2-.048,h/2+.048),(h-.083,h)]:
        poly([pt(-.15,-.117,start),pt(.15,-.117,start),pt(.15,-.117,end),pt(-.15,-.117,end)],'rail',.99)
    for base,end in [(.083,h/2-.048),(h/2+.048,h-.083)]:
        def inset(y):
            return [pt(-.15,y,base),pt(.15,y,base),pt(.15,y,end),pt(-.15,y,end)]
        edge_ring(inset(-.117),inset(-.054),'rail',.5)
        poly(inset(-.054),'rail',.115)
        # True angled blades in both banks. Medium adds turned-under lips,
        # High adds a bevel to catch the sun and fine brass hardware.
        step=(end-base)/7
        for n in range(7):
            b=base+step*n
            profile=[(-.106,b+.007),(-.064,b+step+.002)]
            if tier:profile.insert(0,(-.094,b+.001))
            if tier==2:profile.insert(1,(-.106,b+.0035))
            for j,((y0,z0),(y1,z1)) in enumerate(zip(profile,profile[1:])):
                q=[pt(-.15,y0,z0),pt(.15,y0,z0),pt(.15,y1,z1),pt(-.15,y1,z1)]
                # Grain follows the blade span. Shading across the lip catches dusk light.
                poly(q,'rail',[.43,.92,1.04][min(2,2-tier+j)]*(.91+.065*math.sin(n*2.1+s)),
                     [(0,0),(0,1),(1,1),(1,0)])
    for b in (.117,h-.115):
        a=pt(-s*.205,-.127,b)
        box('pintle mounting',a[0],-.047,z+b-.041,.038,.113,.082,'iron',1.21,skip='bdu' if tier<2 else 'b')
        box('strap',a[0]+s*.039,-.122,z+b-.016,.113,.023,.032,'iron',1.32,skip='bdu' if tier<2 else 'b')
        if tier:
            rod((a[0],-.131,z+b-.05),(a[0],-.131,z+b+.05),.014,'iron',1.,5)
    if tier==2:
        for b in (.042,h-.042):
            for edge in (-.169,.169):
                rod(pt(edge,-.114,b),pt(edge,-.134,b),.011,'brass',.74,4)
    if tier:
        member(s*.02,-.029,.019,.091,-.132,.027,.4)
        box('dog',*pt(s*.02,-.156,.024),.059,.027,.022,'iron',1.35,skip='b')


def lantern(x,z):
    box('iron escutcheon',x,-.018,z+.093,.063,.042,.18,'iron',1.21,skip='bdu' if tier<2 else 'b')
    box('bracket',x,-.083,z+.17,.027,.173,.024,'iron',1.3)
    sides=6 if tier else 5
    y=-.154
    solid(K.prism('amber glass',sides,.079,.197,(x,y,z-.123),radius_top=.104),'lamp',.98,skip='ud')
    solid(K.lathe('tinned copper shade',[(.135,.073),(.135,.094),(.036,.157),(.028,.181)],sides,(x,y,z)),'iron',1.22)
    solid(K.lathe('bottom collar',[(.032,-.16),(.096,-.128),(.096,-.111)],sides,(x,y,z)),'iron',.89)
    for j in range(sides):
        t=math.tau*j/sides
        if not tier and math.sin(t)>.25:continue
        bottom=(x+.079*math.cos(t),y+.079*math.sin(t),z-.122)
        top=(x+.104*math.cos(t),y+.104*math.sin(t),z+.075)
        rod(bottom,top,.009,'iron',.94,4)
    if tier==2:
        solid(K.lathe('finial',[(.015,-.211),(.03,-.182),(.021,-.151)],6,(x,y,z)),'iron',1.4)


def vent():
    x=.02
    strip(x,2.907,.246,.236,-.065,.072,'lime',.911)
    face(x-.088,x+.088,2.938,3.111,-.066,'vent',.83)
    if tier==2:
        for j in range(4):
            box('ceramic bar',x-.054+j*.036,-.071,2.94,.009,.013,.165,'lime',.84,skip='bdu')


def flue():
    x,y,z=-1.463,1.402,3.3
    box('flash',x,y,z,.724,.724,.133,'lime',.77,skip='d')
    solid(K.chamfer(K.box('shaft',(.661,.661,.905),(x,y,z+.121),0,(.964,.964)),.029),
          'lime',.94,skip='d')
    box('drip',x,y,4.29,.746,.746,.092,'lime',.95,bevel=.016 if tier==2 else 0,skip='d')
    box('flue core',x,y,4.381,.441,.441,.139,'iron',.23,skip='du')
    for sx in (-1,1):
        for sy in (-1,1):
            box('pillet',x+.235*sx,y+.235*sy,4.38,.102,.102,.14,'lime',.78,skip='du')
    box('cap lip',x,y,4.513,.725,.725,.055,'lime',.9,bevel=.01 if tier==2 else 0)
    solid(K.box('stone pyramid',(.72,.72,.135),(x,y,4.565),0,(.062,.062)),'lime',.99,skip='d')


def package(stem):
    data=B.spec['213']
    verts=[];idx={};faces=[]
    for points,*_ in B.records:
        f=[]
        for p in points:
            key=tuple(round(e,6) for e in p)
            if key not in idx:
                idx[key]=len(verts)
                verts.append(p)
            f.append(idx[key])
        faces.append(f)
    lower=Vector(map(min,zip(*verts)));upper=Vector(map(max,zip(*verts)))
    for v in verts:
        for a in range(3):
            v[a]=data['lo'][a]+(data['hi'][a]-data['lo'][a])*(v[a]-lower[a])/(upper[a]-lower[a])
    mesh=bpy.data.meshes.new('Cycladic cottage')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new('islands/cube1',mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    ob['lpm_budget']=B.cap
    bpy.context.view_layer.update()
    stats=K.stats(ob)
    print('COAST',stem,stats,flush=True)
    assert stats['tris']<=B.cap,stats
    maps={}
    for key in ['wall','trim']:
        img=bpy.data.images.load(str(WORK/(key+'213.jpg')))
        img.pack()
        maps[key]=img
    layer=mesh.uv_layers.new(name='Masonry and joinery')
    colors=mesh.color_attributes.new(name='Col',type='FLOAT_COLOR',domain='CORNER')
    slots={}
    for p,(points,uv,tint,role,smooth) in zip(mesh.polygons,B.records):
        key={'leaf':'wood','panel':'wood','rail':'wood','tiles':'lime','vent':'lime'}.get(role,role)
        if key not in slots:
            slots[key]=len(slots)
            mesh.materials.append(B.material(key,maps['wall' if key=='wall' else 'trim']))
        p.material_index=slots[key]
        p.use_smooth=smooth
        for l,tc in zip(p.loop_indices,uv):
            layer.data[l].uv=tc
            colors.data[l].color=(*tint,1)
    mesh.color_attributes.active_color=colors
    assert not mesh.validate(verbose=True)
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    # KHR glTF stores Col in COLOR_0. Expose the unmodulated base texture to
    # the exporter so the loader multiplies it by the interpolated corner colour once.
    for mat in mesh.materials:
        nt=mat.node_tree
        tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
        nt.links.new(tex.outputs['Color'],nt.nodes['Principled BSDF'].inputs['Base Color'])
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',
        export_image_format='AUTO',export_vertex_color='ACTIVE',export_animations=False,export_yup=True)


if __name__=='__main__':
    for name in sys.argv[sys.argv.index('--')+1:]:
        tier=['213','213-medium','213-high'].index(name)
        B.start(213)
        bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
        B.cap=int(B.cap*(1+.5*tier))
        for a in range(4):
            wall(a)
        local()
        B.roof(3.3)
        flue()
        package(name)
