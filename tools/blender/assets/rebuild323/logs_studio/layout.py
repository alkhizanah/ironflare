"""Pine roundwood, dimensions in metres. The winding starts below each stem."""
from math import hypot, sqrt

# Radius, front saw cut, back saw cut, bark swatch, relative albedo.
STEMS=(
    (0.1632,-.741,.709,0,-10),(0.1665,-.664,.773,1,1),(0.1654,-.783,.687,4,7),
    (0.1648,-.716,.768,0,-11),(0.1646,-.788,.684,2,3),(0.1606,-.692,.745,0,9),
    (0.1729,-.665,.766,1,-9),(0.1665,-.748,.711,0,15),(0.1635,-.682,.778,3,2),
    (0.1656,-.773,.652,5,10),(0.1688,-.721,.765,1,2),
    (0.1738,-.756,.659,2,-3),(0.1576,-.664,.777,3,-5),(0.1615,-.733,.704,4,9),
    (0.1707,-.667,.747,5,13),
    (.082,-1.,1.,6,-17),(.082,-1.,1.,6,-21),
)
SOLE=.0121
SKID=.078
BASE=SOLE+2*SKID
def stacked_centers():
    # Solve for support on both neighboring rounds instead of regular pitch.
    # Reduce radii slightly for the seated, compressed bark below the pile.
    row=[]
    for i in range(6):
        r=STEMS[i][0]
        x=0 if i==0 else row[-1][0]+r+row[-1][2]-.0045
        row.append((x,BASE+r-.006,r))
    dx=(row[-1][0]+row[-1][2]-row[0][2])*.5
    row=[(x-dx,z,r) for x,z,r in row]
    centers=row.copy()
    for start in (6,11):
        nxt=[]
        for i,((x,z,r),(u,v,s)) in enumerate(zip(row,row[1:])):
            q=STEMS[i+start][0]
            d=hypot(u-x,v-z)
            a,b=r+q-.005,s+q-.005
            run=(d*d+a*a-b*b)/(2*d)
            rise=sqrt(a*a-run*run)
            nxt.append((x+((u-x)*run-(v-z)*rise)/d,z+((v-z)*run+(u-x)*rise)/d,q))
        centers.extend(nxt)
        row=nxt
    return centers
CENTERS=stacked_centers()
# Bark, snow, skid bark, front and back crosscuts. Gutter shading follows the
# edge color of each island to keep the first mip levels free of bleeding.
def rect(i):
    if i<6:
        return ((i%2)*768,(i//2)*444,768,444)
    if i==6:
        return (0,1332,768,204)
    if i==7:
        return (768,1332,768,204)
    j=i-8
    return (1536+(j%3)*170,(j//3)*170,170,170)
def uv(i,u,v):
    x,y,w,h=rect(i)
    return ((x+5+(w-10)*u)/2048,1-(y+h-5-(h-10)*v)/1536)

# Slope index, log, outward side and longitudinal extent of each sheltered pocket.
POCKETS=((0,-1,-.589,.041),(5,1,-.269,.565),(6,-1,-.116,.512),(10,1,-.605,.076))

# Windward drifts measured in world metres. Each crest lists longitudinal
# station, crosswind shift, half-width and depth below the crowns. Narrow
# saddles connect the lobes. Both the frost map and surface sample this table.
DRIFTS=(
    ((-.574,.005,.022,.119),(-.422,-.016,.125,.012),
     (-.251,.018,.101,.022),(-.108,.016,.033,.098),
     (.044,-.039,.140,.002),(.195,-.008,.087,.032),(.326,.003,.021,.121)),
    ((-.475,.002,.023,.117),(-.339,.026,.112,.017),
     (-.153,-.011,.042,.079),(.073,.001,.119,.012),
     (.225,.023,.130,.004),(.412,-.018,.080,.046),(.564,.003,.021,.117)),
    ((-.627,-.002,.019,.118),(-.503,.016,.106,.016),
     (-.286,-.023,.141,.005),(-.054,.006,.065,.049),
     (.144,.009,.029,.105),(.290,.033,.098,.019),(.455,-.006,.020,.119)),
)
