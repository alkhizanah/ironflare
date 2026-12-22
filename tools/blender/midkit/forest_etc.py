"""Write the Android copy of an atlas in the format the game loads.

Usage: python forest_etc.py forest_camp.jpg forest_camp.etc
"""
import sys
from pathlib import Path

from PIL import Image

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[2] / 'tracks/scan')]
import assetdeps

assetdeps.ensure()
from pack import write_etc

write_etc(sys.argv[2], Image.open(sys.argv[1]))
