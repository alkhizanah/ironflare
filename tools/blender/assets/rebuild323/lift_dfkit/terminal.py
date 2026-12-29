"""Build the DFKit chairlift terminal from the repository root.

blender -b -t 1 --factory-startup --python-exit-code 1 \
    -P tools/blender/assets/rebuild323/lift_dfkit/terminal.py -- 004 004-medium 004-high
"""
import json
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V, Matrix as M

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import terminal_paint as paint

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
SPEC=json.loads((ROOT/'spec.json').read_text())['004']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FIR,DARK,HULL,WOOD='Larch','Heartwood','Slate boards','Smoke boards'
IRON,ZINC,RIM,BELT='Roll steel','Dipped zinc','Wheel','Groove'
STONE,BASE,SNOW='Fieldstone','Mortar','Frost'
BOLT,GLASS,SIGN,TREAD='Plate','Glazing','Enamel','Tread'
PAIR=(-1,1)


class Assembly:
    def __init__(self,tier):
        self.tier=tier
        self.verts=[]
        self.faces=[]
        self.uv=[]
        self.mat=[]
        self.weld={}
        self.smooth=[]

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,key,pts,normal,axis=Z,uv=None,smooth=None):
        pts=[V(p) for p in pts]
        n=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        assert n.length>.5,(key,pts)
        if n.dot(V(normal))<0:
            n=-n
            pts.reverse()
            if uv is not None:uv=uv[::-1]
        if uv is None:
            v=axis.normalized()
            if abs(n.dot(v))>.985:v=X if abs(n.x)<.95 else Y
            u=v.cross(n).normalized()
            v=n.cross(u).normalized()
            scale=paint.period(key)
            uv=[(p.dot(u)/scale,p.dot(v)/scale) for p in pts]
            if key in (BOLT,GLASS,SIGN):
                lo=[min(t[i] for t in uv) for i in (0,1)]
                span=[max(t[i] for t in uv)-lo[i] for i in (0,1)]
                uv=[tuple(.005+.99*(t[i]-lo[i])/max(span[i],.0001) for i in (0,1)) for t in uv]
        ids=[]
        for p in pts:
            token=(smooth,tuple(p))
            if token not in self.weld:
                self.weld[token]=len(self.verts)
                self.verts.append(tuple(p))
            ids.append(self.weld[token])
        self.faces.append(ids)
        self.mat.append(key)
        self.uv.extend(uv)
        self.smooth.append(smooth is not None)

    def kit(self,ob,mat,axis,omit='',transform=None):
        if transform is not None:ob.data.transform(transform)
        me=ob.data
        me.update()
        for f in me.polygons:
            n=f.normal
            if ('caps' in omit and abs(n.dot(axis.normalized()))>.99 or
                'floor' in omit and n.z<-.99 or
                'ridge' in omit and abs(n.x)>.999 and abs(f.center.x)<.001 or
                'side' in omit and abs(n.x)<.9 or
                'end' in omit and abs(n.y)<.9):
                continue
            self.face(mat,[me.vertices[i].co for i in f.vertices],n,axis)
        bpy.data.objects.remove(ob,do_unlink=True)

    def block(self,mat,at,d,axis=None,omit='',taper=(1,1)):
        ob=k.box(mat,d,(at[0],at[1],at[2]-.5*d[2]),taper=taper)
        axis=axis if axis is not None else (X,Y,Z)[max(range(3),key=d.__getitem__)]
        self.kit(ob,mat,axis,omit)

    def span(self,mat,a,b,width,depth=None,sides=0,omit='caps'):
        axis=V(b)-V(a)
        ob=(k.prism(mat,sides,width,axis.length) if sides else
            k.box(mat,(width,depth or width,axis.length)))
        tr=M.Translation(a)@Z.rotation_difference(axis.normalized()).to_matrix().to_4x4()
        self.kit(ob,mat,axis,omit,tr)

    def drum(self,mat,at,r,h,n,top=None,omit='floor'):
        self.kit(k.prism(mat,n,r,h,at,radius_top=top),mat,Z,omit)

    def finish(self,label):
        me=bpy.data.meshes.new('Lift 004')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        ob=bpy.data.objects.new('Lower terminal',me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        uv=me.uv_layers.new(name='Cut list')
        uv.data.foreach_set('uv',[q for p in self.uv for q in p])
        for key in sorted(set(self.mat)):me.materials.append(paint.material(key))
        for f,mat,smooth in zip(me.polygons,self.mat,self.smooth):
            f.material_index=me.materials.find(mat)
            f.use_smooth=smooth
        for axis in range(3):
            a=min(p[axis] for p in self.verts)
            b=max(p[axis] for p in self.verts)
            assert abs(a-SPEC['lo'][axis])<.002 and abs(b-SPEC['hi'][axis])<.002,(axis,a,b)
        assert not me.validate(verbose=True)
        assert all(f.area>1e-7 for f in me.polygons)
        bpy.context.scene['triangles']=self.count()
        bpy.context.scene['recipe']='alpine/base'
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=94,
                                  export_yup=True,export_animations=False)


