"""Fabricated sign cabinets. Sizes and supports match the existing map kit."""
from meshkit import cutrect, inset


def front(m, ring, depth, slot, edge, thickness):
    # Light guides are set back from the lip. The fascia is a single sealed
    # display, including on the cheapest LOD, so distant silhouettes stay put.
    x0 = min(x for x,y in ring)
    x1 = max(x for x,y in ring)
    y0 = min(y for x,y in ring)
    y1 = max(y for x,y in ring)
    from meshkit import BILLS
    u,v,w,h = BILLS[slot]
    pit = inset(ring,thickness)
    rim = inset(ring,thickness*0.66)
    up = depth+(0.13 if m.q else 0.020)
    bed = depth+0.017
    coords = [((u+4+(w-8)*(x-x0-thickness)/(x1-x0-2*thickness))/1024,
               (v+4+(h-8)*(y1-thickness-y)/(y1-y0-2*thickness))/1024) for x,y in pit]
    m.push([(*p,bed) for p in pit],coords,30,1.0)
    for i,a in enumerate(ring):
        j=(i+1)%len(ring)
        b=ring[j]
        if not m.q:
            m.poly([(*a,bed),(*b,bed),(*pit[j],bed),(*pit[i],bed)],"plates","steel")
            continue
        m.poly([(*a,depth),(*b,depth),(*rim[j],up),(*rim[i],up)],"plates","slate")
        m.poly([(*rim[i],up),(*rim[j],up),(*pit[j],bed),(*pit[i],bed)],"paint","dark")
    horizontal=x1-x0>y1-y0
    left,right=(x0+thickness*0.66,x1-thickness*0.66)
    bottom,top=(y0+thickness*0.66,y1-thickness*0.66)
    # Interrupt the perimeter instead of tracing a solid box.
    if horizontal:
        for y in [bottom,top]:
            for a,b in ((0.14,0.30),(0.34,0.66),(0.70,0.86)):
                m.strip((left+(right-left)*a,y,up+0.004),(left+(right-left)*b,y,up+0.004),0.054,edge)
    else:
        for x in [left,right]:
            for a,b in (((0.11,0.31),(0.36,0.65),(0.70,0.89)) if m.q else ((0.11,0.46),(0.54,0.89))):
                m.strip((x,bottom+(top-bottom)*a,up+0.004),(x,bottom+(top-bottom)*b,up+0.004),0.054,edge)
    if m.q>=3:
        if horizontal:
            for x in [left+0.22,right-0.22]:
                m.box(x-0.12,(bottom+top)*0.5-0.42,bed,x+0.12,(bottom+top)*0.5+0.42,up+0.045,"vents","steel",0.018,"b")
        else:
            for y in [0.335,0.675]:
                for x in [left,right]:
                    cy=bottom+(top-bottom)*y
                    m.box(x-0.115,cy-0.105,depth,x+0.115,cy+0.105,up+0.051,"plates","grey",0.012,"b")


def blade(m,ring,edge):
    front(m,ring,0.24,{"red":"panel1","teal":"panel0","pink":"panel2","yellow":"panel3"}[edge],edge,0.17)


def wrap(m,x0,x1,h,edge):
    ring=[(x0,0),(x1,0),(x1,h),(x0,h)]
    front(m,ring,0.0,"panel2" if edge=="pink" else "panel0",edge,0.22)


def roof(m,ring,edge):
    m.slab(ring,0,0.26,"plates","night",False,True,edge="steel")
    front(m,ring,0.26,{"yellow":"bill3","pink":"wide1","teal":"wide0"}[edge],edge,0.23)


def mural(m,w,h,edge):
    ring=cutrect(-w/2,0,w,h,0.0)
    m.slab(ring,0,0.16,"paint","night",False,False,edge="dark")
    if edge=="green":
        front(m,ring,0.16,"panel0","green",0.19)
    else:
        # Two continuous bays, with an unlit intake and divider.
        stop=h*0.42
        front(m,cutrect(-w/2,stop,w,h-stop,0),0.16,"bill3" if edge=="pink" else "wide0",edge,0.23)
        front(m,cutrect(-w/2,0,w,stop-0.08,0),0.16,"wide1" if edge=="pink" else "wide0",edge,0.20)
        m.poly([(-w/2,stop-0.08,0.16),(w/2,stop-0.08,0.16),(w/2,stop,0.16),(-w/2,stop,0.16)],"vents","dark")
    m.light((0,h*0.3,1.0),edge,w*0.85,h*0.45,3.0)
    m.solid(-w/2,0,0,w/2,h,0.35)
