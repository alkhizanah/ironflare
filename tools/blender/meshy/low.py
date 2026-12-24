import ctypes as C,json,struct,sys,os,numpy as np
src,out,t=sys.argv[1],sys.argv[2],int(sys.argv[3])
L=C.CDLL(os.path.expanduser("~/.cache/battle/libmeshopt.so"))
b=open(src,"rb").read(); n=struct.unpack("<I",b[12:16])[0]; j=json.loads(b[20:20+n]); base=28+n
p=j["meshes"][0]["primitives"][0]
def acc(i,t,w):
    a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]]; return np.frombuffer(b,t,a["count"]*w,base+v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,w)
P=acc(p["attributes"]["POSITION"],"<f4",3); I=acc(p["indices"],"<u4",1).ravel()
Q,inv=np.unique(np.round(P,5),axis=0,return_inverse=True); I=inv.ravel()[I].reshape(-1,3); I=I[(I[:,0]!=I[:,1])&(I[:,1]!=I[:,2])&(I[:,0]!=I[:,2])]
I=np.ascontiguousarray(I.ravel(),np.uint32); Q=np.ascontiguousarray(Q,np.float32)
f=L.meshopt_simplify; f.restype=C.c_size_t; f.argtypes=[C.c_void_p,C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_size_t,C.c_size_t,C.c_float,C.c_uint,C.c_void_p]
d=np.empty_like(I); e=C.c_float(); c=f(d.ctypes.data,I.ctypes.data,len(I),Q.ctypes.data,len(Q),12,t*3,1.0,0,C.byref(e))
u,k=np.unique(d[:c],return_inverse=True); k=k.reshape(-1,3)+1; V=Q[u]
print("tris",c//3,"verts",len(u),"error %.4f"%e.value)
with open(out,"w") as o:
    for x,y,z in V: o.write(f"v {x:.6f} {-z:.6f} {y:.6f}\n")
    for q in k: o.write("f %d %d %d\n"%tuple(q))
