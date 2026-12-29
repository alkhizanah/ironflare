"""Compare geometry in the captured original and each new GLB companion scene."""
from pathlib import Path
import bpy
import numpy as np
root=Path.home()/'ssd/ironflare/rebuild323'

def load(key):
    bpy.ops.wm.open_mainfile(filepath=str(root/(key+'.blend')),load_ui=False,use_scripts=False)
    ob,=bpy.context.scene.objects
    assert ob.matrix_world.is_identity
    return ob

def sample(key):
    ob=load(key)
    def intersect(o,d):
        hit,p,_,_=ob.ray_cast(o,d)
        return p if hit else None
    def z(x,y,h):
        v=intersect((x,y,h),(0,0,-1))
        return v.z if v else -100
    occupied=[]
    for h in (3.6,7.2):
        for i in range(5):
            for j in range(3):
                # Avoid the two stair lines and stock members on the front deck.
                for dx,dy in ((.53,-.36),(-.75,-.81),(-1.19,-1.34)):
                    occupied.append(z(i*4+dx,-j*4+dy,h+.18)>h-.104)
    steps=[]
    for k in range(12):
        h=.30*(k+1)
        for x,top in ((-1.65+.3*k,h),(17.65-.3*k,h+3.6)):
            for y in (.34,1.56):
                steps.append(z(x,y,top+.12))
    braces=[]
    # Sample both arms of all five diagonal braces, including slope.
    for i,j,level in [(1,0,0),(3,2,0),(0,0,1),(2,2,1),(4,0,1)]:
        y=2 if j==0 else -10
        for t in (.14,.37,.65,.87):
            x=4*i+1.85-3.7*t
            h=3.6*level+.1+3.12*t
            p=intersect((x,y-.21,h),(0,1,0))
            assert p is not None and abs(p.y-y)<.08,(key,x,y,h)
            braces.append(p.y)
    return np.array(occupied),np.array(steps),np.array(braces)

baseline=sample('before/057')
for suffix in ('','-medium','-high'):
    current=sample('dfkit/057'+suffix)
    assert np.array_equal(current[0],baseline[0])
    assert np.max(abs(current[1]-baseline[1]))<.002
    assert np.max(abs(current[2]-baseline[2]))<.018
    print('Matched 90 floor probes, both ends of 24 treads, 20 points across five braces.',suffix)
