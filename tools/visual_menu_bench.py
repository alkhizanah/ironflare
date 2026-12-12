#!/usr/bin/env python3
"""Collect A21s menu presentation and in-game screenshots from the two isolated release wrappers."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import time
import uuid

import visual_bench as bench


def boottime_ns(phone):
    return int(float(phone.shell("cat", "/proc/uptime").split()[0]) * 1e9)


def collect(phone, package, build, menu, folder, refresh, processor):
    folder.mkdir(parents=True)
    ident = uuid.uuid4().hex[:12]
    trace = folder / "frames.perfetto-trace"
    remote = f"/sdcard/Android/data/{package}/files/visual-menu-{ident}.png"
    props = {"debug.df.bench": "0", "debug.df.visualmap": "", "debug.df.visuallan": "",
             "debug.df.visualshot": "", "debug.df.visualmem": "", "debug.df.gputime": "0",
             "debug.df.visualmenu": f"{menu}:{ident}"}
    if phone.pid(package):
        raise RuntimeError(f"Isolated package already active: {package}")
    with phone.props(**props), phone.trace(trace, 65, folder / "trace.pbtxt"):
        pid = None
        try:
            start = boottime_ns(phone)
            launch = phone.shell("am", "start", "-W", "-n", f"{package}/android.app.NativeActivity")
            (folder / "launch.txt").write_text(launch + "\n")
            pid = phone.pid(package)
            if not pid:
                raise RuntimeError("Isolated menu activity did not start")
            memory = phone.sample(pid)
            cutoff = time.monotonic() + 50
            while phone.pid(package) == pid and time.monotonic() < cutoff:
                try:
                    phone.shell("test", "-s", remote)
                    break
                except subprocess.CalledProcessError:
                    time.sleep(0.5)
            end = boottime_ns(phone)
            bench.command(*phone.adb, "pull", remote, folder / "frame.png", timeout=20)
            phone.shell("rm", "-f", remote)
        finally:
            if pid and phone.pid(package) == pid:
                phone.shell("am", "force-stop", package)
    raw = (folder / "frame.png").read_bytes()[:24]
    if not raw.startswith(b"\x89PNG\r\n\x1a\n") or struct.unpack_from(">II", raw, 16) != (1600, 720):
        raise RuntimeError("Menu screenshot did not preserve the A21s app framebuffer")
    frames, losses, _, _ = bench.presented_frames(processor(trace=str(trace)), pid, package, False,
                                                   explicit_windows={menu: (start, end)})
    if any(r["severity"] != "info" or r["name"].startswith("traced_buf_") for r in losses):
        raise RuntimeError("Perfetto lost events during the menu diagnostic")
    rows = frames[menu]
    if len(rows) < 30:
        raise RuntimeError("Insufficient menu surface presents")
    bench.write_csv(folder / "frames.csv", rows)
    bench.write_json(folder / "telemetry.json", memory)
    stats = bench.frame_metrics([r["interval_ns"] for r in rows[1:]], refresh)
    return {"screen": menu, "apk_sha256": build["original_sha256"], "package": package,
            "observed_intervals": len(rows) - 1, "sample_pss_bytes": memory["pss_bytes"],
            "start_to_first_surface_ms": (rows[0]["present_ns"] - start) / 1e6,
            "source": rows[0]["timing_source"], **stats}


def main():
    from perfetto.trace_processor import TraceProcessor
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apks", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--serial", default=bench.DEVICE)
    args = p.parse_args()
    phone = bench.Phone(args.serial)
    if phone.shell("getprop", "ro.product.model") != "SM-A217F":
        raise RuntimeError("Expected the physical A21s")
    refresh = int(phone.shell("dumpsys", "SurfaceFlinger", "--latency").splitlines()[0])
    summaries = []
    for label, package in bench.PACKAGES.items():
        apk = args.apks / (label + ".apk")
        build = json.loads(apk.with_suffix(".json").read_text())
        if build["package"] != package or bench.file_digest(apk) != build["wrapper_sha256"]:
            raise RuntimeError("Isolated menu wrapper identity mismatch")
        phone.ensure_installed(package, apk, build["wrapper_sha256"])
        for menu in ("home", "loadout", "race_setup"):
            dest = args.out / label / menu
            record = dest / "summary.json"
            if record.is_file() and json.loads(record.read_text())["apk_sha256"] == build["original_sha256"]:
                row = json.loads(record.read_text())
            else:
                index = len(list(dest.glob("attempt-*"))) + 1
                run = dest / f"attempt-{index:02d}"
                row = collect(phone, package, build, menu, run, refresh, TraceProcessor)
                row["source_directory"] = str(run)
                bench.write_json(record, row)
            summaries.append(row)
            bench.write_csv(args.out / "summary.csv", summaries, missing="N/A")
            print(f"{label} {menu}: {row['observed_intervals']} surface intervals", flush=True)


if __name__ == "__main__":
    main()
