"""Publish the isolated four-way prop trials after validating each Blender / GLB pair."""
import argparse
import hashlib
import io
import html as markup
import re
import json
from pathlib import Path
import struct
import shutil
import csv
from PIL import Image
from reference_store import preserve
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'blender/assets/rebuild323'))
from review_cameras import ANGLES, CUSTOM as CAMERAS

NAMES = {'mif':'MifBlender', 'dfkit':'dfkit', 'asset':'Blender Asset Studio', 'studio':'Blender Studio'}
TIERS = {'low':('',1), 'medium':('-medium',1.5), 'high':('-high',2)}
VIEWS = ('front','rear','entry','back','left','right')
SOURCE = Path.home() / 'ssd/ironflare/rebuild323'
REVIEW = Path('zig-out/environment-review')


TITLES = {'001':'Alpine A-frame', '002':'Alpine rescue sled', '003':'Alpine log barn',
          '004':'Ski lift station', '005':'Snow-covered bench', '006':'Snowboard rack',
          '007':'Snow-covered boulders', '008':'Alpine cabin', '009':'Stone cairn',
          '010':'Ski lift chair', '011':'Alpine chalet', '012':'Stacked cordwood',
          '013':'Storage tank', '014':'Alpine snow fence', '015':'Trail signpost',
          '016':'Campfire pit', '017':'Twin floodlights', '018':'Snow fort',
          '019':'Alpine larch', '020':'Notched log cabin', '021':'Stacked roundwood',
          '022':'Alpine lookout', '023':'Weather mast',
          '024':'Granite outcrop', '025':'Ski patrol hut', '026':'Picnic table',
          '027':'Snow-covered pine', '028':'Snow probe and shovel', '029':'Lift pylon',
          '030':'Ranger booth', '031':'Mountain refuge', '032':'Lift cables',
          '033':'Ski rack', '034':'Skis and poles', '035':'Split rock slab',
          '036':'Alpine spruce', '037':'Start hut', '038':'Wooden toboggan',
          '039':'Upper lift station', '040':'Timber trough', '041':'Washhouse',
          '042':'Alpine wayfinder', '043':'Island palm', '044':'Bulk bag',
          '045':'Interlocking road barrier', '046':'Precast blocks',
          '047':'Blue cargo container', '048':'Green cargo container', '049':'Red cargo container',
          '050':'Site offices', '051':'Traffic cone', '052':'Concrete core',
          '053':'Tower crane', '054':'Storage drums', '055':'Site fence',
          '056':'Wall formwork', '057':'Steel frame', '058':'Structural bay',
          '059':'Site generator', '060':'Gravel pile', '061':'Site hoarding',
          '062':'Bulk liquid tank', '063':'Mobile floodlight', '064':'Portable signal lights',
          '065':'Concrete mixer', '066':'Wrapped pallet', '067':'Pedestrian barrier',
          '068':'Steel sheet piling', '069':'Drainage pipes', '070':'Precast beams',
          '071':'Rebar cages', '072':'Sand pile', '073':'Stacked sandbags',
          '074':'Scaffold tower', '075':'Scaffold tubes', '076':'Direction sign',
          '106':'Woodland fern', '213':'Island house'}
VIEWS_BY_ID = {
    '002': {'front':['Tow end',0,0], 'rear':['Rear',1,0], 'left':['Side',0,1], 'roof':['Above',1,1]},
    '106': {'entry':['Front',0,0], 'back':['Back',1,0], 'left':['Side',0,1], 'roof':['Above',1,1]},
}
ELEVATIONS = {'entry':['Front',0,0], 'back':['Back',1,0], 'left':['Left',0,1], 'right':['Right',1,1]}


