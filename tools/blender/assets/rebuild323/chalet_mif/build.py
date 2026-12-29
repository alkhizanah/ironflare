"""Ironflare Alpine chalet #011. Run run.sh from the repository root."""
import sys,bpy,json
from pathlib import Path
from math import tau,cos,sin,pi
from mathutils import Vector as V
from mathutils.geometry import tessellate_polygon
from collections import Counter
sys.dont_write_bytecode=True
sys.path[:0]=[str(Path(__file__).parent),'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons']
from MifBlender.ops_create import op_create_mesh
from plan import *
spec=json.loads((OUT.parent/'spec.json').read_text())['011']
X=V((1,0,0));Y=V((0,1,0));Z=V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
def turn(side=0,d=0):
    global frame
    frame=(*((1,0),(0,1),(-1,0),(0,-1))[side],d)
def face(pts,m,uv=None):
    a,b,d=frame
    if uv is None:
        normal=(V(pts[1])-V(pts[0])).cross(V(pts[2])-V(pts[0]))
        axis=max(range(3),key=lambda j:abs(normal[j]))
        axes=[j for j in range(3) if j!=axis]
        def size(j):return max(p[j] for p in pts)-min(p[j] for p in pts)
        if m in ('oak','dark','larch','fascia') and size(axes[0])<size(axes[1]):axes.reverse()
        def span(j):
            low=min(p[j] for p in pts)
            return [(p[j]-low)/max(.00001,size(j)) for p in pts]
        uv=list(zip(*map(span,axes)))
        if m in ('oak','dark','larch','fascia'):
            tile=(sum(pts[0])*7.131)%1
            extent=min(1,.16+size(axes[0])*.135)
            uv=[(tile*(1-extent)+u*extent,v) for u,v in uv]
    ox,oy,w,h=ATLAS[m]
    uvs.append([((ox+2.5+u*(w-5))/2048,1-(oy+2.5+(1-v)*(h-5))/2048) for u,v in uv])
    ids=[]
    for x,y,z in pts:
        p=(round(a*x-b*(y-d),6),round(b*x+a*(y-d),6),round(z,6))
        ids.append(verts.setdefault(p,len(verts)))
    faces.append(ids)
    smooth.append(m in ('snow','cornice'))
    budget[stage]+=len(pts)-2

def quad(a,b,y,z,h,m,uv=None):
    face([(a,y,z),(b,y,z),(b,y,h),(a,y,h)],m,uv)
