"""Run akja_paint.py, then Blender with -P akja.py -- 002 002-medium 002-high."""
from math import sin,cos,tau,pi,sqrt
import sys,json,random
from pathlib import Path
from mathutils import Vector as V
import bpy

sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
PAINT=Path('/home/siduck/ssd/tmp/alpine_mif_akja')
SPEC=json.loads((OUT.parent/'spec.json').read_text())['002']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
RECT=[(.002,.002),(.998,.002),(.998,.998),(.002,.998)]

def material(name):
    mat=bpy.data.materials.new('Akja | '+name)
    mat.use_nodes=True
    tree=mat.node_tree
    node=tree.nodes.new('ShaderNodeTexImage')
    node.image=bpy.data.images.load(str(PAINT/(name+'.jpg')))
    node.image.pack()
    node.location=(-520,270)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Shell':.53,'Steel':.39,'Runner':.47,'Clasp':.36}.get(name,.81)
    bs.inputs['Metallic'].default_value={'Steel':.61,'Runner':.27,'Rivet':.34,'Clasp':.37}.get(name,0)
    bs.inputs['Specular IOR Level'].default_value=.11 if name=='Shell' else .23
    tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    return mat.name

def face(points,name,uv=RECT,normals=None):
    def index(v):
        k=tuple(v)
        if k not in cache:
            cache[k]=len(coords)
            coords.append(v)
        return cache[k]
    faces.append([index(p) for p in points])
    uvs.append([tuple(t) for t in uv])
    slots.append(mats.setdefault(name,len(mats)))
    if normals is None:
        normals=[(0,0,0)]*len(points)
    loops.extend(normals)

def tile(l,r,a,b):
    return [(l,a),(r,a),(r,b),(l,b)]

def section(w,d,r,h,n):
    # A true rounded-rectangle die, with UVs measured around the bends.
    points=[]
    normals=[]
    for i in range(4):
        center=V(((w-r)*(1 if i in (0,3) else -1),(d-r)*(1 if i<2 else -1),h))
        for j in range(n+1):
            t=(i+j/n)*pi/2
            v=X*cos(t)+Y*sin(t)
            points.append(center+r*v)
            normals.append(v)
    return points,normals

def skin():
    n=[2,3,4][level]
    profile=[
        (.247,.634,.156,.129,.023,-.83),
        (.325,.730,.174,.153,.179,-.64),
        (.405,.883,.194,.362,.494,-.33),
        (.428,.899,.203,.368,.541,-.42),
        (.425,.898,.201,.390,.607,.48),
        (.382,.851,.191,.393,.731,.77),
        (.344,.784,.164,.300,.927,.39),
    ]
    if level:
        profile.insert(2,(.377,.818,.185,.218,.315,-.42))
    if level==2:
        profile.insert(-2,(.410,.884,.198,.394,.648,.96))
    layers=[]
    for w,d,r,h,v,nz in profile:
        p,a=section(w,d,r,h,n)
        if v>.72:a=[-q for q in a]
        normals=[k*sqrt(1-nz*nz)+Z*nz for k in a]
        layers.append((p,normals,1-v))
    # Keep the detailed die outline at the visible shoulder. Simplifying
    # the underside lets the rounded tips and tow plates survive on Low.
    a,na,ua=layers.pop(0)
    b,nb,ub=layers[0]
    active=[j for j in range(len(a)) if j%(n+1) in (0,n)]
    p=[a[i] for i in reversed(active)]
    for i in range(len(a)):
        j=(i+1)%len(a)
        r=i%(n+1)
        l=i-r
        k=l if r<n else i
        if r==n:
            face([a[i],a[j],b[j],b[i]],'Shell',tile(.02,.5,ua,ub),[na[i],na[j],nb[j],nb[i]])
        else:
            face([a[k],b[j],b[i]],'Shell',[(.02,ua),(.02+.075*(r+1),ub),(.02+.075*r,ub)],[na[k],nb[j],nb[i]])
            if r==n-1:
                face([a[k],a[j],b[j]],'Shell',[(.02,ua),(.21,ua),(.21,ub)],[na[k],na[j],nb[j]])
    face(p,'Shell',[(.5+q.x, .94+.068*q.y) for q in p])
    dist=[0]
    line=layers[2][0]
    for p,q in zip(line,line[1:]+line[:1]):dist.append(dist[-1]+(q-p).length)
    u=[k*2/dist[-1] for k in dist]
    for (a,na,ua),(b,nb,ub) in zip(layers,layers[1:]):
        for i in range(len(a)):
            j=(i+1)%len(a)
            face([a[i],a[j],b[j],b[i]],'Shell',tile(u[i],u[i+1],ua,ub),[na[i],na[j],nb[j],nb[i]])
    # Insert and piping. The fabric's stitched outline is registered to the roundover.
    def cloth(points,ns):
        face(points,'Canvas',[(.5+q.x/.688,.5+q.y/1.576) for q in points],ns)
    a,na,_=layers[-1]
    na=[-k for k in na]
    for w,d,r,h,s in ([(.336,.771,.157,.322,.72)] if level else [])+[(.316,.746,.145,.338,.31)]:
        b,nb=section(w,d,r,h,n)
        nb=[v*s+Z*sqrt(1-s*s) for v in nb]
        for i in range(len(a)):
            j=(i+1)%len(a)
            cloth([a[i],a[j],b[j],b[i]],[na[i],na[j],nb[j],nb[i]])
        a,na=b,nb
    center=Z*.351
    for i in range(len(a)):
        cloth([a[i-1],a[i],center],[na[i-1],na[i],Z])

