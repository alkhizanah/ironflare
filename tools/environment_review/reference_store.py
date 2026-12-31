"""Keep full-resolution turnaround sheets and their prompts outside zig-out."""
import hashlib
import fcntl
from pathlib import Path

from PIL import Image


def preserve(sheet, archive):
    prompt = sheet.with_name(sheet.stem + '-prompt.txt')
    with Image.open(sheet) as image:
        image.verify()
    files = [(p.name, p.read_bytes()) for p in (sheet, prompt)]
    if not files[1][1].strip():
        raise ValueError(f'Empty prompt for {sheet}')
    # A revised image or prompt gets its own complete pair. Never replace an
    # older reference, even when the public viewer has moved to a new version.
    target = archive
    if any((target / n).exists() and (target / n).read_bytes() != data for n, data in files):
        revision = hashlib.sha256(b''.join(data for _, data in files)).hexdigest()
        target = archive / 'versions' / sheet.stem / revision
    target.mkdir(exist_ok=True, parents=True)
    # Multiple prop workers can finish at once. Record each verified file
    # exactly once, retaining the original checksum for every earlier version.
    with (archive / 'SHA256SUMS').open('a+') as index:
        fcntl.flock(index, fcntl.LOCK_EX)
        index.seek(0)
        known = set(index)
        for name, data in files:
            path = target / name
            if not path.exists():
                with path.open('xb') as f:
                    f.write(data)
            if path.read_bytes() != data:
                raise OSError(f'Archive verification failed for {path}')
            line = f'{hashlib.sha256(data).hexdigest()}  {path.relative_to(archive)}\n'
            if line not in known:
                index.write(line)
    return target / sheet.name


if __name__ == '__main__':
    source = Path('zig-out/environment-review/rebuild323/references')
    archive = Path.home() / 'ssd/ironflare/rebuild323/references'
    sheets = sorted(source.glob('[0-9][0-9][0-9]-*.png'))
    for sheet in sheets:
        preserve(sheet, archive)
    print(f'Verified {len(sheets)} sheets and prompts in {archive}')
