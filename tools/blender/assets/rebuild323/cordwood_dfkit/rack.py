"""Build the staged alpine cordwood rack.

blender -b -t 1 --factory-startup --python-exit-code 1 -P \
    tools/blender/assets/rebuild323/cordwood_dfkit/rack.py -- 012 012-medium 012-high
"""
import sys
import json
from math import pi, tau, cos, sin, hypot
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V, Matrix as M

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import woodgrain

OUT=Path.home()/'ssd/ironflare/rebuild323/dfkit'
SPEC=json.loads((OUT.parent/'spec.json').read_text())['012']
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
PAIR=(-1,1)


class Rack:
    def __init__(self,tier):
        self.tier=tier
        self.verts=[]
        self.faces=[]
        self.mats=[]
        self.uv=[]
        self.smooth=[]
        self.weld={}

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,key,pts,normal,axis=Z,uv=None,smooth=None):
        pts=[V(p) for p in pts]
        n=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        assert n.length>.99
        if n.dot(normal)<0:
            pts.reverse()
            n=-n
            if uv is not None:
                uv=uv[::-1]
        if uv is None:
            v=axis.normalized()
            if abs(n.dot(v))>.99:
                v=Y if abs(n.y)<.99 else X
            u=v.cross(n).normalized()
            v=n.cross(u).normalized()
            if key=='Strap' and abs(n.x)>.9:
                uv=[(.5+p.y/.475,.5+(p.z-.549)/.076) for p in pts]
            else:
                uv=[(p.dot(u)/.63, p.dot(v)/1.05) for p in pts]
        ids=[]
        for p in pts:
            token=(smooth,tuple(p))
            if token not in self.weld:
                self.weld[token]=len(self.verts)
                self.verts.append(tuple(p))
            ids.append(self.weld[token])
        self.faces.append(ids)
        self.mats.append(key)
        self.uv.extend(uv)
        self.smooth.append(smooth is not None)

    def kit(self,ob,key,axis,transform=None,omit=''):
        if transform is not None:
            ob.data.transform(transform)
        me=ob.data
        me.update()
        for f in me.polygons:
            n=f.normal
            if ('caps' in omit and abs(n.dot(axis.normalized()))>.99 or
                'top' in omit and n.z>.98 or
                'inside' in omit and n.x*f.center.x<-.8 or
                'foot' in omit and n.z<-.98):
                continue
            self.face(key,[me.vertices[i].co for i in f.vertices],n,axis)
        bpy.data.objects.remove(ob,do_unlink=True)

    def box(self,key,c,d,axis,omit=''):
        self.kit(k.box(key,d,(c[0],c[1],c[2]-d[2]*.5)),key,axis,omit=omit)

    def finish(self,label):
        me=bpy.data.meshes.new('Cordwood rack')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        ob=bpy.data.objects.new('Alpine cordwood',me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        uv=me.uv_layers.new(name='Sawn faces and grain')
        uv.data.foreach_set('uv',[q for p in self.uv for q in p])
        for key in sorted(set(self.mats)):
            me.materials.append(woodgrain.material(key))
        for f,mat,smooth in zip(me.polygons,self.mats,self.smooth):
            f.material_index=me.materials.find(mat)
            f.use_smooth=smooth
        for axis in range(3):
            a=min(p[axis] for p in self.verts)
            b=max(p[axis] for p in self.verts)
            assert abs(a-SPEC['lo'][axis])<.002 and abs(b-SPEC['hi'][axis])<.002,(axis,a,b)
        assert not me.validate(verbose=True)
        assert all(f.area>1e-7 for f in me.polygons)
        bpy.context.scene['triangles']=self.count()
        bpy.context.scene['recipe']='alpine/cordwood'
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
            export_image_format='JPEG',export_jpeg_quality=93,export_yup=True,export_animations=False)


