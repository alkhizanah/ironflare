const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const audio = @import("audio.zig");
const haptics = @import("haptics.zig");
const game_mod = @import("game.zig");
const dronemodels = @import("dronemodels.zig");
const dronetape = @import("dronetape.zig");

const math = shared.math;
const drone = shared.drone;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const View = game_mod.View;

pub const inside_for: f32 = 1.15;
pub const card_after: f32 = 2.6;

const gravity: f32 = 9.81;
const smoke_for: f32 = 9;
const whirl_side = 256;

const Blade = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, b: Basis = .world, axis: Vec3 = .{ .y = 1 }, spin: f32 = 0, still: bool = false };

pub const Spark = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, life: f32 = 0, total: f32 = 1 };

pub var on = false;
pub var age: f32 = 0;
pub var sparks: [48]Spark = @splat(.{});

var kind: dronemodels.Kind = .racer;
var body: Basis = .world;
var turn: Vec3 = .{};
var blades: [dronemodels.max_hubs]Blade = @splat(.{});
var flung: usize = 0;
var loose = false;
var burst = false;
var normal: Vec3 = .{ .y = 1 };
var seat: ?Vec3 = null;
var smoke_wait: f32 = 0;
var crackle: f32 = 0;
var prng = std.Random.DefaultPrng.init(19);
var whirl: [2]?rl.Texture2D = @splat(null);

fn rand() f32 {
    return prng.random().float(f32);
}

fn any(size: f32) Vec3 {
    return .{ .x = (rand() - 0.5) * 2 * size, .y = (rand() - 0.5) * 2 * size, .z = (rand() - 0.5) * 2 * size };
}

