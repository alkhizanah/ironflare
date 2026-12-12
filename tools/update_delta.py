#!/usr/bin/env python3
"""Build incremental updater assets from release packages."""

import argparse
import gzip
import hashlib
import json
import mmap
import shutil
import struct
import sys
import zipfile
from pathlib import Path


MAX_SIZE = 1 << 30
MAX_RECORDS = 65_536
CHUNK = 64 * 1024


def digest(file):
    with file.open("rb") as stream:
        sha = hashlib.sha256()
        for data in iter(lambda: stream.read(CHUNK), b""):
            sha.update(data)
        return sha.hexdigest()


def manifest(root, platform):
    if platform == "macos":
        executable = "Contents/MacOS/ironflare"
        directory = "Contents"
        candidates = list((root / directory).rglob("*"))
    else:
        executable = "bin/ironflare.exe" if platform == "windows" else "bin/ironflare"
        directory = "share/ironflare"
        candidates = [root / executable, *(root / directory).rglob("*")]
    if not (root / executable).is_file() or not (root / directory).is_dir():
        raise ValueError(f"Incomplete release payload in {root}")

    files = {}
    size = 0
    for file in sorted(candidates):
        if file.is_symlink():
            raise ValueError(f"Unsupported symlink in release: {file}")
        if not file.is_file():
            continue
        path = file.relative_to(root).as_posix()
        if len(path.encode("ascii")) > 1024:
            raise ValueError(f"Path exceeds updater limit: {path}")
        stat = file.stat()
        size += stat.st_size
        files[path] = [stat.st_size, digest(file), bool(stat.st_mode & 0o111)]
    if not files or len(files) > MAX_RECORDS or size > MAX_SIZE:
        raise ValueError("Tree exceeds updater limits")
    return files


def tree_patch(out, root, files, base):
    out.write(struct.pack("<8sI", b"IFTREE01", len(files)))
    for path, (size, digest_hex, executable) in files.items():
        earlier = base.get(path, [])
        changed = earlier[:2] != [size, digest_hex]
        flags = int(changed) | (2 if executable else 0)
        name = path.encode("ascii")
        out.write(struct.pack("<BHI", flags, len(name), size))
        out.write(bytes.fromhex(digest_hex))
        out.write(name)
        if changed:
            with (root / path).open("rb") as stream:
                shutil.copyfileobj(stream, out, CHUNK)


def zip_payload(data, info):
    offset = info.header_offset
    if data[offset:offset + 4] != b"PK\x03\x04":
        raise ValueError(f"Invalid ZIP header for {info.filename}")
    name_len, extra_len = struct.unpack_from("<HH", data, offset + 26)
    start = offset + 30 + name_len + extra_len
    if start + info.compress_size > len(data):
        raise ValueError(f"Invalid ZIP payload for {info.filename}")
    return start


def equal_bytes(new, old, start, previous, length):
    for offset in range(0, length, CHUNK):
        count = min(CHUNK, length - offset)
        if new[start + offset:start + offset + count] != old[previous + offset:previous + offset + count]:
            return False
    return True


def apk_operations(new, new_zip, old, old_zip):
    old_files = {entry.filename: entry for entry in old_zip.infolist()}
    copied = []
    for entry in new_zip.infolist():
        previous = old_files.get(entry.filename)
        if previous is None or entry.compress_size < 1024:
            continue
        if (entry.CRC, entry.compress_type, entry.compress_size) != (
                previous.CRC, previous.compress_type, previous.compress_size):
            continue
        start = zip_payload(new, entry)
        old_start = zip_payload(old, previous)
        if equal_bytes(new, old, start, old_start, entry.compress_size):
            copied.append((start, entry.compress_size, old_start))

    position = 0
    for start, size, old_start in sorted(copied):
        if start < position:
            raise ValueError("Overlapping APK ranges")
        if start > position:
            yield (1, start - position, position)
        yield (0, size, old_start)
        position = start + size
    if position < len(new):
        yield (1, len(new) - position, position)


def apk_patch(out, new_path, old_path):
    with new_path.open("rb") as new_file, old_path.open("rb") as old_file, \
            mmap.mmap(new_file.fileno(), 0, access=mmap.ACCESS_READ) as new, \
            mmap.mmap(old_file.fileno(), 0, access=mmap.ACCESS_READ) as old, \
            zipfile.ZipFile(new_file) as new_zip, zipfile.ZipFile(old_file) as old_zip:
        operations = list(apk_operations(new, new_zip, old, old_zip))
        if len(operations) > MAX_RECORDS:
            raise ValueError("APK patch exceeds updater record limit")
        out.write(struct.pack("<8sI", b"IFAPK001", len(operations)))
        for opcode, size, offset in operations:
            out.write(struct.pack("<BI", opcode, size))
            if opcode == 0:
                out.write(struct.pack("<I", offset))
                continue
            for start in range(offset, offset + size, CHUNK):
                out.write(new[start:min(start + CHUNK, offset + size)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("linux", "windows", "macos", "android"))
    parser.add_argument("full", type=Path, help="full release asset in the upload directory")
    parser.add_argument("--root", type=Path, help="desktop payload root")
    parser.add_argument("--base", nargs=2, metavar=("BUILD", "FILE"), action="append", default=[])
    args = parser.parse_args()

    full_size = args.full.stat().st_size
    if not 0 < full_size <= MAX_SIZE:
        print(f"Skipping incremental updates for {args.full.name}: full asset exceeds updater size limits",
              file=sys.stderr)
        return
    if args.platform != "android":
        if args.root is None:
            parser.error("--root is required for desktop")
        try:
            files = manifest(args.root, args.platform)
        except (OSError, ValueError) as error:
            print(f"Skipping incremental updates for {args.full.name}: {error}", file=sys.stderr)
            return
        asset = args.full.with_name(args.full.name + ".files-v1.json")
        asset.write_text(json.dumps(files, separators=(",", ":")) + "\n", encoding="ascii")

    for build, earlier in args.base:
        if not build.isascii() or not build.isdecimal() or not 0 < int(build) < (1 << 32):
            parser.error(f"invalid base build {build}")
        asset = args.full.with_name(f"{args.full.name}.delta-v1-{build}")
        temporary = asset.with_suffix(asset.suffix + ".part")
        try:
            with temporary.open("wb") as stream, gzip.GzipFile(
                    filename="", mode="wb", fileobj=stream, compresslevel=3, mtime=0) as out:
                if args.platform == "android":
                    apk_patch(out, args.full, Path(earlier))
                else:
                    base = json.loads(Path(earlier).read_text(encoding="ascii"))
                    if not isinstance(base, dict):
                        raise ValueError("Invalid desktop base manifest")
                    tree_patch(out, args.root, files, base)
            size = temporary.stat().st_size
            if size < full_size:
                temporary.replace(asset)
                print(f"{asset.name}: {size:,} of {full_size:,} bytes ({size / full_size:.1%})")
            else:
                asset.unlink(missing_ok=True)
                print(f"Skipping {asset.name}: full package is smaller")
        except (OSError, ValueError, TypeError, zipfile.BadZipFile, struct.error) as error:
            asset.unlink(missing_ok=True)
            print(f"Skipping {asset.name}: {error}", file=sys.stderr)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
