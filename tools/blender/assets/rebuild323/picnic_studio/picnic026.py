"""Alpine picnic table, -Y front. All lumber sizes in metres."""
from charts import CHART,SIZE,BOARDS
from mathutils import Vector
from math import sin,cos,pi,sqrt

vertices,faces,uvs,materials,smooth=[],[],[],[],[]
ids={}
UV=[(0,0),(1,0),(1,1),(0,1)]
def face(p,tag,uv=None,soft=False):
    if uv is None:
        uv=UV if len(p)==4 else [(.5+.475*cos(j*2*pi/len(p)),.5+.475*sin(j*2*pi/len(p))) for j in range(len(p))]
    x,y,w,h=CHART[tag]
    uvs.extend([((x+4+(w-8)*u)/SIZE,(y+4+(h-8)*v)/SIZE) for u,v in uv])
    indices=[]
    for pt in p:
        pt=tuple(round(a,7) for a in pt)
        if pt not in ids:
            ids[pt]=len(vertices)
            vertices.append(pt)
        indices.append(ids[pt])
    assert len(set(indices))==len(indices)
    faces.append(indices)
    smooth.append(soft)
    materials.append({'pin':2,'snow':1}.get(tag,0))
def count():return sum(len(p)-2 for p in faces)

def beam(a,b,V,W,w,h,tag,cut=.007,cap='end',top=None,remove=()):
    # A sawn section with four eased edges. End grain gets its own projection.
    r=w/2;t=h/2
    profile=[(-r+cut,-t),(r-cut,-t),(r,-t+cut),(r,t-cut),(r-cut,t),(-r+cut,t),(-r,t-cut),(-r,-t+cut)]
    if not cut:profile=[(-r,-t),(r,-t),(r,t),(-r,t)]
    def ring(o):return [Vector(o)+Vector(V)*v+Vector(W)*z for v,z in profile]
    A,B=ring(a),ring(b)
    uv=[(.5+v/w,.5+z/h) for v,z in profile]
    if top is not None:
        idx=int(top[-1])
        if idx%3==0:uv=[(1-u,v) for u,v in uv]
        if idx in (1,4,6,8):uv=[(.06+.79*u,.14+.85*v) for u,v in uv]
        if idx in (2,5):uv=[(.25+.73*u,.29+.685*v) for u,v in uv]
    if 'a' not in remove:face(A[::-1],cap,uv[::-1])
    if 'b' not in remove:face(B,cap,uv)
    for j,(v,z) in enumerate(profile):
        k=(j+1)%len(profile)
        V2,Z2=profile[k]
        mat=top if top and z==Z2==t else tag
        def tex(u,v0,z0):
            if mat==top:return u,.5+v0/(w-2*cut)
            if abs(z-Z2)<.00001:return u,.5+v0/w
            return u,.5+z0/h
        coords=[tex(u,*profile[s]) for u,s in ((0,j),(0,k),(1,k),(1,j))]
        face([A[j],A[k],B[k],B[j]],mat,coords)

def pin(x,y,z,sign,r,n):
    # Cast zinc washer with a shallow, domed carriage bolt.
    def loop(t,rad):
        return [(x+sign*t,y+rad*cos(j*2*pi/n),z+sign*rad*sin(j*2*pi/n)) for j in range(n)]
    a,b=loop(-.001,r),loop(.0048,r*.881)
    if tier:
        for j in range(n):face([a[j-1],a[j],b[j],b[j-1]],'pin')
    else:b=loop(.0006,r)
    face(b,'pin',[(.5+.49*cos(j*2*pi/n),.5+.49*sin(j*2*pi/n)) for j in range(n)])

def joinery():
    X,Y,Z=(1,0,0),(0,1,0),(0,0,1)
    for i,(y,_) in enumerate(BOARDS):
        z=.80 if i<5 else .46
        beam((-1.08,y,z),(1.08,y,z),Y,Z,.144 if i<5 else .16,.08,
             'edge' if i in (0,2,4,5) else 'alt',.007,'cap' if i%2 else 'end','top%d'%i)
    for sign in (-1,1):
        x=.78*sign
        for side in (-1,1):
            beam((x,.571*side,-.01622),(x,.243*side,.741),X,Y,.1,.115,
                 'leg',.005 if tier else 0,'dark',remove='ab')
            pin(.83*sign,.4016*side,.375,sign,.021,6 if tier<2 else 8)
        beam((x,-.4,.719),(x,.4,.719),(-1,0,0),Z,.12,.092,'bearer',.006 if tier else 0,'end')
        beam((x-.019*sign,-.88,.373),(x-.019*sign,.88,.373),(-1,0,0),Z,.094,.105,
             'bearer',.006 if tier else 0,'end')
        for side in (-1,1):pin(sign*.84,.252*side,.717,sign,.018,6 if tier<2 else 8)
        a=(sign*.762,0,.385);b=(0,0,.726)
        if sign>0:a,b=b,a
        beam(a,b,Y,Z,.08,.076,'brace',.004 if tier==2 else 0,'dark',remove='ab')
    if tier==2:
        beam((0,-.047,.722),(0,.047,.722),(-1,0,0),Z,.074,.069,'leg',0,'pin')