fn spun(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn rolled(b: Basis, by: Vec3, dt: f32) Basis {
    const rate = by.length();

    if (rate < 1e-3) return b;

    const axis = by.scale(1 / rate);
    const z = spun(b.z, axis, rate * dt).normalize();
    const x = spun(b.y, axis, rate * dt).cross(z).normalize();

    return .{ .x = x, .y = z.cross(x), .z = z };
}

pub fn begin(g: *Game, st: *const drone.State, of: dronemodels.Kind, look: Basis, blown: bool) void {
    const hit = if (st.impact > 0) st.struck else Vec3{ .y = 1 };
    const speed = if (st.impact > 0) st.entry else st.vel;

    on = true;
    age = 0;
    kind = of;
    body = look;
    burst = blown;
    normal = hit;
    seat = null;
    smoke_wait = 0;
    crackle = 0.3;

    const lever = hit.cross(speed);

    turn = lever.scale(0.35).add(any(3.5));

    const rate = turn.length();

    if (rate > 11) turn = turn.scale(11 / rate);

    @import("dronereplay.zig").note(.{ .what = .crash, .pos = st.pos, .dir = speed, .normal = hit, .size = if (blown) 0 else 1.8 });
    shatter(g, st.pos, speed, hit, look);

    if (!blown) thud();

    haptics.play(.wreck, 1);
}

fn thud() void {
    audio.cue(.crash, null, 0.95, 1.05);
    audio.cue(.crash_metal, null, 0.8, 1.25);
    audio.cue(.glass_break, null, 0.35, 1.3);
}

fn shatter(g: *Game, pos: Vec3, speed: Vec3, hit: Vec3, look: Basis) void {
    flung = dronemodels.blades(kind);
    loose = true;

    for (blades[0..flung], 0..) |*b, i| {
        const at = dronemodels.hubAt(kind, i, pos, look);
        const out = at.sub(pos).normalize();

        b.* = .{ .pos = at, .b = dronemodels.hubBasis(kind, i, look), .axis = any(1).add(.{ .y = 0.2 }).normalize(), .spin = 14 + rand() * 26, .vel = speed.scale(0.25).add(out.scale(3 + rand() * 4)).add(hit.scale(3 + rand() * 4)).add(.{ .y = 1.5 + rand() * 2.5 }) };
    }

    for (&sparks) |*s| {
        const life = 0.35 + rand() * 0.75;

        s.* = .{ .pos = pos, .vel = hit.scale(2 + rand() * 6).add(any(5)).add(speed.sub(hit.scale(speed.dot(hit))).scale(0.35)), .life = life, .total = life };
    }

    for (0..7) |_| {
        g.puffs.spawn(.{ .pos = pos.add(any(0.25)), .vel = hit.scale(1 + rand() * 2).add(any(1.6)), .life = 1.1 + rand(), .total = 2, .size = 0.25 + rand() * 0.2, .grow = 3.4, .shade = 60 + rand() * 60, .drag = 3, .rise = 0.7 });
    }
}

pub fn pose() Basis {
    return body;
}

pub fn wipe() void {
    loose = false;
    sparks = @splat(.{});
}

pub fn splash(g: *Game, pos: Vec3, speed: Vec3, hit: Vec3, look: Basis, of: dronemodels.Kind) void {
    kind = of;
    shatter(g, pos, speed, hit, look);
    thud();
}

pub fn glow(dt: f32) void {
    if (loose) for (blades[0..flung]) |*b| flyBlade(b, dt);

    fall(dt);
}

fn fall(dt: f32) void {
    for (&sparks) |*s| {
        if (s.life <= 0) continue;

        s.life -= dt;
        s.vel.y -= gravity * dt;
        s.pos = s.pos.add(s.vel.scale(dt));

        const floor = land(s.pos) + 0.02;

        if (s.pos.y < floor) {
            s.pos.y = floor;
            s.vel = .{ .x = s.vel.x * 0.5, .y = @abs(s.vel.y) * 0.35, .z = s.vel.z * 0.5 };
        }
    }
}

pub fn stop() void {
    on = false;
    sparks = @splat(.{});
    flung = 0;
    loose = false;
}

fn land(pos: Vec3) f32 {
    return @max(terrain.height(pos.x, pos.z), terrain.waterSurface(pos.x, pos.z) orelse -1e9);
}

fn flyBlade(b: *Blade, dt: f32) void {
    if (b.still) return;

    b.vel.y -= gravity * dt;

    const move = b.vel.scale(dt);
    const far = move.length();

    if (far > 1e-4) {
        const dir = move.scale(1 / far);

        if (movement.raycast(world.pieces, b.pos, dir, far + 0.05)) |h| {
            b.pos = b.pos.add(dir.scale(@max(0, h.t - 0.05)));
            b.vel = b.vel.sub(h.normal.scale(b.vel.dot(h.normal) * 1.4)).scale(0.6);
            b.spin *= 0.55;

            if (h.normal.y > 0.6 and b.vel.length() < 1.3) {
                b.still = true;
                b.pos.y += 0.02;

                const flat = b.b.z.sub(h.normal.scale(b.b.z.dot(h.normal))).normalize();

                b.b = .{ .x = h.normal.cross(flat).normalize(), .y = h.normal, .z = flat };
            }
        } else b.pos = b.pos.add(move);
    }

    b.b = rolled(b.b, b.axis.scale(b.spin), dt);
}

pub fn step(g: *Game, st: *const drone.State, dt: f32) void {
    if (!on) return;

    age += dt;

    glow(dt);
    body = rolled(body, turn, dt);

    if (st.impact > 0.3) {
        const kick = st.struck.cross(st.entry).scale(0.4);

        turn = turn.scale(0.45).add(kick);

        if (st.impact > 2.5 and age > 0.12) audio.cue(.hit_metal, st.pos, 0.5, 0.8 + rand() * 0.2);
    }

    const resting = st.vel.length() < 1.2 and st.pos.y - land(st.pos) < drone.radius + 0.1;

    turn = turn.scale(@exp(-dt * (if (resting) @as(f32, 9) else 0.5)));

    smoke(g, st, dt);

    if (seat == null and age >= insideFor()) seat = pickSeat(st.pos);
}

fn insideFor() f32 {
    return if (burst) 0.12 else inside_for;
}

fn smoke(g: *Game, st: *const drone.State, dt: f32) void {
    if (age > smoke_for or burst) return;

    smoke_wait -= dt;
    crackle -= dt;

    if (smoke_wait <= 0) {
        const ease = 1 - age / smoke_for;

        smoke_wait = 0.07 + 0.12 * (1 - ease);
        g.puffs.spawn(.{ .pos = st.pos.add(any(0.08)).add(.{ .y = 0.1 }), .vel = .{ .x = (rand() - 0.5) * 0.4, .y = 0.9 + rand() * 0.5, .z = (rand() - 0.5) * 0.4 }, .life = 1.8, .total = 1.8, .size = 0.14 + 0.12 * ease, .grow = 3.2, .shade = 52 + rand() * 30, .drag = 0.8, .rise = 0.8 });
    }

    if (crackle > 0 or age > 4) return;

    crackle = 0.25 + rand() * 0.7;

    var made: usize = 0;

    for (&sparks) |*s| {
        if (s.life > 0 or made >= 6) continue;

        made += 1;
        s.* = .{ .pos = st.pos.add(any(0.12)), .vel = any(1.8).add(.{ .y = 1.8 }), .life = 0.3 + rand() * 0.3, .total = 0.6 };
    }
}

fn pickSeat(at: Vec3) Vec3 {
    var best: Vec3 = at.add(.{ .y = 3 });
    var room: f32 = 0;
    const from = std.math.atan2(normal.x, normal.z);
    const mid = at.add(.{ .y = 0.35 });

    for (0..9) |i| {
        const k: f32 = @floatFromInt(i);
        const side: f32 = if (i % 2 == 0) 1 else -1;
        const a = from + side * @ceil(k / 2) * 0.7 + 0.35;
        const dir = (Vec3{ .x = @sin(a) * 2.7, .y = 1.25, .z = @cos(a) * 2.7 }).normalize();
        const clear = if (movement.raycast(world.pieces, mid, dir, 2.2)) |h| h.t - 0.3 else 2.2 - k * 0.02;

        if (clear <= room) continue;

        room = clear;
        best = mid.add(dir.scale(@max(clear, 0.5)));
    }

    return best;
}

pub fn view(eye: Vec3) View {
    if (seat) |from| {
        const t = age - insideFor();
        const away = from.sub(eye);
        const slow = spun(away, .{ .y = 1 }, 0.05 * t).scale(1 + 0.03 * @min(t, 6));
        const at = eye.add(slow);
        const look = eye.add(.{ .y = 0.12 }).sub(at).normalize();
        const side = look.cross(math.up).normalize();

        return .{ .eye = at, .forward = look, .right = side, .up = side.cross(look), .muzzle = eye };
    }

    return .{ .eye = eye, .forward = body.z.neg(), .right = body.x, .up = body.y, .muzzle = eye };
}

pub fn outside() bool {
    return on and seat != null;
}

pub fn flash() f32 {
    if (!on) return 0;

    return math.clamp01(1 - age / 0.16);
}

pub fn static() f32 {
    if (!on or outside()) return 0;

    const late = math.clamp01((age - inside_for + 0.45) / 0.4);
    const jolt = math.clamp01(1 - age / 0.35) * 0.7;

    return @max(jolt, 0.18 + 0.82 * late);
}

pub fn gain() f32 {
    if (!on or outside()) return 1;

    return 1 - 0.85 * math.clamp01((age - inside_for + 0.16) / 0.16);
}

pub fn drawBlades(r: *gfx.Renderer) void {
    if (!loose) return;

    for (blades[0..flung], 0..) |b, i| {
        if (gfx.sphereVisible(b.pos, 0.3)) dronemodels.drawBlade(r, kind, i, b.pos, b.b);
    }
}

pub fn draw(r: *gfx.Renderer, at: Vec3, eye: Vec3) void {
    if (!on) return;

    drawBlades(r);

    if (burst) return;

    if (outside()) {
        if (gfx.sphereVisible(at, 0.6)) dronemodels.drawWith(r, kind, at.sub(.{ .y = drone.radius - 0.12 }), body, .{ .gone = true }, dronetape.wreckLod(at.sub(eye).length()));

        return;
    }

    if (r.phase == .main) dronemodels.drawMounted(r, kind, eye, body, .{ .gone = true });
}

pub fn whirlTexture(mounted: bool) rl.Texture2D {
    const held = &whirl[@intFromBool(mounted)];
    if (held.*) |t| return t;

    var pixels: [whirl_side * whirl_side * 4]u8 = undefined;

    for (0..whirl_side) |j| {
        for (0..whirl_side) |i| {
            const x = (@as(f32, @floatFromInt(i)) + 0.5) / whirl_side * 2 - 1;
            const y = (@as(f32, @floatFromInt(j)) + 0.5) / whirl_side * 2 - 1;
            const r = @sqrt(x * x + y * y);
            const lap = std.math.atan2(y, x) * 1.5 / std.math.pi;
            const tail = lap - @floor(lap);
            const front = math.clamp01(tail / 0.05);
            const blade = 0.8 * @exp(-tail * 6.5) * front * math.clamp01((r - 0.08) / 0.1);
            const rim = 0.08 * math.clamp01((r - 0.9) / 0.05);
            const haze = 0.16 + rim;
            const inside = math.clamp01((0.985 - r) / 0.03) * math.clamp01((r - 0.1) / 0.06);
            const alpha = if (mounted)
                inside * math.clamp01((r - 0.77) / 0.16) * (0.045 + 0.13 * blade)
            else
                inside * (1 - (1 - haze) * (1 - blade));
            const tone = (haze * 142 + blade * 36) / (haze + blade);
            const at = (j * whirl_side + i) * 4;

            pixels[at] = @intFromFloat(tone);
            pixels[at + 1] = @intFromFloat(tone * 1.02);
            pixels[at + 2] = @intFromFloat(tone * 1.06);
            pixels[at + 3] = @intFromFloat(alpha * 255);
        }
    }

    const img: rl.Image = .{ .data = &pixels, .width = whirl_side, .height = whirl_side, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    var t = rl.LoadTextureFromImage(img);

    rl.GenTextureMipmaps(&t);
    rl.SetTextureFilter(t, rl.TEXTURE_FILTER_TRILINEAR);
    held.* = t;

    return t;
}
