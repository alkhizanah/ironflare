import base64,json,html,io,csv,os,mmap
from PIL import Image
from pathlib import Path
from datetime import date
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from aframe import checked_pick, names
r=Path(__file__).resolve().parents[2]/'zig-out/environment-review/edits323'
dest=Path.home()/'Downloads'/'Ironflare-After'

titles=json.loads((r/'titles.json').read_text())
scenes,props=titles['changes'],titles['props']
assert len(scenes)==175 and len(props)==323
views={l.split()[0].replace('_','-'):l.split()[0] for l in (r.parent/'views.txt').read_text().splitlines() if l and l[0]!='#'}
assert len(views)==len(scenes)
with (r/'checklist.csv').open(newline='') as source:
 checklist={'prop-'+row['id']:row for row in csv.DictReader(source)}
assert all(checklist[p['id']]['asset']==p['title'].split(' · ')[1] for p in props)

# Only reviewed high-detail front views replace existing studio and game pairs.
# A staged Blender scene can already belong to the next iteration. Embed
# exactly the reviewed WebP published to the comparison viewer.
published=Path(os.environ.get('IRONFLARE_REFSHOTS',Path.home()/'ssd/ironflare/refshots'))/'image-to-3d/models'
studies={}
for key,row in checklist.items():
 method=(row.get('studio_pick') or '').strip()
 if not checked_pick(row,published):continue
 sheet_name,model,_=names(row['id'],row['asset'])
 front=published/f'{model}-{method}-high-front.webp'
 if not front.is_file():
  raise FileNotFoundError(f'Missing published prop study: {front}')
 site='http://100.100.87.57:8742/image-to-3d'
 sheet=sheet_name+'.png'
 if not (published.parent/'references'/sheet).is_file():
  raise FileNotFoundError(f'Missing four-view sheet: {sheet}')
 studies[key]=(front,f'{site}/models/{model}.html',f'{site}/references/{sheet}')

def render(key):
 if key in studies:
  return studies[key][0].read_bytes()
 if key.startswith('prop-'):
  target=r/'tiers'/(key[5:]+'-2.webp')
  with Image.open(target) as pic:assert pic.size==(1024,576)
  return target.read_bytes()
 filename=r/'scenes'/(views[key]+'.png')
 # Re-encode a scene only after a new frame has replaced its source.
 cache=Path(os.environ['TMPDIR'])/'ironflare-after-cache'
 cache.mkdir(exist_ok=True)
 cached=cache/(views[key]+'.webp')
 if cached.exists() and cached.stat().st_mtime_ns>=filename.stat().st_mtime_ns:
  return cached.read_bytes()
 assert 'Failed to load model mesh' not in filename.with_suffix('.log').read_text(errors='ignore')
 with Image.open(filename) as im:
  assert im.size==(1920,1080)
  f=io.BytesIO();im.convert('RGB').save(f,'WEBP',quality=91,method=3)
  cached.write_bytes(f.getvalue())
  return f.getvalue()
name=lambda x:x['title'].split(' · ')[0]
maps=['Frontier Town']+sorted(set(map(name,scenes))-{'Frontier Town'})
slug=lambda m:m.lower().replace(' ','-')
# Reuse the same embedded figures in the newest strip, with their map labels.
def updated(key):
 image=studies[key][0] if key in studies else r/'game'/(key[5:]+'-a.jpg')
 return image.stat().st_mtime_ns
