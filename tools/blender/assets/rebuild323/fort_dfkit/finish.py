"""Packed-snow colour atlas, generated once and shared by the three meshes."""
from functools import cache
import numpy as np
import bpy

W,H = 440,228
COLS,ROWS = 3,5


def patch(index,x,y):
    return ((index%COLS+.011+.978*x)/COLS,(index//COLS+.018+.964*y)/ROWS)


def texture(index):
    rng = np.random.default_rng(7010+index)
    y,x = np.indices((H,W),dtype='f')
    x,y = ((x+.5)/W-.011)/.978, ((y+.5)/H-.018)/.964
    grain = rng.standard_normal((H,W),dtype='f')
    def noise(pitch, stretch=1., warp=0):
        a,b = max(2,round(W/pitch)),max(2,round(H/(pitch*stretch)))
        g = rng.standard_normal((b,a),dtype='f')
        u,v = (x+warp/W)*a,(y+warp/H)*b
        i,j = np.floor(u).astype('i'),np.floor(v).astype('i')
        u,v = u-i,v-j
        return ((1-u)*(1-v)*g[j%b,i%a]+u*(1-v)*g[j%b,(i+1)%a]+
                (1-u)*v*g[(j+1)%b,i%a]+u*v*g[(j+1)%b,(i+1)%a]).astype('f')
    fine,medium,coarse = noise(2),noise(5),noise(14)
    warp = .61*fine+1.38*medium+2.76*coarse
    cloud = noise(39,1.23,warp)
    powder = noise(9,.9,warp*.52)
    clumps = np.maximum(0,.5*medium+powder+.51*coarse-.36)
    depth = cloud*3+coarse*3.1+2*medium+fine*1.4+2.3*clumps
    # The tiny scooped hollows cast short, soft shadows under the ice grains.
    edge = depth-.6*np.roll(depth,1,0)-.4*np.roll(depth,1,1)
    value = 5*cloud+7*powder+5*medium+6*grain+5.6*edge
    value -= np.maximum(0, -fine-.52*powder-1.0)*31
    value += np.maximum(0, fine+.45*medium-1.2)*31
    # Faint marks left by a shovel. Each broad face has a different direction.
    for _ in range(5):
        u,v = rng.uniform(.03,.96,2)
        slope = rng.uniform(-1.6,1.6)
        dx = x-u
        dy = y-v-slope*dx+.004*coarse+.003*medium
        value += np.exp(-(dx/.18)**2)*(9*np.exp(-((dy-.017)/.012)**2)-13*np.exp(-(dy/.012)**2))

    if index<9 or index>=12:
        d = np.minimum(x,1-x)+.004*coarse+.003*medium+.003*powder
        base = y+.018*coarse+.013*medium+.018*powder
        top = 1-y+.018*coarse+.009*medium+.012*powder
        depth = 34*np.exp(-(np.maximum(d,0)/.023)**2)+34*np.exp(-(np.maximum(base,0)/.091)**2)
        value -= depth
        value += 13*np.exp(-((d-.049)/.024)**2)
        value += 16*np.exp(-((top-.059)/.08)**2)
        value += 12*np.maximum(clumps,0)*np.exp(-((base-.092)/.08)**2)
        # The irregular snow crushed into a joint catches bright winter light.
        # Soft outcrops break up the tamped edges and seam shadows.
        m = np.maximum(0,noise(8,1.,warp*.3)+.47*powder-.55)
        value += 12*m-11*np.roll(m,3,axis=0)
        wet = np.minimum(np.minimum(base,top),d*2.2)
        specks = np.maximum(0,noise(3.7)+.52*medium+.38*powder-.28)
        value += np.exp(-((wet-.037)/.13)**2)*(specks*24-3+5*grain)
        value += 17*np.exp(-((d-.031)/.032)**2)*np.clip(powder+.56,0,1)
        # Regularly tamped blue-white side faces with slightly denser lower courses.
        rgb = [(156,166,184),(139,148,165),(146,154,171)][index//3] if index<9 else [
            (130,142,161),(118,131,151),(135,145,163)][index-12]
        row = index//3 if index<9 else index-12
        if row==0:
            # Small, bright, irregular pockets of loose powder at the tamped foot.
            toe = .245-y+.039*coarse+.033*medium+.022*grain+.042*cloud
            value += np.clip(toe*8,0,1)*(26+9*powder+12*clumps)
        if row==2:
            lip = np.clip((.134-top+.042*medium+.048*coarse+.027*grain)*6,0,1)
            value += lip*(30+11*powder+7*clumps)
    elif index==9:
        d = np.minimum(x,1-x)+.005*coarse+.005*medium
        value -= 21*np.exp(-(np.maximum(d,0)/.021)**2)
        value += 8*coarse+7*powder+5*grain
        rgb = (214,223,240)
    elif index==10:
        rgb = (162,174,196)
        value += 6*coarse+7*medium+6*clumps
    else:
        rgb = (165,177,195)
        value += 4*coarse+5*medium+9*clumps
    return np.clip(np.array(rgb,'f')+value[:,:,None],40,255)/255


@cache
def atlas():
    rgba = np.ones((H*ROWS,W*COLS,4),dtype='f')
    for j in range(ROWS):
        for i in range(COLS):
            rgba[j*H:(j+1)*H,i*W:(i+1)*W,:3] = texture(j*COLS+i)
    return rgba


def material(name):
    pixels = atlas()
    h,w = pixels.shape[:2]
    image = bpy.data.images.new('Tamped snow · rough face and fresh ledge',w,h,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new('Fort '+name)
    nodes = mat.node_tree.nodes
    bs = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-510,250)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = .88
    return mat
