"""Run paint.py in system Python, then blender -b -P build.py -- 074 074-medium 074-high."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent / "genset_studio"))
from build import run

run(__file__, "074")