def platform(s):
    B,A=s.block,s.span
    B(WOOD,(0,0,.117),(12.96,8,.234),Y)
    for side in PAIR:
        B(BASE,(6.16*side,0,-.33505),(.92,8.32,1.3301),Y,omit='floor')
        x=3.36*side
        B(BASE,(x,-5.05,-.489),(1.06,2.398,1.012),Y,omit='floor')
        # Shoe tread tilts down from the platform and terminates at grade.
        p=k.box('Boarding strip',(1.08,2.32,.125),(x,-5.08983,.075))
        for v in p.data.vertices:
            q=(v.co.y+6.24983)/2.32
            v.co.z=(.041+.209*q) if v.co.z>.11 else -.025
        s.kit(p,TREAD,Y,'floor')
        for dx in (-.62,.62):
            rail=x+dx
            for y in (-5.86,-4.1,-2.42):
                A(ZINC,(rail,y,-.03),(rail,y,1.172),.04,sides=(4,6,8)[s.tier])
            for z in (1.17,.677):
                A(ZINC,(rail,-5.86,z),(rail,-2.42,z),.043 if z>1 else .029,
                  sides=(4,6,8)[s.tier],omit='' if z>1 else 'caps')
        if s.tier:
            for dx in PAIR:
                A(IRON,(x+dx*.52,-6.23,.049),(x+dx*.52,-4.025,.246),.047,omit='')
                for y in (-5.86,-4.1,-2.42):
                    s.drum(IRON,(x+dx*.62,y,.213 if y>-4 else 0),.081,.08,6)
    if s.tier:
        for x in (-5.7,-4.67,4.67,5.7):
            B(IRON,(x,0,.239),(.038,7.99,.018),Y,omit='floor')


def shed(s):
    B,A=s.block,s.span
    for side in PAIR:
        x=side*6.15
        # Foot boards and shadowed interior are visible below both open gables.
        B(WOOD,(x,0,.784),(.235,7.33,.97),Y)
        B(DARK,(x,0,2.178),(.18,7.33,1.89),Z)
        for y in (-3.73,3.73):
            B(FIR,(x,y,1.83),(.48,.48,3),Z,omit='caps')
            B(IRON,(x,y,.47),(.519,.519,.285),Z,omit='floor')
            B(ZINC,(x,y,.613),(.54,.54,.051),Z,omit='floor')
            B(BOLT,(x+side*.254,y,.476),(.043,.393,.204),Z,omit='side')
            B(BOLT,(x+side*.254,y,2.852),(.043,.308,.318),Z,omit='side')
            if s.tier==2:
                # Exposed nuts at the brace connection, backed by a shoe plate.
                for k0 in PAIR:
                    A(ZINC,(x+k0*.098,y*1.072,2.931),(x+k0*.098,y*1.084,2.931),.035,sides=6,omit='')
            B(BOLT,(x,y*1.068,2.84),(.334,.042,.315),Z,omit='end')
            B(BOLT,(x,y*1.069,.475),(.356,.031,.207),Z,omit='end')
            A(FIR,(x,y,2.21),(x-side*1.1,y,3.182),.215)
            A(DARK,(x,y,2.24),(x,y*.702,3.192),.155)
        B(DARK,(x,0,3.17),(.39,8.73,.229),Y)
        for z in (1.29,3.005):
            B(FIR,(x,0,z),(.41,7.15,.14),Y,omit='caps')
        for y in (-2.685,-.895,.895,2.685):
            # Four deep-set glazed bays. Both faces see the painted frosted pane.
            B(GLASS,(x,y,2.148),(.202,1.51,1.44),Z,omit='side')
            for sign in PAIR:
                B(FIR,(x,y+sign*.797,2.148),(.29,.094,1.618),Z,omit='caps')
                B(FIR,(x,y,2.148+sign*.761),(.305,1.51,.09),Y,omit='caps')
            B(DARK,(x+side*.121,y,2.148),(.061,.061,1.455),Z,omit='caps')
            B(DARK,(x+side*.138,y,2.142),(.064,1.516,.07),Y,omit='caps')
            if s.tier==2:
                B(FIR,(x+side*.166,y,1.391),(.225,1.716,.046),Y)
        B(FIR,(x,0,1.765),(.415,.235,2.9),Z,omit='caps')

        y=side*3.73
        B(DARK,(0,y,3.198),(12.795,.393,.262),X)
        # Inset board infill sandwiched between the tie and paired rafters.
        gable=k.sweep('Gable',[(-6.24,3.24),(6.24,3.24),(0,6.27)],.202,(0,y,0))
        s.kit(gable,HULL,Z)
        if side<0:
            B(FIR,(0,y+side*.14,4.394),(3.79,.122,1.095),X)
            B(SIGN,(0,y+side*.216,4.394),(3.52,.046,.853),Z,omit='end')
            if s.tier:
                for z in (3.898,4.902):
                    B(DARK,(0,y+side*.231,z),(3.812,.072,.099),X)
                for dx in PAIR:
                    B(DARK,(dx*1.842,y+side*.231,4.403),(.115,.072,.927),Z,omit='caps')
        for xx in PAIR:
            A(FIR,(0,side*4.39,6.261),(xx*7.435,side*4.39,2.78),.188,.196,omit='')
            if s.tier:
                A(DARK,(0,side*4.43,6.355),(xx*7.419,side*4.43,2.883),.082,.197,omit='')


