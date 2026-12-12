import realmats as rm
from realmats import NB, col, dust_low, edge_wear, shade


def cloth_layers(nb, base_hex, wear_hex, mottle=0.13):
    c = shade(nb, col(base_hex), mottle, 0.06)
    rs = nb.math("MAXIMUM", nb.wave(95.0, "X", profile="SAW"), nb.wave(95.0, "Z", profile="SAW"))
    c = nb.mul(c, nb.ramp(rs, 1.0, 1.08, 0.93, 1.0))
    c = edge_wear(nb, c, col(wear_hex), 0.5, 0.5, 0.58)

    return nb.mul(c, nb.ramp(nb.point, 0.8, 1.0, 0.38, 0.5))


def split_cloth(name, top_hex, top_wear, bottom_hex, bottom_wear, z_split, dust_hex="#5b5447", dust=0.4):
    nb = NB(name)
    top = cloth_layers(nb, top_hex, top_wear)
    bot = cloth_layers(nb, bottom_hex, bottom_wear)
    f = nb.ramp(nb.sep()[2], 0.0, 1.0, z_split - 0.006, z_split + 0.006)
    c = nb.mix(f, bot, top)
    c = dust_low(nb, c, col(dust_hex), 0.06, 0.5, dust)

    return nb.out(c)


def cloth(name, base_hex, wear_hex, dust_hex="#5b5447", dust=0.4):
    nb = NB(name)
    c = cloth_layers(nb, base_hex, wear_hex)
    c = dust_low(nb, c, col(dust_hex), 0.06, 0.5, dust)

    return nb.out(c)


def nylon(name, base_hex, wear_hex, dust=0.18):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.11, 0.09, 420.0)
    weave = nb.ramp(nb.math("MULTIPLY", nb.wave(120.0, "X"), nb.wave(120.0, "Z")), 0.96, 1.05)
    c = nb.mul(c, weave)
    c = edge_wear(nb, c, col(wear_hex), 0.7, 0.51, 0.6)
    c = dust_low(nb, c, col("#5b5447"), 0.85, 1.1, dust)

    return nb.out(c)


def webbing(name, base_hex, wear_hex):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.08, 300.0)
    c = nb.mul(c, nb.ramp(nb.wave(150.0, "X", distort=0.4), 0.9, 1.1))
    c = edge_wear(nb, c, col(wear_hex), 0.6, 0.5, 0.58)

    return nb.out(c)


def plastic(name, base_hex, wear_hex, scratch_hex=None):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.05, 600.0)

    if scratch_hex:
        scr = nb.ramp(nb.noise(12.0, 2.0, 0.5, nb.scale_vec(1.0, 1.0, 24.0)), 0.0, 0.45, 0.68, 0.74)
        c = nb.mix(scr, c, col(scratch_hex))

    c = edge_wear(nb, c, col(wear_hex), 0.75, 0.51, 0.58)

    return nb.out(c)


def shell(name, base_hex, chip_hex, grime_hex):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.06, 0.04, 800.0)
    g = nb.ramp(nb.noise(4.0, 5.0, 0.6), 0.0, 0.35, 0.45, 0.75)
    c = nb.mix(g, c, col(grime_hex))
    chips = nb.ramp(nb.noise(22.0, 5.0, 0.7), 0.0, 1.0, 0.66, 0.7)
    e = nb.ramp(nb.point, 0.3, 1.0, 0.5, 0.56)
    c = nb.mix(nb.math("MULTIPLY", chips, e), c, col(chip_hex))
    scr = nb.ramp(nb.noise(10.0, 2.0, 0.5, nb.scale_vec(1.0, 30.0, 1.0)), 0.0, 0.35, 0.7, 0.75)

    return nb.out(nb.mix(scr, c, col(chip_hex)))


def knit(name, base_hex):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.1, 0.1, 600.0)
    c = nb.mul(c, nb.ramp(nb.wave(150.0, "X"), 0.9, 1.08))

    return nb.out(c)


def leather(name, base_hex, scuff_hex, toe_hex=None):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.12, 0.06, 300.0)
    c = nb.mul(c, nb.ramp(nb.noise(40.0, 6.0, 0.7), 0.85, 1.12, 0.35, 0.65))
    y = nb.sep()[1]
    toe = nb.ramp(y, 0.0, 1.0, -0.14, -0.2)
    sc = nb.ramp(nb.noise(25.0, 4.0), 0.0, 0.6, 0.45, 0.7)
    c = nb.mix(nb.math("MULTIPLY", toe, sc), c, col(toe_hex or scuff_hex))
    c = edge_wear(nb, c, col(scuff_hex), 0.5)
    c = dust_low(nb, c, col("#5d5547"), 0.03, 0.1, 0.35)

    return nb.out(c)


def glove(name, back_hex, palm_hex, wear_hex):
    nb = NB(name)
    c = shade(nb, col(back_hex), 0.09, 0.08, 500.0)
    palm = nb.ramp(nb.sep(nb.normal)[2], 1.0, 0.0, -0.75, -0.3)
    c = nb.mix(palm, c, shade(nb, col(palm_hex), 0.12, 0.12, 700.0))
    c = edge_wear(nb, c, col(wear_hex), 0.5, 0.51, 0.6)

    return nb.out(c)


def metal(name, base_hex, edge_hex):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.1, 0.08, 600.0)

    return nb.out(edge_wear(nb, c, col(edge_hex), 0.8, 0.51, 0.58))


def sole(name, base_hex):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.1, 400.0)

    return nb.out(dust_low(nb, c, col("#5f5749"), 0.0, 0.035, 0.6))


def flat(name, h, mot=0.1, gr=0.08, gs=500.0):
    return rm.flat_noise(name, h, mot, gr, gs)


def lens(name, dark_hex, sky_hex, streak_hex, z0, z1):
    nb = NB(name)
    z = nb.sep()[2]
    c = nb.mix(nb.ramp(z, 0.0, 1.0, z0, z1), col(dark_hex), col(sky_hex))
    band = nb.math("ADD", nb.sep()[0], nb.math("MULTIPLY", z, 0.6))
    streak = nb.ramp(nb.math("SINE", nb.math("MULTIPLY", band, 14.0)), 0.0, 0.14, 0.55, 1.0)
    c = nb.mix(streak, c, col(streak_hex))
    c = nb.mul(c, nb.ramp(nb.noise(30.0, 3.0), 0.96, 1.04, 0.3, 0.7))

    return nb.out(c)
