#!/usr/bin/env python3
"""Collect matched Ironflare Android GPU/CPU diagnostics and presented frame times.

Wrap untouched release payloads locally with `wrap`. Use `run` on the A21s
after both builds are ready. The run command needs the Perfetto Python package,
for example `uv run --with perfetto tools/visual_bench.py run --help`.
"""

import argparse
import contextlib
import csv
import fcntl
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile


PRODUCTION = "com.dronefire.game"
PACKAGES = {"baseline": "com.dronefire.vbba", "final": "com.dronefire.vbfi"}
NATIVE = "lib/arm64-v8a/libmain.so"
BRIDGE = "lib/arm64-v8a/libbnch.so"
SDK = Path.home() / ".local/opt/android"
DEVICE = "192.168.0.242:37343"
LOGCAT_TIME_FORMAT = "+%m-%d %H:%M:%S.%3N"
COMBAT = ("desert", "islands", "alpine", "construction", "japan", "forest")
RACING = ("forest_race", "desert_race")
PHASES = {"normal": (120, 1020), "crowded": (1140, 1590)}
PACKING = r"""
#include <android/log.h>
#include <android/native_activity.h>
#include <arpa/inet.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/system_properties.h>
#include <time.h>

static int map_allowed(const char *map, const char *const *maps, size_t count) {
    for (size_t i = 0; i < count; ++i) {
        if (strcmp(map, maps[i]) == 0) return 1;
    }
    return 0;
}

static void configure_network(const ANativeActivity *activity, const char *map, int racing) {
    char address[PROP_VALUE_MAX];
    if (__system_property_get("debug.df.visuallan", address) <= 0) {
        if (setenv("DF_MAP", map, 1) != 0 || setenv("DF_TPSRUN", "1", 1) != 0) abort();
        return;
    }

    char *port = strchr(address, ':');
    if (!port) abort();
    *port = 0;
    struct in_addr ipv4;
    if (inet_pton(AF_INET, address, &ipv4) != 1) abort();
    unsigned ip = ntohl(ipv4.s_addr);
    if ((ip >> 24) != 10 && (ip >> 20) != 0xac1 && (ip >> 16) != 0xc0a8) abort();
    char *end;
    long number = strtol(port + 1, &end, 10);
    if (*end || number < 1024 || number > 65535) abort();
    *port = ':';

    if (racing && (setenv("DF_RACEREADY", "2", 1) != 0 ||
                   setenv("DF_RACE_LAPS", "9", 1) != 0 ||
                   setenv("DF_RACE_AUTO", "1", 1) != 0)) abort();

    char room[64];
    int written = snprintf(room, sizeof(room), "create:%s:20", map);
    if (written < 0 || written >= sizeof(room) ||
        (!getenv("HOME") && (!activity->internalDataPath || setenv("HOME", activity->internalDataPath, 0) != 0)) ||
        setenv("DF_SERVER", address, 1) != 0 || setenv("DF_ONLINE", room, 1) != 0 ||
        (!racing && setenv("DF_NETTEST", "walk", 1) != 0) || setenv("DF_NAME", "a21sbench", 1) != 0 ||
        setenv("DF_PASS", "local-benchmark-a21s", 1) != 0) abort();
}

static void configure_live(const ANativeActivity *activity) {
    char value[PROP_VALUE_MAX];
    static const char *const racing[] = { RACING_MAPS };
    static const char *const combat[] = { COMBAT_MAPS };
    if (__system_property_get("debug.df.visualmap", value) <= 0) return;
    __android_log_print(ANDROID_LOG_INFO, "IronflareBench", "Live gameplay map: %s", value);
    if (map_allowed(value, racing, sizeof(racing) / sizeof(racing[0]))) {
        char address[PROP_VALUE_MAX];
        if (__system_property_get("debug.df.visuallan", address) > 0) {
            configure_network(activity, value, 1);
            return;
        }
        if (setenv("DF_MAP", value, 1) != 0 || setenv("DF_RACE_AUTO", "1", 1) != 0 ||
            setenv("DF_RACE_LAPS", "99", 1) != 0) abort();
        return;
    }
    if (!map_allowed(value, combat, sizeof(combat) / sizeof(combat[0]))) abort();
    configure_network(activity, value, 0);
}

static void configure_menu(const ANativeActivity *activity) {
    char value[PROP_VALUE_MAX];
    if (__system_property_get("debug.df.visualmenu", value) <= 0) return;
    char *id = strchr(value, ':');
    if (!id || !activity->externalDataPath) abort();
    *id++ = 0;
    const char *const allowed[] = {"home", "loadout", "race_setup"};
    if (!map_allowed(value, allowed, 3) || strlen(id) != 12 ||
        strspn(id, "0123456789abcdef") != 12) abort();
    char path[512];
    int bytes = snprintf(path, sizeof(path), "%s/visual-menu-%s.png", activity->externalDataPath, id);
    if (bytes < 0 || bytes >= sizeof(path) || setenv("DF_LOBBY", value, 1) ||
        setenv("DF_UISHOT", path, 1) || setenv("DF_SERVER", "127.0.0.1", 1)) abort();
}

static void configure_shot(const ANativeActivity *activity) {
    char value[PROP_VALUE_MAX];
    if (__system_property_get("debug.df.visualshot", value) <= 0) return;
    char *id;
    long frame = strtol(value, &id, 10);
    if (frame < 120 || frame > 1200 || *id++ != ':' || strlen(id) != 12 ||
        strspn(id, "0123456789abcdef") != 12 || !activity->externalDataPath) abort();
    char frame_text[8], path[512];
    snprintf(frame_text, sizeof(frame_text), "%ld", frame);
    int bytes = snprintf(path, sizeof(path), "%s/visual-%s.png", activity->externalDataPath, id);
    if (bytes < 0 || bytes >= sizeof(path) ||
        setenv("DF_SHOTAT", frame_text, 1) != 0 ||
        setenv("DF_SHOT", path, 1) != 0) abort();
}

typedef struct {
    const char *key;
    long value;
} Field;

typedef struct {
    char path[512];
    long period;
} MemorySample;

static MemorySample memory_sample;

static void read_memory_fields(const char *path, Field *fields, size_t count) {
    for (size_t i = 0; i < count; ++i) fields[i].value = -1;
    FILE *file = fopen(path, "r");
    if (!file) return;
    char line[256];
    while (fgets(line, sizeof(line), file)) {
        for (size_t i = 0; i < count; ++i) {
            size_t length = strlen(fields[i].key);
            if (strncmp(line, fields[i].key, length) == 0) {
                fields[i].value = strtol(line + length, 0, 10);
                break;
            }
        }
    }
    fclose(file);
}

static void *sample_memory(void *configuration) {
    const MemorySample *options = configuration;
    FILE *output = fopen(options->path, "w");
    if (!output) return 0;
    setvbuf(output, 0, _IOLBF, 0);
    fputs("realtime_ns,monotonic_ns,vm_hwm_kib,vm_rss_kib,rss_anon_kib,rss_file_kib,"
          "rss_shmem_kib,vm_swap_kib,rollup_rss_kib,pss_kib,pss_anon_kib,pss_file_kib,"
          "pss_shmem_kib,swap_pss_kib,private_clean_kib,private_dirty_kib\n", output);

    Field status[] = { {"VmHWM:", -1}, {"VmRSS:", -1}, {"RssAnon:", -1},
                       {"RssFile:", -1}, {"RssShmem:", -1}, {"VmSwap:", -1} };
    Field rollup[] = { {"Rss:", -1}, {"Pss:", -1}, {"Pss_Anon:", -1}, {"Pss_File:", -1},
                       {"Pss_Shmem:", -1}, {"SwapPss:", -1}, {"Private_Clean:", -1},
                       {"Private_Dirty:", -1} };
    const size_t status_count = sizeof(status) / sizeof(status[0]);
    const size_t rollup_count = sizeof(rollup) / sizeof(rollup[0]);
    struct timespec interval = { .tv_sec = options->period / 1000,
                                 .tv_nsec = options->period % 1000 * 1000000 };
    for (int sample = 0; sample < 1800; ++sample) {
        struct timespec realtime, monotonic;
        clock_gettime(CLOCK_REALTIME, &realtime);
        clock_gettime(CLOCK_MONOTONIC, &monotonic);
        read_memory_fields("/proc/self/status", status, status_count);
        read_memory_fields("/proc/self/smaps_rollup", rollup, rollup_count);
        fprintf(output, "%lld%09ld,%lld%09ld", (long long)realtime.tv_sec, realtime.tv_nsec,
                (long long)monotonic.tv_sec, monotonic.tv_nsec);
        for (size_t i = 0; i < status_count; ++i) fprintf(output, ",%ld", status[i].value);
        for (size_t i = 0; i < rollup_count; ++i) fprintf(output, ",%ld", rollup[i].value);
        fputc('\n', output);
        nanosleep(&interval, 0);
    }
    fclose(output);
    return 0;
}

static void configure_memory(const ANativeActivity *activity) {
    char value[PROP_VALUE_MAX];
    if (__system_property_get("debug.df.visualmem", value) <= 0) return;
    char *id;
    memory_sample.period = strtol(value, &id, 10);
    if (memory_sample.period < 75 || memory_sample.period > 2000 || *id++ != ':' ||
        strlen(id) != 12 || strspn(id, "0123456789abcdef") != 12 ||
        !activity->externalDataPath) abort();
    int bytes = snprintf(memory_sample.path, sizeof(memory_sample.path),
                         "%s/visual-memory-%s.csv", activity->externalDataPath, id);
    if (bytes < 0 || bytes >= sizeof(memory_sample.path)) abort();
    pthread_t thread;
    if (pthread_create(&thread, 0, sample_memory, &memory_sample) != 0) abort();
    pthread_detach(thread);
}

__attribute__((visibility("default")))
void ANativeActivity_onCreate(ANativeActivity *activity, void *state, size_t bytes) {
    if (setenv("DF_MUTE", "1", 1) != 0) {
        __android_log_print(ANDROID_LOG_ERROR, "IronflareBench", "Cannot mute benchmark");
        abort();
    }
    configure_live(activity);
    configure_menu(activity);
    configure_shot(activity);
    configure_memory(activity);
    void *library = dlopen("libmain.so", RTLD_NOW | RTLD_LOCAL);
    void (*start)(ANativeActivity *, void *, size_t) =
        library ? dlsym(library, "ANativeActivity_onCreate") : 0;
    if (!start) {
        __android_log_print(ANDROID_LOG_ERROR, "IronflareBench", "%s", dlerror());
        abort();
    }
    start(activity, state, bytes);
}
"""
TRACE = """
buffers {{ size_kb: 32768 fill_policy: RING_BUFFER }}
data_sources {{ config {{ name: "android.surfaceflinger.frametimeline" }} }}
data_sources {{ config {{ name: "android.surfaceflinger.frame" }} }}
data_sources {{
    config {{
        name: "android.log"
        android_log_config {{ log_ids: LID_DEFAULT filter_tags: "raylib" }}
    }}
}}
duration_ms: {duration_ms}
write_into_file: true
file_write_period_ms: 5000
max_file_size_bytes: 134217728
"""
LIVE_FRAME_LOG = re.compile(
    r"frame fps (\d+) cpu ([\d.]+) sim ([\d.]+) scene ([\d.]+) swap ([\d.]+) ms scale ([\d.]+)"
)
LIVE_PARTS_LOG = re.compile(
    r"parts world ([\d.]+) props ([\d.]+) cover ([\d.]+) cars ([\d.]+) soldiers ([\d.]+) fx ([\d.]+)"
)
LIVE_DRAW_LOG = re.compile(r"draws (\d+) tris (\d+)k worst ([\d.]+) ms")
GPU_LOG = re.compile(r"gpu scene ([\d.]+) ms final ([\d.]+) ms")
FRAME_LOG = re.compile(r"bench (?:slow|tick) frame (\d+)")
TRACE_ERROR = re.compile(r"overrun|overwrite|discard|loss|packets_dropped")
PRESENT_QUERY = """
WITH buffer_events AS (
    SELECT f.layer_name, f.frame_number,
           MAX(CASE WHEN f.name = 'PresentFenceSignaled' THEN f.ts END) AS present_ns,
           MAX(CASE WHEN f.name = 'Queue' THEN f.ts END) AS queue_ns,
           MAX(CASE WHEN f.name = 'AcquireFenceSignaled' THEN f.ts END) AS acquire_ns,
           MAX(CASE WHEN f.name = 'Latch' THEN f.ts END) AS latch_ns
    FROM frame_slice f JOIN gpu_track g ON f.track_id = g.id
    WHERE g.scope = 'graphics_frame_event' AND f.dur = 0
      AND f.layer_name GLOB '*{package}*'
    GROUP BY f.layer_name, f.frame_number
)
SELECT present_ns, layer_name, frame_number, NULL AS jank_type,
       NULL AS present_type, 'SurfaceFlinger FrameTracer' AS timing_source,
       queue_ns, acquire_ns, latch_ns
FROM buffer_events
WHERE present_ns IS NOT NULL
ORDER BY present_ns
"""
TIMELINE_QUERY = """
SELECT d.ts + d.dur AS present_ns, f.layer_name, f.surface_frame_token AS frame_number,
       f.jank_type, f.present_type, 'SurfaceFlinger FrameTimeline' AS timing_source,
       NULL AS queue_ns, NULL AS acquire_ns, NULL AS latch_ns
FROM actual_frame_timeline_slice f JOIN process p ON f.upid = p.upid
JOIN actual_frame_timeline_slice d ON f.display_frame_token = d.display_frame_token
JOIN process sf ON d.upid = sf.upid
WHERE p.pid = {pid} AND f.dur > 0 AND f.layer_name GLOB '*{package}*'
  AND f.display_frame_token > 0 AND lower(f.present_type) NOT LIKE '%drop%'
  AND sf.name GLOB '*surfaceflinger' AND d.layer_name IS NULL AND d.dur > 0
ORDER BY present_ns
"""
LOG_QUERY = """
SELECT l.ts, l.msg
FROM android_logs l JOIN thread t USING (utid) JOIN process p USING (upid)
WHERE p.pid = {pid} AND l.tag = 'raylib'
  AND (l.msg GLOB '*bench * frame *' OR l.msg GLOB '*benchmark results*'
       OR l.msg GLOB 'frame fps*' OR l.msg GLOB 'parts world*' OR l.msg GLOB 'draws * tris *'
       OR l.msg GLOB 'gpu scene*')
ORDER BY l.ts
"""


