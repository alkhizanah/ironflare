"""Single bay. All bearings line up with the measured deck and ladder."""
def rod(a,b,r,n,key,ends='',rot=0,collar=False,phase=0):
    a=V(a);b=V(b)
    axis=(b-a).normalized()
    h=axis.cross(Z if abs(axis.z)<.99 else V((0,1,0))).normalized()
    v=axis.cross(h)
    circle=[(cos(tau*i/n+rot),sin(tau*i/n+rot)) for i in range(n)]
    ring=[r*(h*cosine+v*sine) for cosine,sine in circle]
    span=min(1,(b-a).length/3.07) if not collar else 1
    u=(1-span)*((phase*.3183)%1)
    for j in range(n):
        one,two=ring[j],ring[(j+1)%n]
        mapping=section(j/n,(j+1)/n,0,1) if collar else [(u,j/n),(u,(j+1)/n),(u+span,(j+1)/n),(u+span,j/n)]
        face([a+one,a+two,b+two,b+one],key,mapping,True)
    for end,base in [('a',a),('b',b)]:
        if end in ends:
            tile='bolt' if collar else 'cap'
            face([base+pt for pt in ring],tile,[(.5+.48*i,.5+.48*j) for i,j in circle],False,end=='a')
def form():
    x0,x1=-1.905,1.903
    y0,y1=-.639,.639
    levels=(.223,1.931,2.57,3.032)
    n=(4,6,8)[tier]
    for i,x in enumerate([x0,x1]):
        for j,y in enumerate([y0,y1]):
            box(x-.097,x+.097,-y-.073,-y+.073,0,.026,'shoe','flrtu')
            rod((x,y,.022),(x,y,3.1),.040,(6,8,9)[tier],'tube'+str(i+j*2),'b')
            for m,z in enumerate(levels):
                height=(.077,.092,.047,.05)[m]
                rad=.066 if m<2 else .059
                rod((x,y,z-height),(x,y,z+height),rad,(5,6,8)[tier],'band','ab',.38,True)
                if m==1 or (tier>=1 and m in (0,3)) or tier==2:
                    sign=(i*2-1)
                    a=x+sign*.045
                    b=x+sign*.094
                    rod((a,y,z-.019),(b,y,z-.019),.025,(4,5,5)[tier],'nut','b',.75,True)
                if tier==2 and m in (0,1):
                    rod((x,y,z+.047),(x+(2*i-1)*.088,y,z+.047),.019,4,'nut','b',.32,True)
    for m,z in enumerate(levels):
        for i,side in enumerate((y0,y1)):
            rod((x0,side,z),(x1,side,z),.026,n,'tube'+str((m+i)%4),'',0,False,m)
        for j,x in enumerate((x0,x1)):
            rod((x,y0,z),(x,y1,z),.026,n,'tube'+str((m+j)%4),'',0,False,j+m)
    rod((x0,y1,.25),(x1,y1,1.927),.028,n+2,'brace')
    lx=1.596
    for xx in (lx,lx+.274):
        rod((xx,-.659,.035),(xx,-.659,1.935),.015,(4,5,6)[tier],'tube3','a',0,False,xx*20)
    for i in range(6):
        z=.367+.278*i
        rod((lx,-.659,z),(lx+.274,-.659,z),.014,(4,5,6)[tier],'tube1','',0,False,i)
    for i in range(4):
        c=(i-1.5)*.302
        box(-1.932,1.931,c-.146,c+.146,1.953,2.012,'board'+str(i),keys={'l':'end','r':'end'})
    for j,d in enumerate((-.609,.609)):
        box(-1.87,1.87,d-.019,d+.019,2.007,2.19,'toe'+str(j),'flrtu',keys={'t':'lip','l':'end','r':'end'})

        box(-1.87,1.87,d-.027,d+.027,2.178,2.194,'lip','flrtu')
form()
