"""Color and texture QA for the finished front elevation at 800x640.
No source image data is used to generate materials. Coordinates are manually
matched to architectural features and exclude the framing around each pane.
"""
import sys
from PIL import Image
import numpy as np
from plan import OUT

def regions(ref):
    if ref:
        windows=[(208,175,235,205,242,269,231),(371,175,394,205,400,423,231),
                 (520,175,544,205,550,574,231),(207,354,230,381,237,261,411),
                 (523,354,545,381,553,575,411)]
        return dict(
            door=[(356,380,414,450)],
            gable=[(307,92,380,151),(405,91,481,151),(211,131,288,152),(500,131,574,152)],
            siding=[(132,169,163,230),(620,169,644,230)],
            posts=[(x-4,254,x+4,302) for x in (125,262,391,520,652)],
            balusters=[(x-4,y,x+4,y+12) for x in (148,173,195,218,245,282,305,326,348,372,411,434,454,476,500,539,562,587,609,633) for y in (254,286)],
            fieldstone=[(305,347,340,459),(439,348,478,459),(157,430,294,460),(485,430,620,460)],
            shutters=[(x-13,349,x+13,418) for x in (183,284,497,600)]+[(x-13,169,x+13,230) for x in (183,297,344,448,496,600)],
            snow=[(x-3,round(12+.388*abs(x-389)),x+3,round(18+.388*abs(x-389))) for x in range(105,682,12)],
            windows=windows)
    return dict(
        door=[(365,482,425,557)],
        gable=[(313,191,386,244),(413,191,488,244),(221,227,295,244),(504,227,578,244)],
        siding=[(130,267,162,333),(641,267,673,333)],
        posts=[(x-4,358,x+4,401) for x in (135,267,400,533,665)],
        balusters=[(x-4,y,x+4,y+12) for x in (153,177,201,226,250,286,310,334,358,382,418,442,466,490,514,550,574,599,623,647) for y in (358,389)],
        fieldstone=[(302,453,355,564),(445,453,497,564),(148,540,295,571),(506,540,650,571)],
        shutters=[(x-13,455,x+13,526) for x in (174,282,518,626)]+[(x-13,265,x+13,336) for x in (181,288,345,454,511,618)],
        snow=[(x-5,round(101+.383*abs(x-400)),x+5,round(119+.383*abs(x-400))) for x in range(98,703,12)],
        windows=[(207,268,233,300,238,263,336),(372,268,398,300,403,428,336),
                 (537,268,563,300,568,593,336),(201,455,225,486,231,256,523),
                 (544,455,569,486,575,600,523)])

def score(path,ref=False):
    img=np.asarray(Image.open(path).convert('RGB')).astype('f')
    boxes=regions(ref)
    windows=boxes.pop('windows')
    boxes['upper panes']=[(a,y,b,h) for l,y,m,h,n,r,t in windows for a,b in ((l,m),(n,r))]
    boxes['lower panes']=[(a,h+6,b,t) for l,y,m,h,n,r,t in windows for a,b in ((l,m),(n,r))]
    ans={}
    for name,rects in boxes.items():
        chips=[img[y:h,x:w] for x,y,w,h in rects]
        rgb=np.concatenate([a.reshape(-1,3) for a in chips])
        # Report sRGB average, luminance standard deviation and neighbouring pixel RMS.
        dy=np.concatenate([np.diff(a.mean(axis=2),axis=i).ravel() for a in chips for i in (0,1)])
        ans[name]=np.r_[rgb.mean(axis=0),rgb.mean(axis=1).std(),np.sqrt(np.mean(dy*dy))]
    return ans

if __name__=='__main__':
    ref=score('zig-out/environment-review/rebuild323/references/011-chalet.png',True)
    candidate=[score(p) for p in sys.argv[1:] or [OUT/'011-high-entry.png']]
    print('material      R   G   B |dev rms    (sheet first)')
    for key in ref:
        print(f'{key:12}', '   '.join('%3d %3d %3d |%2d %2d'%tuple(np.rint(s[key])) for s in [ref]+candidate))
