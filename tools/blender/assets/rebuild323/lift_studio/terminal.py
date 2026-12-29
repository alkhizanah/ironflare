"""Open timber loading shed and return drive. Metres, front at -Y."""

SIDES = (-1, 1)
HUB = V((0, -1.75, 1.94))
OPEN = (-1, -2)


def radial(c, axis, profile, n):
    """Revolve a list of (radius, axial position, finish of next band)."""
    a, b = (X, Y) if axis == Z else (Y, Z)
    rays = [a * cos(tau * i / n) + b * sin(tau * i / n) for i in range(n)]
    for (r, h, m), (s, z, _) in zip(profile, profile[1:]):
        if m is None:
            continue
        p = [c + axis * h + d * r for d in rays]
        q = [c + axis * z + d * s for d in rays]
        for i in range(n):
            j = (i + 1) % n
            face(
                [p[i], p[j], q[j], q[i]],
                m,
                uv=[(i / n * 6, 0), (6 * (i + 1) / n, 0), (6 * (i + 1) / n, 0.37), (i / n * 6, 0.37)],
            )


def drive():
    # The groove's dark running surface is recessed between two machined lips.
    # The cable centreline seats at radius 2.42, tangent at x = +/-2.42.
    seg = (24, 32, 40)[tier]
    profile = [
        (2.115, -0.16, "cobalt"),
        (2.452, -0.16, "cobalt"),
        (2.452, -0.063, "galv"),
        (2.384, -0.046, "iron"),
        (2.384, 0.046, "galv"),
        (2.452, 0.063, "cobalt"),
        (2.452, 0.16, "cobalt"),
        (2.115, 0.16, "steel"),
        (2.115, -0.16, None),
    ]
    radial(HUB, Z, profile, seg)
    for i in range(6):
        a = i * pi / 3 + 0.22
        d = X * cos(a) + Y * sin(a)
        bar(HUB + d * 0.37, HUB + d * 2.14, 0.186, 0.162, "steel", skip=OPEN)
        if tier:
            for s in SIDES:
                p = HUB + s * Z * 0.085
                bar(p + d * 0.375, p + d * 2.147, 0.238, 0.031, "cobalt", skip=OPEN)
        if tier == 2:
            bar(HUB + d * 1.99, HUB + d * 2.128, 0.354, 0.24, "steel", skip=OPEN)
    # Closed haul line wraps around the front half only, with two long parallel returns.
    for s in SIDES:
        p = HUB + X * (2.42 * s)
        pipe(p, (p.x, 5.25, 1.94), 0.036, "steel", 4 + tier, closed=False)
    radial(
        HUB,
        Z,
        [
            (0.188, -0.595, "steel"),
            (0.188, -0.44, "galv"),
            (0.38, -0.44, "steel"),
            (0.38, -0.31, "iron"),
            (0.30, -0.31, "steel"),
            (0.30, -0.207, "galv"),
            (0.461, -0.207, "metal"),
            (0.461, 0.202, "galv"),
            (0.167, 0.202, "iron"),
            (0.167, 1.467, None),
        ],
        (10, 12, 14)[tier],
    )
    # Tapered coursed masonry bearing support, laid around continuous circular UVs.
    n = 10 + 2 * tier
    p = [HUB + X * 0.77 * cos(j * tau / n) + Y * 0.77 * sin(j * tau / n) - Z * 1.8 for j in range(n)]
    q = [HUB + (v - HUB + Z * 1.8) * 0.726 - Z * 0.609 for v in p]
    for i in range(n):
        j = (i + 1) % n
        face(
            [p[i], p[j], q[j], q[i]],
            "block",
            uv=[(3 * i / n, 0), (3 * (i + 1) / n, 0), (3 * (i + 1) / n, 1.35), (3 * i / n, 1.35)],
        )
    pipe(HUB - Z * 0.632, HUB - Z * 0.514, 0.554, "steel", n)
    box((0, -1.75, 3.41), (12.26, 0.26, 0.31), "fir", X)
    pipe((0, -1.75, 3.105), (0, -1.75, 3.26), 0.315, "steel", n)
    # A thin steel line extends precisely from tangent to tangent around the bullwheel.
    for i in range(seg // 2):
        a, b = pi + tau * i / seg, pi + tau * (i + 1) / seg

        def cable_section(t):
            d = X * cos(t) + Y * sin(t)
            return [
                HUB + (2.42 + 0.036 * cos(j * tau / 4)) * d + Z * 0.036 * sin(j * tau / 4)
                for j in range(4)
            ]

        pa, pb = cable_section(a), cable_section(b)
        for j in (0, 3) if not tier else range(4):
            k = (j + 1) % 4
            face([pa[j], pb[j], pb[k], pa[k]], "steel")
    for i in range(8):
        p = HUB + V((0.37 * cos(tau * i / 8), 0.37 * sin(tau * i / 8), -0.207))
        pipe(p - Z * 0.042, p, 0.046, "galv", 5)
    if tier == 2:
        radial(
            HUB,
            Z,
            [
                (2.451, -0.143, "galv"),
                (2.462, -0.143, "galv"),
                (2.462, -0.122, None),
                (2.462, 0.122, "galv"),
                (2.462, 0.143, "galv"),
                (2.451, 0.143, None),
            ],
            seg,
        )


def headframe():
    y = 5.25

    def leg(z):
        return 3.19 - 1.65 * (z - 0.26) / 8.41

    for s in SIDES:
        box((s * 3.19, 5.24993, 0.124), (1.08, 1.6, 0.414), "concrete", skip=(-1,))
        box((s * 3.19, y, 0.365), (0.73, 0.62, 0.104), "metal")
        a = V((s * leg(0.351), y, 0.351))
        b = V((s * leg(8.66), y, 8.66))
        bar(a, b, 0.37, 0.372, "steel", ref=Y, skip=OPEN)
        if tier:
            for d in SIDES:
                offset = Y * 0.181 * d
                bar(a + offset, b + offset, 0.441, 0.049, "metal", ref=Y, skip=OPEN)
        for z in (2.34, 4.94, 7.13):
            if tier or z == 4.94:
                box((s * leg(z), y + 0.205, z), (0.43, 0.048, 0.389), "metal")
                for dx in (-0.126, 0.126):
                    for dz in (-0.116, 0.116):
                        bolt((s * leg(z) + dx, y + 0.23, z + dz), Y, 0.037)
        bar((s * leg(2.34), y, 2.34), (0, y, 4.94), 0.164, 0.154, "metal", ref=Y, skip=OPEN)
    for z in (2.34, 4.94, 7.13):
        box((0, y, z), (2 * leg(z), 0.265, 0.214), "steel", X, skip=(1, 3))
    box((0, y, 8.73), (5.91, 0.522, 0.42), "steel", X)
    box((0, y, 8.923), (5.98, 0.594, 0.063), "galv", X)
    # Paired web stiffeners and two rows of hot-dip galvanized head bolts.
    box((0, y, 8.536), (5.98, 0.594, 0.064), "metal", X)
    for s in SIDES:
        for x in (1.51, 2.70):
            for d in SIDES:
                bolt((x * s, y + d * 0.262, 8.698), Y * d, 0.064)
        c = V((s * 2.35, y, 9.628))
        box((c.x, y, 9.024), (0.562, 0.417, 0.174), "iron")
        for x in (-0.171, 0.171):
            bar((c.x + x, y, 9.08), (c.x + x, y, 9.681), 0.201, 0.078, "steel", ref=X)
        n = (12, 16, 20)[tier]
        profile = [
            (0.33, -0.108, "cobalt"),
            (0.48, -0.108, "cobalt"),
            (0.48, -0.03, "iron"),
            (0.447, 0, "iron"),
            (0.48, 0.03, "cobalt"),
            (0.48, 0.108, "cobalt"),
            (0.33, 0.108, "metal"),
            (0.33, -0.108, None),
        ]
        radial(c, X, profile, n)
        for i in range(2 + tier):
            d = (Y * cos(i * pi / (2 + tier)) + Z * sin(i * pi / (2 + tier))) * 0.341
            bar(c - d, c + d, 0.07, 0.074, "steel", ref=X, skip=OPEN)
        pipe(c - X * 0.248, c + X * 0.248, 0.105, "galv", 8 + 2 * tier)
        if tier:
            for t in SIDES:
                p = c + X * 0.245 * t
                pipe(p, p + X * 0.063 * t, 0.079, "iron", 6)
        if tier == 2:
            for dx in (-0.237, 0.237):
                for dy in (-0.218, 0.218):
                    p = V((3.19 * s + dx, y + dy, 0.415))
                    pipe(p, p + Z * 0.1, 0.057, "galv", 6)
            drift((3.19 * s, y - 0.407, 0.333), 0.432, 0.25, 0.115, 9)


def bolt(p, d, r):
    p = V(p)
    u = Z if abs(d.z) < 0.96 else Y
    v = d.cross(u)
    n = 4 if tier < 2 else 6
    rim = [p + r * (u * cos(i * tau / n) + v * sin(i * tau / n)) for i in range(n)]
    for i in range(n):
        face([rim[i - 1], rim[i], p + d * r * 0.53], "galv")


def tracks():
    box((0, 0, -0.40105), (12.99, 8, 1.1981), "steel", Y, skip=(-1,))
    for s in SIDES:
        # Ramped steel tread with bright worn edges.
        x = 3.43 * s
        a = [
            (x - 0.54, -6.24983, 0.012),
            (x + 0.54, -6.24983, 0.012),
            (x + 0.54, -4.0, 0.012),
            (x - 0.54, -4, 0.012),
        ]
        b = [(x0, y, 0.074 if y < -5 else 0.206) for x0, y, z in a]
        solid(a, b, "grate", Y, skip=(-1,))
        for t in SIDES:
            px = x + t * 0.484
            bar((px, -6.234, 0.077), (px, -4, 0.211), 0.048, 0.034, "steel", skip=OPEN)
        for k in (2.922, 3.938):
            x = k * s
            n = (6, 6, 8)[tier]
            # Rails held by an inboard post and a second at the boarding strip.
            for y in (-5.664, -2.115):
                pipe((x, y, 0.01), (x, y, 1.137), 0.049, "galv", n, closed=False)
                if tier:
                    box((x, y, 0.03 if y < -4.1 else 0.213), (0.161, 0.176, 0.069), "steel", skip=(-1,))
            for h in (0.79, 1.131):
                pipe((x, -5.701, h), (x, -2.075, h), 0.043, "galv", n, closed=(h > 1))
        if tier:
            for y in (-4.0, -3.07, -2.11):
                box((s * 3.43, y, 0.205), (1.136, 0.056, 0.012), "galv", skip=(-1,))


def shell():
    for s in SIDES:
        # Clad sill and recessed timber sash units. The interior return is kept dark.
        box((s * 6.08, 0, 1.67), (0.183, 7.24, 2.966), "clad", Y, skip=(-1, -2))
        box((s * 6.1, 0, 1.241), (0.366, 7.23, 0.123), "cedar", Y)
        box((s * 6.10, 0, 0.295), (0.511, 7.67, 0.24), "concrete", Y, skip=(-1,))
        box((s * 6.176, 0, 3.132), (0.36, 8.235, 0.298), "fir", Y)
        for y in (-3.76, 3.76):
            box((s * 6.118, y, 1.718), (0.526, 0.475, 3.21), "larch_post", Z, skip=OPEN)
            box((s * 6.118, y, 0.232), (0.714, 0.676, 0.565), "concrete", skip=(-1,))
            box((s * 6.118, y, 0.624), (0.572, 0.528, 0.229), "metal", Z, skip=(-1,))
            bar((s * 6.118, y, 2.132), (s * 4.917, y, 3.184), 0.206, 0.213, "cedar", ref=Y, skip=OPEN)
            bar(
                (s * 6.118, y, 2.43),
                (s * 6.118, 1.14 * y, 3.182),
                0.166,
                0.168,
                "cedar",
                ref=X,
                skip=OPEN,
            )
            d = copysign(1, y)
            box((s * 6.118, y + d * 0.25, 2.995), (0.427, 0.048, 0.39), "steel")
            for x in (-0.137, 0.137):
                for z in (2.869, 3.111, 0.632):
                    bolt((s * 6.118 + x, y + d * 0.277, z), Y * d, 0.035)
            if tier == 2:
                for z in (0.622, 2.98):
                    box((s * 6.384, y, z), (0.062, 0.42, 0.18), "metal", skip=(3 if s > 0 else 1,))
                    for t in SIDES:
                        bolt((s * 6.417, y + t * 0.138, z), X * s, 0.031)
        for center in (-2.577, -0.859, 0.859, 2.577):
            # The same pane behind the real relief of each muntin and rebate.
            corners = [
                (6.176 * s, center + t * 0.697, 2.163 + u * 0.631)
                for t, u in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            face(corners[::s], "glass", Z, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            # Matching inside panes give the open hall proper recessed reveals.
            face(
                [(s * 5.985, y, z) for x, y, z in corners][::-s],
                "glass",
                Z,
                uv=[(0, 0), (1, 0), (1, 1), (0, 1)],
            )
            for t in SIDES:
                omit = 3 if s > 0 else 1
                box(
                    (s * 6.232, center + t * 0.731, 2.163),
                    (0.152, 0.108, 1.43),
                    "cedar",
                    Z,
                    skip=(omit, -1, -2),
                )
                box(
                    (s * 6.238, center, 2.163 + t * 0.671),
                    (0.181, 1.566, 0.103),
                    "larch_post",
                    Y,
                    skip=(omit,),
                )
            box((s * 6.208, center, 2.163), (0.062, 0.058, 1.248), "fir", Z, skip=(omit, -1, -2))
            box((s * 6.208, center, 2.163), (0.07, 1.365, 0.059), "fir", Y, skip=(omit, 0, 2))
            if tier:
                box((s * 6.29, center, 1.46), (0.252, 1.64, 0.069), "larch_post", Y, skip=(omit,))
                for t in SIDES:
                    box(
                        (s * 6.245, center + t * 0.655, 2.163),
                        (0.058, 0.042, 1.248),
                        "fir",
                        Z,
                        skip=(omit, -1, -2),
                    )
                if tier == 2:
                    drift((s * 6.345, center + 0.117, 1.489), 0.062, 0.623, 0.076, 8)
                    for t in SIDES:
                        for z in (1.501, 2.843):
                            bolt((s * 6.331, center + t * 0.731, z), X * s, 0.021)
        # Gable elevation, and a simple three-peak mountain insignia, with no text.
        yy = 3.77 * s
        box((0, yy, 3.144), (12.36, 0.404, 0.30), "fir", X)
        beam([(-6.11, 3.242), (6.11, 3.242), (0, 6.13)], yy, 0.19, "clad")
        box((0, 3.919 * s, 4.086), (3.931, 0.16, 1.035), "larch_post", X)
        face(
            [
                (x, 4.002 * s, z)
                for x, z in [(-1.849, 3.669), (1.849, 3.669), (1.849, 4.49), (-1.849, 4.49)]
            ][::-s],
            "sign",
            X,
        )
        for x, w, h, dy in [
            (-0.967, 0.815, 0.451, 0),
            (0.967, 0.815, 0.451, 0.001),
            (0, 1.043, 0.739, 0.012),
        ]:
            a = V((x - w, (4.01 + dy) * s, 3.706))
            b = V((x + w, a.y, a.z))
            c = V((x + 0.054, a.y, a.z + h))
            cut = a.lerp(b, 0.441)
            face([a, cut, c][::-s], "ice")
            face([cut, b, c][::-s], "snow")
        if tier:
            for t in SIDES:
                box((0, 4.026 * s, 4.083 + t * 0.469), (4.032, 0.078, 0.093), "cedar", X)
                box((1.915 * t, 4.026 * s, 4.083), (0.123, 0.077, 0.846), "cedar", Z)
                if tier == 2:
                    for z in (3.62, 4.549):
                        bolt((1.88 * t, 4.068 * s, z), Y * s, 0.028)


def canopy():
    # One continuous pale winter roof. Rounded ice shoulders meet the folding edge.
    beam(
        [(-7.451, 2.576), (0, 6.013), (7.451, 2.576), (7.451, 2.803), (0, 6.24), (-7.451, 2.803)],
        0,
        8.758,
        "fir",
        X,
    )
    for s in SIDES:
        for t in SIDES:
            bar(
                (0, t * 4.399, 6.103),
                (7.442 * s, t * 4.399, 2.673),
                0.19,
                0.208,
                "larch_post",
                skip=(-1,),
            )
            if tier:
                bar((0, t * 4.49, 6.015), (7.442 * s, t * 4.49, 2.585), 0.083, 0.067, "cedar", skip=OPEN)
        box((s * 7.41, 0, 2.668), (0.154, 8.817, 0.243), "cedar", Y)
        if tier:
            for j in range(9):
                y = -3.98 + j * 0.995
                bar((s * 5.939, y, 3.224), (s * 7.374, y, 2.562), 0.149, 0.132, "fir", skip=(-1,))

    # Timber mitres meet behind a shallow bronze-coloured joint block.
    for s in SIDES:
        beam(
            [(-0.18, 6.061), (0, 6.184), (0.18, 6.061), (0.18, 5.909), (0, 5.998), (-0.18, 5.909)],
            4.484 * s,
            0.121,
            "cedar",
            Z,
        )
    # Swept snow with a continuous ridge and varying depth at the overhangs.
    n = (6, 10, 14)[tier]

    def section(j):
        y = -4.55 + 9.1 * j / n
        p = []
        for i, (x, z) in enumerate(
            [
                (-7.438, 2.771),
                (-7.57259, 2.857),
                (-7.441, 3.059),
                (-0.203, 6.398),
                (0, 6.452),
                (0.203, 6.398),
                (7.441, 3.059),
                (7.57259, 2.857),
                (7.438, 2.771),
            ]
        ):
            delta = 0.036 * sin(j * 4.91 + i * 1.641) + 0.015 * sin(i * 17 + j * 1.8)
            p.append(V((x, y, z + delta)))
        return p

    prev = section(0)

    def snow_edge(row, front):
        # Fan each rake toward the underside of the ridge. Keep rims planar.
        ridge = V((0, row[4].y, 6.202))
        for k in range(8):
            face([row[k], row[k + 1], ridge][::front], "snow", X)

    snow_edge(prev, -1)
    for j in range(1, n + 1):
        row = section(j)
        for k in range(8):
            face([prev[k], prev[k + 1], row[k + 1], row[k]], "snow", Y, soft=True)
        prev = row
    snow_edge(prev, 1)
    # Windblown accumulation on the east footing, varying the crest along the wall.
    old = None
    for i in range(n + 1):
        y = -3.77 + 7.31 * i / n
        h = (0.58 + 0.235 * cos(y * 0.8) + 0.091 * sin(2.7 * y)) * sin(
            pi * (i + 0.31) / (n + 0.62)
        ) ** 0.53
        row = [V((6.152, y, h + 0.32)), V((6.36, y, h + 0.255)), V((6.55 + h * 0.694, y, -0.045))]
        if old:
            for j in range(2):
                face([old[j], old[j + 1], row[j + 1], row[j]], "snow", Y, soft=True)
        else:
            face([row[0], V((6.152, y, -0.045)), row[2], row[1]], "snow", X)
        old = row
    face([row[0], row[1], row[2], V((6.152, y, -0.045))], "snow", X)


def terminal():
    for section in (drive, tracks, shell, canopy, headframe):
        section()
        print(section.__name__, sum(len(f) - 2 for f in faces), flush=True)
