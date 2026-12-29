"""Lift-specific weathering. Board and grain UVs run along each timber."""

palette.update(
    {
        "clad": ("655f5a", "boards"),
        "steel": ("646870", "steel"),
        "cobalt": ("527b95", "steel"),
        "galv": ("a2a7ab", "steel"),
        "iron": ("323338", "steel"),
        "grate": ("706862", "mesh"),
        "sign": ("2f608a", "paint"),
        "larch_post": ("926344", "grain"),
        "glass": ("24354b", "glass"),
        "concrete": ("92887c", "rock"),
        "ice": ("a5c3dc", "snow"),
    }
)
alpine_paint = finish_paint


def finish_paint(px, kind, key, u, v, clouds, noise, grit, R):
    alpine_paint(px, kind, key, u, v, clouds, noise, grit, R)
    rgb = px[:, :, :3]
    if kind == "steel":
        oxide = np.clip((0.72 * clouds + 0.43 * grit + 0.21 * noise(4, 37) - 1.21) * 1.8, 0, 0.8)
        rgb[:] = rgb * (1 - oxide[:, :, None]) + oxide[:, :, None] * [0.48, 0.28, 0.144]
        rgb *= (1 + 0.082 * noise(72, 13) + 0.058 * grit)[:, :, None]
    if kind == "mesh":
        # Double diamond anti-slip tread. Small sloped edges catch winter light.
        a, b = 7 * (v + u), 7 * (v - u)
        groove = np.minimum(a % 1, b % 1)
        rgb *= (0.45 + 1.04 * np.exp(-groove * 6) + 0.49 * (groove < 0.13) + 0.083 * grit)[:, :, None]
    if key == "block":
        x = u * 4.0 + 0.066 * clouds
        y = v * 4.0 + 0.068 * clouds
        j = np.floor(y)
        phase = (x + 0.43 * j + 0.072 * np.sin(y * 3.14)) % 1
        row = y % 1
        dist = (np.abs(phase - 0.5) ** 4 + np.abs(row - 0.5) ** 4) ** 0.25
        value = (
            0.53 + 0.073 * clouds + 0.048 * grit + 0.063 * np.cos(np.floor(x + 0.43 * j) * 71 + j * 17)
        )
        value *= np.clip((0.538 - dist) * 7, 0.39, 1)
        value += 0.19 * ((dist > 0.38) & (dist < 0.449) & (row > 0.5))
        rgb[:] = value[:, :, None] * [1.02, 0.96, 0.91]
    if key == "glass":
        rgb *= [0.79, 0.82, 0.91]
        frost = np.clip(0.095 - v + 0.05 * clouds, 0.0, 0.13) * 4
        rgb[:] += frost[:, :, None] * [0.69, 0.79, 0.86]
    if key == "snow":
        rgb *= (0.975 + 0.044 * noise(15, 19) + 0.025 * grit + 0.039 * clouds)[:, :, None]
    np.clip(rgb, 0.005, 1, out=rgb)
