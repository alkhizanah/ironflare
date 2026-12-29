"""Epoxy enamel, zinc, work-hardened steel and weathered blocks."""

palette.update(
    {
        "mast": ("272d20", "steel"),
        "flange": ("30382c", "steel"),
        "iron": ("1d201e", "steel"),
        "zinc": ("939493", "steel"),
        "backer": ("5a635d", "steel"),
        "warning": ("906712", "paint"),
        "roller": ("394f63", "steel"),
        "dish": ("2e4158", "wheel"),
        "rubber": ("191d22", "rubber"),
        "shoe": ("73685b", "stone"),
        "mesh": ("615e58", "grating"),
    }
)
old_paint = finish_paint


def finish_paint(px, kind, key, u, v, clouds, noise, grit, R):
    old_paint(px, kind, key, u, v, clouds, noise, grit, R)
    rgb = px[:, :, :3]

    def coat(color, amount):
        w = np.clip(amount, 0, 1)[:, :, None]
        rgb[:] = rgb * (1 - w) + np.asarray(color) * w

    if kind == "steel" or key == "warning":
        speckle = clouds + 0.63 * grit + 0.28 * noise(89, 53)
        rgb *= np.maximum(0.42, 1 + 0.098 * noise(45, 9) + 0.097 * grit + 0.105 * clouds)[:, :, None]
        coat([0.39, 0.228, 0.116], (speckle - 1.824) * 0.62)
        coat([0.66, 0.617, 0.57], (speckle - 2.12) * 1.23)
    if key == "dish":
        x, y = (u - 0.5) * 2, (v - 0.5) * 2
        r = np.hypot(x, y)
        value = 0.9 + 0.48 * r + 0.19 * y + 0.159 * clouds + 0.054 * grit
        value -= 0.45 * np.exp(-(((r - 0.347) / 0.09) ** 2))
        value += 0.51 * np.exp(-(((r - 0.895) / 0.027) ** 2))
        rgb *= value[:, :, None]
        coat([0.12, 0.145, 0.18], r > 0.954)
        coat([0.236, 0.283, 0.319], r < 0.31)
        for t in np.arange(6) * pi / 3:
            dist = np.hypot(x - 0.64 * cos(t), y - 0.64 * sin(t))
            coat([0.131, 0.166, 0.226], dist < 0.049)
            coat([0.631, 0.667, 0.673], dist < 0.026)
    if key == "shoe":
        block = v * 3 + 0.035 * clouds + 0.013 * grit
        dx = (u * 2 + 0.47 * np.floor(block) + 0.023 * clouds + 0.012 * grit) % 1
        gap = np.minimum(np.abs(block % 1 - 0.5) * -1 + 0.5, np.minimum(dx, 1 - dx))
        level = (
            0.316
            + 0.098 * clouds
            + 0.065 * noise(99)
            + 0.061 * grit
            + 0.07 * np.cos(34 * np.floor(block))
        )
        level += 0.087 * np.exp(-(((gap - 0.118) / 0.045) ** 2))
        rgb[:] = level[:, :, None] * [1.098, 0.98, 0.846]
        coat([0.132, 0.12, 0.098], (0.069 - gap) * 14)
    if key == "mesh":
        rim = np.minimum((u * 18) % 1, (v * 24) % 1)
        rgb *= np.where(rim < 0.22, 1.29, 0.399)[:, :, None]
    np.clip(rgb, 0.01, 1, out=rgb)