# Uniform magnification and translation in frame percentages for each
# quadrant. Never stretch the artwork or change the rendered camera.
# Order follows ELEVATIONS above. Keep per-model data out of unrelated pages.
ALIGN = {
    '063': [(.94,0,.7)]*4,
    '064': [(.975,0,1.3)]*2 + [(.954,0,1.4)]*2,
    '065': [(.976,-.9,1.8),(.981,.7,1.6),(.94,-.8,1.9),(.944,.1,2.5)],
    '066': [(1.115,-.1,4.2),(1.119,-.1,4.2),(1.086,.3,3.9),(1.086,.1,4)],
    '067': [(1.085,0,.9),(1.083,-.2,.7),(1.086,.5,6.4),(1.081,-.1,6.5)],
    '069': [(.983,-.2,2.8),(.985,-.3,4.5),(.91,0,3),(.91,0,3)],
    '070': [(.943,.3,2.2),(.948,-.5,2.4),(1.14,-.2,4.7),(1.14,1.9,4.2)],
    '072': [(.84,1,-.9),(.84,-2,-.5),(.85,-.5,2.4),(.86,.2,4.1)],
    '073': [(.971,-.1,.2),(.971,-.2,.4),(1.449,.3,1.5),(1.394,-.5,3.1)],
    '074': [(1.1,-.1,1.9),(1.1,0,2.2),(1.065,.2,.8),(1.065,-.1,.8)],
    '075': [(.955,.2,-1),(.957,0,-1.5),(1.061,-.3,-1.4),(1.059,.2,-1.3)],
    '076': [(1.042,0,-.6),(1.046,-.1,-.6),(.992,.1,.3),(.992,-.4,.5)],
    '068': [(1.049,0,-.5)]*2 + [(1.079,-1.5,3.3),(1.081,1.5,3.4)],
    '071': [(.968,-.4,-.6),(.961,.2,.5),(.939,-1.9,3.1),(.981,2.1,1.6)],
    '055': [(1.018,0,-3)]*2 + [(1.04,0,3)]*2,
    '059': [(1.014,-.5,1.5),(1.018,.4,1.6),(.94,-.2,5.9),(1.009,.3,3.3)],
    '060': [(1,.4,-3.6),(1,.1,-2.7),(1.06,1,-2.5),(1.045,.5,-2.7)],
    '061': [(1.029,0,0)]*2 + [(1.21,1.4,1.7),(1.21,-1.2,1.7)],
    '062': [(.964,.6,5.1),(.992,-.3,4.1),(.98,0,4.6),(.939,.8,6.4)],
    '039': [(.91,.1,1.9),(.912,-.3,2.4),(.926,-.5,2),(.927,-.5,2.2)],
    '057': [(.96,-.3,.8),(1.017,-.4,1.1),(1.22,-3.3,2.8),(1.23,1.8,3.5)],
    '058': [(1.02,.8,2.8),(1.027,-.9,3),(1,0,.9),(1,0,.9)],
    '045': [(0.97,0,0),(.976,0,0),(1.48,0,4.5),(1.56,0,2.2)],
    '046': [(.99,0,2.4),(.99,0,2.4),(1.50,3.3,4.5),(1.51,2.3,4.4)],
    '047': [(.96,-.4,-3.1),(.96,.5,-3.1),(1.105,.8,.2),(1.105,3,.2)],
    '048': [(.96,-.4,-3.1),(.96,.4,-3.1),(1.105,-.6,.2),(1.105,1.8,.2)],
    '049': [(.94,-.2,-1.8),(.94,1.6,-1.7),(1.103,-1.7,2.4),(1.103,1.9,2.4)],
    '050': [(.94,.3,1.6),(.963,-1.2,2.1),(1.19,-5,2.4),(1.19,2,6.3)],
    '051': [(.984,0,3)] * 4,
    '052': [(1.075,0,1)]*2 + [(1.049,0,2.1)]*2,
    '053': [(.94,.8,0),(.94,-1,0),(.82,0,1.2),(.922,0,0)],
    '054': [(1.058,0,2)]*2 + [(1.06,0,2.3)]*2,
    '056': [(1.025,0,.8),(1,-.5,2.1),(1,-4.6,.6),(1,4.6,.6)],
}


def names(number,asset):
    base = re.sub(r'[^a-z0-9.-]+','-',asset.split('/')[-1].lower())
    sheet = number+'-'+base
    return sheet, ('aframe' if number=='001' else sheet), TITLES.get(number,base.replace('-',' ').title())


def review_version(out, number, asset, method):
    """Fingerprint the published pick, including what the browser displays."""
    sheet, slug, _ = names(number, asset)
    digest = hashlib.sha256()
    paths = [out/(slug+'.html'), out/f'{slug}-{method}-viewer.glb',
             out.parent/'references'/(sheet+'.webp'),
             out.parent/'references'/(sheet+'-original.webp')]
    views = tuple(dict.fromkeys((*VIEWS, *VIEWS_BY_ID.get(number, {}))))
    for tier in TIERS:
        prefix = f'{slug}-{method}-{tier}'
        paths.append(out/(prefix+'.glb'))
        paths.extend(out/f'{prefix}-{v}.webp' for v in views)
    for path in paths:
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def checked_pick(row, models):
    """A changed study must pass the visual check before either gallery can use it."""
    if row.get('rebuild_status') != 'isolated 3D reviewed':
        return False
    if row.get('final_check') != 'isolated revision checked':
        return False
    current = review_version(models, row['id'], row['asset'], row['studio_pick'])
    if row.get('review_version') != current:
        raise ValueError(f"Review required for changed prop #{row['id']}")
    return True


