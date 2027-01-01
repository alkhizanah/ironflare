"""Capture fixed-step sword VFX checks using the real Linux headless game.

Run after zig build -Dheadless -Drelease -p zig-out. For an A/B, supply
--game with a saved binary whose ../share resolves to its original assets.
Use separate, empty output folders. The --off switch is for the new binary.
"""
import argparse
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
PLAY = ("2.08:2.16:L,2.42:2.5:L,2.75:2.83:L,3.10:3.18:L,3.95:4.53:X,"
        "5.1:5.19:L,5.45:5.55:L,5.8:5.88:L,6.15:6.24:L,6.97:7.05:_,"
        "7.1:7.21:L,8.04:8.15:L,8.4:8.49:L,8.76:8.85:L,9.1:9.19:L")
AIR = ("1.98:2.42:S,2.03:2.12:_,2.20:2.28:L,2.95:3.15:SH,3.27:3.34:L,"
       "3.65:3.72:L,4.04:4.12:L,4.49:4.56:L,5.42:5.55:SH,5.82:5.91:L,"
       "6.26:6.35:L,6.73:6.84:L,7.20:7.31:L,8.45:8.55:_,8.65:8.73:L")
MOVES = ("1.90:2.20:W,2.20:2.30:WH,2.30:2.34:W,2.35:2.40:WL,"
         "3.60:3.80:W,3.80:3.86:WE,4.17:4.23:L,4.50:4.55:L,"
         "6.00:6.40:W,6.50:6.55:E,"
         "8.10:8.15:_,8.30:8.35:E")
SEEDS = {"play": "32", "air": "13", "shield": "34", "auto": "13"}
CASES = {
    "play": (PLAY, "normal", "2.32,2.40,2.95,3.17,4.69,4.78,5.36,5.78,6.27,7.35,8.78,9.3",
             [" clash ", " perfect ", " hit ", " heavy ", " counter "]),
    "air": (AIR, "easy", "2.32,3.50,4.12,4.47,4.83,5.55,6.08,6.50,7.02,7.63,9.3",
            [" jumpcut ", " dodge ", " light1 ", " light2 ", " light3 ", " light4 "]),
    "shield": (None, "hard", "2.17,3.48,4.23,4.85,5.30,5.83,6.27,8.40,9.3",
               [" block 0->1 ", " perfect ", " jumpcut "]),
    "auto": (None, "hard", "2.40,3.02,3.55,4.00,4.53,4.97,5.53,6.24,6.48,7.12,7.84,9.3",
             [" block ", " perfect ", " broken ", " round 0->255 "]),
    "moves": (MOVES, "easy", "2.58,2.66,2.75,4.00,4.12,4.45,4.80,6.75,6.90,7.05,8.45,8.70,8.80,9.3",
              [" hit 0->1 dashcut ", " hit 0->1 risecut ", " land 1->255 aloft ", " hit 0->1 spincut ", " hit 0->1 slam "]),
}


def capture(args, name):
    presses, level, times, expected = CASES[name]
    dest = (args.output / name).resolve()
    dest.mkdir(parents=True, exist_ok=False)
    config = dest / "config" / "ironflare"
    config.mkdir(parents=True)
    (config / "settings.ini").write_text(
        "tuning=3\nfullscreen=0\nvsync=0\nmsaa=1\nrender_scale=1\nfov=80\n"
        "show_fps=0\nhints_seen=255\nmap_detail=2\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("DF_")}
    env.update(DF_SWORD="duel", DF_SWORDKIT="shield" if name == "shield" else "long", DF_SWORDTRACE="1",
               DF_MAP="forest", DF_TOD="midday", DF_SWORDLEVEL=level, DF_MUTE="1",
               DF_TEST="1", DF_GOD="1", DF_HIDDEN="1", DF_WIN="1920x1080",
               DF_STEP="0.0166667", DF_TEST_SEED=SEEDS.get(name, "11"),
               DF_SNAPS="frame", DF_SNAPAT=times, EGL_PLATFORM="surfaceless",
               XDG_CONFIG_HOME=str(config.parent), XDG_DATA_HOME=str(dest / "data"),
               XDG_STATE_HOME=str(dest / "state"))
    env.update({"DF_PRESS": presses} if presses else {"DF_SWORDAUTO": "1"})
    if name == "moves":
        env["DF_SWORDSTILL"] = "1"
    if args.off:
        env["DF_SWORD_NOFX"] = "1"
    trace = dest / "run.log"
    last = times.count(",")
    with trace.open("wb") as log:
        proc = subprocess.Popen([args.game.resolve()], cwd=dest, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 240
            while time.monotonic() < deadline and proc.poll() is None:
                if (dest / f"frame_{last}.png").exists() and f"snap {last} at" in trace.read_text(errors="replace"):
                    break
                time.sleep(0.15)
            else:
                raise RuntimeError(f"Capture incomplete. See {trace}")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    events = [line for line in trace.read_text(errors="replace").splitlines() if line.startswith("duel ")]
    (dest / "events.txt").write_text("\n".join(events) + "\n")
    for event in expected:
        if not any(event in line for line in events):
            raise RuntimeError(f"Missing {event.strip()} in {dest}")
    print(name, len(events), "events,", last + 1, "frames")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--game", type=Path, default=ROOT / "zig-out/bin/ironflare-headless")
    parser.add_argument("--off", action="store_true")
    parser.add_argument("--case", choices=CASES)
    options = parser.parse_args()
    for scenario in ([options.case] if options.case else CASES):
        capture(options, scenario)
