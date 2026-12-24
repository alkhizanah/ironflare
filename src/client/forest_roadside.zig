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
const canvas_layer: u8 = 23;
const plank_layer: u8 = 17;
const sheet_layer: u8 = 19;
const glass_layer: u8 = 15;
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

fn board(b: *Builder, from: Vec3, to: Vec3, foot: f32, head: f32, low: [3]f32, high: [3]f32, facing: Vec3) void {
    const a = vec(from.x, from.y + foot, from.z);
    const c = vec(to.x, to.y + foot, to.z);
    const d = vec(to.x, to.y + head, to.z);
    const e = vec(from.x, from.y + head, from.z);

    b.flatBlend(.{ a, c, d }, .{ rgb(low, 1), rgb(low, 1), rgb(high, 1) }, facing);
    b.flatBlend(.{ a, d, e }, .{ rgb(low, 1), rgb(high, 1), rgb(high, 1) }, facing);
}

fn picket(b: *Builder, route: *const Route, index: usize, side: f32, gap: f32) void {
    const here = Spot.of(route, index, side, gap);
    const next = Spot.of(route, index + 2, side, gap);

    if (!clear(here.at, 3.4, 0.74) or !clear(next.at, 3.4, 0.74)) return;

    const slats = 11;
    const run = next.at.sub(here.at);
    const front = here.out.neg();
    const step = vec(run.x, 0, run.z).normalize();
    const shade: [3]f32 = .{ 39, 30, 21 };

    b.style = .{ .layer = timber_layer };

    for ([_]f32{ 0.34, 0.86 }) |lift| {
        const inward = here.out.scale(0.03);

        board(b, here.at.add(inward), next.at.add(inward), lift, lift + 0.11, .{ 52, 37, 24 }, .{ 70, 50, 32 }, front);
    }

    for (0..slats) |k| {
        const s = @as(f32, @floatFromInt(k)) / slats;
        const draw = t.fbm(here.at.x * 1.3 + s * 23.7, here.at.z * 1.7 - s * 11.3) - 0.47;
        const thick: f32 = if (k == 0) 0.115 else 0.085;
        const tall: f32 = (if (k == 0) @as(f32, 1.36) else 1.22) + draw * 0.12;
        const foot = here.at.add(run.scale(s));
        const a = foot.sub(step.scale(thick));
        const c = foot.add(step.scale(thick));
        const tone = 1 + draw * 1.1;
        const light: [3]f32 = .{ 84 * tone, 69 * tone, 51 * tone };

        board(b, a, c, 0.02, tall - 0.12, shade, light, front);
        b.flatBlend(.{ a.add(.{ .y = tall - 0.12 }), c.add(.{ .y = tall - 0.12 }), foot.add(.{ .y = tall + 0.03 }) }, .{ rgb(light, 1), rgb(light, 1), rgb(light, 1.2) }, front);

        if (k % 2 == 0) board(b, a, a.add(here.out.scale(0.07)), 0.02, tall - 0.12, .{ 30, 21, 14 }, .{ 58 * tone, 44 * tone, 29 * tone }, step.neg());
    }
}

const Plan = struct {
    centre: Vec3,
    long: Vec3,
    front: Vec3,

    fn point(p: Plan, along: f32, toward: f32, y: f32) Vec3 {
        const q = p.centre.add(p.long.scale(along)).add(p.front.scale(toward));

        return vec(q.x, p.centre.y + y, q.z);
    }
};

fn pane(b: *Builder, origin: Vec3, across: Vec3, facing: Vec3, wide: f32, tall: f32, door: bool) void {
    const half = across.scale(wide / 2);
    const trim = across.scale(wide / 2 + 0.09);
    const rim = origin.add(facing.scale(0.03));
    const face = origin.add(facing.scale(0.05));

    b.style = .{ .layer = plank_layer };
    board(b, rim.sub(trim), rim.add(trim), -0.09, tall + 0.10, .{ 62, 44, 28 }, .{ 86, 62, 40 }, facing);

    if (door) {
        board(b, face.sub(half), face.add(half), 0, tall, .{ 48, 34, 23 }, .{ 78, 56, 37 }, facing);

        return;
    }

    b.style = .{ .layer = glass_layer };
    board(b, face.sub(half), face.add(half), 0, tall, .{ 24, 27, 28 }, .{ 78, 92, 98 }, facing);

    const bar = across.scale(0.03);

    b.style = .{ .layer = plank_layer };
    board(b, face.add(facing.scale(0.02)).sub(bar), face.add(facing.scale(0.02)).add(bar), 0, tall, .{ 72, 52, 33 }, .{ 96, 70, 45 }, facing);
}

