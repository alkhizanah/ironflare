#!/usr/bin/env python3
"""Compile the Linux client with its optimiser spread over every CPU thread."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

NOISE = re.compile(r"is not a recognized feature for this target")
EMBED = re.compile(r'@embedFile\("([^"]+)"\)')
IGNORED = {"assets", "android"}
LIBC_ONLY = ("memcpy", "memmove", "memset", "memcmp", "bcmp", "strlen")


def sources(folders):
    for folder in folders:
        for here, names, files in os.walk(folder):
            names[:] = [n for n in names if not (Path(here) == folder and n in IGNORED)]

            for name in files:
                path = Path(here, name)
                yield path

                if path.suffix == ".zig":
                    for rel in EMBED.findall(path.read_text()):
                        target = path.parent / rel

                        if target.is_file():
                            yield target


def run(command):
    done = subprocess.run(command, stderr=subprocess.PIPE, text=True, errors="replace")
    said = "\n".join(line for line in done.stderr.splitlines() if not NOISE.search(line))

    if done.returncode:
        print(said, file=sys.stderr)
        sys.exit(done.returncode)


def zig_maths(zig, folder):
    env = subprocess.run([zig, "env"], check=True, capture_output=True, text=True).stdout
    root = Path(re.search(r'\.lib_dir = "([^"]+)"', env)[1]) / "compiler_rt.zig"
    made = folder / "maths.o"
    run([zig, "build-obj", "-Ofast", "-fstrip", "-ffunction-sections", "-lc", str(root), f"-femit-bin={made}"])
    run(["llvm-objcopy", *(f"--localize-symbol={name}" for name in LIBC_ONLY), str(made)])

    return str(made)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--depfile", type=Path, required=True)
    parser.add_argument("--sources", type=Path, action="append", required=True)
    parser.add_argument("--link", action="append", default=[])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:]
    threads = os.cpu_count() or 4
    started = time.monotonic()
    marks = []

    def mark(name):
        marks.append(f"{name} {time.monotonic() - started:.0f}s")

    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        folder = Path(tmp)
        whole = folder / "game.bc"
        compiled = subprocess.run([*command, "-fno-emit-bin", f"--verbose-llvm-bc={whole}"])

        if compiled.returncode:
            sys.exit(compiled.returncode)

        mark("compiled")
        run(["llvm-split", f"-j{threads}", str(whole), "-o", str(folder / "part")])
        whole.unlink()

        def prepare(part):
            ready = part.with_suffix(".o")
            run(["opt", "-passes=thinlto-pre-link<O2>", "-module-summary", str(part), "-o", str(ready)])

            return str(ready)

        with ThreadPoolExecutor(threads) as pool:
            ready = list(pool.map(prepare, sorted(folder.glob("part*"))))

        mark("prepared")
        maths = zig_maths(command[0], folder)
        mark("maths")
        run(["clang", "-fuse-ld=lld", "-flto=thin", "-Wl,--lto-O2", "-Wl,-mllvm,-import-instr-limit=40", f"-Wl,--thinlto-jobs={threads}",
             "-Wl,--gc-sections", "-s", *ready, maths, *args.link, "-lc", "-lm", "-o", str(args.output)])
        mark("linked")

    if os.environ.get("QUICKBUILD_TIMES"):
        print(", ".join(marks), file=sys.stderr)

    used = sorted({os.path.abspath(path) for path in sources(args.sources)})
    args.depfile.write_text(f"{args.output}: " + " \\\n ".join(path.replace(" ", "\\ ") for path in used) + "\n")


if __name__ == "__main__":
    for tool in ("llvm-split", "llvm-objcopy", "opt", "clang", "ld.lld"):
        if not shutil.which(tool):
            sys.exit(f"quickbuild needs {tool}. Build with -Dquick=false to use the standard compiler.")

    main()
