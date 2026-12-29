"""Bake enamel, scraped fittings and hardware from original procedural layers."""
import sys
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from layout import ENAMEL, METAL, TMP, SIZES, UNITS

FONT = "/usr/share/fonts/TTF/Inconsolata-CondensedMedium.ttf"
TMP.mkdir(parents=True, exist_ok=True)
u = random.uniform


def field(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[0:h, 0:w].astype('f')
    x /= w - 1
    y /= h - 1


def noise(nx, ny):
    f = rng.standard_normal((int(ny),int(nx)), dtype='f')
    return np.asarray(Image.fromarray(f).resize((W,H), Image.Resampling.BICUBIC))


def clip(a):
    return np.clip(a,0,1)


def rgb(colour, k):
    return np.float32(colour) * k[..., None]


def mix(a,b,k):
    return a + (np.float32(b)-a) * clip(k)[...,None]


def image(a):
    return Image.fromarray(np.clip(a,0,255).astype('uint8'))


def stamp(mask, title, bounds, ink=240):
    font = ImageFont.truetype(FONT, 96)
    page = Image.new("L",(1024,128))
    ImageDraw.Draw(page).text((2,1), title, font=font, fill=ink)
    a,b,w,h = map(int,bounds)
    page = page.crop(page.getbbox()).resize((w,h), Image.Resampling.LANCZOS)
    mask.paste(page,(a,b))


def stencil(data, tile, code, grain):
    ink = Image.new('L', (W,H))
    a,b,w,h = {
        'wall': (.594,.078,.237,.073), 'opposite': (.594,.078,.237,.073),
        'door': (.644,.085,.169,.032), 'fixed': (.544,.067,.395,.057),
    }[tile]
    stamp(ink, code, (a*W,b*H,w*W,h*H), 248)
    stamp(ink, '22G1', ((a+w*.75)*W,(b+h*1.52)*H,w*.275*W,h*.83*H), 248)
    fade = (.98+.10*grain+.084*noise(W//5,H//5))
    return mix(data,(240,228,200),np.asarray(ink).astype('f')/255*fade)


def wear(data, n, r, dust, kind, number):
    # Brittle chipped shoulders with a rubbed primer edge, brown core and a
    # short gravity-aligned oxide trail. Use different wear on both walls.
    chips = Image.new("L", (W,H))
    drawn = ImageDraw.Draw(chips)
    streaks = Image.new("L", (W,H))
    line = ImageDraw.Draw(streaks)
    for i in range(n):
        xx,yy = u(0,W), u(0,H)
        if kind in ("wall","opposite","fixed"):
            if i%3 == 0:
                count = 13 if kind != "fixed" else 5
                xx=(random.randrange(count)+random.choice((.32,.68))+u(-.02,.02))*W/count
            if i%4==0:
                yy=H*(1-u(0,.13)**1.2)
        elif kind in ("rail","post","strap","jamb","sill","hinge","casting","socket","door"):
            if i%2==0 or (kind=="door" and number=='049' and i%4):
                xx = random.choice((u(0,.07), u(.93,1)))*W
        radius = .35+r*u(0,1)**3.3
        if kind in ("wall","opposite","fixed"):
            if i in (14,33,50,107):
                radius = r*u(1.53,2.54)
        rx,ry = radius*u(.48,1.1),radius*u(.8,1.7)
        if i%12==1:
            rx,ry = rx*2.8,ry*.32
        for j in range(4):
            a,b=xx+u(-1,1)*rx,yy+u(-1,1)*ry
            drawn.ellipse((a-rx*.58,b-ry*.54,a+rx*.58,b+ry*.54),fill=int(u(154,252)))
        if i%3 == 0 and H>280:
            run = int(u(.015,.14)*H)
            for step in range(run):
                f = step/run
                line.line((xx-1,yy+step,xx+1,yy+step), fill=int(124*(1-f)**2))
        if i%10==1 and W>500:
            sx,sy = u(-.034,.034)*W,u(-.024,.024)*H
            drawn.line([(xx,yy),(xx+sx*.51,yy+sy*.58),(xx+sx,yy+sy)],fill=int(u(94,190)))
    rust = (69,48,34) if number != '049' else (61,49,40)
    data=mix(data,rust,np.asarray(streaks.filter(ImageFilter.GaussianBlur(1.5)))/245)
    body = np.asarray(chips.filter(ImageFilter.GaussianBlur(.55))).astype('f')/255
    abrasion = body*(1+.24*noise(W//2,H//2)+dust*.12)
    data=mix(data,(172,147,110),clip(abrasion*1.8)*.83)
    data=mix(data,rgb(rust,1+.24*dust),clip((abrasion-.32)*3.9))
    return data


def enamel(tile, number):
    _,code,base,top = UNITS[number]
    colour = np.float32(base)
    fine = noise(W,H)
    flake = noise(max(3,W//4),max(3,H//4))
    cloud = noise(max(3,W//90),max(4,H//75))
    rough = noise(max(4,W//17),max(4,H//18))
    flow = noise(max(4,W//9),max(2,H//280))
    f = 1 + .029*cloud+.021*rough+.026*flake+.049*fine+.022*flow
    border = np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
    gain = 1 - .44*np.exp(-border/2.5)+.25*np.exp(-((border-3.7)/1.4)**2)
    count,radius = int(W*H/2500), 1.8
    if tile in ('wall','opposite','fixed','door'):
        if tile == 'door':
            # Thicker coating on the inside of the double-door recess.
            colour = np.float32({'047': (64,87,112), '048':(55,88,58), '049':(129,62,54)}[number])
            # Swept gasket shadows and welds under each horizontal brace.
            for pos in (.280,.786):
                f -= .36*np.exp(-((y-pos-.022)/.017)**2)
            for pos in (.15,.389,.611,.85):
                f -= .29*np.exp(-((x-pos)/.018)**2)
            seam = abs(x-.5)
            f -= .39*np.exp(-seam*75)
            f -= .24*np.exp(-((y-.052)/.002)**2)
            f += .14*np.exp(-((y-.054)/.002)**2)
        else:
            pitch=5 if tile=='fixed' else 13
            t = (x*pitch)%1
            # The main relief is physical. Only minute fold fatigue, welds,
            # silty deposits and ambient contact are baked into the enamel.
            q = np.minimum(abs(t-.32),abs(t-.68))*W/pitch
            f += .134*np.exp(-q/2.5)
            # Soft rolled shoulders above the recessed webs. Restrict the
            # glint to the very edge and let the real wall normals do the rest.
            f += .058*clip((.195-abs(t-.5))/.055)
            f -= .12*clip((.224-np.minimum(t,1-t))/.12)
            f -= .048*np.exp(-((np.minimum(t,1-t)-.154)/.032)**2)
            f += .028*np.exp(-((np.minimum(t,1-t)-.327)/.018)**2)
            worn = clip(fine+.55*flake-1.05)*np.exp(-q/2)
            f += (.40 if number=='048' else .74)*worn
            f -= .062*np.exp(-np.minimum(t,1-t)*9)
            f -= .14*np.exp(-np.minimum(x,1-x)*65)
            if tile=='fixed':
                colour *= (1.03,1.01,1.01)
        f += .052*np.exp(-y*4)
        f -= .36*np.exp(-y*25)+.29*np.exp(-(1-y)*36)
        data = rgb(colour, f*gain)
        if tile=='door' and number=='049':
            distance=np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
            rub=clip(.7*flake+.45*fine+.28*rough-.68)*np.exp(-distance/18)
            data=mix(data,(179,137,99),rub)
        mud = clip(y-.76+.035*rough+.015*cloud+.036*flow)*3
        data = mix(data,(78,55,38),mud*clip(.23+.17*fine+.21*flake))
        data = stencil(data,tile,code,fine)
        count = int(W*H/1e6 * {'047':270,'048':113,'049':144}[number])
        radius = {'047':6.4,'048':3.7,'049':3.3}[number]
    elif tile=='roof':
        phase = x*9%1
        f -= .15*np.exp(-np.minimum(phase,1-phase)*10)
        f += .027*noise(W//4,3)
        f += .12*np.exp(-((np.minimum(phase,1-phase)-.25)/.013)**2)
        f -= .16*np.exp(-border/16)
        data = rgb(top,f*gain)
        count,radius=120,2.2
    else:
        mult={'post':.89,'jamb':.96,'casting':.94,'socket':.94,'strap':1.15,
              'hinge':1.12,'rail':.91,'sill':.91,'slot':1.15,'vent':.8,'fold':.96}
        f += .030*flow+.035*fine+.030*flake
        data = rgb(colour*mult[tile],f*gain)
        lip = clip(.4+.3*flake+.12*rough+.23*fine)*np.exp(-((border-2.6)/1.9)**2)
        data = mix(data,(176,147,110),lip*.91)
        count = int(W*H/(590 if tile=='jamb' else 1350))
        if number=='049' and tile in ('jamb','sill','hinge','casting','socket','slot'):
            count *= 2
            radius *= 1.5
            data=mix(data,(175,146,121),clip(.55+.35*flake+.29*fine)*np.exp(-border/6))
    data = wear(data, count, radius, fine, tile, number)
    if tile == "slot":
        d=((abs(x-.5)/.32)**3.15+(abs(y-.5)/.233)**3.15)**.317
        rubbed=clip((1.25-d)*5)*clip(.85+.17*flake+.14*fine)
        data=mix(data,(180,146,111),rubbed)
        data=mix(data,(42,30,25),clip((1.02-d)*40))
    if tile == "socket":
        d = ((abs(x-.5)/.208)**2.65+(abs(y-.5)/.306)**2.65)**.38
        data = mix(data,(171,144,114),clip((1.115-d)*18)*clip(.75+.18*fine))
        data = mix(data,(38,28,23),clip((1.043-d)*28))
        data = mix(data,(9,10,11),clip((.94-d)*24))
    if tile == "vent":
        for y0 in [.10,.34,.58,.82]:
            data *= (1-.79*clip((y-y0)*110)*clip((y0+.145-y)*70)*clip((.454-abs(x-.5))*50))[...,None]
            data += rgb(colour,.46*np.exp(-((y-y0+.015)/.019)**2))
    if tile=='hinge':
        data *= (1-.52*clip((.147-abs(x-.5))*50))[...,None]
        data = mix(data,rgb((155,141,122),.87+.22*np.cos((x-.477)*27)+.13*fine),clip((.112-abs(x-.5))*100))
    return image(data)


def fastener(draw,cx,cy,r):
    for offset,mul,col in ((2,1.15,(37,26,18)), (0,1,(99,62,32)),(-.4,.8,(161,122,78)),(0,.67,(56,40,26)),(-1,.57,(116,80,47))):
        R=r*mul
        draw.regular_polygon((cx,cy+offset,R),6,rotation=17,fill=col)
    draw.line((cx-r*.38,cy-r*.41,cx+r*.47,cy-r*.48), fill=(207,174,128),width=max(1,int(r*.09)))


# Coating colours are calibrated separately for the tube, forged metal and
# dark oxide below the bolt heads. Rust contacts belong at the joint and
# under the fasteners, with the centre of each moving surface polished.
FINISH = {
    "047": ((225,214,190),(192,178,155),(70,55,41)),
    "048": ((209,206,184),(177,170,146),(63,53,37)),
    "049": ((218,197,175),(195,173,155),(90,64,49)),
}


def hardware(name):
    tile,number = (name[:-3],name[-3:]) if name[-3:] in FINISH else (name,'047')
    tube,metal,rust = FINISH[number]
    edge = np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
    fine = noise(W,H)
    oxide = noise(max(3,W//5),max(3,H//6))
    cloud = noise(max(3,W//16),max(3,H//19))
    f = .99+.072*fine+.067*oxide+.055*cloud
    if tile!='zinc':
        f *= 1-.63*np.exp(-edge/2.3)+.12*np.exp(-((edge-3.5)/1.55)**2)
    base={'zinc':tube, 'black':(36,33,32), 'shadow':(32,26,21), 'bore':(7,7,6),
          'oxide':(95,77,59),'plate':(159,148,132)}.get(tile,metal)
    gap=abs(x-.5)
    if tile=='zinc':
        # Seam at +X lies in full view. Use a periodic wrap so the cylinder
        # reads as a single gradual roll and retains a soft glint off-centre.
        angle = x*2*np.pi
        level,peak = {'047':(.669,1.085), '048':(.687,1.057), '049':(.752,1.074)}[number]
        f *= level+(peak-level)*np.exp(-((np.sin(angle)-.39)/.486)**2)-.115*(1-np.cos(angle))
        # Abrasion and short ferrous stains where stop collars grip the bar.
        contact=np.minimum.reduce([abs(y-z) for z in (.076,.584,.924)])
        f *= 1-.38*np.exp(-((contact-.024)/.007)**2)
    if tile in ('keeper','saddle','sleeve'):
        # The near tier has a modeled bow. The other tiers use the same
        # roll over the guide plate, with oxidized cheeks under the bolts.
        u=x if tile=='sleeve' else .5+(x-.5)/(.503 if tile=='keeper' else .525)
        bow = clip(1.10-.55*abs(u-.615)-.16*np.exp(-((u-.05)/.18)**2))
        cheek = (.36 if tile=='keeper' else .41)+.105*cloud+.07*fine
        if number=='049':
            cheek+=.083
        if tile=='keeper':
            bow *= .962 if number!='049' else 1.016
            cheek *= {'047':.957,'048':.905,'049':.871}[number]
        else:
            bow *= {'047':1.036,'048':1.04,'049':1.063}[number]
            if tile=='sleeve':
                # The modeled outer bow has its own occlusion under the lip.
                bow += .12*clip((abs(u-.5)-.21)*5)
        f *= cheek+(bow-cheek)*clip((.55-abs(u-.5))*21)
        f += .14*np.exp(-((abs(u-.5)-.47)/.025)**2)
        f += .17*np.exp(-((y-.06)/.03)**2)
        f *= 1-.24*np.exp(-((y-.95)/.05)**2)
    if tile in ('keeper','saddle','pivot','catch','sleeve'):
        f *= 1-.83*clip((.182-np.minimum(x,1-x)-np.minimum(y,1-y))*20)
    if tile in ('catch','pivot'):
        f *= .91-.19*y+.072*np.sin((x-.23)*np.pi*2)
    if tile=='lever':
        f *= .71+.25*np.sin(y*3.65)
    data=rgb(base,f)
    if tile not in ('black','bore','shadow'):
        data=mix(data,(116,69,30),clip((oxide+fine*.47-1.5)*(.33 if tile=='zinc' else .78)))
    if tile=='zinc':
        bloom=clip(.46+.29*oxide+.19*fine+.19*cloud)*np.exp(-((contact-.025)/.013)**2)
        data=mix(data,rust,bloom)
    if tile in ('saddle','keeper','sleeve','catch','pivot'):
        # Water collects on the shoulder under the zinc clamp. Interrupt the
        # oxide blooms with granulation so they never form an orange stripe.
        bloom=clip(.29+.35*oxide+.17*cloud+.15*fine)
        rim=np.exp(-np.minimum(y,1-y)*10)
        if tile in ('saddle','keeper'):
            d=np.hypot((gap-.372)*W,(y-.5)*H)
            rim+=np.exp(-((d-10)/5)**2)
        data=mix(data,rust,clip(rim*bloom*1.25))
        data=mix(data,rgb((133,77,38),.94+.19*oxide),clip(.57*oxide+.19*fine+.27*cloud-.68)*np.exp(-((x-.515)/.092)**2))
    im=image(data)
    dr=ImageDraw.Draw(im)
    if tile=='plate':
        dr.rectangle((7,7,W-8,H-8),outline=(60,54,47),width=2)
        dr.text((22,13),'CSC    22G1',font=ImageFont.truetype(FONT,23),fill=(47,43,38))
        for row in range(11):
            h=42+12*row
            dr.line((10,h,153,h),fill=(71,66,56))
            dr.line((94,h,94,h+12),fill=(71,66,56))
            dr.text((19,h),["APPROVAL","TARE","MAX GROSS","PAYLOAD","STACK","LIFT","CUBE","TYPE","YEAR","CLASS","SERIES"][row],font=ImageFont.truetype(FONT,11),fill=(49,40,33))
            dr.text((102,h),str(random.randrange(2100,31000)),font=ImageFont.truetype(FONT,11),fill=(49,40,33))
        for a in (12,W-13):
            for b in (12,H-13):fastener(dr,a,b,7)
    if tile in ('keeper','saddle'):
        for a in (.128,.872):
            fastener(dr,W*a,H*.50,W*.090)
    if tile=='pivot':
        fastener(dr,W*.5,H*.48,W*.106)
    if tile=='catch':
        for b in (.18,.81):fastener(dr,W*.5,H*b,W*.158)

    return im


def bake(name,tiles,number):
    global rng
    seed = 1986 + (int(number) if number else 0)
    random.seed(seed)
    rng=np.random.default_rng(seed)
    atlas=Image.new("RGB",SIZES[int(not number)],(57,59,61))
    for tile,(a,b,w,h) in tiles.items():
        field(*((164,196) if tile=='plate' else (w,h)))
        im=enamel(tile,number) if number else hardware(tile)
        if tile=='plate':
            im=im.resize((w,h),Image.Resampling.LANCZOS)
        atlas.paste(Image.fromarray(np.pad(np.asarray(im),((5,5),(5,5),(0,0)),mode="edge")),(a-5,b-5))
    atlas.save(TMP/(name+'.jpg'),quality=89,subsampling=0,optimize=True)


if __name__ == "__main__":
    bake("hardware",METAL,None)
    for key in sys.argv[1:] or UNITS:
        bake(key,ENAMEL,key)
