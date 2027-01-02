import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import budget
import closest


FLOOR = budget.FLOOR
DONE = Path.home() / ".cache/ironflare-far"


def one(path):
    try:
        return delay(path)
    except Exception as problem:
        return f"{path.parent.name}/{path.name[:-7]} left as it was: {problem!r}"


def delay(path):
    lods = path.with_name(path.name[:-4] + ".lods")
    words = lods.read_text().split() if lods.exists() else []
    steps = [q for k in range(1, 6) if (q := path.with_name(f"{path.name[:-4]}.lod{k}.glb")).exists()]
    places = [i for i, w in enumerate(words) if w[0].isdigit()][:len(steps)]

    mark = DONE / f"{path.parent.name}-{path.name[:-7]}"

    if mark.exists() and mark.read_text().split() == words:
        return None

    if not places or "impostor" in words:
        return None

    score = closest.judge(path, steps)
    before = [float(words[i]) for i in places]
    after = []

    for k, old in enumerate(before):
        value = old * min(3.0, 1 + 5 * max(0.0, score[k] - 0.1)) if k > 2 or "exact" not in words or len(steps) < 5 and budget.lean.tris(steps[k]) < FLOOR * 0.9 else old
        after.append(max(value, after[-1] * 1.15 if after else 0))

    for i, value in zip(places, after):
        words[i] = f"{value:.5f}"

    lods.write_text(" ".join(words) + "\n")
    DONE.mkdir(parents=True, exist_ok=True)
    mark.write_text(" ".join(words))

    return f"{path.parent.name}/{path.name[:-7]} " + " ".join(f"{a * 100:.1f}>{b * 100:.1f}({s * 100:.0f})" for a, b, s in zip(before, after, score))


def main():
    jobs = [p for name in sys.argv[1:] for p in sorted(budget.PROPS.glob(f"{name}.hd.glb" if "/" in name else f"{name}/*.hd.glb"))]

    with ProcessPoolExecutor(int(os.environ.get("JOBS", "4"))) as pool:
        for line in pool.map(one, jobs):
            if line:
                print(line, flush=True)


if __name__ == "__main__":
    main()