fn plan(route: *const Route, hut: dress.Hut) ?struct { Plan, f32 } {
    const index: usize = @intFromFloat(@round(hut.at / route.spacing));
    const s = Spot.of(route, index % route.samples.len, hut.side, hut.gap);
    const c = @cos(hut.turn);
    const k = @sin(hut.turn);
    const long = s.along.scale(c).add(s.out.scale(k));
    var p: Plan = .{ .centre = s.at, .long = long, .front = s.out.neg().scale(c).add(s.along.scale(k)) };
    var low = s.at.y;
    var high = s.at.y;

    for ([_][2]f32{ .{ -3.3, -2.2 }, .{ 3.3, -2.2 }, .{ 3.3, 2.2 }, .{ -3.3, 2.2 } }) |corner| {
        const q = p.point(corner[0] * hut.size, corner[1] * hut.size, 0);
        const h = t.height(q.x, q.z);

        low = @min(low, h);
        high = @max(high, h);
    }

    if (high - low > 2.2) return null;

    p.centre.y = std.math.lerp(low, high, 0.7) + 0.06;

    return .{ p, low - p.centre.y - 0.2 };
}

fn cabin(b: *Builder, route: *const Route, hut: dress.Hut) void {
    const p, const base = plan(route, hut) orelse return;
    const x = 3.2 * hut.size;
    const z = 2.1 * hut.size;
    const eave = 2.35 * hut.size;
    const ridge = eave + 1.45 * hut.size;
    const tone = 1 + (t.fbm(p.centre.x * 0.9, p.centre.z * 0.9) - 0.47) * 0.7;
    const low: [3]f32 = .{ 60 * tone, 50 * tone, 36 * tone };
    const high: [3]f32 = .{ 116 * tone, 97 * tone, 66 * tone };

    b.style = .{ .layer = plank_layer };

    for ([_][2][2]f32{ .{ .{ -x, z }, .{ x, z } }, .{ .{ x, z }, .{ x, -z } }, .{ .{ -x, -z }, .{ -x, z } } }, [_]Vec3{ p.front, p.long, p.long.neg() }) |run, facing| board(b, p.point(run[0][0], run[0][1], 0), p.point(run[1][0], run[1][1], 0), base, eave, low, high, facing);

    for ([_]f32{ -1, 1 }) |end| b.flatBlend(.{ p.point(end * x, -z, eave), p.point(end * x, z, eave), p.point(end * x, 0, ridge) }, .{ rgb(high, 1), rgb(high, 1), rgb(high, 0.82) }, p.long.scale(end));

    const lap = 0.42 * hut.size;
    const drop = lap * (ridge - eave) / z;
    const far = x + 0.38;
    const sheet: [3]f32 = .{ 104 * tone, 89 * tone, 65 * tone };

    for ([_]f32{ 1, -1 }) |half| {
        const facing = p.front.scale(half * (ridge - eave)).add(up.scale(z)).normalize();
        const a = p.point(-far, half * (z + lap), eave - drop + 0.08);
        const c = p.point(far, half * (z + lap), eave - drop + 0.08);
        const d = p.point(far, 0, ridge + 0.08);
        const e = p.point(-far, 0, ridge + 0.08);

        b.style = .{ .layer = sheet_layer };
        b.flatBlend(.{ a, c, d }, .{ rgb(sheet, 0.82), rgb(sheet, 0.82), rgb(sheet, 1.12) }, facing);
        b.flatBlend(.{ a, d, e }, .{ rgb(sheet, 0.82), rgb(sheet, 1.12), rgb(sheet, 1.12) }, facing);
        b.style = .{ .layer = timber_layer };

        for ([_]f32{ -1, 1 }) |end| {
            const lower = p.point(end * far, half * (z + lap), eave - drop + 0.10);
            const upper = p.point(end * far, 0, ridge + 0.10);

            board(b, lower, upper, -0.17, 0, .{ 60, 42, 26 }, .{ 88, 63, 39 }, p.long.scale(end));
        }

        board(b, a, c, -0.15, 0.02, .{ 60, 42, 26 }, .{ 92, 66, 41 }, p.front.scale(half));
    }

    pane(b, p.point(-x * 0.55, z, 0.95 * hut.size), p.long, p.front, 1.05 * hut.size, 0.95 * hut.size, false);
    pane(b, p.point(x * 0.62, z, 0.95 * hut.size), p.long, p.front, 1.05 * hut.size, 0.95 * hut.size, false);
    pane(b, p.point(x * 0.08, z, 0.05), p.long, p.front, 0.95 * hut.size, 1.9 * hut.size, true);
    pane(b, p.point(-x, 0, 0.95 * hut.size), p.front, p.long.neg(), 1.0 * hut.size, 0.95 * hut.size, false);
}