def ski(sign):
    # Tapered pressing with a flat outer web and folded return on its inner face.
    count=[3,4,6][level]
    path=[]
    for side in [-1,1]:
        for j in (range(count,-1,-1) if side<0 else range(count+1)):
            t=j/count
            angle=(pi*.490)*t
            y=side*(.637+.224*sin(angle))
            z=.023+.146*(1-cos(angle))
            normal=V((0,-side*.151*sin(angle),.224*cos(angle))).normalized()
            p=V((sign*.28,y,z))
            a=p+X*(.016*sign)
            half=.027-.010*t**4
            path.append([a-half*normal,a+half*normal,p-X*(sign*.018)])
    # The crease between the web and return retains a bright worn edge.
    for i,(a,b) in enumerate(zip(path,path[1:])):
        for j in range(3):
            k=(j+1)%3
            v=[a[j],b[j],b[k],a[k]]
            start=.02+.96*(i/len(path))
            end=.02+.96*((i+1)/len(path))
            if i==count:
                start=.105
                end=.895
            uv=tile(start,end,.001,.999)
            if sign<0:v.reverse();uv.reverse()
            face(v,'Runner',uv)
    for last,row in [(-1,path[0]),(1,path[-1])]:
        # Rounded pressed-steel nose with a bright folded return.
        order=row if last*sign<0 else row[::-1]
        tip=(row[0]+row[1])*.5+Z*.008-X*(sign*.005)
        for i,v in enumerate(order):
            face([v,order[(i+1)%3],tip],'Runner',[(.132,.018),(.149,.363),(.138,.64)])
    for y in [-.436,.436]:
        # The outboard cheek overlaps the runner and vanishes into the underside.
        bottom=[V((sign*.307,y-.049,.011)),V((sign*.307,y+.049,.011)),V((sign*.275,y+.049,.011)),V((sign*.275,y-.049,.011))]
        if not level:
            bottom=bottom[:2]+[(bottom[2]+bottom[3])*.5]
        if sign<0:bottom.reverse()
        top=[q+Z*.152-X*(.008*sign) for q in bottom]
        for i in range(len(bottom)):
            j=(i+1)%len(bottom)
            face([bottom[i],bottom[j],top[j],top[i]],'Rivet' if (i==0 if sign>0 else i==len(bottom)-2) else 'Runner')

