SIZE = 1024
COATS = {"oxide": (114, 55, 44), "gold": (208, 148, 2), "slate": (66, 85, 103), "neutral": (129, 124, 114)}
CHART = {}
for i, k in enumerate(COATS):
    CHART[k] = (i % 2 * 512, 512 + i // 2 * 256, 512, 256)
    CHART[k + " lid"] = (i * 256, 256, 256, 256)
PINE = ["board" + str(i) for i in range(6)]
for i, k in enumerate(PINE):
    CHART[k] = (i % 3 * 256, i // 3 * 128, 256, 128)
for i, k in enumerate(("end", "runner", "plug", "washer")):
    CHART[k] = (768 + 128 * (i % 2), 128 * (i // 2), 128, 128)
