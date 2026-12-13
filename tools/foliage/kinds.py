PACKS = {
    "pine": {"path": "~/Downloads/foliage/e1e9c07b8e2e445c943fec660beefba2/scene.gltf", "title": "Pine trees pack (lowpoly, game ready, LODs)", "author": "lolipop_1707",
             "source": "https://sketchfab.com/3d-models/pine-trees-pack-lowpoly-game-ready-lods-e1e9c07b8e2e445c943fec660beefba2", "license": "CC Attribution"},
    "fir": {"path": "~/Downloads/foliage/f58e8b6d733e4b0586e5b7db847b89e7/scene.gltf", "title": "Realistic fir trees pack (LODS, gameready)", "author": "lolipop_1707",
            "source": "https://sketchfab.com/3d-models/realistic-fir-trees-pack-lods-gameready-f58e8b6d733e4b0586e5b7db847b89e7", "license": "CC Attribution"},
    "rally": {
        "path": "~/Downloads/foliage/65da19fc1a4449a988f8dbaf2513ae59/scene.gltf",
        "title": "Gravel Rally tree pack (27 trees, 3 seasons)",
        "author": "deni_spa",
        "source": "https://sketchfab.com/3d-models/gravel-rally-tree-pack-27-trees-3-seasons-65da19fc1a4449a988f8dbaf2513ae59",
        "license": "CC Attribution",
    },
    "bushes": {"path": "~/Downloads/foliage/f2d9ffd3e6a94cf0b9464ccd66a4c2f8/scene.gltf", "title": "Bush models pack (gameready, LODs)", "author": "lolipop_1707",
               "source": "https://sketchfab.com/3d-models/bush-models-pack-gameready-lods-f2d9ffd3e6a94cf0b9464ccd66a4c2f8", "license": "CC Attribution"},
}

GREEN = {"mul": [1.9, 1.75, 1.7]}
BARK = {"mul": [1.25, 1.25, 1.25]}
FOREST_LEAF = {"mul": [1.39, 1.17, 1.31]}
FOREST_BARK = {"mul": [0.84, 0.83, 0.82]}

