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
const style = @import("courtstyle.zig");
const silk = @import("silk.zig");
const strings = @import("strings.zig");
const stringfx = @import("stringfx.zig");
const downwash = @import("downwash.zig");
const audio = @import("courtaudio.zig");
const courtnet = @import("courtnet.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Fx = fx_mod.Fx;
const View = fx_mod.View;
const Game = game_mod.Game;

const cream: [3]f32 = .{ 250, 243, 228 };
const amber: [3]f32 = .{ 255, 188, 92 };
const danger: [3]f32 = .{ 255, 74, 30 };
const white: [3]f32 = .{ 255, 252, 240 };
const soot: [3]f32 = .{ 38, 24, 16 };

const ball_radius = @import("courtball.zig").radius;
const serve_tone: [3]f32 = .{ 67, 196, 255 };
const gold: [3]f32 = .{ 255, 149, 32 };
var tone: [3]f32 = serve_tone;
var angle: f32 = 0.0012;

const apron: f32 = 0.95;

var dressed: tennis.Court = .{};
var dressed_wide: f32 = 0;

fn mix(a: [3]f32, b: [3]f32, k: f32) [3]f32 {
    return .{ std.math.lerp(a[0], b[0], k), std.math.lerp(a[1], b[1], k), std.math.lerp(a[2], b[2], k) };
}

fn projectedUnit(v: View, p: Vec3) f32 {
    return angle * @max(0, p.sub(v.eye).dot(v.forward));
}

var glare_texture: ?rl.Texture2D = null;

var loaded = false;
var exposure: f32 = 1;
const Landing = struct { at: Vec3, id: style.Id, start: f32 };
var proxy: ?Landing = null;
pub fn reset() void {
    style.configure();
    const bench = @import("bench.zig");
    if (bench.active and bench.badminton) style.legacy = bench.legacy_court;
    proxy = null;
    silk.reset();
    stringfx.reset();
    downwash.reset();
    audio.reset();
    if (!style.legacy) audio.init();
}
fn prepare() void {
    if (loaded) return;
    loaded = true;
    if (style.legacy) return;
    strings.prepare();
    silk.init();
    @import("courtball.zig").init();
    downwash.init();
}
fn strokeSeed() u32 {
    return @as(u32, tennis.state.prism.strikes) *% 0x9e3779b9;
}
pub fn hit(slot: usize, at: Vec3, velocity: Vec3) void {
    if (style.legacy) return;
    const st = &tennis.state;
    const id = st.prism.id;
    const now = st.since;
    if (style.trace) std.debug.print("court hit {d:.4} {s} {s} {d} at {d:.3} {d:.3} {d:.3}\n", .{ now, @tagName(id), @tagName(st.shot), slot, at.x, at.y, at.z });
    silk.start(at, id, now);
    stringfx.hit(slot, at, velocity, id, strokeSeed(), now);
    audio.hit(at, id);
}
pub fn finish(at: Vec3, velocity: Vec3) void {
    const st = &tennis.state;
    const now = st.since;
    silk.endFlight(now);
    // A blocker above court height can also win a point. It is not a floor hit.
    const floor = shared.badminton.placement.floorAt(at.x, at.z, st.court.at.y) orelse tennis.floorY(at);
    if (at.distance(st.flight.landing()) > 0.05 and at.y > floor + ball_radius * 1.6) return;
    const pos: Vec3 = .{ .x = at.x, .y = floor, .z = at.z };
    const id = st.prism.id;
    if (style.trace) std.debug.print("court land {d:.4} {s} at {d:.3} {d:.3} {d:.3}\n", .{ now, @tagName(id), pos.x, pos.y, pos.z });
    proxy = .{ .at = pos, .start = now, .id = id };
    downwash.land(pos, velocity, id, strokeSeed(), now);
    audio.land(pos, id);
}
pub fn deinit() void {
    loaded = false;
    proxy = null;
    audio.deinit();
    silk.deinit();
    downwash.deinit();
    @import("courtball.zig").deinit();
    @import("strings.zig").dropPrism();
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
    if (!showing(g)) {
        if (loaded) deinit();
        return;
    }
    if (r.phase == .shadow) return;
    prepare();
    if (!seen()) return;

    const c = &tennis.state.court;

    if (!models.covered() or dressed_wide != tennis.half_width or dressed.at.distance(c.at) > 0.001 or dressed.along.distance(c.along) > 0.001) dress();

    courtnet.solid(r);
}

fn since() f32 {
    return tennis.state.hit_age - tennis.state.held_for;
}

fn vertex(p: Vec3, u: f32, v: f32) void {
    rlgl.rlTexCoord2f(u, v);
    rlgl.rlVertex3f(p.x, p.y, p.z);
}

fn tint(col: [3]f32, alpha: f32) void {
    rlgl.rlColor4ub(@intFromFloat(std.math.clamp(col[0], 0, 255)), @intFromFloat(std.math.clamp(col[1], 0, 255)), @intFromFloat(std.math.clamp(col[2], 0, 255)), @intFromFloat(math.clamp01(alpha) * 255));
}

fn streak(fx: Fx, a: Vec3, b: Vec3, axis: Vec3, width: f32, col: [3]f32, alpha: f32) void {
    const front = axis.scale(width);
    const tail = axis.scale(width * 0.47);
    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    tint(col, alpha);
    vertex(a.sub(front), 0, 0);
    vertex(a.add(front), 0, 1);
    vertex(b.add(tail), 1, 1);
    vertex(b.sub(tail), 1, 0);
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

fn trail(fx: Fx, v: View, at: Vec3) void {
    const st = &tennis.state;
    if (st.phase != .rally) return;
    const incoming = st.prism.perfect and st.hits > 1 and st.hit_age < 0.10;
    const now = if (incoming) st.last_t else st.t;
    if (now < 0.083) return;
    const elapsed = 0.055;
    const f = if (incoming) &st.last else &st.flight;
    const head = at.sub(v.eye);
    const behind = f.at(now - elapsed).sub(v.eye);
    const depth = head.dot(v.forward);
    const back = behind.dot(v.forward);
    if (depth <= 0.08 or back <= 0.08) return;
    const pixel = depth * angle;
    const delta = behind.scale(depth / back).sub(head);
    const d = delta.length();
    const speed = d / (pixel * elapsed);
    if (speed <= 450 or speed >= 6500) return;
    const gain = math.clamp01((speed - 450) / 950) * (if (incoming) 1 - st.hit_age / 0.10 else @as(f32, 1));
    const span = pixel * @min(128, 0.066 * speed);
    const along = delta.scale(1 / d);
    const side = along.cross(v.forward).normalize();
    const from = at.add(along.scale(0.58 * ball_radius));
    const to = from.add(along.scale(span));
    const width = 2.6 * pixel + 0.22 * ball_radius;
    const hue = if (incoming) serve_tone else tone;
    streak(fx, from, to, side, 3.5 * width, hue, 0.68 * gain);
    streak(fx, from, to, side, 1.35 * width, mix(hue, white, 0.35), 0.94 * gain);
    streak(fx, from, to, side, 0.43 * width, white, 0.81 * gain);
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
        const col = if (swing.met) (if (st.prism.perfect) gold else tone) else white;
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

fn marks(fx: Fx, v: View) void {
    const st = &tennis.state;
    const c = &st.court;

    if (st.phase != .rally) return;

    const mine = st.hitter != tennis.sideOfSlot(game_mod.you);
    const at = floorBelow(st.landing);
    const in = math.clamp01((since() - 0.05) / 0.18);
    const col = if (mine) mix(cream, danger, math.clamp01(1 - st.due() / 0.7)) else cream;
    const strong: f32 = (if (mine) @as(f32, 0.9) else 0.34) * in;

    fx_mod.ring(fx, v, at, c.across, c.along, landing_r, 0.13, soot, 0.42 * strong);
    fx_mod.ring(fx, v, at, c.across, c.along, landing_r, 0.055, col, strong);

    if (!mine) return;

    pool(fx, at, 0.13, col, strong);

    const left = math.clamp01(st.due() / 0.9);

    if (left < 1) fx_mod.ring(fx, v, at, c.across, c.along, landing_r + 0.75 * left, 0.045, col, 0.75 * strong * (1 - left));
}

const landing_r: f32 = 0.4;

fn sparks(fx: Fx, v: View, at: Vec3) void {
    const st = &tennis.state;
    const age = st.hit_age;
    if (st.phase != .rally or age < 0 or age >= 0.34) return;
    const origin = st.hit_at;
    const unit = projectedUnit(v, origin);
    if (unit <= 0.00008) return;
    const perfect = st.prism.perfect;
    const hue = if (perfect) gold else tone;
    const count: usize = if (perfect) 58 else 36;
    const seed: f32 = @floatFromInt(st.prism.strikes);
    const ball_unit = projectedUnit(v, at);
    const gap = ball_radius + 5 * unit;
    const ball = v.eye.add(at.sub(v.eye).scale(unit / @max(ball_unit, 0.00001)));

    for (0..count) |i| {
        const life = 0.34 * (0.5 + @as(f32, @floatFromInt(i * 37 % 51)) * 0.01);
        if (age >= life) continue;
        const t = age / life;
        const fade = 1 - t;
        const turn = @as(f32, @floatFromInt(i)) * 2.39996 + seed;
        const dir = v.right.scale(@cos(turn)).add(v.up.scale(@sin(turn)));
        const reach = unit * (40 + @as(f32, @floatFromInt(i * 73 % 110))) * (0.18 + t * (2 - t));
        const p = origin.add(dir.scale(reach)).sub(v.up.scale(30 * unit * t * t));
        const away = p.sub(ball);
        if (ball_unit > 0 and away.dot(away) < gap * gap) continue;
        const shade = if (i % 4 == 0) white else hue;
        const size = unit * (0.28 + 0.72 * fade);
        const tail = p.sub(dir.scale(14 * size));
        streak(fx, p, tail, dir.cross(v.forward), 2.8 * size, shade, fade);
        fx_mod.sprite(fx, v, p, 19 * size, hue, 0.54 * fade);
        fx_mod.sprite(fx, v, p, 8 * size, white, fade);
    }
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

fn pointDust(fx: Fx, v: View) void {
    const age = tennis.sincePoint();
    if (age < 0 or age >= 0.68) return;
    const at = floorBelow(tennis.state.fell);
    const unit = projectedUnit(v, at);
    if (unit <= 0) return;
    for (0..24) |i| {
        const life = 0.22 + 0.46 * @as(f32, @floatFromInt(i * 37 % 97)) / 96;
        if (age >= life) continue;
        const t = age / life;
        const turn = @as(f32, @floatFromInt(i)) * 2.39996;
        const reach = (0.18 + 0.42 * @as(f32, @floatFromInt(i * 17 % 31)) / 30) * t * (2 - t);
        const p = at.add(.{ .x = @cos(turn) * reach, .y = 4.905 * age * (life - age), .z = @sin(turn) * reach });
        const light = 0.38 * (1 - t);
        const soil = [3]f32{ 144 + light * tone[0], 117 + light * tone[1], 67 + light * tone[2] };
        fx_mod.sprite(fx, v, p, unit * (5.5 + 2.2 * @as(f32, @floatFromInt(i % 3))), soil, 0.83 * (1 - t * t));
    }
}

fn groundLights(fx: Fx, time: f32) void {
    const st = &tennis.state;
    if (st.prism.count == 0) return;
    rlgl.rlSetTexture(fx.soft.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    for (st.prism.marks[0..st.prism.count]) |mark| {
        if (!gfx.sphereVisible(mark.at, 1.2)) continue;
        const age = std.math.clamp(time - mark.time, 0, 2);
        const size = if (age >= 0.68) 1.12 else 0.32 + 0.8 * (1 - @exp(-12 * age));
        const alpha = if (age >= 0.68) 0.86 else 0.86 + 0.14 * @exp(-8 * age);
        const x = st.court.across.scale(size);
        const z = st.court.along.scale(size);
        tint(mark.tint, alpha);
        vertex(floorBelow(mark.at.sub(x).sub(z)), 0, 0);
        vertex(floorBelow(mark.at.sub(x).add(z)), 0, 1);
        vertex(floorBelow(mark.at.add(x).add(z)), 1, 1);
        vertex(floorBelow(mark.at.add(x).sub(z)), 1, 0);
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
}

pub fn collapse(r: *gfx.Renderer, v: View) void {
    const obj = proxy orelse return;
    const t = (tennis.state.since - obj.start) / 0.195;
    if (t >= 1 or t < 0) {
        return;
    }
    const h = (1 - t) * (1 - 0.34 * @sin(std.math.pi * t));
    const w = (1 + 0.12 * @sin(std.math.pi * t)) * (1 - math.clamp01((t - 0.33) / 0.67));
    const at = obj.at.add(.{ .y = ball_radius * h });
    @import("courtball.zig").drawBody(r, at, v.eye, v.forward, v.up, w, h, style.rgb(obj.id));
}

pub fn under(r: *gfx.Renderer, fx: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;
    angle = 2 * @tan(r.cam_fovy * std.math.pi / 360) / 1128;
    tone = if (tennis.state.phase == .serve) serve_tone else tennis.state.prism.tint;
    if (seen()) courtnet.draw(r, g.time);
    if (!style.legacy) {
        const st = &tennis.state;
        exposure = 1 - 0.26 * r.environment.night - 0.09 * r.environment.rain;
        if (st.phase == .rally) {
            if (tennis.ball(g)) |p| silk.track(@import("courtball.zig").visual(p.pos), st.prism.id, st.since, if (st.hit_age < st.held_for) 0 else p.vel.length());
        }
        downwash.under(r, fx, v, st.since);
        return;
    }
    if (tennis.state.phase == .point) pointDust(fx, v);
    if (tennis.ball(g) != null) marks(fx, v);
}

pub fn glow(plain: Fx, v: View, g: *const Game) void {
    if (!showing(g)) return;
    if (!style.legacy) {
        const st = &tennis.state;
        downwash.glow(plain, v, st.since);
        stringfx.glow(plain, v, st.since);
        silk.trails(v, st.since, exposure);
        if (proxy) |obj| {
            const age = (st.since - obj.start) / 0.195;
            if (age >= 0 and age < 1) silk.halo(v, obj.at.add(.{ .y = ball_radius * (1 - age) }), obj.id, 1 - 0.48 * age, exposure * (1 - age));
        }
        const ball = tennis.ball(g) orelse return;
        const at = @import("courtball.zig").visual(ball.pos);
        const id = st.prism.id;
        if (!gfx.sphereVisible(at, 1.5)) return;
        const floor = floorBelow(at);
        const height = @max(0, at.y - floor.y);
        if (height < 1.4) pool(plain, floor, 0.36 + 0.24 * height, style.rgb(id), 0.39 * exposure * (1 - height / 1.4));
        const flare = if (st.phase == .rally) math.clamp01(1 - st.hit_age / 0.14) else 0;
        silk.halo(v, at, id, 1, exposure * (1 + 0.24 * flare));
        return;
    }
    const fx = lit(plain);
    groundLights(fx, g.time);
    const p = tennis.ball(g) orelse return;
    const st = &tennis.state;
    const close = if (st.phase == .rally) math.clamp01(1 - st.hit_age / 0.16) else 0;
    const flare = close * close;
    const hue = if (st.prism.perfect) mix(tone, gold, close) else tone;
    const ready = tennis.returnLight();
    const core = mix(hue, white, 0.24 + 0.26 * flare + 0.24 * ready);
    const floor = floorBelow(p.pos);
    const up = @max(0, p.pos.y - floor.y);

    if (st.phase == .rally) {
        trail(plain, v, p.pos);
        sparks(fx, v, p.pos);
        if (close > 0) swooshes(g, plain, true);
    }
    pool(fx, floor, 0.6 + 0.38 * up, hue, 0.43 / (1 + up * up));
    netShine(fx, v, p.pos, hue, 0.36 + 0.36 * flare);
    fx_mod.sprite(fx, v, p.pos, 0.91 + 0.27 * flare, hue, 0.64 + 0.18 * flare + 0.10 * ready);
    fx_mod.sprite(fx, v, p.pos, 0.59 + 0.11 * flare, core, 0.65 + 0.22 * flare + 0.10 * ready);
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

// Diagnostic cameras follow the same simulated shot, after the player's view
// and controls have been evaluated. Only reachable under DF_TEST.
pub fn review(g: *const Game, base: game_mod.View) game_mod.View {
    if (!showing(g)) return base;
    const mode = std.c.getenv("DF_COURTVIEW") orelse return base;
    const st = &tennis.state;
    const c = st.court;
    const a = st.court.across;
    const b = st.court.along;
    const unit: Vec3 = .{ .y = 1 };
    var target: Vec3 = undefined;
    var offset: Vec3 = undefined;
    switch (mode[0]) {
        'f' => {
            target = if (proxy) |p| p.at else st.landing;
            if (st.phase == .rally and st.due() < 0.65) target = st.landing;
            target.y = tennis.floorY(target) + 0.12;
            offset = a.scale(-0.68).add(b.scale(if (c.local(target)[1] > 0) -0.73 else 0.73)).add(unit.scale(0.54));
        },
        'h' => {
            if (st.prism.strikes == 0) return base;
            target = st.hit_at.add(st.hit_way.scale(0.11));
            const depth = c.local(target)[1];
            const ahead = @min(0.91, @max(0.08, @abs(depth) - 0.18));
            offset = a.scale(if (ahead < 0.72) 1.06 else 0.78).add(b.scale(if (depth > 0) -ahead else ahead)).add(unit.scale(0.38));
        },
        'b' => {
            const p = tennis.ball(g) orelse return base;
            target = p.pos.sub(p.vel.normalize().scale(0.22));
            offset = a.scale(0.98).add(b.scale(0.1)).add(unit.scale(0.27));
        },
        else => return base,
    }
    var out = base;
    out.shoulder = target.add(offset).sub(base.eye);
    out.shoulder_distance = out.shoulder.length();
    out.forward = offset.normalize().scale(-1);
    out.right = out.forward.cross(unit).normalize();
    out.up = out.right.cross(out.forward);
    out.shoulder_width = @import("thirdcam.zig").widthFor(48, @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight()))));
    return out;
}
