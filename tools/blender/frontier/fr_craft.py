"""Frontier final sculpt. Run after fr_facades and silver_sage with two
asset roots (unmodified exports, live assets). Keep the low topology, AO
indices and material slots identical, including the decimated meshes.
"""
from pathlib import Path
import argparse
import json
import struct
import numpy as np
from fr_atlas import RECT, SIZE
from fr_patina import read
from PIL import Image
from fr_facades import atlas

def canyon(source,target):
    def erode(tile):
        h,w=tile.shape[:2]
        # Dense caprock occupies the upper third. The lower faces use the
        # existing cliff scan, with the long joints orientated down slope.
        wall=Image.open(source/'terrain/frontier_cliff_a.jpg').convert('RGB')
        channels=np.asarray(wall.resize((w,h),Image.Resampling.LANCZOS),float)
        channels=(channels-channels.mean((0,1)))*.76+tile.mean((0,1))+[10,6,4]
        y,x=np.indices((h,w))
        lip=clamp((y/h-.29+.022*np.cos(x*.033)+.016*np.sin(x*.071))/.13)
        cap=np.asarray(Image.fromarray(tile.astype('uint8')).crop((0,32,w,260)).resize((w,h)),float)
        cap=(cap-tile.mean((0,1)))*.78+tile.mean((0,1))
        return cap*(1-lip[...,None])+channels*lip[...,None]
    def ashlar(tile):
        # Mortar catches bounced light, avoiding dark outlines on every block.
        gray=tile.mean(2)
        return tile+np.maximum(0,141-gray)[...,None]*.46
    atlas(source,target,{'strata':erode,'ashlar':ashlar})

def clamp(v):
    return np.clip(v, 0, 1)

def bell(v):
    return np.exp(-v*v)

def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1)[:, None], 1e-14)

def normals(pos, tri):
    a,b,c=pos[tri].transpose(1,0,2)
    face=np.cross(b-a,c-a)
    vert=np.zeros_like(pos)
    for k in range(3):
        np.add.at(vert,tri[:,k],face)
    return unit(vert),face