latest=sorted((x['id'] for x in props),key=updated,reverse=True)[:8]
def page(path,groups,tier='high'):
 with path.open('w') as f:
  f.write('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Ironflare · After</title>
<style>*{box-sizing:border-box}body{background:#121517;color:#f5f4ec;margin:auto;font:16px/1.45 system-ui;max-width:1600px;padding:3vw}h1{font-size:clamp(32px,5vw,74px);margin:0;letter-spacing:-.05em}h2{font-size:2rem;margin-top:2.4em;border-top:1px solid #434945;padding-top:1em}p,figcaption{color:#c2c7c5}a{color:#b6e4bf;text-decoration:none;margin-right:1.25em;display:inline-block;padding:.4em 0}img{width:100%;height:auto;display:block;background:#202525}figure{margin:0 0 1.5em}figcaption{margin:.5em 0 0}.studio{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:1em}figure:target{outline:2px solid #b6e4bf}small{color:#b6e4bf;letter-spacing:.1em}button{font:inherit;background:#273730;color:#caf0ce;border:1px solid #57705c;border-radius:.35rem;padding:.3em .75em;margin-top:.5em;cursor:pointer}button:hover,button:focus-visible{background:#43594a}.studio figure:target{grid-column:1/-1}.studio figcaption a{padding:0;margin:0}</style><body id="top"><small>IRONFLARE &nbsp; / &nbsp; '''+tier.upper()+''' DETAIL</small><h1>After</h1>''')
  f.write('<p>'+str(sum(name(x) in groups for x in scenes))+' in-game captures &nbsp; · &nbsp; '+str(sum(name(x) in groups for x in props))+' studio previews &nbsp; · &nbsp; '+date.today().strftime('%d %b %Y')+'</p><nav>'+''.join(f'<a href="#{slug(m)}">{m}</a>' for m in groups)+'</nav>')
  f.write('<section id="recent"><h3>Latest prop updates</h3><div class="studio"></div></section>')
  for m in groups:
   f.write(f'<h2 id="{slug(m)}">{m}</h2>')
   for label,rows,cls in [('In game',scenes,'game'),('Studio previews',props,'studio')]:
    f.write(f'<h3>{label}</h3><div class="{cls}">')
    for x in rows:
     if name(x)!=m: continue
     title=html.escape(x['title'])
     key=html.escape(x['id'].removesuffix('-high'))
     f.write(f'<figure id="{key}"><img loading="lazy" decoding="async" alt="{title}" src="data:image/webp;base64,')
     f.write(base64.b64encode(render(key)).decode())
     if key in studies:
      link=html.escape(studies[key][1])
      sheet=html.escape(studies[key][2])
      f.write(f'"><figcaption><a href="#{key}">{title}</a> · Blender study · <a href="{link}">Rotate in 3D</a> · <a href="{sheet}">Four-view reference</a></figcaption></figure>\n')
     elif cls=='studio':
      game=r/'ingame'/(key[5:]+'.webp')
      assert game.stat().st_size>1000
      f.write(f'"><figcaption><a href="#{key}">{title}</a></figcaption><button type="button" data-other="data:image/webp;base64,')
      f.write(base64.b64encode(game.read_bytes()).decode())
      f.write('">View in game</button></figure>\n')
     else:
      f.write(f'"><figcaption>{title}</figcaption></figure>\n')
    f.write('</div>')
   f.write('<a href="#top">Back to maps ↑</a>')
  f.write('''<script>
for (const id of '''+json.dumps(latest)+''') {
 const figure=document.getElementById(id)
 if(figure){
    document.querySelector('#recent .studio').append(figure)
    const img=figure.querySelector('img'),button=figure.querySelector('button')
    if(!button)continue
    const studio=img.getAttribute('src')
    img.src=button.dataset.other
    button.dataset.other=studio
    button.textContent='View in studio'
 }
}
document.addEventListener("click",event=>{
 const b=event.target.closest("button[data-other]")
 if(!b)return
 const i=b.parentNode.querySelector("img")
 const old=i.getAttribute("src")
 i.src=b.dataset.other
 b.dataset.other=old
 b.textContent=b.textContent==="View in game"?"View in studio":"View in game"
})
</script></body></html>''')
 print(path,path.stat().st_size,flush=True)

output=dest.with_suffix('.html')
temp=output.with_suffix('.html.new')
page(temp,maps)
assert temp.stat().st_size>2000000
# Check the saved HTML against the actual reviewed renders before replacing
# the owner's copy. Never use a stale image from the earlier studio gallery.
with temp.open('rb') as source, mmap.mmap(source.fileno(),0,access=mmap.ACCESS_READ) as data:
 for key,(image,viewer,sheet) in studies.items():
  figure=data.find(f'<figure id="{key}">'.encode())
  assert figure>=0,key
  start=data.find(b'base64,',figure)+7
  expected=base64.b64encode(image.read_bytes())
  end=start+len(expected)
  assert data[start:end]==expected and data[end]==34,key
  links=data[end:data.find(b'</figure>',end)]
  assert viewer.encode() in links and sheet.encode() in links,key
temp.replace(output)
print(output,flush=True)
