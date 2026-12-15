"""Capture fixed-camera game frames and build a local HTML review."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import file_digest
from html import escape
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

import visual_capture as capture

from .catalog import ForgeError, ROOT

SIZE = (1600, 900)
FRAME = 8
DEFAULT_VIEWS = Path(__file__).with_name("views.txt")
MAPS = (*capture.COMBAT_MAPS, *capture.RACE_MAPS)
# The earlier reference review saved sequence index 8 for these scenes.
SEQUENCE_VIEWS = {"desert-street", "desert_race-grid", "forest_race-grid"}


@dataclass(frozen=True)
class View:
    name: str
    map: str
    camera: str

    def environment(self):
        scene = {**capture.COMMON, "DF_MAP": self.map, "DF_WIN": "1600x900",
                 "DF_TEST_SEED": "1831", "DF_SHOTAT": str(FRAME), "vblank_mode": "0"}
        if self.camera == "grid":
            scene.update(capture.RACE)
        else:
            scene.update(capture.COMBAT, DF_CAM=self.camera, DF_HOLDCAM="1", DF_FREECAM="1")
        if self.name in SEQUENCE_VIEWS:
            scene.update(DF_SHOTAT="1", DF_SHOTRUN="13")
        return scene


def add_arguments(command):
    command.add_argument("--prefix", type=Path, default=ROOT / "zig-out", help="installed game prefix (default: zig-out)")
    command.add_argument("--out", type=Path, metavar="DIR", help="write the captured PNGs and index.html here")
    command.add_argument("--views", type=Path, default=DEFAULT_VIEWS, metavar="FILE", help="camera list in name and x,y,z,yaw,pitch format")
    command.add_argument("--map", action="append", choices=MAPS, help="select a map tag (repeatable)")
    command.add_argument("--view", action="append", metavar="ID", help="select a full view ID (repeatable)")
    command.add_argument("--jobs", type=int, default=1, help="parallel game captures (default: 1)")
    command.add_argument("--timeout", type=float, default=150, help="seconds allowed per view (default: 150)")
    command.add_argument("--reference", type=Path, metavar="DIR", help="find PNG references by exact view ID in this folder tree")
    command.add_argument("--reference-view", action="append", metavar="ID=PNG", default=[],
                         help="match an explicit PNG to a view, relative to --reference if supplied (repeatable)")
    command.add_argument("--list", action="store_true", help="list the selected views without launching the game")
    command.add_argument("--force", action="store_true", help="replace existing output files for the selected views")


def read_views(path):
    result = {}
    for index, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        row = raw.partition("#")[0].split()
        if not row:
            continue
        where = f"{path}:{index}"
        if len(row) != 2:
            raise ForgeError(f"{where}: expected VIEW_ID x,y,z,yaw,pitch or VIEW_ID grid")
        name, camera = row
        tag, _, label = name.partition("-")
        if tag not in MAPS or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", label) or name in result:
            raise ForgeError(f"{where}: invalid or duplicate view ID {name!r}")
        if camera == "grid":
            if tag not in capture.RACE_MAPS:
                raise ForgeError(f"{where}: grid is available on racing maps")
        else:
            try:
                values = [float(value) for value in camera.split(",")]
            except ValueError:
                values = []
            if len(values) != 5 or not all(map(math.isfinite, values)):
                raise ForgeError(f"{where}: supply five finite camera coordinates")
        result[name] = View(name, tag, camera)
    if not result:
        raise ForgeError(f"{path}: no camera views")
    return result


def select_views(views, maps, names):
    unknown = set(names or ()) - views.keys()
    if unknown:
        raise ForgeError(f"unknown view ID(s) {', '.join(sorted(unknown))}. Run inspect --list.")
    chosen = [view for view in views.values()
              if (not maps or view.map in maps) and (not names or view.name in names)]
    if not chosen:
        raise ForgeError("no views match the selection. Run inspect --list.")
    return chosen


def reference_images(folder, pairs, views):
    root = folder.expanduser().resolve() if folder else None
    if root and not root.is_dir():
        raise ForgeError(f"{root}: reference directory does not exist")
    names = {view.name for view in views}
    matched = {}
    for pair in pairs:
        name, _, file = pair.partition("=")
        if name not in names or not file or name in matched:
            raise ForgeError(f"invalid or duplicate reference {pair!r}. Select its view and use ID=PNG.")
        path = Path(file).expanduser()
        if root:
            path = root / path
        if path.suffix.lower() != ".png" or not path.is_file():
            raise ForgeError(f"{path}: expected an existing PNG reference")
        matched[name] = path.resolve()
    if root:
        auto_names = names - matched.keys()
        for path in sorted(root.rglob("*.png")):
            if path.stem in auto_names:
                if path.stem in matched:
                    raise ForgeError(f"multiple references match {path.stem}. Specify one with --reference-view.")
                matched[path.stem] = path.resolve()
    return matched


def verify_png(path):
    with path.open("rb") as stream:
        start = stream.read(24)
        stream.seek(-12, os.SEEK_END)
        end = stream.read()
    if (start[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or len(start) != 24
            or struct.unpack(">II", start[16:]) != SIZE or end != b"\x00\x00\x00\x00IEND\xaeB`\x82"):
        raise ForgeError(f"{path}: expected a complete {SIZE[0]}×{SIZE[1]} PNG")


def capture_view(binary, destination, view, timeout, build_hash, scratch_root):
    scene = view.environment()
    with TemporaryDirectory(prefix="mapforge-inspect-", dir=scratch_root) as temporary:
        scratch = Path(temporary)
        shot = scratch / ("frame" if "DF_SHOTRUN" in scene else "frame.png")
        display = os.environ.get("DISPLAY") or capture.GAME_ENV["DISPLAY"]
        gpu = os.environ.get("DRI_PRIME") or capture.GAME_ENV["DRI_PRIME"]
        capture_env = {**scene, "DISPLAY": display, "DRI_PRIME": gpu}
        auth = Path.home() / ".local/share/sx/xauthority"
        if not os.environ.get("XAUTHORITY") and auth.is_file():
            capture_env["XAUTHORITY"] = str(auth)
        env = capture.game_env(scratch, capture.SETTINGS, capture_env)
        env.update(TMPDIR=str(scratch_root), DF_SHOT=str(shot))
        command = ["nice", "-n", "19", str(ROOT / "tools/gamelock.sh"), str(binary)]
        log = destination / f"{view.name}.log"
        with capture.run(command, log, env) as process:
            if process.wait(timeout=timeout) != 0:
                raise RuntimeError(f"game exited with status {process.returncode}")
        image = shot.with_name(f"{shot.name}_{FRAME}.png") if "DF_SHOTRUN" in scene else shot
        verify_png(image)
        output = destination / f"{view.name}.png"
        shutil.copyfile(image, output)
    metadata = {
        "executable": str(binary), "executable_sha256": build_hash,
        "assets": str(binary.parent.parent / "share/ironflare"), "settings": capture.SETTINGS,
        "environment": {**capture.GAME_ENV, **capture_env}, "screenshot_hook": "DF_SHOT",
        "saved_frame": FRAME, "sequence_index": FRAME if "DF_SHOTRUN" in scene else None,
    }
    (destination / f"{view.name}.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(output, flush=True)


def review_html(destination, views, references):
    def figure(path, label):
        src = escape(quote(os.path.relpath(path, destination)), quote=True)
        return (f'<figure><a href="{src}"><img src="{src}" alt="{label}" loading="lazy"></a>'
                f'<figcaption>{label}</figcaption></figure>')

    links = "".join(f'<a href="#{view.name}">{view.name}</a>' for view in views)
    sections = []
    for view in views:
        image = figure(destination / f"{view.name}.png", "Game frame")
        if view.name in references:
            image = figure(references[view.name], "Reference") + image
        sections.append(f'<section id="{view.name}"><h2>{view.name}</h2><div class="pair">{image}</div></section>')
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mapforge map review</title><style>
body{{background:#171d19;color:#edf1e9;font:16px system-ui,sans-serif;margin:24px auto;padding:0 16px;max-width:1800px}}
h1{{margin-bottom:4px}} nav{{display:flex;gap:.4rem 1rem;flex-wrap:wrap}} a{{color:#b4d8ae}}
section{{padding-top:1rem}} h2{{font-size:1.2rem}} .pair{{display:flex;gap:1rem;align-items:start}}
figure{{flex:1;min-width:0;margin:0;max-width:1600px}} img{{width:100%;height:auto;display:block}} figcaption{{padding-top:.3rem}}
@media (max-width:800px){{.pair{{display:block}}figure{{margin-bottom:1rem}}}}
</style><h1>Mapforge map review</h1><p>{len(views)} views · 1600 × 900 · frame 8</p><nav>{links}</nav>
{"".join(sections)}
</html>
"""


