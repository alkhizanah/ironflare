"""Bake shallow surface normals and crevice shading into a colour chart."""

import numpy as np
from PIL import Image, ImageFilter


def _blur(height, radius):
    return np.asarray(
        Image.fromarray(height.astype("uint8")).filter(ImageFilter.GaussianBlur(radius)),
        dtype=np.float32,
    )


def shade(rgb, *, depth, radius, height=None, strength=1.0):
    """Retain the pigment and shade relief at the chart's original resolution.

    An explicit height field preserves constructed profiles such as pressed
    steel. Photographic charts use a locally normalized estimate so broad
    colour differences do not become false ridges in the surface.
    """
    color = np.asarray(rgb, dtype=np.float32)
    if height is None:
        value = color @ np.array([.2126, .7152, .0722], dtype=np.float32)
        height = np.clip((_blur(value, .8) - _blur(value, radius)) / 52, -.65, .65)
    else:
        height = np.asarray(height, dtype=np.float32)

    slope_y, slope_x = np.gradient(height * depth)
    # Light from above the swatch catches the chamfer. Most of the depth
    # comes from local cavities so the map sun still defines the main form.
    normal_z = 1 / np.sqrt(1 + slope_x * slope_x + slope_y * slope_y)
    rim = (-.30 * slope_x + .50 * slope_y + .81) * normal_z - .81
    surface = np.clip(128 + height * 100, 0, 255)
    cavity = np.maximum(_blur(surface, 2.4) - surface, 0) / 100
    relief = np.clip(rim * .19 - cavity * .24, -.19, .13)
    relief -= relief.mean()
    return np.clip(color * (1 + strength * relief[:, :, None]), 0, 255).astype("uint8")
