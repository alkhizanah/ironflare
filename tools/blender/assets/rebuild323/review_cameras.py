"""Shared camera headings and elevations in degrees for isolated props."""
ANGLES = {"front": (-27, 11), "rear": (150, 10), "entry": (0, 3),
          "back": (180, 3), "left": (-90, 5), "right": (90, 5), "roof": (38, 26)}
# Match the two oblique photographs, profile and plan on the sled sheet.
CUSTOM = {"002": {"front": (-62, 19), "rear": (118, 17), "left": (-90, 2),
                  "roof": (-90, 89.99)}, "005": {"entry": (0, 17)},
          "010": {"entry": (0, 14)},
          # The firepit and fort sheets look into the openings. Keep the
          # original game model and all methods at exactly the same pitch.
          "016": {"entry": (0, 18), "back": (180, 18), "left": (-90, 18), "right": (90, 18)},
          "018": {"entry": (0, 8), "back": (180, 8), "left": (-90, 8), "right": (90, 8)},
          "026": {"entry": (0, 17), "back": (180, 10), "left": (-90, 9), "right": (90, 9)},
          "032": {"front": (-51, 20), "rear": (129, 20), "entry": (0, 15), "back": (180, 15)},
          "037": {"entry": (0, 7)},
          "038": {"entry": (0, 19), "back": (180, 19), "left": (-90, 3), "right": (90, 3)},
          "041": {"entry": (0, 13)},
          "044": {"entry": (0, 10), "back": (180, 10), "left": (-90, 10), "right": (90, 10)},
          "049": {"entry": (0, 12), "back": (180, 12)},
          "051": {"entry": (0, 10), "back": (180, 10), "left": (-90, 10), "right": (90, 10)},
          "054": {"entry": (0, 10), "back": (180, 10), "left": (-90, 10), "right": (90, 10)},
          "057": {"entry": (0, 14), "back": (180, 14)},
          "058": {"entry": (0, 14), "back": (180, 14)},
          "060": {"entry": (0, 24), "back": (180, 24), "left": (-90, 8), "right": (90, 8)},
          "068": {"left": (-90, .6), "right": (90, .6)},
          "069": {"entry": (0, 10), "back": (180, 10), "left": (-90, 10), "right": (90, 10)},
          "070": {"entry": (0, 10), "back": (180, 10), "left": (-90, 10), "right": (90, 10)},
          "075": {"entry": (0, 13), "back": (180, 13), "left": (-90, 3), "right": (90, 3)},
          "062": {"entry": (0, 9), "back": (180, 9), "left": (-90, 9), "right": (90, 9)},
          "040": {"front": (-33, 22), "rear": (147, 22), "entry": (0, 6), "back": (180, 6),
                  "left": (-90, 4), "right": (90, 4)},
          "106": {"front": (-30, 21), "rear": (150, 20),
                                                 "roof": (0, 89.99)}}
