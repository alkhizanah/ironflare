import subprocess
import sys

import numpy as np

RATE = 44100
rng = np.random.default_rng(7)


def span(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def fall(t, rate, attack=0.0015):
    return np.minimum(1, t / attack) * np.exp(-t * rate)


def sweep(t, start, end, rate):
    pitch = end + (start - end) * np.exp(-t * rate)

    return np.cumsum(pitch) * 2 * np.pi / RATE


def saw(phase, partials=9):
    return sum(np.sin(phase * k) / k for k in range(1, partials + 1))


def band(x, low, high):
    spectrum = np.fft.rfft(x, len(x) * 2)
    f = np.fft.rfftfreq(len(x) * 2, 1 / RATE)
    gate = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)

    return np.fft.irfft(spectrum * gate)[: len(x)]


def noise(t, low, high):
    x = band(rng.standard_normal(len(t)), low, high)

    return x / np.abs(x).max()


def room(x, size, wet, low=300, high=5000):
    t = span(size)
    tail = band(rng.standard_normal(len(t)), low, high) * np.exp(-t * 6 / size)
    n = len(x) + len(tail)
    y = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(tail, n), n)[: len(x)]

    return x + y / max(1e-9, np.abs(y).max()) * np.abs(x).max() * wet


def thump(t, start, end, rate, decay):
    return np.sin(sweep(t, start, end, rate)) * fall(t, decay, 0.001)


def crack(t, decay, low=1500, high=12000):
    return noise(t, low, high) * fall(t, decay, 0.0003)


def beam(t, start, end, rate, decay, wobble=0.0, partials=7):
    phase = sweep(t, start, end, rate) + wobble * np.sin(2 * np.pi * 61 * t)

    return saw(phase, partials) * fall(t, decay)


def finish(x, peak, drive=1.6, out=0.03):
    x = np.tanh(x / np.abs(x).max() * drive)
    n = min(len(x), int(out * RATE))
    x[-n:] *= np.linspace(1, 0, n) ** 2

    return x / np.abs(x).max() * 10 ** (peak / 20)


def prism():
    t = span(0.34)
    x = beam(t, 2600, 210, 38, 17, 0.5) + 0.5 * beam(t, 3900, 420, 52, 26)
    x += 0.95 * thump(t, 170, 62, 40, 26) + 0.7 * crack(t, 150) + 0.16 * noise(t, 2000, 7000) * fall(t, 14)

    return finish(room(x, 0.25, 0.3), -1.6)


def twinrail():
    t = span(0.17)
    x = beam(t, 1500, 330, 45, 26, 0.9) + 0.7 * beam(t, 1540, 338, 45, 24, 0.9)
    x += 0.9 * thump(t, 140, 58, 40, 34) + 0.45 * crack(t, 170)

    return finish(x, -2.4)


def spark():
    t = span(0.4)
    x = beam(t, 3200, 160, 26, 15, 0.3) + 1.0 * thump(t, 190, 55, 32, 20) + 0.8 * crack(t, 120)
    x += 0.2 * noise(t, 3000, 9000) * fall(t, 11) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 47 * t)))

    return finish(room(x, 0.3, 0.35), -1.6)


def scorch():
    t = span(0.2)
    flame = noise(t, 250, 2600) * fall(t, 13, 0.006)
    crackle = noise(t, 2500, 9000) * (rng.random(len(t)) > 0.985) * 3

    x = flame + 0.35 * band(crackle, 2000, 9000) * fall(t, 9) + 0.35 * beam(t, 420, 150, 20, 14, 1.2) + 0.5 * thump(t, 110, 60, 30, 24)

    return finish(x, -6)


def murmur():
    t = span(0.24)
    x = 0.7 * noise(t, 500, 3200) * fall(t, 36, 0.001) + 0.35 * beam(t, 1300, 240, 60, 34) + 0.6 * thump(t, 150, 70, 40, 36)

    return finish(room(x, 0.12, 0.15), -6)


def needle():
    t = span(0.19)
    x = beam(t, 5200, 1100, 70, 34, 0, 4) + 0.5 * thump(t, 230, 100, 50, 46) + 0.5 * crack(t, 240, 3000, 14000)

    return finish(x, -3)


def zenith():
    t = span(1.3)
    x = beam(t, 5200, 88, 15, 5.2, 0.7) + 1.4 * thump(t, 170, 38, 18, 7) + 1.1 * crack(t, 60, 900, 12000)
    x += 0.3 * noise(t, 1500, 6000) * fall(t, 3.6, 0.01)

    return finish(room(x, 1.0, 0.5), -2.2, 1.8)


def coil():
    t = span(0.9)
    ring = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in ((1870, 13), (2930, 18), (4410, 26)))
    x = 1.5 * crack(t, 75, 1200, 14000) + 1.3 * thump(t, 210, 44, 24, 9) + 0.3 * ring + 0.5 * beam(t, 900, 70, 24, 10, 2)
    x += 0.2 * noise(t, 3000, 9000) * fall(t, 7) * (np.sin(2 * np.pi * 100 * t) > 0)

    return finish(room(x, 0.7, 0.45), -1.2, 2.1)


def quartet():
    t = span(0.6)
    parts = [np.roll(beam(t, 1900 + 260 * k, 95 + 12 * k, 20, 11, 0.9), int(0.006 * k * RATE)) for k in range(4)]
    x = sum(parts) * 0.5 + 1.3 * thump(t, 180, 42, 24, 12) + 0.9 * crack(t, 85, 800, 11000)

    return finish(room(x, 0.45, 0.4), -1.2, 1.9)


