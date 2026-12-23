import sys; sys.path.insert(0,'tools/blender/suburb')
from clean_walls import *
from PIL import Image
def ortho(path,axis,sign,px=.002):
    m=Model(Path(path));P=m.pos.astype(float);u=P[:,2-axis];v=P[:,1];d=P[:,axis]*sign
    T=m.tri;u0,v0=u.min(),v.min();W=int((u.max()-u0)/px)+2;H=int((v.max()-v0)/px)+2
    Z=np.full((H,W),-1e9);I=np.full((H,W),-1);B=np.zeros((H,W,2))
    for i,t in enumerate(T):
        a,b,c=[np.array([(u[k]-u0)/px,(v[k]-v0)/px]) for k in t]
        ar=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        n=np.cross(P[t[1]]-P[t[0]],P[t[2]]-P[t[0]])
        if n[axis]*sign<=0 or abs(ar)<1e-9:continue
        lo=np.ceil(np.minimum(np.minimum(a,b),c)-.5).astype(int);hi=np.floor(np.maximum(np.maximum(a,b),c)-.5).astype(int)
        if (hi<lo).any():continue
        x,y=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1));X=x+.5;Y=y+.5
        w1=((b[0]-X)*(c[1]-Y)-(b[1]-Y)*(c[0]-X))/ar;w2=((c[0]-X)*(a[1]-Y)-(c[1]-Y)*(a[0]-X))/ar;w3=1-w1-w2
        z=w1*d[t[0]]+w2*d[t[1]]+w3*d[t[2]];ok=(w1>=0)&(w2>=0)&(w3>=0)&(z>Z[y,x])
        Z[y[ok],x[ok]]=z[ok];I[y[ok],x[ok]]=i;B[y[ok],x[ok]]=np.stack([w1,w2],-1)[ok]
    return m,Z,I,B,u0,v0
if __name__=='__main__':
    m,Z,I,B,u0,v0=ortho(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
    ax,sg=int(sys.argv[2]),int(sys.argv[3]);t=m.tri[I];w=np.dstack([B,1-B.sum(2)])
    N=(m.normal[t].astype(float)*w[...,None]).sum(2);C=(m.rgb()[t]*w[...,None]).sum(2)
    facing=N[:,:,ax]*sg
    img=np.where((I<0)[...,None],[255,0,255],np.where((facing<.7)[...,None],[255,80,0]+0*C,C)).clip(0,255).astype(np.uint8)
    Image.fromarray(img[::-1]).save(sys.argv[4]); np.savez_compressed(sys.argv[4]+'.npz',I=I,Z=Z,u0=u0,v0=v0)
    print(img.shape,'empty inside',(I<0).sum(),'turned normals',((facing<.7)&(I>=0)).sum())