def command(*args, **kwargs):
    return subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def output(*args, timeout=25):
    return command(*args, stdout=subprocess.PIPE, text=True, timeout=timeout).stdout.strip()


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return digest(stream)


def apk_payload(path):
    with zipfile.ZipFile(path) as apk:
        payload = {}
        for item in apk.infolist():
            if item.is_dir() or item.filename.startswith("META-INF/"):
                continue
            if item.filename in ("AndroidManifest.xml", "resources.arsc", BRIDGE):
                continue
            with apk.open(item) as stream:
                payload[item.filename] = digest(stream)
        return payload


def replace_once(data, old, new):
    old = old.encode("utf-16le")
    new = new.encode("utf-16le")
    if len(old) != len(new) or data.count(old) != 1:
        raise ValueError("Unexpected APK manifest or resource table string layout")
    return data.replace(old, new, 1)


def u32(value):
    return struct.pack("<I", value)


def u64(value):
    return struct.pack("<Q", value)


def length_prefixed(data):
    return u32(len(data)) + data


def sign_apk(unsigned, signed, sdk):
    """Use the repository's existing Android key and APK v2 signing format."""
    key = sdk / "debug-key.pem"
    cert = (sdk / "debug-cert.der").read_bytes()
    apk = unsigned.read_bytes()
    eocd = apk.rindex(b"PK\x05\x06")
    central = struct.unpack_from("<I", apk, eocd + 16)[0]
    aggregator = hashlib.sha256()
    chunks = []
    for section in (memoryview(apk)[:central], memoryview(apk)[central:eocd], memoryview(apk)[eocd:]):
        for offset in range(0, len(section), 1 << 20):
            chunk = section[offset:offset + (1 << 20)]
            h = hashlib.sha256(b"\xa5" + u32(len(chunk)))
            h.update(chunk)
            chunks.append(h.digest())
    aggregator.update(b"\x5a" + u32(len(chunks)))
    for chunk in chunks:
        aggregator.update(chunk)

    algorithm = u32(0x0103)
    signed_data = (length_prefixed(length_prefixed(algorithm + length_prefixed(aggregator.digest())))
                   + length_prefixed(length_prefixed(cert)) + u32(0))
    signature = command("openssl", "dgst", "-sha256", "-sign", key,
                        input=signed_data, stdout=subprocess.PIPE).stdout
    public = command("openssl", "pkey", "-in", key, "-pubout", "-outform", "DER",
                     stdout=subprocess.PIPE).stdout
    signer = (length_prefixed(signed_data)
              + length_prefixed(length_prefixed(algorithm + length_prefixed(signature)))
              + length_prefixed(public))
    pair = u32(0x7109871A) + length_prefixed(length_prefixed(signer))
    block_entries = u64(len(pair)) + pair
    block_size = u64(len(block_entries) + 24)
    block = block_size + block_entries + block_size + b"APK Sig Block 42"
    tail = bytearray(apk[eocd:])
    struct.pack_into("<I", tail, 16, central + len(block))
    with signed.open("wb") as stream:
        stream.write(memoryview(apk)[:central])
        stream.write(block)
        stream.write(memoryview(apk)[central:eocd])
        stream.write(tail)


def dump_apk(sdk, apk):
    info = output(sdk / "build-tools/aapt2", "dump", "badging", apk)
    return re.search(r"package: name='([^']+)'", info)[1]


def wrapper_manifest(sdk, source, original, package, tmp):
    # A relative UpdateProvider name resolves under the wrapper package,
    # but classes.dex stays byte-identical and uses the production name.
    if ".UpdateProvider".encode("utf-16le") not in original:
        return replace_once(replace_once(original, PRODUCTION, package), "main", "bnch")

    root = Path(__file__).resolve().parents[1]
    block = (root / "build.zig").read_text().split("const manifest_xml =", 1)[1].split("\n;", 1)[0]
    template = "\n".join(line.strip()[2:] for line in block.splitlines() if line.strip())
    aapt = sdk / "build-tools/aapt2"
    version = re.search(r"versionCode='(\d+)'", output(aapt, "dump", "badging", source))[1]
    template = template.replace("@VERSION_CODE@", version)
    resources = tmp / "res.zip"
    command(aapt, "compile", "--dir", root / "src/client/android/res", "-o", resources)

    def compile_manifest(xml):
        manifest = tmp / "AndroidManifest.xml"
        manifest.write_text(xml)
        compiled = tmp / "manifest.apk"
        command(aapt, "link", "-o", compiled, "--manifest", manifest,
                "-I", sdk / "platform/android.jar", resources)
        with zipfile.ZipFile(compiled) as apk:
            return apk.read("AndroidManifest.xml")

    if compile_manifest(template) != original:
        raise ValueError(f"Current Android manifest template does not match {source}")
    xml = template.replace(PRODUCTION, package).replace(
        'android:name=".UpdateProvider"', f'android:name="{PRODUCTION}.UpdateProvider"')
    return compile_manifest(xml.replace('android:value="main"', 'android:value="bnch"'))


