const std = @import("std");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const palette = @import("palette.zig");

const Vec3 = shared.math.Vec3;
const Builder = mesh.Builder;
const Route = shared.maps.api.Route;
const t = shared.terrain;
const dress = shared.maps.forest_race.dress;

const rock_layer: u8 = 24;
const timber_layer: u8 = 11;
const up: Vec3 = .{ .y = 1 };
const sunward: Vec3 = .{ .x = 0.27, .y = 0.60, .z = 0.75 };

const Tones = struct { foot: [3]f32, body: [3]f32, crest: [3]f32, moss: [3]f32 };

const granite: Tones = .{ .foot = .{ 36, 37, 33 }, .body = .{ 61, 62, 61 }, .crest = .{ 78, 79, 77 }, .moss = .{ 45, 50, 27 } };

fn vec(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn rgb(c: [3]f32, k: f32) palette.Rgb {
    var out: palette.Rgb = undefined;

    for (&out, c) |*channel, v| channel.* = @intFromFloat(std.math.clamp(v * k, 0, 255));

    return out;
}

fn blend(a: [3]f32, c: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, a, c) |*channel, x, y| channel.* = std.math.lerp(x, y, k);

    return out;
}

const Roll = struct {
    state: u32,

    fn next(r: *Roll) f32 {
        r.state ^= r.state << 13;
        r.state ^= r.state >> 17;
        r.state ^= r.state << 5;

        return @as(f32, @floatFromInt(r.state & 0xffff)) / 65535;
    }

    fn range(r: *Roll, lo: f32, hi: f32) f32 {
        return lo + (hi - lo) * r.next();
    }
};

const Spot = struct {
    at: Vec3,
    out: Vec3,
    along: Vec3,

    fn of(route: *const Route, index: usize, side: f32, gap: f32) Spot {
        const samples = route.samples;
        const n = samples.len;
        const here = samples[index % n];
        const prev = samples[(index + n - 1) % n];
        const next = samples[(index + 1) % n];
        const along = vec(next.x - prev.x, 0, next.z - prev.z).normalize();
        const out = vec(along.z, 0, -along.x).scale(side);
        const off = @min(here.left, here.right) + gap;

        return .{ .at = grounded(here.x + out.x * off, here.z + out.z * off, 0), .out = out, .along = along };
    }

    fn move(s: Spot, along: f32, out: f32) Vec3 {
        const p = s.at.add(s.along.scale(along)).add(s.out.scale(out));

        return grounded(p.x, p.z, 0);
    }
};

fn grounded(x: f32, z: f32, lift: f32) Vec3 {
    return vec(x, t.height(x, z) + lift, z);
}

fn clear(p: Vec3, room: f32, steep: f32) bool {
    if (t.roadDistance(p.x, p.z) < room) return false;
    if (t.normal(p.x, p.z).y < steep) return false;

    const sea = t.sea() orelse return true;

    return p.y > sea.level + 0.6;
}

fn facet(b: *Builder, p: [3]Vec3, c: [3][3]f32, core: Vec3) void {
    const middle = p[0].add(p[1]).add(p[2]).scale(1.0 / 3.0);
    var n = p[1].sub(p[0]).cross(p[2].sub(p[0])).normalize();

    if (n.dot(middle.sub(core)) < 0) n = n.neg();

    const lit = 0.93 + 0.22 * std.math.clamp(n.dot(sunward), -0.4, 1) + 0.18 * (t.fbm(middle.x * 2.3 + middle.y * 3.1, middle.z * 2.1) - 0.47);

    var normals: [3]Vec3 = undefined;

    for (&normals, p) |*normal, q| {
        const spread = q.sub(core).normalize();

        normal.* = n.scale(0.52).add(vec(spread.x, @max(spread.y, 0.1), spread.z).scale(0.48)).normalize();
    }

    b.smoothTri(p, normals, .{ rgb(c[0], lit), rgb(c[1], lit), rgb(c[2], lit) });
}

