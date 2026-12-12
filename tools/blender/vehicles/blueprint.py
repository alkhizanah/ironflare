import importlib.util
import os
import sys

from PIL import Image, ImageDraw

PX = 160


def load(path):
    spec = importlib.util.spec_from_file_location("design", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    return mod


def mirror_plan(plan):
    return [(u, w) for u, w in plan] + [(u, -w) for u, w in reversed(plan)]


def mirror_front(front):
    return [(w, z) for z, w in front] + [(-w, z) for z, w in reversed(front)]


def side_matte(d, size, pad):
    img = Image.new("L", size, 0)
    g = ImageDraw.Draw(img)
    g.polygon([(pad + u * PX, size[1] - pad - z * PX) for u, z in d.SIDE], fill=255)
    r = d.WHEEL_R * 1.12 * PX

    for a in d.AXLES:
        cx, cy = pad + a * PX, size[1] - pad - d.WHEEL_R * PX
        g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=0)

    return img


def plan_matte(d, size, pad):
    img = Image.new("L", size, 0)
    g = ImageDraw.Draw(img)
    cy = size[1] / 2
    g.polygon([(pad + u * PX, cy - w * PX) for u, w in mirror_plan(d.PLAN)], fill=255)

    return img


def front_matte(d, size, pad):
    img = Image.new("L", size, 0)
    g = ImageDraw.Draw(img)
    cx = size[0] / 2
    g.polygon([(cx + w * PX, size[1] - pad - z * PX) for w, z in mirror_front(d.FRONT)], fill=255)

    return img


def sheet(d, out):
    pad = 40
    w = int(d.LENGTH * PX + pad * 2)
    side_size = (w, int(1.4 * PX + pad * 2))
    plan_size = (w, int(2.3 * PX + pad * 2))
    front_size = (int(2.4 * PX + pad * 2), side_size[1])
    canvas = Image.new("RGB", (w + front_size[0] + 20, side_size[1] + plan_size[1] + 20), (26, 40, 58))
    ink = (210, 226, 240)
    soft = (90, 120, 150)

    def grid(g, ox, oy, sz):
        for gx in range(0, sz[0], int(PX / 2)):
            g.line((ox + gx, oy, ox + gx, oy + sz[1]), fill=(34, 52, 74))

        for gy in range(0, sz[1], int(PX / 2)):
            g.line((ox, oy + gy, ox + sz[0], oy + gy), fill=(34, 52, 74))

    g = ImageDraw.Draw(canvas)
    grid(g, 0, 0, side_size)
    pts = [(pad + u * PX, side_size[1] - pad - z * PX) for u, z in d.SIDE]
    g.line(pts + [pts[0]], fill=ink, width=3)
    g.line([(pad + u * PX, side_size[1] - pad - z * PX) for u, z in d.SIDE_WINDOW + [d.SIDE_WINDOW[0]]], fill=soft, width=2)

    for a in d.AXLES:
        cx, cy = pad + a * PX, side_size[1] - pad - d.WHEEL_R * PX
        r = d.WHEEL_R * PX
        g.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ink, width=3)
        r2 = r * 0.7
        g.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=soft, width=2)

    g.line((0, side_size[1] - pad, side_size[0], side_size[1] - pad), fill=soft, width=1)
    oy = side_size[1] + 20
    grid(g, 0, oy, plan_size)
    cy = oy + plan_size[1] / 2
    pts = [(pad + u * PX, cy - w_ * PX) for u, w_ in mirror_plan(d.PLAN)]
    g.line(pts + [pts[0]], fill=ink, width=3)

    for a in d.AXLES:
        for s in (-1, 1):
            x0 = pad + a * PX - d.WHEEL_R * PX
            y_ = cy + s * (d.PLAN[4][1] - d.TYRE_W / 2 - 0.03) * PX
            g.rectangle((x0, y_ - d.TYRE_W / 2 * PX, x0 + 2 * d.WHEEL_R * PX, y_ + d.TYRE_W / 2 * PX), outline=soft, width=2)

    ox = w + 20
    grid(g, ox, 0, front_size)
    cx = ox + front_size[0] / 2
    pts = [(cx + w_ * PX, front_size[1] - pad - z * PX) for w_, z in mirror_front(d.FRONT)]
    g.line(pts + [pts[0]], fill=ink, width=3)
    g.text((10, 8), f"{d.NAME}  side   1 grid = 0.5 m", fill=ink)
    g.text((10, oy + 8), "plan", fill=ink)
    g.text((ox + 10, 8), "front", fill=ink)
    canvas.save(out)
    base = os.path.splitext(out)[0]
    side_matte(d, side_size, pad).save(base + "_side.png")
    plan_matte(d, plan_size, pad).save(base + "_plan.png")
    front_matte(d, front_size, pad).save(base + "_front.png")
    print("BLUEPRINT", out, side_size, plan_size, front_size)


if __name__ == "__main__":
    sheet(load(sys.argv[1]), sys.argv[2])