KINDS = {
    "lab/tree": {"pack": "rally", "node": "Oak (summer)", "height": 8.6, "leaf": GREEN, "bark": BARK, "keep0": 0.8, "grow0": 1.05},
    "lab/tree2": {"pack": "rally", "node": "Hornbeam (summer)", "height": 5.9, "leaf": GREEN, "bark": BARK, "keep0": 0.75, "grow0": 1.05},
    "lab/pit": {"pack": "rally", "node": "Beech (summer)", "height": 8.0, "leaf": GREEN, "bark": {"mul": [0.85, 0.85, 0.85]}, "keep0": 0.6, "grow0": 1.08},
    "lab/shrub": {"pack": "rally", "node": "Hedge cypress (summer)", "height": 3.1, "leaf": GREEN, "bark": BARK, "keep0": 0.35, "grow0": 1.2},
    "japan/tree": {"pack": "rally", "node": "Walnut (summer)", "height": 7.3, "leaf": GREEN, "bark": BARK, "keep0": 0.6, "grow0": 1.08},
    "japan/maple": {"pack": "rally", "node": "Plane (summer)", "height": 6.3,
                    "leaf": {"hue": [0.72, 0.2, 0.1], "hue2": [0.9, 0.5, 0.14], "hue_contrast": 0.5}, "bark": BARK, "keep0": 0.8, "grow0": 1.05},
    "japan/cherry": {"pack": "rally", "node": "Fruit tree (spring)", "height": 6.0,
                     "leaf": {"hue": [0.98, 0.72, 0.80], "hue2": [1.0, 0.9, 0.93], "hue_contrast": 0.35}, "bark": {"mul": [1.0, 0.95, 0.95]}},
    "japan/bush": {"pack": "rally", "node": "Bush (summer)", "height": 0.75, "leaf": GREEN, "bark": BARK, "keep0": 0.6, "grow0": 1.2},
    "islands/olive": {"pack": "rally", "node": "Walnut (summer)", "height": 4.25, "stretch": [1.15, 1, 1.0],
                      "leaf": {"hue": [0.50, 0.56, 0.40], "hue2": [0.62, 0.66, 0.52], "hue_contrast": 0.5}, "bark": {"mul": [1.1, 1.05, 1.0]}, "keep0": 0.6, "grow0": 1.08},
    "islands/cypress": {"pack": "rally", "node": "Cypress (summer)", "height": 8.0, "leaf": {"mul": [1.5, 1.45, 1.35]}, "bark": BARK, "keep0": 0.5, "grow0": 1.1},
    "islands/pine": {"pack": "rally", "node": "Black pine (summer)", "height": 6.975, "leaf": {"mul": [1.55, 1.5, 1.35]}, "bark": BARK, "keep0": 0.25, "grow0": 1.25},
    "islands/bush": {"pack": "rally", "node": "Bush (summer)", "height": 1.36, "stretch": [1.3, 1, 1.1], "leaf": {"mul": [1.65, 1.6, 1.3]}, "bark": BARK, "keep0": 0.8, "grow0": 1.1},
    "islands/rbush": {"pack": "rally", "node": "Thicket (summer)", "height": 1.19, "stretch": [1.2, 1, 1.0], "leaf": {"mul": [1.55, 1.5, 1.25]}, "bark": BARK, "keep0": 0.55, "grow0": 1.15},
    "islands/shrub": {"pack": "rally", "node": "Thicket (summer)", "height": 1.35, "leaf": {"mul": [1.5, 1.5, 1.3]}, "bark": BARK, "keep0": 0.5, "grow0": 1.15},
    "forest/oak": {"pack": "rally", "node": "Oak (summer)", "height": 6.638, "leaf": FOREST_LEAF, "bark": FOREST_BARK, "leaf_saturation": 0.69, "crown_depth": 0.16, "impostor_px": 220, "keep0": 0.78, "grow0": 1.05},
    "forest/birch": {"pack": "rally", "node": "Birch (summer)", "height": 6.907, "leaf": FOREST_LEAF, "bark": {"mul": [1.05, 1.06, 1.07]}, "leaf_saturation": 0.68, "crown_depth": 0.14, "impostor_px": 220, "keep0": 0.53, "grow0": 1.1},
    "forest/maple": {"pack": "rally", "node": "Hornbeam (autumn)", "height": 5.867, "leaf": {"mul": [1.7, 1.5, 1.4]}, "bark": BARK, "impostor_px": 220},
    "forest/pine": {"pack": "pine", "node": "Pine_big_2_LOD1", "height": 9.05, "leaf": {"mul": [0.67, 0.67, 0.65]}, "bark": FOREST_BARK, "leaf_saturation": 0.7, "crown_depth": 0.19, "bole_flare": 1.3, "round": 0.40, "impostor_px": 220, "lod_nodes": ["Pine_big_2_LOD2"], "leaf_keep2": 0.44, "leaf_grow2": 1.08},
    "forest/pines": {"pack": "fir", "node": "Christmas tree_2_LOD1", "height": 9.05, "leaf": {"mul": [0.60, 0.61, 0.61]}, "bark": {"mul": [0.81, 0.81, 0.78]}, "leaf_saturation": 0.68, "crown_depth": 0.22, "bole_flare": 0.9, "round": 0.44, "impostor_px": 220, "lod_nodes": ["Christmas tree_2_LOD2"], "leaf_keep2": 0.44, "leaf_grow2": 1.08},
    "forest/young": {"pack": "rally", "node": "Sapling (summer)", "height": 3.05, "leaf": FOREST_LEAF, "bark": FOREST_BARK, "leaf_saturation": 0.58, "crown_depth": 0.22, "keep0": 0.58, "impostor_px": 220},
    "forest/dead": {"pack": "rally", "node": "Dead pine (summer)", "height": 5.431, "bark": BARK, "impostor_px": 220},
    "forest/bush": {"pack": "rally", "node": "Hazel (summer)", "height": 1.358, "leaf": FOREST_LEAF, "bark": FOREST_BARK, "leaf_saturation": 0.58, "crown_depth": 0.25, "keep0": 0.44, "grow0": 1.23, "impostor_px": 220},
    "alpine/spruce": {"pack": "fir", "node": "Christmas tree_5_LOD1", "height": 6.056, "leaf": {"mul": [0.6, 0.72, 0.6], "snow": 1.0}, "bark": {}, "round": 0.8, "lod_nodes": ["Christmas tree_5_LOD2"], "leaf_keep2": 0.45, "leaf_grow2": 1.1},
    "alpine/pine": {"pack": "fir", "node": "Christmas tree_4_LOD1", "height": 9.0, "leaf": {"mul": [0.6, 0.72, 0.6], "snow": 1.0}, "bark": {}, "round": 0.8, "lod_nodes": ["Christmas tree_4_LOD2"], "leaf_keep2": 0.45, "leaf_grow2": 1.1},
    "alpine/pines": {"pack": "fir", "node": "Christmas tree_LOD1", "height": 8.993, "leaf": {"mul": [0.58, 0.7, 0.6], "snow": 1.0}, "bark": {}, "round": 0.8, "lod_nodes": ["Christmas tree_LOD2"], "leaf_keep2": 0.45, "leaf_grow2": 1.1},
    "alpine/larch": {"pack": "pine", "node": "Pine_big_3_LOD1", "height": 7.0, "leaf": {"mul": [0.62, 0.68, 0.5]}, "bark": {}, "round": 0.8, "lod_nodes": ["Pine_big_3_LOD2"], "leaf_keep2": 0.45, "leaf_grow2": 1.1},
    "alpine/rowan": {"pack": "rally", "node": "Sapling (autumn)", "height": 5.037, "leaf": {"mul": [1.6, 1.4, 1.3], "snow": 0.5}, "bark": BARK, "frost": 0.0},
    "alpine/dwarf": {"pack": "rally", "node": "Bush (summer)", "height": 1.292, "stretch": [1.4, 1, 1.4], "leaf": {"mul": [1.5, 1.55, 1.45], "snow": 0.7}, "bark": BARK, "frost": 0.0, "keep0": 0.5, "grow0": 1.2},
    "scan/bush_a": {"pack": "bushes", "node": "Bush_big_002_LOD0", "height": 2.4, "leaf": {}, "bark": {}, "lod_nodes": ["Bush_big_002_LOD1", "Bush_big_002_LOD2"], "impostor_px": 160},
    "scan/bush_b": {"pack": "bushes", "node": "Bush_big_004_LOD0", "height": 2.0, "leaf": {}, "bark": {}, "lod_nodes": ["Bush_big_004_LOD1", "Bush_big_004_LOD2"], "impostor_px": 160},
    "scan/bush_c": {"pack": "bushes", "node": "Bush_medium_003_LOD0", "height": 1.4, "leaf": {}, "bark": {}, "lod_nodes": ["Bush_medium_003_LOD1", "Bush_medium_003_LOD2"], "impostor_px": 160},
    "scan/bush_d": {"pack": "bushes", "node": "Bush_small_002_LOD0", "height": 0.8, "leaf": {}, "bark": {}, "lod_nodes": ["Bush_small_002_LOD1", "Bush_small_002_LOD2"], "impostor_px": 160},
}
