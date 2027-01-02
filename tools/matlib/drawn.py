import numpy as np

from layers import N, U, V, blur, cells, shape, smooth, soft, unit


def spectrum(seed, power=1.1, low=2, high=220):
    w = np.random.default_rng(seed).standard_normal((N, N)); fy, fx = np.fft.fftfreq(N)[:, None] * N, np.fft.rfftfreq(N)[None] * N; f = np.hypot(fx, fy)

    return unit(np.fft.irfft2(np.fft.rfft2(w) * np.where(f > 0, np.maximum(f, .5) ** -power, 0) * (f > low) * np.exp(-(f / high) ** 4), s=(N, N)))


def relit(h, strength=1.0):
    return unit((np.roll(h, 1, 0) - np.roll(h, -1, 0)) + .6 * (np.roll(h, 1, 1) - np.roll(h, -1, 1))) * strength


def chipped(seed):
    h = spectrum(seed, 1.5); ridge = -np.abs(spectrum(seed + 1, 1.35, 3, 90)); pits = soft(1.5, 2.6, spectrum(seed + 2, .5, 30, 130))

    return unit(.55 * relit(h + .7 * ridge) + .45 * spectrum(seed + 3, .9, 4) - .9 * pits)


def polygons(count, seed):
    rng = np.random.default_rng(seed); jit = .12 + rng.random((count, count, 2)) * .76; tone = rng.random(count * count)
    bu, bv = (smooth(seed + 1, 14) - .5) * .09 + (smooth(seed + 2, 40) - .5) * .035, (smooth(seed + 3, 14) - .5) * .09 + (smooth(seed + 4, 40) - .5) * .035; x, y = U * count + bu, V * count + bv; fx, fy = np.floor(x).astype(int), np.floor(y).astype(int); pts = []

    for oy in range(-2, 3):
        for ox in range(-2, 3):
            gx, gy = (fx + ox) % count, (fy + oy) % count; px, py = fx + ox + jit[gy, gx, 0], fy + oy + jit[gy, gx, 1]; pts.append((np.hypot(px - x, py - y), px, py, gy * count + gx))

    d = np.stack([p[0] for p in pts]); i = d.argmin(0); take = lambda k: np.take_along_axis(np.stack([p[k] for p in pts]), i[None], 0)[0]; ax, ay, owner = take(1), take(2), take(3); edge = np.full((N, N), 9.)

    for _, px, py, own in pts:
        gap = np.hypot(px - ax, py - ay); edge = np.minimum(edge, np.where(gap > 1e-6, ((ax + px) / 2 - x) * (px - ax) / np.maximum(gap, 1e-6) + ((ay + py) / 2 - y) * (py - ay) / np.maximum(gap, 1e-6), 9.))

    return edge, owner, tone[owner]


def flagstone():
    edge, owner, tone = polygons(6, 311); face = chipped(401); move = np.random.default_rng(313).integers(0, N, (36, 2)); yy, xx = np.mgrid[0:N, 0:N]; stone = face[(yy + move[owner, 0]) % N, (xx + move[owner, 1]) % N]
    worn = soft(.0, .13, edge - .035); ragged = edge + spectrum(405, .8, 10, 120) * .006; joint = 1 - soft(.022, .05, ragged); sand = spectrum(407, .4, 20) * .5; lip = np.exp(-((edge - .07) / .025) ** 2) * relit(blur(np.minimum(edge, .12), 1.5)) * .5

    return shape((stone * .8 + (tone - .5) * 2.1 - (1 - worn) * .55 + lip) * (1 - joint) + joint * (sand - 1.9), .5, .07, 3.4)


def ashlar(rows, cols, seed, joint, spread, std):
    x, fy = cells(rows, cols, .5, chipped(seed) * .75, seed + 3, joint, spread)

    return shape(x - .45 * (1 - soft(.0, .1, fy)) + .35 * soft(.86, .95, fy), .5, std)


def shingle():
    return ashlar(8, 4, 451, .0045, .5, .062)


def cinder():
    return ashlar(6, 3, 461, .0048, .4, .05)


def streaks(seed, across, along):
    w = np.random.default_rng(seed).standard_normal((N, N)); fy, fx = np.fft.fftfreq(N)[:, None] * N, np.fft.rfftfreq(N)[None] * N

    return unit(np.fft.irfft2(np.fft.rfft2(w) * np.exp(-(fy / along) ** 2 - (fx / across) ** 2) * (np.abs(fx) > 5), s=(N, N)))


def corrugated():
    p = (U * 12) % 1; rib = np.floor(U * 12); wave = np.cos(p * 2 * np.pi); face = .62 * np.sin(p * 2 * np.pi + .5) + .55 * wave - .75 * np.exp(-((p - .5) / .10) ** 2) + .35 * np.exp(-(np.minimum(p, 1 - p) / .07) ** 2)
    lap = np.exp(-((U - 4.46 / 12) / .0028) ** 2); under = np.exp(-np.abs(U - 4.52 / 12) / .006) * (U > 4.46 / 12); y = V - .5; seam = np.exp(-(y / .0026) ** 2) * 1.3; shade = np.exp(-np.abs(y) / .016) * (y > 0)
    out = face * 1.0 + streaks(11, 190, 2.2) * .26 + streaks(13, 60, 4) * .20 + spectrum(15, .55, 24) * .13 + spectrum(17, 1.2, 9, 90) * .15 - 1.3 * lap - .5 * under + .55 * seam - .9 * shade
    yy, xx = np.mgrid[0:N, 0:N]; rng = np.random.default_rng(21)

    for r in range(0, 12, 2):
        cx = (r * N / 12); cy = N * .5 + 15; dx = (xx - cx + N / 2) % N - N / 2; dy = (yy - cy + N / 2) % N - N / 2; d = np.hypot(dx, dy); long = 40 + 50 * rng.random()
        out += -1.5 * np.exp(-((d - 4.2) / 1.1) ** 2) + 1.2 * np.exp(-(np.hypot(dx + .8, dy + .8) / 2) ** 2) - (.5 + .4 * rng.random()) * np.exp(-(dx / 2.2) ** 2) * np.exp(-dy / long) * (dy > 3)

    return shape(out, .5, .064, 3.2)
