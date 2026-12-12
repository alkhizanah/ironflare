#!/usr/bin/env python3
"""Capture matched desktop game frames from two installed Ironflare builds."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "zig-out/visual-overhaul"
SIZE = (1280, 720)

# The race grid and rollout start from fixed vehicle poses. The empty DF_NITRO
# script fixes the pickup seed, and empty DF_LINEUP disables random combat bots.
COMMON = {"DF_STEP": "0.016666667", "DF_SHOTAT": "16"}
COMBAT = {"DF_NOHUD": "1", "DF_LINEUP": ""}
RACE = {"DF_NOHUD": "1", "DF_NITRO": "", "DF_RACE_CAR": "0"}
SETTINGS = (
    "tuning=3\nfullscreen=0\nvsync=1\nmsaa=1\nrender_scale=1\nfov=80\n"
    "head_bob=0\nshow_fps=0\nhints_seen=255\n"
)


def camera(x, z, yaw, pitch=0, y=-999):
    """Use terrain height unless a raised camera position is specified."""
    return {"DF_HOLDCAM": "1", "DF_CAM": f"{x},{y},{z},{yaw},{pitch}"}


COMBAT_MAPS = {
    "desert": camera(-35, -6, 1.41, 0.005),
    "islands": camera(46, -64, -0.55, 0.14, 1.3),
    "alpine": camera(-40, -54, 1.48, 0.025),
    "coast": {},
    "construction": {},
    "japan": {},
    "forest": {},
    "racing": camera(-36, 54, 1.67, 0.025),
    "lab": {},
    "scifi": {},
}

RACE_MAPS = {
    "forest_race": {},
    "desert_race": {},
    "islands_race": {},
    "alpine_race": {},
    "coast_race": {"DF_RACE_AUTO": "1", "DF_SHOTAT": "270"},
    "construction_race": {},
    "japan_race": {},
    "highway_race": {},
    "lab_race": {},
}

SCENES = {
    **{m: {"DF_MAP": m, **COMBAT, **cam} for m, cam in COMBAT_MAPS.items()},
    **{m: {"DF_MAP": m, **RACE, **view} for m, view in RACE_MAPS.items()},
    "character-patrol": {
        "DF_MAP": "desert", "DF_NOHUD": "1", "DF_LINEUP": "0,1,2",
        "DF_SHOWDIST": "2.5", "DF_LINEGAP": "0.95", "DF_SHOWCLIP": "idle",
        "DF_SHOWTIME": "0.5", "DF_LINETURN": "-0.35",
    },
    "first-person-liner": {
        "DF_MAP": "islands", "DF_LINEUP": "", **camera(-8, 3.2, 3.04, -0.14, 17.8),
    },
    "car-coachwork": {
        "DF_MAP": "coast_race", **RACE, "DF_RCAM": "4.3",
        "DF_RFWD": "-2.4", "DF_RUP": "0.20",
    },
    "bike-rider": {
        "DF_MAP": "forest_race", **RACE, "DF_RACE_CAR": "18",
        "DF_RCAM": "2.8", "DF_RFWD": "0.55", "DF_RUP": "0.05",
    },
    "menu-home": {"DF_LOBBY": "home"},
    "menu-garage": {"DF_LOBBY": "race_setup", "DF_RACE_CAR": "0"},
}

GALLERY_GROUPS = ("characters", "tints", "fleet", "weapons")
GAME_ENV = {
    "DISPLAY": ":1", "DRI_PRIME": "1", "DF_HIDDEN": "1", "DF_TEST": "1",
    "DF_MUTE": "1", "DF_WIN": f"{SIZE[0]}x{SIZE[1]}", "DF_SERVER": "127.0.0.1",
}


def registry_names(file, block, name_pattern):
    source = (ROOT / file).read_text()
    declarations = source.split(block, 1)[1].split("\n};", 1)[0]
    return re.findall(name_pattern, declarations)


def gallery(group):
    shots = {}
    if group in ("all", "characters"):
        source = (ROOT / "src/client/soldier.zig").read_text()
        looks = source.split("pub const looks:", 1)[1].split("};", 1)[0]
        count = len(re.findall(r'"[^"]+"', looks))
        for start in range(0, count, 3):
            shots[f"characters-{start // 3 + 1}"] = {
                **SCENES["character-patrol"],
                "DF_LINEUP": ",".join(map(str, range(start, min(count, start + 3)))),
            }
    if group in ("all", "tints"):
        light_cases = {
            "sun": {"DF_MAP": "desert"},
            "shade": {"DF_MAP": "japan", **camera(2, -39, 0)},
        }
        for light, location in light_cases.items():
            for tint, swatch in (("light", "8"), ("dark", "1"), ("saturated", "9"), ("neutral", "7")):
                shots[f"tint-{light}-{tint}"] = {
                    **location, **COMBAT, "DF_TPS": "1", "DF_TPSORBIT": "2.15",
                    "DF_LOOK": "0", "DF_SHOTAT": "60",
                    "settings": SETTINGS + f"colors_swat={int(swatch * 3, 16)}\n",
                }
    if group in ("all", "fleet"):
        vehicles = registry_names(
            "src/shared/vehicle.zig", "pub const specs = [_]Spec{",
            r'\.name = "([^"]+)"([^}\n]*)',
        )
        for index, (vehicle, spec) in enumerate(vehicles):
            slug = re.sub(r"[^a-z0-9]+", "-", vehicle.lower()).strip("-")
            if ".class = .bike" in spec:
                shot = SCENES["bike-rider"]
            else:
                shot = {**SCENES["car-coachwork"], "DF_RCAM": "-4.3", "DF_RFWD": "2.4"}
            shots[f"fleet-{index:02}-{slug}"] = {
                **shot, "DF_RACE_CAR": str(index),
            }
    if group in ("all", "weapons"):
        weapons = registry_names(
            "src/shared/weapons.zig", "const raw_specs = [_]Spec{",
            r'(?:\.name = |\b(?:hand|smg|rifle|dmr|sniper|shotgun|lmg|blade)\()"([^"]+)"',
        )
        for weapon in weapons:
            slug = re.sub(r"[^a-z0-9]+", "-", weapon.lower()).strip("-")
            shots[f"weapon-{slug}"] = {**SCENES["first-person-liner"], "DF_GUN": weapon}
    # Gallery scenes use fixed simulation steps and contain no animated menus.
    return {name: {**shot, "vblank_mode": "0"} for name, shot in shots.items()}


def game_env(scratch, settings, overrides):
    config = scratch / "config/ironflare"
    config.mkdir(parents=True)
    (config / "settings.ini").write_text(settings)
    env = {key: value for key, value in os.environ.items() if not key.startswith("DF_")}
    # These builds write a diagnostic session log directly below HOME.
    # Keep X11 authentication available while isolating game userdata.
    env.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
    env.pop("HOME", None)
    env.update(GAME_ENV)
    env.update(overrides)
    env.update({
        "XDG_CONFIG_HOME": str(config.parent), "XDG_DATA_HOME": str(scratch / "data"),
        "XDG_STATE_HOME": str(scratch / "state"),
    })
    return env


def check_registry():
    registry = (ROOT / "src/shared/maps/registry.zig").read_text()
    maps = registry.split("const all = struct {", 1)[1].split("};", 1)[0]
    registered = set(re.findall(r"^\s*pub const (\w+) =", maps, re.MULTILINE))
    listed = set(COMBAT_MAPS) | set(RACE_MAPS)
    if registered != listed:
        raise ValueError(
            f"update capture scenes for registry changes: "
            f"missing {sorted(registered - listed)}, extra {sorted(listed - registered)}"
        )


def validate_png(path):
    with path.open("rb") as source:
        header = source.read(24)
        source.seek(-12, os.SEEK_END)
        end = source.read()
    if (
        header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        or struct.unpack(">II", header[16:]) != SIZE
        or end != b"\x00\x00\x00\x00IEND\xaeB`\x82"
    ):
        raise ValueError(f"expected a complete {SIZE[0]}x{SIZE[1]} PNG at {path}")


@contextmanager
def run(command, log, env):
    with log.open("wb") as stream:
        process = subprocess.Popen(
            command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            yield process
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                except ProcessLookupError:
                    process.wait()


def capture(binary, destination, name, scenario, timeout, build_hash):
    log = destination / (name + ".log")
    with TemporaryDirectory(prefix="ironflare-capture-") as temporary:
        scratch = Path(temporary)
        shot = scratch / "frame.png"
        shot_hook = "DF_SHOT" if "DF_MAP" in scenario else "DF_UISHOT"
        capture_env = {**COMMON, **scenario}
        settings = capture_env.pop("settings", SETTINGS)
        env = game_env(scratch, settings, {**capture_env, shot_hook: str(shot)})
        command = ["nice", "-n", "19", str(ROOT / "tools/gamelock.sh"), str(binary)]
        with run(command, log, env) as process:
            if process.wait(timeout=timeout) != 0:
                raise RuntimeError(f"game exited with status {process.returncode}")

        validate_png(shot)
        output = destination / (name + ".png")
        shutil.copyfile(shot, output)
        (destination / (name + ".json")).write_text(json.dumps({
            "executable": str(binary),
            "executable_sha256": build_hash,
            "assets": str(binary.parent.parent / "share/ironflare"),
            "settings": settings,
            "environment": {**GAME_ENV, **capture_env},
            "screenshot_hook": shot_hook,
        }, indent=2) + "\n")
        print(output, flush=True)


def review(root, names):
    destination = root / "review"
    destination.mkdir(parents=True, exist_ok=True)
    for name in names:
        before, after = (root / side / (name + ".png") for side in ("before", "after"))
        for image in (before, after):
            validate_png(image)
        settings_a, settings_b = (
            json.loads(image.with_suffix(".json").read_text()) for image in (before, after)
        )
        for field in ("settings", "environment", "screenshot_hook"):
            if settings_a[field] != settings_b[field]:
                raise ValueError(f"{name}: capture metadata differs in {field}")
        output = destination / (name + ".png")
        subprocess.run(["magick", str(before), str(after), "+append", str(output)], check=True)
        print(output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("side", choices=("before", "after", "review"))
    parser.add_argument("--prefix", type=Path, help="installation prefix of the selected build")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--scene", action="append", help="select one or more scenes by ID")
    parser.add_argument("--gallery", choices=(*GALLERY_GROUPS, "all"),
                        help="capture an asset gallery in place of the default review set")
    parser.add_argument("--jobs", type=int, default=1, help="parallel capture processes")
    parser.add_argument("--timeout", type=float, default=150, help="seconds allowed per scene")
    args = parser.parse_args()
    check_registry()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    scenes = gallery(args.gallery) if args.gallery else SCENES
    names = args.scene or scenes
    if set(names) - scenes.keys():
        parser.error(f"available scenes: {', '.join(scenes)}")
    output = args.output or OUTPUT / "captures" / ("gallery" if args.gallery else "")
    if args.side == "review":
        review(output.resolve(), names)
        return 0

    prefix = args.prefix
    if prefix is None:
        prefix = Path((OUTPUT / "baseline.path").read_text().strip()) if args.side == "before" else ROOT / "zig-out"
    binary = (prefix.expanduser() / "bin/ironflare").resolve()
    if not binary.is_file() or not (binary.parent.parent / "share/ironflare").is_dir():
        parser.error(f"expected an installed game under {prefix}")
    with binary.open("rb") as file:
        build_hash = file_digest(file, "sha256").hexdigest()

    destination = output.resolve() / args.side
    destination.mkdir(parents=True, exist_ok=True)

    def capture_one(name):
        try:
            capture(binary, destination, name, scenes[name], args.timeout, build_hash)
            return True
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            print(f"{name}: {error}. See {destination / (name + '.log')}", flush=True)
            return False

    if args.jobs == 1:
        results = [capture_one(name) for name in names]
    else:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            results = list(pool.map(capture_one, names))
    return int(not all(results))


if __name__ == "__main__":
    raise SystemExit(main())