def verify(glb, spec, cap):
    raw = glb.read_bytes()
    tag, version, length, n, kind = struct.unpack_from('<4sIII4s', raw)
    assert (tag,version,length,kind) == (b'glTF',2,len(raw),b'JSON'), glb
    doc = json.loads(raw[20:20+n])
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert all('bufferView' in image for image in doc['images'])
    assert all('baseColorTexture' in mat['pbrMetallicRoughness'] for mat in doc['materials']), glb
    primitives = [p for node in doc['nodes'] if 'mesh' in node
                  for p in doc['meshes'][node['mesh']]['primitives']]
    attrs = doc['accessors']
    count = 0
    for p in primitives:
        assert p.get('mode',4)==4 and {'POSITION','TEXCOORD_0','NORMAL'} <= p['attributes'].keys()
        size=attrs[p['indices']]['count']
        assert size%3==0
        count+=size//3
    assert 0 < count <= cap, (glb,count,cap)
    xyz = [attrs[p['attributes']['POSITION']] for p in primitives]
    lo = [min(acc['min'][i] for acc in xyz) for i in range(3)]
    hi = [max(acc['max'][i] for acc in xyz) for i in range(3)]
    measured=[lo[0],-hi[2],lo[1],hi[0],-lo[2],hi[1]]
    assert max(abs(a-b) for a,b in zip(measured,spec['lo']+spec['hi']))<.002,(glb,measured)
    return count


def viewer_bundle(out, method, tiers, slug="aframe"):
    """Pack three independent mesh nodes with one copy of their shared albedos.

    Only used by the turntable. The standalone Blender and GLB exports stay intact.
    The prop recipes export one static mesh, one buffer and base-color maps.
    """
    bundle = dict(asset={'version':'2.0'}, scene=0, scenes=[{'nodes':[]}],
                  meshes=[], nodes=[], materials=[], textures=[], images=[],
                  accessors=[], bufferViews=[], buffers=[])
    blob = bytearray()
    for tier in ('high', 'medium', 'low'):
        raw = (out / tiers[tier]['glb']).read_bytes()
        n = struct.unpack_from('<I', raw, 12)[0]
        doc = json.loads(raw[20:20+n])
        assert len(doc['nodes']) == len(doc['meshes']) == 1
        assert doc['nodes'][0]['mesh'] == 0
        for key in ('samplers', 'extensionsUsed', 'extensionsRequired'):
            if key in doc:
                assert bundle.setdefault(key, doc[key]) == doc[key]
        # The high export contains the union of textures, sometimes in a
        # different order than Low. Resolve by name and verify the image bytes.
        images = {i['bufferView'] for i in doc['images']}
        mapping = {}
        for i, view in enumerate(doc['bufferViews']):
            if tier != 'high' and i in images:
                continue
            start = 28+n+view.get('byteOffset',0)
            mapping[i] = len(bundle['bufferViews'])
            bundle['bufferViews'].append(dict(view, byteOffset=len(blob)))
            blob.extend(raw[start:start+view['byteLength']])
            blob.extend(b'\0' * (-len(blob)%4))
        if tier == 'high':
            bundle['images'] = doc['images']
            bundle['textures'] = doc['textures']
            bundle['materials'] = doc['materials']
        by_name = {mat['name']:i for i,mat in enumerate(bundle['materials'])}
        materials = []
        for mat in doc['materials']:
            idx = by_name[mat['name']]
            tex = mat['pbrMetallicRoughness']['baseColorTexture']
            source = doc['textures'][tex['index']]['source']
            old = doc['bufferViews'][doc['images'][source]['bufferView']]
            start = 28+n+old.get('byteOffset',0)
            tex['index'] = bundle['materials'][idx]['pbrMetallicRoughness']['baseColorTexture']['index']
            assert mat == bundle['materials'][idx]
            shared = bundle['textures'][tex['index']]['source']
            view = bundle['bufferViews'][bundle['images'][shared]['bufferView']]
            pos = view['byteOffset']
            assert raw[start:start+old['byteLength']] == blob[pos:pos+view['byteLength']]
            materials.append(idx)
        offset = len(bundle['accessors'])
        for acc in doc['accessors']:
            assert 'sparse' not in acc
            bundle['accessors'].append(dict(acc, bufferView=mapping[acc['bufferView']]))
        mesh = doc['meshes'][0]
        for prim in mesh['primitives']:
            prim['material'] = materials[prim['material']]
            prim['indices'] += offset
            prim['attributes'] = {k:v+offset for k,v in prim['attributes'].items()}
        bundle['scenes'][0]['nodes'].append(len(bundle['nodes']))
        bundle['nodes'].append(dict(doc['nodes'][0], mesh=len(bundle['meshes']), name=tier))
        bundle['meshes'].append(mesh)
    bundle['buffers'].append(dict(byteLength=len(blob)))
    header = json.dumps(bundle, separators=(',',':')).encode()
    header += b' ' * (-len(header)%4)
    path = out / f'{slug}-{method}-viewer.glb'
    tmp = path.with_suffix('.writing')
    with tmp.open('wb') as f:
        f.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(blob), len(header), b'JSON'))
        f.write(header)
        f.write(struct.pack('<I4s', len(blob), b'BIN\0'))
        f.write(blob)
    tmp.replace(path)
    return path.name


