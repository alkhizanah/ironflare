"""MifBlender construction of islands/cube1. Local elevations face -Y."""
import sys,json
sys.dont_write_bytecode=True
from pathlib import Path
from math import sin,cos,pi,tau
from mathutils import Vector
import bpy
sys.path[:0]=[str(Path(__file__).resolve().parent),'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons']
from MifBlender.ops_create import op_create_mesh
from dimensions213 import OPENINGS
from layout import ROOT,TMP
from collections import Counter
spec=json.loads((ROOT/'spec.json').read_text())['213']
swatches=('lime','trim','recess','sandstone','paint','stile','slat','door',
          'iron','gold','glass','lamp','roof','hinge','panel','vent')
def turn(i,depth=0):
    global orient
    orient=(*((1,0),(0,1),(-1,0),(0,-1))[i],depth)
def poly(pts,m,uv=None):
    a,b,depth=orient
    if uv is None:
        normal=(Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0]))
        omit=max(range(3),key=lambda j:abs(normal[j]))
        def norm(j):
            values=[p[j] for p in pts]
            span=max(.000001,max(values)-min(values))
            extent=1 if m in ('lamp','glass','door','panel','vent') else min(.88,span*1.45)
            return [.5+((u-min(values))/span-.5)*extent for u in values]
        uv=list(zip(*[norm(j) for j in range(3) if j!=omit]))
    if isinstance(m,int):
        ox,oy,w=512*(m%2),512*(m//2),512
    else:
        j=swatches.index(m)
        ox,oy,w=1024+256*(j%4),256*(j//4),256
    border=2.5 if isinstance(m,int) else 6.5
    uvs.append([((ox+border+(w-2*border)*u)/2048,1-(oy+border+(w-2*border)*(1-v))/1024) for u,v in uv])
    ids=[]
    for x,y,z in pts:
        p=(round(a*x-b*(y-depth),6),round(b*x+a*(y-depth),6),round(z,6))
        ids.append(verts.setdefault(p,len(verts)))
    faces.append(ids)
    costs[stage]+=len(ids)-2
def quad(a,b,d,z,h,m,uv=None):
    poly([(a,d,z),(b,d,z),(b,d,h),(a,d,h)],m,uv)
def box(a,b,f,d,z,h,m,skip='',skin=None):
    points=[(x,y,v) for v in (z,h) for x,y in ((a,f),(b,f),(b,d),(a,d))]
    for s,idx in zip('frbltu',[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if s not in skip:poly([points[j] for j in idx],skin if s=='f' and skin else m)
def ring(a,b,m):
    for i in range(len(a)):
        # Thin bevels only span a few texels. Stretching an entire atlas
        # tile across the bevel pulled pale adjacent materials into its mips.
        du=min(.86,(Vector(a[i])-Vector(a[i-1])).length*1.1)
        dv=min(.86,(Vector(a[i])-Vector(b[i])).length*1.1)
        u,v=.5-du/2,.5-dv/2
        if m=='lime': # Spalled chimney corner only faces the sea.
            u=v=0
            du,dv=(1 if i==1 else .68),1
        poly([a[i-1],a[i],b[i],b[i-1]],m,[(u,v),(u+du,v),(u+du,v+dv),(u,v+dv)])
def raised(a,b,z,h,rows,m,skin=None):
    # A frame on a facade. Rows give successive insets and projection depths.
    last=None
    for inset,d in rows:
        edge=[(a+inset,d,z+inset),(b-inset,d,z+inset),(b-inset,d,h-inset),(a+inset,d,h-inset)]
        if last:ring(last,edge,m)
        last=edge
    if skin:
        if skin=='sandstone':
            # Stone is mapped in metres to keep the aggregate round on long thin caps.
            poly(last,skin,[(.06+.34*(u-last[0][0]),.04+.34*(v-last[0][2])) for u,_,v in last])
        else:poly(last,skin)
def rod(start,end,r,m,n=6,top=None,cap=True):
    a,b=Vector(start),Vector(end)
    axis=(b-a).normalized()
    v=axis.orthogonal().normalized()
    u=axis.cross(v)
    circle=[v*cos(i*tau/n)+u*sin(i*tau/n) for i in range(n)]
    head=[b+t*(r if top is None else top) for t in circle]
    ring([a+t*r for t in circle],head,m)
    if cap:poly(head,m)
def masonry(a,b,f,d,z,h,skin='sandstone'):
    if tier==0:
        box(a,b,f,d,z,h,skin,'b')
    else:
        r=min(.019,(h-z)*.15)
        raised(a,b,z,h,[(0,d),(0,f+r),(r,f)],skin,skin)

def terrace():
    turn(0)
    # Drip edge, stone coping and recessed roof deck.
    def sq(r,h,cx=0,cy=0):
        return [(cx+x,cy+y,h) for x,y in ((-r,-r),(r,-r),(r,r),(-r,r))]
    profile=[(2.14,3.425),(2.184,3.425),(2.20004,3.45),(2.197,3.518),
             (2.164,3.542),(1.959,3.542),(1.935,3.519),(1.935,3.30)]
    for i,(a,b) in enumerate(zip(profile,profile[1:])):
        ring(sq(*a),sq(*b),'recess' if i in (0,6) else 'trim')
    poly(sq(*profile[-1]),'roof')
    # Four piers leave air gaps beneath the hipped rain cap.
    x,y=-1.44,1.45
    def course(r,a,s,b,m,lid=False):
        p=sq(s,b,x,y)
        ring(sq(r,a,x,y),p,m)
        if lid:poly(p,m)
    course(.37,3.3,.332,3.453,'sandstone')
    course(.332,3.453,.313,4.292,'lime')
    course(.313,4.292,.365,4.307,'recess')
    course(.365,4.307,.365,4.382,'sandstone')
    course(.365,4.382,.346,4.397,'trim',True)
    box(x-.193,x+.193,y-.193,y+.193,4.397,4.533,'iron','ut')
    for sx in (-.233,.233):
        for sy in (-.233,.233):
            box(x+sx-.061,x+sx+.061,y+sy-.061,y+sy+.061,4.397,4.533,'sandstone','tu')
    poly(sq(.349,4.533,x,y)[::-1],'recess')
    course(.349,4.533,.354,4.583,'trim')
    course(.354,4.583,.021,4.7,'sandstone',True)

def wall(i,ops):
    turn(i,2.14)
    # Avoid a storey seam and keep weathering aligned with the plinth.
    def patch(a,b,z,h,d=0):
        quad(a,b,d,z,h,i,[((x/(4.33 if d else 4.28)+.5),v/3.425) for x,v in ((a,z),(b,z),(b,h),(a,h))])
    levels=sorted({0,3.425,*[e for _,_,z,_,b in ops for e in (z,z+b)]})
    for low,high in zip(levels,levels[1:]):
        left=-2.14
        for _,u,z,w,b in ops:
            if z<=low and high<=z+b+.0001:
                patch(left,u-w/2,low,high)
                left=u+w/2
        patch(left,2.14,low,high)
    gaps=[(-2.165,2.165)]
    for kind,x,z,w,h in ops:
        a,b=x-w/2,x+w/2
        if kind=='door':gaps=[(-2.165,a-.085),(b+.085,2.165)]
        # Plaster returns into the dark aperture and a distinct timber jamb.
        d=.219 if kind=='window' else .246
        raised(a,b,z,z+h,[(0,.001),(0,d)],'recess')
        raised(a,b,z,z+h,[(.001,d),(.001,d-.061),(.048,d-.061),(.048,d+.001)],'paint')
        if kind=='window':window(i,x,z,w,h,d)
        else:entry(i,x,z,w,h,d)
    for left,right in gaps:
        patch(left,right,0,.204,-.026)
        poly([(left,-.026,.204),(right,-.026,.204),(right,0,.224),(left,0,.224)],'trim')
    if i in (0,2):
        x=.017 if i==0 else .079
        raised(x-.118,x+.118,2.899,3.135,[(0,0),(0,-.05),(.027,-.056),(.035,-.036)],'sandstone','vent')
    if i==3:
        x=1.73
        raised(x-.073,x+.073,3.107,3.219,[(0,.001),(0,-.06),(.022,-.06),(.025,-.03)],'sandstone','iron')

def shutter(x,z,w,h,side):
    global stage
    stage='louvres'
    width=w*.475
    cx=x+side*(w*.5+width*.5+.056)
    a,b=cx-width/2,cx+width/2
    f=-.123
    # The backing casts a contact shadow through the banks of canted slats.
    box(a,b,-.065,-.022,z,z+h,'paint','f')
    quad(a,b,-.065,z,z+h,'iron')
    t=.046
    for u in (a,b-t):box(u,u+t,f,-.065,z,z+h,'stile','b')
    for base,thick in ((0,.095),(h*.496-.064,.128),(h-.095,.095)):
        box(a+t,b-t,f,-.065,z+base,z+base+thick,'stile','blr')
    for bank,(bottom,top) in enumerate(((.095,.496*h-.064),(.496*h+.064,h-.095))):
        count=7 if bank==0 else 6
        spacing=(top-bottom)/count
        for j in range(count):
            low=z+bottom+j*spacing
            high=low+spacing
            low_y=f+.005
            high_y=-.069
            if tier:
                poly([(a+t,low_y,low),(b-t,low_y,low),(b-t,low_y,low+.011),(a+t,low_y,low+.011)],'stile')
                low+=.011
            poly([(a+t,low_y,low),(b-t,low_y,low),(b-t,high_y,high),(a+t,high_y,high)],'slat')
            if tier==2:
                poly([(a+t,high_y,high),(b-t,high_y,high),(b-t,low_y,high),(a+t,low_y,high)],'paint')
    stage='pintles'
    pin=cx-side*(width/2+.021)
    for v in (z+.093,z+h-.091):
        box(pin-.015,pin+.015,f-.003,.004,v-.052,v+.052,'iron','b')
        lo,hi=sorted((pin,pin+side*.109))
        box(lo,hi,f-.01,f,v-.015,v+.015,'iron','blr','hinge')
        if tier:
            rod((pin,f-.008,v-.052),(pin,f-.008,v+.052),.016,'iron',5)
    if tier==2:
        u=cx+side*.043
        box(u-.013,u+.013,-.147,-.12,z-.032,z+.073,'iron','b')
        rod((u,-.135,z+.031),(u,-.156,z+.031),.015,'gold',5)
    if tier==2:
        for u in (a+.025,b-.025):
            for v in (z+.033,z+h-.034):
                rod((u,f,v),(u,f-.012,v),.011,'gold',5,.008)
        box(cx-.069,cx+.069,f-.007,f,z+h*.501,z+h*.521,'iron','b','hinge')

def window(i,x,z,w,h,d):
    global stage
    stage='sashes'
    a,b=x-w/2,x+w/2
    quad(a,b,d+.002,z,z+h,'glass')
    box(x-.024,x+.024,d-.068,d,z+.048,z+h-.048,'paint','btu')
    box(a+.048,b-.048,d-.05,d,z+h*.46,z+h*.46+.036,'paint','blr')
    if tier:
        for left,right in ((a+.048,x-.024),(x+.024,b-.048)):
            raised(left,right,z+.048,z+h-.048,[(0,d-.015),(.019,d-.026),(.023,d-.010)],'stile')
    masonry(a-.09,b+.09,-.15657,.002,z-.108,z,'sandstone')
    masonry(a-.078,b+.078,-.102,.001,z+h,z+h+.114,'sandstone')
    for side in (-1,1):shutter(x,z+.009,w,h-.02,side)
    stage='shell'

def lantern(x,z):
    global stage
    stage='lanterns'
    # Wall shoe, forged swan neck and four lights. The projection is held
    # inside the original stone sill envelope, including the edge of the hood.
    box(x-.028,x+.028,-.022,.001,z+.133,z+.244,'iron','b')
    def rim(r,h):
        return [(x+i*r,-.086+j*r*.508,z+h) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    profile=[(.021,-.186),(.084,-.133),(.108,.079),(.135,.094),(.031,.176)]
    for j,(a,b) in enumerate(zip(profile,profile[1:])):
        if j==1:
            lo,hi=rim(*a),rim(*b)
            for k in range(4):
                poly([lo[k-1],lo[k],hi[k],hi[k-1]],'lamp',[(0,0),(1,0),(1,1),(0,1)])
                rod(lo[k],hi[k],.0095,'iron',3 if tier==0 else 4,cap=False)
        else:ring(rim(*a),rim(*b),'iron')
    poly(rim(*profile[0])[::-1],'iron')
    poly(rim(*profile[-1]),'iron')
    ring(rim(.0975,-.026),rim(.0995,-.011),'iron')
    if tier:
        ring(rim(.089,-.14),rim(.091,-.122),'iron')
        rod((x,-.086,z-.183),(x,-.086,z-.217),.021,'iron',5,.011)
    # Bend a continuous polygonal rod through two planes, up out of the
    # wall plate, then curling back under itself into the finial.
    steps=(5,7,9)[tier]
    sides=3 if tier==0 else 4
    def spine(f):
        return Vector((x-.013*(1-f)+.046*sin(tau*f),-.013-.073*f,z+.225+.097*sin(pi*f)-.057*f))
    for j in range(steps+1):
        f=j/steps
        d=(spine(f+.004)-spine(f-.004)).normalized()
        u=d.cross(Vector((0,1,0))).normalized()
        v=d.cross(u)
        row=[spine(f)+.013*(u*cos(i*tau/sides)+v*sin(i*tau/sides)) for i in range(sides)]
        if j:ring(last,row,'iron')
        last=row

def entry(i,x,z,w,h,d):
    global stage
    stage='entrances'
    a,b=x-w/2,x+w/2
    quad(a,b,d+.002,z,z+h,'door')
    for left in (a+.121,x+.044):
        right=left+w*.5-.165
        for p,q in ((.081,.291),(.336,.518),(.564,.937)):
            steps=[(0,d+.002),(.017,d-.019)]
            if tier:steps+=[(.03,d-.019),(.041,d-.006)]
            if tier==2:steps+=[(.049,d-.006),(.056,d-.013)]
            raised(left,right,z+h*p,z+h*q,steps,'paint','panel')
    handle=b-.091
    box(handle-.029,handle+.029,d-.034,d+.002,z+h*.479,z+h*.539,'iron','b')
    rod((handle,d-.034,z+h*.507),(handle,d-.102,z+h*.507),.024,'gold',7,.045,not tier)
    if tier:
        rod((handle,d-.102,z+h*.507),(handle,d-.13,z+h*.507),.045,'gold',7,.029)
    for v in (.18,.82):
        box(a+.026,a+.072,d-.075,d-.047,z+v*h-.046,z+v*h+.046,'iron','b')
    masonry(a-.157,b+.157,-.15657,.004,0,z)
    for u in (a-.101,b):
        masonry(u,u+.101,-.063,.002,z,z+h)
    masonry(a-.133,b+.133,-.086,.001,z+h,z+h+.126)
    lantern(-.114 if i==0 else .145,2.255)
    stage='shell'

def save():
    obj_name='Aegean | cube1'
    mat=bpy.data.materials.new('Cyclades | Chalk, iron and Aegean blue')
    mat.use_nodes=True
    tree=mat.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TMP/'whitewash213.jpg'))
    im.pack()
    tex.image=im
    tex.location=(-630,230)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.774
    bs.inputs['Specular IOR Level'].default_value=.16
    tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    bump=tree.nodes.new('ShaderNodeBump')
    bump.location=(-290,-180)
    bump.inputs['Distance'].default_value=.023
    bump.inputs['Strength'].default_value=.37
    tree.links.new(tex.outputs[0],bump.inputs['Height'])
    tree.links.new(bump.outputs[0],bs.inputs['Normal'])
    pts=[list(p) for p in verts]
    for edge,fn in [('lo',min),('hi',max)]:
        values=[fn(v) for v in zip(*pts)]
        assert all(abs(a-b)<.001 for a,b in zip(values,spec[edge])),(values,spec[edge])
    result=op_create_mesh(dict(name=obj_name,vertices=pts,faces=faces,uvs={'Chalk & wood':uvs},
                               materials=[mat.name],materialIndices=[0]*len(faces),smooth=False))
    assert not result.get('zeroAreaFaces'),result
    mesh=bpy.data.objects[result['name']].data
    mesh.calc_loop_triangles()
    count=len(mesh.loop_triangles)
    cap=int(spec['cap']*(1+.5*tier))
    print('MIF',stem,count,cap,costs,flush=True)
    assert count<=cap
    assert im.packed_file
    path=ROOT/'mif'/stem
    bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix('.blend')),compress=True)
    # glTF does not support scalar height perturbation. Disconnect it on the
    # export copy so Blender won't declare the colour image a tangent normal map.
    tree.links.remove(bs.inputs['Normal'].links[0])
    bpy.ops.export_scene.gltf(filepath=str(path.with_suffix('.glb')),export_format='GLB',
                              export_image_format='AUTO',export_yup=True,export_animations=False)

for stem in sys.argv[sys.argv.index('--')+1:]:
    tier=['213','213-medium','213-high'].index(stem)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts={};faces=[];uvs=[];costs=Counter();stage='shell'
    for i,ops in enumerate(OPENINGS):wall(i,ops)
    terrace()
    save()
