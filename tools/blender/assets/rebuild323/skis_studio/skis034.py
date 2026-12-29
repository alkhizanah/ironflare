"""Steam-bent ash skis and harnesses. Metres, -Y front."""
from charts import CHART,SIZE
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
    materials.append({'shaft':2,'ring':2,'snow':1,'toe':2,'heel':2,'cap':2,'buckle':2,'belt':3,'wrist':3,'grip':3}.get(tag,0))
def count():return sum(len(p)-2 for p in faces)

# All control points follow the captured layout. Keep a clear gap at the shovel.
positions=(-.48,.02,.50)
slants=(-.058,.085,.033)
def skis():
    for j in range(6):
        p=j//2
        slant=slants[p]
        x=positions[p]+(.063 if j%2 else -.063)
        height=(1.674,1.676,1.6792)[p]
        widths=[(.054,.045,.059),(.052,.041,.058),(.056,.046,.058)][p]
        first,waist,nose=widths
        def centre(z):return .014-.012*z+.008*sin(4*z+1.65)
        def pos(a,b,z):return (x+a+z*slant,centre(z)+b,z)
        knots=[(.016,first),(.73,waist),(1.342,nose-.004)]
        if tier==2:knots.extend([(1.095,waist+.006)])
        
        rings=[(z,0,w,.014 if z<1.1 else .011,.0) for z,w in sorted(knots)]
        # Bend about an elliptical mould. Offset both faces along the local normal
        # so the end of the shovel retains its thickness right around the turn.
        samples=[[.19,.40,.61,.80,.929,1.0],
                 [.17,.33,.49,.65,.78,.879,.952,1.0],
                 [.14,.27,.40,.53,.65,.74,.825,.887,.944,.983,1.0]][tier]
        angle=1.166
        for t in samples:
            a=t*angle
            thick=.0106-.0032*t
            z=1.342+(height-1.342-.0074*sin(angle))*sin(a)/sin(angle)
            d=-(.118+.004*p)*(1-cos(a))/(1-cos(angle))
            w=nose*(1-.04*(1-t))*sqrt(1-(max(0,t-.57)/.436)**2)
            rings.append((z,d,w,thick,a))
        rows=[]
        for z,d,w,th,a in rings:
            rows.append([pos(l*w,d+k*th*cos(a),z+k*th*sin(a)) for l,k in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        for i,(A,B) in enumerate(zip(rows,rows[1:])):
            a=rings[i][0]/height;b=rings[i+1][0]/height
            for k,tag in enumerate((f'ash{j}','edge',f'ash{6+p}','edge')):
                q=(k+1)%4
                face([A[k],A[q],B[q],B[k]],tag,[(0,a),(1,a),(1,b),(0,b)],k in (0,2))
        face(rows[-1],'snow')
        face(rows[0][::-1],'edge')
        harness(pos)

def harness(pos):
    def plate(tag,z,w,h,depth,rounding):
        path=[(-w,z),(w,z),(w,z+h-rounding)]
        if rounding:path+=[(w-rounding,z+h),(-w+rounding,z+h)]
        path+=[(-w,z+h-rounding)]
        coords=[(.5+u/(2*w),(v-z)/h) for u,v in path]
        a=[pos(u,-(depth if tier else .0155),v) for u,v in path]
        b=[pos(u,-.012,v) for u,v in path]
        face(a,tag,coords)
        for i in range(len(a)):
            if not tier or (tier==1 and i==1):continue
            face([a[i-1],b[i-1],b[i],a[i]],'ring')
    plate('toe',.844,.026,.161,.020,.017)
    plate('heel',.554,.033,.062,.029,.007 if tier else 0)
    n=(5,6,8)[tier]
    def arch(t,f,z):
        a=pi*t
        return pos(-(.039+.024*sin(a)+f)*cos(a),-.01-(.076+f)*sin(a),z+.018*sin(a))
    for i in range(n):
        t=i/n;u=(i+1)/n
        U=[(t,0),(u,0),(u,1),(t,1)]
        a,b,c,d=[arch(k,0,.835+.049*l) for k,l in U]
        face([a,b,c,d],'belt',U,True)
        if tier:
            g,h=[arch(k,-.006,.835+.049*l) for k,l in U[2:]]

            face([d,c,g,h],'snow' if .23<t<.65 else 'wrist')

    if tier==2:
        # Return flange of the nickel clasp.
        L=[(.164,.836),(.282,.836),(.282,.887),(.164,.887)]
        M=[(.18,.844),(.265,.844),(.265,.88),(.18,.88)]
        for i in range(4):
            face([arch(u,.004,z) for u,z in [L[i-1],L[i],M[i],M[i-1]]],'buckle')

def poles():
    for j,(foot,top,sign) in enumerate([(-.65,-.717,-1),(-.306,-.308,1),(-.147,-.117,-1),(.19,.272,1),(.331,.36,-1),(.67,.721,1)]):
        def pole(z,dx=0,dy=0):
            k=z/1.13
            return (foot+(top-foot)*k+dx,-.078+.04*k+dy,z)
        def circle(z,r,n):
            return [pole(z,r*cos(2*pi*i/n),r*sin(2*pi*i/n)) for i in range(n)]
        n=[4,5,6][tier]
        rings=[(.019,.008,'shaft'),(.986,.009,'ring'),(.989,.019,'grip'),(1.128,.022,'grip')]
        if tier==2:rings=[*rings[:-1],(1.115,.026,'grip'),(1.128,.024,'grip')]
        for (z,r,tag),(Z,R,_) in zip(rings,rings[1:]):
            A=circle(z,r,n);B=circle(Z,R,n)
            for i in range(n):face([A[i-1],A[i],B[i],B[i-1]],tag,soft=Z-z>.03)
        face(B,'grip')
        # Short, returning wrist loop. Cant the two interior loops toward the
        # viewer so they never interfere with the adjacent pole.
        out=(.05525,.052,.048,.034,.033,.05284)[j]
        knots=[(1.117,.013),(1.014,.88),(.957,1),(.946,.74),(.958,.44),(1.089,.24),(1.111,.011)]
        if tier:knots[3:4]=[(.945,.94),(.94,.73),(.945,.53)]
        def wrist(z,x,side):
            return pole(z,sign*((out-.003)*x+side*.0047),-.013-(.069 if j in (3,4) else .019)*x+.002*side)
        rows=[[wrist(z,x,k) for k in (-1,1)] for z,x in knots]
        for A,B in zip(rows,rows[1:]):face([*A,*B[::-1]],'wrist')
        # Spoked snow baskets sit just above the planted points.
        n=(7,10,11)[tier]
        a=circle(.135,.054,n);b=circle(.143,.042,n)
        for i in range(n):
            face([a[i-1],a[i],b[i],b[i-1]],'ring')

        for k in range(2):
            h=.140+.001*k
            face([pole(h,l,w) if not k else pole(h,-w,l) for l,w in [(-.046,-.005),(.046,-.005),(.046,.005),(-.046,.005)]],'ring')

def snow():
    for p,x in enumerate(positions):
        n=(8,12,16)[tier]
        def pt(i,d):
            t=i*2*pi/n
            s=1+.065*sin(5*t+p)*sin(2*t)
            return (x+.237*s*d*cos(t),-.01+(.15862 if p==0 else .15868)*d*s*sin(t),0)
        base=[pt(i,1) for i in range(n)]
        mid=[(X,Y,.056+.011*sin(5*i+p)) for i,(X,Y,z) in enumerate(pt(i,.65) for i in range(n))]
        top=(x-.013,.012,.084)
        for i in range(n):
            face([base[i-1],base[i],mid[i],mid[i-1]],'snow',soft=True)
            face([mid[i-1],mid[i],top],'snow',soft=True)

def make():
    for fn in (skis,poles,snow):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    objmesh=bpy.data.meshes.new('034 | ash skis')
    objmesh.from_pydata(vertices,[],faces)
    objmesh.update()
    obj=bpy.data.objects.new('034 | skis',objmesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/skis_studio/skis034.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Honey ash',.60,0),('Snow',.81,0),('Steel',.52,.42),('Leather',.7,0)]:
        mat=bpy.data.materials.new('034 | '+name)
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
    uv=objmesh.uv_layers.new(name='Skis')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not objmesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n

result=make()