fn boulder(b: *Builder, foot: Vec3, out: Vec3, radius: f32, height: f32, roll: *Roll) void {
    const sides = 6;
    const turn = roll.range(0, std.math.tau);
    const stretch = roll.range(0.72, 1.0);
    const lean = roll.range(-0.22, 0.22);
    const swing = [2]f32{ @cos(turn), @sin(turn) };
    const core = foot.add(.{ .y = height * 0.3 });
    var low: [sides]Vec3 = undefined;
    var mid: [sides]Vec3 = undefined;
    var body: [sides][3]f32 = undefined;
    var top: [3]Vec3 = undefined;
    var crest: [3][3]f32 = undefined;

    b.style = .{ .layer = rock_layer };

    for (0..sides) |i| {
        const a = std.math.tau * (@as(f32, @floatFromInt(i)) + roll.range(-0.24, 0.24)) / sides;
        const wide = radius * roll.range(0.86, 1.14);
        const x = @cos(a) * wide;
        const z = @sin(a) * wide * stretch;
        const px = x * swing[0] - z * swing[1];
        const pz = x * swing[1] + z * swing[0];
        const pinch = roll.range(0.80, 0.98);

        low[i] = grounded(foot.x + px, foot.z + pz, -0.14);
        mid[i] = vec(foot.x + px * pinch, foot.y + height * (roll.range(0.42, 0.68) + lean * @cos(a)), foot.z + pz * pinch);
        mid[i].y = @max(mid[i].y, low[i].y + 0.16);
        body[i] = blend(granite.body, granite.crest, roll.next() * 0.45);
    }

    for (0..3) |i| {
        const a = std.math.tau * (@as(f32, @floatFromInt(i)) + 0.25) / 3;
        const x = @cos(a) * radius * 0.46;
        const z = @sin(a) * radius * 0.46 * stretch;

        top[i] = foot.add(vec(x * swing[0] - z * swing[1], height * (roll.range(0.86, 1.06) + lean * @cos(a)), x * swing[1] + z * swing[0]));
        crest[i] = if (roll.next() < 0.48) granite.moss else granite.crest;
    }

    for (0..sides) |i| {
        const j = (i + 1) % sides;

        if (low[i].add(low[j]).scale(0.5).sub(foot).normalize().dot(out) < 0.45) {
            facet(b, .{ low[i], low[j], mid[j] }, .{ granite.foot, granite.foot, body[j] }, core);
            facet(b, .{ low[i], mid[j], mid[i] }, .{ granite.foot, body[j], body[i] }, core);
        }

        facet(b, .{ mid[i], mid[j], top[i / 2] }, .{ body[i], body[j], crest[i / 2] }, core);

        if (i % 2 == 1) facet(b, .{ mid[j], top[i / 2], top[(i / 2 + 1) % 3] }, .{ body[j], crest[i / 2], crest[(i / 2 + 1) % 3] }, core);
    }

    facet(b, top, crest, core);
}

fn pebble(b: *Builder, foot: Vec3, radius: f32, roll: *Roll) void {
    const turn = roll.range(0, std.math.tau);
    const peak = foot.add(vec(radius * 0.18, radius * roll.range(0.62, 0.95), -radius * 0.1));
    var ring: [4]Vec3 = undefined;

    b.style = .{ .layer = rock_layer };

    for (&ring, 0..) |*p, i| {
        const a = turn + std.math.tau * @as(f32, @floatFromInt(i)) / 4;
        const wide = radius * roll.range(0.8, 1.2);

        p.* = grounded(foot.x + @cos(a) * wide, foot.z + @sin(a) * wide, -0.05);
    }

    for (0..4) |i| facet(b, .{ ring[i], ring[(i + 1) % 4], peak }, .{ granite.foot, granite.foot, granite.crest }, foot);
}

fn trunk(b: *Builder, from: Vec3, to: Vec3, radius: f32, near_end: bool, far_end: bool) void {
    const sides = 6;
    const axis = to.sub(from).normalize();
    const flank = axis.cross(up).normalize();
    const rise = flank.cross(axis).normalize();
    const under: [3]f32 = .{ 22, 17, 13 };
    const bark: [3]f32 = .{ 66, 51, 38 };
    const crown: [3]f32 = .{ 112, 93, 72 };
    const heart: [3]f32 = .{ 122, 82, 46 };
    const cut: [3]f32 = .{ 190, 154, 106 };
    var spoke: [sides]Vec3 = undefined;
    var tone: [sides]palette.Rgb = undefined;

    b.style = .{ .layer = timber_layer };

    for (0..sides) |i| {
        const a = std.math.tau * @as(f32, @floatFromInt(i)) / sides;
        const height = @sin(a);

        spoke[i] = flank.scale(@cos(a)).add(rise.scale(height));
        tone[i] = rgb(if (height > 0) blend(bark, crown, height) else blend(bark, under, -height), 1);
    }

    for (0..sides) |i| {
        const j = (i + 1) % sides;

        if (i == 4) continue;

        b.shadedQuad(.{ from.add(spoke[i].scale(radius)), to.add(spoke[i].scale(radius)), to.add(spoke[j].scale(radius)), from.add(spoke[j].scale(radius)) }, .{ spoke[i], spoke[i], spoke[j], spoke[j] }, .{ tone[i], tone[i], tone[j], tone[j] }, spoke[i].add(spoke[j]));
    }

    for ([_]Vec3{ from, to }, [_]bool{ near_end, far_end }, [_]Vec3{ axis.neg(), axis }) |centre, open, facing| {
        if (!open) continue;

        for (0..sides) |i| b.flatBlend(.{ centre, centre.add(spoke[i].scale(radius)), centre.add(spoke[(i + 1) % sides].scale(radius)) }, .{ rgb(heart, 1), rgb(cut, 1), rgb(cut, 1) }, facing);
    }
}

