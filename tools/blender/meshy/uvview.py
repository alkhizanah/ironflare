import json,struct,sys,io,numpy as np
from PIL import Image,ImageDraw
b=open(sys.argv[1],"rb").read(); n=struct.unpack("<I",b[12:16])[0]; j=json.loads(b[20:20+n]); base=28+n
p=j["meshes"][0]["primitives"][0]
def acc(i,t,w):
    a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]]; return np.frombuffer(b,t,a["count"]*w,base+v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,w)
U=acc(p["attributes"]["TEXCOORD_0"],"<f4",2); I=acc(p["indices"],{5123:"<u2",5125:"<u4"}[j["accessors"][p["indices"]]["componentType"]],1).reshape(-1,3)
v=j["bufferViews"][j["images"][0]["bufferView"]]; im=Image.open(io.BytesIO(b[base+v.get("byteOffset",0):base+v.get("byteOffset",0)+v["byteLength"]])).convert("RGB").resize((1000,1000))
d=ImageDraw.Draw(im)
for t in U[I]*1000: d.polygon([tuple(q) for q in t],outline=(255,0,200))
im.save(sys.argv[2]); e1=U[I[:,1]]-U[I[:,0]]; e2=U[I[:,2]]-U[I[:,0]]; A=(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2
print("verts",len(U),"tris",len(I),"used %.2f"%abs(A).sum(),"flipped",int((np.sign(A)!=np.sign(np.median(A))).sum()))
