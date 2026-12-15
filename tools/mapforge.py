#!/usr/bin/env python3
"""Draft and stage Ironflare combat maps offline."""

import argparse
import json
import sys
from pathlib import Path

from mapforge.catalog import ForgeError, ROOT, THEMES, list_catalog, read_kit
from mapforge.inspect_maps import add_arguments as inspect_arguments, inspect
from mapforge.output import generate_zig, preview_svg
from mapforge.recipe import audit, map_id, read_recipe
from mapforge.starter import starter


def json_text(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def output_paths(paths, force, *, source=None):
    protected = [ROOT / name for name in ("src", "tools", "zig-out", ".git", ".zig-cache")]
    for path in paths:
        resolved = path.resolve()
        if source is not None and resolved == source.resolve():
            raise ForgeError(f"{path}: the output would overwrite the input recipe")
        if path.is_symlink() or any(resolved.is_relative_to(folder) for folder in protected):
            raise ForgeError(f"{path}: use a staging path outside protected repository directories")
        if path.exists() and (not path.is_file() or not force):
            raise ForgeError(f"{path}: already exists. Choose a different output or pass --force.")
        if path.exists() and path.stat().st_nlink > 1:
            raise ForgeError(f"{path}: output is a hard link. Choose a different staging path.")


def write(path, contents, force):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if force else "x", encoding="utf-8") as stream:
        stream.write(contents)
    print(path)


def summary(report):
    totals = report["totals"]
    print(f'{report["map"]} · {totals["placements"]:,} placements · {totals["kinds"]:,} prop kinds · '
          f'{totals["unique_lod0_triangles"]:,} unique LOD0 triangles · '
          f'{totals["selected_prop_bytes"] / 1_000_000:.2f} MB selected prop files')
    for key, prefix in [("errors", "error"), ("warnings", "review")]:
        messages = report[key]
        for message in messages[:12]:
            print(f"{prefix}: {message}", file=sys.stderr)
        if len(messages) > 12:
            print(f"{prefix}: {len(messages) - 12} more findings in the JSON report.", file=sys.stderr)


def parser():
    cli = argparse.ArgumentParser(
        description="Draft Ironflare combat maps with the shipped prop kits.",
        epilog="Try mapforge.py new timber_gap timber_gap.json and then mapforge.py build timber_gap.json --out staging.",
    )
    actions = cli.add_subparsers(dest="command", required=True)
    catalog = actions.add_parser("catalog", help="list the available kits or display a kit's props")
    catalog.add_argument("kit", nargs="?", choices=THEMES)
    new = actions.add_parser("new", help="write an editable starter recipe")
    new.add_argument("map_id")
    new.add_argument("recipe", type=Path)
    new.add_argument("--kit", choices=THEMES, default="forest", help="starter kit (default: forest)")
    new.add_argument("--force", action="store_true", help="replace an existing recipe")
    validate = actions.add_parser("validate", help="check placement, collision and content budgets")
    validate.add_argument("recipe", type=Path)
    validate.add_argument("--json", action="store_true", help="print all findings and per-asset counts as JSON")
    preview = actions.add_parser("preview", help="draw a top-down SVG of the recipe")
    preview.add_argument("recipe", type=Path)
    preview.add_argument("--out", required=True, type=Path, metavar="FILE.svg")
    preview.add_argument("--force", action="store_true", help="replace an existing preview")
    build = actions.add_parser("build", help="stage a Zig map definition, layout SVG and budget report")
    build.add_argument("recipe", type=Path)
    build.add_argument("--out", required=True, type=Path, metavar="DIR")
    build.add_argument("--force", action="store_true", help="replace existing staged outputs")
    inspect_arguments(actions.add_parser("inspect", help="capture fixed-camera gameplay views from an installed build"))
    return cli


def run(options):
    if options.command == "inspect":
        return inspect(options, output_paths)

    if options.command == "catalog":
        if options.kit is None:
            for kit in THEMES:
                assets = read_kit(kit)
                available = sum(item.path.is_file() for item in assets.values())
                print(f"{kit:<15}{available:>3} available props")
        else:
            list_catalog(options.kit)
        return 0

    if options.command == "new":
        output_paths([options.recipe], options.force)
        write(options.recipe, json_text(starter(map_id(options.map_id, new=True), options.kit)), options.force)
        return 0

    layout = read_recipe(options.recipe)
    report = audit(layout)
    if options.command == "validate" and options.json:
        print(json_text(report), end="")
    else:
        summary(report)
    if options.command == "validate":
        return int(bool(report["errors"]))

    if options.command == "preview":
        if options.out.suffix.lower() != ".svg":
            raise ForgeError("--out for preview must end in .svg")
        output_paths([options.out], options.force, source=options.recipe)
        write(options.out, preview_svg(layout, report), options.force)
        return int(bool(report["errors"]))

    if report["errors"]:
        raise ForgeError("correct the recipe errors before staging Zig. Run validate --json for the complete report.")
    outputs = [options.out / name for name in (f"{layout.id}.zig", "layout.svg", "report.json")]
    output_paths(outputs, options.force, source=options.recipe)
    for path, contents in zip(outputs, [generate_zig(layout), preview_svg(layout, report), json_text(report)], strict=True):
        write(path, contents, options.force)
    return 0


def main():
    options = parser().parse_args()
    try:
        return run(options)
    except (ForgeError, OSError) as exc:
        print(f"mapforge: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