fn woodpile(b: *Builder, s: Spot) void {
    const radius: f32 = 0.24;
    const depth: f32 = 0.95;

    for ([_]f32{ -2, -1, 0, 1, 2, -1.5, -0.5, 0.5, 1.5, -1, 0, 1 }, 0..) |step, i| {
        const row: f32 = if (i < 5) 0 else if (i < 9) 1 else 2;
        const slot = step * radius * 1.96;
        const base = s.move(slot, 0);
        const middle = vec(base.x, @min(s.at.y, base.y) + 0.10 + radius + row * radius * 1.72, base.z);
        const jut = 0.16 * (t.fbm(step * 3.7 + row * 5.1 + s.at.x, row * 2.9 + s.at.z) - 0.47);

        trunk(b, middle.sub(s.out.scale(depth + jut)), middle.add(s.out.scale(depth)), radius * (0.90 + jut), true, false);
    }
}

fn post(b: *Builder, foot: Vec3, s: Spot) void {
    const across = s.along.scale(0.085);
    const deep = s.out.scale(0.085);
    const low = foot.sub(.{ .y = 0.12 });
    const high = foot.add(.{ .y = 1.16 });
    const shade: [3]f32 = .{ 38, 30, 23 };
    const light: [3]f32 = .{ 118, 95, 70 };
    const front = s.out.neg();

    for ([_][3]Vec3{ .{ across.neg().sub(deep), across.sub(deep), front }, .{ across.neg().add(deep), across.neg().sub(deep), s.along.neg() }, .{ across.sub(deep), across.add(deep), s.along } }) |wall| {
        b.flatBlend(.{ low.add(wall[0]), low.add(wall[1]), high.add(wall[1]) }, .{ rgb(shade, 1), rgb(shade, 1), rgb(light, 1) }, wall[2]);
        b.flatBlend(.{ low.add(wall[0]), high.add(wall[1]), high.add(wall[0]) }, .{ rgb(shade, 1), rgb(light, 1), rgb(light, 1) }, wall[2]);
    }

    b.style.color = rgb(light, 1.3);
    b.quad(high.sub(across).sub(deep), high.add(across).sub(deep), high.add(across).add(deep), high.sub(across).add(deep), up);
}

fn fence(b: *Builder, route: *const Route, index: usize, side: f32, gap: f32) void {
    const here = Spot.of(route, index, side, gap);
    const next = Spot.of(route, index + 2, side, gap);

    if (!clear(here.at, 3.4, 0.74) or !clear(next.at, 3.4, 0.74)) return;

    b.style = .{ .layer = timber_layer };
    post(b, here.at, here);

    for ([_]f32{ 0.46, 0.90 }, 0..) |lift, k| {
        const slack = 0.05 * (t.fbm(here.at.x * 1.7, here.at.z * 1.9 + lift * 7) - 0.47);
        const a = here.at.add(.{ .y = lift + slack }).sub(here.out.scale(0.10));
        const c = next.at.add(.{ .y = lift - slack }).sub(next.out.scale(0.10));
        const tall = vec(0, 0.15, 0);
        const lip = here.out.scale(0.09);
        const face: [3]f32 = if (k == 0) .{ 86, 68, 49 } else .{ 102, 82, 60 };

        b.style.color = rgb(face, 1);
        b.quad(a, c, c.add(tall), a.add(tall), here.out.neg());
        b.style.color = rgb(face, 1.5);
        b.quad(a.add(tall), c.add(tall), c.add(tall).add(lip), a.add(tall).add(lip), up);
    }
}

pub const Rock = struct { at: Vec3, radius: f32 };

pub const Rubble = struct {
    rocks: [4]Rock = undefined,
    n: usize = 0,
    log: ?[2]Vec3 = null,
};