def wrap(args):
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        tmp = Path(tmp)
        sdk = args.sdk
        bridge = tmp / "libbnch.so"
        compiler = sdk / "ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang"
        command(compiler, "-x", "c", "-", "-Os", "-fPIC", "-shared", "-Wl,-z,defs",
                "-ldl", "-llog", "-o", bridge,
                input=PACKING.replace("RACING_MAPS", ", ".join(map(json.dumps, RACING)))
                             .replace("COMBAT_MAPS", ", ".join(map(json.dumps, COMBAT))),
                text=True)
        for label, source in (("baseline", args.baseline), ("final", args.final)):
            if source is None:
                continue
            package = PACKAGES[label]
            if dump_apk(sdk, source) != PRODUCTION:
                raise ValueError(f"Expected {PRODUCTION} in {source}")
            plain, aligned = tmp / "plain.apk", tmp / "aligned.apk"
            signed = args.out / f"{label}.apk"
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(plain, "w") as clone:
                for entry in original.infolist():
                    name = entry.filename
                    if name.startswith("META-INF/"):
                        continue
                    if name == "AndroidManifest.xml":
                        clone.writestr(entry, wrapper_manifest(sdk, source, original.read(entry), package, tmp))
                    elif name == "resources.arsc":
                        clone.writestr(entry, replace_once(original.read(entry), PRODUCTION, package))
                    else:
                        with original.open(entry) as incoming, clone.open(entry, "w") as outgoing:
                            shutil.copyfileobj(incoming, outgoing)
                clone.write(bridge, BRIDGE, compress_type=zipfile.ZIP_DEFLATED)
            command(sdk / "build-tools/zipalign", "-f", "-p", "4", plain, aligned)
            sign_apk(aligned, signed, sdk)
            if dump_apk(sdk, signed) != package:
                raise ValueError(f"Incorrect package ID in {signed}")
            payload = apk_payload(signed)
            if NATIVE not in payload or payload != apk_payload(source):
                raise ValueError(f"Release payload mismatch in {signed}")
            manifest = output(sdk / "build-tools/aapt2", "dump", "xmltree", signed,
                              "--file", "AndroidManifest.xml")
            if not re.search(r'android:value\([^)]*\)="bnch"', manifest):
                raise ValueError(f"Missing native bridge metadata in {signed}")
            metadata = {
                "label": label, "package": package,
                "original_apk": str(source.resolve()), "original_bytes": source.stat().st_size,
                "original_sha256": file_digest(source), "wrapper_sha256": file_digest(signed),
                "original_native_sha256": payload[NATIVE], "bridge_sha256": file_digest(bridge),
                "supports_live": True, "supports_screenshots": True,
                "supports_loading_memory": True,
                "payload_sha256": payload,
            }
            write_json(signed.with_suffix(".json"), metadata)
            print(f"{signed} ({package}), verified {len(payload)} unmodified release entries", flush=True)


def write_json(path, data):
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(data, indent=2) + "\n")
    pending.replace(path)


def write_csv(path, rows, missing=""):
    if not rows:
        return
    pending = path.with_suffix(path.suffix + ".tmp")
    with pending.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({key: missing if value is None else value for key, value in row.items()}
                         for row in rows)
    pending.replace(path)


class Phone:
    def __init__(self, serial):
        self.adb = ["adb", "-s", serial]

    def shell(self, *args, timeout=25):
        return output(*self.adb, "shell", shlex.join([str(arg) for arg in args]), timeout=timeout)

    def sample(self, pid, memory=True):
        battery = self.shell("dumpsys", "battery")
        thermal = self.shell("dumpsys", "thermalservice")
        pss = self.shell("dumpsys", "meminfo", pid) if memory and pid else ""
        status_text = ""
        if memory and pid:
            with contextlib.suppress(subprocess.CalledProcessError):
                status_text = self.shell("cat", f"/proc/{pid}/status")
        hwm = re.search(r"^VmHWM:\s*(\d+)", status_text, re.MULTILINE)
        ap = re.search(r"mValue=(-?[\d.]+), mType=0, mName=AP,", thermal)
        total = re.search(r"TOTAL PSS:\s*(\d+)", pss)
        gpu = re.search(r"^\s*Graphics:\s*(\d+)", pss, re.MULTILINE)
        rss = re.search(r"TOTAL RSS:\s*(\d+)", pss)
        temp = re.search(r"temperature:\s*(-?\d+)", battery)
        status = re.search(r"Thermal Status:\s*(\d+)", thermal)
        return {
            "epoch": time.time(),
            "pid": pid,
            "battery_c": int(temp[1]) / 10 if temp else None,
            "ap_c": float(ap[1]) if ap else None,
            "thermal_state": int(status[1]) if status else None,
            "charging": any(plug in battery for plug in ("AC powered: true", "USB powered: true",
                                                         "Wireless powered: true", "Dock powered: true")),
            "pss_bytes": int(total[1]) * 1024 if total else None,
            "rss_bytes": int(rss[1]) * 1024 if rss else None,
            "kernel_rss_high_water_bytes": int(hwm[1]) * 1024 if hwm else None,
            "graphics_pss_bytes": int(gpu[1]) * 1024 if gpu else None,
        }

    def ensure_installed(self, package, apk, sha256):
        if self.pid(package):
            raise RuntimeError(f"Refusing to stop running benchmark package {package}")
        with contextlib.suppress(subprocess.CalledProcessError, subprocess.TimeoutExpired):
            paths = self.shell("pm", "path", package).splitlines()
            if len(paths) == 1 and paths[0].startswith("package:"):
                installed = self.shell("sha256sum", paths[0][len("package:"):], timeout=15)
                if installed.split() and installed.split()[0] == sha256:
                    return
        command(*self.adb, "install", "-r", apk, timeout=180)

    def pid(self, package):
        try:
            return int(self.shell("pidof", package).split()[0])
        except subprocess.CalledProcessError:
            return None

    @contextlib.contextmanager
    def props(self, **values):
        prior = {key: self.shell("getprop", key) for key in values}
        try:
            for key, value in values.items():
                self.shell("setprop", key, value)
            yield
        finally:
            for key, value in prior.items():
                self.shell("setprop", key, value)

    @contextlib.contextmanager
    def trace(self, path, duration, config):
        remote = f"/data/misc/perfetto-traces/ironflare-{uuid.uuid4().hex}.perfetto-trace"
        config.write_text(TRACE.format(duration_ms=int(duration * 1000)))
        launch = command(*self.adb, "shell", "perfetto", "-D", "--txt", "-c", "-", "-o", remote,
                         input=config.read_text(), stdout=subprocess.PIPE, text=True, timeout=40)
        pid = int(launch.stdout.strip().splitlines()[-1])
        try:
            yield
        finally:
            with contextlib.suppress(subprocess.CalledProcessError):
                self.shell("kill", "-TERM", pid)
            for _ in range(20):
                try:
                    self.shell("ps", "-p", pid)
                except subprocess.CalledProcessError as error:
                    if error.returncode != 1:
                        raise
                    break
                time.sleep(0.15)
            try:
                command(*self.adb, "pull", remote, path, timeout=60, stdout=subprocess.DEVNULL)
            finally:
                self.shell("rm", "-f", remote)