def publish(dest, pick, draft, only_pick=False, number='001', note=''):
    spec = json.loads((SOURCE/'spec.json').read_text())[number]
    sheet_name,slug,title = names(number,spec['asset'])
    angles = VIEWS_BY_ID.get(number,ELEVATIONS)
    views = list(dict.fromkeys([*VIEWS,*angles]))
    methods = [pick] if only_pick else list(dict.fromkeys([pick, *NAMES]))
    if not draft:
        # Validate all of the competing studies before replacing even one
        # published image. Artists may still be rendering the other methods.
        for method in methods:
            for suffix, _ in TIERS.values():
                stem = SOURCE / method / (number + suffix)
                updated = stem.with_suffix('.blend').stat().st_mtime_ns
                for view in views:
                    frame = stem.with_name(f'{stem.name}-{view}.png')
                    if frame.stat().st_mtime_ns < updated:
                        raise ValueError(f'Stale render: {frame}')
    if draft:
        # A partial build must never replace an already reviewed page.
        dest = dest/'drafts'/slug
    out = dest/'models'
    out.mkdir(parents=True,exist_ok=True)
    ref = dest/'references'
    ref.mkdir(exist_ok=True)
    src = REVIEW/'rebuild323/references'/(sheet_name+'.png')
    if not src.exists():
        src = SOURCE/'references'/src.name
    preserve(src, SOURCE/'references')
    for file in [src,src.with_name(sheet_name+'-prompt.txt')]:
        if not (ref/file.name).exists() or (ref/file.name).stat().st_mtime_ns<file.stat().st_mtime_ns:
            shutil.copyfile(file,ref/file.name)
    with Image.open(src) as sheet:
        ratio = sheet.width/sheet.height
        sheet.save(ref/(sheet_name+'.webp'),quality=91,method=4)
    photo = REVIEW/'edits323/compare'/(number+'-ref.webp')
    shutil.copyfile(photo,ref/(sheet_name+'-original.webp'))
    def store(file,name):
        target = out/name
        if target.is_file() and target.stat().st_mtime_ns >= file.stat().st_mtime_ns:
            return name
        tmp = target.with_suffix('.writing')
        if name.endswith('.webp'):
            with Image.open(file) as im:
                im.save(tmp,format='WEBP',quality=94,method=4)
        else:
            # Both the review store and web root normally reside on the SSD.
            # Keep the published copy independent of later Blender writes.
            shutil.copyfile(file,tmp)
        tmp.replace(target)
        return name
    captured = json.loads((SOURCE/'before'/f'{number}.stats.json').read_text())
    assert captured['asset'] == spec['asset']
    low_cap = min(spec['cap'], captured['triangles'])
    before={v:store(SOURCE/'before'/f'{number}-{v}.png',f'{slug}-before-{v}.webp') for v in views}
    results={}
    for method in methods:
        folder=SOURCE/method
        tiers={}
        for tier,(suffix,factor) in TIERS.items():
            cap=low_cap if tier=='low' else int(spec['cap']*factor)
            name=number+suffix
            glb=folder/(name+'.glb')
            blend=folder/(name+'.blend')
            stats=folder/(name+'.stats.json')
            count=verify(glb,spec,cap)
            if not draft:
                info=json.loads(stats.read_text())
                assert count==info['triangles'] and info['cap']==int(spec['cap']*factor)
            prefix=f'{slug}-{method}-{tier}'
            images={}
            for view in views:
                file=folder/f'{name}-{view}.png'
                if draft and not file.is_file():
                    file=folder/(number+'-front.png')
                if not draft:
                    assert file.stat().st_mtime_ns>=blend.stat().st_mtime_ns, f'Stale render: {file}'
                images[view]=store(file,prefix+'-'+view+'.webp')
            tiers[tier]=dict(triangles=count,cap=cap,glb=store(glb,prefix+'.glb'),
                blend=store(blend,prefix+'.blend'),images=images,before=before,size=round(glb.stat().st_size/1e6,2))
            print(method,tier,count,cap,flush=True)
        results[method]=dict(name=NAMES[method]+(' · Pick' if method==pick else ''),
                             viewer=viewer_bundle(out,method,tiers,slug),tiers=tiers)
    html=Path(__file__).with_suffix('.html').read_text()
    # Use the same named camera orientations for the GLB and still comparisons.
    config = dict(lo=spec['lo'],hi=spec['hi'],id=number,views=angles,ratio=ratio,
                  headings={k:CAMERAS.get(number,{}).get(k,ANGLES[k]) for k in angles})
    if number in ALIGN:
        config['align'] = dict(zip(ELEVATIONS,ALIGN[number],strict=True))
    html = html.replace('/*DATA*/{}',json.dumps(results,separators=(',',':')))
    html = html.replace('/*CONFIG*/{}',json.dumps(config,separators=(',',':')))
    html = html.replace('@TITLE@',markup.escape(title)).replace('@SHEET@',sheet_name)
    html = html.replace('@ASSET@',markup.escape(spec['asset'])).replace('@ID@',number)
    html = html.replace('@NOTE@',markup.escape(note))
    if number in ('004','010','029','032','039'):
        # The fitted cables are study files in world space. Avoid implying
        # that the single unloaded GLB includes grade-specific fitting.
        links = []
        for label, image in [('Both stations on a display stand', 'terminal-both-high'),
                             ('Valley exit', 'terminal-base-high'), ('Summit inlet', 'terminal-top-high'),
                             ('Roller contact', 'roller-banks'), ('Tier comparison', 'bank-tiers'),
                             ('Five spans and chair grips', 'lift-overview')]:
            proof = SOURCE / 'lift-fit' / (image+'.png')
            if proof.exists():
                name = store(proof, 'lift-'+proof.name)
                links.append(f'<a href="{name}" target="_blank">{label} ↗</a>')
        if links:
            proof_links = ' &nbsp; · &nbsp; '.join(links)
            html = html.replace('</footer>', f'<p>Offline lift assembly &nbsp; {proof_links}</p></footer>')
    tmp=out/(slug+'.writing')
    tmp.write_text(html)
    tmp.replace(out/(slug+'.html'))
    if not draft and not only_pick:
        state=REVIEW/'edits323/checklist.csv'
        with state.open(newline='') as f:
            rows=list(csv.DictReader(f))
        row=next(r for r in rows if r['id']==number)
        assert len(rows)==323 and row['asset']==spec['asset']
        choice=results[pick]['tiers']
        # A successful export cannot stand in for visual inspection. Any
        # change to the chosen model, reference or viewer reopens the check.
        if 'final_check' not in row:
            for item in rows:
                item.update(final_check='pending',audit_finding='',review_version='')
        if row['review_version'] != review_version(out,number,spec['asset'],pick):
            row.update(final_check='rechecking',review_version='')
        row.update(rebuild_status='isolated 3D reviewed',studio_pick=pick,
            candidate_path=str(SOURCE/pick/(number+'-high.blend')),
            candidate_triangles='/'.join(str(v['triangles']) for v in choice.values()),
            candidate_review=f'Four workflows, three detail levels. Checked against {src.name}. {note} Runtime review pending.')
        buf=io.StringIO(newline='')
        writer=csv.DictWriter(buf,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        pending=state.with_suffix('.pending')
        pending.write_bytes(buf.getvalue().encode())
        pending.replace(state)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dest',type=Path)
    parser.add_argument('--pick',choices=NAMES,required=True)
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--only-pick',action='store_true')
    parser.add_argument('--id', default='001')
    parser.add_argument('--note',default='')
    args=parser.parse_args()
    publish(args.dest,args.pick,args.draft,args.only_pick,args.id.zfill(3),args.note)
