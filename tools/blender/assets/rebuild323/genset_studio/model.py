"""Sheet-metal enclosure in metres. Local X runs along the front."""
features.update({'Blade':(.53,.075),'Shell':(.61,.03),'Rail':(.61,.04),'Doors':(.56,.035),
                 'Zinc':(.52,.25),'Plate':(.62,.28),'Black':(.72,.17),'Skid':(.79,.19),
                 'Display':(.32,.09),'Hinge':(.52,.22),'Latch':(.51,.26)})
for k in 'Shell Doors Rail Blade Skid Black Zinc Screen Plate Seal Face Display Green Amber Ivory Hinge Latch Grip'.split():
    palette[k] = ('000000','steel')

def slab(w,d,rings,m,top=True,bottom=False):
    last = None
    for z,inset,c in rings:
        row = [V((x,y,z)) for x,y in cross_section(w-inset*2,d-inset*2,c)]
        if last is None:
            if bottom: face(row[::-1],m)
        else:
            for i in range(len(row)):
                face([last[i-1],last[i],row[i],row[i-1]],m,uv=FULL if (row[i]-row[i-1]).length>.3 else None)
        last = row
    if top:
        face(row,m,uv=[(p.x/w+.5,p.y/d+.5) for p in row])

def plate(c,u,w,h,d,m,cut=0,edge=None,mirror=False):
    normal = u.cross(Z)
    c = V(c)
    loop = cross_section(w,h,cut)
    pts = [c+u*a+Z*b for a,b in loop]
    if d: skin([p-normal*d for p in pts],pts,edge or m)
    face(pts,m,uv=[(.5+(.5 if not mirror else -.5)*a/(w*.503),.5+b/(h*1.005)) for a,b in loop])

def stack(x,y,path,m,n):
    prev = None
    for z,r in path:
        ring = [V((x+r*cos(tau*i/n),y+r*sin(tau*i/n),z)) for i in range(n)]
        if prev: skin(prev,ring,m)
        prev=ring
    face(ring,m)

def bolt(c,u,r,m='Zinc',depth=.005):
    c = V(c)
    n = u.cross(Z)
    ring = [c + r*(u*cos(i*tau/6)+Z*sin(i*tau/6)) for i in range(6)]
    if depth:
        skin([p-n*depth for p in ring],ring,'Black')
    face(ring,m,uv=[(.5+.44*cos(i*tau/6),.5+.44*sin(i*tau/6)) for i in range(6)])

def vent(c,u,w,h,count,blade,depth):
    c = V(c)
    n = u.cross(Z)
    def rim(amount,e):
        return [c+n*e+u*a+Z*b for a,b in cross_section(w-2*amount,h-2*amount)]
    a,b,d,e = rim(0,0),rim(.004,depth),rim(.039,depth),rim(.043,.007)
    skin(a,b,'Black')
    skin(b,d,'Face' if blade=='Zinc' else 'Black')
    skin(d,e,'Black')
    face(e,'Screen',uv=[((q-c).dot(u)*2,(q-c).dot(Z)*2) for q in e])
    # Every blade has a pitched face, a returned lower lip and dark underside.
    pitch=(h-.086)/count
    for i in range(count):
        z=(i+.5-count*.5)*pitch+.014
        low,hi=z-pitch*.195,z+pitch*.24
        curve = [(.008,hi),(depth-.004,low),(depth-.004,low-.010),(.007,low+.010)]
        p,q = [[c+u*t*(w*.5-.036)+n*e+Z*height for e,height in curve] for t in (-1,1)]
        for k in range(3):
            face([p[k],p[k+1],q[k+1],q[k]],blade if k==0 else 'Black',
                 uv=[(.006,.994),(.006,.026),(.994,.026),(.994,.994)])
        if tier:
            face(p[::-1],blade)
            face(q,blade)
    if tier==2:
        for i in (-1,1):
            for j in (-1,1):
                bolt(c+u*(w/2-.022)*i+Z*(h/2-.022)*j+n*(depth+.0018),u,.0075,'Zinc',0)