def redline():
    t = span(0.26)
    x = beam(t, 3400, 280, 48, 22, 0.2) + 0.85 * thump(t, 190, 70, 44, 30) + 0.8 * crack(t, 160)

    return finish(room(x, 0.2, 0.28), -1.8)


def lancet():
    t = span(0.8)
    x = beam(t, 6200, 240, 24, 8, 0.3, 5) + 1.0 * thump(t, 190, 48, 26, 12) + 0.9 * crack(t, 95, 1500, 13000)

    return finish(room(x, 0.7, 0.45), -1.6)


def bulwark():
    t = span(0.42)
    x = beam(t, 2300, 130, 30, 14, 0.5) + 1.2 * thump(t, 180, 52, 30, 17) + 0.9 * crack(t, 130, 900, 11000)

    return finish(room(x, 0.3, 0.33), -1.4)


def harrow():
    t = span(1.0)
    x = beam(t, 4200, 130, 19, 7, 1.1) + 1.3 * thump(t, 175, 42, 20, 9) + 1.0 * crack(t, 70, 1000, 12000)

    return finish(room(x, 0.85, 0.45), -1.8, 1.8)


def laser_far():
    t = span(0.55)
    x = beam(t, 900, 130, 22, 10, 0.4, 4) + 0.7 * thump(t, 120, 55, 20, 12)

    return finish(band(room(x, 0.45, 0.8, 200, 1800), 90, 1900), -10, 1.2)


def heavy_far():
    t = span(0.95)
    x = beam(t, 700, 60, 12, 6, 0.6, 5) + 1.2 * thump(t, 110, 36, 12, 6)

    return finish(band(room(x, 0.8, 0.9, 120, 1500), 50, 1700), -8, 1.4)


def rise(seconds, start, end, peak):
    t = span(seconds)
    k = t / seconds
    pitch = start * (end / start) ** k
    phase = np.cumsum(pitch) * 2 * np.pi / RATE
    x = (saw(phase, 5) + 0.6 * np.sin(phase * 2.01)) * k ** 1.3 * (0.75 + 0.25 * np.sin(2 * np.pi * (14 + 30 * k) * t))
    x += 0.25 * noise(t, 3000, 9000) * k ** 3

    return finish(x, peak, 1.2, 0.012)


def cell_out():
    t = span(0.2)
    x = crack(t, 90, 900, 6000) + 0.5 * np.sin(sweep(t, 1500, 380, 30)) * fall(t, 22, 0.01) + 0.6 * thump(t, 260, 130, 40, 40)

    return finish(x, -5)


def cell_in():
    t = span(0.24)
    late = np.roll(crack(t, 110, 800, 7000), int(0.012 * RATE))
    x = crack(t, 140, 700, 5000) + late + 0.8 * thump(t, 220, 90, 40, 32) + 0.4 * np.sin(sweep(t, 420, 1500, 16)) * fall(t, 16, 0.02)

    return finish(x, -3)


def cell_ready():
    t = span(0.3)
    x = sum(np.sin(2 * np.pi * f * np.maximum(0, t - at)) * fall(np.maximum(0, t - at), 24, 0.004) for f, at in ((880, 0), (1320, 0.07)))
    x = x + 0.2 * crack(t, 120)

    return finish(x, -8, 1.1)


def vent():
    t = span(1.3)
    hiss = noise(t, 1800, 9000) * np.minimum(1, t / 0.03) * np.exp(-t * 2.6)
    x = hiss + 0.4 * np.sin(sweep(t, 900, 140, 3)) * np.exp(-t * 4) + 0.4 * crack(t, 60)

    return finish(x, -7, 1.2)


def laser_hit():
    t = span(0.22)
    x = crack(t, 80, 2500, 12000) + 0.6 * noise(t, 4000, 11000) * fall(t, 17) + 0.4 * beam(t, 2400, 500, 60, 40)

    return finish(x, -4)


CLIPS = {
    "gun_prism": prism,
    "gun_twinrail": twinrail,
    "gun_spark": spark,
    "gun_scorch": scorch,
    "gun_murmur": murmur,
    "gun_needle": needle,
    "gun_zenith": zenith,
    "gun_coil": coil,
    "gun_quartet": quartet,
    "gun_redline": redline,
    "gun_lancet": lancet,
    "gun_bulwark": bulwark,
    "gun_harrow": harrow,
    "laser_far": laser_far,
    "heavy_far": heavy_far,
    "zenith_charge": lambda: rise(0.45, 240, 1900, -6),
    "coil_charge": lambda: rise(0.24, 320, 1500, -7),
    "cell_out": cell_out,
    "cell_in": cell_in,
    "cell_ready": cell_ready,
    "vent": vent,
    "laser_hit": laser_hit,
}


def main():
    out = sys.argv[1]
    wanted = sys.argv[2:]

    for name, make in CLIPS.items():
        if wanted and name not in wanted:
            continue

        pcm = (np.clip(make(), -1, 1) * 32767).astype("<i2").tobytes()
        command = ["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-c:a", "libvorbis", "-b:a", "80k", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", f"{out}/{name}.ogg"]
        subprocess.run(command, input=pcm, check=True)
        print(name)


main()