def drift(cx,cy,z,rx,ry,depth,seed,rows,cols):
    # Each cross-section has its own width, heading, shoulders and crown height.
    # The outer boundary sinks into the timber. Smooth normals only interpolate
    # the surface of the deposit. The nine board textures carry the wispy edge.
    rowspec=[[(cx-rx,cy,z-.0014)]]
    for j in range(rows):
        t=(j+1)/(rows+1)
        u=-cos(pi*t)
        envelope=sin(pi*t)
        left=.966+.243*sin(3.84*j+2.5*seed)
        right=.935+.251*cos(1.98*seed-4.89*j)
        strip=[]
        for q in range(cols):
            f=q/(cols-1)
            a=2*f-1
            phase=j*1.62+q*2.25+seed*6.87
            x=cx+rx*(u+.026*sin(j*2.25+seed)*envelope)
            y=cy+ry*envelope*(a*(left if f<.5 else right)+.067*cos(phase))
            h=depth*envelope**.92*(1-abs(a)**2.2)**.82*(.846+.18*cos(phase)+.142*sin(j*3+seed))
            if q==0 or q==cols-1:h=-.0014
            strip.append((x,y,z+h))
        rowspec.append(strip)
    rowspec.append([(cx+rx,cy,z-.0014)])
    peak=max(v[2]-z for row in rowspec for v in row)
    for row in rowspec:
        for j,(x,y,h) in enumerate(row):
            if h>z:row[j]=(x,y,z+(h-z)*depth/peak)
    def patch(tri):
        uv=[(.5+.433*(x-cx)/rx,.5+.381*(y-cy)/ry) for x,y,h in tri]
        face(tri,'snow',uv,True)
    for i in range(1,len(rowspec)):
        a,b=rowspec[i-1],rowspec[i]
        for j in range(cols-1):
            if len(a)==1:patch([a[0],b[j],b[j+1]])
            elif len(b)==1:patch([a[j],b[0],a[j+1]])
            else:patch([a[j],b[j],b[j+1],a[j+1]])

def powder():
    # Powder bridges a few drainage gaps near the centre of each deposit.
    # Lower remnants cling to individual boards outside this central patch.
    drift(-.473,.022,.84,.302,.24,.06126,42,(8,9,11)[tier],(6,8,9)[tier])
    drift(.791,.158,.84,.133,.145,.043,62,(4,6,8)[tier],(5,5,7)[tier])
    drift(-.296,-.094,.84,.157,.084,.035,29,3 if not tier else 4,3)
    drift(-.583,.23,.84,.128,.078,.033,46,3 if not tier else 4,3)
    for i,(y,drifts) in enumerate(BOARDS):
        z=.84 if i<5 else .5
        for k,(cx,rx,dy,ry,d) in enumerate(drifts):
            if i<5:
                if i==0 and k:continue
                rows=(3,4,5)[tier]
                cols=(3,3,3)[tier]
                drift(cx,y+dy,z,rx*.984,ry*.913,d*(.58 if k else .626),i*13+k*7+5,rows,cols)
            else:
                drift(cx,y+dy,z,rx*.923,ry*.95,d*.932,i*13+5,(3,5,6)[tier],(4,4,5)[tier])
    for s in (-1,1):
        for f in (-1,1):
            # A little powder on the clear face of the seat bearer.
            drift(.761*s,.468*f,.4255,.041,.052,.018,24+s+f,2+tier,3)
            # Wind-scoured crescent climbing the outside of the leg.
            x=(.797+.004*f)*s
            y=(.617+.004*s)*f
            n=7+2*tier
            a=[]
            for i in range(n):
                t=2*pi*i/n
                w=1+.17*sin(3*t+s+f)
                a.append((x+.077*w*cos(t),y+.049*w*sin(t),-.009))
            if tier==2:
                b=[(x+(X-x)*.62,y+(Y-y)*.53,.014+.007*sin(5*j)) for j,(X,Y,Z) in enumerate(a)]
                for j in range(n):face([a[j-1],a[j],b[j],b[j-1]],'snow',soft=True)
                a=b
            top=(.808*s,.601*f,.036+.006*s-.006*f)
            for j in range(n):face([a[j-1],a[j],top],'snow',soft=True)

def make():
    for fn in (joinery,powder):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    objmesh=bpy.data.meshes.new('026 | larch table')
    objmesh.from_pydata(vertices,[],faces)
    objmesh.update()
    obj=bpy.data.objects.new('026 | picnic',objmesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/picnic_studio/picnic026.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Sawn larch',.735,0),('Snow',.81,0),('Carriage bolts',.49,.5)]:
        mat=bpy.data.materials.new('026 | '+name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-325,375)
        tx.image=atlas
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        objmesh.materials.append(mat)
    objmesh.polygons.foreach_set('material_index',materials)
    objmesh.polygons.foreach_set('use_smooth',smooth)
    uv=objmesh.uv_layers.new(name='Picnic')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not objmesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n

result=make()
