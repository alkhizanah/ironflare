"""Coarse canvas, absorbed soil, stitched closures and directional folds at pinched ears."""
from plan import ROWS
from pigment import noise,sat,rgb,mix,bell
import pigment as g
import numpy as np
tints=(.96,1.0,.94,.93,1.03,.93,1.01,1.02,.97,.955,1.034,.95,1.02,.97,.97,1.01,1.034,.89,1,
       1.046,.987,.961,1.009,.904,1.04,.991,1.079,.855,1.021,.828,1.004,1.046)
def draw(i):
    rnd=g.rng.uniform
    if i==74:
        # Woven crowns run from hem to hem with an independent, unstretched chart.
        u,v=g.x,g.y
        s=.97+.114*g.grain+.047*noise(31,22)+.034*noise(6,8)
        for side in (u,1-u):
            s-=.26*bell(side/.095)
            for k in range(5):
                a=.1+.21*k+.026*noise(5,8)
                q=v-a+side*rnd(-1.5,1.5)
                s+=bell(side/.23)*(.15*bell((q+.03)/.02)-.26*bell(q/.024))
        return rgb((162,138,108),s)
    end=i>=64
    num=i//2 if not end else (ROWS[(i-64)//2][0]+(ROWS[(i-64)//2][1]-1)*(i%2))
    row=max(j for j,(a,b) in enumerate(ROWS) if a<=num)
    u,v=g.x,g.y
    coal=noise(7,6)
    dust=noise(43,21)
    base=(134,111,85) if row==0 else [(0,0,0),(137,114,89),(142,122,95),(152,130,101),(173,148,113)][row]
    # Bias ply stitches in opposing directions as they cross.
    weave=.087*np.sin(6.283*(96*u+.17*coal))+.071*np.sin(6.283*(43*v+.08*dust))+.041*np.sin(6.283*(33*v-48*u))
    s=1+weave+.107*g.grain+.067*dust+.047*coal+.041*noise(87,14)
    for side in (u,1-u):
        falloff=bell(side/.17)
        s-=.25*bell(side/.067)
        for j in range(6):
            b=rnd(.26,.68)
            slope=rnd(.5,2.7)*(-1 if j%2 else 1)
            q=v-b-side*slope+.095*side*np.sin(14*side+b)
            w=.014+side*.07
            s+=falloff*(-.34*bell(q/w)+.21*bell((q-w)/w))
        # Tension line that leaves the corner and dissolves into the cloth.
        d=v-rnd(.03,.27)-rnd(1.17,2.7)*side+.034*coal
        s+=(.13*bell((d+.034)/.031)-.21*bell(d/.028))*bell(side/.25)
    # Filled lower folds curl under the light. Darken the occluded seam bed.
    s*=1.01-.47*bell((v-.086)/.265)-(.175 if row<4 else 0)*bell((v-.96)/.102)
    s+=.048*bell((v-.705)/.22)
    if row==0:s*=1-.25*sat((.48-v+.069*dust)*4)
    if (end and row in (1,3)) or (not end and (num*7+row*3+i%2)%4<2):
        center=rnd(.37,.633)
        q=v-center-.024*coal-.061*np.sin(u*4.5+.3)-rnd(-.135,.135)*(u-.5)
        # Returned lip, dark hem bed and two rows of worn stitches.
        s+=-.43*bell((q+.027)/.023)+.265*bell((q-.009)/.019)
        for b in (-.002,.036):
            d=bell((q-b)/.009)
            s+=d*(.22-.47*bell(((u*32%1)-.79)/.17))
    tint=tints[num]*((.93 if i%2==0 else 1.103) if end else 1.)
    return rgb(base,s*tint)
g.bake(draw)
