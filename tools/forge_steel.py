"""Bake the sword mode arsenal and its shared brushed-metal PBR atlas."""
from pathlib import Path
from math import sin, cos, pi
import struct
import io
import json

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / 'src/client/assets/sword'
NAMES = ('tempest', 'talon', 'sunfall', 'breaker', 'northstar')
IRON, EDGE, DARK, GOLD, GRIP, BLUE, FIRE, BONE = range(8)


def atlas():
    rng = np.random.default_rng(373)
    y, x = np.indices((512, 256))
    slot = x // 32
    u = (x % 32) / 32
    palette = np.array([(153, 164, 173), (214, 226, 239), (54, 62, 73), (213, 146, 66),
                        (67, 38, 32), (41, 206, 251), (255, 97, 24), (212, 199, 154)])
    grain = rng.normal(0, 0.045, x.shape) + rng.normal(0, 0.045, (1, 256))
    folded = np.sin(x*2.1 + 2*np.sin(0.027*y) + np.sin(y*.067 + x*.15))
    rib = np.cos(y*.38 + 3*np.abs(2*u-1))
    wear = np.maximum(0, np.cos(0.53*y+3.1*x+np.sin(.009*y))-.97)*6
    light = 0.97 + grain*.61 + .022*folded + wear*.55 + .065*np.cos(2*pi*u)
    light[slot == GRIP] += .28*rib[slot == GRIP]
    base = palette[slot] * light[..., None]
    rough = np.array([80, 42, 110, 73, 180, 51, 58, 123])[slot] + 70*grain + 8*folded
    metal = np.array([235, 246, 192, 232, 5, 66, 67, 15])[slot]
    mr = np.stack((np.full_like(x, 255), rough, metal), -1)
    for pixels in (base, mr):
        buf = io.BytesIO()
        Image.fromarray(np.clip(pixels, 0, 255).astype('uint8')).save(buf, 'JPEG', quality=91, subsampling=0)
        yield buf.getvalue()