fn tent(b: *Builder, route: *const Route, hut: dress.Hut) void {
    const p, const base = plan(route, hut) orelse return;
    const x = 2.7 * hut.size;
    const z = 1.9 * hut.size;
    const skirt = 0.7 * hut.size;
    const ridge = 2.35 * hut.size;
    const cloth: [3]f32 = .{ 122, 112, 88 };

    b.style = .{ .layer = canvas_layer };

    for ([_]f32{ 1, -1 }) |half| {
        const facing = p.front.scale(half * (ridge - skirt)).add(up.scale(z)).normalize();
        const a = p.point(-x, half * z, skirt);
        const c = p.point(x, half * z, skirt);
        const d = p.point(x, 0, ridge);
        const middle = p.point(0, 0, ridge - 0.12);
        const e = p.point(-x, 0, ridge);

        b.flatBlend(.{ a, c, middle }, .{ rgb(cloth, 0.78), rgb(cloth, 0.78), rgb(cloth, 1.08) }, facing);
        b.flatBlend(.{ a, middle, e }, .{ rgb(cloth, 0.78), rgb(cloth, 1.08), rgb(cloth, 1.16) }, facing);
        b.flatBlend(.{ c, d, middle }, .{ rgb(cloth, 0.78), rgb(cloth, 1.16), rgb(cloth, 1.08) }, facing);
        board(b, p.point(-x, half * z, 0), p.point(x, half * z, 0), base, skirt, .{ 56, 52, 40 }, .{ 92, 85, 66 }, p.front.scale(half));
    }

    const back = p.long.neg();

    board(b, p.point(-x, -z, 0), p.point(-x, z, 0), base, skirt, .{ 58, 53, 41 }, .{ 94, 87, 67 }, back);
    b.flatBlend(.{ p.point(-x, -z, skirt), p.point(-x, z, skirt), p.point(-x, 0, ridge) }, .{ rgb(cloth, 0.8), rgb(cloth, 0.8), rgb(cloth, 1) }, back);
    b.flatBlend(.{ p.point(-x - 0.03, -0.62 * hut.size, base), p.point(-x - 0.03, 0.62 * hut.size, base), p.point(-x - 0.03, 0, ridge - 0.42) }, .{ .{ 20, 18, 14 }, .{ 20, 18, 14 }, .{ 40, 36, 28 } }, back);
}

fn cluster(b: *Builder, s: Spot, roll: *Roll) void {
    const size = roll.range(0.80, 1.30) + 1.0 * std.math.pow(f32, roll.next(), 3);

    if (!clear(s.at, 2.3 + size, 0.60)) return;

    boulder(b, s.at, s.out, size, size * roll.range(0.78, 1.12), roll);

    const beside = s.move(-(size + roll.range(0.35, 0.8)), roll.range(-0.3, 0.7));

    if (roll.next() < 0.80 and clear(beside, 3.0, 0.60)) boulder(b, beside, s.out, size * roll.range(0.42, 0.66), size * roll.range(0.36, 0.60), roll);

    const behind = s.move(size * roll.range(0.7, 1.3), size * roll.range(1.0, 1.5));

    if (roll.next() < 0.26 and clear(behind, 3.0, 0.60)) boulder(b, behind, s.out, size * roll.range(0.5, 0.8), size * roll.range(0.5, 0.85), roll);

    for (0..1) |_| {
        const near = s.move(roll.range(-2.4, 2.4), -size * roll.range(0.6, 1.0));

        if (clear(near, 2.3, 0.60)) pebble(b, near, roll.range(0.16, 0.36), roll);
    }

    if (roll.next() > 0.30) return;

    const reach = roll.range(1.3, 2.3);
    const lead = s.move(size + 0.3, -0.35);
    const tail = s.move(size + 0.3 + reach * 1.7, roll.range(0.1, 1.1));
    const thick = roll.range(0.19, 0.29);

    if (clear(lead, 2.8, 0.66) and clear(tail, 2.8, 0.66)) trunk(b, lead.add(.{ .y = thick * 0.85 }), tail.add(.{ .y = thick * 0.85 }), thick, true, true);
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

            if (paddock and kind != .picket and (side > 0 or i < 12 or kind != .rubble)) continue;

            switch (kind) {
                .fence => if (i % 2 == 0) fence(b, route, i, side, 2.6),
                .picket => if (i % 2 == 0) picket(b, route, i, side, 2.6),
                .woodpile => {
                    const s = Spot.of(route, i, side, 4.6);

                    if (clear(s.at, 4.0, 0.80)) woodpile(b, s);
                },
                .rubble => {
                    var roll: Roll = .{ .state = @as(u32, @intCast(i)) *% 2654435761 +% (if (side > 0) @as(u32, 7919) else 104729) };

                    for (0..4) |_| _ = roll.next();

                    cluster(b, Spot.of(route, i, side, 3.2 + 0.8 * roll.next() + 4.2 * std.math.pow(f32, roll.next(), 3)), &roll);
                },
            }
        }
    }

    for (dress.huts) |hut| {
        const spot = samples[@as(usize, @intFromFloat(@round(hut.at / route.spacing))) % samples.len];

        if (spot.x < x0 or spot.x >= x1 or spot.z < z0 or spot.z >= z1) continue;

        if (hut.tent) tent(b, route, hut) else cabin(b, route, hut);
    }

    b.style = .{};
}