def block(a,b,f,d,z,h,m,skip='',skin=None):
    p=[(x,y,t) for t in (z,h) for x,y in ((a,f),(b,f),(b,d),(a,d))]
    for q,idx in zip('frbltu',[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if q not in skip:face([p[j] for j in idx],skin if q=='f' and skin else m)
def beam(a,b,w,h,m='dark',guide=X,skip='',tip=None):
    direction=V(b)-V(a)
    n=direction.normalized()
    v=n.cross(guide).normalized();u=v.cross(n)
    p=[V(a)+u*i*w*.5+v*j*h*.5 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    q=[v+direction for v in p]
    for i in range(4):
        if str(i) not in skip:face([p[i-1],q[i-1],q[i],p[i]][::-1],m,[(0,1),(1,1),(1,0),(0,0)])
    if 'b' not in skip:face(p[::-1],tip or m,UV)
    if 'e' not in skip:face(q,tip or m,UV)
def ring(a,b,z,h,d,f,m):
    u=[(a,d,z),(b,d,z),(b,d,h),(a,d,h)]
    v=[(x,f,t) for x,_,t in u]
    for i in range(4):face([u[i-1],u[i],v[i],v[i-1]],m,UV)
def carved(x,y,width,id):
    # A true through-cut on each plank. Clockwise inner loop, plus the four
    # rail-hidden bearing edges where the carving is mortised into its rails.
    scale=width/.40
    side=[(.163,0),(.163,.131),(.083,.249),(.199,.497),(.086,.748),(.163,.879),(.163,1)]
    if tier==0:side=[side[i] for i in (0,2,3,4,6)]
    if tier>=1:
        side=[(.17,0),(.17,.116),(.108,.186),(.093,.261),(.175,.407),(.2,.504),(.174,.599),(.093,.741),(.107,.825),(.17,.89),(.17,1)]
    if tier==1:side=[v for j,v in enumerate(side) if j not in (2,8)]
    if tier==2:
        side.insert(4,(.114,.318))
    outer=[(j*scale,k) for j,k in side]+[(-j*scale,k) for j,k in side[::-1]]
    if id%2:
        # Pierced fir silhouette, narrower tiers near its crown.
        hole=[(0,.691),(.095,.525),(.045,.525),(.108,.415),(.025,.415),(.025,.348),(-.025,.348),(-.025,.415),(-.108,.415),(-.045,.525),(-.095,.525)]
        if tier:
            hole=[(0,.703),(.076,.578),(.042,.58),(.101,.498),(.057,.501),(.127,.405),(.027,.412),(.027,.34),(-.027,.34),(-.027,.412),(-.127,.405),(-.057,.501),(-.101,.498),(-.042,.58),(-.076,.578)]
        hole=[(a*scale,b) for a,b in hole]
    else:
        n=(8,12,20)[tier]
        hole=[]
        for j in range(n):
            a=-j*tau/n
            radius=1 if j%2==0 else .33
            if tier==2:
                radius=(1,.69,.276,.69)[j%4]
                a+=pi/2
            hole.append((.122*cos(a)*radius*scale,.501+.155*sin(a)*radius))
    uv=outer+hole
    triangles=tessellate_polygon([[V(p) for p in path] for path in (outer,hole)])
    assert len(triangles)==len(uv),(id,len(triangles),len(uv))
    def point(j,f):return (x+uv[j][0],y+f,3.676+uv[j][1]*1.012)
    for j,k,l in triangles:
        a,b,c=uv[j],uv[k],uv[l]
        area=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        assert abs(area)>1e-7,(a,b,c)
        idx=[j,k,l] if area>0 else [l,k,j]
        for f in (-.035,.035):
            if f>0:idx=idx[::-1]
            face([point(q,f) for q in idx],'carve'+str(id%4),[(.5+uv[q][0]/width,uv[q][1]) for q in idx])
    for loop in (range(len(outer)),range(len(outer),len(uv))):
        for i,j in enumerate(loop):
            q=loop[i-1]
            if uv[q][1]==uv[j][1] and uv[q][1] in (0,1):continue
            face([point(j,-.035),point(q,-.035),point(q,.035),point(j,.035)],'dark',UV)
def balcony():
    global stage
    stage='carved boards'
    turn()
    for section in range(4):
        for j in range(5):
            x=-5.10+2.55*section+.11+(j+.5)*.466
            carved(x,-5.219,.404,j)
    for i in (1,3):
        turn(i,5.1)
        for j in range(2):carved((1 if i==3 else -1)*(4.486+j*.401),0,.345,j)
        stage='frame'
        a,b=(4.17,5.21) if i==3 else (-5.21,-4.17)
        block(a,b,-.103,.103,4.675,4.794,'oak','lr')
        block(a,b,-.067,.067,3.55,3.695,'larch','lr')
        block(a,b,-.094,.094,4.794,4.845,'cornice','ulr')
        stage='carved boards'
    stage='frame'
    turn()
    block(-5.19,5.19,-5.228,-4.17,3.356,3.54,'dark','b')
    # A separate mounting beam beneath the bottom rail, joists and knee braces.
    block(-5.22,5.22,-5.312,-5.021,3.155,3.432,'dark')
    block(-5.204,5.204,-5.321,-5.106,3.53,3.692,'larch','u')
    block(-5.285,5.285,-5.357,-5.069,4.675,4.798,'larch')
    for j in range(5):
        x=-5.10+j*2.55
        block(x-.108,x+.108,-5.359,-5.086,3.435,4.675,'oak','ut','post')
        # Keep the central knee well clear of the lintel. Project the checked
        # joist ends past the dark face beam, as on the carved chalet.
        x = (-4.895,-2.55,0,2.55,4.895)[j]
        block(x-.179,x+.179,-5.448,-4.02,2.933,3.30,'dark','bt','end')
        beam((x,-4.004,(2.653,2.881,2.973,2.881,2.653)[j]),(x,-5.244,3.09),.262,.229,'dark',skip='be')
        if tier:
            for z in (3.53,4.574):
                pin(x,-5.36,z,.035,6)
    for i in range(8+tier*4):
        n=8+tier*4
        def station(j):
            x=-5.235+10.47*j/n
            h=4.894+.014*sin(3.27*x)+.017*cos(7*x)-.044*(j in (0,n))
            return [(x,-5.37,4.787),(x,-5.314,h),(x,-5.119,h+.005),(x,-5.071,4.79)]
        a,b=station(i),station(i+1)
        for j in range(3):face([a[j],b[j],b[j+1],a[j+1]],'snow' if j==1 else 'cornice',UV)
        if i==0:face(a,'snow',UV)
        if i==n-1:face(b[::-1],'snow',UV)

def pin(x,d,z,r,n):
    for i in range(n):
        def p(j):return (x+r*cos(j*tau/n),d,z+r*sin(j*tau/n))
        face([p(i),p(i+1),(x,d-.023,z)],'iron',[(0,0),(1,0),(.5,1)])

def window(x,z,w,h,wall):
    a,b=x-w/2,x+w/2
    ring(a,b,z,z+h,0,.183,'reveal')
    # Five distinct reflections read across the front facade.
    variant=(1+(x>0)-(x<0) if z>3 else 3+int(x>0))
    quad(a,b,.183,z,z+h,f'glass{(variant+wall*2)%6}',UV if not wall%2 else [(1-u,v) for u,v in UV])
    # A hinged pair stands off the wall, with real centre rails above Low.
    for u in (a-.719,b+.054):
        block(u,u+.665,-.122,.001,z-.016,z+h+.009,'green','b','shutter')
        if tier:
            v=z+h*.5
            block(u+.055,u+.61,-.145,-.12,v-.05,v+.05,'green','blr')
        if tier==2:
            for v in (z+.165,z+h-.175):
                block(u+.045,u+.62,-.15,-.12,v,v+.034,'iron','b')
    block(a-.115,b+.115,-.178,.01,z-.112,z+.005,'larch','b')
    block(a-.091,b+.091,-.099,.018,z+h,z+h+.096,'oak','b')
    if tier:
        block(x-.026,x+.026,.126,.184,z+.083,z+h-.083,'larch','btu')
        block(a+.073,b-.073,.132,.181,z+h*.5-.027,z+h*.5+.027,'larch','blr')
    if tier==2:
        block(a-.048,b+.048,-.17,.004,z+.005,z+.044,'cornice','bu')
def door():
    ring(-.738,.738,.049,2.713,0,.19,'dark')
    quad(-.738,.738,.19,.049,2.713,'door')
    for x in (-.799,.739):block(x,x+.061,-.069,.01,.022,2.718,'oak','but')
    block(-.92,.92,-.153,.018,2.704,2.846,'dark','b')
    block(-.844,.844,-.242,.191,0,.06,'quoin','bu')
    for v in (.511,2.185):
        block(-.715,.683,.137,.195,v,v+.101,'iron','b')
        if tier:
            for x in (-.616,.519):pin(x,.136,v+.052,.022,5)
    block(.469,.547,.121,.194,1.085,1.374,'iron','b')
    pin(.504,.117,1.267,.054,6)

def walls():
    global stage
    for s in range(4):
        for up in (0,1):
            stage='walls'
            hx,hy=(5.40,4.20) if up else (5.36,4.03)
            a,d=(hy,hx) if s%2 else (hx,hy)
            turn(s,d)
            openings=fenestration(s,up)
            if not s and not up:openings.append((0,.049,1.476,2.664))
            low,high=(3.335,6.818 if s%2 else 6.565) if up else (-.99998,3.375)
            limits=sorted({low,high,*[v for _,z,_,h in openings for v in (z,z+h)]})
            def panel(l,r,z,h):
                timber=up and s%2==0
                def uv(u,v):
                    if timber:return (.5+u/10.80,(v-low)/((4.736 if not s and h<=4.736 else high)-low))
                    return (.5+u/10.8,(v+.99998)/7.84)
                quad(l,r,0,z,h,('shade' if not s and h<=4.736 else 'siding') if timber else 'masonry',[uv(u,v) for u,v in ((l,z),(r,z),(r,h),(l,h))])
            for z,h in zip(limits,limits[1:]):
                l=-a
                for x,v,w,b in sorted(openings):
                    if z>=v and h<=v+b+.0001:
                        panel(l,x-w/2,z,h)
                        l=x+w/2
                panel(l,a,z,h)
            stage='fenestration'
            for x,z,w,h in openings:
                if z<.10:door()
                else:window(x,z,w,h,s)
        stage='walls'
        block(-a-.08,a+.08,-.132,.212,3.257,3.494,'dark','blr')
        if not s%2:
            points=[(-5.4,0,6.565),(5.4,0,6.565),(5.4,0,6.862),(0,0,8.933),(-5.4,0,6.862)]
            face(points,'gable',[(.5+x/10.8,(z-6.565)/2.37) for x,_,z in points])
            block(-5.43,5.43,-.123,.019,6.489,6.65,'dark','b')
            block(-.115,.115,-.109,.004,6.64,8.89,'oak','but')
    turn()
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*5.399,sy*4.189
            block(x-.108,x+.108,y-.107,y+.107,3.32,6.757,'oak','tu')
            for j in range(6):
                a,b=(.68,.448) if j%2 else (.432,.702)
                x0,x1=sorted((sx*(5.418-a),sx*5.418))
                y0,y1=sorted((sy*(4.1-b),sy*4.1))
                invisible=('l' if sx>0 else 'r')+('b' if sy<0 else 'f')
                block(x0,x1,y0,y1,j*.535,(j+1)*.535,'quoin',invisible+('u' if j==5 else 'ut'))

def roof():
    global stage
    stage='roof'
    turn()
    # The roof deck and triangular verge are surveyed independently of the
    # upper wall. Timber is visible between the rolled snow lip and eaves.
    def under(x):return 8.879-.385*abs(x)
    for sx in (-1,1):
        # Folded metal downpipes, elbowed from the eave gutter into the
        # timber stile. Each open pipe terminates at finished grade.
        for sy in (-1,1):
            y=sy*4.056
            x=5.481*sx
            def tube(a,b,mitre=0):
                return [(a+dx*.066,y+dy*.066,b-mitre*sx*dx) for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
            # The short return clips to a deep verge rafter at this station.
            sections=[tube(x,0),tube(x,5.997,.021),tube(6.705*sx,6.128,.021),tube(6.705*sx,6.351)]
            for u,v in zip(sections,sections[1:]):
                for i in range(4):face([u[i-1],u[i],v[i],v[i-1]],'iron',UV)
        x=6.748*sx
        a,b=sorted((x,0))
        for j in (0,.221):
            points=[(a,-5.32,under(a)+j),(b,-5.32,under(b)+j),(b,5.32,under(b)+j),(a,5.32,under(a)+j)]
            face(points if j else points[::-1],'dark',UV)
        for sy in (-1,1):
            y=sy*5.325
            beam((a,y,under(a)+.092),(b,y,under(b)+.092),.139,.23,'fascia',Y,skip='be')
            if tier:beam((a,y+sy*.068,under(a)+.15),(b,y+sy*.068,under(b)+.15),.06,.059,'larch',Y,skip='be')
        # Edge fascia, shadow line, and exposed tapered rafter ends.
        block(x-.079,x+.079,-5.33,5.33,under(x)-.068,under(x)+.198,'iron','tu')
        for j in range(9):
            if j in (1,7):
                # Deep tapered end block behind each return, bearing on the wall.
                a,b=sorted((sx*5.325,sx*6.688))
                y=4.056*(-1 if j==1 else 1)
                def soffit(u):
                    return 6.009+.118*(abs(u)-5.325)
                pts=[(u,v,soffit(u) if k==0 else under(u)+.01)
                     for k in (0,1) for u,v in ((a,y-.113),(b,y-.113),(b,y+.113),(a,y+.113))]
                for faceids in [(0,1,5,4),(2,3,7,6),(3,2,1,0),(1,2,6,5) if sx>0 else (3,0,4,7)]:
                    face([pts[i] for i in faceids],'dark',UV)
            else:
                y=-4.912+j*1.228
                beam((sx*5.298,y,under(5.298)-.118),(sx*6.709,y,under(6.709)-.118),.216,.288,'oak',Y,'b3' if sx>0 else 'b1','end')
    for sy in (-1,1):
        for x in (0,2.3,-2.3,4.855,-4.855):
            beam((x,sy*4.133,under(x)-.177),(x,sy*5.428,under(x)-.177),.26,.381,'dark',X,'b1' if sy>0 else 'b3','end')
    # Continuous settled cap, soft chamfer at the gable and lip at each eave.
    def section(j,n):
        sign=-1 if j<n*.5 else 1
        rim=min(j,n-j)
        y=sign*5.46 if rim==0 else sign*5.379 if rim==1 else (2*(j-1)/(n-2)-1)*5.229
        off=-.287 if not rim else -.096 if rim==1 else 0
        def p(x,z):
            return (x,y,z+(.028*sin(.94*x+1.27*y)+.014*sin(7*x-3.6*y))*(.38 if not rim else 1))
        half=[(6.8656,6.505),(6.807,6.72+off*.43),(6.604,6.948+off*.86),(.18,9.402+off)]
        if tier:half.insert(-1,(3.28,8.219+off))
        return [p(-x,z) for x,z in half]+[p(x,z) for x,z in reversed(half)]
    n=[4,7,10][tier]
    for j in range(n):
        a,b=section(j,n),section(j+1,n)
        for i in range(len(a)-1):
            edge=i in (0,len(a)-2)
            pts=[a[i],a[i+1],b[i+1],b[i]]
            if edge:
                uv=[((y+5.46)/10.92,.07+.75*(z-6.46)/.31) for x,y,z in pts]
            else:
                # Give the rolled-up edge texel density across the bend.
                # v follows surface distance into the blanket at each verge.
                def across(y):
                    if abs(y)>5.34:
                        t=.0 if abs(y)>5.42 else .039
                    else:
                        t=.079+.421*(1-abs(y)/5.229)
                    return t if y<0 else 1-t
                uv=[((x+6.8656)/13.7312,across(y)) for x,y,z in pts]
            face(pts,'cornice' if edge else 'snow',uv)
    for sy,v in ((-1,section(0,n)),(1,section(n,n))):
        for l,r in zip(v,v[1:]):
            pts=[(p[0],sy*5.365,under(p[0])+.18) for p in (l,r)]+[r,l]
            face(pts if sy<0 else pts[::-1],'cornice',UV)
    stage='stack'
    for i in range(4):
        # Draw the square flue in world coordinates, with the coursing aligned.
        a,b=-.546,.546
        pts=[(-.546,-.546),(.546,-.546),(.546,.546),(-.546,.546)]
        (x,y),(u,v)=pts[i],pts[(i+1)%4]
        turn()
        s=.102+i*.17
        face([(x,y+1.90,8.93),(u,v+1.90,8.93),(u,v+1.90,9.723),(x,y+1.90,9.723)],'masonry',[(s,.38),(s+.145,.38),(s+.145,.535),(s,.535)])
    block(-.647,.647,1.253,2.547,9.684,9.856,'quoin')
    bottom=[(-.635,1.265,9.851),(.635,1.265,9.851),(.635,2.535,9.851),(-.635,2.535,9.851)]
    top=[(-.528,1.365,9.992),(.529,1.365,10.0234),(.533,2.429,9.984),(-.531,2.427,9.994)]
    for i in range(4):face([bottom[i-1],bottom[i],top[i],top[i-1]],'cornice',UV)
    face(top,'snow',UV)

def save(stem):
    count=sum(budget.values())
    limit=int(spec['cap']*(1+.5*tier))
    print('MEASURE',stem,count,limit,budget,flush=True)
    assert count<=limit
    for key,fn in (('lo',min),('hi',max)):
        values=[fn(row) for row in zip(*verts)]
        assert max(abs(v-u) for v,u in zip(values,spec[key]))<.001,(key,values)
    m=bpy.data.materials.new('Tyrol | Larch, fieldstone, bottle glass')
    m.use_nodes=True
    nt=m.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TEMP/'alpine011.jpg'));im.pack();tex.image=im
    tex.location=(-478,238)
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.785
    bs.inputs['Specular IOR Level'].default_value=.15
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    res=op_create_mesh(dict(name='Alpine | Chalet',vertices=list(verts),faces=faces,uvs={'Joinery':uvs},smooth=smooth,materials=[m.name],materialIndices=[0]*len(faces)))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    obj.data.calc_loop_triangles()
    assert count==len(obj.data.loop_triangles)
    assert im.packed_file
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
for stem in sys.argv[sys.argv.index('--')+1:]:
    tier=['011','011-medium','011-high'].index(stem)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    faces=[];verts={};uvs=[];smooth=[];budget=Counter()
    balcony();walls();roof()
    save(stem)
