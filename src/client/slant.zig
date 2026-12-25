const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const theme = @import("theme.zig");

pub const Point = rl.Vector2;

pub const Paint = struct {
    from: rl.Color,
    to: rl.Color,
    a: Point = .{ .x = 0, .y = 0 },
    b: Point = .{ .x = 0, .y = 1 },

    pub fn solid(c: rl.Color) Paint {
        return .{ .from = c, .to = c };
    }

    pub fn down(y0: f32, y1: f32, from: rl.Color, to: rl.Color) Paint {
        return .{ .from = from, .to = to, .a = .{ .x = 0, .y = y0 }, .b = .{ .x = 0, .y = y1 } };
    }

    pub fn across(x0: f32, x1: f32, from: rl.Color, to: rl.Color) Paint {
        return .{ .from = from, .to = to, .a = .{ .x = x0, .y = 0 }, .b = .{ .x = x1, .y = 0 } };
    }

    fn at(p: Paint, q: Point) rl.Color {
        const dx = p.b.x - p.a.x;
        const dy = p.b.y - p.a.y;
        const len = @max(dx * dx + dy * dy, 1e-3);

        return theme.mix(p.from, p.to, ((q.x - p.a.x) * dx + (q.y - p.a.y) * dy) / len);
    }
};

const capacity = 64;
const feather: f32 = 0.55;

pub const Path = struct {
    points: [capacity]Point = undefined,
    n: usize = 0,

    pub fn from(list: []const Point) Path {
        var path: Path = .{};

        for (list) |p| path.add(p);

        return path;
    }

    pub fn add(path: *Path, p: Point) void {
        if (path.n == capacity) return;

        if (path.n > 0) {
            const last = path.points[path.n - 1];

            if (@abs(last.x - p.x) < 0.05 and @abs(last.y - p.y) < 0.05) return;
        }

        path.points[path.n] = p;
        path.n += 1;
    }

    fn slice(path: *const Path) []const Point {
        return path.points[0..path.n];
    }
};

fn toward(from: Point, to: Point, by: f32) Point {
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const len = @max(@sqrt(dx * dx + dy * dy), 1e-3);
    const k = @min(by, len / 2) / len;

    return .{ .x = from.x + dx * k, .y = from.y + dy * k };
}

pub fn rounded(list: []const Point, radius: f32) Path {
    if (radius < 0.5) return Path.from(list);

    var path: Path = .{};
    const steps = 8;
    const pull: f32 = 0.58;

    for (list, 0..) |c, i| {
        const before = toward(c, list[(i + list.len - 1) % list.len], radius);
        const after = toward(c, list[(i + 1) % list.len], radius);

        const first: Point = .{ .x = std.math.lerp(before.x, c.x, pull), .y = std.math.lerp(before.y, c.y, pull) };
        const second: Point = .{ .x = std.math.lerp(after.x, c.x, pull), .y = std.math.lerp(after.y, c.y, pull) };

        for (0..steps + 1) |s| {
            const t = @as(f32, @floatFromInt(s)) / steps;
            const u = 1 - t;
            const a = u * u * u;
            const b = 3 * u * u * t;
            const d = 3 * u * t * t;
            const e = t * t * t;

            path.add(.{
                .x = a * before.x + b * first.x + d * second.x + e * after.x,
                .y = a * before.y + b * first.y + d * second.y + e * after.y,
            });
        }
    }

    return path;
}

fn corners(r: rl.Rectangle, lean: f32) [4]Point {
    return .{
        .{ .x = r.x + lean, .y = r.y },
        .{ .x = r.x + r.width, .y = r.y },
        .{ .x = r.x + r.width - lean, .y = r.y + r.height },
        .{ .x = r.x, .y = r.y + r.height },
    };
}

pub fn slab(r: rl.Rectangle, lean: f32, radius: f32) Path {
    return rounded(&corners(r, lean), radius);
}

fn area(points: []const Point) f32 {
    var sum: f32 = 0;

    for (points, 0..) |p, i| {
        const q = points[(i + 1) % points.len];

        sum += p.x * q.y - q.x * p.y;
    }

    return sum / 2;
}

