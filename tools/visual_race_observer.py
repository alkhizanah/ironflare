"""Verify ten active racers through the stock online room's late-spectator rule."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import time


def wait_for_line(stream, pattern, evidence, process=None):
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        if process and process.poll() is not None:
            raise RuntimeError("Race observer stopped before joining")
        for line in stream:
            evidence.write(line)
            if match := pattern.search(line):
                return match
        time.sleep(0.15)
    raise RuntimeError(f"Private server did not report {pattern.pattern}")


@contextmanager
def active_field(phone, server_path, offset, observer, endpoint, folder, map_id):
    """Own one desktop spectator from its verified arrival through the entire window."""
    with server_path.open() as server, (folder / "population-server.log").open("w") as evidence:
        server.seek(offset)
        room = wait_for_line(server, re.compile(r"(?:race )?room (\d+) created on " + re.escape(map_id) + r"\b"), evidence)[1]
        prefix = rf"race room {room}: "
        wait_for_line(server, re.compile(prefix + r"a21sbench joined slot \d+"), evidence)
        heat = wait_for_line(server, re.compile(prefix + r"heat (\d+) on the grid, 1 humans 10 bots, 9 laps"), evidence)[1]
        userdata = folder / "observer-data"
        (userdata / ".cache/mp").mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("DF_")}
        env.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
        env.setdefault("DISPLAY", ":1")
        env.setdefault("DRI_PRIME", "1")
        env.update({"HOME": str(userdata),
                    "DF_HIDDEN": "1", "DF_TEST": "1", "DF_MUTE": "1", "DF_WIN": "640x360",
                    "DF_SERVER": endpoint, "DF_NAME": "trackwatch", "DF_PASS": "benchobserver",
                    "DF_ONLINE": f"join:{room}", "DF_RACE_AUTO": "1"})
        lock = Path(__file__).with_name("gamelock.sh")
        with (folder / "observer.log").open("w") as output:
            process = subprocess.Popen(["nice", "-n", "19", str(lock), str(observer)], env=env,
                                       stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                joined = wait_for_line(server, re.compile(prefix + r"trackwatch joined slot (\d+) .*watching until the next race"), evidence, process)
                # Android Perfetto uses CLOCK_BOOTTIME on this device. This timestamp is
                # sampled after server acknowledgement, so no eleven-car frames can enter.
                start_ns = int(float(phone.shell("cat", "/proc/uptime").split()[0]) * 1e9)
                yield start_ns
                end_ns = int(float(phone.shell("cat", "/proc/uptime").split()[0]) * 1e9)
                remaining = server.read()
                evidence.write(remaining)
                terminated = re.compile(prefix + rf"(?:heat {heat} over|(?:trackwatch|a21sbench) (?:left|went quiet|replaced)|lobby,)")
                if process.poll() is not None or terminated.search(remaining):
                    raise RuntimeError("Ten-active-racer interval ended before collection completed")
                (folder / "population.json").write_text(json.dumps({
                    "map": map_id, "room": room, "heat": heat, "slots": 11,
                    "grid_humans": 1, "grid_bots": 10, "playing_humans": 1, "playing_bots": 9,
                    "watching_humans": 1, "observer_slot": int(joined[1]),
                    "verified_start_boottime_ns": start_ns, "verified_end_boottime_ns": end_ns,
                }, indent=2) + "\n")
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
