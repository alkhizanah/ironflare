"""Blender Studio recipe for #052. Run via Blender background with -P build.py."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cabins_studio"))
from studio_build import build

build("052", __file__, (652, 978, 1304))