fn cross(a: Point, b: Point, c: Point) f32 {
    return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

fn vertex(p: Point, c: rl.Color) void {
    rlgl.rlColor4ub(c.r, c.g, c.b, c.a);
    rlgl.rlVertex2f(p.x, p.y);
}

fn triangle(a: Point, ca: rl.Color, b: Point, cb: rl.Color, c: Point, cc: rl.Color) void {
    _ = rlgl.rlCheckRenderBatchLimit(3);
    rlgl.rlBegin(rlgl.RL_TRIANGLES);
    vertex(a, ca);

    if (cross(a, b, c) > 0) {
        vertex(c, cc);
        vertex(b, cb);
    } else {
        vertex(b, cb);
        vertex(c, cc);
    }

    rlgl.rlEnd();
}

fn normals(points: []const Point, out: []Point) void {
    const turn: f32 = if (area(points) > 0) 1 else -1;
    const n = points.len;

    for (points, 0..) |p, i| {
        const a = points[(i + n - 1) % n];
        const b = points[(i + 1) % n];
        const l1 = @max(std.math.hypot(p.x - a.x, p.y - a.y), 1e-3);
        const l2 = @max(std.math.hypot(b.x - p.x, b.y - p.y), 1e-3);
        const n1: Point = .{ .x = turn * (p.y - a.y) / l1, .y = -turn * (p.x - a.x) / l1 };
        const n2: Point = .{ .x = turn * (b.y - p.y) / l2, .y = -turn * (b.x - p.x) / l2 };
        const k = 1 / @max(1 + n1.x * n2.x + n1.y * n2.y, 0.35);

        out[i] = .{ .x = (n1.x + n2.x) * k, .y = (n1.y + n2.y) * k };
    }
}

fn shifted(p: Point, n: Point, by: f32) Point {
    return .{ .x = p.x + n.x * by, .y = p.y + n.y * by };
}

fn earClip(points: []const Point, paint: Paint) void {
    var left: [capacity]usize = undefined;
    var n = points.len;
    const turn: f32 = if (area(points) > 0) 1 else -1;

    for (0..n) |i| left[i] = i;

    var tries: usize = 0;
    var i: usize = 0;

    while (n > 2 and tries < n * 2) {
        const ia = left[(i + n - 1) % n];
        const ib = left[i % n];
        const ic = left[(i + 1) % n];
        const a = points[ia];
        const b = points[ib];
        const c = points[ic];
        var ear = cross(a, b, c) * turn >= 0;

        for (left[0..n]) |k| {
            if (!ear) break;
            if (k == ia or k == ib or k == ic) continue;

            const q = points[k];

            if (cross(a, b, q) * turn > 0 and cross(b, c, q) * turn > 0 and cross(c, a, q) * turn > 0) ear = false;
        }

        if (!ear) {
            i = (i + 1) % n;
            tries += 1;

            continue;
        }

        triangle(a, paint.at(a), b, paint.at(b), c, paint.at(c));

        const at = i % n;

        std.mem.copyForwards(usize, left[at .. n - 1], left[at + 1 .. n]);
        n -= 1;
        i = at % @max(n, 1);
        tries = 0;
    }
}

pub fn fill(path: Path, paint: Paint) void {
    const points = path.slice();

    if (points.len < 3 or (paint.from.a == 0 and paint.to.a == 0)) return;

    var out: [capacity]Point = undefined;
    var inner: [capacity]Point = undefined;

    normals(points, out[0..points.len]);

    for (points, 0..) |p, i| inner[i] = shifted(p, out[i], -feather);

    earClip(inner[0..points.len], paint);
    fringe(points, inner[0..points.len], out[0..points.len], feather, paint);
}

pub fn fillConvex(path: Path, paint: Paint) void {
    const points = path.slice();

    if (points.len < 3 or (paint.from.a == 0 and paint.to.a == 0)) return;

    var out: [capacity]Point = undefined;
    var inner: [capacity]Point = undefined;

    normals(points, out[0..points.len]);

    for (points, 0..) |p, i| inner[i] = shifted(p, out[i], -feather);

    const first = inner[0];

    for (1..points.len - 1) |i| triangle(first, paint.at(first), inner[i], paint.at(inner[i]), inner[i + 1], paint.at(inner[i + 1]));

    fringe(points, inner[0..points.len], out[0..points.len], feather, paint);
}

fn fringe(points: []const Point, core: []const Point, out: []const Point, edge: f32, paint: Paint) void {
    for (points, 0..) |p, i| {
        const j = (i + 1) % points.len;
        const a = core[i];
        const b = core[j];
        const c = shifted(points[j], out[j], edge);
        const d = shifted(p, out[i], edge);
        const ca = paint.at(a);
        const cb = paint.at(b);

        triangle(a, ca, b, cb, c, theme.fade(cb, 0));
        triangle(a, ca, c, theme.fade(cb, 0), d, theme.fade(ca, 0));
    }
}

// The face indices address the perimeter followed by the cutout.
pub fn fillRing(perimeter: []const Point, cutout: []const Point, faces: []const [3]u8, color: rl.Color) void {
    if (color.a == 0) return;

    var out: [capacity]Point = undefined;
    var core: [capacity]Point = undefined;
    const hole = perimeter.len;
    const count = hole + cutout.len;
    normals(perimeter, out[0..hole]);
    normals(cutout, out[hole..count]);

    for (perimeter, 0..) |p, i| core[i] = shifted(p, out[i], -feather);
    for (cutout, hole..) |p, i| core[i] = shifted(p, out[i], feather);

    for (faces) |face| triangle(core[face[0]], color, core[face[1]], color, core[face[2]], color);

    const paint = Paint.solid(color);
    fringe(perimeter, core[0..hole], out[0..hole], feather, paint);
    fringe(cutout, core[hole..count], out[hole..count], -feather, paint);
}

pub fn soft(points: []const Point, colors: []const rl.Color) void {
    for (1..points.len - 1) |i| triangle(points[0], colors[0], points[i], colors[i], points[i + 1], colors[i + 1]);
}

pub fn textureConvex(path: Path, texture: rl.Texture2D, bounds: rl.Rectangle, color: rl.Color) void {
    const points = path.slice();
    if (points.len < 3 or color.a == 0) return;

    _ = rlgl.rlCheckRenderBatchLimit(@intCast((points.len - 2) * 3));
    rlgl.rlSetTexture(texture.id);
    rlgl.rlBegin(rlgl.RL_TRIANGLES);
    rlgl.rlColor4ub(color.r, color.g, color.b, color.a);
    for (1..points.len - 1) |i| {
        const a = points[0];
        const b = points[i];
        const c = points[i + 1];
        const ordered = if (cross(a, b, c) > 0) [3]Point{ a, c, b } else [3]Point{ a, b, c };
        for (ordered) |point| {
            rlgl.rlTexCoord2f((point.x - bounds.x) / bounds.width, (point.y - bounds.y) / bounds.height);
            rlgl.rlVertex2f(point.x, point.y);
        }
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(rlgl.rlGetTextureIdDefault());
    rlgl.rlTexCoord2f(0, 0);
}

pub fn stroke(path: Path, width: f32, paint: Paint) void {
    const points = path.slice();

    if (points.len < 3 or (paint.from.a == 0 and paint.to.a == 0)) return;

    var out: [capacity]Point = undefined;

    normals(points, out[0..points.len]);

    const w = @max(width, 1);
    const thin = @min(width, 1);
    const offsets = [4]f32{ feather, -feather, -@max(w - feather, feather), -(w + feather) };
    const cover = [4]f32{ 0, thin, thin, 0 };

    for (points, 0..) |p, i| {
        const j = (i + 1) % points.len;

        for (0..3) |ring| {
            const a = shifted(p, out[i], offsets[ring]);
            const b = shifted(points[j], out[j], offsets[ring]);
            const c = shifted(points[j], out[j], offsets[ring + 1]);
            const d = shifted(p, out[i], offsets[ring + 1]);
            const ci = paint.at(p);
            const cj = paint.at(points[j]);

            triangle(a, theme.fade(ci, cover[ring]), b, theme.fade(cj, cover[ring]), c, theme.fade(cj, cover[ring + 1]));
            triangle(a, theme.fade(ci, cover[ring]), c, theme.fade(cj, cover[ring + 1]), d, theme.fade(ci, cover[ring + 1]));
        }
    }
}

pub fn ellipse(center: Point, rx: f32, ry: f32, color: rl.Color) void {
    const steps = 40;
    const clear = theme.fade(color, 0);

    for (0..steps) |i| {
        const a = @as(f32, @floatFromInt(i)) / steps * std.math.tau;
        const b = @as(f32, @floatFromInt(i + 1)) / steps * std.math.tau;

        triangle(center, color, .{ .x = center.x + @cos(a) * rx, .y = center.y + @sin(a) * ry }, clear, .{ .x = center.x + @cos(b) * rx, .y = center.y + @sin(b) * ry }, clear);
    }
}

fn tilt(base: f32, left: f32, stretch: f32, shear: f32) [16]f32 {
    return .{ stretch, 0, 0, 0, -shear, 1, 0, 0, 0, 0, 1, 0, left * (1 - stretch) + shear * base, 0, 0, 1 };
}

pub fn wide(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, size: f32, stretch: f32, shear: f32, color: rl.Color) void {
    const base = cy + size * theme.capRatio(font) / 2;

    rlgl.rlPushMatrix();
    defer rlgl.rlPopMatrix();

    rlgl.rlMultMatrixf(&tilt(base, x, stretch, shear));
    theme.write(font, str, x, cy, size, color);
}

pub fn italic(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, size: f32, shear: f32, color: rl.Color) void {
    wide(font, str, x, cy, size, 1, shear, color);
}

pub fn stretched(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, width: f32, cap: f32, shear: f32, color: rl.Color) void {
    const size = cap / theme.capRatio(font);

    wide(font, str, x, cy, size, width / theme.measure(font, str, size), shear, color);
}

pub fn spaced(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, width: f32, cap: f32, shear: f32, color: rl.Color) void {
    const size = cap / theme.capRatio(font);
    var letters: f32 = 0;

    for (str) |ch| letters += theme.measure(font, &[_:0]u8{ch}, size);

    const gap = (width - letters) / @as(f32, @floatFromInt(@max(str.len, 2) - 1));
    var at = x;

    for (str) |ch| {
        const one = [_:0]u8{ch};

        italic(font, &one, at, cy, size, shear, color);
        at += theme.measure(font, &one, size) + gap;
    }
}