def rounds(s):
    # Relative sizes from the stack. Odd courses sit in the saddles below.
    widths=[[18,22,20,17,20,16,21,20,19],
            [21,18,19,17,21,22,16,22],
            [18,19,23,15,19,19,21,18,21],
            [22,17,20,19,15,20,19,23]]
    depths=[.239,.175,.267,.214,.248,.188,.274,.157,.212,
            .176,.289,.221,.156,.24,.219,.273,.198,
            .272,.195,.252,.168,.281,.182,.222,.292,.18,
            .279,.231,.172,.255,.183,.235,.186,.281]
    cuts=[]
    serial=0
    for row,width in enumerate(widths):
        scale=[1.745,1.596,1.744,1.59][row]/sum(width)
        x0=[-.8725,-.792,-.872,-.799][row]
        for j,unit in enumerate(width):
            rng=Random(929+serial)
            sides=(5,7,9)[s.tier]+int(serial==0 and not s.tier)
            radius=unit*scale*.5
            x=x0+radius
            x0+=2*radius
            # Small changes in ovality and thickness keep the stack interlocked.
            rz=.101+.41*(radius-.096)+rng.uniform(-.006,.004)
            z=[.111+rz,.383,.559,.742][row]
            if row:
                z+=rng.uniform(-.012,.013)
            mult=(1.231,1.142,1.103)[s.tier]
            rx=(radius*.85+.0148)*mult
            rz*=mult
            phase=rng.uniform(0,tau)
            if not row:
                phase=-pi/2+pi/sides+rng.uniform(-.12,.12)
            y0=-depths[serial]
            y1=rng.uniform(.17,.26)
            if serial==24:
                y0=-.30025
            if serial==11:
                y1=.27067
            bevel=rng.uniform(-.013,.013)
            tilt=rng.uniform(-.012,.012)
            arcs=[]
            for i in range(sides):
                a=i*tau/sides+phase+.033*sin(i*9+serial)
                r=1+.021*cos(a*3+serial*.8)+.014*sin(a*2+serial)
                arcs.append((r*cos(a),r*sin(a)))
            if not row:
                z=.113-min(b*rz for _,b in arcs)
            cuts.append((x,z,rx,rz,row,sides,arcs,y0,y1,bevel,tilt))
            serial+=1

    # Compress bark at contact with a neighbouring round, leaving an unbroken
    # saw face even where a smaller log rests between two fuller pieces.
    for serial,(x,z,rx,rz,row,sides,arcs,y0,y1,bevel,tilt) in enumerate(cuts):
        section=[]
        for a,b in arcs:
            reach=1.
            for xx,zz,rx2,rz2,*_ in cuts:
                dx,dz=xx-x,zz-z
                dist=hypot(dx,dz)
                if not .01<dist<.27:
                    continue
                dx,dz=dx/dist,dz/dist
                here=hypot(rx*dx,rz*dz)
                there=hypot(rx2*dx,rz2*dz)
                # Allow bark compression under load. The low polygonal corners
                # are farther from the axis than the high tier's.
                limit=dist*here/(here+there)+(.017,.012,.008)[s.tier]
                projection=a*rx*dx+b*rz*dz
                if projection>limit:
                    reach=min(reach,limit/projection)
            section.append((a*reach,b*reach))
        rings=[]
        for sign,y in zip(PAIR,(y0,y1)):
            ring=[V((x+rx*a,y+(0 if serial in (24,11) else bevel*a+tilt*b),z+rz*b)) for a,b in section]
            rings.append(ring)
            tile=(serial*7+row*3+(0 if sign<0 else 5))%16
            roll=serial*2.11+sign*.83
            c,d=cos(roll),sin(roll)
            size=(.467,.428,.407)[s.tier]+.006*sin(serial*4.35)
            uv=[((tile%4+.5+size*(a*c-b*d))/4,(tile//4+.5+size*(a*d+b*c))/4) for a,b in arcs]
            s.face('Saw cuts',ring,Y*sign,uv=uv)
        for i,(a,b) in enumerate(arcs):
            u=serial*.37+i/sides
            v=u+1/sides
            j2=(i+1)%sides
            offset=serial*.134
            path=[rings[0][i],rings[0][j2],rings[1][j2],rings[1][i]]
            s.face('Fir bark',path,V((a,0,b)),
                   uv=[(u,offset),(v,offset),(v,offset+.92),(u,offset+.92)],smooth=serial)


def supports(s):
    for sign in PAIR:
        x=sign*.9115
        for side in PAIR:
            y=.199*side
            h=.903 if side<0 else 1.012
            d=(0,.009,.012)[s.tier]
            if d:
                ring=[(-.053+d,-.051),(.053-d,-.051),(.053,-.051+d),(.053,.051-d),
                      (.053-d,.051),(-.053+d,.051),(-.053,.051-d),(-.053,-.051+d)]
            else:
                ring=[(-.053,-.051),(.053,-.051),(.053,.051),(-.053,.051)]
            ob=k.sweep('Posts',ring,h-.02,(x,y,.02),axis='z')
            s.kit(ob,'Oak',Z,omit='top foot')
            lip=[V((x+u,y+v,h)) for u,v in ring]
            top=V((x-.004*sign,y+.003,h+.028))
            for i,a in enumerate(lip):
                b=lip[(i+1)%len(lip)]
                s.face('Snow',[a,b,top],Z,smooth=('post',sign,side))
        s.box('Oak',(0,.157*sign,.071),(1.777,.105,.083),X,'caps')
        # Both narrow ends carry a diagonal timber from low front to high back.
        a=V((sign*.938,-.196,.079))
        b=V((sign*.938,.196,.919))
        axis=b-a
        tr=M.Translation(a)@Z.rotation_difference(axis.normalized()).to_matrix().to_4x4()
        s.kit(k.box('Brace',(.045,.071,axis.length)),'Brace',axis,tr,'caps')
        s.box('Strap',(.969*sign,0,.549),(.011,.475,.076),Y)
        for side in PAIR:
            start=V((.974*sign,side*.199,.549))
            n=(3,6,8)[s.tier]
            tr=M.Translation(start)@Z.rotation_difference(sign*X).to_matrix().to_4x4()
            s.kit(k.prism('Head',n,.019,.011,radius_top=.016),'Zinc',X,tr,'inside')


def cover(s):
    # Snow hugs the shallow pitch of the plank between the four uprights.
    y0,y1=-.266,.249
    def roof(y):
        return .903+.137*y
    ob=k.box('Lid',(1.744,y1-y0,.026),(0,(y1+y0)/2,0))
    for v in ob.data.vertices:
        v.co.z+=roof(v.co.y)
    s.kit(ob,'Oak',X,omit='top')
    nx=(3,4,12)[s.tier]
    rows=[]
    for j in range(3):
        y=y0+(y1-y0)*j*.5
        row=[]
        for i in range(nx+1):
            x=-.872+i*1.744/nx
            z=roof(y)+.061+.007*sin(12*x+j*2)+.004*cos(29*x+j)+(.017 if j==1 else 0)
            lip=(1-abs(x/.872)**8)*(.009*sin(18*x)+.006*cos(33*x))
            row.append(V((x,y+(j-1)*abs(lip),z+.43*lip)))
        rows.append(row)
    for j in range(2):
        for i in range(nx):
            s.face('Snow',[rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]],Z,smooth='blanket')
    lip=rows[0]+[rows[1][-1]]+rows[2][::-1]+[rows[1][0]]
    for i,a in enumerate(lip):
        b=lip[(i+1)%len(lip)]
        floor=lambda p: V((p.x,min(y1,max(y0,p.y)),roof(min(y1,max(y0,p.y)))+.025))
        s.face('Snow',[a,b,floor(b),floor(a)],(b-a).cross(Z),smooth='blanket')


def build(label):
    tier=['012','012-medium','012-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.temporary_directory='/home/siduck/ssd/tmp'
    s=Rack(tier)
    for component in (rounds,supports,cover):
        n=s.count()
        component(s)
        print(label,component.__name__,s.count()-n,flush=True)
    print('Triangle count',s.count(),flush=True)
    assert s.count()<=(724,1086,1448)[tier]
    s.finish(label)


for label in sys.argv[sys.argv.index('--')+1:]:
    build(label)
