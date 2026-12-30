const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const game_mod = @import("game.zig");
const tennis = @import("tennis.zig");
const fx_mod = @import("fx.zig");
const strokes = @import("swing.zig");
const cover = @import("cover.zig");
const models = @import("models.zig");
const courtnet = @import("courtnet.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Fx = fx_mod.Fx;
const View = fx_mod.View;
const Game = game_mod.Game;

const cream: [3]f32 = .{ 250, 243, 228 };
const amber: [3]f32 = .{ 255, 188, 92 };
const ripe: [3]f32 = .{ 186, 255, 176 };
const danger: [3]f32 = .{ 255, 74, 30 };
const white: [3]f32 = .{ 255, 252, 240 };
const soot: [3]f32 = .{ 38, 24, 16 };

const steel_dull: [3]f32 = .{ 150, 34, 8 };
const steel_red: [3]f32 = .{ 232, 66, 12 };
const steel_orange: [3]f32 = .{ 255, 122, 34 };
const steel_yellow: [3]f32 = .{ 255, 196, 108 };
const steel_white: [3]f32 = .{ 255, 236, 200 };

const serve_tone: [3]f32 = .{ 255, 195, 116 };
const tones = std.enums.directEnumArray(tennis.Shot, [2][3]f32, 0, .{
    .clear = .{ .{ 74, 154, 252 }, .{ 123, 160, 255 } },
    .lift = .{ .{ 65, 196, 253 }, .{ 96, 209, 235 } },
    .drop = .{ .{ 242, 187, 107 }, .{ 255, 213, 154 } },
    .net = .{ .{ 252, 208, 141 }, .{ 253, 181, 100 } },
    .drive = .{ .{ 46, 183, 245 }, .{ 72, 149, 247 } },
    .smash = .{ .{ 255, 119, 47 }, .{ 253, 155, 71 } },
});

var tone: [3]f32 = serve_tone;
var tone_was: [3]f32 = serve_tone;

const apron: f32 = 0.95;

var dressed: tennis.Court = .{};
var dressed_wide: f32 = 0;

fn mix(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ std.math.lerp(a[0], b[0], k), std.math.lerp(a[1], b[1], k), std.math.lerp(a[2], b[2], k) };
}

fn heated(k: f32) [3]f32 {
    return ramp(.{ mix(.{ 0, 0, 0 }, tone, 0.62), tone, mix(tone, white, 0.22), mix(tone, white, 0.58), mix(tone, white, 0.92) }, k);
}

fn burning(k: f32) [3]f32 {
    return ramp(.{ steel_dull, steel_red, steel_orange, steel_yellow, steel_white }, k);
}

fn ramp(steps: [5][3]f32, k: f32) [3]f32 {
    const at = math.clamp01(k) * (steps.len - 1);
    const i: usize = @min(steps.len - 2, @as(usize, @intFromFloat(at)));

    return mix(steps[i], steps[i + 1], at - @as(f32, @floatFromInt(i)));
}

fn recolour() void {
    const st = &tennis.state;

    if (st.hits == 0) {
        tone = serve_tone;
        tone_was = serve_tone;

        return;
    }

    tone_was = if (st.hits == 1) serve_tone else tones[@backingInt(st.last_shot)][1 - (st.hitter & 1)];
    tone = mix(tone_was, tones[@backingInt(st.shot)][st.hitter & 1], math.clamp01(since() / 0.09));
}

var glare_texture: ?rl.Texture2D = null;

pub fn deinit() void {
    @import("courtball.zig").deinit();
    if (glare_texture) |tex| rl.UnloadTexture(tex);
    glare_texture = null;
}

