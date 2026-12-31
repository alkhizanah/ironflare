"""Check the live studies and the actual images embedded in Ironflare-After.

Read-only by default. Use --reviewed with individual gallery IDs only after
visually comparing the finished GLBs and renders to their source references.
After visual inspection, run --reviewed on the selected IDs, regenerate both
galleries with trials.py --live and after.py, then run with no IDs to check
both final outputs. A technical pass alone never approves a model.
"""
import argparse
import base64
import csv
from contextlib import ExitStack
import filecmp
import io
import mmap
import os
from pathlib import Path
import sys

from aframe import NAMES, REVIEW, SOURCE, TIERS, VIEWS, VIEWS_BY_ID, names, review_version


def verify(row, site, gallery, after):
    key = row['id']
    pick = row['studio_pick']
    sheet, slug, _ = names(key, row['asset'])
    models = site / 'image-to-3d/models'
    ref = models.parent / 'references'
    page = f'/image-to-3d/models/{slug}.html'.encode()
    if gallery is not None and page not in gallery:
        raise ValueError('missing /real/ link')
    source = REVIEW / 'rebuild323/references'
    for ext in ('.png', '-prompt.txt'):
        name = sheet + ext
        original = source / name
        if not original.exists():
            original = SOURCE / 'references' / name
        if not filecmp.cmp(original, ref / name, shallow=False):
            raise ValueError('mismatched ' + name)
    if not filecmp.cmp(REVIEW / 'edits323/compare' / (key + '-ref.webp'),
                       ref / (sheet + '-original.webp'), shallow=False):
        raise ValueError('different original photograph')
    if after is not None:
        marker = f'<figure id="prop-{key}">'.encode()
        pos = after.find(marker)
        end = after.find(b'</figure>', pos)
        if pos < 0 or end < 0 or after.find(page, pos, end) < 0:
            raise ValueError('missing standalone figure or model link')
        start = after.find(b'base64,', pos, end) + 7
        image = models / f'{slug}-{pick}-high-front.webp'
        encoded = base64.b64encode(image.read_bytes())
        if after[start:start+len(encoded)+1] != encoded+b'"':
            raise ValueError('stale standalone render')
    # All four workflows are selectable in the viewer. Validate each download,
    # including alternatives that are absent from the standalone HTML.
    for method in NAMES:
        for tier, (suffix, _) in TIERS.items():
            prefix = f'{slug}-{method}-{tier}'
            stem = key + suffix
            for ext in ('.glb', '.blend'):
                if not filecmp.cmp(SOURCE / method / (stem+ext), models / (prefix+ext), shallow=False):
                    raise ValueError('stale download ' + prefix + ext)
            built = (SOURCE / method / (stem+'.blend')).stat().st_mtime_ns
            for view in dict.fromkeys((*VIEWS, *VIEWS_BY_ID.get(key, {}))):
                frame = SOURCE / method / f'{stem}-{view}.png'
                output = models / f'{prefix}-{view}.webp'
                if not built <= frame.stat().st_mtime_ns <= output.stat().st_mtime_ns:
                    raise ValueError('stale ' + output.name)
    return review_version(models, key, row['asset'], pick)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed', nargs='+', default=[], metavar='ID')
    parser.add_argument('--site', type=Path, default=Path(os.environ.get(
        'IRONFLARE_REFSHOTS', Path.home()/'ssd/ironflare/refshots')))
    parser.add_argument('--after', type=Path, default=Path.home()/'Downloads/Ironflare-After.html')
    args = parser.parse_args()
    requested = {k.zfill(3) for k in args.reviewed}
    state = REVIEW / 'edits323/checklist.csv'
    snapshot = state.read_bytes()
    rows = list(csv.DictReader(io.StringIO(snapshot.decode())))
    if {r['id'] for r in rows} != {f'{i:03}' for i in range(1,324)} or len(rows) != 323:
        raise ValueError('incomplete asset checklist')
    checked = set()
    failed = []
    with ExitStack() as stack:
        gallery = after = None
        if not requested:
            gallery = (args.site/'real/index.html').read_bytes()
            f = stack.enter_context(args.after.open('rb'))
            after = stack.enter_context(mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ))
        for row in rows:
            key = row['id']
            if requested and key not in requested:
                continue
            if row['rebuild_status'] != 'isolated 3D reviewed':
                continue
            try:
                version = verify(row, args.site, gallery, after)
                if key in requested:
                    row.update(final_check='isolated revision checked', review_version=version)
                elif row['final_check'] != 'isolated revision checked' or row['review_version'] != version:
                    raise ValueError('visual review required for this revision')
                checked.add(key)
            except (ValueError, OSError) as error:
                failed.append(key)
                print(key, error, file=sys.stderr)
    if failed or requested - checked:
        raise SystemExit('Unchecked revisions: ' + ', '.join(sorted(set(failed) | (requested-checked))))
    if requested:
        if snapshot != state.read_bytes():
            raise SystemExit('Checklist changed during review')
        target = state.with_suffix('.writing')
        with target.open('w', newline='') as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        target.replace(state)
    print(len(checked), 'verified revisions,', len(rows), 'checklist entries')


if __name__ == '__main__':
    main()
