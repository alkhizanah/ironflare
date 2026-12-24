import os,sys,json,struct
argv=sys.argv[1:]; sys.argv=sys.argv[:1]
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import gunview as gv, meshlod as ml, numpy as np, gunnear as gn
LOCK=1
def simp(pos,nrm,uv,idx,target,opt):
    attrs=np.ascontiguousarray(np.hstack([nrm*gn.NORMAL_WEIGHT,uv*gn.UV_WEIGHT]),np.float32)
    lock=np.ascontiguousarray(gn.seams(pos,uv)*gn.PROTECT_BIT,np.uint8)
    return gn.simplify(pos,attrs,np.ones(attrs.shape[1],np.float32),idx,target,lock,opt)
def make(name,budget,out):
    doc,blob,P,I=gv.load(gv.G+name+'.glb'); h=gv.hits(P,I); T=I.reshape(-1,3)
    prims=[p for m in doc['meshes'] for p in m['primitives']]
    seen=h>THR; nseen=int(seen.sum()); rest=max(0,budget-nseen); hid=(~seen).sum()
    chunk=bytearray();views=[];accs=[];tot=0;b=0;t0=0;stat=[]
    def add(a,kind,comp,target,bounds=False):
        while len(chunk)%4: chunk.append(0)
        d=a.tobytes(); views.append({'buffer':0,'byteOffset':len(chunk),'byteLength':len(d),'target':target}); chunk.extend(d)
        e={'bufferView':len(views)-1,'componentType':comp,'count':len(a),'type':kind}
        if bounds: e['min']=a.min(0).tolist(); e['max']=a.max(0).tolist()
        accs.append(e); return len(accs)-1
    for p in prims:
        A=p['attributes']; g=lambda k,n:np.ascontiguousarray(ml.accessor(doc,blob,A[k])[:,:n],np.float32)
        pos,nrm,uv=g('POSITION',3),g('NORMAL',3),g('TEXCOORD_0',2)
        nt=doc['accessors'][p['indices']]['count']//3
        tri=(T[t0:t0+nt]-b).astype(np.uint32); s=seen[t0:t0+nt]; t0+=nt; b+=len(pos)
        _,place=np.unique(np.round(pos*1e5).astype(np.int64),axis=0,return_inverse=True); place=place.reshape(-1)
        hot=np.zeros(place.max()+1,bool); hot[place[tri[s].reshape(-1)]]=True
        lock=np.ascontiguousarray(np.where(hot[place],1,gn.seams(pos,uv)*gn.PROTECT_BIT),np.uint8)
        attrs=np.ascontiguousarray(np.hstack([nrm*gn.NORMAL_WEIGHT,uv*gn.UV_WEIGHT]),np.float32); idx=np.ascontiguousarray(tri.reshape(-1))
        aim=int(s.sum())+int((~s).sum()*rest/max(hid,1))
        o=gn.simplify(pos,attrs,np.ones(5,np.float32),idx,aim*3,lock,ml.ERROR_ABSOLUTE|ml.PERMISSIVE)
        if len(o)==0: o=idx
        a=tri[s]; c=o[len(a)*3:]; a=a.reshape(-1)
        used,loc=np.unique(o,return_inverse=True); loc=loc.reshape(-1)
        p['attributes']={'POSITION':add(pos[used],'VEC3',5126,34962,True),'NORMAL':add(nrm[used],'VEC3',5126,34962),'TEXCOORD_0':add(uv[used],'VEC2',5126,34962)}
        p['indices']=add(loc.astype(np.uint16),'SCALAR',5123,34963); tot+=len(loc)//3; stat.append((len(a)//3,len(c)//3))
    for m in doc.get('materials',[]):
        for k in ('normalTexture','occlusionTexture','emissiveTexture','extensions'): m.pop(k,None)
        q=m.get('pbrMetallicRoughness',{}); q.pop('baseColorTexture',None); q.pop('metallicRoughnessTexture',None)
    for k in ('images','textures','samplers','animations','skins','extensionsUsed','extensionsRequired'): doc.pop(k,None)
    while len(chunk)%4: chunk.append(0)
    doc['accessors']=accs;doc['bufferViews']=views;doc['buffers']=[{'byteLength':len(chunk)}]
    t=json.dumps(doc,separators=(',',':')).encode(); t+=b' '*(-len(t)%4)
    with open(out,'wb') as f: f.write(struct.pack('<III',0x46546C67,2,28+len(t)+len(chunk))+struct.pack('<II',len(t),0x4E4F534A)+t+struct.pack('<II',len(chunk),0x004E4942)+bytes(chunk))
    print(name,'total',tot,'seen kept',sum(x for x,_ in stat),'of',nseen,'hidden',sum(y for _,y in stat),'bytes',28+len(t)+len(chunk)); print('thr',THR); return tot
os.makedirs('vm',exist_ok=True)
for n in argv:
    THR=0
    want=os.environ.get('VIEW_TARGET'); suffix=os.environ.get('VIEW_SUFFIX','vm12')
    if want: cap=int(want)
    else:
        have=json.loads(open(gv.G+n+'.vm12.glb','rb').read()[20:20+struct.unpack('<I',open(gv.G+n+'.vm12.glb','rb').read(16)[12:16])[0]])
        cap=sum(have['accessors'][p['indices']]['count']//3 for m in have['meshes'] for p in m['primitives'])
    for k in range(40):
        t=make(n,cap,f'vm/{n}.{suffix}.glb')
        if t<=cap: break
        THR=int(THR*1.3)+2
