"""Forest Camp fieldwork on props which use the shared atlas and plant cards."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from forest_fieldwork import CELLS, TOOLS, HUTS, NATURE, smooth, unit, welded


def atlas(source, target):
    """Keep atlas dimensions and gutters. Reuse the old solid fern cell for fittings.

    The cutout fern was moved to plants.png. Its old rectangular colour swatch
    has no remaining users. The leaf swatch is exclusive to the water lilies.
    """
    import assetdeps
    assetdeps.ensure()
    sys.path.insert(0, str(TOOLS/'tracks/scan'))
    from pack import write_etc
    target.mkdir(exist_ok=True, parents=True)
    im = Image.open(source/'forest_camp.jpg').convert("RGB")
    assert im.size == (2048,1024)
    rng = np.random.default_rng(12191)

    def cell(key):
        x,y,w,h = [2*k for k in CELLS[key]]
        return np.asarray(im.crop((x,y,x+w,y+h)), float)

    def paint(key, rgb):
        x,y,w,h = [2*k for k in CELLS[key]]
        assert rgb.shape == (h,w,3)
        im.paste(Image.fromarray(np.uint8(np.rint(rgb).clip(0,255))), (x,y))

    def grid(rgb):
        h,w = rgb.shape[:2]
        yy,xx = np.mgrid[:h,:w]
        return xx, yy, (xx+.5)/w, (yy+.5)/h

    # Sink each bolt into a shallow countersink with a narrow worn edge.
    def bolt(rgb, x, y, r):
        u,v,_,_ = grid(rgb)
        d = np.hypot(u-x, v-y)/r
        rgb *= (1-.76*np.exp(-d*d*.83))[...,None]
        mask = d < .79
        rgb[mask] = (np.array([141,134,114])+
                     (52*(y-v[mask])/r + 15*np.sin((u[mask]+v[mask])*2))[:,None])
        rgb[(d<.8)&(d>.63)&(v<y)] = [223,213,182]

    # Shared pigments stay close to the cabin palette. Gentle sky bleaching
    # on boards, and broken, laterally offset furrows on tree bark.
    for key in ('bark','moss'):
        rgb = cell(key)
        x,y,u,v = grid(rgb)
        slip = np.sin(x*.032 + y*.028)*3 + np.sin(y*.075-x*.051)*2.2
        sep = np.sin(11*u + .19*y) + .5*np.sin(.11*x+.25*y)
        ix = (x + np.rint(11*np.sin(7*v) + 2*sep).astype(int)) % rgb.shape[1]
        iy = (y + np.rint(slip + 6*np.floor(u*9+.32*np.cos(.1*y))).astype(int)) % rgb.shape[0]
        lifted = rgb[iy,ix]
        rgb = .20*rgb+.69*lifted+.11*np.array([132,106,81])
        rgb *= (.98+.046*sep)[...,None]
        paint(key,rgb)
    rgb = cell('end')
    x,y,u,v = grid(rgb)
    dx,dy = u-.5,v-.5
    rr = np.hypot(dx,dy)
    # Preserve the actual annual growth, saw marks and checks of the kit's
    # CC0 end-grain scan. The previous six painted rings read as a bullseye
    # on the small logs. Keep the existing bark outside the cambium.
    from forest_surfaces import SOURCES
    with Image.open(SOURCES/'tree_end_005.jpg') as cut:
        crop = cut.convert('RGB').crop((63,101,981,939))
        face = np.asarray(crop.resize((184,184), Image.Resampling.LANCZOS),float)
    sample = face[np.clip(y-36,0,183), np.clip(x-36,0,183)]
    # The scan has an eccentric pith. Vary sapwood width around the trunk,
    # leaving the exposed wood clear up to a narrow broken bark margin.
    ang = np.arctan2(dy,dx)
    edge = rr + .006*np.sin(ang*7) + .004*np.cos(ang*17 + .5)
    light = sample @ [.26,.63,.11]
    face = sample + .39*(light-184)[...,None] + [3,-4,-4]
    face *= (1-.16*(1-smooth((rr-.06)/.21)))[...,None]
    cambium = smooth((edge-.309)/.014)
    lip = 1-.19*np.exp(-((edge-.326)/.009)**2)
    rgb = (face*(1-cambium[...,None]) + rgb*cambium[...,None])*lip[...,None]
    paint("end",rgb)
    # Tone down the painted-in lichen. Dampness is assigned with mesh-space
    # drainage and slope, preventing green spots on every exposed fracture.
    rgb = cell("rock")
    gray = rgb @ [.33,.53,.14]
    rgb = .42*rgb + .58*gray[...,None]*[1.03,1.01,.99]
    paint('rock',rgb)
    rgb = cell('map')
    x,y,u,v = grid(rgb)
    rgb *= (1-.22*smooth((v-.71+.03*np.sin(u*37))/.23))[...,None]
    for x0 in (16,240):
        for y0 in (15,145):
            bolt(rgb,x0,y0,4.7)
    paint('map',rgb)
    rgb = cell('cooler')
    x,y,u,v = grid(rgb)
    lid = x>=164
    corner = smooth((np.abs(y-56)-18)/27)*smooth((np.abs(x-208)-12)/24)
    rgb[lid] = (rgb[lid]*(.35+.65*corner[lid,None])
                + np.array([211,204,183])*.65*(1-corner[lid,None]))
    # Do not overwrite the printed crest.
    clean = (x<158)&(y>37)&(y<62)&((x<51)|(x>108))
    rgb[clean] = .67*rgb[clean]+[66,64,56]
    paint('cooler',rgb)
    rgb = cell('olive')
    x,y,u,v = grid(rgb)
    panel = np.exp(-((u-.5)/.36)**4) * (1-smooth((v-.51)/.29))
    avg = np.asarray(Image.fromarray(np.uint8(rgb)).filter(ImageFilter.GaussianBlur(7)),float)
    rgb += .65*panel[...,None]*(avg-rgb)
    paint('olive',rgb)
    # The lily cell is one pad. Its own UV centre follows each leaf's petiole.
    rgb = cell('leaf')
    x,y,u,v = grid(rgb)
    a = np.arctan2(v-.5,u-.5)
    r = np.hypot(u-.5,v-.5)
    midrib = np.exp(-np.abs(np.sin(7*a+.4*r))*r*37)
    vein = np.exp(-np.abs(np.sin(a*24+24*r))*9)
    tone = .77+.58*r+.13*midrib+.04*vein+.053*np.cos(a*7)+rng.normal(0,.031,r.shape)
    paint('leaf',tone[...,None]*[91,135,68])
    # Two fastened battens, a turn of manila rope and an iron chain strip.
    rgb = cell('silver')[:96,:160].copy()
    rgb[:48] = .76*rgb[:48].mean(0)[None,:,:]+.24*rgb[:48]+[8,3,-4]
    for cx in [19,141]:
        bolt(rgb,cx,12,5.3)
    # The pickets are seen at eye level on Island. Fit the grain along the
    # entire upright, including two narrow edge checks, before driving the pins.
    picket = cell('silver')[68:92,300:388]
    py,px = np.mgrid[:24,:88]
    check = .29*np.exp(-((py-6.6-.024*px)/.64)**2)*smooth((px-25)/56)
    check += .21*np.exp(-((py-16.4+.025*px)/.78)**2)*smooth((46-px)/32)
    grain = np.clip((picket-picket.mean((0,1)))*1.01,-33,36) + [157,140,117]
    grain *= (1-check+.047*np.sin(py*1.61+.035*px))[:,:,None]
    rgb[24:48,66:154] = grain
    for cx in [16,35,101,140]:
        bolt(rgb,cx,36,1.95 if cx>60 else 2.8)
    x,y,u,v = grid(rgb)
    coil = .82+.21*np.cos(x*.64-.04*y)+.065*np.cos(.5*y+.18*x)
    rgb[48:72] = coil[48:72,:,None]*[165,133,91]
    link = np.hypot((x%16-8)/7, (y-84)/5.5)
    rgb[72:] = (np.clip(.38+.65*np.exp(-19*(link-1)**2)-.012*(y-84),.12,1.1)[72:,:,None]
                * [189,173,145])
    paint('fern',rgb)
    jpg, etc = target/'forest_camp.jpg', target/'forest_camp.etc'
    stage = jpg.with_suffix('.fieldwork')
    im.save(stage, "JPEG", quality=92, subsampling=0, optimize=True)
    os.replace(stage,jpg)
    write_etc(stage, Image.open(jpg))
    os.replace(stage,etc)


def fitting(q, g, row, s, t):
    """Fittings occupy four rows of the former fern swatch in the camp sheet."""
    q.uv[g] = np.column_stack([387+74*np.clip(s,0,1),
                                338+row*12+8*np.clip(t,0,1)])/[1024,512]


def span(x):
    return (x-x.min())/max(1e-6,np.ptp(x))


def pads(q):
    """Three scalloped pads and two alternating whorls of raised petals.

    Retain the 52 triangle and 144 vertex source layout by sharing fan centres.
    """
    points, colours, tex, normals, faces = [], [], [], [], []
    def vert(p,c,uv,n):
        points.append(p)
        colours.append(c)
        tex.append(uv)
        normals.append(n)
        return len(points)-1

    for j,(cx,cz,rad,theta,count) in enumerate([(.19,.10,.46,-.06,11),(-.41,-.32,.30,2.23,9),
                                                (-.32,.37,.255,.92,8)]):
        base = .026+.006*j
        angles = np.linspace(theta+.17,theta+2*np.pi-.17,count+1)
        center = [cx,base,cz]
        # A little occlusion under the corolla.
        for k,(a,b) in enumerate(zip(angles,angles[1:])):
            if k==0 or k>4:
                middle = vert(center,[115,133,118] if j==0 else [178,189,164],
                              [.50,.50],[0,1,0])
            pair = []
            for t in (b,a):
                r = rad*(1+.043*np.sin(5*t))
                dx,dz = np.cos(t),np.sin(t)
                edge = [cx+1.1*r*dx, base+.018+.012*np.cos(t*4), cz+r*dz]
                color = [220-j*15,233-j*8,196+j*20]
                pair.append(vert(edge,color,[.5+.45*dx,.5+.45*dz],[-.08*dx,1,-.08*dz]))
            faces.append([middle,*pair])
    flower = len(points)
    for j in range(12):
        inner = j%2
        a = j*np.pi/6
        direction = np.array([np.cos(a),0,np.sin(a)])
        side = np.array([-np.sin(a),0,np.cos(a)])
        base = np.array([.19,.032,.10])
        peak = base+direction*(.145-.058*inner)+[0,.056+.032*inner,0]
        mid = .46*base+.54*peak-[0,.009,0]
        right,left = mid+.036*side,mid-.036*side
        for tri in ((base,peak,left),(base,right,peak)):
            face = []
            for pt in tri:
                val = np.clip((pt[1]-.03)*20,0,1)
                face.append(vert(pt,[255,165+78*val,49+173*val],[.5,.5],
                                 unit([0,1,0]-.46*direction)))
            faces.append(face)
    assert len(points)==len(q.p) and len(faces)==len(q.t)
    q.p[:],q.t[:],q.n[:],q.rgb[:] = points,faces,normals,colours
    q.project(slice(0,flower),'leaf',np.array(tex[:flower]))
    q.uv[flower:] = [13/1024,478/512]
    q.custom = True


def understory(name, q):
    x,y,z = q.o.T
    if name=='lily':
        pads(q)
    elif name=='fern':
        for g in q.groups:
            # The existing cutout includes separate pinnae. Narrow the backbone
            # and pull the two flanks back at different rates along the blade.
            u,v = q.uv[g].T
            along = 1-span(v)
            side = (u-u.mean())/max(.001,np.ptp(u))
            reach = np.hypot(x[g],z[g]).max()
            flex = smooth((reach-.35)/.34)
            q.p[g,1] += (.047*np.sin(along*np.pi)-.116*along**3)*flex
            q.p[g,1] += .032*side*np.sin(along*4.6)
            q.p[g,1] = np.maximum(.001,q.p[g,1])
            q.p[g,0] -= .058*x[g]*np.abs(side)*along
            q.p[g,2] -= .058*z[g]*np.abs(side)*along
            q.uv[g,1] = np.clip(v-.013*side*np.sin(3*along),v.min(),v.max())
            q.rgb[g] *= (.87+.23*along)[:,None]*[1.04,1.05,.97]
    elif name=='flower':
        for i,(stem,head) in enumerate(zip(q.groups[4::2],q.groups[5::2],strict=True)):
            bend = np.array([.038*np.cos(i*3.1),-.04,.032*np.sin(i*1.7)])
            q.p[stem] += span(y[stem])[:,None]*bend
            q.p[head] += bend
            uv = q.uv[head]
            ctr = np.argmin(np.linalg.norm(uv-uv.mean(0),axis=1))
            d = q.p[head]-q.p[head[ctr]]
            bud = i in (2,5)
            d[:,[0,2]] *= .48 if bud else .93
            d[:,1] = .31*d[:,1]+(.046 if bud else .026)
            d[ctr] = 0
            q.p[head] = q.p[head[ctr]]+d
            q.rgb[head[ctr]] *= [.58,.44,.36]
            if bud:
                q.rgb[head] *= [.81,.90,.69]
        q.p[:,1] *= min(1,y.max()/q.p[:,1].max())
    elif name=='toadstool':
        for g in welded(q.o,q.t):
            lo,hi = q.o[g].min(0),q.o[g].max(0)
            c = (hi+lo)/2
            dx,dy,dz = (q.o[g]-c).T
            u = span(y[g])
            sign = -1 if c[0]>.1 else 1
            if hi[0]-lo[0]>.22:
                q.p[g,1] += .24*dx*sign+.13*dz
                q.n[g] = unit(.40*q.n[g]+.60*unit(np.column_stack([dx,dy*2.2,dz])))
                q.rgb[g] *= (.63+.33*smooth(u/.52))[:,None]
                q.rgb[g[u<.14]] *= [1.06,1.15,1.24]
            else:
                q.p[g,0] += .012*sign*np.sin(u*np.pi)
                q.p[g,0] -= dx*.27*u
                q.p[g,2] -= dz*.27*u
                q.rgb[g] *= (.73+.35*u)[:,None]


def terrain(name, q):
    x,y,z = q.o.T
    r = np.hypot(x,z)
    ang = np.arctan2(z,x)
    if name in ('boulder','rock','spire'):
        ny = q.n[:,1]
        if name=='boulder':
            # Expose one continuous fracture; do not plane off the satellites.
            for g in welded(q.o,q.t):
                if np.ptp(x[g]) > 2.8:
                    d = z[g]+.40*x[g]+.23*y[g]
                    q.p[g,2] -= .79*np.maximum(0,d-1.09)
                    face = smooth((d-.65)/.54)
                    q.rgb[g] *= (1+.13*face)[:,None]
                else:
                    q.rgb[g] *= [.85,.86,.84]
            wet = (.30+.70*smooth((ny-.19)/.60))*(1-smooth((y-.64)/.87))
        elif name=='rock':
            bed = .51+.34*x-.27*z
            q.p[:,1] -= .56*np.maximum(y-np.maximum(.22,bed),0)
            run = np.exp(-((x+.28*z-.27)/.19)**2)
            q.p[:,1] -= .091*run*smooth(y/.34)
            q.p[:,2] -= .27*np.maximum(z+x-.74,0)
            wet = run*(1-smooth(y/.80))+.31*(1-smooth(y/.3))
        else:
            for g in welded(q.o,q.t):
                if y[g].min()>1.3:
                    q.p[g,1] -= .24+.15*(1-smooth((y[g]-1.7)/.71))
                    q.p[g,0] -= .17
                elif y[g].max()>1.5:
                    q.p[g,1] -= .37*np.maximum(0,y[g]-1.73+.10*x[g])
                elif x[g].mean()>0:
                    # The smallest loose chip wedges into the right-hand seam.
                    q.p[g] = (q.o[g]-q.o[g].mean(0))*[.86,.85,.81]+[.92,1.52,-.54]
            wet = .57*np.exp(-((y-1.6)/.31)**2)+.32*(1-smooth(y/.5))
        q.rgb *= 1+wet[:,None]*[-.18,-.055,-.31]
    elif name=='roots':
        bend = smooth(r/1.2)*(.22*np.sin(4*ang+.7)+.14*np.sin(5*r))
        q.p[:,0] = x*np.cos(bend)-z*np.sin(bend)
        q.p[:,2] = z*np.cos(bend)+x*np.sin(bend)
        q.p[:,1] -= smooth(r/1.2)*(.11+.075*np.sin(5*ang))
        # Bring two of the eight roots into the neighbouring main roots, then
        # let them diverge at half-span. Retain the original planting socket.
        for g in welded(q.o,q.t):
            tip = g[r[g].argmax()]
            if r[tip]<.94:
                continue
            if 2.2<ang[tip]<2.6:
                turn = .40
            elif -.83<ang[tip]<-.54:
                turn = -.33
            else:
                continue
            twist = turn * (1-smooth((r[g]/r[tip]-.27)/.57))
            dx,dz = q.p[g,0],q.p[g,2]
            q.p[g,0] = dx*np.cos(twist)-dz*np.sin(twist)
            q.p[g,2] = dz*np.cos(twist)+dx*np.sin(twist)
            q.p[g,1] -= .135*smooth(y[g]/.66)
        q.rgb *= (.71+.33*smooth(y/.52))[:,None]
    elif name=='stump':
        q.p[:,1] += (.028*np.sin(4*ang)+.015*np.cos(7*ang))*smooth(r/.39)*smooth(y/.62)
        q.rgb *= (.74+.27*smooth(y/.51))[:,None]
        q.rgb[q.chart('end')] *= [1,.96,.91]
    elif name=='fallen':
        q.p[:,1] -= .068*(1-smooth(y/.66))
        g = (y>.91)&(np.abs(z)>.20)
        q.p[g,1] += .076*np.sin(36*x[g]+14*z[g])*smooth((y[g]-.91)/.20)
        q.rgb[g] *= [1.24,1.13,.97]
        q.rgb *= (.72+.29*smooth(y/.48))[:,None]
    elif name=='firepit':
        for g in welded(q.o,q.t):
            c = q.o[g].mean(0)
            if np.hypot(c[0],c[2])>.46:
                radial = unit(c*[1,0,1])
                delta = q.o[g]-c
                # Preserve chips on the perimeter while easing away from the
                # pointed wedge profile of each original angular rock.
                radii = np.maximum(np.ptp(q.o[g],axis=0)*.515,.044)
                ellipsoid = unit(delta/radii)*radii
                q.p[g] = c+.48*delta+.52*ellipsoid
                q.p[g] -= .16*(delta@radial)[:,None]*radial
                q.p[g,1] = q.p[g,1]*(.91+.13*np.cos(5*ang[g]))-.039
                q.n[g] = unit(.36*q.n[g]+.64*unit(delta))
                q.rgb[g] *= (.43+.61*smooth((r[g]-.46)/.27))[:,None]
            elif y[g].max()>.22:
                # Cross the kindling through the centre and ash the exposed tips.
                flex = span(y[g])
                q.p[g] -= (flex*.32)[:,None]*unit(c*[1,0,1])
                q.p[g,1] -= flex*(.14+.065*np.sin(c[0]*14))
                q.rgb[g] *= (1-.49*flex)[:,None]


def finish(name,q):
    if name in ('lily','fern','flower','toadstool'):
        understory(name,q)
    elif name in NATURE:
        terrain(name,q)
    elif name in HUTS:
        huts(name,q)
    else:
        gear(name,q)


def woodpile(name,q):
    """Cut facets into selected rounds. Retain the two bearing points of a split log."""
    x,y,z = q.o.T
    for g in welded(q.o,q.t):
        lo,hi = q.o[g].min(0),q.o[g].max(0)
        dx,dy,dz = hi-lo
        mid = (hi+lo)/2
        if dx>.45 or dy>.44 or dz<.35 or not q.chart('end')[g].any():
            continue
        s = np.sin(mid[0]*41+mid[1]*15)
        t = np.cos(mid[0]*31-mid[1]*8)
        q.p[g,2] += (.068*s+.034*t) * (.66+.34*span(z[g]))
        face = g[q.chart('end')[g]]
        q.uv[face] += np.array([s*3.2,t*3.7])/[1024,512]
        q.rgb[face] *= (.78+.17*t)*np.array([.98,1,1.02])
        if name=='cordwood':
            if abs(mid[0])<.83 and mid[1]<.56:
                q.rgb[face] *= [.75,.77,.8]
                q.uv[face] = [.4375,.875]+(q.uv[face]-[.4375,.875])*1.09
            q.uv[face] = np.clip(q.uv[face], [388/1024,388/512], [508/1024,508/512])
            continue
        if t<-.19 or s>.6:
            # A plane aligned halfway between two bark ridges shows the pale
            # split while leaving uncut half-rounds on neighbouring shelves.
            axis = unit(np.array([.79 if s>0 else -.74,t*.83,0]))
            rel = (q.o[g]-mid)@axis
            reach = .094*dx
            q.p[g] -= (np.maximum(rel-reach,0)*.86)[:,None]*axis
            cut = g[(rel>reach)&q.chart("bark","log0","log1")[g]]
            q.rgb[cut] *= [1.24,1.22,1.13]


def canvas(name,q):
    x,y,z = q.o.T
    if name=='dome':
        body = q.chart('olive')
        a = np.arctan2(z,x)
        pull = np.cos(4*a)
        hem = 1-smooth(y/.92)
        q.p[body,1] -= (.079*hem*(1-pull)*.5)[body]*smooth(y[body]/.22)
        pressure = (.037*pull-.032*np.sin(8*a))*smooth(y/.38)*(1-smooth(y/1.55))
        q.p[body,0] += pressure[body]*x[body]
        q.p[body,2] += pressure[body]*z[body]
        q.rgb[body] *= (1+.068*pull[body]*hem[body])[:,None]
        q.rgb[q.chart("rust")] *= (.76+.28*smooth(y[q.chart('rust')]/.60))[:,None]
    elif name=='tent':
        free = 1-smooth(np.abs(z)/1.78)
        wall = 1-smooth(y/2.13)
        q.p[:,1] += free*(.04-.094*wall)
        q.p[:,0] -= x*free*(.025+.03*wall)
        for g in welded(q.o,q.t):
            if len(g)==5 and 1.62<abs(z[g].mean())<1.74 and y[g].max()>1.36:
                fold = 1-span(y[g])
                q.p[g,0] += .101*np.sign(x[g].mean())*fold
                q.p[g,2] += .069*np.sign(z[g].mean())*fold
                q.rgb[g] *= [1.09,1.04,.95]
        q.rgb *= (.81+.21*smooth(y/.40))[:,None]
    else:
        free = 1-smooth(np.abs(x)/2.3)
        fly = (y>1.30)&(z>1.90)
        canvas = (y>1.49)&(y<3)
        q.p[canvas,1] -= (.106*free*(1-.37*smooth(y/2.91)))[canvas]
        q.p[fly,1] += .036*np.cos(4.2*x[fly])-.045
        q.p[fly,2] -= .078*free[fly]
        q.rgb[fly] *= [1.08,1.06,.96]
        pipe = (np.abs(x-1.30)<.16)&(np.abs(z+.91)<.16)&(y>2.05)
        foot = pipe&(y<2.49)
        q.p[foot,0] += .86*(x[foot]-1.3)
        q.p[foot,2] += .86*(z[foot]+.91)
        q.p[foot,1] += .115
        q.rgb[foot] *= 1.44
        q.rgb[canvas&~pipe] *= [1.05,1.04,.98]


def gear(name,q):
    if name in ('cordwood','firewood'):
        return woodpile(name,q)
    if name in ('tent','dome','walltent'):
        return canvas(name,q)
    p,n,rgb = q.p,q.n,q.rgb
    x,y,z = q.o.T
    if name=='barrel':
        taper = (1-.089*((y-.55)/.56)**2)
        p[:,0] *= taper
        p[:,2] *= taper
        lid = (y>1.075)&(np.hypot(x,z)<.30)
        p[lid,1] -= .032
        # The original deck chart painted a black line over every stave edge.
        # Give the broad stave faces one continuous strip of tight-grain cedar.
        for g in q.groups:
            if np.ptp(y[g])>.32 and q.chart('deck','beam')[g].any():
                s = np.arctan2(z[g],x[g])
                u = span(np.unwrap(s))
                q.project(g,'silver',np.column_stack((1-span(y[g]),.26+.215*u)))
                rgb[g] *= [1.03,.91,.81]
        rgb[~q.chart('steel')] *= [.92,.96,1.06]
    elif name in ('bench','table'):
        rgb *= [.79,.92,1.12]
        if name=='bench':
            lip = (z>.21)&(x*x> .94)&(y>.49)&(y<.59)
            p[lip,1] -= .011
            n[lip] = unit(n[lip]+[0,.32,.64])
            rgb[(y>.48)&(y<.60)] *= [.92,.96,1.10]
        else:
            top = y>.72
            rgb[top] *= (.91+.11*smooth((np.abs(x[top])-.81)/.24))[:,None]
            rgb[top] = .79*rgb[top]+.21*np.mean(rgb[top],axis=1,keepdims=True)
        for g in welded(q.o,q.t):
            dx,dy,dz = np.ptp(q.o[g],axis=0)
            if dx<.13 and dy<.13 and dz>.39:
                p[g,1] += .09*span(z[g]) if name=='bench' else .014
                k = g[np.abs(n[g,0])>.52]
                if len(k):
                    fitting(q,k,0,span(z[k]),1-span(y[k]))
                    rgb[k] = [226,222,212]
    elif name in ('dock','bridge'):
        for g in welded(q.o,q.t):
            lo,hi = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = hi-lo
            mx,my,mz = (lo+hi)/2
            if name=='dock':
                if dz>2 and dy<.11 and my<1.01:
                    p[g,2] += .033*np.sin(21*mx)+.016*np.cos(34*mx)*np.sign(z[g])
                    rgb[g] *= .94+.073*np.cos(18*mx)
                if dx>2.8 and dy>.12:
                    p[g,1] -= .048*(1-span(y[g]))
                    rgb[g] *= 1.17
                if dy>1.02 and dx<.26:
                    rgb[g] *= (1-(1-smooth(y[g]/.53))[:,None]*[.37,.28,.32])
            else:
                if dx>6 and hi[1]<.41:
                    p[g,1] += .064*span(y[g])
                    p[g,2] += np.sign(mz)*.164 if abs(mz)>.76 else 0
                    rgb[g] *= [1.16,1.10,1.04]
                elif dy>.92 and dx<.25:
                    p[g,1] -= .196*(1-span(y[g]))
                    rgb[g] *= 1.07
        if name=='bridge':
            rgb *= (1-.26*smooth((np.abs(x)-2.42)/.86))[:,None]
    elif name=='cooler':
        seam = (y>.386)&(y<.423)&(np.abs(x)<.47)
        rgb[seam] *= [.56,.58,.61]
        clasp = (np.abs(x)<.11)&(z>.22)&(y>.30)&(y<.43)
        p[clasp,2] -= .022
        rgb[clasp] *= 1.27
        edge = (y>.43)&(np.abs(x)>.38)&(np.abs(z)>.21)
        rgb[edge] *= [.92,.87,.83]
    elif name=='fence':
        for g in welded(q.o,q.t):
            dx,dy,dz = np.ptp(q.o[g],axis=0)
            mx = x[g].mean()
            if dx>2.0 and dy<.25:
                p[g,2] += .094
                p[g,1] += .04*span(y[g])
                rgb[g] *= .77
            elif dx<.22 and dy>.9 and abs(mx)<1.1:
                point = smooth((y[g]-.93)/.21)
                cut = np.sin(mx*29)
                p[g,0] += point*(.048*cut+.43*(z[g]-.074))
                p[g,1] += point*(.071*np.sin(mx*17)-.035-.61*(z[g]-.074))
                p[g,2] -= .009
                rgb[g] *= .93+.08*cut
                for face in q.groups:
                    if (face[0] in g and np.ptp(y[face])>.75 and
                            np.abs(n[face,2].mean())>.7):
                        # Map only complete vertical faces. The separate pointed
                        # cap must never interpolate through unrelated swatches.
                        fitting(q,face,1,.415+.55*span(y[face]),span(x[face]))
    elif name=='kiosk':
        panel = (y>.91)&(y<2.11)&(np.abs(x)<.76)&(z>.073)
        p[panel,2] -= .014
        post = (np.abs(x)>.72)&(y<2.36)&(z>.01)
        p[post,2] += .061
        rgb[post] *= [.82,.81,.76]
        low = (y>.74)&(y<1.16)
        rgb[low] *= (.76+.17*smooth((y[low]-.76)/.35))[:,None]
    elif name=='lantern':
        cage = (z<-.33)&(y>2.4)&(y<2.885)
        p[cage,1] -= .115
        hook = (z<-.46)&(y>2.76)&(np.abs(x-.015)<.021)
        p[hook,1] = y[hook]-.117*(1-smooth((y[hook]-2.78)/.16))
        p[hook,0] += .42*(x[hook]-.015)
        rgb[hook] *= 1.34
        glass = q.chart('white')&cage
        rgb[glass] *= [1.16,1.12,.94]
        rgb[y<.39] *= [.71,.76,.68]
    elif name=='lights':
        cable = q.chart('steel')
        p[cable,2] *= 1.55
        center = 2.95+.55*(x/2.6)**2
        p[cable,1] += .34*(y[cable]-center[cable])
        rgb[cable] *= 1.45
        for g in welded(q.o,q.t):
            if np.ptp(y[g])<.27 and y[g].min()>2.50:
                mx = x[g].mean()
                pivot = y[g].max()
                p[g,0] += (.21*np.sin(mx*4)+.105*mx)*(pivot-y[g])
                p[g,1] += 2.95+.55*(mx/2.6)**2-pivot+.011
                rgb[g] *= 1+.085*np.cos(mx*5)
    elif name=='rack':
        for g in welded(q.o,q.t):
            dx,dy,dz = np.ptp(q.o[g],axis=0)
            if dx>3 and y[g].min()>2:
                p[g,0] *= 1.195
                p[g,1] -= .074
                p[g,2] += .075*np.sign(z[g].mean())-.05*(z[g]-z[g].mean())
                rgb[g] *= .96
            elif dy>1.8 and dx<.3:
                p[g,1] += .097*span(y[g])
                rgb[g] *= (1-.32*smooth((y[g]-1.8)/.22))[:,None]
    elif name=='sign':
        for g in welded(q.o,q.t):
            if np.ptp(x[g])<.32 or y[g].min()<.99:
                continue
            across = unit(np.array([x[g].mean()+.26,0,z[g].mean()-.19]))
            run = span(q.o[g]@across)
            p[g,1] += .037*run-.028
            for face in q.groups:
                if not np.isin(face[0],g) or np.ptp(y[face])<.13:
                    continue
                s = (q.o[face]@across-(q.o[g]@across).min())/max(.01,np.ptp(q.o[g]@across))
                fitting(q,face,1,.55*s,1-span(y[face]))
                rgb[face] = [227,193,135]
            tip = g[run>.84]
            rgb[tip] *= [.82,.86,.90]
    elif name=='tripod':
        for g in welded(q.o,q.t):
            dx,dy,dz = np.ptp(q.o[g],axis=0)
            if dx<.06 and dz<.06 and dy>.49:
                p[g,0] += .68*(x[g]-x[g].mean())
                p[g,2] += .68*(z[g]-z[g].mean())
                fitting(q,g,3,span(y[g]),span(x[g]+z[g]))
                rgb[g] = [245,231,214]
            elif y[g].min()>1.51:
                fitting(q,g,2,span(y[g]),span(x[g]))
                rgb[g] = [224,198,167]
            elif dy>1.38:
                p[g,1] -= .04*(1-span(y[g]))
                rgb[g] *= (.67+.34*smooth(y[g]/.58))[:,None]
            elif .50<y[g].min()<.94:
                q.project(g,'steel',np.column_stack((span(x[g]),span(y[g]))))
                rgb[g] *= [.89,.92,.94]
    elif name=='well':
        for g in welded(q.o,q.t):
            dx,dy,dz = np.ptp(q.o[g],axis=0)
            if dx>1.8 and dy<.23 and 1.4<y[g].min()<1.75:
                fitting(q,g,2,span(x[g]),span(y[g]))
                rgb[g] = [229,206,168]
            elif x[g].min()>.90 and 1.32<y[g].min()<1.67 and dx<.36:
                p[g,0] += .115*span(x[g])
                p[g,2] -= .056*span(x[g])
                rgb[g] *= 1.26
            elif q.chart('pane')[g].any():
                p[g,1] -= .115
                rgb[g] *= .70
            elif q.chart('block')[g].any():
                inside = 1-smooth((np.hypot(x[g],z[g])-.62)/.32)
                rgb[g] *= (1-.33*inside)[:,None]
                p[g,1] -= .052*smooth((y[g]-.55)/.35)


def huts(name,q):
    p,n,rgb = q.p,q.n,q.rgb
    x,y,z = q.o.T
    groups = welded(q.o,q.t)
    beam, deck, roof = q.chart('beam','silver'),q.chart('deck'),q.chart('metal')
    base = q.chart('block','fieldstone','rock')
    # Replace only fully separate, downward-facing foundation closures.
    # Above-ground sides, sill and floor retain their original winding.
    donors = sorted([g for g in q.groups if len(g)==4 and q.n[g,1].mean()<-.85 and
                     y[g].max()<.04], key=lambda g:y[g].max())
    def strip(start,end,w,normal=(0,0,1),material='wood',tint=(229,222,206)):
        if not donors:
            return
        g = donors.pop(0)
        rows = np.where(np.isin(q.t[:,0],g))[0]
        assert len(rows)==2
        start,end = np.array(start),np.array(end)
        length = unit(end-start)
        width = unit(np.cross(normal,length))
        normal = unit(np.cross(length,width))
        off = w*.5*width
        p[g] = [start-off,end-off,end+off,start+off]
        q.t[rows] = g[[[0,1,2],[0,2,3]]]
        q.fittings.append((g,normal))
        rgb[g] = tint
        s,t = np.array([0,1,1,0]),np.array([1,1,0,0])
        if material=='wood':
            fitting(q,g,0,s,t)
        else:
            q.project(g,material,np.column_stack((s,.17+.47*t)))

    if name=='aframe':
        # Bring the end-grain fascia past the standing seam without changing the pitch.
        verge = (z>3.66)&(z<4.04)&(beam|deck)&(y>1.0)
        p[verge,2] += .062
        rgb[verge] *= [1.14,1.12,1.06]
        rgb[roof] *= [.88,.87,.93]
        for sx in (-1,1):
            strip((sx*2.24,.96,4.084),(sx*.04,8.84,4.084),.146)
        floor = (y>.82)&(y<1.01)&(z>3.2)&~base
        p[floor,1] -= .05
        rgb[floor] *= [.78,.86,.95]
    elif name=='hiproof':
        # The four angled bevels already follow the hip intersections. Lift
        # those returns above the plane, then carry a metal cap over the fold.
        edge = roof & (np.abs(x)>2.3)&(y>2.39)
        rgb[edge] *= [.87,.84,.88]
        for sz in (1,-1):
            for sx in (-1,1):
                strip((2.422*sx,6.333,-.088),(4.858*sx,2.663,2.46*sz-.088),
                      .137,(.72*sx,1,.72*sz),'steel',(178,210,193))
        # Step flashing along the two visible faces of the masonry.
        strip((2.98,5.40,-.463),(3.81,4.27,-.463),.17,(0,0,1),'steel')
        strip((3.824,4.25,-.47),(3.824,4.25,-1.30),.17,(1,0,0),'steel')
        skirt = (y>.24)&(y<.56)&~base
        rgb[skirt] *= [.80,.83,.82]
    elif name in ('porch','ranger','logcabin'):
        limits = {'porch':(-4.30,4.30,4.12,3.91,3.32),
                  'ranger':(-3.60,3.60,2.60,2.40,3.32),
                  'logcabin':(-4.16,3.24,4.19,3.99,3.42)}
        left,right,front,post,top = limits[name]
        sill = .198 if name=='ranger' else .209
        strip((left,sill,front+.014),(right,sill,front+.014),.186)
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mx,my,mz = (a+b)*.5
            if dx>5 and my<.34 and mz>1 and dy<.25 and a[1]>.08:
                p[g,1] -= .083*(1-span(y[g]))
                rgb[g] *= (.93+.084*np.sin(4*x[g]+z[g]*2.5))[:,None]
            elif abs(mz-post)<.20 and dy>2.6 and dx<.35:
                p[g,0] += (.23 if name=='ranger' else .125)*(x[g]-mx)
                p[g,2] += .17*(z[g]-mz)
                rgb[g] *= [1.20,1.12,1.05]
                strip((mx,top-.414,post+.132),(mx,top-.045,post+.132),.161)
            elif name=='logcabin' and mx>3.03 and mz<-.72 and base[g].any() and dx<2:
                # Maintain individual stone courses but ease the stack into the foot.
                p[g,1] -= .066*smooth(y[g]/.53)
                p[g,0] -= .06*(x[g]-3.79)*smooth(y[g]/1.3)
                rgb[g] *= (.85+.15*smooth(y[g]/2))[:,None]
        step = (y>=0)&(y<.46)&base&(z>front-.49)&(np.abs(x)<1.34)
        rgb[step] *= [1.17,1.15,1.13]
        if name=='logcabin':
            for xx in (-3.88,-2.28,1.34,2.95):
                strip((xx-.082,.091,front+.021),(xx+.082,.091,front+.021),.156,material='end')
            strip((-1.21,.381,1.891),(.29,.381,1.891),.122)
        else:
            # The return is already inset under the canopy. Lift its outer lip
            # together with the seam ends, leaving all post bearings fixed.
            eave = (y>2.64)&(y<4.35)&(z>front-.45)
            p[eave,1] += .116*smooth((z[eave]-front+.45)/.67)
            rgb[roof] *= [.89,.89,.91]
            if name=='ranger':
                strip((-.79,.379,1.48),(.79,.379,1.48),.126)
            else:
                strip((-4.02,3.204,4.041),(4.02,3.204,4.041),.158)
    elif name=='washhouse':
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mx,my,mz = (a+b)*.5
            if mz<1.41:
                continue
            if 1.92<dy<2.33 and dx<.155 and dz>.17:
                p[g,2] += .037
                rgb[g] *= [.65,.69,.72]
            elif 1.92<dy<2.33 and .85<dx<1.12:
                rgb[g] *= [1.12,1.08,1.03]
            elif 1.4<dx<1.62 and my<.5:
                rgb[g] *= [.71,.76,.71]
        for xx in (-3.3,-1.1,1.1,3.3):
            strip((xx-.56,.36,2.291),(xx+.56,.36,2.291),.134,tint=(170,177,155))
            strip((xx-.55,2.465,1.788),(xx+.55,2.465,1.788),.105)
    elif name=='outhouse':
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mx,my,mz = (a+b)*.5
            if mz<.97 or abs(mx)>.67:
                continue
            if dx<.12 and dy>1.82:
                p[g,2] += .036
                rgb[g] *= [.66,.71,.74]
            elif .88<dx<1.09 and dy>1.82:
                p[g,2] -= .018
                rgb[g] *= [1.09,1.05,1]
            elif dx<.13 and 1.1<my<1.3:
                p[g] += .56*(q.o[g]-[mx,my,mz])
                q.project(g,'steel',np.column_stack((span(x[g]),span(y[g]))))
                rgb[g] = [253,236,207]
        strip((-.595,.124,1.268),(.595,.124,1.268),.218)
        rgb[(y<.34)&base] *= [.85,.88,.82]
    elif name=='leanto':
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mx,my,mz = (a+b)*.5
            if dz>2.6 and dx<.52 and my>.22:
                p[g,1] -= .076*smooth((np.abs(z[g])-1.20)/.29)*span(y[g])
                rgb[g] *= [1.03,.99,.97]
            elif dz>1.8 and dx<.17 and .30<my<.62:
                p[g,1] -= .062*(1-span(y[g]))
                rgb[g] *= 1.19
        rgb[q.chart('end')] *= [.69,.73,.76]
        strip((-1.64,.377,1.054),(1.64,.377,1.054),.14)
        for xx in (-1.7,1.7):
            strip((xx,1.87,1.37),(xx,2.32,1.37),.139)
    elif name=='lookout':
        # Open up the cabin's glazed strip; move the shaded roof as a unit.
        p[:,1] += .204*smooth((y-9.99)/.87)
        rgb[q.chart('pane')] *= [1.24,1.18,1.13]
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mx,my,mz = (a+b)*.5
            if abs(mx)<.63 and dx<1.13 and my<8.8 and mz>.83 and a[1]>.04:
                p[g,2] += .125
                rgb[g] *= 1.26
            elif dy>7 and abs(mx)>1.4 and abs(mz)>1.4:
                p[g,1] += .19*span(y[g])
                rgb[g] *= [1.15,1.10,1.05]
            elif 2.38<dy<3.1 and max(dz,dx)>3:
                p[g,0] += .023*(x[g]-mx)
                p[g,2] += .023*(z[g]-mz)
                rgb[g] *= 1.12
        for sign in (-1,1):
            strip((sign*1.78,9.97,1.906),(sign*1.78,11.43,1.906),.128)
    elif name=='woodshed':
        woodpile(name,q)
        for g in groups:
            a,b = q.o[g].min(0),q.o[g].max(0)
            dx,dy,dz = b-a
            mid = (a+b)*.5
            if dz>1.1 and dx<.40 and dy<.44:
                p[g,2] += .19*np.cos(5*mid[1]+13*mid[0])+.134
                p[g,1] += .028*np.sin(14*mid[0])
                rgb[g] *= .91+.115*np.cos(mid[0]*17+mid[1]*11)
        for xx in (-1.16,1.16):
            strip((xx-1.04,.186,1.203),(xx+1.04,.186,1.203),.142)
