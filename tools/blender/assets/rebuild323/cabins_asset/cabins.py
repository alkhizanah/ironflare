"""050 · Construction site offices in metres."""

from pathlib import Path
from collections import defaultdict
from math import sin, cos, tau
from random import Random
import json, os, sys
import numpy as np
import paint

ROOT = Path("/home/siduck/ssd/ironflare/rebuild323")
T = Path(os.environ["TMPDIR"]) / "cabins_asset"
BASE = json.loads((ROOT / "spec.json").read_text())["050"]
KEYS = ["050", "050-medium", "050-high"]
V = np.asarray
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
UP = (0, 0, 1)


class Cabins:
    def __init__(self, key):
        self.key = key
        self.level = KEYS.index(key)
        self.spec = dict(BASE, cap=int(BASE["cap"] * (1 + self.level * 0.5)))
        self.spec["cap"] = (3830,5757,7676)[self.level]
        self.spec["materials"] = [
            (.67, .04, ["Coated panels"]),
            (.265, .16, ["glazing", "glass", "smoke"]),
            (.59, .37, ["galvanized", "steel", "post", "grip", "bracket", "plate", "nosing"]),
            (.69, .0, ["yellow"]),
        ]
        self.r = Random(84)
        self.walls = defaultdict(list)
        self.side = 0
        self.origin = (0, 0)
        self.group = "Foundations"

    def turn(self, p):
        x, y, z = p
        a, b = self.origin
        u, v = ((x, y), (-y, x), (-x, -y), (y, -x))[self.side]
        return (float(a + u), float(b + v), float(z))

    def face(self, points, m, uv=None, normal=None):
        if uv is None:
            n = len(points)
            uv = (
                QUAD
                if n == 4
                else [(0.5 + 0.48 * cos(tau * j / n), 0.5 + 0.48 * sin(tau * j / n)) for j in range(n)]
            )
        if normal is not None:
            a, b, c = map(V, points[:3])
            if np.dot(np.cross(b - a, c - a), V(normal)) < 0:
                points = points[::-1]
                uv = uv[::-1]
        self.walls[self.group].append(([self.turn(pt) for pt in points], m, uv))

    def beam(self, a, b, w, h, m="steel", ends="ab"):
        a, b = V(a), V(b)
        u = b - a
        length = float(np.linalg.norm(u))
        u = u / length
        v = np.cross((0, 1, 0) if abs(u[2]) > 0.98 else UP, u)
        v *= w / 2 / np.linalg.norm(v)
        p = np.cross(u, v) * h / w
        section = [-v - p, v - p, v + p, -v + p]
        start = [a + q for q in section]
        stop = [b + q for q in section]
        for i in range(4):
            if str(i) in ends:
                continue
            span = min(1, length / 4.8)
            x = self.r.uniform(0, 1 - span)
            y = self.r.uniform(0.01, 0.23)
            d = min(0.745, (w if i % 2 else h) * 2.55)
            self.face(
                [start[i - 1], start[i], stop[i], stop[i - 1]],
                m,
                [(x, y), (x, y + d), (x + span, y + d), (x + span, y)],
            )
        if "a" in ends:
            self.face(start[::-1], m)
        if "b" in ends:
            self.face(stop, m)

    def block(self, x, y, z, w, d, h, m="steel", skip="d", taper=1, front=None, top=None):
        def shape(r, z):
            return [
                (x + u * w * 0.5 * r, y + v * d * 0.5 * r, z)
                for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]

        a, b = shape(1, z), shape(taper, z + h)
        for j, k in enumerate("frbl"):
            if k in skip:
                continue
            e = (j + 1) % 4
            poly = [a[j], a[e], b[e], b[j]]
            material = front if not j and front else m
            uv = QUAD
            self.face(poly, material, uv)
        if "t" not in skip:
            self.face(b, top or m)
        if "d" not in skip:
            self.face(a[::-1], m)

    def opening(self, x, z, w, h, base, kind):
        # All elevations are in the unit's front coordinate frame.
        # The outer shell, folded return and rubber gasket step back
        # into a separate glazing plane. The four corners are mitred.
        door = kind == "door"
        hatch = kind == "hatch"
        color = "trim" if not (door or hatch) else "jamb"
        lip = .048 if hatch else .091 if door else .075
        inset = .022 if hatch else .054 if door else .068
        def ring(t, d):
            return [(x+i*(w/2-t),-base-d,z+j*(h/2-t))
                    for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        rows = [(0,-.004), (0,lip), (inset,lip), (inset,lip-.020),
                (inset+.017,lip-.036)]
        surfaces=[color,color,color,"rubber"]
        if self.level:
            rows[1:2]=[(0,lip-.009),(.009,lip)]
            surfaces.insert(1,color)
        if self.level==2 and not door:
            rows.extend([(inset+.029,lip-.036),(inset+.029,lip-.043)])
            surfaces.extend(["rubber","rubber"])
        a = ring(*rows[0])
        for dim, m in zip(rows[1:],surfaces):
            b=ring(*dim)
            for j in range(4):
                self.face([a[j-1],a[j],b[j],b[j-1]],m)
            a=b
        self.face(a,"door" if door else ("smoke" if self.side==2 else "glass"))
        if kind=="double":
            self.beam((x,-base-.048,z-h/2+.057),(x,-base-.048,z+h/2-.057),.054,.046,"trim","")
            if self.level:
                for side in [-1,1]:
                    self.beam((x+.032*side,-base-.041,z-h/2+.062),
                              (x+.032*side,-base-.041,z+h/2-.062),.013,.017,"rubber","")
        if not (door or hatch):
            self.block(x,-base-.060,z-h/2-.021,w+.043,.087,.042,"trim","")
        if door:
            # Door panel seats 55 mm proud of the cladding.
            self.opening(x,z+.55,.425,.461,base+.055,"hatch")
            self.block(x+.351,-base-.073,z-.143,.073,.056,.221,"plate","b")
            self.block(x+.302,-base-.13,z-.087,.174,.081,.042,"fold","")
            for dz in [-.805,0,.805]:
                self.block(x-w*.5+.026,-base-.103,z+dz-.058,.044,.055,.116,"steel","b")

    def office(self, x, floor, index):
        self.origin=(x,1)
        self.side=0
        B,L=self.beam,self.block
        z=floor*3.40
        self.group="Unit %s | galvanized end frames"%index
        L(0,0,z,4.019,5.958,.166,"post","")
        L(0,0,z+3.144,4.024,6.01988,.216 if self.level==2 else .24599,"coping","",top="roof")
        if self.level:
            L(0,0,z+3.311,4.045,6.016,.031,"fold","")
            L(0,0,z+3.135,4.032,6.009,.028,"steel","")
        for i in [-1,1]:
            for j in [-1,1]:
                if floor:
                    # Corner locks bridge the thin joint above the lower roof.
                    L(i*1.897,j*2.862,3.343,.226,.255,.083,"post","dt")
                B((i*1.924,j*2.901,z+.162),(i*1.924,j*2.901,z+3.15),.152,.187,"post","")
                if self.level:
                    L(i*1.92,j*2.906,z+.079,.175,.205,.143,"plate","dt")
                    L(i*1.92,j*2.906,z+3.057,.174,.205,.169,"plate","dt")
        if index in (0,1,3):
            # Folded galvanized flashing closes each narrow stacking joint.
            L(2.05,0,z+.011,.135,5.814,3.378,"post","")
        # Every field is laid up from twelve independently weathered panels.
        # The side walls have 18 seams at the same module pitch.
        self.group="Unit %s | skin and seals"%index
        for q in range(4):
            self.side=q
            side=q%2==1
            base=1.919 if side else 2.906
            half=2.853 if side else 1.885
            self.face([(-half,-base,z+.158),(half,-base,z+.158),
                       (half,-base,z+3.15),(-half,-base,z+3.15)],"end" if side else "wall")
            if side:
                for a in range(-2,3):
                    center=a*.951
                    self.face([(center-.022,-base-.001,z+.159),(center,-base-.031,z+.159),
                               (center,-base-.031,z+3.146),(center-.022,-base-.001,z+3.146)],"flute")
                    self.face([(center,-base-.031,z+.159),(center+.022,-base-.001,z+.159),
                               (center+.022,-base-.001,z+3.146),(center,-base-.031,z+3.146)],"flute")
            if self.level==2 and not side:
                for n in range(1,12):
                    center=(n/12-.5)*3.77
                    for start,end in [(.167,.921),(2.456,3.148)]:
                        if q==0 and -.33<center<.84 and start<1: continue
                        L(center,-base-.006,z+start,.024,.019,end-start,"jamb" if start<1 else "trim","btd")
            if side: continue
            if q==0:
                self.opening(-1.07,z+1.705,1.307,1.149,base,"double")
                self.opening(.254,z+1.302,1.126,2.294,base,"door")
                self.opening(1.323,z+1.705,.675,1.149,base,"single")
            else:
                for pos in (-.89,.89):
                    self.opening(pos,z+1.705,1.194,1.149,base,"single")
        if self.level==2:
            self.group="Unit %s | roof-lock upstands"%index
            self.side=0
            for a in range(-5,6):
                u=.336*a
                self.face([(u-.022,-2.973,z+3.354),(u,-2.973,z+3.39),
                           (u,2.973,z+3.39),(u-.022,2.973,z+3.354)],"fold")
                self.face([(u,-2.973,z+3.39),(u+.022,-2.973,z+3.354),
                           (u+.022,2.973,z+3.354),(u,2.973,z+3.39)],"fold")

    def handrail(self,a,b,diameter):
        diameter *= 1.19
        n=(6,8,12)[self.level]
        a,b=V(a),V(b)
        k=b-a
        k=k/np.linalg.norm(k)
        i=np.cross((0,1,0) if abs(k[2])>.9 else UP,k)
        i=i/np.linalg.norm(i)
        j=np.cross(k,i)
        arc=[(i*cos(m*tau/n)+j*sin(m*tau/n))*diameter/2 for m in range(n)]
        u,v=[[p+r for r in arc] for p in (a,b)]
        # Unwrap the entire pipe once. Mapping the whole chart across each
        # narrow facet picked up gray steel in the browser's coarser mips.
        length=np.linalg.norm(b-a)
        half_x=min(.445, length*32/1012)
        half_y=np.pi*diameter*32/116
        for m in range(n):
            v0=.5+half_y*(2*m/n-1)
            v1=.5+half_y*(2*(m+1)/n-1)
            self.face([u[m-1],u[m],v[m],v[m-1]],"yellow",
                      [(.5-half_x,v0),(.5-half_x,v1),(.5+half_x,v1),(.5+half_x,v0)])
        ring=[(.5+diameter*32*cos(tau*m/n)/1012,
               .5+diameter*32*sin(tau*m/n)/116) for m in range(n)]
        self.face(u[::-1],"yellow",ring[::-1])
        self.face(v,"yellow",ring)

    def scaffold(self):
        self.origin=(0,0)
        self.side=0
        B,L,H=self.beam,self.block,self.handrail
        self.group="Platform | carrying channels and bearings"
        # A square coping traces the outer extent of the original landing.
        L(4.086,-2.919,3.323,12.406,1.849,.077,"nosing","",top="grip")
        L(4.083,-3.704,3.092,12.44,.17,.237,"post","",front="channel")
        for z in [3.083,3.301]:
            L(4.083,-3.705,z,12.44,.235,.032,"steel","")
        L(4.086,-2.085,3.139,12.39,.155,.189,"post","")
        for idx,x in enumerate([-2.001,2,6.07,10.195]):
            L(x,-3.71,0,.27,.256,.062,"plate","")
            L(x,-3.71,.062,.144,.144,3.038,"post","dt")
            L(x,-3.71,3.009,.231,.229,.091,"bracket","")
            L(x,-3.83,3.08,.192,.04988,.248,"plate","b")
            if self.level:
                for u in (-.092,.092):
                    B((x+u,-3.81,.06),(x+u,-3.81,.091),.04,.04,"steel","b")
        for i in range(10):
            x=-2.046+12.26*i/9
            B((x,-3.697,3.206),(x,-2.011,3.206),.146,.239,
              "post","ab" if i in (0,9) else "")
            if self.level:
                L(x,-2.038,3.096,.234,.245,.245,"bracket","")
            if self.level==2:
                B((x,-3.695,3.092),(x,-2.01,3.092),.186,.028,"steel","ab")
        self.group="Platform | fall arrest"
        L(4.077,-3.76,3.397,12.306,.05,.151,"yellow","")
        L(10.227,-2.898,3.397,.05,1.756,.151,"yellow","")
        for z,d in [(3.942,.05),(4.49,.077)]:
            H((-2.055,-3.792,z),(10.226,-3.792,z),d)
            H((10.226,-3.792,z),(10.226,-2.028,z),d)
        for i in range(8):
            x=-2.046+12.272*i/7
            H((x,-3.792,3.363),(x,-3.792,4.49),.073)
            L(x,-3.791,3.334,.112,.117,.118,"bracket","")
        H((10.226,-2.028,3.35),(10.226,-2.028,4.49),.073)
        if self.level:
            for i in range(7):
                x=-2.046+12.272*(i+.5)/7
                L(x,-3.817,3.127,.143,.062,.188,"plate","b")

    def stair(self):
        B,L,H=self.beam,self.block,self.handrail
        self.group="Stair | feet, landing and twin stringers"
        # Eighteen open risers fit the original 7.2 m run and 3.4 m rise.
        # The sloped members use vertical end cuts bearing into the shoes.
        left,right=-9.246,-2.052
        def axis(t):
            return left+(right-left)*t,.047+3.288*t
        for y in [-3.732,-2.123]:
            L(-9.15,y,-.08706,.32184,.219,.14706,"post","")
            L(-9.167,y,.048,.261,.158,.153,"plate","")
            L(-2.115,y,3.07,.287,.193,.245,"plate","")
            for j in range(1 if self.level==0 else 3):
                a,b=axis(0),axis(1)
                z=(0,.115,-.115)[j]
                w=(.123,.169,.169)[j]
                h=(.249,.028,.028)[j]
                v=[[ (x,y-w*.5,d+z-h*.5),(x,y+w*.5,d+z-h*.5),
                     (x,y+w*.5,d+z+h*.5),(x,y-w*.5,d+z+h*.5)] for x,d in (a,b)]
                for k in range(4):
                    self.face([v[0][k-1],v[0][k],v[1][k],v[1][k-1]],
                              "channel" if k in (0,2) else "steel",
                              [(0,0),(0,1),(1,1),(1,0)])
                self.face(v[0][::-1],"steel")
                self.face(v[1],"steel")
            x,z=axis(.476)
            L(x,y,0,.239,.219,.066,"plate","")
            L(x,y,.06,.108,.108,z-.147,"post","dt")
            L(x,y,z-.183,.255,.15,.11,"bracket","")
        self.group="Stair | anti-slip treads"
        for i in range(18):
            x=left+(i+.5)*(right-left)/18
            z=3.4*(i+1)/18
            L(x,-2.9275,z-.064,.39,1.566,.064,"nosing","",top="grip")
            L(x-.184,-2.9275,z-.065,.034,1.567,.072,"steel","")
        self.group="Stair | guardrail and base clamps"
        for z,d in ((.60,.051),(1.09,.072)):
            H((left+.047,-3.793,z),(right+.033,-3.793,z+3.4),d)
        for r in (0,1/3,2/3):
            x,z=axis(r)
            H((x+.047,-3.793,z),(x+.047,-3.793,1.09+3.4*r),.069)
            L(x+.072,-3.821,z-.098,.135,.062,.207,"plate","")
        if self.level==2:
            for i in range(18):
                x,z=axis((i+.5)/18)
                L(x,-3.819,z-.056,.114,.047,.127,"plate","b")

    def generate(self,charts):
        for index,x in enumerate([0,4.1,8.2,2.05,6.15]):
            self.office(x,int(index>2),index)
        self.scaffold()
        self.stair()
        totals={region:sum(len(face)-2 for face,m,uv in chunk) for region,chunk in self.walls.items()}
        print(self.key, sum(totals.values()), totals,flush=True)
        assert sum(totals.values())<=self.spec["cap"]
        (T/(self.key+".json")).write_text(json.dumps([self.spec,charts,self.walls]))

if __name__=="__main__":
    charts=paint.generate(T)
    for key in sys.argv[1:] or KEYS:
        Cabins(key).generate(charts)