const Heap = struct {
    b: ?*Builder = null,
    found: ?*Rubble = null,

    fn stone(h: Heap, foot: Vec3, out: Vec3, radius: f32, height: f32, roll: *Roll) void {
        if (h.b) |b| return boulder(b, foot, out, radius, height, roll);

        h.keep(foot, radius);

        for (0..39) |_| _ = roll.next();
    }

    fn chip(h: Heap, foot: Vec3, radius: f32, roll: *Roll) void {
        if (h.b) |b| return pebble(b, foot, radius, roll);

        h.keep(foot, radius);

        for (0..6) |_| _ = roll.next();
    }

    fn keep(h: Heap, foot: Vec3, radius: f32) void {
        const found = h.found orelse return;

        if (found.n == found.rocks.len) return;

        found.rocks[found.n] = .{ .at = foot, .radius = radius };
        found.n += 1;
    }

    fn limb(h: Heap, from: Vec3, to: Vec3, radius: f32) void {
        if (h.b) |b| return trunk(b, from, to, radius, true, true);
        if (h.found) |found| found.log = .{ from, to };
    }
};

fn cluster(b: Heap, s: Spot, roll: *Roll) void {
    const size = roll.range(0.80, 1.30) + 1.0 * std.math.pow(f32, roll.next(), 3);

    if (!clear(s.at, 2.3 + size, 0.60)) return;

    b.stone(s.at, s.out, size, size * roll.range(0.78, 1.12), roll);

    const beside = s.move(-(size + roll.range(0.35, 0.8)), roll.range(-0.3, 0.7));

    if (roll.next() < 0.80 and clear(beside, 3.0, 0.60)) b.stone(beside, s.out, size * roll.range(0.42, 0.66), size * roll.range(0.36, 0.60), roll);

    const behind = s.move(size * roll.range(0.7, 1.3), size * roll.range(1.0, 1.5));

    if (roll.next() < 0.26 and clear(behind, 3.0, 0.60)) b.stone(behind, s.out, size * roll.range(0.5, 0.8), size * roll.range(0.5, 0.85), roll);

    for (0..1) |_| {
        const near = s.move(roll.range(-2.4, 2.4), -size * roll.range(0.6, 1.0));

        if (clear(near, 2.3, 0.60)) b.chip(near, roll.range(0.16, 0.36), roll);
    }

    if (roll.next() > 0.30) return;

    const reach = roll.range(1.3, 2.3);
    const lead = s.move(size + 0.3, -0.35);
    const tail = s.move(size + 0.3 + reach * 1.7, roll.range(0.1, 1.1));
    const thick = roll.range(0.19, 0.29);

    if (clear(lead, 2.8, 0.66) and clear(tail, 2.8, 0.66)) b.limb(lead.add(.{ .y = thick * 0.85 }), tail.add(.{ .y = thick * 0.85 }), thick);
}

fn rollAt(i: usize, side: f32) Roll {
    var roll: Roll = .{ .state = @as(u32, @intCast(i)) *% 2654435761 +% (if (side > 0) @as(u32, 7919) else 104729) };

    for (0..4) |_| _ = roll.next();

    return roll;
}

pub fn rubble(route: *const Route, i: usize, side: f32, found: *Rubble) bool {
    const sample = route.samples[i];

    if (sample.zone == .open or sample.zone == .cut) return false;

    const paddock = i < 34 or i + 27 >= route.samples.len or sample.zone == .town;

    if (paddock and (side > 0 or i < 12)) return false;

    const kind = dress.roadside(@as(f32, @floatFromInt(i)) * route.spacing, side) orelse return false;

    if (kind != .rubble) return false;

    var roll = rollAt(i, side);

    cluster(.{ .found = found }, Spot.of(route, i, side, 3.2 + 0.8 * roll.next() + 4.2 * std.math.pow(f32, roll.next(), 3)), &roll);

    return found.n > 0;
}

pub fn build(b: *Builder, route: *const Route, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const samples = route.samples;

    for (samples, 0..) |sample, i| {
        if (sample.x < x0 or sample.x >= x1 or sample.z < z0 or sample.z >= z1) continue;
        if (sample.zone == .open or sample.zone == .cut) continue;

        const paddock = i < 34 or i + 27 >= samples.len or sample.zone == .town;
        const at = @as(f32, @floatFromInt(i)) * route.spacing;

        for ([_]f32{ 1, -1 }) |side| {
            const kind = dress.roadside(at, side) orelse continue;

            if (paddock and (side > 0 or i < 12 or kind != .rubble)) continue;

            switch (kind) {
                .fence => if (i % 2 == 0) fence(b, route, i, side, 2.6),
                .woodpile => {
                    const s = Spot.of(route, i, side, 4.6);

                    if (clear(s.at, 4.0, 0.80)) woodpile(b, s);
                },
                .rubble => {
                    if (@import("raceside.zig").rich()) continue;

                    var roll = rollAt(i, side);

                    cluster(.{ .b = b }, Spot.of(route, i, side, 3.2 + 0.8 * roll.next() + 4.2 * std.math.pow(f32, roll.next(), 3)), &roll);
                },
            }
        }
    }

    b.style = .{};
}