def roof(s):
    # The roof lining and snow share the same boundary. A broken, rounded edge
    # gives the snow a continuous overhang without putting a hard cap over it.
    for side in PAIR:
        roof=k.sweep('Soffit',[(0,6.165),(side*7.425,2.69),(side*7.425,2.92),(0,6.395)],8.684)
        s.kit(roof,WOOD,Y,'ridge')
        s.block(FIR,(side*7.425,0,2.802),(.147,8.86,.225),Y)
        nx,ny=((7,8),(10,10),(13,13))[s.tier]
        def grid(i,j):
            a,b=i/nx,j/ny
            noise=.027*sin(39*a+side*7*b)+.044*cos(14*b+11*a)+.011*sin(45*b-13*a)
            return V((side*(7.497*a+.016*sin(34*b)*a),8.88*(b-.5)+.024*sin(a*22),6.779-3.505*a+noise))
        for i in range(nx):
            for j in range(ny):
                pts=[grid(i,j),grid(i+1,j),grid(i+1,j+1),grid(i,j+1)]
                if not i:
                    for p in (pts[0],pts[3]):
                        p.x=0
                        p.z=6.784+.054*cos(p.y*2.68)
                s.face(SNOW,pts,Z,smooth='roof')
        edges=[([grid(nx,j) for j in range(ny+1)],X*side)]
        for j in (0,ny):
            edge=[grid(i,j) for i in range(nx+1)]
            edge[0].z=6.784+.054*cos(edge[0].y*2.68)
            edges.append((edge,(-1 if j==0 else 1)*Y))
        for edge,norm in edges:
            arc=[]
            for p in edge:
                tx=p.copy()
                tx.x+=.042*side*(abs(p.x)/7.5)**8
                tx.y+=.039*(p.y/4.44)**11
                if abs(p.x)>7.4:tx.x=side*7.57259
                tx.z-=.098
                lip=tx.copy()
                lip.z=6.386-abs(tx.x)*.468+.036*sin(8*p.y+12*p.x)
                arc.append([p,tx,lip])
            for a,b in zip(arc,arc[1:]):
                for j in range(2):
                    s.face(SNOW,[a[j],b[j],b[j+1],a[j+1]],norm,smooth='roof')
    for side in PAIR:
        # Contrasting drip edge sits directly beneath the snow overhang.
        s.block(IRON,(side*7.491,0,2.862),(.066,8.862,.066),Y)
        for y in ((-3.8,0,3.8) if not s.tier else (-3.8,-1.93,0,1.93,3.8)):
            s.span(DARK,(0,y,6.11),(7.37*side,y,2.66),.18,.169,omit='')


