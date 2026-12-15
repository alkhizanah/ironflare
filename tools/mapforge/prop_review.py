"""Build a map prop contact sheet and merge review coverage from CSV files."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


REFERENCE_DIRS = {
    "frontier": "desert",
    "frontier_bend": "desert_race",
    "frontier_ph": "desert_race",
    "frontier_sections": "desert_race",
    "frontier_study": "desert_race",
}
FIELDS = ("path", "instances", "uses", "sheet", "tile", "image", "image_status",
          "review_status", "finding", "action")
COLUMNS, ROWS = 4, 4
WIDTH, HEIGHT = 384, 252


def read_rows(path, fields):
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        missing = set(fields) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path}: missing columns {', '.join(sorted(missing))}")
        for row in reader:
            if any(row[field] is None for field in fields):
                raise ValueError(f"{path}:{reader.line_num}: incomplete CSV row")
            yield row, f"{path}:{reader.line_num}"


def read_usage(folder):
    usage = defaultdict(Counter)
    for path in sorted(folder.glob("*-counts.csv")):
        map_id = path.name.removesuffix("-counts.csv")
        for row, where in read_rows(path, ("prop_file", "class", "instances")):
            prop = Path(row["prop_file"].strip())
            if (prop.is_absolute() or len(prop.parts) != 2 or ".." in prop.parts
                    or prop.suffix != ".glb"):
                raise ValueError(f"{where}: expected a kit/name.glb prop path")
            instances = int(row["instances"])
            if instances < 1:
                raise ValueError(f"{where}: expected positive instances")
            usage[prop.as_posix()][map_id, row["class"]] += instances
    if not usage:
        raise ValueError(f"{folder}: no prop rows in *-counts.csv")
    return usage


def read_reviews(paths, usage):
    reviews = defaultdict(dict)
    for path in paths:
        for row, where in read_rows(path, ("path", "finding", "action")):
            prop, finding, action = (row[field].strip() for field in ("path", "finding", "action"))
            if prop not in usage:
                raise ValueError(f"{where}: unknown prop {prop!r}")
            if action and not finding:
                raise ValueError(f"{where}: action requires a finding for {prop}")
            if finding:
                reviews[prop][finding, action] = None
    return reviews


def thumbnail(folder, prop, maps):
    kit, name = prop.parent.name, prop.stem
    folders = dict.fromkeys((kit, REFERENCE_DIRS.get(kit, kit), *maps))
    unreadable = None
    for relative in folders:
        base = folder / relative / name
        for path in (base.with_name(f"{name}.png"), base / "threeq.png", base / "game.png"):
            if not path.is_file():
                continue
            try:
                with Image.open(path) as source:
                    image = source.convert("RGBA")
                image.thumbnail((WIDTH - 16, HEIGHT - 53), Image.Resampling.LANCZOS)
                return image, path, "available"
            except OSError:
                unreadable = path
    return None, unreadable, "unreadable" if unreadable else "missing"


def write_register(out, images, usage, reviews):
    out.mkdir(parents=True, exist_ok=True)
    paths = sorted(usage)
    page_size = COLUMNS * ROWS
    background = "#15191f"
    font = ImageFont.load_default(size=16)
    caption = ImageFont.load_default(size=14)
    missing_images = 0
    with (out / "prop-review.csv").open("w", newline="", encoding="utf-8") as target:
        ledger = csv.DictWriter(target, FIELDS)
        ledger.writeheader()
        for start in range(0, len(paths), page_size):
            page = paths[start:start + page_size]
            sheet_name = f"props-{start // page_size + 1:03d}.png"
            row_count = (len(page) + COLUMNS - 1) // COLUMNS
            sheet = Image.new("RGB", (COLUMNS * WIDTH, row_count * HEIGHT), background)
            draw = ImageDraw.Draw(sheet)
            for index, path in enumerate(page):
                counts = usage[path]
                maps = sorted({map_id for map_id, _ in counts})
                instances = sum(counts.values())
                x, y = (index % COLUMNS) * WIDTH, (index // COLUMNS) * HEIGHT
                tile = index + 1
                image, source, status = thumbnail(images, Path(path), maps)
                draw.rectangle((x + 3, y + 3, x + WIDTH - 4, y + HEIGHT - 4), fill="#262d36")
                if image is None:
                    missing_images += 1
                    draw.text((x + 12, y + 90), f"Image {status}", fill="#f5bf87", font=font)
                else:
                    sheet.paste(image, (x + (WIDTH - image.width) // 2,
                                        y + (HEIGHT - 44 - image.height) // 2), image)
                draw.text((x + 10, y + HEIGHT - 43), f"{tile:02d}  {path}", fill="white", font=font)
                draw.text((x + 10, y + HEIGHT - 23), f"{instances:,} instances across {len(maps)} map(s)",
                          fill="#bdc9d6", font=caption)
                notes = reviews.get(path, ())
                ledger.writerow({
                    "path": path, "instances": instances,
                    "uses": " | ".join(f"{map_id}/{kind}={count}" for (map_id, kind), count in sorted(counts.items())),
                    "sheet": sheet_name, "tile": tile, "image": source or "", "image_status": status,
                    "review_status": "reviewed" if notes else "pending",
                    "finding": "\n".join(finding for finding, _ in notes),
                    "action": "\n".join(action for _, action in notes),
                })
            sheet.save(out / sheet_name)
    return missing_images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--counts", type=Path, required=True, help="directory of MAP-counts.csv exports")
    parser.add_argument("--images", type=Path, required=True, help="directory of per-prop PNGs or refshots")
    parser.add_argument("--out", type=Path, required=True, help="destination for the sheets and prop-review.csv")
    parser.add_argument("--review", type=Path, action="append", default=[], help="path,finding,action CSV (repeatable)")
    parser.add_argument("--require-complete", action="store_true", help="exit 1 if any prop lacks an image or review")
    args = parser.parse_args()
    try:
        if not args.images.is_dir():
            raise ValueError(f"{args.images}: image directory does not exist")
        usage = read_usage(args.counts)
        reviews = read_reviews(args.review, usage)
        missing_images = write_register(args.out, args.images.resolve(), usage, reviews)
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
    map_pairs = sum(len({map_id for map_id, _ in counts}) for counts in usage.values())
    unreviewed = len(usage) - len(reviews)
    print(f"{len(usage)} unique GLBs · {map_pairs} map/GLB pairs · "
          f"{missing_images} without an image · {unreviewed} without a review")
    return int(args.require_complete and bool(missing_images or unreviewed))


if __name__ == "__main__":
    raise SystemExit(main())