def buckle(y):
    # The stamped slide is let into the webbing, with a raised center bar.
    x=.213
    a=[V((x+i*.041,y+j*.055,.347)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    b=[v+Z*.025 for v in a]
    face(b,'Clasp')
    for i in range(4):
        j=(i+1)%4
        face([a[i],a[j],b[j],b[i]],'Steel')
    if level:
        a=[V((x+i*.007,y+j*.054,.371)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        b=[v+Z*.007 for v in a]
        face(b,'Steel')
        for j in [0,2]:face([a[j],a[j+1],b[j+1],b[j]],'Steel')

def strap(y):
    # Fasten the webbing to the shell at the exact height of each
    # tier's sidewall. The low die has one fewer bend above the skids.
    anchor=.395 if level else .385
    path=[(-anchor,.302),(-.410,.364),(-.422,.398),(-.377,.397),(-.288,.344),(0,.353),(.295,.343),(.38,.398),(.422,.397),(.410,.364),(anchor,.302)]
    for i,((x,z),(xx,zz)) in enumerate(zip(path,path[1:])):
        a=V((x,y,z));b=V((xx,y,zz));w=Y*.043
        p=[a-w,b-w,b+w,a+w]
        if i in (0,len(path)-2):
            face(p,'Retainer',[(.002,.002),(.002,.998),(.998,.998),(.998,.002)] if i==0 else [(.998,.998),(.998,.002),(.002,.002),(.002,.998)])
        else:
            face(p,'Harness',tile((x+.431)/.862,(xx+.431)/.862,.001,.999))
    buckle(y)

def pull():
    for s in [-1,1]:
        # The clevis wraps the curved nose. Lay its countersunk fastener
        # flat to the tub, with the lever angled down towards the grip.
        p=V((s*.154,-.810,.296))
        q=V((s*.139,-1.074,.240))
        points=[(.111,.248),(.236,.248),(.236,.320),(.111,.320)]
        def offset(x,z):
            depth=(.730+(z-.153)*.153/.209 if not level else .818+(z-.218)*.065/.144)
            return V((s*x,-depth-.007,z))
        plate=[offset(x,z) for x,z in points]
        tex=tile(.96,.34,.48,.79)
        if s<0:
            plate.reverse()
            tex.reverse()
        face(plate,'Rivet',tex)
        if level:
            for j in ((0,1,2) if level==1 else (0,1,2,3)):
                k=(j+1)%4
                face([plate[j]+Y*.015,plate[k]+Y*.015,plate[k],plate[j]],'Runner',tile(.22,.29,.23,.64))
        corners=[X*x*.012+Z*z*.021 for x,z in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for i in range(4):
            a,b=corners[i-1],corners[i]
            face([p+a,p+b,q+b,q+a],'Runner',tile(.157,.719,.02,.98))
    n=[5,6,9][level]
    c=V((0,-1.074,.240))
    a=[c-X*.158+.026*(Y*cos(i*tau/n)+Z*sin(i*tau/n)) for i in range(n)]
    b=[q+X*.316 for q in a]
    for i in range(n):
        j=(i+1)%n
        face([a[i],a[j],b[j],b[i]],'Shell',[(.184,.55+.21*i/n),(.184,.55+.21*(i+1)/n),(.339,.55+.21*(i+1)/n),(.339,.55+.21*i/n)])
    for end in [a[::-1],b]:
        face(end,'Rivet',[(.27+.19*cos(i*tau/n),.273+.19*sin(i*tau/n)) for i in range(n)])

def powder():
    # Windblown ribbons over the fibreglass bead. The base sits in the
    # corresponding painted powder scatter in the Shell map.
    r=random.Random(317)
    for sign in [-1,1]:
        def facet(a,b,c):
            tri=[a,b,c]
            if (b-a).cross(c-a).z<0:tri.reverse()
            normal=(tri[1]-tri[0]).cross(tri[2]-tri[0]).normalized()
            face(tri,'Powder',[(.02,.04),(.96,.082),(.39,.97)],
                 [(normal*.49+Z*.51).normalized() for _ in tri])
        def mound(y,half,segments,h):
            center=V((sign*.402,y,.390))
            if not segments:
                top=center+Z*(h+.002)
                edge=[center-Y*half-X*.023,center+X*.027,center+Y*half-X*.024]
                for k in range(3):facet(edge[k-1],edge[k],top)
                return
            left=center-Y*half
            right=center+Y*half
            rows=[]
            for i in range(segments):
                t=(i+1)/(segments+1)
                m=left.lerp(right,t)
                rows.append([m-X*r.uniform(.015,.024),m+Z*(.004+h*r.uniform(.72,1.09))+X*r.uniform(-.008,.008)+Y*r.uniform(-.028,.028),m+X*r.uniform(.016,.024)])
            for j in [0,1]:
                facet(left,rows[0][j],rows[0][j+1])
                facet(right,rows[-1][j],rows[-1][j+1])
                for a,b in zip(rows,rows[1:]):
                    facet(a[j],b[j],b[j+1])
                    facet(a[j],b[j+1],a[j+1])
        if not level:
            mound(.515*sign,.187,0,.031)
        else:
            mound(.524,.185,2 if level==1 else 4,.029)
            mound(-.518,.186,level,.025)
            mound(.021*sign,.222,1,.020)

def build(key):
    global level,coords,cache,faces,loops,mats,slots,uvs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    level=['002','002-medium','002-high'].index(key)
    coords=[];cache={};faces=[];loops=[];mats={};slots=[];uvs=[]
    skin()
    ski(-1);ski(1)
    strap(-.274);strap(.304)
    pull()
    powder()
    count=sum(len(f)-2 for f in faces)
    cap=SPEC['cap']*(2+level)//2
    print('TRIS',key,count,cap,flush=True)
    assert count<=cap
    lo=V(map(min,zip(*coords)));hi=V(map(max,zip(*coords)))
    vertices=[[SPEC['lo'][i]+(v[i]-lo[i])*(SPEC['hi'][i]-SPEC['lo'][i])/(hi[i]-lo[i]) for i in range(3)] for v in coords]
    res=op_create_mesh(dict(name='Akja 02',vertices=vertices,faces=faces,uvs={'Tailored':uvs},materials=[material(m) for m in mats],materialIndices=slots,smooth=True))
    assert not res.get('zeroAreaFaces'),res
    ob=bpy.data.objects[res['name']]
    mesh=ob.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==count
    assert all(tuple(poly.vertices)==tuple(f) for poly,f in zip(mesh.polygons,faces))
    custom=[tuple(v) if any(v) else tuple(poly.normal) for poly in mesh.polygons for v in loops[poly.loop_start:poly.loop_start+poly.loop_total]]
    mesh.normals_split_custom_set(custom)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)

for key in sys.argv[sys.argv.index('--')+1:]:build(key)
