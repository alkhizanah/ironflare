#!/usr/bin/env python3
"""Run matched, native-resolution badminton replays on an idle A21s.

Install the build under test and select the desired preset before closing it.
Run python3 tools/court_bench.py OUTPUT [forest neon ...]. The default is all
seven courts. Each pair uses one APK, a fixed input seed and the same cameras.
The results are measured samples from the game, not video playback timings.
"""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import time

PACKAGE = "com.dronefire.game"
FILES = "/sdcard/Android/data/" + PACKAGE + "/files"
MAPS = ("forest", "alpine", "islands", "construction", "japan", "desert", "neon")


def shell(serial, *args, check=True):
    return subprocess.run(
        ["adb", "-s", serial, "shell", shlex.join(args)],
        check=check, timeout=20, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ).stdout.strip()


def replay(device, tag, court, out):
    def run(*args, check=True):
        return shell(device, *args, check=check)

    def pid():
        return run("pidof", PACKAGE, check=False)

    if pid():
        raise RuntimeError("Close the current Ironflare session before the replay")
    token = f"court-{tag}-{time.time_ns()}:{court}"
    saved = run("getprop", "debug.df.bench")
    previous = run("stat", "-c", "%y", FILES + "/results.json", check=False)
    started = None
    try:
        run("setprop", "debug.df.bench", token)
        launch = run("am", "start", "-W", "-n", PACKAGE + "/android.app.NativeActivity")
        started = pid()
        if not started:
            raise RuntimeError(launch)
        deadline = time.monotonic() + 200
        while time.monotonic() < deadline:
            time.sleep(2)
            if pid() != started:
                raise RuntimeError("Replay interrupted")
            change = run("stat", "-c", "%y", FILES + "/results.json", check=False)
            if not change or change == previous:
                continue
            data = json.loads(run("cat", FILES + "/results.json"))
            if data["render_scale"] != 1 or [m["map"] for m in data["maps"]] != [court]:
                raise RuntimeError("Wrong map or non-native render scale")
            (out / f"{court}-{tag}.json").write_text(json.dumps(data, indent=2) + "\n")
            (out / f"{court}-{tag}.mem").write_text(run("dumpsys", "meminfo", PACKAGE))
            sample = data["maps"][0]["run"]
            print(court, tag, sample["avg_fps"], sample["low1_fps"], sample["p95_ms"], flush=True)
            return data
        raise TimeoutError(token)
    finally:
        run("setprop", "debug.df.bench", saved)
        if started and pid() == started:
            run("am", "force-stop", PACKAGE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("courts", nargs="*", metavar="COURT")
    args = parser.parse_args()
    if any(m not in MAPS for m in args.courts):
        parser.error("Choose from " + ", ".join(MAPS))
    devices = subprocess.check_output(["adb", "devices"], text=True).splitlines()
    phones = [d.split()[0] for d in devices if d.endswith("\tdevice")
              and shell(d.split()[0], "getprop", "ro.product.model") == "SM-A217F"]
    if len(phones) != 1:
        parser.error("Expected one connected Galaxy A21s SM-A217F")
    args.output.mkdir(parents=True, exist_ok=False)
    for i, court in enumerate(args.courts or MAPS):
        order = ("new", "old") if i % 2 else ("old", "new")
        a, b = (replay(phones[0], tag, court, args.output) for tag in order)
        if any(a[k] != b[k] for k in ("build", "screen", "refresh_hz")):
            raise RuntimeError("The two replay environments differ")


if __name__ == "__main__":
    main()
