const std = @import("std");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const palette = @import("palette.zig");
const settings = @import("settings.zig");
const raceside = @import("raceside.zig");

const Vec3 = shared.math.Vec3;
const Builder = mesh.Builder;
const Route = shared.maps.api.Route;
const t = shared.terrain;
const dress = shared.maps.forest_race.dress;

const rock_layer: u8 = 24;
const timber_layer: u8 = 11;
const up: Vec3 = .{ .y = 1 };

const Tones = struct { foot: [3]f32, body: [3]f32, crest: [3]f32, moss: [3]f32 };

const granite: Tones = .{ .foot = .{ 33, 31, 27 }, .body = .{ 66, 65, 61 }, .crest = .{ 105, 103, 98 }, .moss = .{ 60, 66, 37 } };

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

    const sunward: Vec3 = if (shared.maps.forest_race.noon) shared.maps.forest_race.noon_sun else .{ .x = 0.27, .y = 0.60, .z = 0.75 };
    const lit = 0.93 + 0.22 * std.math.clamp(n.dot(sunward), -0.4, 1) + 0.18 * (t.fbm(middle.x * 2.3 + middle.y * 3.1, middle.z * 2.1) - 0.47);

    var normals: [3]Vec3 = undefined;

    for (&normals, p) |*normal, q| {
        const spread = q.sub(core).normalize();

        normal.* = n.scale(0.72).add(vec(spread.x, @max(spread.y, 0.1), spread.z).scale(0.28)).normalize();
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
        crest[i] = if (roll.next() < 0.33) granite.moss else granite.crest;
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

pub fn trunk(b: *Builder, from: Vec3, to: Vec3, radius: f32, near_end: bool, far_end: bool) void {
    stem(b, from, to, radius, near_end, far_end, -0.3);
}

fn stem(b: *Builder, from: Vec3, to: Vec3, radius: f32, near_end: bool, far_end: bool, unseen: f32) void {
    const sides: usize = switch (settings.map_detail) {
        0 => 8,
        1 => 8,
        else => 9,
    };
    const axis = to.sub(from).normalize();
    const flank = axis.cross(up).normalize();
    const rise = flank.cross(axis).normalize();
    const under: [3]f32 = .{ 22, 17, 13 };
    const bark: [3]f32 = .{ 66, 54, 43 };
    const crown: [3]f32 = .{ 91, 79, 65 };
    const heart: [3]f32 = .{ 172, 124, 80 };
    const cut: [3]f32 = .{ 224, 182, 132 };
    const age = t.fbm(from.x * 2.4 + from.y, from.z * 3.1);
    const hue = 0.70 + 0.53 * age;
    var spoke: [9]Vec3 = undefined;
    var tone: [9]palette.Rgb = undefined;
    var coords: [9][2]f32 = undefined;
    // The authored end-grain sheet has four cuts. Reserve negative U for
    // local, circular end mapping in the solid and roadside shader paths.
    const cuts = [_][2]f32{ .{ 0.416, 0.331 }, .{ 0.738, 0.184 }, .{ 0.679, 0.557 }, .{ 0.177, 0.641 } };
    const cut_uv = cuts[@min(3, @as(usize, @intFromFloat(age * 4)))];
    const centre_uv = [2]f32{ cut_uv[0] - 2, cut_uv[1] };
    const count: f32 = @floatFromInt(sides);
    // Lateral texture contains five long fissures. Wrap it twice and
    // stagger their angle on each stem so adjacent logs do not line up.
    const end_u = age + to.sub(from).length() * 1.48;
    const phase = -4.7 + 0.53 * age;

    b.style = .{ .layer = 29 };

    for (0..sides) |i| {
        const a = std.math.tau * @as(f32, @floatFromInt(i)) / count + (age - 0.5) * 0.76;
        const height = @sin(a);

        spoke[i] = flank.scale(@cos(a)).add(rise.scale(height));
        coords[i] = .{ centre_uv[0] + 0.208 * @cos(a), centre_uv[1] + 0.208 * height };
        tone[i] = rgb(if (height > 0) blend(bark, crown, height) else blend(bark, under, -height), hue);
    }

    for (0..sides) |i| {
        const j = (i + 1) % sides;

        if (settings.map_detail == 0) {
            if (spoke[i].add(spoke[j]).normalize().dot(rise) < unseen) continue;
        } else if (settings.map_detail < 2 and i == (sides * 3 - 1) / 4) continue;

        // Wrap the bark longitudinally, including the top faces where a
        // world-space projection would cut across the trunk on bends.
        const v = phase + 2 * @as(f32, @floatFromInt(i)) / count;
        const w = v + 2 / count;
        b.shadedUvQuad(.{ from.add(spoke[i].scale(radius)), to.add(spoke[i].scale(radius)), to.add(spoke[j].scale(radius)), from.add(spoke[j].scale(radius)) }, .{ spoke[i], spoke[i], spoke[j], spoke[j] }, .{ tone[i], tone[i], tone[j], tone[j] }, spoke[i].add(spoke[j]), .{ .{ age, v }, .{ end_u, v }, .{ end_u, w }, .{ age, w } });
    }

    for ([_]Vec3{ from, to }, [_]bool{ near_end, far_end }, [_]Vec3{ axis.neg(), axis }) |centre, open, facing| {
        if (!open) continue;

        if (settings.map_detail == 0) {
            b.style.layer = 12;

            for (1..sides - 1) |i| b.flatUvTri(.{ centre.add(spoke[0].scale(radius)), centre.add(spoke[i].scale(radius)), centre.add(spoke[i + 1].scale(radius)) }, @splat(rgb(blend(cut, heart, 0.3), hue)), facing, .{ coords[0], coords[i], coords[i + 1] });

            continue;
        }

        const core = centre.add(flank.scale((age - 0.5) * radius * 0.38));
        for (0..sides) |i| {
            const j = (i + 1) % sides;
            const a = centre.add(spoke[i].scale(radius));
            const c = centre.add(spoke[j].scale(radius));
            b.style.layer = 12;
            b.flatUvTri(.{ core, a, c }, .{ rgb(heart, hue), rgb(cut, hue), rgb(cut, hue) }, facing, .{ centre_uv, coords[i], coords[j] });
        }
        if (settings.map_detail >= 1) {
            const split = spoke[@min(sides - 1, @as(usize, @intFromFloat(age * count)))];
            const edge = centre.add(split.scale(radius)).add(facing.scale(0.004));
            const half = facing.cross(split).scale(radius * 0.043);
            b.style = .{ .color = rgb(under, hue), .layer = timber_layer };
            b.flat(edge.sub(half), edge.add(half), edge.sub(split.scale(0.76 * radius)), facing);
        }
    }
}

fn woodpile(b: *Builder, s: Spot) void {
    const radius: f32 = 0.24;
    const depth: f32 = 0.95;

    for ([_]f32{ -2, -1, 0, 1, 2, -1.5, -0.5, 0.5, 1.5, -1, 0, 1 }, 0..) |step, i| {
        const row: f32 = if (i < 5) 0 else if (i < 9) 1 else 2;
        const slot = step * radius * 1.88;
        const jut = 0.38 * (t.fbm(step * 3.7 + row * 5.1 + s.at.x, row * 2.9 + s.at.z) - 0.47);
        const r = radius * (0.974 + jut * 0.23);
        // Seat the first row at both ends of the slope. Upper logs nest
        // between their two neighbours instead of hovering over the stack.
        const lift = up.scale(radius * (0.78 + row * 1.62));
        const near = s.move(slot, -depth - jut).add(lift);
        const far = s.move(slot, depth).add(lift);

        const outer = row == 2 or @abs(step) >= 2 - row * 0.5;

        stem(b, near, far, r, true, false, if (outer) -0.3 else -0.05);
    }
}

const grain_scale = 0.83;

fn grainRow(at: Vec3) f32 {
    return -9.0 + 6.0 * t.fbm(at.x * 3.1 + at.y, at.z * 2.7);
}

fn post(b: *Builder, foot: Vec3, s: Spot) void {
    const across = s.along.scale(0.085);
    const deep = s.out.scale(0.085);
    const low = foot.sub(.{ .y = 0.12 });
    const lean = t.fbm(foot.x * 0.77, foot.z * 0.87) - 0.5;
    const high = foot.add(.{ .y = 1.16 + lean * 0.24 }).add(s.along.scale(lean * 0.12));
    const shade: [3]f32 = .{ 34, 32, 29 };
    const light = blend(.{ 84, 79, 72 }, .{ 116, 111, 102 }, 0.5 + lean);
    const sawn = grainRow(foot);
    const tall = (high.y - low.y) * grain_scale;
    const front = s.out.neg();

    for ([_][3]Vec3{ .{ across.neg().sub(deep), across.sub(deep), front }, .{ across.neg().add(deep), across.neg().sub(deep), s.along.neg() }, .{ across.sub(deep), across.add(deep), s.along } }) |wall| {
        b.flatUvTri(.{ low.add(wall[0]), low.add(wall[1]), high.add(wall[1]) }, .{ rgb(shade, 1), rgb(shade, 1), rgb(light, 1) }, wall[2], .{ .{ 0, sawn }, .{ 0, sawn + 0.17 * grain_scale }, .{ tall, sawn + 0.17 * grain_scale } });
        b.flatUvTri(.{ low.add(wall[0]), high.add(wall[1]), high.add(wall[0]) }, .{ rgb(shade, 1), rgb(light, 1), rgb(light, 1) }, wall[2], .{ .{ 0, sawn }, .{ tall, sawn + 0.17 * grain_scale }, .{ tall, sawn } });
    }

    if (settings.map_detail >= 1) {
        b.style.color = rgb(light, 0.67);
        b.quad(low.sub(across).add(deep), low.add(across).add(deep), high.add(across).add(deep), high.sub(across).add(deep), s.out);
    }
    b.style.color = rgb(light, 1.21);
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
        const face: [3]f32 = if (k == 0) .{ 72, 68, 62 } else .{ 86, 82, 75 };
        const low = rgb(face, 0.76 + 7 * slack);
        const high = rgb(face, 1.06 + 7 * slack);
        const sawn = grainRow(a);
        const reach = c.sub(a).length() * grain_scale;
        const high_row = sawn + tall.y * grain_scale;

        b.shadedUvQuad(.{ a, c, c.add(tall), a.add(tall) }, @splat(here.out.neg()), .{ low, low, high, high }, here.out.neg(), .{ .{ 0, sawn }, .{ reach, sawn }, .{ reach, high_row }, .{ 0, high_row } });
        b.style.color = rgb(face, 1.29 + 7 * slack);
        b.quad(a.add(tall), c.add(tall), c.add(tall).add(lip), a.add(tall).add(lip), up);
        if (settings.map_detail >= 1) {
            const pin = a.add(tall.scale(0.52)).sub(here.out.scale(0.008));
            const w = here.along.scale(0.024);
            const h = up.scale(0.023);
            b.style = .{ .color = .{ 43, 38, 32 }, .layer = 3 };
            b.quad(pin.sub(w), pin.add(h), pin.add(w), pin.sub(h), here.out.neg());
            b.style = .{ .color = low, .layer = timber_layer };
        }
        if (settings.map_detail == 2) {
            b.quad(a, c, c.add(lip), a.add(lip), up.neg());
            b.quad(a.add(lip), c.add(lip), c.add(lip).add(tall), a.add(lip).add(tall), here.out);
        }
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

    const place = @as(f32, @floatFromInt(i)) * route.spacing;

    if (side < 0 and place > 902 and place < 994) return false;

    const kind = dress.roadside(place, side) orelse return false;

    if (kind != .rubble) return false;

    var roll = rollAt(i, side);

    cluster(.{ .found = found }, Spot.of(route, i, side, 3.2 + 0.8 * roll.next() + 4.2 * std.math.pow(f32, roll.next(), 3)), &roll);

    return found.n > 0;
}

pub const Crag = struct { at: f32, ahead: f32 = 0, off: f32, rx: f32, rz: f32, h: f32, sides: u8 = 18, seed: f32 = 0, firs: u8 = 0, lookout: bool = false };

pub const crags = [_]Crag{
    .{ .at = 470, .ahead = 126, .off = 17, .rx = 20, .rz = 23, .h = 48, .sides = 24, .seed = 1, .firs = 5 },
    .{ .at = 470, .ahead = 108, .off = 44, .rx = 20, .rz = 15, .h = 19, .sides = 18, .seed = 2, .firs = 3 },
    .{ .at = 880, .ahead = 88, .off = 6, .rx = 17, .rz = 18, .h = 32, .sides = 22, .seed = 4, .firs = 3, .lookout = true },
    .{ .at = 880, .ahead = 86, .off = 36, .rx = 17, .rz = 12, .h = 13, .sides = 16, .seed = 5, .firs = 3 },
    .{ .at = 1150, .ahead = 96, .off = -10, .rx = 18, .rz = 17, .h = 36, .sides = 20, .seed = 6, .firs = 3 },
    .{ .at = 1150, .ahead = 104, .off = 22, .rx = 15, .rz = 12, .h = 13, .sides = 16, .seed = 7, .firs = 2 },
    .{ .at = 1480, .ahead = 84, .off = 18, .rx = 20, .rz = 18, .h = 42, .sides = 22, .seed = 8, .firs = 4 },
    .{ .at = 1480, .ahead = 90, .off = -20, .rx = 17, .rz = 13, .h = 15, .sides = 18, .seed = 9, .firs = 3 },
    .{ .at = 2560, .ahead = 112, .off = 18, .rx = 18, .rz = 19, .h = 38, .sides = 22, .seed = 10, .firs = 4 },
    .{ .at = 2560, .ahead = 122, .off = 48, .rx = 18, .rz = 13, .h = 16, .sides = 16, .seed = 11, .firs = 3 },
    .{ .at = 3136, .ahead = 96, .off = 16, .rx = 20, .rz = 17, .h = 42, .sides = 22, .seed = 12, .firs = 4 },
    .{ .at = 3136, .ahead = 90, .off = 44, .rx = 18, .rz = 13, .h = 17, .sides = 16, .seed = 13, .firs = 3 },
    .{ .at = 1198, .off = -29, .rx = 17, .rz = 9, .h = 11, .sides = 24, .seed = 21, .firs = 1 },
    .{ .at = 1230, .off = -42, .rx = 19, .rz = 10, .h = 15, .sides = 26, .seed = 22, .firs = 2 },
    .{ .at = 1272, .off = -44, .rx = 20, .rz = 10, .h = 16, .sides = 26, .seed = 24, .firs = 2 },
    .{ .at = 1312, .off = -37, .rx = 17, .rz = 9, .h = 12, .sides = 24, .seed = 26, .firs = 1 },
};

const Cut = struct { from: f32, to: f32, side: f32, gap: f32, low: f32, high: f32 };

const defiles = [_]Cut{
    .{ .from = 404, .to = 604, .side = 1, .gap = 4.0, .low = 5, .high = 10.5 },
    .{ .from = 1352, .to = 1462, .side = -1, .gap = 4.2, .low = 3.5, .high = 7.5 },
    .{ .from = 1760, .to = 1838, .side = 1, .gap = 4.2, .low = 6, .high = 12 },
    .{ .from = 2392, .to = 2502, .side = 1, .gap = 4.0, .low = 7, .high = 14 },
    .{ .from = 3040, .to = 3130, .side = 1, .gap = 4.2, .low = 6, .high = 13 },
};

pub fn cragCount() usize {
    var n: usize = crags.len;

    for (defiles) |c| n += @intFromFloat((c.to - c.from) / 10);

    return n;
}

pub const Seat = struct { mid: Vec3, along: Vec3, out: Vec3, crag: Crag };

pub fn cragSeat(route: *const Route, index: usize) Seat {
    var c: Crag = undefined;

    if (index < crags.len) {
        c = crags[index];
    } else {
        var k = index - crags.len;

        for (defiles) |cut| {
            const n: usize = @intFromFloat((cut.to - cut.from) / 10);

            if (k >= n) {
                k -= n;
                continue;
            }

            const at = cut.from + 10 * @as(f32, @floatFromInt(k)) + 5;
            const swell = t.smooth(0.30, 0.62, t.fbm(at * 0.043, cut.from));
            const fade = t.smooth(cut.from - 4, cut.from + 24, at) * t.smooth(cut.to + 4, cut.to - 24, at);
            const deep = 4.2 + 1.8 * t.fbm(at * 0.11 + 9, 4);

            c = .{ .at = at, .off = cut.side * (8.6 + cut.gap + deep * 0.92), .rx = 7.4, .rz = deep, .h = std.math.lerp(cut.low, cut.high, swell) * (0.45 + 0.55 * fade), .sides = 13, .seed = at * 0.37, .firs = if (k % 3 == 1) 1 else 0 };
            break;
        }
    }

    const s = Spot.of(route, @intFromFloat(c.at / route.spacing), 1, 0);
    const here = route.samples[@intFromFloat(c.at / route.spacing)];

    return .{ .mid = vec(here.x + s.along.x * c.ahead + s.out.x * c.off, 0, here.z + s.along.z * c.ahead + s.out.z * c.off), .along = s.along, .out = s.out, .crag = c };
}

pub fn cragTop(seat: Seat) f32 {
    const p = cragPost(seat, 0);

    return p.foot + p.h;
}

fn cragFoot(seat: Seat) f32 {
    var low = t.height(seat.mid.x, seat.mid.z);

    for (0..8) |k| {
        const a = std.math.tau * @as(f32, @floatFromInt(k)) / 8;
        const p = seat.mid.add(seat.along.scale(@cos(a) * seat.crag.rx)).add(seat.out.scale(@sin(a) * seat.crag.rz));

        low = @min(low, t.height(p.x, p.z));
    }

    return low;
}

const cliff: Tones = .{ .foot = .{ 26, 26, 24 }, .body = .{ 68, 66, 61 }, .crest = .{ 108, 103, 94 }, .moss = .{ 30, 36, 18 } };

pub const lanterns = [_][2]f32{
    .{ 34, 1 },    .{ 196, -1 },  .{ 252, 1 },   .{ 252, -1 },  .{ 396, 1 },   .{ 690, 1 },   .{ 786, -1 }, .{ 884, 1 },
    .{ 1170, -1 }, .{ 1476, -1 }, .{ 1856, -1 }, .{ 2204, 1 },  .{ 2204, -1 }, .{ 2388, -1 }, .{ 2560, 1 }, .{ 2726, -1 },
    .{ 2896, 1 },  .{ 3034, 1 },  .{ 3144, 1 },  .{ 3310, -1 },
};

pub fn lanternHead(route: *const Route, k: usize) Vec3 {
    const s = Spot.of(route, @intFromFloat(lanterns[k][0] / route.spacing), lanterns[k][1], 2.6);

    return s.at.add(s.out.scale(-0.95)).add(up.scale(4.55));
}

fn lantern(b: *Builder, route: *const Route, k: usize) void {
    const s = Spot.of(route, @intFromFloat(lanterns[k][0] / route.spacing), lanterns[k][1], 2.6);
    const top = s.at.add(up.scale(5.1));
    const head = lanternHead(route, k);
    const basis: mesh.Basis = .{ .x = s.along, .y = up, .z = s.out };

    b.style = .{ .color = .{ 74, 60, 46 }, .layer = timber_layer };
    b.box(s.at.add(up.scale(2.4)), basis, vec(0.11, 2.75, 0.11));
    b.box(top.add(s.out.scale(-0.5)), basis, vec(0.07, 0.08, 0.72));
    b.style = .{ .color = .{ 34, 35, 34 }, .layer = 15 };
    b.box(head.add(up.scale(0.24)), basis, vec(0.26, 0.05, 0.26));
    b.box(head.add(up.scale(-0.22)), basis, vec(0.16, 0.03, 0.16));
    b.style = .{ .color = if (shared.maps.forest_race.night) .{ 255, 214, 142 } else .{ 176, 168, 146 }, .layer = 15, .glow = if (shared.maps.forest_race.night) 120 else 0 };
    b.box(head, basis, vec(0.13, 0.19, 0.13));
}

const Post = struct { mid: Vec3, foot: f32, x: Vec3, z: Vec3, rx: f32, rz: f32, h: f32, seed: f32, lean: Vec3, dip: [2]f32, taper: f32, dark: f32, calm: bool = false };

const faces = 7;
const tiers = 8;

const Shard = struct {
    angle: [faces]f32,
    reach: [faces]f32,
    cut: f32,
    steep: f32,
    keep: f32,
    size: f32,

    fn of(p: Post) Shard {
        var self: Shard = undefined;

        for (&self.angle, &self.reach, 0..) |*angle, *reach, i| {
            const k: f32 = @floatFromInt(i);

            angle.* = std.math.tau * (k + 0.62 * (hash(p.seed + k * 1.9, 21) - 0.5)) / faces;
            reach.* = @min(1.32, 1 / @max(@abs(@cos(angle.*)), @abs(@sin(angle.*)))) * (0.80 + 0.34 * hash(p.seed + k * 2.7, 22));
        }

        self.cut = std.math.tau * hash(p.seed, 23);
        self.steep = if (p.calm) 0 else 0.75 + 0.9 * hash(p.seed, 24);
        self.keep = if (p.calm) 0 else 0.10 + 0.42 * hash(p.seed, 25);
        self.size = @min(p.rx, p.rz);

        return self;
    }

    fn at(self: Shard, p: Post, i: usize, r: f32, y: f32) Vec3 {
        const flat = p.mid.add(p.x.scale(@cos(self.angle[i]) * p.rx * self.reach[i] * r)).add(p.z.scale(@sin(self.angle[i]) * p.rz * self.reach[i] * r)).add(p.lean.scale(@max(0, y - p.foot)));

        return vec(flat.x, y, flat.z);
    }

    fn roof(self: Shard, p: Post, i: usize, r: f32) f32 {
        if (p.calm) return p.foot + p.h;

        const u = @cos(self.angle[i]) * self.reach[i] * r;
        const w = @sin(self.angle[i]) * self.reach[i] * r;
        const slab_cut = p.dip[0] * u * p.rx + p.dip[1] * w * p.rz;
        const joint = self.size * (self.keep - self.steep * (@cos(self.cut) * u + @sin(self.cut) * w));

        return p.foot + @max(p.h * 0.45, p.h + @min(slab_cut, joint) + 0.10 * self.size * (hash(p.seed + @as(f32, @floatFromInt(i)) * 5.1, 26) - 0.5));
    }
};

fn slate(b: *Builder, p: [3]Vec3, tone: [3]f32, out: Vec3) void {
    var n = p[1].sub(p[0]).cross(p[2].sub(p[0]));

    if (n.length() < 1e-5) return;

    n = n.normalize();

    const flip = n.dot(out) < 0;
    const face = if (flip) n.neg() else n;
    const grey = [3]f32{ 70, 69, 66 };
    const c = [3]palette.Rgb{ rgb(grey, tone[0]), rgb(grey, tone[1]), rgb(grey, tone[2]) };

    if (flip) b.woundTri(.{ p[0], p[2], p[1] }, @splat(face), .{ c[0], c[2], c[1] }) else b.woundTri(p, @splat(face), c);
}

fn perch(p: Post) Vec3 {
    const shard: Shard = .of(p);
    const count = postRows(p);
    const level: f32 = @floatFromInt(count - 1);
    var peak = vec(0, 0, 0);

    for (0..faces) |i| {
        const side: f32 = @floatFromInt(i);
        const r = p.taper * (1 + 0.40 * (hash(p.seed + side * 3.7 + level * 8.3, 27) - 0.5));

        peak = peak.add(shard.at(p, i, r, shard.roof(p, i, r)).scale(1.0 / @as(f32, faces)));
    }

    peak.y += 0.06 * shard.size - 0.48;

    return peak;
}

fn postRows(p: Post) usize {
    return @intFromFloat(std.math.clamp(2.4 + p.h / 3.6, 4, tiers));
}

fn drawPost(b: *Builder, p: Post) void {
    const shard: Shard = .of(p);
    const count = postRows(p);
    const steps: f32 = @floatFromInt(count - 1);
    var rows: [tiers][faces]Vec3 = undefined;

    b.style = .{ .layer = rock_layer };

    for (rows[0..count], 0..) |*row, k| {
        const level: f32 = @floatFromInt(k);
        const inside = k > 0 and k < count - 1;
        const v = (level + @as(f32, if (inside) 0.5 * (hash(p.seed + level * 6.1, 29) - 0.5) else 0)) / steps;

        for (row, 0..) |*corner, i| {
            const side: f32 = @floatFromInt(i);
            const uneven: f32 = if (k == 0) 0 else 0.40 * (hash(p.seed + side * 3.7 + level * 8.3, 27) - 0.5);
            const shift: f32 = if (!inside) 0 else 0.66 / steps * (hash(p.seed + side * 2.3 + level * 5.9, 28) - 0.5);
            const r = std.math.lerp(1.06, p.taper, v) * (1 + uneven);

            corner.* = shard.at(p, i, r, p.foot + (shard.roof(p, i, r) - p.foot) * std.math.clamp(v + shift, 0, 1));
            if (k == 0) corner.y = @min(corner.y, t.height(corner.x, corner.z) - 0.42);
        }
    }

    for (0..count - 1) |k| {
        const level: f32 = @floatFromInt(k);

        for (0..faces) |i| {
            const j = (i + 1) % faces;
            const side: f32 = @floatFromInt(i);
            const half = (shard.angle[i] + shard.angle[j] + @as(f32, if (j == 0) std.math.tau else 0)) * 0.5;
            const out = p.x.scale(@cos(half) / p.rx).add(p.z.scale(@sin(half) / p.rz)).normalize();
            const cleft = t.smooth(0.55, 0.95, @abs(out.dot(p.x)));
            const tint = (0.90 + 0.20 * hash(p.seed + side * 2.9, level + 31)) * (1 - p.dark * cleft);
            const low: f32 = tint * @as(f32, if (k == 0) 0.42 else 1);
            const q = [4]Vec3{ rows[k][i], rows[k][j], rows[k + 1][j], rows[k + 1][i] };

            if (hash(p.seed + side * 4.4 + level, 32) > 0.5) {
                slate(b, .{ q[0], q[1], q[2] }, .{ low, low, tint }, out);
                slate(b, .{ q[0], q[2], q[3] }, .{ low, tint, tint }, out);
            } else {
                slate(b, .{ q[0], q[1], q[3] }, .{ low, low, tint }, out);
                slate(b, .{ q[1], q[2], q[3] }, .{ low, tint, tint }, out);
            }
        }
    }

    const top = rows[count - 1];
    var peak = vec(0, 0, 0);

    for (top) |corner| peak = peak.add(corner.scale(1.0 / @as(f32, faces)));

    if (!p.calm) peak.y += 0.06 * shard.size;

    for (0..faces) |i| slate(b, .{ top[i], top[(i + 1) % faces], peak }, .{ 1.30, 1.30, 1.22 }, up);
}

fn turned(x: Vec3, z: Vec3, a: f32) [2]Vec3 {
    return .{ x.scale(@cos(a)).add(z.scale(@sin(a))), z.scale(@cos(a)).sub(x.scale(@sin(a))) };
}

fn drawBlock(b: *Builder, at: Vec3, size: f32, seed: f32) void {
    const yaw = std.math.tau * hash(seed, 1);
    const x = vec(@cos(yaw), 0, @sin(yaw));
    const z = vec(-@sin(yaw), 0, @cos(yaw));
    const deep = 0.68 + 0.32 * hash(seed, 4);
    const tall = 0.30 + 0.24 * hash(seed, 3);
    const tip = 0.10 + 0.20 * hash(seed, 2);
    const shift = 0.30 * (hash(seed, 6) - 0.5);
    var foot: [6]Vec3 = undefined;
    var crown: [4]Vec3 = undefined;
    var turn: [10]f32 = undefined;

    for (&foot, turn[0..6], 0..) |*corner, *angle, i| {
        const k: f32 = @floatFromInt(i);
        const r = size * (1.02 + 0.34 * hash(seed + k * 3.3, 5));

        angle.* = (k + 0.60 * (hash(seed + k * 2.1, 7) - 0.5)) / 6;
        corner.* = at.add(x.scale(@cos(std.math.tau * angle.*) * r)).add(z.scale(@sin(std.math.tau * angle.*) * r * deep));
        corner.y = at.y - 0.85 * size;
    }

    for (&crown, turn[6..], 0..) |*corner, *angle, i| {
        const k: f32 = @floatFromInt(i);
        const r = size * (0.62 + 0.34 * hash(seed + k * 4.7, 8));

        angle.* = (k + 0.35 + 0.55 * (hash(seed + k * 1.7, 9) - 0.5)) / 4;

        const along = @cos(std.math.tau * angle.*);

        corner.* = at.add(x.scale(along * r + shift * size)).add(z.scale(@sin(std.math.tau * angle.*) * r * deep));
        corner.y = at.y + size * (tall - tip * along + 0.30 * (hash(seed + k * 5.9, 10) - 0.5));
    }

    const middle = at.add(x.scale(shift * size * 0.5));
    const low = 0.34;
    const high = 1.02 + 0.18 * hash(seed, 12);
    var i: usize = 0;
    var j: usize = 0;

    while (i < 6 or j < 4) {
        const near = foot[i % 6];
        const top = crown[j % 4];
        const next_foot: f32 = if (i < 6) turn[(i + 1) % 6] + @as(f32, if (i == 5) 1 else 0) else 9;
        const next_crown: f32 = if (j < 4) turn[6 + (j + 1) % 4] + @as(f32, if (j == 3) 1 else 0) else 9;

        if (next_foot < next_crown) {
            const far = foot[(i + 1) % 6];

            slate(b, .{ near, far, top }, .{ low, low, high }, near.add(far).scale(0.5).sub(middle));
            i += 1;
        } else {
            const far = crown[(j + 1) % 4];

            slate(b, .{ near, far, top }, .{ low, high, high }, top.add(far).scale(0.5).sub(middle));
            j += 1;
        }
    }

    const ridge: usize = if (@abs(crown[0].y - crown[2].y) < @abs(crown[1].y - crown[3].y)) 0 else 1;

    for ([_]usize{ ridge, ridge + 2 }) |k| slate(b, .{ crown[k % 4], crown[(k + 1) % 4], crown[(k + 2) % 4] }, .{ high, high, high }, up);
}

fn drawScree(b: *Builder, foot: Vec3, x: Vec3, z: Vec3, wide: f32, deep: f32, high: f32, seed: f32) void {
    const n = 8;
    const count: usize = @intFromFloat(std.math.clamp(wide * 2.4, 10, 18));
    const top = vec(foot.x, foot.y + high * 0.55, foot.z);
    var rim: [n]Vec3 = undefined;

    for (&rim, 0..) |*low, i| {
        const k: f32 = @floatFromInt(i);
        const a = std.math.tau * k / n;
        const r = 0.62 + 0.20 * hash(seed + k, 7);

        low.* = foot.add(x.scale(@cos(a) * wide * r)).add(z.scale(@sin(a) * deep * r));
        low.y = t.height(low.x, low.z) - 0.12;
    }

    b.style = .{ .layer = rock_layer };

    for (0..n) |i| slate(b, .{ rim[i], rim[(i + 1) % n], top }, .{ 0.22, 0.22, 0.30 }, up);

    for (0..count) |i| {
        const k: f32 = @floatFromInt(i);
        const a = std.math.tau * (k * 0.618 + 0.3 * hash(seed + k * 2.1, 11));
        const r = 0.18 + 0.86 * @sqrt((k + 0.5) / @as(f32, @floatFromInt(count)));
        const size = @min(1.35, 0.28 + (0.42 + 0.10 * wide) * (1.15 - 0.6 * r) * std.math.pow(f32, hash(seed + k * 4.9, 15), 1.6) * 1.5);
        const at = foot.add(x.scale(@cos(a) * wide * r)).add(z.scale(@sin(a) * deep * r));

        if (t.roadDistance(at.x, at.z) < 8.6 + 1.55 * size) continue;

        drawBlock(b, vec(at.x, @max(t.height(at.x, at.z), foot.y + high * 0.62 * (1 - r)) + size * 0.20, at.z), size, seed + k * 7.9);
    }
}

fn within(at: Vec3, x0: f32, z0: f32, x1: f32, z1: f32) bool {
    return at.x >= x0 and at.x < x1 and at.z >= z0 and at.z < z1;
}

const Face = struct { post: Post, foot: Vec3, along: Vec3, out: Vec3, tall: f32, kind: f32 };

const Walk = struct {
    route: *const Route,
    cut: Cut,
    line: f32,
    at: f32,
    n: f32 = 0,

    fn of(route: *const Route, cut: Cut, row: usize) Walk {
        const line: f32 = @floatFromInt(row);

        return .{ .route = route, .cut = cut, .line = line, .at = cut.from + 2.3 * line };
    }

    fn next(self: *Walk, area: ?[4]f32) ?Face {
        while (self.at < self.cut.to) {
            if (self.step(area)) |face| return face;
        }

        return null;
    }

    fn step(self: *Walk, area: ?[4]f32) ?Face {
        const cut = self.cut;

        const samples = self.route.samples;
        const line = self.line;
        const seed = cut.from * 0.37 + self.n * 4.13 + line * 57;
        const kind = hash(seed, 1);
        const rx: f32 = if (kind > 0.55) 4.6 + 4.6 * hash(seed, 11) else if (kind > 0.22) 2.4 + 1.6 * hash(seed, 11) else 1.3 + 0.7 * hash(seed, 11);
        const rz = @min(5.4, 1.8 + rx * (0.40 + 0.30 * hash(seed, 2)));
        const place = self.at + rx * 0.8;

        self.at += rx * (0.95 + 0.45 * hash(seed, 3));
        self.n += 1;

        const i: usize = @intFromFloat(std.math.clamp(place / self.route.spacing, 0, @as(f32, @floatFromInt(samples.len - 1))));
        const s = Spot.of(self.route, i, cut.side, 0);
        const taper = t.smooth(cut.from - 2, cut.from + 30, place) * t.smooth(cut.to + 2, cut.to - 30, place);
        const near = 8.6 + cut.gap + 2.4 * (1 - taper) + 1.9 * hash(seed, 5) + 4.0 * line;
        const mid = vec(samples[i].x + s.out.x * (near + rz * 1.1), 0, samples[i].z + s.out.z * (near + rz * 1.1));
        if (area) |a| {
            if (!within(mid, a[0], a[1], a[2], a[3])) return null;
        }

        const swell = t.smooth(0.30, 0.62, t.fbm(place * 0.043, cut.from));
        const wave = t.fbm(place * 0.09 + line * 9, cut.from + 4);
        const tall = std.math.lerp(cut.low, cut.high, swell) * (0.14 + 0.86 * taper) * (0.45 + 0.95 * wave + 0.30 * (hash(seed, 4) - 0.5)) * (1 + 0.30 * line);
        const front = @min(t.height(mid.x, mid.z), t.height(mid.x - s.out.x * rz, mid.z - s.out.z * rz));
        const axes = turned(s.along, s.out, 0.30 + 0.24 * (hash(seed, 6) - 0.5));
        const lean = s.along.scale(0.20 + 0.07 * (hash(seed, 9) - 0.5)).add(s.out.scale(0.10 + 0.06 * hash(seed, 8)));
        const dip = [2]f32{ -0.42 + 0.26 * (hash(seed, 7) - 0.5), 0.30 + 0.20 * (hash(seed, 10) - 0.5) };

        return .{
            .post = .{ .mid = mid, .foot = front - 1.2, .x = axes[0], .z = axes[1], .rx = rx, .rz = rz, .h = tall + 1.2, .seed = seed, .lean = lean, .dip = dip, .taper = 0.58 + 0.20 * hash(seed, 12), .dark = 0.6 },
            .foot = vec(samples[i].x + s.out.x * (near - 0.4), 0, samples[i].z + s.out.z * (near - 0.4)),
            .along = s.along,
            .out = s.out,
            .tall = tall,
            .kind = kind,
        };
    }
};

fn drawWall(b: *Builder, route: *const Route, cut: Cut, x0: f32, z0: f32, x1: f32, z1: f32) void {
    for (0..3) |row| {
        var walk: Walk = .of(route, cut, row);

        while (walk.next(.{ x0, z0, x1, z1 })) |face| {
            const p = face.post;

            drawPost(b, p);

            if (row == 0 and face.kind > 0.22) drawScree(b, grounded(face.foot.x, face.foot.z, 0), face.along, face.out, p.rx * 1.15, @min(cut.gap - 1.0, 2.9), @min(0.9 + 0.22 * p.rx, face.tall * 0.4), p.seed);
        }
    }
}

pub fn ledges(route: *const Route, out: []Vec3) []Vec3 {
    var n: usize = 0;

    for (defiles) |cut| for (0..2) |row| {
        var walk: Walk = .of(route, cut, row);

        while (walk.next(null)) |face| {
            const p = face.post;

            if (face.kind < 0.45 or face.tall < 3 or n == out.len) continue;

            out[n] = perch(p);
            n += 1;
        }
    };

    return out[0..n];
}

fn cragPosts(seat: Seat) usize {
    return @intFromFloat(std.math.clamp(seat.crag.rx * seat.crag.rz / 14, 8, 13));
}

fn fits(p: Post) bool {
    return @min(p.rx, p.rz) > 1.2;
}

fn cragPost(seat: Seat, i: usize) Post {
    const c = seat.crag;
    const foot = cragFoot(seat);
    const count = cragPosts(seat);
    const k: f32 = @floatFromInt(i);
    const seed = c.seed * 17.3 + k * 5.7;
    const a = k * 2.399963 + c.seed;
    const calm = c.lookout and i == 0;
    const far: f32 = if (i == 0) 0 else 0.16 + 0.70 * @sqrt(k / @as(f32, @floatFromInt(count - 1)));
    const wide: f32 = if (i == 0) 0.62 else 0.34 + 0.20 * hash(seed, 1);
    const full: f32 = if (i == 0) 1 else @max(0.16, (1.10 - 1.05 * far) * (0.74 + 0.34 * hash(seed, 2)));
    const push = seat.along.scale(@cos(a) * c.rx).add(seat.out.scale(@sin(a) * c.rz));
    const mid = seat.mid.add(push.scale(far));
    const room = (t.roadDistance(mid.x, mid.z) - 9.5) / (@max(c.rx, c.rz) * wide * 1.35);
    const fit = std.math.clamp(room, 0, 1);
    const high = full * (0.35 + 0.65 * fit);
    const base = @min(t.height(mid.x, mid.z), foot + c.h * 0.5) - 1.8;
    const axes = turned(seat.along, seat.out, 0.30 + 0.30 * (hash(seed, 3) - 0.5));
    const slant: Vec3 = if (c.lookout) vec(0, 0, 0) else seat.along.scale(0.20).add(seat.out.scale(0.05));

    return .{
        .mid = vec(mid.x, 0, mid.z),
        .foot = base,
        .x = axes[0],
        .z = axes[1],
        .rx = c.rx * wide * fit,
        .rz = c.rz * wide * fit,
        .h = @max(foot + c.h * high - base, 3),
        .seed = seed,
        .lean = slant.sub(push.scale(far * 0.42 / @max(c.h, 6))),
        .dip = .{ -0.5 + 0.3 * (hash(seed, 7) - 0.5), 0.34 },
        .taper = if (calm) 0.62 else if (i == 0) 0.26 else 0.46,
        .dark = 0.4,
        .calm = calm,
    };
}

pub fn cragPerch(seat: Seat, i: usize) ?Vec3 {
    if (seat.crag.sides == 13) {
        const far = seat.mid.add(seat.out.scale(if (seat.crag.off > 0) 13 else -13));

        return vec(far.x, t.height(far.x, far.z) - 0.4, far.z);
    }

    const count = cragPosts(seat);

    for (i + 1..i + 1 + count) |k| {
        const p = cragPost(seat, k % count);

        if (!fits(p)) continue;

        return perch(p);
    }

    return null;
}

fn drawCrag(b: *Builder, seat: Seat) void {
    for (0..cragPosts(seat)) |i| {
        const p = cragPost(seat, i);

        if (fits(p)) drawPost(b, p);
    }

    for (0..6) |i| {
        const k: f32 = @floatFromInt(i);
        const a = std.math.tau * (k + 0.5 * hash(seat.crag.seed + k, 19)) / 6;
        const at = seat.mid.add(seat.along.scale(@cos(a) * seat.crag.rx * 0.86)).add(seat.out.scale(@sin(a) * seat.crag.rz * 0.86));

        if (t.roadDistance(at.x, at.z) < 9 + 0.55 * @max(seat.crag.rx, seat.crag.rz)) continue;

        drawScree(b, grounded(at.x, at.z, 0), seat.along, seat.out, seat.crag.rx * 0.46, seat.crag.rz * 0.46, 1.0 + 0.05 * seat.crag.h, seat.crag.seed * 3 + k * 5.1);
    }
}

fn hash(a: f32, c: f32) f32 {
    const v = @sin(a * 12.9898 + c * 78.233) * 43758.547;

    return v - @floor(v);
}

const Bed = struct { mid: Vec3, out: Vec3, half: f32, y: f32 };

fn bed(route: *const Route, i: usize) ?Bed {
    const c = raceside.creek(@as(f32, @floatFromInt(i)) * route.spacing) orelse return null;
    const s = Spot.of(route, i, -1, 0);
    const here = route.samples[i];
    const p = vec(here.x + s.out.x * c.off, 0, here.z + s.out.z * c.off);
    var y: f32 = 0;

    for ([_]f32{ -5, 0, 5 }) |k| {
        var top: f32 = -1e6;

        for ([_]f32{ -0.7, 0, 0.7 }) |u| {
            const q = p.add(s.along.scale(k)).add(s.out.scale(u * c.half));

            top = @max(top, t.height(q.x, q.z));
        }

        y += top / 3;
    }

    return .{ .mid = p, .out = s.out, .half = @max(c.half, 0.1), .y = y + 0.07 };
}

fn stream(b: *Builder, route: *const Route, i: usize) void {
    const from = bed(route, i) orelse return;
    const to = bed(route, i + 1) orelse return;
    const across = 9;
    const steps = 4;
    var points: [steps + 1][across + 1]Vec3 = undefined;
    var colors: [steps + 1][across + 1]palette.Rgb = undefined;
    var normals: [steps + 1][across + 1]Vec3 = undefined;

    for (0..steps + 1) |r| {
        const k = @as(f32, @floatFromInt(r)) / steps;
        const run = (@as(f32, @floatFromInt(i)) + k) * route.spacing;

        for (0..across + 1) |c| {
            const u = @as(f32, @floatFromInt(c)) / across * 2 - 1;
            const a = from.mid.add(from.out.scale(from.half * u));
            const z = to.mid.add(to.out.scale(to.half * u));
            const swirl = t.fbm(run * 0.42 + 0.7 * @sin(u * 5), u * 3.1 + 11);
            const thread = t.fbm(run * 1.1 - 40, u * 6.5 + 0.9 * @sin(run * 0.6));
            const foam = t.smooth(0.50, 0.68, swirl * 0.55 + thread * 0.45 + 0.05 * @abs(u));
            const deep = blend(.{ 44, 62, 62 }, .{ 88, 106, 104 }, t.smooth(0.3, 0.6, swirl));

            points[r][c] = a.add(z.sub(a).scale(k));
            points[r][c].y = std.math.lerp(from.y, to.y, k) + 0.07 * (thread - 0.5) - 0.05 * u * u;
            colors[r][c] = rgb(blend(deep, .{ 187, 206, 210 }, foam), 1);
            normals[r][c] = vec((swirl - 0.5) * 0.9, 1, (thread - 0.5) * 0.9).normalize();
        }
    }

    b.style = .{ .layer = 10 };

    for (0..steps) |r| {
        for (0..across) |c| {
            b.shadedQuad(
                .{ points[r][c], points[r + 1][c], points[r + 1][c + 1], points[r][c + 1] },
                .{ normals[r][c], normals[r + 1][c], normals[r + 1][c + 1], normals[r][c + 1] },
                .{ colors[r][c], colors[r + 1][c], colors[r + 1][c + 1], colors[r][c + 1] },
                up,
            );
        }
    }
}

pub fn build(b: *Builder, route: *const Route, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const samples = route.samples;

    if (raceside.rich()) {
        for (defiles) |cut| drawWall(b, route, cut, x0, z0, x1, z1);

        for (lanterns, 0..) |spot, k| {
            const key = samples[@intFromFloat(spot[0] / route.spacing)];

            if (key.x >= x0 and key.x < x1 and key.z >= z0 and key.z < z1) lantern(b, route, k);
        }

        for (0..crags.len) |k| {
            const seat = cragSeat(route, k);

            if (seat.mid.x >= x0 and seat.mid.x < x1 and seat.mid.z >= z0 and seat.mid.z < z1) drawCrag(b, seat);
        }
    }

    for (samples, 0..) |sample, i| {
        if (sample.x < x0 or sample.x >= x1 or sample.z < z0 or sample.z >= z1) continue;
        if (sample.zone == .open or sample.zone == .cut) continue;

        const paddock = i < 34 or i + 27 >= samples.len or sample.zone == .town;
        const at = @as(f32, @floatFromInt(i)) * route.spacing;

        if (raceside.rich()) stream(b, route, i);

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
                    if (raceside.rich()) continue;

                    var roll = rollAt(i, side);

                    cluster(.{ .b = b }, Spot.of(route, i, side, 3.2 + 0.8 * roll.next() + 4.2 * std.math.pow(f32, roll.next(), 3)), &roll);
                },
            }
        }
    }

    b.style = .{};
}