# Feet and bottom pan.
for y in (-.397,.397):
    if tier:
        p = [V((-1.25,y+a,.065+b)) for a,b in cross_section(.181,.13,.012)]
        solid(p,[q+2.5*X for q in p],'Skid',X)
    else: box((0,y,.065),(2.5,.181,.13),'Skid',skip=(-1,-2))
slab(2.438,.998,[(.13,0,.022),(.242,0,.022)],'Skid',False,True)
slab(2.385,.986,[(.239,0,.012),(.405,0,.012),(.422,.013,.01)],'Rail',True)
slab(2.32,.92,[(.417,0,.039),(1.432,0,.039)],'Shell',False)
slab(2.387,.989,[(1.424,0,.022),(1.512,0,.022),(1.53,.017,.014)],'Rail',True,True)
print('Pan',tris())

for s in (-1,1):
    u=-s*X
    def at(x,z,t):
        return V((x,s*t,z))
    vent(at(-.698,.912,.458),u,.672,.774,5,'Blade',.047)
    vent((s*1.159,0,.91),s*Y,.627,.646,4,'Zinc',.054)
    for j,x in enumerate((.038,.725)):
        plate(at(x,.91,.462),u,.665,.901,0,'Seal',.017)
        plate(at(x,.91,.475),u,.645,.881,.014,'Doors',.017,mirror=bool(j))
        for h in (.574,1.247):
            plate(at(x-.314,h,.491),u,.097,.086,.028,'Hinge',.007 if tier==2 else 0,'Face')
            if tier:
                pipe(at(x-.319,h-.047,.491),at(x-.319,h+.047,.491),.011,'Zinc',5,closed=False)
        plate(at(x+.261,.916,.488),u,.074,.137,.015,'Latch',0,'Face')
        plate(at(x+.234,.946,.506 if tier else .507),u,.131,.046,.021,'Grip',.01 if tier else 0,'Face',mirror=(s>0))
        if tier:
            bolt(at(x+.269,.946,.509 if s<0 else .507),u,.015,depth=0)
        if tier==2:
            bolt(at(x+.26,.878,.493),u,.011)
print('Hatches',tris())

# Control bezel and three switches, all inside the right hand service door.
plate((.714,-.497,1.126),X,.468,.314,.024,'Plate',.013 if tier else 0,'Black')
plate((.714,-.502,1.059),X,.352,.103,.007,'Black')
plate((.714,-.504,1.059),X,.324,.082,0,'Display')
for x,m in zip((.586,.714,.842),('Amber','Green','Ivory')):
    plate((x,-.502,1.188),X,.084,.084,.006 if tier else 0,'Seal')
    plate((x,-.513,1.188),X,.066,.066,.012,m,0,'Face')
if tier==2:
    for x in (.499,.93):
        for z in (.99,1.262):bolt((x,-.499,z),X,.009,'Zinc',0)
print('Controls',tris())

# Exhaust pipe with mushroom rain cap, lifting bail and filler cap.
n=(8,10,12)[tier]
stack(-.752,0,[(1.526,.107),(1.749,.107),(1.756,.139),(1.84,.139),(1.864,.117)],'Black',n)
stack(.748,.18,[(1.528,.093),(1.58,.093),(1.593,.082)] if tier else [(1.528,.093),(1.593,.087)],'Zinc',n)
for x in (-.305,.305):
    box((x,0,1.595),(.076,.107,.146),'Black',skip=(-1,-2))
box((0,0,1.674),(.688,.117,.061),'Black')
if tier:
    stack(-.752,0,[(1.529,.129),(1.54,.129)],'Skid',n)
    for x in (-.305,.305):
        box((x,0,1.536),(.122,.143,.013),'Skid',skip=(-1,))
print('Total',tris())
