"""Alpine granite and wind-packed snow. All textures generated from scalar fields."""
from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from palette import CHARTS, SIZE, BORDER
from frost import measure
from terrain import ROCKS, PLAN, snow as drift

OUT = Path(os.environ['TMPDIR'])/'boulders_mif'
OUT.mkdir(exist_ok=True)
albedo = Image.new('RGB',(SIZE,SIZE))
relief = Image.new('RGB',(SIZE,SIZE))

def clamp(a):
    return np.clip(a,0.,1.)

def ease(t):
    s=clamp(t)
    return s*s*(3-2*s)

def join(a,b,t):
    return a+(b-a)*t

def rgb(*parts):
    return np.stack(parts,axis=-1)

def chart(idx, w,h):
    rng=np.random.default_rng(1628+idx*809)
    u=rng.uniform
    y,x=np.mgrid[:h,:w].astype('f')
    a=x/(w-1)
    b=1-y/(h-1)
    edge=idx
    idx={11:0,12:3}.get(idx,idx)
    unit=[.81,.81,.76,.68,.59,.53,.47,.40,.40,.40,1][idx]
    def noise(px,py=None):
        cols, rows=max(2,round(w/(px*unit))),max(2,round(h/((py or px)*unit)))
        t=Image.fromarray(rng.normal(size=(rows,cols)).astype('f'))
        return np.asarray(t.resize((w,h),Image.Resampling.BICUBIC))
    fields=[noise(n) for n in [156,75,39,18,8,4,2,1]]
    block,area,slab,plates,pebbles,chips,grain,dust=fields
    f=.48*area+.27*slab+.16*plates+.10*pebbles+.061*chips+.034*grain+.018*dust
    ridges=.40*abs(slab)+.24*abs(plates)+.16*abs(pebbles)+.13*abs(chips)+.07*abs(grain)
    # Wind-rippled snow and cool pockets beneath a granular, broken outer crust.
    wind = noise(42,9)*.56+noise(16,6)*.30+noise(7,3)*.17
    pit = ease((f+wind*.23+grain*.18-1.0)*2)
    powder=4.4*f+wind*4.4+3.6*grain+4.9*dust-pit*11
    ice=rgb(209+powder,217+powder,245+powder)
    snowHeight=(.73*area+.46*slab+.35*wind+.17*chips+.11*grain+.076*dust-.25*pit)*.85
    if idx==10:
        # Cold ambient occlusion and melt staining at rock/snow contacts.
        # The projected coordinates match the continuous snow sheet, including
        # the narrow shaded saddle behind the foreground wedge.
        px=(a-.5)/.403+.012*f
        py=(b-.5)/.563+.009*wind
        contacts=np.zeros_like(a)
        for cx,cy,rx,ry in [(.31,.31,.34,.346),(-.435,.25,.370,.351),
                (.635,-.06,.274,.271),(-.102,-.225,.275,.23),
                (.217,-.49,.34,.24),(-.691,-.28,.213,.195),
                (-.448,-.51,.135,.127),(-1.012,-.036,.087,.077),
                (.906,.342,.095,.086),(.714,-.501,.081,.079)]:
            distance=np.sqrt(((px-cx)/rx)**2+((py-cy)/ry)**2)
            contacts+=np.exp(-((distance-.96)*3.2)**2)
        hollow=np.exp(-((px+.055)/.23)**2-((py-.17)/.54)**2)
        # The shaded saddle is blue grey. Sunlit powder at the toe has much
        # less blue and the fine grain softens toward the melting perimeter.
        channel=np.exp(-((px+.015)/.24)**2-((py-.058)/.222)**2)
        toe=ease((-py-.14)*4.1)
        lee=ease((py-.27)*5.8)
        tint=clamp(.53*contacts+.46*hollow+.068*wind+.055*area+.051*f)
        ice-=rgb(tint*52,tint*47,tint*32)
        ice-=rgb(channel*38,channel*47,channel*62)
        apron=ease((px-.36)*5.5)*ease((-.14-py)*4.1)
        ice+=rgb(24*toe+22*lee+25*apron,18*toe+18*lee+24*apron,12*toe+6*lee+30*apron)
        throat=np.exp(-((px-.043)/.17)**2-((py-.38)/.17)**2)
        ice-=rgb(throat*21,throat*16,throat*9)
        ice+=rgb(*(3*[2.4*grain+4.5*wind+2.6*pebbles+1.9*chips+2.4*dust]))
        return ice, snowHeight*1.75
    # Warped fractures of different scales, sharply lit mineral steps and
    # weather-darkened joint lines. Iron staining follows groundwater seepage.
    X,Y=x/unit,y/unit
    angle=[.5,-.36,.48,.21,.85,.42,-.75,-.3,.45,.61][idx]
    shear=X+angle*Y
    shift=noise(46)*6+noise(18)*3+noise(8)*1.5+noise(4)*.93+.54*grain
    band=(Y+u(-.46,.35)*X)+shift+14*f+area*11
    veins=np.sin(band*.081+.66*np.sin(.077*shear))
    quartz=clamp((.081-abs(veins))*12)*ease((noise(41)+.31)*1.2)
    # Inner mineral mosaic. Distort both axes before the nested break planes.
    gneiss=abs(.60*slab+.4*plates+.26*pebbles+.18*chips+.12*grain)
    biotite=ease((gneiss-.76)*3)*.62+ease((grain+.7*dust-1.14)*2)*.36
    crystal=ease((noise(4)*.65+.7*chips+grain*.6+slab*.3-.78)*2)
    cracks=np.zeros_like(a)
    lips=np.zeros_like(a)
    reliefStep=np.zeros_like(a)
    fault=np.zeros_like(a)
    for j in range(6):
        if j in (0,1,2):
            run=shear+shift+f*15+noise(80)*11
            run+=u(-.12,.16)*Y
            sweep=run-u(.17,.94)*w/unit
        elif j in (3,4):
            sweep=band+noise(25)*2.5+Y*.29+X*u(-.26,.25)-u(.16,1.14)*h/unit
        else:
            sweep=(Y-X*u(.58,1.7))+shift*.48+10*f+u(-.2,.75)*w/unit
        size=u(1.35,3.9)
        power=ease((noise(141)+noise(37)*.26+.86)*.88)
        cracks+=np.exp(-abs(sweep)/size)*power
        lips+=np.exp(-abs(sweep-1.6*size)/size)*power
        reliefStep+=(ease((sweep+size)*.4)-.5)*power
        fault+=np.exp(-abs(sweep)/(size*4.4))*power
    # Feldspar and quartz inclusions with a cooler, damp base on buried faces.
    ochre=ease((.70*area+.41*plates+.26*pebbles+.31*chips-.16)*1.4)
    seam=clamp((.075-abs(np.sin((shear+shift*.52)*.052+f)))*14)*ease(slab+pebbles*.5)
    level=[112,115,112,111,117,108,116,106,117,116][idx]
    v=(level+block*6+area*6+slab*6+plates*7+pebbles*7+chips*9+grain*11+dust*13
       -biotite*24+crystal*30+quartz*38+seam*25-cracks*74+14*lips-18*fault)
    stone=rgb(v+ochre*16+5,v+ochre*8+1,v-ochre*8-6)
    stone *= (.53+.275*ease(b*2.55))[:,:,None]
    height=(.64*slab+.39*plates+.29*pebbles+.19*chips+.13*grain+.09*dust
            +.65*ridges-cracks*.87+reliefStep*.95+quartz*.20+crystal*.17)
    # Scoured windward bevels, sheltered benches with a feathered dusting.
    base=[.893,.856,.834,.756,.758,.857,.950,1.4,1.3,1.3][idx]
    if edge==11:base=.982
    if edge==12:base=.904
    az=a*6.283185+idx*.541
    line=base-.048*np.sin(az)-.023*np.cos(az)+.039*np.sin(az*3+idx)
    # Sheltered inside edges of the tall blocks and shoulder collect a narrow
    # streak of blown powder. The high windward corners stay fully exposed.
    if edge in [0,1,2,3,4]:
        strike,spread,amount=[(.241,.036,.115),(.752,.086,.222),(.106,.078,.179),
                              (.849,.115,.103),(.782,.099,.146)][idx]
        lateral=(a/.894-strike+.044*(b-.71)+.010*slab)
        coat=np.exp(-(lateral/spread)**2)
        line-=coat*amount
        ice-=rgb(coat*15,coat*13,coat*6)
    delta=(b-line)+.044*f+.021*plates+.014*pebbles+.009*grain+.009*dust
    snow=ease(.5+delta*13.5)
    damp=ease(.58+delta*6)
    stone=join(stone,stone*rgb(.77+.02*f,.8+.02*f,.87+.02*f),damp[:,:,None])
    return join(stone,ice,snow[:,:,None]),join(height,snowHeight,snow)+snow*.30

