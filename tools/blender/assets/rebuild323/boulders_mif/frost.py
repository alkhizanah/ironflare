"""Bake XYZ and freeze/thaw distances using the High sculpt as the common surface."""
import numpy as np
from terrain import compose

charts=[[] for _ in range(13)]
compose(2,lambda points,i,uv: charts[i].append((points,uv)))

def raster(i,w,h):
    xyz=np.zeros((h,w,3),dtype='f')
    for positions,uv in charts[i]:
        points=np.array(positions,dtype='f')
        tri=np.array(uv,dtype='f')
        tri[:,0]*=w-1
        tri[:,1]=(1-tri[:,1])*(h-1)
        for k in range(1,len(points)-1):
            x0,y0=tri[0]
            dx,dy=tri[k]-tri[0]
            ex,ey=tri[k+1]-tri[0]
            determinant=dx*ey-dy*ex
            if abs(determinant)<.0001:
                continue
            x,y=np.floor(tri.min(0)).astype(int)
            X,Y=np.ceil(tri.max(0)).astype(int)+1
            xx=np.arange(x,X,dtype='f')[None,:]-x0
            yy=np.arange(y,Y,dtype='f')[:,None]-y0
            a=(xx*ey-yy*ex)/determinant
            b=(yy*dx-xx*dy)/determinant
            covered=(a>=-.0001)&(b>=-.0001)&(a+b<=1.0001)
            xyz[y:Y,x:X][covered]=points[0]+a[covered,None]*(points[k]-points[0])+b[covered,None]*(points[k+1]-points[0])
    return xyz

height=raster(10,896,768)[:,:,2]

def measure(i,w,h):
    x,y,z=raster(i,w,h).transpose(2,0,1)
    sx=np.clip(np.rint((.5+x*.403)*895),0,895).astype('i')
    sy=np.clip(np.rint((.5-y*.563)*767),0,767).astype('i')
    snow=height[sy,sx]
    return x,y,z,snow
