"""Resolve the owner's gallery IDs and quadrant numbers for the review server only."""
from pathlib import Path
from PIL import Image
import hashlib,json,re,csv
e=Path(__file__).resolve().parents[2]/'zig-out/environment-review/edits323'
root=Path.home()/'feedback/final'
out=e/'references';out.mkdir(exist_ok=True)
mapping={k.replace('_','-'):v for p in e.parent.glob('refs-*.json') for k,v in json.loads(p.read_text()).items()}
index={r['code']:r for r in csv.DictReader((e.parent/'inventory/reference-index.csv').open())}
data={}
def prepare(value):
 rel,_,q=value.partition('#')
 path=(root/rel).resolve(strict=True)
 assert root in path.parents
 dst=out/(hashlib.sha256(value.encode()).hexdigest()[:16]+'.webp')
 if not dst.exists():
  with Image.open(path) as im:
   if q:
    x,y=(s//2 for s in im.size)
    i=['TL','TR','BL','BR'].index(q);a=i%2*x;b=i//2*y
    im=im.crop((a+2,b+2,a+x-2,b+y-2))
   im.convert('RGB').save(dst,quality=93,method=2)
 return {'path':str(dst),'source':str(path),'quadrant':q}
for key,v in mapping.items():
 data[key]=dict(**prepare(v),label=Path(v.partition('#')[0]).stem)
for line in (root/'Ironflare-323.md').read_text().splitlines():
 m=re.search(r'#(prop-\d+) .*\[(Atlas|Racing) (\d+)(.*?) · (.+?)\]',line)
 if not m:continue
 key,kind,num,where,title=m.groups()
 code=str(int(num)) if kind=='Atlas' else 'R'+num+'.'+str(1+['upper left','upper right','lower left','lower right'].index(where.strip()))
 row=index.get(code) or index['R'+str(int(num))+'.'+code.split('.')[1]]
 value=row['map_file'] or (('Ironflare-Racing-Closeups/' if kind=='Racing' else 'Ironflare-Closeups/')+row['closeup']+'#'+row['quadrant'])
 data[key]=dict(**prepare(value),label=f'{kind} {num}{where} · {title}',tile=str(e/'compare'/(key[5:]+'-ref.webp')))
assert len(data)==498,len(data)
assert all((not v.get('tile') or Path(v['tile']).exists()) for v in data.values())
(out/'index.json').write_text(json.dumps(data))
print(len(data),len(set(r['path'] for r in data.values())))
