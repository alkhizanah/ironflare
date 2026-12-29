"""Parametric enamel, galvanized castings and stencils in one shared chart."""
from PIL import Image, ImageDraw, ImageFont
import numpy as np
N=2048
TILES={'front':(0,0,1456,586),'rear':(0,586,1456,586),'fixed':(1456,0,592,586),
       'left':(1456,586,296,586),'right':(1752,586,296,586),'roof':(0,1172,1456,542)}
for i,k in enumerate(['rail','sill','head','post','toprail','endrail']):
    TILES[k]=(0,1714+i*55,1456,55)
for i,k in enumerate(['slot','casting','pocket','vent','plate','hinge','guide','cam',
                      'handle','palm','catch','inner','seal','lip','iron','void']):
    TILES[k]=(1456+i%4*148,1172+i//4*148,148,148)
for i,k in enumerate(['shaft','pin','bar']):
    TILES[k]=(1456,1764+i*94,592,94)
ZINC={'plate','guide','cam','handle','palm','catch','iron','shaft','pin'}

def uv(k,u,v):
    if k=='socket':k='casting'
    x,y,w,h=TILES[k]
    return ((x+4+u*(w-8))/N,1-(y+4+(1-v)*(h-8))/N)

def clip(x):return np.clip(x,0,1)
def g(x,s):return np.exp(-(x/s)**2)
def tint(c,l):return np.asarray(c,dtype='f')+l[:,:,None]
def mix(a,b,f):return a+(np.asarray(b,dtype='f')-a)*clip(f)[:,:,None]

def lettering(text,w,h):
    font=ImageFont.truetype('/usr/share/fonts/noto/NotoSans-CondensedMedium.ttf',96)
    l,t,r,b=font.getbbox(text)
    a=Image.new('L',(r-l+4,b-t+4))
    d=ImageDraw.Draw(a)
    d.text((2-l,2-t),text,fill=255,font=font)
    # Unpainted bridges left by a reusable stencil.
    for j,char in enumerate(text):
        if char in '0689UL41':
            x=2-l+font.getlength(text[:j])+font.getlength(char)*.51
            d.line((x,0,x,b-t+3),width=3,fill=0)
    return np.asarray(a.resize((w,h),Image.Resampling.LANCZOS),dtype='f')/255

def paint(k,w,h,s,i):
    R=np.random.default_rng(s['SEED']+i*27)
    rnd=R.uniform
    yy,xx=np.indices((h,w),dtype='f')
    x=(xx-4)/(w-8)
    y=(yy-4)/(h-8)
    def noise(nx,ny=None):
        z=R.standard_normal((ny or nx,nx),dtype='f')
        return np.asarray(Image.fromarray(z).resize((w,h),Image.Resampling.BICUBIC))
    def art(im,src,x0,y0,w0,h0):
        u,v,a,b=[round(p*q) for p,q in zip((x0,y0,w0,h0),(w,h,w,h))]
        im[v:v+b,u:u+a]=np.asarray(src.resize((a,b),Image.Resampling.LANCZOS),dtype='f')
    dust=R.standard_normal((h,w),dtype='f')
    p=noise(max(w//79,4),max(3,h//93))
    m=noise(w//20,max(4,h//18))
    f=noise(w//5,max(6,h//6))
    fleck=.83*f+.56*noise(w//2,h//2)+.33*dust
    grains=4*p+3*m+2.5*f+s['GRAIN']*dust
    edge=np.minimum(np.minimum(x,1-x)*w,np.minimum(y,1-y)*h)
    oxidized=tint([95,55,30],10*p+9*m+12*f+18*dust)
    steel=tint([175,153,123],8*p+11*f+18*dust)
    def flake(col,amount):
        # Primer and oxidized metal remain inside the narrow rubbed edge.
        col=mix(col,steel,clip((amount-.36)*3)*.76)
        return mix(col,oxidized,clip((amount-.77)*5))
    large=k in ('front','rear','fixed','roof','left','right')
    door=k in ('left','right')
    broad=k in ('front','rear')
    if large:
        roof=k=='roof'
        c=s['ROOF'] if roof else s['END'] if door else s['WALL']
        streak=noise(w//7,6)
        light=.69*grains+2.7*streak+1.5*noise(w//2,15)
        crease=x*0+100
        if not door:
            n=13 if broad else 7 if roof else 5
            phase=x*n%1
            pitch=(w-8)/n
            stops=(.16,.227,.773,.84) if roof else (.178,.322,.678,.822)
            crease=np.minimum.reduce([abs(phase-t)*pitch for t in stops])
            light+=9*g(crease,1.3)-5*g(crease-3,1.7)
            if roof:
                light+=np.where((phase>.227)&(phase<.773),10.,-9.)
                light+=3*noise(67,8)+13*g(crease,1.8)
                if s['SEED']==4949:light+=9*g(crease,3)-4*g(crease-8,6)
        if not roof and not door:
            # Ambient contact shadow at the foot of each folded return.
            distance=np.minimum(abs(phase-stops[1]),abs(phase-stops[2]))*pitch
            light-=11*g(distance,6)
            light+=6*g(crease,1.7)*clip(.44+.41*m)
        if not roof:
            # Soiling in the floor joint and rain-washed shoulder below the header.
            light+=-20*g(y,.050)-15*g(1-y,.053)-11*g(edge,2.7)
            light+=8*g(1-y,.14)*noise(196,7)
            if s['SEED']==4949:light+=10*(1-y)**2
        else:
            light-=16*g(edge,12)
        if door:
            # Nested guide shadows, weld seams and the shade from the rods.
            for u in ([.303,.797] if k=='left' else [.203,.697]):
                light-=19*g(x-u-.017,.041)+8*g(x-u-.032,.076)
                for v in (.043,.956,.595):
                    light-=16*g(x-u,.09)*g(y-v,.044)
            for v in (.306,.828):
                light-=23*g(y-v,.013)+7*g(y-v,.035)
            light-=18*g(edge,7)+14*g(y-.068,.002)
            light-=9*g(y-.936,.003)+8*g(x-.968,.004)
            light+=7*g(y-.92,.002)
            light-=21*g(y-.61,.021)*g(x-.48,.45)
            light+=8*g(y-.066,.0017)
        col=tint(c,light)
        if k!='roof':
            # The chipped unit number is painted across the folded wall itself.
            ink=x*0
            if k!='left':
                if broad:u,v,a,b=.594,.083,.229,.078
                elif k=='fixed':u,v,a,b=.514,.079,.422,.063
                else:u,v,a,b=.284,.107,.662,.042
                for label,A,B,U,V in ((s['SERIAL'],a,b,u,v),('22G1',a*.275,b*.76,u+a*.725,v+1.41*b)):
                    wi,hi=round(A*w),round(B*h)
                    px,py=round(U*w),round(V*h)
                    ink[py:py+hi,px:px+wi]=lettering(label,wi,hi)
                ink*=clip(1.13+.105*dust-.32*clip(fleck-1)-.04*p)
                col=mix(col,tint([232,223,195],grains),ink)
        # Jagged scars painted in metal scale, with short dark gravity runs.
        field=np.zeros_like(x)
        drip=np.zeros_like(x)
        num=int(s['CHIPS']*(1 if broad else .28 if not roof else .46))
        for j in range(num):
            cx=rnd(8,w-8)
            cy=rnd(8,h-8)
            if not roof and j%3==1:cy=rnd(.84,.98)*h
            if door and j%3==0:cx=rnd(.02,.12)*w if j%2 else rnd(.88,.98)*w
            r=rnd(.8,5.5)*(1.68 if j%9==0 else 1.)
            wd=r if j%5 else 1.96*r
            ht=r*rnd(.62,1.86) if j%5 else .44*r
            lo=max(0,int(cx-wd*2-4))
            hi=min(w,int(cx+wd*2+6))
            start=max(0,int(cy-2*ht-6))
            end=min(h,int(cy+3*ht+64))
            sub=np.s_[start:end,lo:hi]
            u=xx[sub]-cx
            v=yy[sub]-cy
            contour=1.45-((u/wd)**2+((v-u*rnd(-.7,.7))/ht)**2)*.7
            field[sub]=np.maximum(field[sub],contour)
            if not roof and j%3:
                trail=g(u+rnd(-.06,.06)*v+.45*f[sub],max(1,r*.45))*clip(1-v/rnd(18,67))*clip(v)
                drip[sub]=np.maximum(drip[sub],trail)
        speck=.39*fleck+.46*m+.23*p
        scar=field+.62*fleck+.39*m
        wear=speck+s['FOLD_WEAR']*g(crease,2.8)+1.52*g(edge,3.25)+.42*g(1-y,.104)
        if door and s['SEED']==4949:wear+=.85*g(edge,14)
        col=mix(col,tint([97,52,30],grains),drip*.68)
        col=flake(col,np.maximum(scar*clip(field*5),wear-1.44))
        col=mix(col,tint([68,39,23],grains*1.6),clip((scar-.66)*3)*clip(field)*.58)
        # Thin drag marks intersect a small number of raised lands.
        lines=Image.new('L',(w,h))
        pen=ImageDraw.Draw(lines)
        for j in range(22 if broad else 10):
            u=rnd(8,w-8);v=rnd(7,h-7)
            d=rnd(8,121)
            t=rnd(-.26,.24)
            if j%5==0:t=rnd(-2,2)
            pen.line((u,v,u+d*.58,v+t*.58*d+rnd(-1.1,1.1),u+d,v+t*d),fill=int(rnd(52,183)),width=1)
        col=mix(col,steel,np.asarray(lines,dtype='f')/255*clip(.67+.23*dust))
        if broad:
            # Louvered breathers in the upper corners, also modeled above Low.
            for u in (.052,.948):
                px,py=round(w*u)-32,round(h*.14)-23
                src=Image.fromarray(np.clip(paint('vent',148,148,s,57),0,255).astype('uint8'))
                art(col,src,px/w,py/h,64/w,46/h)
        return col
    if k in ('void','inner','seal','lip'):
        return tint({'void':(10,10,11),'inner':(43,35,29),'seal':(25,23,22),'lip':(31,29,26)}[k],grains*.36+9*g(edge-5,3))
    if k in ('shaft','pin','iron','plate','guide','palm','cam','handle','catch'):
        base={'shaft':(197,183,165),'iron':(136,126,111),'plate':(179,169,149),
              'cam':(133,123,106),'guide':(145,130,111),'handle':(192,180,159),
              'palm':(178,166,147),'pin':(143,130,108),'catch':(146,129,102)}[k]
        chip=clip((p*.42+m*.62+fleck*.59-1.4+.72*g(edge,6))*4)
        l=grains*1.35+8*dust+7*fleck
        if k in ('shaft','pin'):
            # Soft cylindrical roll, with a muted dark undercut at either edge.
            l+=14*np.sin(2*np.pi*y-.65)-67*np.cos(2*np.pi*y)**8+12*noise(43,4)
            l+=14*g(y-.73,.13)
            l+={4747:5,4848:-6,4949:-13}[s['SEED']]
        else:l+=30*g(edge-6,3)-75*g(edge,4)-22*g(edge-10,2)
        col=mix(tint(base,l),oxidized,chip*.7)
    else:
        c=s['ROOF'] if k=='toprail' else s['END'] if k in ('bar','hinge','vent') else s['POST']
        if k=='casting':c=tuple(np.asarray(c)+[15,12,10])
        gain=1.43 if s['SEED']==4949 and k in ('post','endrail','hinge','bar','casting','slot') else .91
        col=tint(c,grains+13*g(edge-2,1.2)-24*g(edge,1.1))
        col=flake(col,gain*(.29*fleck+.26*m+.22*p+.86*g(edge,4.2))-.574)
        if k in ('casting','slot'):
            col=mix(col,steel,clip((g(edge-4,3.4)+.3*fleck-.52)*1.5))
        if k=='post':
            col+=(-18*g(y-.065,.023)+18*g(y-.041,.013)-16*g(y-.948,.014))[:,:,None]
    def fastener(u,v,r):
        nonlocal col
        dx=(x-u)*w
        dy=(y-v)*h
        rad=np.hypot(dx,dy)/r
        a=np.arctan2(dy,dx)
        hexa=rad*np.cos((a+np.pi/6)%(np.pi/3)-np.pi/6)
        col=mix(col,tint([67,42,30],grains*1.5),clip(6*(1.39-rad)))
        col=mix(col,tint([142,117,86],grains*2-47*np.sin(a)),clip(20*(1.07-rad)))
        col=mix(col,tint([85,66,50],grains*2-28*np.sin(a)),clip(18*(.91-hexa)))
        col=mix(col,tint([155,132,103],grains*1.44),clip(25*(.68-hexa)))
    if k in ('slot','pocket','sill'):
        for u in ((.5,) if k!='sill' else (.263,.737)):
            a,b=(.213,.34) if k=='slot' else (.464,.401) if k=='pocket' else (.032,.307)
            order=3 if k=='slot' else 12
            q=abs((x.astype('d')-u)/a)**order+abs((y.astype('d')-.5)/b)**order
            radius=np.exp(np.log(np.maximum(q,1.e-8))/order)
            col=mix(col,steel,g(radius-1.12,.085)*.8)
            col=mix(col,tint([14,13,13],grains*.25+22*g(radius-.94,.12)),clip((1.07-radius)*39))
    if k=='vent':
        for v in (.11,.36,.61,.86):
            col=mix(col,tint([11,14,13],grains*.25),clip((.09-abs(y-v))*65))
            col+=29*g(y-v-.111,.024)[:,:,None]
        col-=34*g(edge,7)[:,:,None]
    if k=='plate':
        col-=36*g(edge,5)[:,:,None]
        for v in (.14,.86):
            for u in (.11,.89):fastener(u,v,6)
        text=Image.new('L',(w,h))
        pen=ImageDraw.Draw(text)
        for j in range(13):
            y0=24+j*8
            pen.line((26,y0,122,y0),fill=196,width=2)
            for x0 in range(27,120,4):
                pen.line((x0,y0+2,x0,y0+int(rnd(3,7))),fill=int(rnd(100,219)),width=2)
        col=mix(col,[24,23,20],np.asarray(text,dtype='f')/255)
    if k in ('guide','cam'):
        for u in (.116,.884):fastener(u,.5,13.1)
        d=abs(x-.5)
        col+=(-69*g(d-.270,.029)+33*g(d-.211,.043)+43*g(d,.172)-12*g(d-.361,.07))[:,:,None]
    if k=='handle':
        col+=(-45*g(y-.80,.095)+25*g(y-.17,.07))[:,:,None]
    if k=='catch':
        for v in (.16,.84):fastener(.5,v,13)
        col+=(-80*g(y-.56,.096)+34*g(y-.402,.036))[:,:,None]
    if k=='palm':
        d=np.maximum(abs(x-.5),abs(y-.5))
        col+=(-53*g(d-.34,.041)+31*g(d-.28,.043)-23*g(d,.18)+14*np.cos(6*np.arctan2(y-.5,x-.5)))[:,:,None]
    if k=='hinge':
        col+=(-37*g(abs(x-.52)-.16,.034)+44*g(x-.495,.074))[:,:,None]
        for u in (.152,.845):fastener(u,.50,8.6)
    return col

def write(path,style):
    sheet=Image.new('RGB',(N,N))
    for j,(name,(x,y,w,h)) in enumerate(TILES.items()):
        col=paint(name,w,h,style,j)
        assert np.isfinite(col).all(),name
        sheet.paste(Image.fromarray(np.clip(col,4,250).astype('uint8')),(x,y))
    sheet.save(path,quality=92,subsampling=1,optimize=True)