def bank(s):
    for side in PAIR:
        # Separate windrow at the outer wall and behind the left corner.
        n=(13,15,19)[s.tier]
        last=None
        for i in range(n+1):
            q=i/n
            y=-3.61+6.55*q if side==1 else 3.92+q*.75
            h=(.40+.082*sin(7*q)+.65*q+.087*cos(16*q)+.046*cos(31*q))*max(0,sin(q*3.141593))**.48
            if side==1:
                row=[(6.24,y,.21+h),(6.57,y,.154+h*.9),(6.81+h*.48,y,-.025)]
            else:
                row=[(-6.28+q*1.48,3.86,.205),(-6.28+q*1.48,4.16,.15+h*.58),(-6.28+q*1.48,4.55,-.014)]
            if last:
                for k0 in range(2):
                    s.face(SNOW,[last[k0],last[k0+1],row[k0+1],row[k0]],Z,smooth=('bank',side))
            if i in (0,n):
                # Carry the return down to grade at the exposed corner.
                outward=(Y if side==1 else X)*(-1 if i==0 else 1)
                toe=(row[0][0],row[0][1],row[-1][2])
                s.face(SNOW,[*row,toe],outward)
            last=row


def winding(s):
    B,A=s.block,s.span
    cy=-1.75
    n=(26,34,44)[s.tier]
    # 2.35 m nominal radius. The cable sits proud of the root land, nested
    # between the two steel lips which prevent the haul rope walking off.
    band=[(2.15,-.163),(2.449,-.163),(2.449,-.081),
          (2.381,-.056),(2.381,.056),(2.449,.081),(2.449,.163),(2.15,.163)]
    mats=[RIM,RIM,ZINC,BELT,ZINC,RIM,RIM,IRON]
    def radial(i):
        return V((cos(tau*i/n),sin(tau*i/n),0))
    def pt(i,j):
        r,h=band[j]
        return V((0,cy,1.94+h))+r*radial(i%n)
    for i in range(n):
        for j,mat in enumerate(mats):
            j2=(j+1)%len(band)
            pts=[pt(i,j),pt(i+1,j),pt(i+1,j2),pt(i,j2)]
            normal=(pts[1]-pts[0]).cross(pts[3]-pts[0])
            s.face(mat,pts,normal,uv=[(i*12/n,0),((i+1)*12/n,0),((i+1)*12/n,.17),(i*12/n,.17)],
                   smooth=('sheave',j) if abs(normal.normalized().z)<.2 else None)
    for side in PAIR:
        x=side*2.42
        A(IRON,(x,cy,1.94),(x,5.25,2.019),.039,sides=(5,6,8)[s.tier],omit='')
    # Wrap the rope through the near half of the groove up to both tangent
    # stations. The straight rear runs rise only 79 mm across the station.
    sectors=5
    def rope(k,j):
        a=tau*j/sectors
        return V((0,cy,1.94))+radial(k)*(2.42+.039*cos(a))+Z*(.039*sin(a))
    for i in range(n//2,n):
        for j in range(sectors):
            pts=[rope(i,j),rope(i+1,j),rope(i+1,j+1),rope(i,j+1)]
            normal=(pts[1]-pts[0]).cross(pts[3]-pts[0])
            s.face(IRON,pts,normal,smooth='Rope')
    for i in range(6):
        a=tau*i/6+.31
        d=V((cos(a),sin(a),0))
        # Pressed radial webs and separate flanges.
        def spoke(r,z):return V((0,cy,z))+r*d
        A(RIM,spoke(.244,1.94),spoke(2.197,1.94),.156)
        if s.tier:
            for z in (1.843,2.037):
                across=V((-sin(a),cos(a),0))
                p=[spoke(radius,z)+across*w for radius,w in ((.39,-.14),(2.17,-.12),(2.17,.12),(.39,.14))]
                s.face(ZINC,p,Z if z>2 else -Z)
    s.drum(STONE,(0,cy,.209),.755,1.118,10,.541)
    s.drum(BASE,(0,cy,1.318),.56,.1,10)
    s.drum(IRON,(0,cy,1.41),.285,.985,12)
    s.drum(ZINC,(0,cy,1.568),.385,.109,12)
    s.drum(IRON,(0,cy,1.695),.42,.498,12)
    if s.tier:
        for z in (1.71,2.141):s.drum(ZINC,(0,cy,z),.445,.052,14,omit='')
        for i in range(6):
            a=i*tau/6
            s.drum(BOLT,(.33*cos(a),cy+.33*sin(a),2.192),.045,.039,6)
    if s.tier==2:
        # A raised keeper at each spoke end and the paired grease seals.
        for i in range(6):
            a=i*tau/6+.31
            d=V((cos(a),sin(a),0))
            t=V((-sin(a),cos(a),0))
            end=V((0,cy,1.952))+2.103*d
            A(IRON,end-t*.148,end+t*.148,.202,.104)
            for j in PAIR:
                s.drum(ZINC,end+t*j*.066+.099*Z,.039,.034,6)
        s.drum(RIM,(0,cy,1.422),.343,.049,16)
        s.drum(IRON,(0,cy,2.258),.321,.065,16)
    A(IRON,(0,cy,2.325),(0,cy,3.195),.156,sides=10)
    B(DARK,(0,cy,3.245),(12.37,.392,.285),X)
    B(IRON,(0,cy,3.07),(.597,.524,.192))
    B(IRON,(0,-.051,.693),(1.31,.877,.935),X,omit='floor')
    if s.tier:
        B(BOLT,(0,.404,.729),(1.08,.045,.652),Z,omit='end')
        for i in range(4):
            B(BELT,(0,.439,.55+i*.085),(.763,.042,.028),X,omit='end')


def trestle(s):
    B,A=s.block,s.span
    # Splayed columns, transverse ties and an open central V brace.
    def half(z):return 3.21-.215*z
    for side in PAIR:
        x=side*3.13
        B(BASE,(x,5.34993,-.29805),(1.35,1.4,1.4041),Y,omit='floor')
        B(IRON,(x,5.25,.449),(.75,.749,.129),Y,omit='floor')
        A(IRON,(side*half(.48),5.25,.48),(side*half(8.823),5.25,8.823),.34,.381)
        A(IRON,(side*half(2.44),5.25,2.44),(0,5.25,4.862),.178,.18)
        for z in (2.492,4.917,7.249):
            B(BOLT,(side*half(z),5.46,z),(.355,.067,.343),Z,omit='end')
        if s.tier:
            for j in PAIR:
                A(IRON,(side*half(.48),5.25+j*.195,.48),
                  (side*half(8.744),5.25+j*.195,8.744),.417,.033)
            B(IRON,(side*half(8.693),5.25,8.628),(.622,.558,.145))
    for z in (2.492,4.917,7.249):
        B(IRON,(0,5.25,z),(2*half(z),.25,.232),X,omit='caps')
    B(ZINC,(0,5.25,8.892),(5.98,.571,.451),X)
    B(IRON,(0,5.25,8.655),(5.92,.59,.071),X)
    for side in PAIR:
        x=side*2.42
        B(BOLT,(x,4.953,8.888),(.46,.06,.39),Z,omit='end')
        B(BOLT,(x,5.547,8.888),(.46,.06,.39),Z,omit='end')
        B(IRON,(x,5.25,9.184),(.49,.564,.163),Y,omit='floor')
        n=(12,16,20)[s.tier]
        center=V((x,5.25,9.668))
        def roller(mat,r,width):
            A(mat,center-X*width/2,center+X*width/2,r,sides=n,omit='')
        roller(RIM,.435 if s.tier else .44,.135)
        roller(ZINC,.135,.51)
        for sign in PAIR:
            B(IRON,(x+sign*.146,5.25,9.42),(.083,.203,.48),Z,omit='caps',taper=(1,.68))
        if s.tier:
            roller(BELT,.44,.051)
            for sign in PAIR:
                A(ZINC,center+X*.068*sign,center+X*.092*sign,.331,sides=10,omit='')
        if s.tier==2:
            B(ZINC,(x,5.25,9.084),(.712,.634,.108),X)
            for sign in PAIR:
                for dx in PAIR:
                    s.drum(ZINC,(3.13*side+dx*.277,5.25+sign*.264,.51),.062,.084,6)
        # End collars and two-piece keeper plates at each axle.
        for sign in PAIR:
            A(IRON,center+sign*X*.246,center+sign*X*.292,.088,sides=6,omit='')
        if s.tier:
            for z in (2.48,4.90,7.25):
                B(BOLT,(side*half(z),5.021,z),(.353,.07,.324),Z,omit='end')
    if s.tier:
        B(SNOW,(0,5.25,9.151),(4.36,.537,.082),X,omit='floor',taper=(.985,.84))
    if s.tier==2:
        for z in (2.492,4.917,7.249):
            for j in PAIR:
                B(ZINC,(0,5.25,z+.108*j),(2*half(z)-.169,.278,.031),X,omit='caps')


def run(label):
    tier=['004','004-medium','004-high'].index(label)
    k.lpm.reset()
    paint.surface.reset()
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
    s=Assembly(tier)
    for component in (platform,shed,roof,bank,winding,trestle):
        n=s.count()
        component(s)
        print(label,component.__name__,s.count()-n,flush=True)
    print('Triangle count',s.count(),flush=True)
    assert s.count()<=(3164,4746,6328)[tier]
    s.finish(label)


for label in sys.argv[sys.argv.index('--')+1:]:
    run(label)
