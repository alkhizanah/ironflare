"""Run Blender in background with -P tools/blender/assets/rebuild323/cabins_studio/build.py."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio_build import build

build("050", __file__, (3830, 5757, 7676))
