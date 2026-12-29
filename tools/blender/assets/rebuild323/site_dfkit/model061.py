"""Four plywood bays, rear kickers and three unreinforced cast shoes."""
import random
rand=random.Random(6761)
def bolt(x,d,z,r):
    ob=df.prism('galvanised head',6 if tier<2 else 8,r,.008,(0,0,0))
    consume(ob,'iron','flrtu',deform=lambda q:p(x+q.x,d+q.z,z+q.y))
# Chamfered cap exposes the end grain at both ends.
box(-2,2,-.129,.066,2.289,2.4,'cap',keys={'l':'end','r':'end'},bev=.011)
box(-1.999,1.999,-.04,.049,.004,.265,'toe',keys={'l':'end','r':'end','t':'cap'},bev=.005 if tier==2 else 0)
for i in range(4):
    l,r=i-2+.005,i-1-.005
    box(l,r,-.039,.034,.261,2.293,'cut',keys={'f':'ply'+str(i),'u':'ply'+str(i+4)},bev=.0025 if tier==2 else 0)
    if i:box(l-.018,l+.01,-.025,.014,.258,2.293,'shadow','fu')
orient(2)
for i,x in enumerate([-1.942,-.68,.68,1.942]):
    box(x-.056,x+.056,.038,.137,0,2.293,'post'+str(i%3),bev=.006 if tier==2 else 0)
    for z in (.133,2.191):bolt(x,.137,z,.014)
for sign in (-1,1):
    x=.68*sign
    # Both kickers splay out of the plane in two axes.
    def kick(v):
        f=(1.564-v.z)/1.439
        return p(x+v.x+sign*.252*f,.128-v.y+.286*f,v.z)
    box(-.049,.049,-.04,.041,.123,1.569,'brace',deform=kick,bev=.005 if tier else 0,
        mapper=lambda let,pts,n,k:[((v.z-.123)/1.446,(v.x+.049)/.098 if let in 'fu' else (v.y+.041)/.081) for v in pts] if let not in 'tb' and max(abs(v.z-pts[0].z) for v in pts)>.21 else None)
    def tie(v):return p(x+v.x+sign*.252*(-v.y-.112)/.304,-v.y,v.z)
    box(-.041,.041,.112,.417,.153,.226,'tie',deform=tie)
    cx=x+sign*.252
    box(cx-.107,cx+.107,.338,.469,0,.132,'end',keys={'l':'tie','r':'tie'},bev=.009 if tier else 0)
    for z in (.196,1.502):
        f=(1.564-z)/1.439
        bolt(x+sign*.252*f,.169+.286*f,z,.015)
orient(0)
for i,x in enumerate((-1.31,0,1.31)):
    # DFKit sweep runs on local Y. Rotate its local X towards the front.
    profile=[(.042,.001),(.475,.001),(.475,.083),(.457,.104),(.366,.116),(.098,.257),(.042,.257)]
    k='cast'+str(i)
    ob=df.sweep('Cast concrete shoe',profile,.472,axis='y')
    if tier:df.chamfer(ob,.006 if tier==1 else .009,mid=False)
    consume(ob,k,keys={'r':'castnose'},deform=lambda v:p(x+v.y,v.x,v.z))
    # Irregular individual grains hugging the sides of each footprint.
    for j in range((18,22,21)[tier]):
        xx=x+rand.choice([-1,1])*rand.uniform(.225,.371)
        d=rand.uniform(.086,.45)
        r=rand.uniform(.004,.018)
        base=[p(xx+r*cos(q),d+.84*r*sin(q),0) for q in (0,2.09,4.19)]
        tip=p(xx,d,.005+rand.uniform(.001,r*.8))
        for a in range(3):
            face([base[a],base[a-1],tip],'dirt',[(0,0),(1,0),(.5,1)])