def sculpt(path, dest):
    data,attr,t=read(path)
    n=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:n+20])
    name=path.stem.split('.')[0]
    scale=np.array(doc['nodes'][0].get('scale',[1.]*3))
    pos=attr['POSITION']
    before=pos.astype(float)*scale
    p=before.copy()
    x,y,z=before.T
    X,Y,Z=p.T
    uvfloat=attr['TEXCOORD_0'].dtype.kind=='f'
    uv=attr['TEXCOORD_0'].astype(float)*(SIZE if uvfloat else SIZE/65535)
    cell=np.full(len(p),'',dtype='U12')
    for k,(u,v,w,h) in RECT.items():
        cell[((uv>=(u,v))&(uv<(u+w,v+h))).all(1)]=k
    color=attr['COLOR_0'][:,:3].astype(float)
    radius=np.hypot(x,z)
    h=clamp(y/max(y))
    a=np.arctan2(z,x)
    def radial(s):
        X[:]*=s
        Z[:]*=s
    def shade(mask, gain, lift=0):
        color[mask]=color[mask]*gain+lift
    def courses(mask,chart,dx,dy):
        l,v,w,s=RECT[chart]
        U,V=uv.T
        U[mask]=l+w/2+(U[mask]-l-w/2)*dx
        V[mask]=v+s/2+(V[mask]-v-s/2)*dy
    if name=='barrel':
        hoop=(cell=='strap')|((abs(y-.104)<.026)|(abs(y-.64)<.026))
        Y[hoop]=.64+.63*(y[hoop]-.64)
        Y[hoop&(y<.4)]=.104+.63*(y[hoop&(y<.4)]-.104)
        Y[abs(y-.765)<.002]=.743
        radial(1+.035*np.sin(np.pi*h)**2)
        shade(hoop,.85,[34,34,31])
        shade((y>.79),1.08)
    elif name=='bench':
        vise=(x>.4)&(x<.86)&(y>1.07)
        shade(vise,[.59,.82,.96],[12,13,12])
        Y[vise]=1.46+(y[vise]-1.46)*.7
        X[(y<.51)&(abs(x)<.93)]*=1.067
        Z[y>1.31]*=1.17
    elif name in ('box','crate'):
        sacks=cell=='canvas'
        first=x>.45 if name=='box' else z>-.07
        for side,(cx,cz,s) in enumerate([(.70,.32,.9),(.20,.38,.74)] if name=='box' else [(.56,.18,.88),(.55,-.26,.66)]):
            q=sacks&(first if side==0 else ~first)
            b=y[q]/s
            angle=np.arctan2(z[q]-cz,x[q]-cx)
            wr=np.sin(5*angle+side)
            r=np.interp(b,[0,.12,.34,.50,.56,.66],[1.12,1.05,1.03,1.13,.7,1.01])+.101*wr
            X[q]=cx+(x[q]-cx)*r+.045*b
            Z[q]=cz+(z[q]-cz)*r
            Y[q]=s*(.88*b+.043*wr*bell((b-.46)/.12))
            shade(q&(y>.51*s)&(y<.59*s),.72)
        if name=='box':
            X[~sacks]+=np.sign(x[~sacks])*.012*np.sin(29*y[~sacks])*clamp(abs(x[~sacks])*3)
        else:
            rail=(abs(z)>.41)&(x<.325)&~sacks
            Z[rail]-=.016*np.sign(z[rail])*clamp((abs(z[rail])-.41)/.07)
            shade(rail,1.06)
    elif name=='chest':
        lock=(abs(x)<.105)&(abs(z)>.19)
        Z[lock]-=.017*np.sign(z[lock])
        shade(lock,.58,[17,16,13])
        X+=.012*clamp((y-.34)*11)-.021*clamp((y-.82)*12)
        Y-=.38*np.maximum(y-1.24,0)
    elif name in ('saguaro','cactus'):
        large=name=='saguaro'
        col=cell=='ribs'
        # Vary the bend at each elbow while retaining the root of each arm.
        side=clamp((radius-(.23 if large else .178))/.11)
        X+=side*(.048 if large else .019)*np.sin(2.2*y)+.028*h*h
        Z+=side*(.074 if large else .035)*np.sin(1.8*y+np.tanh(6*x))
        radial(1+.055*side*bell((y-(1.8 if large else 1.25))/.42))
        tip=clamp((h-.95)/.05)
        radial(1-.12*tip)
        Y-=tip*radius*.18
        shade((~col)&(h>.94),.32,[62,83,35])
        shade(col&(h>.94),.86,[23,27,14])
        if not large:
            # Roll the existing blossom rings back into a domed growing tip.
            bud=(y>3.18)&(~col)
            X[bud]=-.04+(x[bud]+.05)*.75
            Z[bud]=z[bud]*.75
            Y[bud]=3.18+.48*(y[bud]-3.18)
            shade(bud,.67,[30,26,5])
        if large:
            Y[(~col)&(y<.5)]-=.35
            shade((~col)&(y<.5),[.68,.59,.53])
    elif name=='deadtree':
        X+=.074*np.sin(3.3*y+.57*x)*h
        Z+=.135*np.sin(x*1.9+y*.93)*h
        radial(1+.13*bell((radius-.28)/.45)*bell((h-.415)/.24))
        shade(h>.91,1.06,[9,7,4])
    elif name=='drift':
        # Footprint is set below the sand by the placement. Let a low
        # windward crest emerge, leaving the skirt embedded.
        Y+=.411*h**.69*(.91+.23*np.sin(x*1.28+z))+np.minimum(y,0)*.5
        X+=.26*h+.17*np.sin(2.4*z)*(1-h)
        Z+=.18*np.sin(x*1.5)*(1-h)
        color[:]=color*.48+[125,140,151]
    elif name=='fence':
        for i,split in enumerate((-.35,.07,.49)):
            q=(abs(y-(.4+.41*i))<.18)&(z>.011)&(abs(x-split)<.05)
            X[q]+=(-.036,.028,-.008)[i]-split
            Y[q]+=.014*(i-1)
        end=(x< -1.16)&(z>.02)&(y>1.)
        X[end]+=.027+.035*np.sin(32*y[end])
        shade(end,1.12)
    elif name=='gravel':
        # Move complete chips together by their centres, never collapse
        # a single chip onto the ground plane.
        keys,g=np.unique(np.round(before,5),axis=0,return_inverse=True)
        g=g.ravel()
        ids=np.arange(len(keys))
        for _ in range(10):
            np.minimum.at(ids,g[t].ravel(),np.repeat(ids[g[t]].min(1),3))
            ids=ids[ids]
        for k in np.unique(ids):
            q=ids[g]==k
            if not q.any(): continue
            c=before[q].mean(0)
            if y[q].max()<.13:
                X[q]+=(.37*np.sign(c[0])-c[0])*.53
                Z[q]+=(.35*np.sign(c[2])-c[2])*.6
                Y[q]*=.63
            else: Y[q]-=.022
    elif name=='headframe':
        wheel=(abs(x)<.3)&(y>8.87)&(abs(z)<.86)&(cell=='iron')
        X[wheel]*=1.13
        shade(wheel,1.26,[12,13,11])
        shade((y<.35)&(radius>1),.85,[37,30,23])
    elif name.startswith('house_'):
        number=int(name[6:])
        stone=np.isin(cell,['masonry','ashlar','block'])
        shutters=cell=='shutter'
        if number==0:
            shade(stone,.76,[47,43,36])
            courses(cell=='block','block',.81,1.)
            Z[shutters&(z>3.7)]+=.038
        if number==1:
            awning=(z>3.8)&(y>2.65)&(y<3.64)&(cell=='canvas')
            Y[awning]-=.115*np.cos(x[awning]*np.pi/2.82)**2*clamp((z[awning]-3.85)*1.4)
            shade(awning,.88,[22,20,17])
        if number==10:
            sh=cell=='shake'
            courses(sh,'shake',.83,.95)
            Z[(z>3.8)&(abs(x)<1.6)&(y<3.3)&(cell=='red')]-=.036
        if number==11:
            shade((z>1.9)&(y<.52),1.12,[12,9,7])
            jamb=(abs(x+.85)<.66)&(z>1.82)&(z<2.19)&(y<2.48)
            shade(jamb,[1.12,.93,.89])
            Z[jamb&(cell=='red')]-=.033
        if number==3:
            f=(z>4.98)&(y>3.19)&(y<4.5)
            Z[f]+=.023
            shade(f,1.1,[10,10,8])
            Z[shutters&(z>3.7)]+=.031
        if number==4:
            Y-=.058*clamp((y-5.08)/.45)
            Z[(cell=='pane')&(z>3.2)]-=.041
            courses(stone&(cell=='ashlar')&(y<1.5),'ashlar',.84,.95)
        if number==6:
            lower=(cell=='shake')&(y<3.9)
            courses(lower,'shake',.83,.88)
            shade(lower,1.09,[7,6,5])
            Y[lower]+=.019
        if number==7:
            Z[shutters&(z>2.86)]+=.037
            shade(shutters,1.04)
        if number==8:
            stack=(y>4.15)&(abs(x-1.9)<.57)&(abs(z+.1)<.61)&stone
            X[stack]=1.9+(x[stack]-1.9)*.91
            Z[stack]=-.1+(z[stack]+.1)*.91
            shade(stack,.8,[16,15,14])
    elif name=='lantern':
        glass=cell=='lantern'
        radial(1-.085*glass-.17*(y<.39))
        Y-=.036*clamp((y-2.84)/.08)
        shade(y>2.84,.68,[15,15,14])
    elif name.startswith('mesa_') or name=='pillar':
        i=3 if name=='pillar' else int(name[-1])
        cut=bell((h-.73)/.067)
        groove=bell((np.sin(a-.27-.11*h))/.142)
        if i==0:
            X+=.92*clamp((h-.6)/.35)
            radial(1-.17*groove*(.6+.4*h)+.081*clamp((h-.82)/.07))
        if i==1:
            radial(1-.116*bell(np.sin(a*3+.16*h)/.24)*(1-.73*h)-.049*cut)
            Y+=.44*np.sin(x*.45)*h
        if i==2:
            sh=clamp((x-1)/7)*clamp((h-.51)/.3)
            Y-=2.5*sh
            X-=.65*sh
            radial(1-.092*cut*(.75+.25*np.sin(2*a)))
        if i==3:
            X+=.087*clamp((h-.53)/.19)
            radial(1+.13*bell((radius-.53)/.14)-.12*groove)
        side=cell=='strata'
        # A single vertical projection keeps the contact between ledges
        # and gullies at the same height on every side of the butte.
        if i!=3:
            uv[side,1]=789+343*clamp(1-(y[side]+3)/(max(y)+3)) + 2.6*np.sin(a[side]*3)
        shade((h<.58)&side,.83,[33,27,22])
    elif name=='orebin':
        q=(cell=='ore')&(y>3.91)
        Y[q]=4.04+(y[q]-4.04)*.67+.084*np.sin(4*x[q]+2*z[q])
        X[q]+=.078*clamp((y[q]-4.07)/.4)
        Z-=.034*clamp((z-1.15)/.45)*clamp((2.6-y)/.45)
    elif name=='pear':
        Z+=x*y*.146+.08*np.sin(5*x)*y
        X-=.045*x*h
        Y-=.066*h+.046*bell((x-.26)/.21)*h
        X-=.055*np.tanh(5*x)*clamp((y-.5)*4)
        shade((cell=='neutral')&(x>0),[.91,1.07,.8])
    elif name=='pole':
        stay=(x>.42)&(y<.35)
        X[stay]+=.14
        Z[stay]-=.088
        radial(1+.115*(1-h)*(~stay))
    elif name.startswith('rock_'):
        i=int(name[-1])
        if i==0:
            Y-=.55*np.maximum(y-1.16-.22*x,0)
            Y[(x>.61)&(h<.3)]-=.044
        if i==1:
            X-=.164*bell((h-.5)/.3)*clamp(x*4)
            Z+=.087*h
        if i==2:
            X+=.145*np.tanh(x*7)*h*h
            Y-=.19*h*clamp(-2*x)
            Z-=.132*h*clamp(-2*x)
        if i==3:
            radial(1+.105*bell(h/.155)-.093*bell((h-.36)/.16)*clamp(-x*3))
            Y-=.43*h**3*clamp(x+.5)
        if i==4:
            Z-=.117*bell((x+.07-.12*h)/.125)*clamp(z*6)*(.41+.59*h)
            Y-=.079*clamp(x*3)*h
    elif name=='sage':
        # Keep separate woody forks at the centre, splay the longer shoots.
        X+=.036*h*np.sin(z*11+1.3)
        Z+=.045*h*np.sin(9*x)
        shade(h<.32,[.99,.91,.85])
    elif name=='spoil':
        Y-=.36*np.maximum(y-.85,0)
        X+=.073*h*np.sin(4*z)
        shade(h<.23,.82,[40,32,26])
    elif name=='tumbleweed':
        # Transform each twig fan about its foot, retaining a clear centre.
        radial(.92+.127*np.sin(4*a+.65)+.071*np.cos(a*3+y))
        Y-=.34*np.minimum(.17,np.maximum(y,0))
        shade(x*z<0,[.78,.77,.72])
    elif name=='walk':
        board=y>.225
        Z[board]+=.016*np.sin(8*x[board])*clamp(z[board]*2)
        shade(board&(z>.41),1.09,[11,9,7])
        Z[~board]*=.89
    elif name=='watertower':
        band=np.isin(cell,['iron','strap'])&(y>6.63)&(y<9.32)&(radius>1.12)
        radial(1-.018*band)
        shade(band,.9,[36,34,33])
        shade((cell=='deck')&(y>6.23),1.09)
    elif name=='windmill':
        vane=(z>.76)&(z<.93)&(y>5.5)&(np.hypot(x,y-6.78)>.30)&(np.abs(z-.84)>.007)&np.isin(cell,['cream','red','deck'])
        Z[vane]+=(z[vane]-.84)*.93
        Z[(z>.87)&(np.hypot(x,y-6.78)<.24)]+=.055
    else: raise ValueError(name)
    # Keep interpolated normals on turned work and hard corners on cut wood.
    quant=pos.dtype.kind=='i'
    if quant:
        scale[:]=max(scale.max(),abs(p).max()/32766)
        doc['nodes'][0]['scale']=scale.tolist()
    pos[:]=np.round(p/scale) if quant else p/scale
    p=pos.astype(float)*scale
    old,fo=normals(before,t)
    new,fn=normals(p,t)
    orig=attr['NORMAL'].astype(float)
    factor=127 if attr['NORMAL'].dtype.kind=='i' else 1
    norm=unit(orig/factor+(new-old)*np.sign((old*orig).sum(1))[:,None])
    if name=='barrel':
        q=(abs(norm[:,1])<.55)&(cell!='strap')
        smooth=unit(np.column_stack([X,np.zeros(len(Y)),Z]))
        norm[q]=unit(.28*norm[q]+.72*smooth[q])
    attr['NORMAL'][:]=np.round(norm*factor) if factor>1 else norm
    attr['COLOR_0'][:,:3]=np.round(np.clip(color,0,255))
    attr['TEXCOORD_0'][:]=uv/SIZE if uvfloat else np.round(uv*(65535/SIZE))
    acc=doc['accessors'][doc['meshes'][0]['primitives'][0]['attributes']['POSITION']]
    acc.update(min=pos.min(0).tolist(),max=pos.max(0).tolist())
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    out=bytearray(data[:12])+struct.pack('<I',len(header))+data[16:20]+header+data[20+n:]
    struct.pack_into('<I',out,8,len(out))
    staging=dest.with_suffix('.glb.new')
    staging.write_bytes(out)
    staging.replace(dest)
    bad=((fo*fn).sum(1)<=0)&(np.linalg.norm(fo,axis=1)>1e-10)
    print(path.name,len(t),np.count_nonzero(bad),round(abs(before-p).max(),4))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert args.source.resolve()!=args.output.resolve()
    canyon(args.source/'textures',args.output/'textures')
    for file in sorted((args.source/'props/frontier').glob('*.glb')):
        sculpt(file,args.output/'props/frontier'/file.name)
