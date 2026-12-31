"""Build a standalone comparison or a thumbnail-first gallery for the Bun server."""
import argparse
import csv
import html
import base64
import hashlib
import io
import json
from pathlib import Path
from PIL import Image

SUBJECTS = dict(cherry=('Cherry blossom',266,3042), opus=('Opus shrub',209,2972),
                sage=('Desert scrub',178,52), tower=('Lookout',117,2588),
                grass=('Woodland grass',106,128), flowers=('Wildflowers',109,58),
                pine=('Pine',121,2640))
METHODS = ['custom','dfkit','mif','ibl','model','studio','asset','games','sculpt']

# A studio pick is a starting mesh. Game verification is tracked separately.
PICKS = {
    'pine': ('asset', 'The broad lower boughs and gaps near the tip hold up from both sides. Break up the even spacing at the top and give the bark more relief.'),
    'tower': ('mif', 'The warm timber, open platform and ladder come closest. Check the lower brace joints and roof overhang up close.'),
    'sage': ('dfkit', 'The exposed woody forks and fine gray-green tips match the scrub. Vary the height and angle of the outer shoots.'),
    'flowers': ('studio', 'Slender stems and staggered blooms leave space between the flowers. Add curled buds and more depth at the centers.'),
    'cherry': ('dfkit', 'The forked trunk and individual petals hold up best in close-up. Open more sky through the crown and soften the straight twigs.'),
    'grass': (None, 'These studies show grass. The fern needs arching fronds with separate leaflets.'),
    'opus': (None, 'These roadside trees have exposed trunks. The coastal bush needs low forks and denser, glossy leaves.'),
}

def store(directory, raw, kind):
    digest = hashlib.sha256(raw).hexdigest()[:24]
    path = directory / f'{kind}-{digest}.webp'
    if not path.is_file():
        stage = path.with_suffix('.new')
        stage.write_bytes(raw)
        stage.replace(path)
    return 'media/' + path.name

def encode(path, media):
    with Image.open(path) as im:
        im.load()
        if im.format == 'WEBP':
            raw = path.read_bytes()
        else:
            buf = io.BytesIO()
            im.save(buf,format='WEBP',quality=92,method=3)
            raw = buf.getvalue()
        if media:
            im.thumbnail((360,430),Image.Resampling.LANCZOS)
            buf=io.BytesIO()
            im.save(buf,format='WEBP',quality=82,method=3)
            return dict(full=store(media,raw,'full'),preview=store(media,buf.getvalue(),'thumb'))
    return 'data:image/webp;base64,' + base64.b64encode(raw).decode()

def reviewed(root, dest):
    """Publish only complete, reviewed turntables. Never expose trial renders."""
    from aframe import names, NAMES, checked_pick
    checklist=root.parent/'edits323/checklist.csv'
    with checklist.open(newline='') as f:
        rows=[r for r in csv.DictReader(f) if r.get('rebuild_status')=='isolated 3D reviewed']
    models=dest.parent.parent/'image-to-3d/models'
    cards=[]
    for r in rows:
        if not checked_pick(r, models):
            continue
        number=r['id']
        _,slug,title=names(number,r['asset'])
        method=r['studio_pick']
        image=f'{slug}-{method}-high-front.webp'
        page=models/(slug+'.html')
        if not page.is_file() or not (models/image).is_file():
            continue
        url='/image-to-3d/models/'
        label=html.escape(title)
        counts=html.escape(r['candidate_triangles'].replace('/', ' / '))
        card=f"""<a href="{url}{slug}.html">
<figure><img width="800" height="640" loading="lazy" decoding="async" src="{url}{image}" alt="{label} Blender render">
<figcaption><span>#{number}</span><span>{NAMES[method]}</span></figcaption></figure>
<div class="line"><h2>{label}</h2><span>View in 3D ↗</span></div>
<small>Low / Medium / High &nbsp; · &nbsp; {counts} triangles</small></a>"""
        # Rebuilding unpublished candidates must not reorder the live gallery.
        cards.append(((models/image).stat().st_mtime_ns,card))
    template=Path(__file__).with_name('reviewed.html').read_text()
    return template.replace('<!--CARDS-->','\n'.join(card for _,card in sorted(cards,reverse=True)))


def build(root, partial=False, media=None):
    if media:
        media.mkdir(parents=True,exist_ok=True)
    def inline(path):
        return encode(path,media)
    data = {}
    for key,(name,prop,cap) in SUBJECTS.items():
        row = dict(name=name,prop=prop,cap=cap,ref=inline(root/(key+'.webp')),results={})
        row['pick'],row['note']=PICKS[key]
        if key=='cherry':
            row['park']=inline(root/'cherry-park.webp')
        for method in METHODS:
            folder = root/method
            frames = {side:folder/f'{key}-{side}.png' for side in ('front','rear')}
            if key=='cherry':
                frames['detail']=folder/'cherry-detail.png'
                frames['macro']=folder/'cherry-macro.png'
            if partial and not all(p.is_file() for p in frames.values()):
                continue
            stats = json.loads((folder/f'{key}.stats.json').read_text())
            if stats['cap'] != cap or not 0 < stats['triangles'] <= cap:
                if partial:
                    continue
                raise ValueError((method,key,stats))
            if not partial and any(p.stat().st_mtime < (folder/f'{key}.blend').stat().st_mtime for p in frames.values()):
                raise ValueError(f'Stale frames for {method} {key}')
            row['results'][method] = dict(tris=stats['triangles'],**{k:inline(p) for k,p in frames.items()})
        data[key] = row
        print(key, {k:v['tris'] for k,v in row['results'].items()})
    template=Path(__file__).with_suffix('.html').read_text()
    return template.replace('/*TRIALS*/{}',json.dumps(data,separators=(',',':')))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('outputs',nargs='+',type=Path)
    parser.add_argument('--partial',action='store_true')
    parser.add_argument('--live',action='store_true',help='Publish reviewed rebuilds only')
    args=parser.parse_args()
    for dest in args.outputs:
        page=reviewed(args.root,dest) if args.live else build(args.root,args.partial)
        dest.parent.mkdir(parents=True,exist_ok=True)
        stage=dest.with_suffix('.html.new')
        stage.write_text(page)
        stage.replace(dest)
