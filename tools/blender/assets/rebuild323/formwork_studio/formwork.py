"""Four pressure shutters. Mounts, push-pull jacks and working platform
share the original surveyed bearing elevations and footprint.
"""
from workshop import *
def fastener(x,z):
    # The washer is seated on the plywood. The screw passes through
    # its hexagonal retaining nut with a projecting zinc thread.
    disk((x,-.078,z),(0,-1,0),.073,'tie',(8,10,12)[tier])
    rod((x,-.077,z),(x,-.139,z),.0325,'nut',6,2,'nut',.81)
    if tier==2:rod((x,-.135,z),(x,-.17,z),.0165,'thread',5,2,'zinc')
def panel(i):
    a=i-2
    b=a+.99
    left,right=a+.066,b-.066
    p=a+.495
    box((left-.004,-.075,.054),(right+.004,-.031,3.009),'iron','fb',
        {'f':'panel'+str(i),'b':'back'+str(i%2)})
    for x in [a,b-.067]:
        box((x,-.102,0),(x+.067,.054,3.06),'safety','fblrt')
        if tier:
            box((x+.006,.046,.006),(x+.062,.064,3.05),'ochre','blrt')
    for z in (0,1.508,2.989):
        box((left,-.099,z),(right,.047,z+.071),'safety','fbt' if z==0 else 'fbtu')
    for z in (.31,1.076,1.917):
        box((left,-.033,z),(right,.042,z+.038),'ochre','btu')
    if tier:
        box((p-.014,-.035,.058),(p+.014,.003,3.008),'iron','blr')
    for x in (a+.3,b-.3):
        for z in (.95,2.45):fastener(x,z)
for i in range(4):panel(i)
print('Shutters',count())

def walers():
    for z in (.685,2.385):
        box((-2.,.048,z-.065),(2.,.18,z+.065),'ochre')
        box((-2.,.18,z-.005),(2.,.192,z+.004),'iron','btu' if tier else 'b')
        for x in (-1.5,-.5,.5,1.5):
            box((x-.081,.162,z-.086),(x+.081,.218,z+.086),'iron','blrtu',{'b':'pair'})
            for d in (-.037,.037):
                if tier:rod((x+d,.218,z),(x+d,.249,z),.024,'nut',5,2,'zinc')
walers()
print('Walers',count())

def catwalk():
    for i in range(3):
        y=.1+i*.236
        box((-1.98,y,2.81),(1.98,y+.225,2.87),'timber')
    box((-1.95,.766,2.866),(1.95,.805,3.002),'timber')
    for x in (-1.9,-.65,.65,1.9):
        box((x-.035,.038,2.745),(x+.035,.861,2.815),'iron')
        beam((x,.099,2.399),(x,.665,2.78),.055,.052,'iron')
        box((x-.026,.801,2.773),(x+.026,.855,3.773),'rail','fblrt')
        if tier:box((x-.041,.778,2.719),(x+.041,.875,2.872),'iron','blrtu',{'b':'pivot'})
    for z in (3.3375,3.748):
        box((-1.92,.775,z-.027),(1.92,.828,z+.027),'rail')
catwalk()
print('Catwalk',count())

def jacks(s):
    front=s<0
    for j in (-1,1):
        x=j*(1.0 if front else 1.45)
        y=s*(.85 if front else .852)
        box((x-.15,y-(.15 if front else .152),0),(x+.15,y+(.15 if front else .152),.064),
            'iron','flrbt',{'t':'pad'})
        a=V((x,y+.042*s,.129))
        b=V((x,s*(.152 if front else .241),2.05 if front else 2.385))
        box((x-.074,a.y-.055,.058),(x+.074,a.y+.055,.163),'zinc','flrbt',{'l':'pivot','r':'pivot'})
        box((x-.061,b.y-.064,b.z-.084),(x+.061,b.y+.064,b.z+.084),
            'ochre' if front else 'iron','flrbt',{'l':'pivot','r':'pivot'})
        n=(6,8,10)[tier]
        f=lambda t:a.lerp(b,t)
        rod(a,f(.593),.045,'zinc',n)
        rod(f(.492),b,.037,'zinc',n)
        rod(f(.393),f(.578),.064,'safety',n,3,'iron')
        rod(f(.579),f(.727),.041,'thread',n)
        if not front:
            c=V((x,y-.086,.09))
            d=V((x,.195,.68))
            rod(c,d,.034,'zinc',n)
            box((x-.045,c.y-.042,.056),(x+.045,c.y+.043,.123),'iron','fblrt')
        if tier:
            for pos in (a,b):
                rod(pos-V((.087,0,0)),pos+V((.087,0,0)),.028,'iron',6,3,'nut')
        if tier==2:
            for dx in (-.106,.106):
                for dy in (-.106,.106):
                    rod((x+dx,y+dy,.064),(x+dx,y+dy,.085),.019,'iron',5,2,'nut')
            for sign in (-1,1):
                box((x+sign*.052-.012,a.y-.076,.056),(x+sign*.052+.012,a.y+.076,.165),'iron','flrbt')
for s in (-1,1):jacks(s)
print('Total',count())
assert count()<=(1304,1956,2608)[tier],count()
finish('Formwork | resin ply and enamel',Path(work)/'formwork.jpg')
