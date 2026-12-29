"""Coordinates shared by the ash, split timber and fieldstone recipes."""
# Twelve angular sectors. The narrow western wedge was tucked in last.
JOINTS = (-16,13,46,72,102,130,160,187,215,239,277,309,344)
# Crown elevation, half depth, setback, slope toward next rock, local warmth.
COURSE = (
    (.195,.134,.007,-.021, .2), (.182,.137,-.006,.027,.92),
    (.289,.140,.006,-.042,-.6), (.199,.124,.012,.032,.01),
    (.169,.139,-.007,-.025,.62), (.212,.132,.006,.012,.72),
    (.188,.149,-.008,-.031,-.12), (.151,.128,-.007,.019,.23),
    (.222,.144,.004,.025,-.35), (.201,.131,.012,-.038,-.28),
    (.146,.144,-.002,.011,.27), (.217,.133,-.006,-.028,1.),
)
# Solar aspect and the wind catch. Each remnant is restricted to the outer lip.
FROST = {0:(.465,.735,.051,.126), 3:(.536,.720,.069,.137),
         6:(.430,.726,.076,.114), 8:(.523,.720,.050,.134),
         9:(.456,.730,.087,.159)}
RECTS = tuple(((j%3)*512,(j//3)*168,512,168) for j in range(12)) + (
    (0,672,512,352), (512,672,512,352), (1024,672,512,352),
    (1536,0,512,512), (1536,512,512,212), (1536,724,180,180),
    (1716,724,180,180), (1896,724,152,180), (1536,904,512,120),
)

def uv(i,u,v):
    x,y,w,h=RECTS[i]
    return ((x+6+u*(w-12))/2048,1-(y+h-6-v*(h-12))/1024)

def fire_uv(i,k):
    # 90 independent color triangles with full nine-pixel gutters.
    x,y=((9.5,9.5),(54.5,9.5),(9.5,54.5))[k]
    return (((i%10)*64+x)/640,1-((i//10)*64+y)/576)