class Forge:
    def __init__(self, lod):
        self.lod = lod
        self.v, self.n, self.uv, self.indices = [], [], [], []

    def face(self, points, mat):
        a, b, c = np.array(points[:3])
        normal = np.cross(b-a, c-a)
        length = np.linalg.norm(normal)
        if length < 1e-10:
            return
        normal /= length
        first = len(self.v)
        for i, point in enumerate(points):
            self.v.append(point)
            self.n.append(normal)
            self.uv.append(((mat + (.17 if i in (0, 1) else .83)) / 8,
                            .03 + .94*(point[1]+.31)/1.7))
        for i in range(1, len(points)-1):
            self.indices.extend((first, first+i, first+i+1))

    def loft(self, rings, colors):
        for a, b in zip(rings, rings[1:]):
            for j in range(len(a)):
                k = (j+1) % len(a)
                self.face([a[j], b[j], b[k], a[k]], colors[j % len(colors)])
        self.face(rings[0], colors[0])
        self.face(rings[-1][::-1], colors[0])

    def shaft(self, start, end, radius, mat, tip=None, sides=None):
        sides = sides or [10, 6, 4][self.lod]
        rings = [[(r*cos(i*2*pi/sides), y, r*sin(i*2*pi/sides)) for i in range(sides)]
                 for y, r in [(start, radius), (end, radius if tip is None else tip)]]
        self.loft(rings, [mat])

    def blade(self, rows, colors, angle=0):
        rings = []
        for y, left, right, thickness in rows:
            mid = (left+right)*.5
            profile = [(right, 0), (.62*right+.38*mid, thickness), (.62*left+.38*mid, thickness),
                       (left, 0), (.62*left+.38*mid, -thickness), (.62*right+.38*mid, -thickness)]
            rings.append([(x*cos(angle)-z*sin(angle), y, x*sin(angle)+z*cos(angle)) for x, z in profile])
        self.loft(rings, colors)

    def build(self, name):
        long = name in ('tempest', 'breaker', 'northstar')
        low = -.248 if long else -.1
        self.shaft(low, .089, .019, GRIP, .016)
        self.shaft(low-.029, low+.002, .013, GOLD, .025)
        self.shaft(low+.002, low+.016, .025, DARK, .019)
        self.shaft(.05, .082, .022, GOLD, .026)
        if self.lod == 0:
            for y in np.arange(low+.022, .045, .019):
                self.shaft(y, y+.004, .0198, DARK, .0191, 8)
        if name in ('tempest', 'northstar'):
            for sign in (-1, 1):
                self.blade([(.048, .006, .044, .017), (.083, .008, .096, .016),
                            (.108, .055, .102, .009), (.162, .126, .13, .002)], [GOLD, DARK, GOLD], pi*(sign < 0))
        if name == 'tempest':
            rows = []
            count = [24, 13, 7][self.lod]
            for t in [i/count*.94 for i in range(count)] + [.975, 1]:
                x = .17*t*(1-t)
                w = (.044-.018*t)*max(.022, min(1, (1-t)/.06))
                rows.append((.077+1.273*t, x-w, x+w, .009-.005*t))
            self.blade(rows, [EDGE, IRON, DARK])
            if self.lod < 2:
                for turn in (0, pi):
                    for y in [.116, .154, .192]:
                        self.blade([(y,.023,.045,.009),(y+.022,.025,.044,.009)], [GOLD], turn)
        else:
            top = {'talon':.899,'breaker':1.304,'sunfall':.911,'northstar':.96}[name]
            self.shaft(.078, top, .022, DARK, .016)
            self.shaft(.083, .139, .028, IRON, .024)
            self.shaft(top-.21, top-.15, .024, GOLD, .03)
            if self.lod < 2:
                for y in [.15,.17,top-.245,top-.229]:
                    self.shaft(y,y+.009,.024,GOLD)
            if name == 'talon':
                self.blade([(.51,.215,.219,.002),(.596,.157,.249,.011),(.68,.122,.265,.019),
                            (.746,-.042,.268,.031),(.83,-.056,.252,.038),(.897,-.036,.219,.026),
                            (.948,.174,.184,.003)], [EDGE, IRON, GOLD])
                self.blade([(.75,-.05,.024,.026),(.826,-.14,.022,.036),(.85,-.145,.022,.022),
                            (.883,-.025,.021,.012)], [DARK, GOLD, EDGE])
                self.shaft(.702,.907,.037,DARK,.041)
                self.shaft(.875,.922,.044,GOLD,.023)
            elif name == 'sunfall':
                self.shaft(.66,.927,.037,DARK,.031)
                for j in range([7,6,4][self.lod]):
                    angle = 2*pi*j/[7,6,4][self.lod]
                    rows = [(.63,.017,.022,.008),(.742,.023,.112,.026),(.852,.023,.12,.018),
                            (.918,.02,.044,.009)] if self.lod < 2 else [(.64,.02,.03,.01),(.808,.02,.12,.024),(.918,.02,.04,.01)]
                    self.blade(rows,[EDGE,GOLD,IRON],angle)
                self.shaft(.908,.95,.047,GOLD,.007)
            elif name == 'breaker':
                self.blade([(1.1,-.074,.14,.052),(1.146,-.145,.211,.078),
                            (1.236,-.238,.211,.078),(1.278,-.076,.158,.053)], [IRON,DARK,EDGE])
                self.blade([(1.096,.145,.225,.063),(1.125,.156,.244,.095),
                            (1.248,.156,.244,.095),(1.278,.145,.225,.063)], [EDGE,IRON,GOLD])
                self.shaft(1.07,1.302,.069,IRON,.057)
                self.shaft(1.297,1.35,.054,GOLD,.015)
                for y in [1.087,1.258]:
                    self.shaft(y,y+.021,.078,GOLD)
                if self.lod < 2:
                    for shift in [-.031,.01,.051]:
                        self.blade([(1.13,shift,shift+.014,.086),(1.239,shift+.035,shift+.049,.086)],[FIRE])
            elif name == 'northstar':
                self.blade([(.86,-.018,.018,.016),(.97,-.057,.057,.02),(1.11,-.031,.031,.013),
                            (1.349,-.002,.002,.001)], [EDGE,BLUE,EDGE])
                for turn in (0, pi):
                    self.blade([(.805,.012,.023,.005),(.926,.018,.094,.016),
                                (1.04,.081,.126,.012),(1.206,.098,.102,.001)], [EDGE,DARK,GOLD],turn)
                self.shaft(.819,.878,.034,GOLD,.029)
        if self.lod == 0:
            for y in [low+.016, .04, .086]:
                self.shaft(y,y+.006,.024,EDGE)
        return self

    def export(self, name):
        blob = bytearray()
        views, attrs = [], []
        def add(data):
            while len(blob)%4:
                blob.append(0)
            views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data)))
            blob.extend(data)
            return len(views)-1
        for i, (source, tag) in enumerate(zip([self.v,self.n,self.uv,self.indices], ['VEC3','VEC3','VEC2','SCALAR'])):
            data = np.array(source, dtype='<u2' if i == 3 else '<f4')
            assert np.isfinite(data).all()
            attr = dict(bufferView=add(data.tobytes()), count=len(source), componentType=5123 if i==3 else 5126, type=tag)
            if i == 0:
                attr.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
            attrs.append(attr)
        mat = dict(doubleSided=True,pbrMetallicRoughness={})
        primitive = dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2),indices=3,material=0)
        doc = dict(asset={'version':'2.0'},scenes=[dict(nodes=[0])],scene=0,nodes=[dict(mesh=0)],
                   meshes=[dict(primitives=[primitive])],materials=[mat],accessors=attrs,bufferViews=views)
        if name == 'tempest' and self.lod == 0:
            doc.update(images=[dict(bufferView=add(img),mimeType='image/jpeg') for img in atlas()],
                       textures=[dict(source=i) for i in range(2)])
            mat['pbrMetallicRoughness'].update(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=1))
        doc['buffers'] = [dict(byteLength=len(blob))]
        header = json.dumps(doc,separators=(',',':')).encode()
        header += b' '*(-len(header)%4)
        blob.extend(b'\0'*(-len(blob)%4))
        path = OUT / (name+['','.lod1','.lod2'][self.lod]+'.glb')
        path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(blob),len(header),b'JSON')+
                         header+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
        print(path.name, len(self.indices)//3, path.stat().st_size)


if __name__ == '__main__':
    for weapon in NAMES:
        for level in range(3):
            Forge(level).build(weapon).export(weapon)