def frame_metrics(intervals, period_ns):
    if not intervals:
        return dict.fromkeys(("duration_s", "avg_fps", "low_1pct_fps", "low_0_1pct_fps",
                              "p50_ms", "p95_ms", "p99_ms", "p99_9_ms", "missed_vsync"))
    ordered = sorted(intervals)
    count = len(ordered)
    total = sum(ordered)
    metrics = {
        "duration_s": total / 1e9, "avg_fps": count * 1e9 / total,
        "low_1pct_fps": 1e9 / statistics.mean(ordered[-math.ceil(count * 0.01):]),
        "low_0_1pct_fps": 1e9 / statistics.mean(ordered[-math.ceil(count * 0.001):]),
        "missed_vsync": sum(max(0, (ns + period_ns // 2) // period_ns - 1) for ns in ordered),
    }
    for label, percentile in (("p50", .50), ("p95", .95), ("p99", .99), ("p99_9", .999)):
        metrics[label + "_ms"] = ordered[math.ceil(count * percentile) - 1] / 1e6
    return metrics


def sustained_windows(rows, period_ns, seconds=60):
    if not rows:
        return []
    length = seconds * 1_000_000_000
    origin = rows[0]["present_ns"]
    groups = {}
    for row in rows[1:]:
        elapsed = row["present_ns"] - origin
        interval = row["interval_ns"]
        start = elapsed // length
        if (elapsed - interval) // length == start:
            groups.setdefault(start, []).append(interval)
    return [{"start_s": index * seconds, "presented_intervals": len(intervals),
             **frame_metrics(intervals, period_ns)} for index, intervals in sorted(groups.items())]


def frame_windows(logs, race_round):
    """Use observed engine markers and clip between measured frames."""
    logs = [(row.ts, FRAME_LOG.search(row.msg), row.msg) for row in logs]
    offset = 0
    previous = None
    for i, (_, marker, _) in enumerate(logs):
        if marker:
            current = int(marker[1])
            if previous is not None and current < previous:
                offset = i
            previous = current
    logs = logs[offset:]
    phases = {"race_combat": (120, math.inf)} if race_round else PHASES
    windows = {}
    for phase, (start, stop) in phases.items():
        last_frame = stop - 60 if phase == "normal" else stop - 1
        times = [ts for ts, marker, _ in logs if marker and start <= int(marker[1]) <= last_frame]
        if len(times) < 2:
            continue
        end = times[-1]
        if phase != "normal":
            # Output follows the last gameplay sample and precedes the results screen.
            end = next((ts for ts, _, msg in logs if ts > end and "benchmark results" in msg), end)
        windows[phase] = (times[0], end)
    return windows


def presented_frames(trace, pid, package, race_round, live_seconds=0, live_phase="live_race", live_gate_ns=0, explicit_windows=None):
    with trace as processor:
        losses = [vars(row) for row in processor.query(
            "SELECT name, value, severity FROM stats WHERE value > 0")
                  if TRACE_ERROR.search(row.name)]
        logs = list(processor.query(LOG_QUERY.format(pid=pid)))
        if explicit_windows is not None:
            windows = explicit_windows
        elif live_seconds:
            marks = [row.ts for row in logs if LIVE_FRAME_LOG.search(row.msg)]
            start = max(marks[0], live_gate_ns) if marks else 0
            windows = {live_phase: (start + 5_000_000_000,
                                     start + int((5 + live_seconds) * 1e9))} if marks else {}
        else:
            windows = frame_windows(logs, race_round)
        frame_tracer = list(processor.query(PRESENT_QUERY.format(package=package)))
        timeline = list(processor.query(TIMELINE_QUERY.format(pid=pid, package=package)))
    if not windows:
        raise RuntimeError("Perfetto trace lacks benchmark phase markers")
    all_frames = {}
    for phase, (start, end) in windows.items():
        candidates = []
        for rows in (frame_tracer, timeline):
            layers = {}
            for frame in rows:
                if start <= frame.present_ns <= end:
                    layers.setdefault(frame.layer_name, {}).setdefault(frame.present_ns, frame)
            best = max(layers.values(), default={}, key=len)
            if best:
                candidates.append(best)
        best = max(candidates, default={}, key=len)
        # A sparsely updating activity/decor layer cannot stand in for the gameplay surface.
        if len(best) < max(10, (end - start) / 1e9 * 10):
            all_frames[phase] = []
            continue
        frames = []
        previous = None
        for timestamp, row in sorted(best.items()):
            frames.append({
                "present_ns": timestamp, "interval_ns": timestamp - previous if previous else None,
                "frame_number": row.frame_number, "layer": row.layer_name,
                "timing_source": row.timing_source, "present_type": row.present_type,
                "jank_type": row.jank_type, "queue_ns": row.queue_ns,
                "acquire_fence_ns": row.acquire_ns, "latch_ns": row.latch_ns,
                "queue_to_acquire_ms": (max(0, row.acquire_ns - row.queue_ns) / 1e6
                                        if row.acquire_ns is not None and row.queue_ns is not None else None),
            })
            previous = timestamp
        all_frames[phase] = frames
    return all_frames, losses, windows, logs


def wait_for_workload(phone, pid, package, folder, timeout, memory_period, live_seconds, log_since):
    """Wait for completion without clearing another app's logs."""
    deadline = time.monotonic() + timeout
    next_memory = time.monotonic() + memory_period
    samples = []
    results_ready = False
    live_until = None
    live_started = None
    next_update = None
    poll_s = 2 if live_seconds > 120 else 0.75
    with (folder / "logcat.txt").open("w") as log:
        watcher = subprocess.Popen(
            [*phone.adb, "logcat", "-v", "epoch", "-T", log_since, f"--pid={pid}",
             "-s", "raylib", "IronflareBench"],
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with (folder / "logcat.txt").open() as reader:
                while time.monotonic() < deadline:
                    for line in reader:
                        if "benchmark results" in line:
                            results_ready = True
                        if live_seconds and live_until is None and LIVE_FRAME_LOG.search(line):
                            live_started = time.monotonic()
                            live_until = live_started + 6 + live_seconds
                            next_update = live_started + 60
                            deadline = live_until + 10
                    if results_ready:
                        break
                    if live_until is not None and time.monotonic() >= live_until:
                        return None, samples
                    if watcher.poll() is not None or phone.pid(package) != pid:
                        break
                    if memory_period and time.monotonic() >= next_memory:
                        sample = phone.sample(pid)
                        samples.append(sample)
                        if live_seconds > 120:
                            with (folder / "live-telemetry.jsonl").open("a") as telemetry:
                                telemetry.write(json.dumps(sample) + "\n")
                        next_memory = time.monotonic() + memory_period
                    if next_update and time.monotonic() >= next_update:
                        elapsed = time.monotonic() - live_started
                        print(f"  {package} live gameplay {elapsed:.0f}/{live_seconds:.0f}s", flush=True)
                        next_update += 60
                    time.sleep(poll_s)
        finally:
            watcher.terminate()
            watcher.wait(timeout=10)
    if not results_ready:
        raise RuntimeError(f"Benchmark completion was not observed. See {folder / 'logcat.txt'}")
    path = f"/sdcard/Android/data/{package}/files/results.json"
    for _ in range(5):
        try:
            return json.loads(phone.shell("cat", path)), samples
        except (json.JSONDecodeError, subprocess.CalledProcessError):
            time.sleep(0.2)
    raise RuntimeError(f"Unable to read fresh benchmark report for {package}")


def wait_for_cooldown(phone, max_battery, max_wait):
    sample = phone.sample(None)
    if max_battery is None:
        return sample
    deadline = time.monotonic() + max_wait
    while sample["battery_c"] is None or sample["battery_c"] > max_battery:
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Battery did not reach {max_battery:g} °C. Last sample was {sample}")
        time.sleep(min(15, max(0, deadline - time.monotonic())))
        sample = phone.sample(None)
    return sample


def live_report(folder, map_id, build_meta, model, logs, window, private_server):
    sections = []
    gpu_times = []
    draw_counts = []
    triangles = []
    for row in logs:
        if not window[0] <= row.ts <= window[1]:
            continue
        if match := LIVE_FRAME_LOG.search(row.msg):
            fields = ("engine_fps", "cpu_ms", "sim_ms", "scene_cpu_ms", "swap_ms", "render_scale")
            sections.append({"ts_ns": row.ts, **dict(zip(fields, map(float, match.groups())))})
        if match := LIVE_PARTS_LOG.search(row.msg):
            if sections and 0 <= row.ts - sections[-1]["ts_ns"] <= 10_000_000:
                fields = ("world_ms", "props_ms", "cover_ms", "cars_ms", "soldiers_ms", "fx_ms")
                sections[-1].update(zip(fields, map(float, match.groups())))
        if match := LIVE_DRAW_LOG.search(row.msg):
            draw_counts.append(int(match[1]))
            triangles.append(int(match[2]) * 1000)
        if match := GPU_LOG.search(row.msg):
            gpu_times.append(float(match[1]) + float(match[2]))
    if not sections:
        raise RuntimeError("No live engine profiling intervals found")
    fields = dict.fromkeys(key for section in sections for key in section)
    write_csv(folder / "live-sections.csv", [{key: row.get(key) for key in fields} for row in sections])
    text = (folder / "logcat.txt").read_text()
    screen = re.search(r"Screen size:\s+(\d+) x (\d+)", text)
    gpu = re.search(r"Renderer:\s+([^\n]+)", text)
    scales = sorted({row["render_scale"] for row in sections})
    return {
        "device": model, "build": build_meta["original_sha256"], "observed_scales": scales,
        "gpu": gpu[1] if gpu else None, "screen": list(map(int, screen.groups())) if screen else [],
        "render_scale": mean_field(sections, "render_scale"), "maps": [{
            "map": map_id, "load_s": None, "memory_mb": None,
            "run": {
                "avg_fps": mean_field(sections, "engine_fps"),
                "cpu_ms": mean_field(sections, "cpu_ms"),
                "gpu_ms": statistics.mean(gpu_times) if gpu_times else None,
                "draws": statistics.mean(draw_counts) if draw_counts else None,
                "triangles": statistics.mean(triangles) if triangles else None,
                "bots": (9 if private_server else 15) if map_id in COMBAT else 0,
            },
        }],
    }


def report_loading_memory(folder):
    with (folder / "loading-memory.csv").open() as stream:
        rows = [{key: int(value) for key, value in row.items()}
                for row in csv.DictReader(stream) if None not in row and None not in row.values()]
    pss = [row for row in rows if row["pss_kib"] >= 0]
    if not pss:
        raise RuntimeError("The isolated process could not read /proc/self/smaps_rollup")
    log = (folder / "logcat.txt").read_text()
    marks = re.findall(r"(?m)^\s*(\d+)\.(\d+) [^\n]*?\bMEM (.*?) used (\d+) free (\d+) mmap (\d+)", log)
    stages = []
    for seconds, fraction, mark, used, free, mapped in marks:
        stamp = int(seconds) * 1_000_000_000 + int(fraction.ljust(9, "0"))
        sample = min(pss, key=lambda row: abs(row["realtime_ns"] - stamp))
        stages.append({"stage": mark, "realtime_ns": stamp,
                       "sample_distance_ms": abs(sample["realtime_ns"] - stamp) / 1e6,
                       "heap_used_kib": int(used), "heap_free_kib": int(free),
                       "heap_mmap_kib": int(mapped),
                       **{field: value for field, value in sample.items() if field not in
                          ("realtime_ns", "monotonic_ns")}})
    write_csv(folder / "loading-stages.csv", stages)
    write_json(folder / "loading-memory-summary.json", {
        "samples": len(rows), "pss_samples": len(pss),
        "sample_at_peak_pss": max(pss, key=lambda row: row["pss_kib"]),
        "sample_at_peak_rss": max(rows, key=lambda row: row["vm_rss_kib"]),
        "highest_reported_vm_hwm_kib": max(row["vm_hwm_kib"] for row in rows),
        "median_pss_kib": statistics.median(row["pss_kib"] for row in pss),
    })


def scene_resolution(folder, report):
    if not report["screen"] or report["render_scale"] is None:
        return None
    text = (folder / "logcat.txt").read_text()
    width, height = report["screen"]
    scales = report.get("observed_scales", [report["render_scale"]])
    textures = {tuple(map(int, xy)) for xy in re.findall(r"\((\d+)x(\d+) \| R8G8B8A8 \|", text)}
    if 1 in scales:
        textures.add((width, height))
    # Normal-mode frame logs round the adaptive scene scale to two places.
    variants = [f"{w}x{h}" for w, h in sorted(textures)
                if any(abs(w / width - scale) < .006 and abs(h / height - scale) < .006
                       for scale in scales)]
    return "/".join(variants) if variants else None


def measure_round(args, processor, phone, label, package, map_id, folder, period_ns):
    folder.mkdir(parents=True)
    if phone.pid(package):
        raise RuntimeError(f"{package} was already running before this round")
    race_round = args.race_combat and map_id in RACING
    live_seconds = args.live_seconds
    if live_seconds:
        # An interrupted multi-map benchmark can leave its next scene armed.
        phone.shell("rm", "-f", f"/sdcard/Android/data/{package}/files/bench.state")
    memory_id = uuid.uuid4().hex[:12]
    schedule = [args.warmup_map, map_id] if args.warmup_map else [map_id]
    token = ("bazooka-" if race_round else "visual-") + uuid.uuid4().hex[:12] + ":" + ",".join(schedule)
    props = {
        "debug.df.bench": "0" if live_seconds else token,
        "debug.df.visualmap": map_id if live_seconds else "",
        "debug.df.visuallan": args.private_server or "",
        "debug.df.visualshot": "",
        "debug.df.visualmem": f"{args.loading_memory_ms}:{memory_id}" if args.loading_memory_ms else "",
        "debug.df.gputime": "1" if args.gpu else "0",
    }
    if args.race_vehicle is not None:
        props["debug.df.racecar"] = str(args.race_vehicle)
    if args.nitro_overlay_hidden:
        props["debug.df.nitroskip"] = "1"
    trace = folder / "frames.perfetto-trace"
    before = phone.sample(None)
    after = None
    started = False
    pid = None
    live_gate_ns = 0
    log_offset = args.server_log.stat().st_size if args.server_log else 0
    try:
        with phone.props(**props):
            with phone.trace(trace, args.round_timeout + live_seconds + 30, folder / "trace.pbtxt"):
                log_since = phone.shell("date", LOGCAT_TIME_FORMAT)
                started = True
                launch = phone.shell("am", "start", "-W", "-n", f"{package}/android.app.NativeActivity")
                (folder / "launch.txt").write_text(launch + "\n")
                pid = phone.pid(package)
                if not pid:
                    raise RuntimeError(f"{package} failed to start. See {folder / 'launch.txt'}")
                population = contextlib.nullcontext(0)
                if args.race_observer:
                    from visual_race_observer import active_field
                    population = active_field(phone, args.server_log, log_offset, args.race_observer,
                                              args.private_server, folder, map_id)
                with population as live_gate_ns:
                    report, samples = wait_for_workload(phone, pid, package, folder, args.round_timeout,
                                                        args.memory_period, live_seconds, log_since)
                if args.server_log and map_id in COMBAT:
                    with args.server_log.open() as source:
                        source.seek(log_offset)
                        private_log = source.read()
                    (folder / "population-server.log").write_text(private_log)
                    created = re.search(r"room (\d+) created on " + re.escape(map_id) + r"\b", private_log)
                    room = created[1] if created else ""
                    prefix = rf"(?m)^room {room}: "
                    starts = re.findall(prefix + r"round \d+ started, \d+ min, (\d+) humans (\d+) bots", private_log)
                    joins = re.findall(prefix + r"(\S+) joined slot ", private_log)
                    if joins != ["a21sbench"] or not starts or any(tuple(counts) != ("1", "9") for counts in starts):
                        raise RuntimeError("Private server did not confirm one human and nine bots for this map")
                    if re.search(prefix + r"a21sbench (?:timed out|left)", private_log):
                        raise RuntimeError("Ten-player combat session ended before the measurement")
                    write_json(folder / "population.json", {"room": room, "map": map_id, "playing_humans": 1,
                                                           "playing_bots": 9, "round_starts": len(starts)})
    finally:
        if started:
            active_pid = phone.pid(package)
            if active_pid and (pid is None or active_pid == pid):
                # The isolated package was confirmed stopped before this round.
                try:
                    after = phone.sample(active_pid)
                finally:
                    phone.shell("am", "force-stop", package)
    if after is None:
        raise RuntimeError(f"Benchmark process disappeared before endpoint sampling: {package}")
    if args.loading_memory_ms:
        remote = f"/sdcard/Android/data/{package}/files/visual-memory-{memory_id}.csv"
        command(*phone.adb, "pull", remote, folder / "loading-memory.csv", timeout=30)
        phone.shell("rm", "-f", remote)
        report_loading_memory(folder)
    write_csv(folder / "telemetry.csv", [before, *samples, after])
    live_phase = "live_race" if map_id in RACING else "live_combat"
    frames, losses, windows, logs = presented_frames(
        processor(trace=str(trace)), pid, package, race_round, live_seconds, live_phase, live_gate_ns)
    build_meta = json.loads((args.apks / f"{label}.json").read_text())
    if live_seconds:
        report = live_report(folder, map_id, build_meta, phone.shell("getprop", "ro.product.model"),
                             logs, windows[live_phase], args.private_server)
    elif race_round:
        begin, end = windows["race_combat"]
        scales = [float(match[6]) for row in logs if begin <= row.ts <= end
                  and (match := LIVE_FRAME_LOG.search(row.msg))]
        if scales:
            report["observed_scales"] = sorted(set(scales))
            report["logged_mean_render_scale"] = statistics.mean(scales)
    write_json(folder / "engine.json", report)
    if [record["map"] for record in report["maps"]] != schedule:
        raise RuntimeError(f"The app ran the wrong map. See {folder / 'engine.json'}")
    write_json(folder / "trace-status.json", {"loss_counters": losses, "phase_windows_ns": windows})
    if any(row["severity"] != "info" or row["name"].startswith("traced_buf_") for row in losses):
        raise RuntimeError(f"Perfetto reported buffer loss. See {folder / 'trace-status.json'}")
    result = {}
    engine = report["maps"][-1]
    for phase, rows in frames.items():
        if not rows:
            print(f"  No validated display-present events for {map_id}/{phase} ({label})",
                  file=sys.stderr)
        write_csv(folder / f"{phase}-frames.csv", rows)
        if live_seconds >= 120:
            write_csv(folder / f"{phase}-minutes.csv", sustained_windows(rows, period_ns))
        values = frame_metrics([row["interval_ns"] for row in rows[1:]], period_ns)
        stat = engine["full_match" if phase == "crowded" else "run"]
        participants = (10 if args.race_observer else 11) if map_id in RACING else round(stat["bots"] + 1, 1)
        scores = {
            **values, "engine_fps": stat["avg_fps"], "cpu_ms": stat["cpu_ms"],
            "gpu_ms": stat["gpu_ms"], "load_ms": engine["load_s"] * 1000 if engine["load_s"] else None,
            "draw_calls": stat["draws"], "submitted_triangles": stat["triangles"],
            "submitted_vertices": None, "participants": participants,
            "mean_queue_to_acquire_ms": mean_field(rows, "queue_to_acquire_ms"),
            "engine_endpoint_pss_bytes": (round(engine["memory_mb"] * (1 << 20))
                                          if engine["memory_mb"] else None),
            "peak_sampled_pss_bytes": peak(samples + [after], "pss_bytes"),
            "median_play_pss_bytes": median(samples, "pss_bytes"),
            "peak_sampled_rss_bytes": peak(samples + [after], "rss_bytes"),
            "kernel_rss_high_water_bytes": peak(samples + [after], "kernel_rss_high_water_bytes"),
            "peak_sampled_graphics_pss_bytes": peak(samples + [after], "graphics_pss_bytes"),
            "gpu_memory_bytes": None, "start_battery_c": before["battery_c"],
            "end_battery_c": after["battery_c"], "peak_ap_c": peak([before, *samples, after], "ap_c"),
            "peak_thermal_state": peak([before, *samples, after], "thermal_state"),
            "start_charging": before["charging"], "end_charging": after["charging"],
            "build_id": report["build"], "apk_sha256": build_meta["original_sha256"],
            "device": report["device"], "gpu": report["gpu"],
            "screen": "x".join(map(str, report["screen"])), "refresh_hz": 1e9 / period_ns,
            "configured_render_scale": 0.85 if live_seconds else report["render_scale"],
            "logged_mean_render_scale": report.get("logged_mean_render_scale", report["render_scale"]),
            "map": map_id, "phase": phase,
            "observed_scene_resolution": scene_resolution(folder, report),
            "shader_errors": len(re.findall(r"SHADER:.*(?:fail|error)", (folder / "logcat.txt").read_text(), re.I)),
            "mode": "racing" if map_id in RACING else "combat",
            "timing_source": rows[0]["timing_source"] if rows else None,
        }
        result[phase] = scores, rows
    write_json(folder / "metrics.json", [scores for scores, _ in result.values()])
    return result


def peak(samples, key):
    return max((row[key] for row in samples if row[key] is not None), default=None)


def median(samples, key):
    values = [row[key] for row in samples if row[key] is not None]
    return statistics.median(values) if values else None


def mean_field(rows, key):
    values = [row[key] for row in rows if row[key] is not None]
    return statistics.mean(values) if values else None


def group_results(rounds, label, repetition, period_ns):
    results = []
    phases = dict.fromkeys(phase for dataset in rounds for phase in dataset)
    for phase in phases:
        datasets = [dataset[phase] for dataset in rounds if phase in dataset]
        metrics = [scores for scores, _ in datasets]
        intervals = [frame["interval_ns"] for _, frames in datasets for frame in frames[1:]]
        meta = {field: metrics[0][field] for field in ("build_id", "apk_sha256", "device", "gpu", "screen",
                "refresh_hz", "configured_render_scale", "map", "phase", "mode", "timing_source",
                "observed_scene_resolution")}
        meta.update(build_variant=label, repetition=repetition, rounds=len(datasets),
                    presented_intervals=len(intervals))
        for source in ("timing_source", "screen", "configured_render_scale", "observed_scene_resolution"):
            if len({score[source] for score in metrics}) > 1:
                meta[source] = "varied"
        result = {**meta, **frame_metrics(intervals, period_ns)}
        for field in ("engine_fps", "cpu_ms", "gpu_ms", "load_ms", "draw_calls",
                      "submitted_triangles", "submitted_vertices", "participants", "median_play_pss_bytes",
                      "logged_mean_render_scale", "mean_queue_to_acquire_ms"):
            result[field] = mean_field(metrics, field)
        for field in ("engine_endpoint_pss_bytes", "peak_sampled_pss_bytes", "peak_sampled_graphics_pss_bytes",
                      "gpu_memory_bytes", "peak_ap_c", "peak_thermal_state", "peak_sampled_rss_bytes",
                      "shader_errors", "kernel_rss_high_water_bytes"):
            result[field] = peak(metrics, field)
        result["start_battery_c"] = metrics[0]["start_battery_c"]
        result["end_battery_c"] = metrics[-1]["end_battery_c"]
        result["start_charging"] = metrics[0]["start_charging"]
        result["end_charging"] = metrics[-1]["end_charging"]
        result["rounds_with_present_data"] = sum(bool(frames) for _, frames in datasets)
        results.append(result)
    return results


def run(args):
    from perfetto.trace_processor import TraceProcessor

    phone = Phone(args.serial)
    model = phone.shell("getprop", "ro.product.model")
    if model != "SM-A217F" and not args.allow_other_device:
        raise RuntimeError(f"Expected Galaxy A21s SM-A217F, got {model}")
    if not args.maps or len(set(args.maps)) != len(args.maps):
        raise ValueError("Choose one or more distinct maps")
    modules = phone.shell("perfetto", "--query")
    if "android.surfaceflinger.frame" not in modules and "android.surfaceflinger.frametimeline" not in modules:
        raise RuntimeError("No supported SurfaceFlinger trace data source")
    period_ns = int(phone.shell("dumpsys", "SurfaceFlinger", "--latency").splitlines()[0])
    if period_ns <= 0:
        raise RuntimeError("SurfaceFlinger did not report the display's refresh period")
    args.out.mkdir(parents=True)
    app_data = {}
    for label in args.builds:
        apk = args.apks / f"{label}.apk"
        data = json.loads(apk.with_suffix(".json").read_text())
        if data["package"] != PACKAGES[label] or file_digest(apk) != data["wrapper_sha256"]:
            raise RuntimeError(f"Missing verified, isolated benchmark wrapper for {apk}")
        if args.live_seconds and not data.get("supports_live"):
            raise RuntimeError("Rebuild the APK wrappers with continuous gameplay support")
        if args.loading_memory_ms and not data.get("supports_loading_memory"):
            raise RuntimeError("Rebuild the APK wrappers with loading memory support")
        phone.ensure_installed(data["package"], apk, data["wrapper_sha256"])
        app_data[label] = {k: v for k, v in data.items() if k != "payload_sha256"}

    minimum_seconds = args.minimum_seconds if not args.live_seconds else args.live_seconds - 1
    write_json(args.out / "session.json", {
        "device": model, "android": phone.shell("getprop", "ro.build.version.release"),
        "build_fingerprint": phone.shell("getprop", "ro.build.fingerprint"),
        "shell_wm_size": phone.shell("wm", "size"), "vsync_period_ns": period_ns,
        "seed": None if args.live_seconds else 4242,
        "vsync_hint": True, "explicit_gameplay_fps_cap": None,
        "default_mobile_profile": "medium",
        "bench_override_scale": None if args.live_seconds else 0.85,
        "bench_override_effects": None if args.live_seconds else 0,
        "bench_fov": None if args.live_seconds else 80,
        "bench_view_distance": None if args.live_seconds else 1,
        "configured_scene_resolution": "floor(screen * render scale * rendering DPI ratio)",
        "simulation": ("Realtime, default mobile settings" if args.live_seconds else
                       "Fixed 45 Hz step in ordinary benchmark; realtime in race-combat variant."),
        "combat_route": "Stationary pan, inward-facing ring, cross-map sweep with aim/fire windows.",
        "racing_route": ("Stock online race auto-driver with ten active racers and one late spectator"
                         if args.race_observer else "In-engine race auto-driver, racer_count=11."),
        "race_combat_variant": args.race_combat, "minimum_gameplay_s": minimum_seconds,
        "same_process_prewarm_map": args.warmup_map, "race_vehicle_kind": args.race_vehicle,
        "continuous_gameplay_seconds": args.live_seconds,
        "live_racing_laps": (9 if args.race_observer else 99) if args.live_seconds and any(m in RACING for m in args.maps) else None,
        "private_server": args.private_server,
        "race_observer": str(args.race_observer) if args.race_observer else None,
        "live_combat_controls": ("network walk" if args.private_server else "offline forward sprint")
                                if args.live_seconds and any(m in COMBAT for m in args.maps) else None,
        "mode": ("loading-memory diagnostic" if args.loading_memory_ms else
                 "GPU timestamp diagnostic" if args.gpu else
                 "nitro aura ablation" if args.nitro_overlay_hidden else "presented-frame acceptance protocol"),
        "loading_memory_period_ms": args.loading_memory_ms,
        "nitro_aura_ablation": args.nitro_overlay_hidden,
        "presented_fps": "Number of consecutive presentation intervals / sum of those intervals.",
        "low_fps": "Inverse mean of the slowest ceil(N*p) display presentation intervals.",
        "percentiles": "Nearest rank of consecutive display presentation intervals.",
        "missed_vsync": "Sum of max(0, round(interval / measured display period) - 1).",
        "raw_frame_timing": "Game-surface present fence timestamps, or linked display FrameTimeline.",
        "queue_to_acquire": "Time from buffer enqueue to its acquire fence. Includes waits and is not time executing on the GPU.",
        "clipping": "Gameplay windows begin at recorded engine phase heartbeats and end at the last phase heartbeat or results marker. No interval spans a transition.",
        "cap_limitations": "Combat normally fills up to 15 bots, benchmark requests 16 bots for its crowded phase. Racing uses 11 cars.",
        "memory": "Sampled PSS/RSS come from dumpsys meminfo. Kernel VmHWM includes shared/file-backed RSS, and is not peak PSS. Graphics PSS is Android’s accounting row; GPU-private allocated bytes are unavailable.",
        "start_temp_limit_c": args.max_start_battery, "ambient_c": args.ambient_c,
        "nonempty_debug_props": [line for line in phone.shell("getprop").splitlines()
                                 if line.startswith("[debug.df.") and not line.endswith(": []")],
        "builds": app_data,
    })

    summary = []
    for map_id in args.maps:
        for repetition in range(1, args.repeats + 1):
            order = args.builds if repetition % 2 else args.builds[::-1]
            for label in order:
                package = PACKAGES[label]
                wait_for_cooldown(phone, args.max_start_battery, args.cooldown_timeout)
                folder = args.out / map_id / f"{repetition:02d}" / label
                rounds = []
                durations = 0
                started = time.monotonic()
                while len(rounds) < args.round_limit:
                    print(f"{map_id} {label} repeat {repetition} round {len(rounds) + 1}", flush=True)
                    data = measure_round(args, TraceProcessor, phone, label, package, map_id,
                                         folder / f"round-{len(rounds) + 1:03d}", period_ns)
                    rounds.append(data)
                    durations += sum(scores["duration_s"] or 0 for scores, _ in data.values())
                    if durations >= minimum_seconds or args.live_seconds:
                        break
                    if not any(frames for _, frames in data.values()):
                        break
                grouped = group_results(rounds, label, repetition, period_ns)
                for row in grouped:
                    row["load_class"] = "map switch in warm process" if args.warmup_map else "fresh process"
                    row["gameplay_s_other_phases_included"] = durations
                    row["run_wall_s"] = time.monotonic() - started
                    row["protocol_status"] = "complete" if durations >= minimum_seconds else "partial"
                    row["metric_status"] = ("recorded" if row["rounds_with_present_data"] == len(rounds)
                                            else "missing presented-frame samples")
                    row["verdict"] = ("memory diagnostic; frame pacing invalid for acceptance"
                                      if args.loading_memory_ms else
                                      "nitro aura ablation diagnostic" if args.nitro_overlay_hidden else
                                      "review matched runs")
                summary.extend(grouped)
                write_csv(args.out / "summary.csv", summary, missing="N/A")
                write_json(args.out / "summary.json", summary)
                if minimum_seconds and durations < minimum_seconds:
                    print(f"  {map_id} {label}: collected {durations:.1f}s of presented gameplay "
                          f"against {minimum_seconds:g}s requested", file=sys.stderr)
    if not summary or any(row["metric_status"] != "recorded" or row["protocol_status"] != "complete"
                          for row in summary):
        raise RuntimeError("Incomplete timing coverage. See summary and retained captures.")


def capture(args):
    phone = Phone(args.serial)
    if phone.shell("getprop", "ro.product.model") != "SM-A217F":
        raise RuntimeError("Expected physical Galaxy A21s for capture")
    args.out.mkdir(parents=True)
    for label in args.builds:
        apk = args.apks / f"{label}.apk"
        data = json.loads(apk.with_suffix(".json").read_text())
        package = PACKAGES[label]
        if (not data.get("supports_screenshots") or package != data["package"]
                or file_digest(apk) != data["wrapper_sha256"]):
            raise RuntimeError(f"Expected verified screenshot APK wrapper: {apk}")
        phone.ensure_installed(package, apk, data["wrapper_sha256"])
        for map_id in args.maps:
            folder = args.out / map_id
            folder.mkdir(exist_ok=True)
            capture_id = uuid.uuid4().hex[:12]
            prefix = "bazooka" if args.race_combat else "visual"
            token = f"{prefix}-{capture_id}:{map_id}"
            remote = f"/sdcard/Android/data/{package}/files/visual-{capture_id}.png"
            props = {"debug.df.bench": token, "debug.df.visualmap": "", "debug.df.visuallan": "",
                     "debug.df.visualmem": "", "debug.df.gputime": "0",
                     "debug.df.visualshot": f"{args.frame}:{capture_id}"}
            destination = folder / f"{label}.png"
            raw = ""
            print(f"{map_id} {label} in-game frame {args.frame}", flush=True)
            with phone.props(**props):
                launched = False
                pid = None
                try:
                    log_since = phone.shell("date", LOGCAT_TIME_FORMAT)
                    launch = phone.shell("am", "start", "-W", "-n", f"{package}/android.app.NativeActivity")
                    launched = "Status: ok" in launch
                    pid = phone.pid(package)
                    cutoff = time.monotonic() + 60
                    while time.monotonic() < cutoff:
                        if not phone.pid(package):
                            break
                        time.sleep(0.5)
                    command(*phone.adb, "pull", remote, destination, timeout=30)
                finally:
                    if launched and phone.pid(package):
                        phone.shell("am", "force-stop", package)
                    if pid:
                        raw = output(*phone.adb, "logcat", "-d", "-v", "epoch", "-T", log_since,
                                     f"--pid={pid}", "-s", "raylib", "IronflareBench")
                        (folder / f"{label}-logcat.txt").write_text(raw + "\n")
                phone.shell("rm", "-f", remote)
            with destination.open("rb") as stream:
                header = stream.read(24)
            if not header.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError(f"Game did not export a valid PNG: {destination}")
            size = struct.unpack_from(">II", header, 16)
            if size != (1600, 720):
                raise RuntimeError(f"Expected complete 1600×720 gameplay frame, received {size}")
            scales = [float(match[6]) for match in LIVE_FRAME_LOG.finditer(raw)]
            write_json(folder / f"{label}.json",
                       {"map": map_id, "frame": args.frame, "seed": 4242, "screen": size,
                        "apk_sha256": data["original_sha256"], "render_scale": 0.85,
                        "last_logged_render_scale": scales[-1] if scales else None,
                        "race_combat": args.race_combat})


def stage_values(options, name, default):
    if name not in options:
        return default
    start = options.index(name) + 1
    end = next((i for i in range(start, len(options)) if options[i].startswith("--")), len(options))
    return options[start:end]


def complete_output(destination, mode, options=()):
    maps = stage_values(options, "--maps", ())
    builds = stage_values(options, "--builds", ("baseline", "final"))
    if mode == "capture":
        images = [(image.parent.name, image.stem) for image in destination.glob("*/*.png")
                  if image.with_suffix(".json").is_file()]
        return set(images) == {(m, b) for m in maps for b in builds}
    summary = destination / "summary.json"
    if not summary.is_file():
        return False
    records = json.loads(summary.read_text())
    if not records or not all(record["protocol_status"] == "complete" and
                              record["metric_status"] == "recorded" for record in records):
        return False
    if not options:
        return True
    repeats = int(stage_values(options, "--repeats", ("1",))[0])
    groups = {}
    for record in records:
        key = (record["map"], record["build_variant"], record["repetition"])
        groups.setdefault(key, set()).add(record["phase"])
    if groups.keys() != {(m, b, r) for m in maps for b in builds for r in range(1, repeats + 1)}:
        return False
    for key, phases in groups.items():
        if "--live-seconds" in options:
            expected = {"live_race" if key[0] in RACING else "live_combat"}
        elif "--race-combat" in options:
            expected = {"race_combat"}
        else:
            expected = set(PHASES)
        if phases != expected:
            return False
    return True


def outputs_match_builds(destination, mode, signatures):
    if mode == "capture":
        rows = [(item.stem, json.loads(item.read_text())["apk_sha256"])
                for item in destination.glob("*/*.json")]
    else:
        rows = [(row["build_variant"], row["apk_sha256"])
                for row in json.loads((destination / "summary.json").read_text())]
    return bool(rows) and all(signatures.get(label) == digest for label, digest in rows)


def measurement_plan(args, prior):
    paired = ["--builds", "baseline", "final"]
    inverted = ["--builds", "final", "baseline"]
    solo_final = ["--builds", "final"]
    live_args = ["--live-seconds", "1205", "--memory-period", "30"]
    private = ["--private-server", args.private_server]
    if args.server_log:
        private.extend(["--server-log", str(args.server_log)])
    fixed = []
    for index, map_id in enumerate(COMBAT + RACING):
        repeats = 3 if map_id in ("islands", "forest_race") else 1
        fixed.append((f"fixed-{map_id}", "run", ["--maps", map_id, "--minimum-seconds", "120",
                                                "--repeats", str(repeats), "--memory-period", "0",
                                                *(paired if index % 2 == 0 else inverted)]))
    jobs = [fixed[0]]
    if not prior:
        jobs.append(("combat-original", "run", ["--maps", "islands", *live_args,
                                                 *private, "--builds", "baseline"]))
    jobs.extend((
        ("combat-selected", "run", ["--maps", "islands", *live_args, *private, *solo_final]),
        ("race-combat", "run", ["--maps", "forest_race", "--race-combat", "--round-timeout", "300",
                                "--minimum-seconds", "0", "--memory-period", "0", *paired]),
        ("race-combat-captures", "capture", ["--maps", "forest_race", "--race-combat", "--frame", "540"]),
        ("review-captures", "capture", ["--maps", "islands", "forest_race", "--frame", "360"]),
        ("selected-loading-memory", "run", ["--maps", "forest_race", "--warmup-map", "islands",
                                            "--loading-memory-ms", "125", "--minimum-seconds", "0",
                                            "--memory-period", "0", *solo_final]),
        *fixed[1:4],
        ("race-soak", "run", ["--maps", "forest_race", *live_args, *inverted]),
        *fixed[4:],
        ("forest-bikes", "run", ["--maps", "forest_race", "--race-vehicle", "18",
                                  "--minimum-seconds", "120", "--repeats", "3",
                                  "--memory-period", "0", *inverted]),
    ))
    if args.race_observer:
        jobs.append(("original-loading-memory", "run", ["--maps", "forest_race", "--warmup-map", "islands",
                     "--loading-memory-ms", "125", "--minimum-seconds", "0", "--memory-period", "0",
                     "--builds", "baseline"]))
        # Keep stock 11-slot heats and higher-population combat in the fixed matrix.
        # Live runs supplement them at ten active players with default mobile graphics.
        for index, map_id in enumerate(COMBAT + RACING):
            order = paired if index % 2 == 0 else inverted
            count = "3" if map_id in ("islands", "forest_race") else "1"
            observer = (["--race-observer", str(args.race_observer)]
                        if map_id in RACING else [])
            jobs.append((f"live-ten-{map_id}", "run", ["--maps", map_id, "--live-seconds", "125",
                         "--memory-period", "0", "--repeats", count, *private, *observer, *order]))
        for map_id in ("islands", "forest_race"):
            jobs.append((f"gpu-{map_id}", "run", ["--maps", map_id, "--gpu", "--minimum-seconds", "0",
                         "--memory-period", "0", *paired]))
    if not args.original_only:
        race_soak = next(i for i, item in enumerate(jobs) if item[0] == "race-soak")
        stage = jobs.pop(race_soak)
        combat_soak = next(i for i, item in enumerate(jobs) if item[0] == "combat-selected")
        jobs.insert(combat_soak + 1, stage)
    return jobs


def with_builds(options, builds):
    clean = list(options)
    if "--builds" in options:
        index = clean.index("--builds")
        count = len(stage_values(options, "--builds", ()))
        del clean[index:index + count + 1]
    return [*clean, "--builds", *builds]


def certified_original_stages(reference, signature, jobs):
    manifest = json.loads((reference / "plan.json").read_text())
    if not manifest.get("original_only") or manifest["builds"]["baseline"]["original_sha256"] != signature:
        raise RuntimeError(f"Original matrix checkpoint has a different release identity: {reference}")
    checkpoint = json.loads((reference / "checkpoints.json").read_text())
    previous = {job["stage"]: job for job in manifest["jobs"]}
    reuse = {}
    for stage, mode, options in jobs:
        if stage not in previous or stage not in checkpoint or "baseline" not in stage_values(
            options, "--builds", ("baseline", "final")
        ):
            continue
        baseline_only = previous[stage]
        if baseline_only["mode"] != mode or with_builds(options, ("baseline",)) != baseline_only["args"]:
            continue
        attempt = checkpoint[stage][-1]
        folder = Path(attempt["directory"])
        if (attempt["status"] == "complete" and complete_output(folder, mode, baseline_only["args"])
                and outputs_match_builds(folder, mode, {"baseline": signature})):
            reuse[stage] = str(folder)
    return reuse


def suite_summary(destination, prior, reused, progress):
    completed = [(stage, Path(folder)) for stage, folder in reused.items()]
    if prior:
        completed.append(("combat-original", prior))
    for stage, attempts in progress.items():
        if attempts[-1]["status"] == "complete":
            completed.append((stage, Path(attempts[-1]["directory"])))
    records = []
    for stage, folder in completed:
        summary = folder / "summary.json"
        if summary.is_file():
            records.extend({"stage": stage, "source_directory": str(folder), **row}
                           for row in json.loads(summary.read_text()))
    fields = dict.fromkeys(key for record in records for key in record)
    write_json(destination / "summary.json", records)
    write_csv(destination / "summary.csv",
              [{key: record.get(key) for key in fields} for record in records], missing="N/A")


def suite(args):
    destination = args.out.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock_path = destination.with_name("." + destination.name + ".lock")
    with lock_path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"Another measurement suite owns {destination}") from error
        run_suite(args)


def run_suite(args):
    """Resume between complete scenarios, retaining source data for every attempt."""
    destination = args.out.resolve()
    apks = args.apks.resolve()
    captures = {}
    for label in ("baseline",) if args.original_only else PACKAGES:
        apk = apks / f"{label}.apk"
        build = json.loads(apk.with_suffix(".json").read_text())
        if build["package"] != PACKAGES[label] or file_digest(apk) != build["wrapper_sha256"]:
            raise RuntimeError(f"Expected verified isolated wrapper for {label}")
        captures[label] = {key: build[key] for key in (
            "original_sha256", "original_bytes", "wrapper_sha256", "package")}
    prior = args.existing_original_combat
    if prior is not None:
        prior = prior.resolve()
        if not complete_output(prior, "run"):
            raise RuntimeError(f"Prior original combat soak is incomplete: {prior}")
        evidence = json.loads((prior / "summary.json").read_text())
        if not any(row.get("apk_sha256") == captures["baseline"]["original_sha256"] and
                   (row.get("duration_s") or 0) >= 1200 and row["map"] == "islands" and
                   row["phase"] == "live_combat" and row["participants"] == 10
                   for row in evidence):
            raise RuntimeError(f"Prior soak does not match the original APK and exact-ten scenario: {prior}")

    jobs = measurement_plan(args, prior)
    checkpoint = destination / "checkpoints.json"
    manifest = destination / "plan.json"
    stage_reference = args.existing_original_suite.resolve() if args.existing_original_suite else None
    reused = {}
    if args.original_only:
        jobs = [(stage, mode, with_builds(options, ("baseline",)))
                for stage, mode, options in jobs if stage not in ("combat-selected", "selected-loading-memory")]
    elif stage_reference:
        if args.resume and manifest.is_file():
            resumed = json.loads(manifest.read_text())
            reused = resumed["reused_original_stages"]
        else:
            reused = certified_original_stages(stage_reference, captures["baseline"]["original_sha256"], jobs)
        jobs = [(stage, mode, with_builds(options, ("final",)) if stage in reused else options)
                for stage, mode, options in jobs]
    plan = {"serial": args.serial, "private_server": args.private_server, "builds": captures,
            "original_only": args.original_only, "verified_original_combat": str(prior) if prior else None,
            "original_suite_reference": str(stage_reference) if stage_reference else None,
            "reused_original_stages": reused,
            "jobs": [{"stage": stage, "mode": mode, "args": options}
                     for stage, mode, options in jobs]}
    if destination.exists():
        if not args.resume or not manifest.is_file() or json.loads(manifest.read_text()) != plan:
            raise RuntimeError("Resume requires the existing plan with identical release APKs and settings")
    else:
        destination.mkdir(parents=True)
        write_json(manifest, plan)
    progress = json.loads(checkpoint.read_text()) if checkpoint.is_file() else {}
    pause = destination / ".pause-after-stage"
    if args.resume:
        pause.unlink(missing_ok=True)
    signatures = {label: build["original_sha256"] for label, build in captures.items()}
    priorities = args.prioritize_stage
    unknown = set(priorities) - {stage for stage, _, _ in jobs}
    if unknown:
        raise ValueError("Stages outside this measurement plan: " + ", ".join(sorted(unknown)))
    if priorities:
        jobs = sorted(jobs, key=lambda item: priorities.index(item[0])
                      if item[0] in priorities else len(priorities))
    debugger = Path(__file__).resolve()
    phone_lock = debugger.with_name("phonelock.sh")
    for stage, mode, options in jobs:
        if pause.exists():
            print(f"Paused at complete scenario boundary before {stage}", flush=True)
            return
        attempts = progress.setdefault(stage, [])
        latest = Path(attempts[-1]["directory"]) if attempts else None
        if (latest and complete_output(latest, mode, options)
                and outputs_match_builds(latest, mode, signatures)):
            attempts[-1]["status"] = "complete"
            write_json(checkpoint, progress)
            suite_summary(destination, prior, reused, progress)
            print(f"{stage} already complete", flush=True)
            continue
        directory = destination / stage / f"attempt-{len(attempts) + 1:02d}"
        if directory.exists():
            raise RuntimeError(f"Unexpected existing scenario directory {directory}")
        record = {"directory": str(directory), "collector_sha256": file_digest(debugger),
                  "started_epoch": time.time(), "status": "running"}
        attempts.append(record)
        write_json(checkpoint, progress)
        print(f"{stage} attempt {len(attempts)}", flush=True)
        try:
            child = subprocess.Popen([str(phone_lock), sys.executable, str(debugger), mode,
                                     "--apks", str(apks), "--out", str(directory),
                                     "--serial", args.serial, *options], start_new_session=True)
            try:
                record["return_code"] = child.wait()
            except KeyboardInterrupt:
                record["status"] = "interrupted"
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGTERM)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    record["return_code"] = child.wait(timeout=25)
                raise
            complete = (child.returncode == 0 and complete_output(directory, mode, options)
                        and outputs_match_builds(directory, mode, signatures))
            record["status"] = "complete" if complete else "incomplete"
        finally:
            record["ended_epoch"] = time.time()
            write_json(checkpoint, progress)
            suite_summary(destination, prior, reused, progress)
    pending = [stage for stage, entries in progress.items()
               if entries[-1]["status"] != "complete"]
    if pending:
        raise RuntimeError("Incomplete stages remain in checkpoints.json. Resume preserves every attempt.")


def validate_private_server(value):
    host, port = value.split(":")
    address = ipaddress.IPv4Address(host)
    if not 1024 <= int(port) <= 65535 or not any(
        address in ipaddress.IPv4Network(network)
        for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("bad address")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser("wrap", help="Produce and verify isolated APKs locally")
    package.add_argument("--baseline", type=Path)
    package.add_argument("--final", type=Path)
    package.add_argument("--out", type=Path, required=True)
    package.add_argument("--sdk", type=Path, default=SDK)
    package.set_defaults(action=wrap)
    shots = commands.add_parser("capture", help="Export separate, full-size game screenshot runs")
    shots.add_argument("--apks", type=Path, required=True)
    shots.add_argument("--out", type=Path, required=True, help="New directory for screenshots")
    shots.add_argument("--serial", default=DEVICE)
    shots.add_argument("--maps", nargs="+", choices=COMBAT + RACING, default=("islands", "forest_race"))
    shots.add_argument("--builds", nargs="+", choices=PACKAGES, default=list(PACKAGES))
    shots.add_argument("--frame", type=int, default=360)
    shots.add_argument("--race-combat", action="store_true")
    shots.set_defaults(action=capture)
    all_tests = commands.add_parser("suite", help="Run or resume the matched physical acceptance matrix")
    all_tests.add_argument("--apks", type=Path, required=True)
    all_tests.add_argument("--out", type=Path, required=True)
    all_tests.add_argument("--serial", default=DEVICE)
    all_tests.add_argument("--private-server", required=True)
    all_tests.add_argument("--existing-original-combat", type=Path,
                           help="Reuse a verified exact-ten original soak of 20 minutes or longer")
    all_tests.add_argument("--race-observer", type=Path, help="Include ten-active-player live runs on every map and separate GPU diagnostics")
    all_tests.add_argument("--server-log", type=Path, help="Isolated server log for verifying active race populations")
    all_tests.add_argument("--original-only", action="store_true",
                           help="Begin the baseline matrix while final release selection is pending")
    all_tests.add_argument("--existing-original-suite", type=Path,
                           help="Reuse completed, equivalent original scenarios from a baseline-only suite")
    all_tests.add_argument("--prioritize-stage", action="append", default=[],
                           help="Perform this existing stage before other outstanding stages")
    all_tests.add_argument("--resume", action="store_true")
    all_tests.set_defaults(action=suite)
    collect = commands.add_parser("run", help="Install verified isolated wrappers and measure gameplay")
    collect.add_argument("--apks", type=Path, required=True)
    collect.add_argument("--out", type=Path, required=True, help="New directory for results")
    collect.add_argument("--serial", default=DEVICE)
    collect.add_argument("--allow-other-device", action="store_true")
    collect.add_argument("--maps", nargs="+", choices=COMBAT + RACING, default=COMBAT + RACING)
    collect.add_argument("--builds", nargs="+", choices=PACKAGES, default=list(PACKAGES))
    collect.add_argument("--minimum-seconds", type=float, default=120,
                         help="Minimum summed presented-gameplay seconds per build/map/repetition; 0 for one round")
    collect.add_argument("--round-limit", type=int, default=200)
    collect.add_argument("--round-timeout", type=float, default=150)
    collect.add_argument("--repeats", type=int, default=1)
    collect.add_argument("--max-start-battery", type=float, help="Wait before each build/map for battery to cool to this °C")
    collect.add_argument("--cooldown-timeout", type=float, default=600)
    collect.add_argument("--ambient-c", type=float)
    collect.add_argument("--memory-period", type=float, default=10,
                         help="Seconds between optional dumpsys meminfo probes; 0 uses endpoints only")
    collect.add_argument("--gpu", action="store_true", help="Separate GPU timer-query diagnostic")
    collect.add_argument("--nitro-overlay-hidden", action="store_true",
                         help="Diagnostic race only, hide vehicle aura mesh through existing nitroskip bit")
    collect.add_argument("--loading-memory-ms", type=int, default=0,
                         help="Dedicated self-smaps/status sampling interval in ms (75–2000)")
    collect.add_argument("--race-vehicle", type=int,
                         help="Use an existing race vehicle kind (18 selects the GSX-R750 bike class)")
    collect.add_argument("--warmup-map", choices=COMBAT + RACING,
                         help="Preload and run this earlier-registered map in the same process")
    collect.add_argument("--live-seconds", type=float, default=0,
                         help="Continuous normal-settings combat or racing using existing movement hooks")
    collect.add_argument("--private-server", help="IPv4:port of an isolated LAN battle-server started with --fill 10")
    collect.add_argument("--race-observer", type=Path, help="Desktop game executable for a late, parked spectator in a private nine-lap race")
    collect.add_argument("--server-log", type=Path, help="Log of the isolated private server for ten-active-racer verification")
    collect.add_argument("--race-combat", action="store_true",
                         help="Use the existing one-lap realtime vehicle-combat benchmark on racing maps")
    collect.set_defaults(action=run)
    options = parser.parse_args()
    if options.command == "wrap" and options.baseline is None and options.final is None:
        parser.error("wrap requires at least one release APK")
    if options.command == "capture":
        if not 120 <= options.frame <= 1200:
            parser.error("screenshot frame must be between 120 and 1200")
        if options.race_combat and any(map_id not in RACING for map_id in options.maps):
            parser.error("race combat screenshots require a race map")
    if options.command == "suite" and (options.race_observer or options.server_log):
        if not (options.race_observer and options.race_observer.is_file() and options.server_log and options.server_log.is_file()):
            parser.error("extended matrix requires a desktop race observer and the private server log")
    if options.command == "suite" and options.original_only and options.existing_original_suite:
        parser.error("baseline-only collection cannot borrow another baseline suite")
    if options.command in ("run", "suite") and options.private_server:
        try:
            validate_private_server(options.private_server)
        except ValueError:
            parser.error("private server must use an RFC 1918 IPv4 address and port 1024–65535")
    if options.command == "run":
        if options.round_limit < 1 or options.repeats < 1 or options.round_timeout <= 0:
            parser.error("round limit, timeout, and repeats must be positive")
        if options.minimum_seconds < 0 or options.memory_period < 0:
            parser.error("minimum seconds and memory period must be nonnegative")
        if options.nitro_overlay_hidden and (options.live_seconds or options.loading_memory_ms
                                            or options.gpu or any(map_id not in RACING for map_id in options.maps)):
            parser.error("nitro overlay ablation requires a separate built-in racing diagnostic")
        if options.loading_memory_ms and (not 75 <= options.loading_memory_ms <= 2000
                                          or options.live_seconds or options.gpu or options.minimum_seconds):
            parser.error("loading memory samples require 75–2000 ms, a short built-in round, and no GPU timing")
        if options.race_vehicle is not None and (not 0 <= options.race_vehicle < 28 or options.live_seconds
                                                or any(map_id not in RACING for map_id in options.maps)):
            parser.error("race vehicle kind must be 0–27 and used in the built-in racing benchmark")
        if options.warmup_map:
            map_order = COMBAT + RACING
            if (options.race_combat or options.live_seconds
                    or any(map_order.index(map_id) <= map_order.index(options.warmup_map)
                           for map_id in options.maps)):
                parser.error("warm-up map must precede every measured map in the normal benchmark registry")
        if options.live_seconds and (options.live_seconds < 10 or options.race_combat):
            parser.error("live mode requires at least 10 seconds and no race-combat override")
        if options.race_observer:
            if not (options.race_observer and options.race_observer.is_file() and options.server_log and options.server_log.is_file()
                    and options.private_server and options.live_seconds and all(m in RACING for m in options.maps)):
                parser.error("race observer requires an executable, server log, private server and continuous live racing maps")
        elif options.server_log and not (options.private_server and options.server_log.is_file()):
            parser.error("combat population verification needs a private server and an existing server log")
        elif options.private_server and (not options.live_seconds or any(m not in COMBAT for m in options.maps)):
            parser.error("private server requires continuous live combat or a verified race observer")
        if len(set(options.builds)) != len(options.builds):
            parser.error("choose each build at most once")
    return options


def interrupt_run(_signal, _frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt_run)
    try:
        arguments = parse_args()
        arguments.action(arguments)
    except KeyboardInterrupt:
        sys.exit(130)
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