fn glare() rl.Texture2D {
    if (glare_texture) |tex| return tex;

    const n = 128;
    var img = rl.GenImageColor(n, n, rl.BLANK);

    defer rl.UnloadImage(img);

    for (0..n) |j| {
        for (0..n) |i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) / n * 2 - 1;
            const y = (@as(f32, @floatFromInt(j)) + 0.5) / n * 2 - 1;
            const d = @sqrt(x * x + y * y);
            const edge = math.clamp01(1 - d);
            const fall = (1 / (1 + 14 * d * d)) * edge * edge * (3 - 2 * edge);
            const grain = hash(@floatFromInt(i), @floatFromInt(j)) - 0.5;

            rl.ImageDrawPixel(&img, @intCast(i), @intCast(j), .{ .r = 255, .g = 255, .b = 255, .a = @intFromFloat(std.math.clamp(fall * 255 + grain, 0, 255)) });
        }
    }

    const tex = rl.LoadTextureFromImage(img);

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    glare_texture = tex;

    return tex;
}

fn lit(fx: Fx) Fx {
    var out = fx;

    out.soft = glare();

    return out;
}

fn hash(x: f32, z: f32) f32 {
    const s = @sin(x * 12.9898 + z * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn dress() void {
    const c = tennis.state.court;

    cover.refresh();
    models.coverPaint(.{ .at = c.at, .along = c.along, .across = c.across, .wide = tennis.half_width + apron, .long = tennis.half_length + apron });
    dressed = c;
    dressed_wide = tennis.half_width;
}

fn showing(g: *const Game) bool {
    return tennis.active() and !g.racing;
}

fn seen() bool {
    return gfx.sphereVisible(tennis.state.court.at, tennis.half_length + 2);
}

pub fn solid(r: *gfx.Renderer, g: *const Game) void {
    if (!tennis.active() and models.covered()) models.coverPaint(null);
    if (!showing(g) or r.phase == .shadow or !seen()) return;

    const c = &tennis.state.court;

    if (!models.covered() or dressed_wide != tennis.half_width or dressed.at.distance(c.at) > 0.001 or dressed.along.distance(c.along) > 0.001) dress();

    courtnet.solid(r);
}

const Heat = struct { speed: f32, fuse: f32, hot: f32, pulse: f32 };

fn heatOf(g: *const Game, p: game_mod.Projectile) Heat {
    const st = &tennis.state;

    if (st.phase == .serve) return .{ .speed = 0, .fuse = 0, .hot = 0.3, .pulse = 0.94 + 0.06 * @sin(g.time * 2.6) };

    const speed = math.clamp01(p.vel.length() / 42);
    const fuse = math.clamp01(1 - st.due() / 0.7);
    const struck = math.clamp01(1 - since() / 0.5);
    const release = math.clamp01(1 - @abs(since()) / 0.21);

    return .{ .speed = speed, .fuse = fuse, .hot = math.clamp01(0.2 + 0.3 * speed + 0.4 * struck * (0.3 + 0.7 * st.force) + 0.4 * fuse * fuse), .pulse = 1 + 0.73 * release * release + 0.055 * @sin(g.time * 5.6) + 0.03 * fuse * @sin(g.time * 13) };
}

fn since() f32 {
    const st = &tennis.state;

    return st.hit_age - if (@hasField(tennis.State, "held_for")) @field(st, "held_for") else 0;
}

fn vertex(p: Vec3, u: f32, v: f32) void {
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

fn tint(col: [3]f32, alpha: f32) void {
    rlgl.rlColor4ub(@intFromFloat(std.math.clamp(col[0], 0, 255)), @intFromFloat(std.math.clamp(col[1], 0, 255)), @intFromFloat(std.math.clamp(col[2], 0, 255)), @intFromFloat(math.clamp01(alpha) * 255));
}

const TrailLayer = enum { haze, strand, filament };

fn trail(fx: Fx, v: View, f: *const shared.badminton.Flight, now: f32, long: f32, most: f32, width: f32, alpha: f32, layer: TrailLayer) void {
    if (alpha <= 0.01 or now <= 0) return;
    const parts: usize = switch (layer) {
        .haze => 15,
        .strand => 15,
        .filament => 10,
    };

    var from = @max(0, now - long);
    var gone: f32 = 0;
    var last = f.at(now);

    for (1..25) |i| {
        const t = std.math.lerp(now, from, @as(f32, @floatFromInt(i)) / 24);
        const p = f.at(t);

        gone += p.distance(last);
        last = p;

        if (gone < most) continue;

        from = t;

        break;
    }

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    var was: [2]Vec3 = undefined;
    var was_k: f32 = 0;

    for (0..parts + 1) |i| {
        const k = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(parts));
        const t = std.math.lerp(now, from, k);
        const p = f.at(t);
        const axis = f.velocity(t).cross(v.eye.sub(p)).normalize();
        const side = axis.scale(width * (1 - 0.87 * k) * 0.5);
        const curve = if (layer == .filament) 0.18 * @sin(k * 10.4 - now * 9.6) * @sin(k * std.math.pi) else 0;
        const center = p.add(axis.scale(curve));
        const edge = [2]Vec3{ center.sub(side), center.add(side) };

        if (i > 0) {
            ember(was_k, alpha);
            vertex(was[0], 0.5, 0);
            vertex(was[1], 0.5, 1);
            ember(k, alpha);
            vertex(edge[1], 0.5, 1);
            vertex(edge[0], 0.5, 0);
        }

        was = edge;
        was_k = k;
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn ember(k: f32, alpha: f32) void {
    tint(heated(0.7 - 0.5 * k), alpha * (1 - k) * (1 - 0.4 * k));
}

fn trails(fx: Fx, v: View, h: Heat, core: f32) void {
    const st = &tennis.state;
    const long = 0.33 + 0.1 * h.speed;
    const layer: TrailLayer = if (core == 1) .haze else .strand;
    const most = 3 + 3 * h.speed;
    const wide: f32 = core * (0.34 + 0.09 * h.speed) * @min(1.23, h.pulse);
    const strong: f32 = if (core == 1) 0.58 + 0.22 * h.speed else 0.92;

    if (st.phase == .rally) {
        trail(fx, v, &st.flight, st.t, long, most, wide, strong, layer);
        if (layer == .strand) {
            const energy = math.clamp01(1 - st.t / 0.56);
            trail(fx, v, &st.flight, st.t, long, most, 0.055 + 0.026 * h.speed, 0.80 * energy, .filament);
        }

        if (st.hits > 1) {
            const k = math.clamp01(st.hit_age / 0.3);
            const now = tone;

            tone = tone_was;

            defer tone = now;

            trail(fx, v, &st.last, st.last_t, long * (1 - k), most, wide, strong * (1 - k), layer);
        }
    } else if (st.phase == .point) {
        const k = math.clamp01(tennis.sincePoint() / 0.4);

        trail(fx, v, &st.flight, st.t, long * (1 - k), most, wide, strong * (1 - k), layer);
    }
}

const shed_every: f32 = 0.05;
const shed_life: f32 = 0.42;

fn shed(fx: Fx, v: View) void {
    const st = &tennis.state;

    if (st.phase != .rally) return;

    const newest: i32 = @intFromFloat(@floor(st.t / shed_every));

    for (0..9) |i| {
        const n = newest - @as(i32, @intCast(i));

        if (n < 1) break;

        const born = @as(f32, @floatFromInt(n)) * shed_every;
        const age = st.t - born;
        const pace = st.flight.velocity(born);
        const seed = @as(f32, @floatFromInt(n)) + 13 * @as(f32, @floatFromInt(st.hits));

        if (age >= shed_life or hash(seed, 1.7) > 0.25 + pace.length() / 42) continue;

        const drift = pace.scale(0.16).add(.{ .x = (hash(seed, 3.1) - 0.5) * 1.5, .y = hash(seed, 5.3) * 0.9, .z = (hash(seed, 7.9) - 0.5) * 1.5 });
        const at = fallen(st.flight.at(born), drift, age);
        const back = fallen(st.flight.at(born), drift, @max(0, age - 0.05));
        const k = age / shed_life;

        cinder(fx, v, back, at, 0.024 * (1 - 0.5 * k), 0.9 - 0.8 * k, (1 - k) * 0.9);
    }
}

fn cinder(fx: Fx, v: View, tail: Vec3, head: Vec3, width: f32, hot: f32, alpha: f32) void {
    const side = head.sub(tail).cross(v.eye.sub(head)).normalize().scale(width * 0.5);
    const waist = tail.lerp(head, 0.72);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(heated(hot * 0.6), 0);
    vertex(tail, 0.5, 0.5);
    vertex(tail, 0.5, 0.5);
    tint(heated(hot * 0.85), alpha * 0.75);
    vertex(waist.add(side), 0.5, 1);
    vertex(waist.sub(side), 0.5, 0);
    vertex(waist.sub(side), 0.5, 0);
    vertex(waist.add(side), 0.5, 1);
    tint(heated(hot), alpha);
    vertex(head.add(side.scale(0.35)), 0.5, 0.7);
    vertex(head.sub(side.scale(0.35)), 0.5, 0.3);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn fallen(from: Vec3, vel: Vec3, t: f32) Vec3 {
    const slow = (1 - @exp(-t * 3.2)) / 3.2;

    return from.add(vel.scale(slow)).add(.{ .y = -4.2 * t * t });
}

const Edge = struct { tip: Vec3, root: Vec3, a: f32 };

fn edgeAt(s: *const strokes.Sweep, i: usize, k: f32, now: f32) Edge {
    const last = s.n - 1;
    const h = if (i == 0) 0 else i - 1;
    const n = i + 1;
    const f = @min(last, i + 2);

    return .{ .tip = curved(s.tip[h], s.tip[i], s.tip[n], s.tip[f], k), .root = curved(s.root[h], s.root[i], s.root[n], s.root[f], k), .a = std.math.lerp(s.alpha(i, now), s.alpha(n, now), k) };
}

fn curved(a: Vec3, b: Vec3, c: Vec3, d: Vec3, k: f32) Vec3 {
    const m = b.scale(2).add(c.sub(a).scale(k)).add(a.scale(2).sub(b.scale(5)).add(c.scale(4)).sub(d).scale(k * k)).add(b.scale(3).sub(a).sub(c.scale(3)).add(d).scale(k * k * k));

    return m.scale(0.5);
}

const swoosh_steps = 3;

fn swooshes(g: *const Game, fx: Fx, luminous: bool) void {
    const st = &tennis.state;

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (&strokes.sweeps, &st.swings) |*s, *swing| {
        if (s.n < 2 or g.time - s.t[0] > 0.1 or (luminous and !swing.met)) continue;

        const power: f32 = if (swing.button == .smash) 1 else if (swing.button == .drop) 0.56 else 0.82;
        const strong = power * @as(f32, if (swing.met) 1 else 0.20);
        const col = if (swing.met) mix(.{ 31, 185, 246 }, tone, 0.50) else white;
        var was = edgeAt(s, 0, 0, g.time);

        for (0..s.n - 1) |i| {
            if (was.a <= 0) break;
            for (1..swoosh_steps + 1) |j| {
                const now = edgeAt(s, i, @as(f32, @floatFromInt(j)) / swoosh_steps, g.time);

                if (luminous) {
                    ribbon(was, now, col, 0.84, 0.35, strong * 0.56);
                    ribbon(was, now, mix(col, white, 0.76), 0.87, 0.083, strong * 0.94);
                } else {
                    ribbon(was, now, col, 0.77, 0.72, strong * 0.44);
                    ribbon(was, now, mix(col, white, 0.54), 0.39, 0.093, strong * 0.75);
                }
                was = now;
            }
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn ribbon(was: Edge, now: Edge, col: [3]f32, offset: f32, width: f32, alpha: f32) void {
    const a = @sqrt(was.a);
    const b = @sqrt(now.a);
    const from = std.math.lerp(0.62, offset, a);
    const to = std.math.lerp(0.62, offset, b);
    tint(col, a * alpha);
    vertex(was.root.lerp(was.tip, from - width * a), 0.5, 0);
    vertex(was.root.lerp(was.tip, from + width * a), 0.5, 1);
    tint(col, b * alpha);
    vertex(now.root.lerp(now.tip, to + width * b), 0.5, 1);
    vertex(now.root.lerp(now.tip, to - width * b), 0.5, 0);
}

fn pool(fx: Fx, at: Vec3, size: f32, col: [3]f32, alpha: f32) void {
    const c = &tennis.state.court;
    const x = c.across.scale(size);
    const z = c.along.scale(size);

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(col, alpha);
    vertex(at.sub(x).sub(z), 0, 0);
    vertex(at.sub(x).add(z), 0, 1);
    vertex(at.add(x).add(z), 1, 1);
    vertex(at.add(x).sub(z), 1, 0);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn floorBelow(p: Vec3) Vec3 {
    return .{ .x = p.x, .y = tennis.floorY(p) + 0.03, .z = p.z };
}

fn marks(fx: Fx, v: View, h: Heat) void {
    const st = &tennis.state;
    const c = &st.court;

    if (st.phase != .rally) return;

    const mine = st.hitter != tennis.sideOfSlot(game_mod.you);
    const at = floorBelow(st.landing);
    const in = math.clamp01((since() - 0.05) / 0.18);
    const col = if (mine) mix(cream, danger, h.fuse) else cream;
    const strong: f32 = (if (mine) @as(f32, 0.9) else 0.34) * in;

    fx_mod.ring(fx, v, at, c.across, c.along, landing_r, 0.13, soot, 0.42 * strong);
    fx_mod.ring(fx, v, at, c.across, c.along, landing_r, 0.055, col, strong);

    if (!mine) return;

    pool(fx, at, 0.13, col, strong);

    const left = math.clamp01(st.due() / 0.9);

    if (left < 1) fx_mod.ring(fx, v, at, c.across, c.along, landing_r + 0.75 * left, 0.045, col, 0.75 * strong * (1 - left));
}

const landing_r: f32 = 0.4;

fn timing(fx: Fx, v: View, g: *const Game, p: Vec3) void {
    const t = tennis.arrival(g) orelse return;

    if (t > 0.5 or t < -0.12) return;

    const now = @abs(t) < shared.badminton.good_s;
    const in = math.clamp01((0.5 - t) / 0.16);
    const r = timing_r + @max(0, t - shared.badminton.good_s) * 1.25;
    const col = if (now) ripe else cream;
    const alpha: f32 = if (now) 0.95 else 0.7 * in;

    fx_mod.ring(fx, v, p, v.right, v.up, r, 0.075, soot, 0.3 * alpha);
    fx_mod.ring(fx, v, p, v.right, v.up, r, if (now) 0.034 else 0.026, col, alpha);
}

const timing_r: f32 = 0.3;

fn sparks(fx: Fx, v: View) void {
    const st = &tennis.state;
    const age = since();
    const last: f32 = 0.3 + 0.16 * st.force;

    if (st.hits == 0 or age < 0 or age >= last) return;

    const n: usize = if (st.shot == .smash) 20 else if (st.shot == .drop or st.shot == .net) 5 else 10;
    const way = st.hit_way;
    const side = way.cross(if (@abs(way.y) > 0.9) Vec3{ .x = 1 } else math.up).normalize();
    const rise = side.cross(way).normalize();
    const seed = @as(f32, @floatFromInt(st.hits)) * 3.7;

    for (0..n) |i| {
        const fi: f32 = @floatFromInt(i);
        const life = last * (0.45 + 0.55 * hash(fi, seed));

        if (age >= life) continue;

        const ang = (fi + hash(seed, fi)) / @as(f32, @floatFromInt(n)) * std.math.tau;
        const open = 0.25 + 0.75 * hash(fi + 0.5, seed);
        const pace = (2.6 + 4.2 * st.force) * (0.5 + 0.8 * hash(seed + 2, fi));
        const vel = side.scale(@cos(ang) * open).add(rise.scale(@sin(ang) * open)).add(way.scale(0.55)).scale(pace);
        const k = age / life;
        const tail = fallen(st.hit_at, vel, @max(0, age - 0.05));

        cinder(fx, v, tail, fallen(st.hit_at, vel, age), (0.016 + 0.014 * hash(seed + 5, fi)) * (1 - 0.5 * k), 1 - 0.75 * k, 1 - k * k);
    }
}

fn impact(fx: Fx, v: View) void {
    const st = &tennis.state;
    const age = since();

    if (st.hits == 0 or age < 0 or age > 0.12) return;

    const k = age / 0.12;

    fx_mod.sprite(fx, v, st.hit_at, (1.08 + 0.96 * st.force) * (1 + 0.70 * k), heated(0.98 - 0.5 * k), (0.74 + 0.26 * st.force) * (1 - k) * (1 - k));
}

fn netShine(fx: Fx, v: View, p: Vec3, col: [3]f32, strong: f32) void {
    const c = &tennis.state.court;
    const l = c.local(p);
    const gap = @abs(l[1]);

    if (gap > 2 or p.y > c.at.y + 2.6 or @abs(l[0]) > tennis.half_width) return;

    const near: f32 = if (v.eye.sub(c.at).dot(c.along) > 0) 0.02 else -0.02;
    const size = 0.5 + 0.35 * gap;
    const low = c.at.y + 0.78;
    const high = c.at.y + 1.53;
    const y0 = std.math.clamp(p.y - size, low, high);
    const y1 = std.math.clamp(p.y + size, low, high);

    if (y1 - y0 < 0.02) return;

    const x0 = std.math.clamp(l[0] - size, -tennis.half_width, tennis.half_width);
    const x1 = std.math.clamp(l[0] + size, -tennis.half_width, tennis.half_width);
    const base = c.at.add(c.along.scale(near));
    const spots = [4][2]f32{ .{ x0, y0 }, .{ x0, y1 }, .{ x1, y1 }, .{ x1, y0 } };

    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(col, strong * (1 - gap / 2) * (1 - gap / 2));

    for (spots) |s| {
        const at = base.add(c.across.scale(s[0]));

        vertex(.{ .x = at.x, .y = s[1], .z = at.z }, (s[0] - l[0]) / size * 0.5 + 0.5, (s[1] - p.y) / size * 0.5 + 0.5);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

const fire_life: f32 = 6;

fn flaring(age: f32) f32 {
    if (age < 0 or age >= fire_life) return 0;

    return math.clamp01(age / 0.25) * math.clamp01((fire_life - age) / 2.2);
}

fn rimOf(b: tennis.Burn, age: f32, i: f32) Vec3 {
    const c = &tennis.state.court;
    const r = 0.03 + 0.27 * math.clamp01(age / 3.4);
    const ang = hash(i, b.x * 7 + b.y) * std.math.tau;
    const y = std.math.clamp(b.y + @sin(ang) * r, tennis.net_height - tennis.net_drop, tennis.net_height - 0.12);

    return c.spot(b.x + @cos(ang) * r, 0).add(.{ .y = y });
}

fn lick(fx: Fx, v: View, base: Vec3, tall: f32, wide: f32, phase: f32, alpha: f32) void {
    const parts = 7;
    const across = tennis.state.court.across;

    if (alpha <= 0.01) return;

    for ([_][3]f32{ .{ 1, 0.42, 0.34 }, .{ 0.5, 0.74, 0.5 } }) |layer| {
        var was: [2]Vec3 = undefined;
        var was_k: f32 = 0;

        rlgl.rlSetTexture(fx.soft.id);
        rlgl.rlBegin(rlgl.RL_QUADS);

        for (0..parts + 1) |i| {
            const k = @as(f32, @floatFromInt(i)) / parts;
            const sway = @sin(phase - k * 3.4) * 0.16 * k * tall;
            const p = base.add(across.scale(sway)).add(.{ .y = tall * k * (0.6 + 0.4 * layer[0]) });
            const belly = @sqrt(@max(0, @sin(std.math.pi * std.math.pow(f32, k, 0.62)))) * (1 - 0.35 * k) + 0.03;
            const side = (Vec3{ .y = 1 }).cross(v.eye.sub(p)).normalize().scale(wide * belly * layer[0]);
            const edge = [2]Vec3{ p.sub(side), p.add(side) };

            if (i > 0) {
                hue(was_k, layer, alpha);
                vertex(was[0], 0.5, 0);
                vertex(was[1], 0.5, 1);
                hue(k, layer, alpha);
                vertex(edge[1], 0.5, 1);
                vertex(edge[0], 0.5, 0);
            }

            was = edge;
            was_k = k;
        }

        rlgl.rlEnd();
        rlgl.rlSetTexture(0);
    }
}

fn hue(k: f32, layer: [3]f32, alpha: f32) void {
    tint(burning(layer[1] * (1 - 0.55 * k)), alpha * layer[2] * math.clamp01(k * 6) * math.clamp01((1 - k) * 2.2));
}

fn netFire(fx: Fx, v: View, time: f32) void {
    const shine = lit(fx);
    const c = &tennis.state.court;

    for (tennis.state.burns) |b| {
        const age = time - b.time;
        const power = flaring(age);

        if (b.time < 0 or power <= 0) continue;

        const heart = c.spot(b.x, 0).add(.{ .y = b.y + 0.12 });
        const waver = 0.88 + 0.12 * @sin(age * 23) * @sin(age * 13.7);

        fx_mod.sprite(shine, v, heart, 0.95 * waver, steel_red, 0.24 * power);
        pool(shine, floorBelow(heart), 1.5, steel_orange, 0.4 * power * waver);

        for (0..14) |i| {
            const fi: f32 = @floatFromInt(i);
            const life = 0.5 + 0.45 * hash(fi, 4.7);
            const turn = age / life + hash(fi, 9.1);
            const k = turn - @floor(turn);
            const from = rimOf(b, age, fi + @floor(turn) * 31);
            const tall = (0.17 + 0.19 * hash(fi, 2.3)) * (0.45 + 0.55 * @sin(k * std.math.pi)) * (0.5 + 0.5 * power);
            const base = from.add(.{ .y = 0.12 * k * k - 0.05 });

            lick(fx, v, base, tall, tall * (0.3 + 0.1 * hash(fi, 6.6)), time * 9 + fi * 2.1, @sin(k * std.math.pi) * power);
        }

        for (0..8) |i| {
            const fi: f32 = @floatFromInt(i);
            const turn = age / 1.1 + hash(fi, 14.3);
            const k = turn - @floor(turn);
            const from = rimOf(b, age, fi * 3 + @floor(turn) * 17);
            const drift = c.across.scale(@sin(time * 3 + fi * 2.4) * 0.22 * k).add(.{ .y = k * 1.25 });

            fx_mod.sprite(shine, v, from.add(drift), 0.035, burning(0.8 - 0.5 * k), (1 - k) * power);
        }
    }
}

fn netSmoke(fx: Fx, v: View, time: f32) void {
    var haze = fx;

    haze.soft = fx.billow;

    for (tennis.state.burns) |b| {
        const age = time - b.time;

        if (b.time < 0 or age < 0 or age > fire_life + 1.5) continue;

        const power = math.clamp01(age / 0.7) * math.clamp01((fire_life + 1.5 - age) / 2);

        for (0..7) |i| {
            const fi: f32 = @floatFromInt(i);
            const turn = age / 1.7 + fi / 7;
            const k = turn - @floor(turn);
            const at = rimOf(b, age, fi).add(.{ .x = 0.16 * k * @sin(time + fi), .y = 0.35 + 1.5 * k, .z = 0.16 * k * @cos(time * 0.8 + fi) });

            fx_mod.sprite(haze, v, at, 0.3 + 0.75 * k, .{ 52, 47, 44 }, 0.3 * power * (1 - k) * math.clamp01(k * 6));
        }
    }
}

fn pointDust(fx: Fx, v: View) void {
    const age = tennis.sincePoint();
    if (age < 0 or age >= 0.48) return;

    const at = floorBelow(tennis.state.fell);
    const k = age / 0.48;
    const fade = (1 - k) * (1 - k) * math.clamp01((at.distance(v.eye) - 0.18) * 0.8);
    var mist = fx;
    mist.soft = fx.billow;

    for (0..12) |i| {
        const f: f32 = @floatFromInt(i);
        const r = hash(f, at.x);
        const angle = (f + r * 0.5) * std.math.tau / 12;
        const radius = 0.10 + (0.52 + 0.23 * r) * (1 - (1 - k) * (1 - k));
        const p = at.add(.{ .x = @cos(angle) * radius, .y = 0.035 + (0.07 + 0.12 * r) * k, .z = @sin(angle) * radius });
        fx_mod.sprite(mist, v, p, (0.17 + 0.21 * k) * (0.7 + 0.45 * r), cream, 0.32 * fade);
    }
}

fn pointPulse(fx: Fx, v: View) void {
    const age = tennis.sincePoint();
    if (age < 0 or age >= 0.16) return;

    const k = 1 - age / 0.16;
    const at = tennis.state.fell;
    const power = k * k * math.clamp01(at.distance(v.eye) - 0.15);
    const shine = lit(fx);

    fx_mod.sprite(shine, v, at.add(.{ .y = 0.065 }), 0.48 + 0.35 * k, white, 0.86 * power);
    pool(shine, floorBelow(at), 0.86, tone, power * 0.55);
}

pub fn under(r: *gfx.Renderer, fx: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;

    recolour();

    if (seen()) courtnet.draw(r, g.time);

    netSmoke(fx, v, g.time);
    if (tennis.state.phase == .point) pointDust(fx, v);

    swooshes(g, fx, false);

    const p = tennis.ball(g) orelse {
        if (tennis.state.phase == .point) trails(fx, v, .{ .speed = 0.6, .fuse = 1, .hot = 1, .pulse = 1 }, 1);

        return;
    };
    const h = heatOf(g, p);

    marks(fx, v, h);
    fx_mod.sprite(lit(fx), v, p.pos, 1.08 * h.pulse, .{ 0, 88, 248 }, 0.94);
    trails(fx, v, h, 1);
    timing(fx, v, g, p.pos);
}

pub fn glow(plain: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;

    recolour();
    netFire(plain, v, g.time);
    if (tennis.state.phase == .point) pointPulse(plain, v);
    swooshes(g, plain, true);

    const p = tennis.ball(g) orelse return;
    const fx = lit(plain);
    const h = heatOf(g, p);

    trails(plain, v, h, 0.32);
    sparks(plain, v);
    shed(plain, v);

    const floor = floorBelow(p.pos);
    const up = @max(0, p.pos.y - floor.y);
    const light = heated(0.3 + 0.4 * h.hot);
    const wake = p.pos.sub(p.vel.normalize().scale(0.14));

    pool(fx, floor, 0.9 + 0.55 * up, light, (0.3 + 0.3 * h.hot) / (1 + up * up * 0.3));
    netShine(fx, v, p.pos, light, 0.5 + 0.3 * h.hot);
    fx_mod.sprite(fx, v, p.pos, (1.40 + 0.38 * h.hot) * h.pulse, .{ 9, 156, 253 }, 0.37 + 0.22 * h.hot);
    fx_mod.sprite(fx, v, p.pos, 0.71 * h.pulse, .{ 32, 225, 255 }, 0.75 + 0.24 * h.hot);
    if (h.speed > 0.01) fx_mod.sprite(fx, v, wake, 0.44 * h.pulse, heated(0.76), 0.44 + 0.48 * h.hot);
    impact(fx, v);

    for (0..tennis.slots) |i| {
        const at = tennis.standing(g, i) orelse continue;
        const chest = at.add(.{ .y = 1.15 });
        const gap = chest.distance(p.pos);

        if (gap > 2.2) continue;

        const toward = p.pos.sub(chest).normalize().scale(0.2).add(v.eye.sub(chest).normalize().scale(0.3));

        fx_mod.sprite(fx, v, chest.add(toward), 0.95, light, 0.22 * (1 - gap / 2.2));
    }
}

test "the court mat has a line wherever a badminton court has one" {
    tennis.duel = false;

    const wide = tennis.half_width - tennis.line_half;
    const far = tennis.half_length - tennis.line_half;

    try std.testing.expect(tennis.nearLine(wide, 1, 0.03));
    try std.testing.expect(tennis.nearLine(1, -far, 0.03));
    try std.testing.expect(tennis.nearLine(1, far * tennis.short_line, 0.03));
    try std.testing.expect(tennis.nearLine(0, far * 0.6, 0.03));
    try std.testing.expect(!tennis.nearLine(0, far * 0.1, 0.03));
    try std.testing.expect(!tennis.nearLine(wide + 0.5, 0, 0.03));
}
