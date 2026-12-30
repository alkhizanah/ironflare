"""Resolve the Python tools used by the lighting and Android asset builders."""
import hashlib
import importlib.util
import os
from importlib.machinery import PathFinder
from pathlib import Path
import subprocess
import sys
import sysconfig

REQUIREMENTS = Path(__file__).with_name("etcgen-requirements.txt").resolve()
MODULES = {"PIL": "Pillow", "numpy": "NumPy", "etcpak": "etcpak"}


def use_path(path):
    # The lighting pass also starts Python from bake.sh and rebake.sh.
    path = str(Path(path).resolve())
    sys.path.insert(0, path)
    previous = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = path + os.pathsep + previous if previous else path


def ensure(*, pinned=False):
    if os.environ.get("PYLIB"):
        use_path(os.environ["PYLIB"])
    missing = [name for module, name in MODULES.items() if importlib.util.find_spec(module) is None]
    if not missing and not pinned:
        return

    help_text = (f"Missing {', '.join(missing)} for {sys.executable}. "
                 "Install tools/etcgen-requirements.txt in a virtual environment "
                 "and build with -Dpython=/path/to/venv/bin/python.")
    if not sys.platform.startswith("linux"):
        sys.exit(help_text)

    import fcntl
    cache = Path(os.environ.get("ZIG_LOCAL_CACHE_DIR", REQUIREMENTS.parents[1] / ".zig-cache"))
    key = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()[:16]
    root = cache.resolve() / "asset-python"
    target = root / f"{sys.implementation.cache_tag}-{sysconfig.get_platform()}-{key}"
    root.mkdir(parents=True, exist_ok=True)
    # Only publish a successful install. Other builds can reuse it offline.
    with (root / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ready = target / ".ready"
        if not ready.is_file() or any(PathFinder.find_spec(m, [str(target)]) is None for m in MODULES):
            ready.unlink(missing_ok=True)
            print(f"Missing {', '.join(missing)}. Installing asset tools in {target}", flush=True)
            command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
                       "--only-binary=:all:", "--upgrade", "--target", str(target), "-r", str(REQUIREMENTS)]
            if subprocess.run(command).returncode:
                sys.exit(help_text)
            importlib.invalidate_caches()
            ready.touch()
    use_path(target)