def inspect(options, check_outputs):
    views = select_views(read_views(options.views.expanduser()), options.map, options.view)
    if options.list:
        for view in views:
            print(view.name, view.camera)
        return 0
    if options.out is None:
        raise ForgeError("inspect requires --out DIR to capture views")
    if options.jobs < 1 or not math.isfinite(options.timeout) or options.timeout <= 0:
        raise ForgeError("--jobs and --timeout must be positive")
    binary = (options.prefix.expanduser() / "bin/ironflare").resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK) or not (binary.parent.parent / "share/ironflare").is_dir():
        raise ForgeError(f"{options.prefix}: expected an installed Ironflare build")
    destination = options.out.expanduser().resolve()
    references = reference_images(options.reference, options.reference_view, views)
    index = destination / "index.html"
    outputs = [index, *(destination / f"{view.name}.{ext}" for view in views for ext in ("png", "json", "log"))]
    check_outputs(outputs, options.force, source=options.views.expanduser())
    if set(references.values()) & {path.resolve() for path in outputs}:
        raise ForgeError("reference files must be separate from the selected capture outputs")
    destination.mkdir(parents=True, exist_ok=True)
    scratch_root = Path(os.environ.get("TMPDIR") or Path.home() / "ssd/tmp").resolve()
    with binary.open("rb") as file:
        build_hash = file_digest(file, "sha256").hexdigest()

    def capture_one(view):
        try:
            capture_view(binary, destination, view, options.timeout, build_hash, scratch_root)
            return view
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"{view.name}: {exc}. See {destination / (view.name + '.log')}", file=sys.stderr, flush=True)
            return None

    with ThreadPoolExecutor(max_workers=options.jobs) as pool:
        captured = [view for view in pool.map(capture_one, views) if view is not None]
    if captured:
        index.write_text(review_html(destination, captured, references), encoding="utf-8")
        print(index)
    return int(len(captured) != len(views))
