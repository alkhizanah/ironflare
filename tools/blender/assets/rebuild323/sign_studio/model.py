"""A chevron sign with folded return, rear clamp straps and rubber feet."""
for k in 'Zinc Back Film Tube Rubber Saddle'.split():
    palette[k]=('000000','steel')
features.update({'Zinc':(.54,.24),'Back':(.73,.20),'Tube':(.72,.16),'Film':(.65,0.),
                 'Saddle':(.62,.29),'Rubber':(.94,0.)})

def profile(y,d,c):
    return [V((x,y,1.49+z)) for x,z in cross_section(2-2*d,1.42-2*d,c)]

# Four concentric folds around clipped outer corners. From the rear rolled
# edge to the reflective film at the front, positive winding faces -Y.
rear=profile(.022,.021,.014)
p=profile(.027,0,.024)
q=profile(-.033,0,.024)
front=profile(-.041,.018,.014)
for a,b in [(rear,p),(p,q),(q,front)]:
    skin(a,b,'Zinc')
for loop,k in [(front,'Film'),(rear[::-1],'Back')]:
    face(loop,k,uv=[(.5+v.x/1.97,.5+(v.z-1.49)/1.39) for v in loop])

def saddle(x):
    z=1.15
    # A saddle spans the post with two short flanges against the steel sheet.
    if tier:
        shape=[(-.122,.021),(.122,.021),(.122,.047),(.056,.047),(.056,.127),
               (-.056,.127),(-.056,.047),(-.122,.047)]
        a=[V((x+u,v,z-.051)) for u,v in shape]
        b=[v+Z*.102 for v in a]
        for i in range(8):
            j=(i+1)%8
            face([a[i],a[j],b[j],b[i]],'Saddle' if i in (2,6) else 'Zinc',
                 uv=[(.5-(v.x-x)/.244,.5+(v.z-z)/.104) for v in (a[i],a[j],b[j],b[i])] if i in (2,6) else None)
        face(a[::-1],'Zinc')
        face(b,'Zinc')
    else:
        box((x,.072,z),(.244,.103,.102),'Zinc',skip=(0,2))
        face([(x+.122,.1235,z-.051),(x-.122,.1235,z-.051),
              (x-.122,.1235,z+.051),(x+.122,.1235,z+.051)],'Saddle',uv=FULL)
    if tier==2:
        for dx in (-.089,.089):
            ring=[V((x+dx-.021*cos(tau*i/6),.063,z+.021*sin(tau*i/6))) for i in range(6)]
            skin([v-.017*Y for v in ring],ring,'Tube')
            face(ring,'Saddle',uv=[(.1375+.072*cos(i*tau/6),.5+.18*sin(i*tau/6)) for i in range(6)])

for x in (-.76,.76):
    box((x,.067,.797),(.09,.089,1.406),'Tube',Z,skip=(-1,))
    saddle(x)
    def foot(z,d):
        return [V((x+u,v,z)) for u,v in cross_section(.32-d,.50-d,.025)]
    base=foot(0,0)
    if tier:
        edge=foot(.079,0)
        skin(base,edge,'Rubber')
        base=edge
    top=foot(.10,.037)
    skin(base,top,'Rubber')
    face(top,'Rubber')
print('Total',tris())
