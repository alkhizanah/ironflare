import os,sys,ctypes,json,struct,subprocess
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.abspath(HERE+'/../../..')
sys.path.insert(0,HERE+'/..')
argv=sys.argv[1:]; sys.argv=sys.argv[:1]
import meshlod as ml, numpy as np, gunnear as gn
LIB=os.path.expanduser('~/.cache/battle/libseen.so')
if not os.path.exists(LIB):
    os.makedirs(os.path.dirname(LIB),exist_ok=True); subprocess.run(['zig','cc','-shared','-fPIC','-O2','-o',LIB,HERE+'/seen.c','-lm'],check=True)
L=ctypes.CDLL(LIB)
G=ROOT+'/src/client/assets/guns/'
def load(f):
    doc,blob=ml.read_glb(f); P=[];I=[];b=0
    for m in doc['meshes']:
        for p in m['primitives']:
            pos=ml.accessor(doc,blob,p['attributes']['POSITION'])[:,:3].astype(np.float32); idx=ml.accessor(doc,blob,p['indices']).reshape(-1)
            P.append(pos); I.append(idx.astype(np.uint32)+b); b+=len(pos)
    return doc,blob,np.concatenate(P),np.concatenate(I)
def hits(P,I):
    lo,hi=P.min(0),P.max(0); eyes=[]
    top=hi[1]
    for x in (-.62,-.45,-.3):
        for y in (.10,.2,.32):
            for z in (-.26,-.14,-.04): eyes.append((x,top+y-.05,z))
    for z in (-.55,.0): eyes.append((-.2,top+.35,z))
    eyes+=[(-.3,.05,-.6),(-.5,-.15,-.45),(-.75,top+.02,0)]
    E=np.array(eyes,np.float32); out=np.zeros(len(I)//3,np.uint32)
    aim=(ctypes.c_float*3)(.12,.02,0)
    class V(ctypes.Structure): _fields_=[('x',ctypes.c_float),('y',ctypes.c_float),('z',ctypes.c_float)]
    L.seen.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint,V,ctypes.c_float,ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p]
    P=np.ascontiguousarray(P); I=np.ascontiguousarray(I)
    L.seen(P.ctypes.data,I.ctypes.data,len(I)//3,E.ctypes.data,len(E),V(.12,.02,0),1.0,1400,out.ctypes.data,None)
    return out
if __name__=='__main__':
    for n in argv:
        for s in ('','.vm12'):
            d,b,P,I=load(G+n+s+'.glb'); h=hits(P,I); print(n+s,len(h),'seen',(h>0).sum(),'seen>40px',(h>40).sum(), 'seen>200',(h>200).sum())
