"""Blender Studio recipe for #051. Run via Blender background with -P build.py."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cabins_studio"))
from studio_build import build

build("051", __file__, (120, 180, 240))
