"""Bake #213's original colour charts, without any reference pixels."""
from pathlib import Path
import numpy as np
from PIL import Image
from layout import ATLAS, charts
from paint import plate, blend, clip

ROOT = Path('/home/siduck/ssd/tmp/coast_studio')


def bake():
    height, rects = charts(213)
    atlas = Image.new('RGB', (ATLAS, height), (209,196,174))
    for tag,(x,y,w,h) in rects.items():
        if tag in ('sea','terracotta','plant','flower','vault','leaf'):
            continue
        v,u = np.mgrid[0:h,0:w].astype('f')
        u,v = (u-3.5)/(w-8),(v-3.5)/(h-8)
        a = plate(213,tag,w,h)
        if tag == 'oak':
            # Pierced ceramic breather tile. Recessed four-by-four perforations.
            x0, y0 = u*4, v*4
            d = np.hypot(x0%1-.5,y0%1-.5)
            a = plate(213,'wash',w,h) - 17
            a += (30*np.exp(-abs(d-.36)*30)*(v*4%1-.5))[...,None]
            a = blend(a,[57,48,42],clip((.32-d)*32))
        if tag == 'amber':
            # Tapered glass panes inside blackened iron muntins.
            a = blend(a,[252,225,163],clip(v*2.5))
            a = blend(a,[49,41,37],clip((.1-np.minimum(u,1-u))*40))
            a = blend(a,[52,45,40],clip((.065-abs(v-.72))*45))
        if tag == 'fluted':
            for side in (.068,.932):
                for z in (.049,.50,.951):
                    d = np.hypot((u-side)*.41,v-z)
                    a = blend(a,[47,40,34],clip((.012-d)*600))
                    a = blend(a,[194,149,88],clip((.007-d)*600))
        if tag == 'door':
            a *= [.79,.81,.83]
        if tag in ('paint','light','dark','fluted'):
            a *= [.94,.94,.925]
        if tag == 'limestone':
            a += (4.*np.sin(v*41+np.sin(u*9)))[...,None]
        if tag in range(4):
            # Sparse hairline shrinkage cracks meander across one patch of render.
            rng = np.random.default_rng(213+tag)
            for _ in range(2):
                yy = rng.uniform(.53,.94)
                xx = rng.uniform(.1,.9)
                direction = rng.uniform(-.6,.6)
                line = np.interp(u,np.linspace(0,1,180),rng.normal(0,.002,180))
                line += np.interp(u,np.linspace(0,1,40),rng.normal(0,.004,40))
                line += (u-xx)*direction+yy
                a -= (36*np.exp(-abs(v-line)*540)*clip(1-abs(u-xx)*9))[...,None]
        atlas.paste(Image.fromarray(np.clip(a,0,255).astype('uint8')),(x,y))
    ROOT.mkdir(parents=True,exist_ok=True)
    atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(
        ROOT/'limewash213.jpg',quality=96,subsampling=0,optimize=True)

if __name__=='__main__':
    bake()