for idx,(x,y,w,h) in enumerate(CHARTS):
    w-=2*BORDER
    h-=2*BORDER
    c,depth=chart(idx,w,h)
    if idx!=10:
        chart_id=idx
        idx={11:0,12:3}.get(idx,idx)
        # Blend the overlap before unrolling the chart to hide the rear seam.
        cut=int(w*.106)
        fade=ease(np.linspace(0,1,cut,dtype='f'))
        for field in [depth,c]:
            gate=fade if field.ndim==2 else fade[None,:,None]
            field[:,:cut]=join(field[:,-cut:].copy(),field[:,:cut].copy(),gate)
        for field in [depth,c]:
            field[:]=field[:,np.floor(np.linspace(0,w-cut-1,w)).astype('i')].copy()
        # The face exposed to the prevailing wind is drier, darker granite.
        # The leeward faces retain a paler frost bloom in the pores.
        px,py,pz,pack=measure(chart_id,w,h)
        cx,cy,rx,ry,peak=ROCKS[idx][:5]
        frost=ease((py-cy)/ry*.77+.47)
        light=[.837,.929,.948,1.069,1.007,.843,.903,.94,.94,.93][idx]
        lee=[1.004,1.023,1.02,1.,1.,1.,1.,1.,1.,1.][idx]
        bare=1-ease((c.mean(axis=2)-136)/56)
        if chart_id==11:
            light,lee=.95,1.039
        c*=1+((join(light,lee,frost)-1)*bare)[:,:,None]
        c+=rgb(frost*2.1,frost*1.2,2.25+frost*.50 if idx<2 else frost+(2.8 if idx==5 else .4))*bare[:,:,None]
        # Freeze-on and meltwater staining wrap continuously across rock UV
        # seams. Sample the modeled drift, then vary the contact with grain.
        grain_rng=np.random.default_rng(910+idx)
        def ice_noise(n):
            field=grain_rng.normal(size=(max(2,h//n),max(2,w//n))).astype('f')
            return np.asarray(Image.fromarray(field).resize((w,h),Image.Resampling.BICUBIC))
        fray=ice_noise(13)*.31+ice_noise(6)*.33+ice_noise(3)*.23+ice_noise(1)*.19
        groove=ease((pack-.12)*6)
        width=(.028+.076*groove)*min(1.,peak*1.4)
        separation=(pz-pack)/width
        margin=separation-.18*depth-.38*fray
        wet=ease((1.15-margin)*1.35)*((px!=0)|(py!=0))
        coverage=ease((.76-margin)*1.5)*ease((pack-.006)*57)
        cool=groove*(.69+.24*fray)
        ice=rgb(193-42*cool,203-44*cool,229-42*cool)
        ice+=fray[:,:,None]*13
        c=join(c,c*rgb(.75+.04*fray,.80+.04*fray,.89+.04*fray),wet[:,:,None])
        coverage*=((px!=0)|(py!=0))
        c=join(c,ice,coverage[:,:,None])
        depth=join(depth,fray*.43,coverage)
        idx=chart_id
    dy,dx=np.gradient(depth)
    n=rgb(-dx,dy,np.ones_like(dx)*(1.8 if idx==10 else .95))
    n/=np.linalg.norm(n,axis=2)[:,:,None]
    if idx==10:
        # Thin, slightly soot-stained powder mottles the uneven footprint.
        # Retain ground contact and a single opaque material across the edge.
        mask=Image.new("L",(w,h))
        boundary=drift(*PLAN[2][2:],lambda *args: None)
        ImageDraw.Draw(mask).polygon([((.5+x*.403)*w,(.5-y*.563)*h) for x,y,_ in boundary],fill=255)
        profile=np.array(mask.filter(ImageFilter.GaussianBlur(10)),dtype='f')/255
        rng=np.random.default_rng(750)
        def frost_grain(step):
            soil=Image.fromarray(rng.normal(size=(h//step,w//step)).astype('f'))
            return np.asarray(soil.resize((w,h),Image.Resampling.BICUBIC))
        spray=.055*frost_grain(5)+.045*frost_grain(2)+.045*frost_grain(1)
        thinning=1-ease((profile-.68+spray)*4.5+.5)
        grit=rgb(169+65*spray,175+68*spray,187+80*spray)
        c=join(c,grit,thinning[:,:,None]*.72)
    for arr,texture in [(c,albedo),(127.5+127.5*n,relief)]:
        patch=np.pad(np.clip(arr,0,255).astype('uint8'),((BORDER,BORDER),(BORDER,BORDER),(0,0)),mode='edge')
        texture.paste(Image.fromarray(patch),(x,SIZE-y-h-2*BORDER))
albedo.save(OUT/'Feldspar.jpg',quality=91,subsampling=0)
relief.resize((1024,1024),Image.Resampling.LANCZOS).save(OUT/'Ice and feldspar relief.jpg',quality=90,subsampling=0)
