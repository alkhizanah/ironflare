from pathlib import Path

import numpy as np

SIZE = 256
OUT = Path(__file__).resolve().parents[2] / "src/client/baked/water_slope.r8"


def main():
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64) / SIZE
    slope = np.zeros((SIZE, SIZE))
    waves = []

    for _ in range(4000):
        k = rng.uniform(2, 34)
        angle = rng.normal(0, 0.42)
        kx = int(round(k * np.cos(angle)))
        ky = int(round(k * np.sin(angle)))

        if kx <= 0:
            continue

        waves.append((kx, ky))

    seen = {}

    for kx, ky in waves:
        seen[(kx, ky)] = seen.get((kx, ky), 0) + 1

    for (kx, ky), count in seen.items():
        k = np.hypot(kx, ky)
        amp = np.sqrt(count) * k ** -1.9 * np.exp(-((k / 30) ** 2))
        phase = rng.uniform(0, 2 * np.pi)
        slope += amp * 2 * np.pi * kx * np.cos(2 * np.pi * (kx * x + ky * y) + phase)

    slope -= slope.mean()
    slope /= np.abs(slope).max()
    sharp = np.sign(slope) * np.abs(slope) ** 0.85
    out = np.clip(np.round(sharp * 127.5 + 127.5), 0, 255).astype(np.uint8)
    OUT.write_bytes(out.tobytes())
    print(OUT, out.mean(), out.std())


if __name__ == "__main__":
    main()
