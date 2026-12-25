const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const vehicleart = @import("vehicleart.zig");
const nitro = @import("nitro.zig");
const speedfx = @import("speedfx.zig");
const pvs = @import("pvs.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const fxlib = @import("fx.zig");
const crash = @import("crash.zig");

const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const vehicle = shared.vehicle;
const rush = shared.rush;
const ramps = shared.ramps;
const terrain = shared.terrain;
const race = shared.race;
const movement = shared.movement;
const Tier = rush.Tier;

const Rgb = [3]f32;

pub const View = struct { eye: Vec3, forward: Vec3, right: Vec3, up: Vec3 };

const tile_size = 128;
const tile_count = 16;

const Tile = enum(u8) { glow, flame, bolt, ring, streak, flare, smoke, ribbon, cloud, cloud2, cloud3, cloud4, jet, lick, fire, mist };

var atlas: ?rl.Texture2D = null;
var noise: ?rl.Texture2D = null;

const Wrap = struct {
    shader: rl.Shader,
    material: rl.Material,
    view: c_int,
    tone: c_int,
    wrap: c_int,
    hot: c_int,
    scale: c_int,
    lines: c_int,
    body: c_int,
    lamp: c_int,
};

var wrap_state: ?Wrap = null;

const wrap_vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\uniform mat4 mvp;
    \\uniform float wrapScale;
    \\out highp vec3 lp;
    \\out vec3 ln;
    \\void main() {
    \\    lp = vertexPosition * wrapScale;
    \\    ln = vertexNormal;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const wrap_fs =
    \\#version 330
    \\in highp vec3 lp;
    \\in vec3 ln;
    \\out vec4 finalColor;
    \\uniform sampler2D texture0;
    \\uniform highp vec3 eyeLocal;
    \\uniform vec4 tone;
    \\uniform highp vec2 wrap;
    \\uniform vec3 hot;
    \\uniform float lines;
    \\uniform vec3 body;
    \\uniform vec4 lamp;
    \\float thin(highp float x, float px) {
    \\    float d = 0.5 - abs(fract(x) - 0.5);
    \\    return 1.0 - smoothstep(px * 0.5, px * 1.5, d / max(fwidth(x), 0.0001));
    \\}
    \\void main() {
    \\    vec3 n = normalize(ln);
    \\    vec3 e = normalize(eyeLocal - lp);
    \\    float rim = 1.0 - abs(dot(n, e));
    \\    vec3 panel = lp / body;
    \\    if (lines > 0.8) {
    \\        highp vec2 uv = vec2(panel.x * 1.7 + panel.y * 0.35, panel.z * 0.45 - panel.y * 0.22 + wrap.x * 0.45);
    \\        float flow = texture(texture0, uv).r;
    \\        float side = smoothstep(0.12, 0.48, abs(panel.x));
    \\        float tongue = 1.0 - smoothstep(0.015, 0.075, abs(flow - 0.62));
    \\        float crest = tongue * tongue;
    \\        float alpha = tone.a * side * (0.46 * tongue + 0.07 * rim * rim);
    \\        finalColor = vec4(mix(tone.rgb, hot, crest) * alpha, alpha);
    \\        return;
    \\    }
    \\    float sil = 1.0 - smoothstep(gl_FrontFacing ? 0.9 : 0.4, gl_FrontFacing ? 1.0 : 0.75, rim);
    \\    float heat = lamp.a * smoothstep(0.55, 0.95, -panel.z * 2.0) * (1.0 - smoothstep(0.0, 0.75, panel.y)) * smoothstep(0.45, 0.9, -n.z) * (1.0 - 0.6 * smoothstep(0.4, 0.95, abs(panel.x) * 2.0));
    \\    vec4 result = vec4(lamp.rgb * heat * 0.45, heat * 0.3);
    \\    // Uncharged blue, yellow and orange wraps only illuminate the tail lamps.
    \\    if (lines <= 0.6 && wrap.y == 0.0) {
    \\        finalColor = result * sil;
    \\        return;
    \\    }
    \\    float neon = smoothstep(0.6, 1.0, lines);
    \\    float outer = max(smoothstep(0.78, 0.92, abs(panel.x) * 2.0), smoothstep(1.18, 1.3, panel.y));
    \\    float waver = 0.7 + 0.6 * texture(texture0, vec2(lp.x * 0.21 + lp.z * 0.13, lp.y * 0.4 - wrap.x * 1.1)).r;
    \\    float rimEdge = smoothstep(0.78, 0.96, rim);
    \\    float edge = rimEdge * outer * mix(waver, 1.0, neon) * max(neon, step(0.001, wrap.y));
    \\    float halo = neon > 0.001 ? rimEdge * neon : 0.0;
    \\    float back = smoothstep(0.3, 0.7, -n.z);
    \\    vec3 glow = tone.rgb * (edge * (0.95 - 0.75 * lines) + halo * 0.15);
    \\    glow += vec3(1.0, 0.28, 0.76) * (halo * 0.9);
    \\    glow += vec3(1.0, 0.32, 0.82) * (1.0 - smoothstep(0.2, 0.8, panel.y)) * (0.4 + 0.6 * back) * tone.a * 1.3 * neon;
    \\    float ripple = wrap.y > 0.001 ? thin(lp.y * 7.0 - wrap.x * 6.0, 1.4) * wrap.y * (1.0 - lines * 0.65) : 0.0;
    \\    result.rgb += glow * tone.a + hot * ripple * 0.09;
    \\    finalColor = result * sil;
    \\}
;

const Spark = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, life: f32 = 0, total: f32 = 1, size: f32 = 0.05, color: Rgb = .{ 255, 200, 120 }, fall: f32 = 14, ember: bool = false, cool: f32 = 1, spin: f32 = 0, tail: f32 = 0.045 };
const Puff = struct { pos: Vec3 = .{}, vel: Vec3 = .{}, life: f32 = 0, total: f32 = 1, size: f32 = 0.5, grow: f32 = 1, shade: Rgb = .{ 120, 112, 104 }, alpha: f32 = 0.6, soft: bool = false, kind: u8 = 0, angle: f32 = 0, turn: f32 = 0, warm: f32 = 0, low: bool = false };
const Burst = struct { slot: u8 = 0, tier: Tier = .off, age: f32 = 9, seed: f32 = 0 };
const Blast = struct { pos: Vec3 = .{}, age: f32 = 9, color: Rgb = .{ 255, 220, 180 }, size: f32 = 1 };

const spark_cap = 384;
const puff_cap = 192;
const burst_cap = 12;
const blast_cap = 10;

var sparks: [spark_cap]Spark = @splat(.{});
var spark_head: usize = 0;
var puffs: [puff_cap]Puff = @splat(.{});
var puff_head: usize = 0;
var bursts: [burst_cap]Burst = @splat(.{});
var burst_head: usize = 0;
var blasts: [blast_cap]Blast = @splat(.{});
var blast_head: usize = 0;

const trail_cap = 42;

const Aura = struct { level: f32 = 0, tier: Tier = .off, color: Rgb = .{ 0, 0, 0 }, hot: Rgb = .{ 0, 0, 0 }, length: f32 = 0, width: f32 = 0, strength: f32 = 0, lines: f32 = 0 };

var auras: [race.racer_count]Aura = @splat(.{});
var pipes: [vehicle.count]?Vec3 = @splat(null);

fn shape(t: Tier) Aura {
    return switch (t) {
        .off => .{},
        .yellow => .{ .color = tierColor(t), .hot = hotColor(t), .length = 1.5, .width = 0.34, .strength = 0, .lines = 0 },
        .blue => .{ .color = tierColor(t), .hot = hotColor(t), .length = 2.9, .width = 0.54, .strength = 0.68, .lines = 0.25 },
        .orange => .{ .color = tierColor(t), .hot = hotColor(t), .length = 3.4, .width = 0.64, .strength = 0.48, .lines = 0.15 },
        .shock => .{ .color = tierColor(t), .hot = hotColor(t), .length = 1.7, .width = 0.42, .strength = 0.64, .lines = 1 },
    };
}

fn lean(a: *Aura, t: Tier, dt: f32) void {
    if (t == .off) {
        a.level = @max(0, a.level - dt * (if (a.tier == .shock) @as(f32, 2.2) else 4.5));

        if (a.level == 0) a.tier = .off;

        return;
    }

    const goal = shape(t);

    if (a.tier == .off) a.* = goal;

    a.tier = t;
    a.level = @min(1, a.level + dt * 9);

    const k = @min(1, dt * (if (t == .shock) @as(f32, 6) else 11));

    for (&a.color, goal.color) |*c, want| c.* += (want - c.*) * k;
    for (&a.hot, goal.hot) |*c, want| c.* += (want - c.*) * k;

    a.length += (goal.length - a.length) * k;
    a.width += (goal.width - a.width) * k;
    a.strength += (goal.strength - a.strength) * k;
    a.lines += (goal.lines - a.lines) * k;
}
const Mark = struct { pos: [2]Vec3 = .{ .{}, .{} }, age: f32 = 9, tier: Tier = .off, joined: bool = false, lit: f32 = 1 };
const Trail = struct { marks: [trail_cap]Mark = @splat(.{}), head: usize = 0, live: bool = false };

var trails: [race.racer_count]Trail = @splat(.{});

const skid_cap = 96;
const skid_life: f32 = 8;
const skid_step: f32 = 0.7;
const skid_reach: f32 = 75;
const Skid = struct { pos: [4]Vec3 = @splat(.{}), wheels: u8 = 0, age: f32 = 99, joined: bool = false, dark: f32 = 0 };
const Skids = struct { marks: [skid_cap]Skid = @splat(.{}), head: usize = 0, live: bool = false };

var skids: [race.racer_count]Skids = @splat(.{});

const chunk_cap = 10;
const Chunk = struct { mesh: rl.Mesh, material: rl.Material, centre: Vec3, radius: f32 };
const Chunks = struct { items: [chunk_cap]Chunk = undefined, count: usize = 0 };

var chunks: [vehicle.count]Chunks = @splat(.{});

const piece_cap = chunk_cap + 4;
const Piece = struct { part: u8 = 0, pos: Vec3 = .{}, vel: Vec3 = .{}, axis: Vec3 = .{ .y = 1 }, angle: f32 = 0, rate: f32 = 0, basis: Basis = Basis.world, radius: f32 = 0.3, resting: bool = false, size: f32 = 1 };
const Wreck = struct { age: f32 = 9, kind: u8 = 0, count: usize = 0, pieces: [piece_cap]Piece = @splat(.{}), smoke: f32 = 0 };

const wreck_cap = 4;
const wreck_life: f32 = 3.6;
const front_wheel: u8 = 100;
const rear_wheel: u8 = 101;

var wrecks: [wreck_cap]Wreck = @splat(.{});
var wreck_head: usize = 0;

var ramp_meshes: [ramps.max]?rl.Mesh = @splat(null);
var ramps_stale = true;
var bottle_mesh: ?rl.Mesh = null;
var rng: u32 = 0x2545F491;
var clock: f32 = 0;

pub const Pass = enum { all, world, hero };

pub var pass: Pass = .all;

const fire_lead: f32 = 0.55;
const Burning = struct { event: rush.Event, age: f32 = 0, next_smoke: f32 = 0 };
var burning: [race.racer_count]?Burning = @splat(null);

pub fn showBurningCar(car: vehicle.Vehicle, slot: usize) vehicle.Vehicle {
    if (slot >= burning.len or burning[slot] == null) return car;

    var shown = car;
    shown.rush.wreck = 0;
    return shown;
}

fn drawn(slot: usize) bool {
    return switch (pass) {
        .all => true,
        .world => slot != driving.seat,
        .hero => slot == driving.seat,
    };
}
var spark_clock: f32 = 0;

pub fn rand() f32 {
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;

    return @as(f32, @floatFromInt(rng & 0xFFFFFF)) / 16777216.0;
}

pub fn spread(k: f32) f32 {
    return (rand() * 2 - 1) * k;
}

fn hash(seed: f32, i: f32) f32 {
    const s = @sin(seed * 12.9898 + i * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn burnLeft(car: vehicle.Vehicle) f32 {
    return car.nitro * rush.tune(car.rush.tier).burn;
}

fn smooth(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

pub fn reset() void {
    sparks = @splat(.{});
    puffs = @splat(.{});
    bursts = @splat(.{});
    blasts = @splat(.{});
    trails = @splat(.{});
    skids = @splat(.{});
    wrecks = @splat(.{});
    burning = @splat(null);
    auras = @splat(.{});
    ramps_stale = true;
    vehicleart.salvage = &salvage;
    crash.reset();
    // Prepare the shader and its noise texture before a visible boost.
    if (@import("assets.zig").mobile) _ = wrapper();
}

fn tierColor(t: Tier) Rgb {
    return switch (t) {
        .off => .{ 255, 255, 255 },
        .yellow => .{ 255, 150, 215 },
        .blue => .{ 30, 170, 255 },
        .orange => .{ 255, 66, 8 },
        .shock => .{ 236, 8, 192 },
    };
}

fn hotColor(t: Tier) Rgb {
    return switch (t) {
        .off => .{ 255, 255, 255 },
        .yellow => .{ 255, 120, 215 },
        .blue => .{ 190, 245, 255 },
        .orange => .{ 255, 186, 84 },
        .shock => .{ 255, 120, 235 },
    };
}

pub fn spark(s: Spark) void {
    sparks[spark_head % spark_cap] = s;
    spark_head +%= 1;
}

pub fn puffAt(p: Puff) void {
    puffs[puff_head % puff_cap] = p;
    puff_head +%= 1;
}

pub fn landPuff(pos: Vec3, vel: Vec3, life: f32, size: f32, grow: f32, shade: Rgb, alpha: f32) void {
    puffAt(.{ .pos = pos, .vel = vel, .life = life, .total = life, .size = size, .grow = grow, .shade = shade, .alpha = alpha, .soft = true, .kind = tyre_kind });
}

fn blast(pos: Vec3, color: Rgb, size: f32) void {
    blasts[blast_head % blast_cap] = .{ .pos = pos, .age = 0, .color = color, .size = size };
    blast_head +%= 1;
}

pub fn shower(pos: Vec3, vel: Vec3, count: usize, color: Rgb, speed: f32, life: f32) void {
    for (0..count) |_| {
        const d = (Vec3{ .x = spread(1), .y = rand() * 1.1 - 0.1, .z = spread(1) }).normalize();

        spark(.{ .pos = pos, .vel = vel.scale(0.4 + rand() * 0.5).add(d.scale(speed * (0.35 + rand()))), .life = life * (0.4 + rand() * 0.8), .total = life, .size = 0.035 + rand() * 0.05, .color = color });
    }
}

pub fn damage(at: Vec3, vel: Vec3, hurt: f32) void {
    const heavy = hurt > 0.75;
    const shade: Rgb = if (heavy) .{ 58, 54, 52 } else .{ 168, 164, 160 };

    puffAt(.{ .pos = at.add(.{ .x = spread(0.25), .y = spread(0.15), .z = spread(0.25) }), .vel = vel.scale(0.25).add(.{ .x = spread(0.8), .y = 0.8 + rand(), .z = spread(0.8) }), .life = 0.7 + rand() * 0.4, .total = 1.1, .size = 0.45, .grow = if (heavy) 1.6 else 1.2, .shade = shade, .alpha = if (heavy) 0.5 else 0.35, .soft = true, .kind = soft_kind, .angle = rand() * 6.28, .turn = spread(1) });

    if (heavy and rand() < 0.45) spark(.{ .pos = at, .vel = vel.scale(0.6).add(.{ .x = spread(1), .y = 0.5 + rand() * 1.5, .z = spread(1) }), .life = 0.2 + rand() * 0.2, .total = 0.4, .size = 0.35 + rand() * 0.25, .fall = -2, .ember = true, .cool = 0.8, .spin = rand() * 6.28 });
}

pub const soft_kind: u8 = @backingInt(Tile.fire) - @backingInt(Tile.cloud);

pub fn explode(at: Vec3, vel: Vec3, scale: f32) void {
    blast(at.add(.{ .y = 0.4 }), .{ 255, 206, 140 }, 0.5 * scale);
    shower(at, vel, @intFromFloat(40 * @min(scale, 1.5)), .{ 255, 176, 80 }, 13 * scale, 0.9);
    shower(at, vel, @intFromFloat(18 * @min(scale, 1.5)), .{ 255, 236, 200 }, 17 * scale, 0.5);

    for (0..3) |_| {
        spark(.{ .pos = at.add(.{ .x = spread(0.3), .y = 0.2 + spread(0.2), .z = spread(0.3) }), .vel = vel.scale(0.3).add(.{ .x = spread(1.5), .y = 1 + rand() * 1.5, .z = spread(1.5) }), .life = 0.4 + rand() * 0.15, .total = 0.55, .size = (1.2 + rand() * 0.4) * scale, .fall = -2, .ember = true, .cool = 0.6, .spin = rand() * 6.28 });
    }

    for (0..12) |_| {
        const out = (Vec3{ .x = spread(1), .y = rand() * 0.8, .z = spread(1) }).normalize();
        const life = 0.55 + rand() * 0.35;

        spark(.{ .pos = at.add(out.scale(0.5 * scale)), .vel = vel.scale(0.35).add(out.scale((2.5 + rand() * 3) * scale)).add(.{ .y = 1 + rand() * 1.5 }), .life = life, .total = life, .size = (0.75 + rand() * 0.6) * scale, .fall = -2.5, .ember = true, .cool = 0.9 + rand() * 0.3, .spin = rand() * 6.28 });
    }

    for (0..4) |_| {
        const life = 0.9 + rand() * 0.3;

        puffAt(.{ .pos = at.add(.{ .x = spread(0.5), .y = 0.2 + rand() * 0.4, .z = spread(0.5) }), .vel = vel.scale(0.15).add(.{ .x = spread(1.2), .y = 0.8 + rand(), .z = spread(1.2) }), .life = life, .total = life, .size = 1.5 * scale, .grow = 1.8 * scale, .shade = .{ 70, 62, 58 }, .alpha = 0.5, .soft = true, .kind = soft_kind, .angle = rand() * 6.28, .turn = spread(0.6), .warm = 0.45 });
    }

    for (0..7) |_| {
        const life = 1.3 + rand() * 0.6;

        puffAt(.{ .pos = at.add(.{ .x = spread(1.0), .y = 0.4 + rand() * 0.6, .z = spread(1.0) }), .vel = vel.scale(0.15).add(.{ .x = spread(2), .y = 1.4 + rand() * 1.6, .z = spread(2) }), .life = life, .total = life, .size = (1.2 + rand() * 0.5) * scale, .grow = 2.6 * scale, .shade = .{ 104, 98, 92 }, .alpha = 0.34, .soft = true, .kind = soft_kind, .angle = rand() * 6.28, .turn = spread(0.8), .warm = 0.3 });
    }
}

pub fn wreckBlast(at: Vec3, vel: Vec3) void {
    explode(at, vel, 1);
    shower(at, vel, 22, .{ 255, 210, 140 }, 18, 0.55);
}

fn heat(t: f32) Rgb {
    if (t < 0.25) return mix(.{ 255, 222, 160 }, .{ 255, 150, 54 }, t / 0.25);
    if (t < 0.6) return mix(.{ 255, 150, 54 }, .{ 226, 74, 24 }, (t - 0.25) / 0.35);

    return mix(.{ 226, 80, 26 }, .{ 110, 30, 12 }, std.math.clamp((t - 0.6) / 0.4, 0, 1));
}

pub fn event(g: *const Game, e: rush.Event) void {
    const car = g.vehicles[e.from];

    switch (e.kind) {
        .boost => {
            if (e.tier == .off) return;

            bursts[burst_head % burst_cap] = .{ .slot = e.from, .tier = e.tier, .age = 0, .seed = rand() * 91 };
            burst_head +%= 1;

            if (e.tier == .shock) {
                ring(car, e.from == driving.seat);

                if (nitro.skip & 4194304 == 0) rivals(g, e.from);
            }
        },
        .wreck => {
            if (nitro.extras and e.to < burning.len and !g.vehicles[e.to].twoWheeled()) {
                burning[e.to] = .{ .event = e };
            } else finishWreck(g, e);
        },
        .pickup => {
            shower(e.at, car.forward().scale(car.speed), 18, .{ 90, 220, 255 }, 6, 0.5);
            blast(e.at, .{ 120, 220, 255 }, 0.7);
        },
        .launch => shower(car.pos, car.forward().scale(car.speed), 12, .{ 255, 200, 120 }, 5, 0.4),
        .land => {
            const side = car.right();
            const dust = fxlib.dustColor();

            for (0..12) |i| {
                const k: f32 = if (i % 2 == 0) -1 else 1;
                const at = car.pos.add(side.scale(k * car.spec().width * 0.5)).add(car.forward().scale(spread(car.spec().length * 0.45))).add(.{ .y = 0.2 });

                puffAt(.{ .pos = at, .vel = car.forward().scale(car.speed * 0.45).add(side.scale(k * (1.5 + rand() * 3))).add(.{ .y = rand() * 1.4 }), .life = 0.6 + rand() * 0.4, .total = 1, .size = 0.5, .grow = 2.4, .shade = dust, .alpha = 0.5, .low = true });
            }
        },
        .knock => {
            blast(e.at, .{ 255, 150, 225 }, 1.1);
            shower(e.at, e.vel, 26, .{ 255, 170, 230 }, 12, 0.5);

            for (0..6) |_| {
                puffAt(.{ .pos = e.at.add(.{ .x = spread(1.4), .y = spread(0.5), .z = spread(1.4) }), .vel = e.vel.scale(0.25).add(.{ .x = spread(3), .y = rand() * 2, .z = spread(3) }), .life = 0.9 + rand() * 0.5, .total = 1.4, .size = 1.1 + rand() * 0.8, .grow = 3, .shade = .{ 70, 62, 66 }, .alpha = 0.55 });
            }
        },
        .drift => if (e.tier == .blue) {
            shower(car.pos.sub(car.forward().scale(car.spec().length * 0.45)).add(.{ .y = 0.3 }), car.forward().scale(car.speed), 14, .{ 120, 200, 255 }, 5, 0.35);
        },
        .near, .spin, .stray => {},
    }
}

fn finishWreck(g: *const Game, e: rush.Event) void {
    wreckBlast(e.at, e.vel);
    shatter(g, e);
    nitro.wreckFeedback(g, e);
}

fn burningWreck(g: *const Game, car: vehicle.Vehicle, slot: usize, dt: f32) void {
    const burn = if (burning[slot]) |*b| b else return;
    burn.age += dt;

    if (burn.age >= fire_lead) {
        var e = burn.event;
        e.at = car.center();
        burning[slot] = null;
        finishWreck(g, e);

        return;
    }

    if (burn.age < burn.next_smoke or car.pos.sub(g.vehicles[race.player_slot].pos).length() > 100) return;
    burn.next_smoke += 0.085;
    const at = wreckFireAnchor(g, car);
    const vel = car.forward().scale(car.speed * 0.44);
    const life: f32 = 0.65;
    puffAt(.{ .pos = at, .vel = vel.add(.{ .x = spread(0.5), .y = 1.7, .z = spread(0.5) }), .life = life, .total = life, .size = 0.55 + burn.age * 1.1, .grow = 1.2, .shade = .{ 43, 38, 35 }, .alpha = 0.46, .soft = true, .kind = soft_kind, .angle = rand() * 6.28, .turn = spread(0.5), .warm = 0.12 });
}

fn wreckFireAnchor(g: *const Game, car: vehicle.Vehicle) Vec3 {
    const f = frame(g, car);
    const spec = car.spec();

    return f.pos.add(f.basis.y.scale(spec.height * 0.7)).add(f.basis.z.scale(spec.length * 0.17));
}

fn wreckFires(g: *const Game, v: View) void {
    if (nitro.skip & (16 | 2048) != 0) return;

    for (burning, 0..) |entry, slot| {
        const burn = entry orelse continue;
        if (!drawn(slot)) continue;

        const car = g.vehicles[slot];
        const anchor = wreckFireAnchor(g, car);
        const gap = anchor.distance(v.eye);
        if (gap > 100 or (gap > 6 and (!gfx.sphereVisible(anchor, 3) or !pvs.visible(v.eye, anchor, 3)))) continue;

        const ignition = smooth(0, 0.12, burn.age);
        const grow = smooth(0, fire_lead * 0.8, burn.age);
        const side = car.right();
        const phase = clock * 23 + @as(f32, @floatFromInt(slot));
        const flicker = 0.10 * @sin(phase) + 0.055 * @sin(phase * 1.67);
        spinSprite(v, .fire, anchor.add(.{ .y = grow * 0.55 }), 0.8 + grow * 1.6 + flicker, flicker, .{ 255, 126, 49 }, ignition * (0.54 + grow * 0.32));
        if (gap < 42) spinSprite(v, .fire, anchor.add(side.scale(0.37)).add(.{ .y = grow * 0.32 }), 0.55 + grow * 1.05 - flicker, -flicker, .{ 255, 204, 118 }, 0.72 * ignition);
    }
}

fn ring(car: vehicle.Vehicle, own: bool) void {
    for (0..if (own) @as(usize, 4) else 2) |i| cloud(car, if (i % 2 == 0) -1 else 1, 1.0);
    if (own) {
        for (0..2) |i| wall(car, if (i == 0) -1 else 1);
    }
    for (0..2) |i| farBurst(car, if (i == 0) -1 else 1);
}

fn cloud(car: vehicle.Vehicle, flank: f32, scale: f32) void {
    const fwd = car.forward();
    const side = car.right();
    const ahead = rand() < 0.7;
    const reach = if (ahead) 1 + rand() * 5 else -2 + rand() * 4;
    const at = car.pos.add(fwd.scale(reach)).add(side.scale(flank * (3.4 + rand() * 3))).add(.{ .y = 0.2 + rand() * 0.6 });
    const life = 0.42 + rand() * 0.16;
    const turn = (0.8 + rand() * 1.6) * (if (rand() < 0.5) @as(f32, -1) else 1);

    puffAt(.{ .pos = at, .vel = fwd.scale(car.speed * 0.3).add(side.scale(flank * (7 + rand() * 7))).add(.{ .y = 0.3 + rand() * 0.9 }), .life = life, .total = life, .size = (1.0 + rand() * 0.6) * (0.7 + 0.3 * scale), .grow = 1.6 + rand() * 1.0, .shade = .{ 240, 238, 252 }, .alpha = 0.42, .soft = true, .kind = @intCast(@as(u32, @intFromFloat(rand() * 3.99))), .angle = rand() * 6.28, .turn = turn });
}

fn farBurst(car: vehicle.Vehicle, flank: f32) void {
    const fwd = car.forward();
    const side = car.right();
    const at = car.pos.add(fwd.scale(28 + rand() * 20)).add(side.scale(flank * (6 + rand() * 4))).add(.{ .y = 0.5 + rand() * 1.2 });
    const life = 0.28 + rand() * 0.1;

    puffAt(.{ .pos = at, .vel = fwd.scale(car.speed * 0.3).add(side.scale(flank * (9 + rand() * 7))).add(.{ .y = 0.5 }), .life = life, .total = life, .size = 1.2 + rand() * 1.0, .grow = 4 + rand() * 3, .shade = .{ 244, 242, 252 }, .alpha = 0.42, .soft = true, .kind = @intCast(@as(u32, @intFromFloat(rand() * 3.99))), .angle = rand() * 6.28, .turn = (rand() - 0.5) * 3 });
}

fn rivals(g: *const Game, from: u8) void {
    const src = g.vehicles[from];
    var left: usize = 3;

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        if (i == from or left == 0 or car.rush.wrecked()) continue;

        const to = car.pos.sub(src.pos);

        if (to.flatLength() > 40) continue;

        left -= 1;

        for (0..4) |_| {
            const life = 0.55 + rand() * 0.35;

            puffAt(.{ .pos = car.pos.add(.{ .x = spread(1.6), .y = 0.1 + rand() * 0.2, .z = spread(1.6) }), .vel = car.forward().scale(car.speed * 0.6).add(to.normalize().scale(2 + rand() * 3)).add(.{ .y = 0.2 }), .life = life, .total = life, .size = 0.4 + rand() * 0.3, .grow = 0.9 + rand() * 0.5, .shade = .{ 232, 228, 240 }, .alpha = 0.22, .soft = true, .kind = @intCast(@as(u32, @intFromFloat(rand() * 3.99))), .angle = rand() * 6.28, .turn = (rand() - 0.5) * 2 });
        }
    }
}

fn wall(car: vehicle.Vehicle, flank: f32) void {
    const fwd = car.forward();
    const side = car.right();
    const near = rand() < 0.4;
    const reach = if (near) 3 + rand() * 5 else 12 + rand() * 24;
    const at = car.pos.add(fwd.scale(reach)).add(side.scale(flank * (if (near) 4.5 + rand() * 2 else 6 + rand() * 5))).add(.{ .y = if (near) 1.4 + rand() else 0.9 + rand() * 1.6 });
    const life = 0.36 + rand() * 0.1;

    puffAt(.{ .pos = at, .vel = fwd.scale(car.speed * 0.25).add(side.scale(flank * (2 + rand() * 3))).add(.{ .y = 0.4 }), .life = life, .total = life, .size = 1.5 + rand() * 1.2, .grow = 2 + rand() * 1.5, .shade = .{ 240, 238, 252 }, .alpha = 0.24, .soft = true, .kind = @intCast(@as(u32, @intFromFloat(rand() * 3.99))), .angle = rand() * 6.28, .turn = (rand() - 0.5) * 1.2 });
}

fn shatter(g: *const Game, e: rush.Event) void {
    const slot = e.to;

    if (slot >= race.racer_count) return;

    const car = g.vehicles[slot];
    const kind = car.kind;
    const hero = vehicleart.heroes[kind];
    const basis = vehicleart.bodyBasis(car);
    const origin = car.pos.add(basis.y.scale(-hero.ground));
    const centre = car.center();
    var w: *Wreck = &wrecks[wreck_head % wreck_cap];

    wreck_head +%= 1;
    w.* = .{ .age = 0, .kind = kind };

    const set = &chunks[kind];

    for (set.items[0..set.count], 0..) |c, i| {
        const at = origin.add(basis.x.scale(c.centre.x * hero.scale)).add(basis.y.scale(c.centre.y * hero.scale)).add(basis.z.scale(c.centre.z * hero.scale));
        const out = at.sub(centre).normalize();
        const heavy: f32 = if (i == 2) 1.35 else 1;

        w.pieces[w.count] = .{
            .part = @intCast(i),
            .pos = at,
            .vel = e.vel.add(out.scale(2.5 + rand() * 6)).add(.{ .x = spread(2), .y = (2.5 + rand() * 6) * heavy, .z = spread(2) }),
            .axis = (Vec3{ .x = spread(1), .y = spread(0.6), .z = spread(1) }).normalize(),
            .rate = 3 + rand() * 11,
            .basis = basis,
            .radius = @max(0.15, c.radius * hero.scale * 0.35),
        };
        w.count += 1;
    }

    const wheels: usize = if (car.twoWheeled()) 2 else 4;

    for (0..wheels) |k| {
        const front = if (car.twoWheeled()) k == 0 else k < 2;
        const base = if (front) hero.front else hero.rear;
        const side: f32 = if (car.twoWheeled() or k % 2 == 0) 1 else -1;
        const at = origin.add(basis.x.scale(base.x * side)).add(basis.y.scale(base.y)).add(basis.z.scale(base.z));
        const out = at.sub(centre).normalize();

        w.pieces[w.count] = .{
            .part = if (front) front_wheel else rear_wheel,
            .pos = at,
            .vel = e.vel.scale(0.8).add(out.scale(4 + rand() * 6)).add(.{ .y = 3 + rand() * 5 }),
            .axis = basis.x,
            .rate = 12 + rand() * 12,
            .basis = if (side < 0) vehicleart.rotateBasis(basis, basis.y, std.math.pi) else basis,
            .radius = car.spec().wheel,
        };
        w.count += 1;
    }
}

pub fn shed(car: vehicle.Vehicle, lost: ?u8, count: usize, force: f32) void {
    const s = car.smash;
    const hero = vehicleart.heroes[car.kind];
    const basis: Basis = .{ .x = s.pose.x, .y = s.pose.y, .z = s.pose.z };
    const set = &chunks[car.kind];
    const w: *Wreck = &wrecks[wreck_head % wreck_cap];

    wreck_head +%= 1;
    w.* = .{ .age = 0, .kind = car.kind, .smoke = -9 };

    if (set.count > 0) {
        for (0..@min(count, piece_cap - 1)) |i| {
            const part = i % set.count;
            const size = 0.14 + rand() * 0.18;
            const out = s.first.n.scale(2 + rand() * 4).add(.{ .x = spread(3.5), .y = 2.5 + rand() * 4.5, .z = spread(3.5) });

            w.pieces[w.count] = .{
                .part = @intCast(part),
                .pos = s.first.at.add(.{ .x = spread(0.4), .y = 0.2 + rand() * 0.4, .z = spread(0.4) }),
                .vel = s.vel.scale(0.75).add(out),
                .axis = (Vec3{ .x = spread(1), .y = spread(0.6), .z = spread(1) }).normalize(),
                .rate = 6 + rand() * 13,
                .basis = basis,
                .radius = @max(0.08, set.items[part].radius * hero.scale * 0.2 * size),
                .size = size,
            };
            w.count += 1;
        }
    }

    const k = lost orelse return;
    const front = k < 2;
    const base = if (front) hero.front else hero.rear;
    const side: f32 = if (k % 2 == 0) 1 else -1;
    const box = vehicle.boxOf(car);
    const at = s.at.sub(basis.y.scale(box.hy + box.ride + hero.ground)).add(basis.x.scale(base.x * side)).add(basis.y.scale(base.y)).add(basis.z.scale(base.z));

    w.pieces[w.count] = .{
        .part = if (front) front_wheel else rear_wheel,
        .pos = at,
        .vel = s.vel.scale(0.9).add(basis.x.scale(side * (2.5 + rand() * 2))).add(s.first.n.scale(3)).add(.{ .y = 3.5 + force * 0.07 }),
        .axis = basis.x,
        .rate = 14 + rand() * 10,
        .basis = if (side < 0) vehicleart.rotateBasis(basis, basis.y, std.math.pi) else basis,
        .radius = car.spec().wheel,
    };
    w.count += 1;
}

const Region = struct {
    fn of(x: f32, y: f32, z: f32, bike: bool) usize {
        const jag = 0.05 * @sin(x * 9 + z * 7) + 0.03 * @sin(y * 13 + x * 5 + z * 3);

        if (bike) {
            if (z + jag > 0.36) return 0;
            if (z - jag < -0.36) return 1;
            if (y + jag > 0.58) return 2;

            return if (x < 0) 3 else 4;
        }

        if (z + jag > 0.6) return 0;
        if (z - jag < -0.62) return 1;
        if (y + jag > 0.72) return 2;
        if (z + jag > 0.14 and y - jag > 0.34) return 3;
        if (x < 0) return if (z + jag > -0.12) 4 else 5;

        return if (z + jag > -0.12) 6 else 7;
    }
};

pub fn salvage(path: []const u8, model: rl.Model) void {
    var buf: [96]u8 = undefined;

    for (vehicleart.heroes) |h| {
        const tail = std.fmt.bufPrint(&buf, "/{s}/body.lod1.glb", .{h.dir}) catch continue;

        if (std.mem.endsWith(u8, path, tail)) {
            split(h.kind, model);

            return;
        }
    }
}

fn corner(m: rl.Mesh, t: usize, k: usize) usize {
    return if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;
}

fn split(kind: usize, model: rl.Model) void {
    drop(kind);

    const meshes = model.meshes[0..@intCast(model.meshCount)];

    pipes[kind] = exhaustSpot(kind, meshes);

    var lo = Vec3{ .x = 1e9, .y = 1e9, .z = 1e9 };
    var hi = Vec3{ .x = -1e9, .y = -1e9, .z = -1e9 };

    for (meshes) |m| {
        if (m.vertices == null) continue;

        for (0..@intCast(m.vertexCount)) |v| {
            const p = m.vertices[v * 3 .. v * 3 + 3];

            lo = .{ .x = @min(lo.x, p[0]), .y = @min(lo.y, p[1]), .z = @min(lo.z, p[2]) };
            hi = .{ .x = @max(hi.x, p[0]), .y = @max(hi.y, p[1]), .z = @max(hi.z, p[2]) };
        }
    }

    if (hi.x <= lo.x) return;

    const mid = lo.add(hi).scale(0.5);
    const half = hi.sub(lo).scale(0.5);
    const bike = vehicle.specs[vehicleart.heroes[kind].kind].class == .bike;
    const set = &chunks[kind];

    for (meshes, 0..) |m, mi| {
        if (m.vertices == null or m.texcoords == null or m.normals == null) continue;

        const tris: usize = @intCast(m.triangleCount);
        const region = std.heap.page_allocator.alloc(u8, tris) catch return;
        defer std.heap.page_allocator.free(region);

        var counts: [8]usize = @splat(0);

        for (region, 0..) |*out, t| {
            var c = Vec3{};

            for (0..3) |k| {
                const v = corner(m, t, k);

                c = c.add(.{ .x = m.vertices[v * 3], .y = m.vertices[v * 3 + 1], .z = m.vertices[v * 3 + 2] });
            }

            c = c.scale(1.0 / 3.0);

            const r = Region.of((c.x - mid.x) / @max(half.x, 1e-4), (c.y - lo.y) / @max(half.y * 2, 1e-4), (c.z - mid.z) / @max(half.z, 1e-4), bike);

            out.* = @intCast(r);
            counts[r] += 1;
        }

        for (counts, 0..) |n, r| {
            if (n < 8 or set.count >= chunk_cap) continue;

            const verts: [*]f32 = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 18 * @sizeOf(f32))).?));
            const norms: [*]f32 = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 18 * @sizeOf(f32))).?));
            const uvs: [*]f32 = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12 * @sizeOf(f32))).?));
            const cols: ?[*]u8 = if (m.colors != null) @ptrCast(rl.MemAlloc(@intCast(n * 24)).?) else null;
            var at: usize = 0;
            var centre = Vec3{};

            for (region, 0..) |own, t| {
                if (own != r) continue;

                for (0..3) |k| {
                    const v = corner(m, t, k);

                    @memcpy(verts[at * 3 .. at * 3 + 3], m.vertices[v * 3 .. v * 3 + 3]);
                    @memcpy(norms[at * 3 .. at * 3 + 3], m.normals[v * 3 .. v * 3 + 3]);
                    @memcpy(uvs[at * 2 .. at * 2 + 2], m.texcoords[v * 2 .. v * 2 + 2]);

                    if (cols) |to| @memcpy(to[at * 4 .. at * 4 + 4], m.colors[v * 4 .. v * 4 + 4]);

                    centre = centre.add(.{ .x = verts[at * 3], .y = verts[at * 3 + 1], .z = verts[at * 3 + 2] });
                    at += 1;
                }
            }

            centre = centre.scale(1 / @as(f32, @floatFromInt(at)));

            var radius: f32 = 0;

            for (0..at) |v| {
                verts[v * 3] -= centre.x;
                verts[v * 3 + 1] -= centre.y;
                verts[v * 3 + 2] -= centre.z;
                radius = @max(radius, @sqrt(verts[v * 3] * verts[v * 3] + verts[v * 3 + 1] * verts[v * 3 + 1] + verts[v * 3 + 2] * verts[v * 3 + 2]));
            }

            const outer = at;

            for (0..outer / 3) |t| {
                for ([_]usize{ 0, 2, 1 }) |k| {
                    const v = t * 3 + k;

                    for (0..3) |a| {
                        verts[at * 3 + a] = verts[v * 3 + a] - norms[v * 3 + a] * 0.004 / vehicleart.heroes[kind].scale;
                        norms[at * 3 + a] = -norms[v * 3 + a];
                    }

                    @memcpy(uvs[at * 2 .. at * 2 + 2], uvs[v * 2 .. v * 2 + 2]);

                    if (cols) |to| {
                        for (0..3) |a| to[at * 4 + a] = to[v * 4 + a] / 3;

                        to[at * 4 + 3] = to[v * 4 + 3];
                    }

                    at += 1;
                }
            }

            var piece: rl.Mesh = std.mem.zeroes(rl.Mesh);

            piece.vertexCount = @intCast(at);
            piece.triangleCount = @intCast(at / 3);
            piece.vertices = verts;
            piece.normals = norms;
            piece.texcoords = uvs;
            piece.colors = if (cols) |to| to else null;
            rl.UploadMesh(&piece, false);
            mesh.dropCpu(oneMesh(&piece, &set.items[set.count].material));
            set.items[set.count] = .{ .mesh = piece, .material = model.materials[@intCast(model.meshMaterial[mi])], .centre = centre, .radius = radius };
            set.count += 1;
        }
    }
}

var no_material: [1]c_int = .{0};

fn oneMesh(m: *rl.Mesh, material: *rl.Material) rl.Model {
    var model: rl.Model = std.mem.zeroes(rl.Model);

    model.meshCount = 1;
    model.materialCount = 1;
    model.meshes = m;
    model.materials = material;
    model.meshMaterial = &no_material;

    return model;
}

fn drop(kind: usize) void {
    const set = &chunks[kind];

    for (set.items[0..set.count]) |c| rl.UnloadMesh(c.mesh);

    set.count = 0;
}

pub fn release() void {
    for (0..vehicle.count) |kind| drop(kind);

    wrecks = @splat(.{});
    vehicleart.salvage = null;
    crash.release();
}

fn exhaustSpot(kind: usize, meshes: []const rl.Mesh) ?Vec3 {
    const hero = vehicleart.heroes[kind];
    const s = vehicle.specs[hero.kind];
    const bike = s.class == .bike;
    const low: f32 = if (bike) 0.25 else 0.16;
    const high: f32 = if (bike) 0.62 else 0.42;
    const inner: f32 = if (bike) 0 else s.width * 0.14;
    const outer: f32 = if (bike) s.width * 0.45 else s.width * 0.36;
    var back: f32 = 1e9;

    for (meshes) |m| {
        if (m.vertices == null) continue;

        for (0..@intCast(m.vertexCount)) |v| {
            const x = @abs(m.vertices[v * 3] * hero.scale);
            const y = m.vertices[v * 3 + 1] * hero.scale - hero.ground;
            const z = m.vertices[v * 3 + 2] * hero.scale;

            if (x < inner or x > outer or y < s.height * low or y > s.height * high) continue;

            back = @min(back, z);
        }
    }

    if (back > 0) return null;

    var sum_x: f32 = 0;
    var sum_y: f32 = 0;
    var tips: f32 = 0;

    for (meshes) |m| {
        if (m.vertices == null) continue;

        for (0..@intCast(m.vertexCount)) |v| {
            const x = @abs(m.vertices[v * 3] * hero.scale);
            const y = m.vertices[v * 3 + 1] * hero.scale - hero.ground;
            const z = m.vertices[v * 3 + 2] * hero.scale;

            if (x < inner or x > outer or y < s.height * low or y > s.height * high or z > back + 0.05) continue;

            sum_x += x;
            sum_y += y;
            tips += 1;
        }
    }

    if (!bike and tips > 0) return .{ .x = sum_x / tips, .y = sum_y / tips, .z = back + 0.14 };

    return .{ .x = if (bike) 0.09 else s.width * 0.25, .y = s.height * (if (bike) @as(f32, 0.42) else 0.31), .z = back + 0.14 };
}

fn nozzle(car: vehicle.Vehicle, pos: Vec3, basis: Basis, side: f32) Vec3 {
    const s = car.spec();

    if (pipes[car.kind]) |p| return pos.add(basis.x.scale(if (car.twoWheeled()) p.x else side * p.x)).add(basis.y.scale(p.y)).add(basis.z.scale(p.z - 0.04));

    if (car.twoWheeled()) return pos.add(basis.y.scale(0.44)).add(basis.z.scale(-s.length * 0.47));

    return pos.add(basis.x.scale(side * s.width * 0.23)).add(basis.y.scale(@min(0.55, s.height * 0.31))).add(basis.z.scale(-s.length * 0.49));
}

const Frame = struct { pos: Vec3, basis: Basis };

fn frame(g: *const Game, car: vehicle.Vehicle) Frame {
    const alpha = g.accumulator / movement.dt;
    var pos = car.prev.lerp(car.pos, alpha);
    var basis = vehicleart.bodyBasis(car);

    pos = pos.add(if (car.twoWheeled()) vehicleart.bikeLift(car, pos) else Vec3{ .y = vehicleart.roadLift(car, pos) });
    nitro.pose(car, alpha, &pos, &basis);

    return .{ .pos = pos, .basis = basis };
}

var wake_clock: f32 = 0;

fn wake(g: *const Game, dt: f32) void {
    const own = g.vehicles[race.player_slot];

    if (nitro.skip & 1073741824 != 0 or own.rush.tier != .shock or own.rush.wrecked() or own.rush.since > 1.8) {
        wake_clock = 0;

        return;
    }

    wake_clock += dt;

    if (wake_clock < 0.09) return;

    wake_clock = 0;

    var left: usize = 3;

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        if (i == race.player_slot or left == 0 or car.rush.wrecked()) continue;

        if (car.pos.sub(own.pos).flatLength() > 45) continue;

        left -= 1;

        const back = car.forward().neg();
        const life = 0.55 + rand() * 0.2;

        puffAt(.{ .pos = car.pos.add(back.scale(car.spec().length * 0.5 + rand())).add(.{ .x = spread(0.4), .y = 0.12 + rand() * 0.1, .z = spread(0.4) }), .vel = back.scale(2 + rand() * 2).add(.{ .y = 0.1 }), .life = life, .total = life, .size = 0.3 + rand() * 0.2, .grow = 0.6, .shade = .{ 240, 238, 250 }, .alpha = 0.16, .soft = true, .kind = @intCast(@as(u32, @intFromFloat(rand() * 3.99))), .angle = rand() * 6.28, .turn = (rand() - 0.5) * 1.5 });
    }
}

pub fn update(g: *Game, dt: f32) void {
    if (dt <= 0) return;

    clock += dt;
    spark_clock += dt;

    const emit = spark_clock >= 1.0 / 45.0;

    if (emit) spark_clock = 0;

    for (&sparks) |*s| {
        if (s.life <= 0) continue;

        s.life -= dt;
        s.vel.y -= s.fall * dt;
        s.vel = s.vel.scale(@exp(-dt * (if (s.ember) @as(f32, 3) else 0.9)));
        s.pos = s.pos.add(s.vel.scale(dt));

        if (!s.ember and s.vel.y < 0) {
            const floor = terrain.height(s.pos.x, s.pos.z) + 0.02;

            if (s.pos.y < floor) {
                s.pos.y = floor;
                s.vel.y = -s.vel.y * 0.4;
            }
        }
    }

    for (&puffs) |*p| {
        if (p.life <= 0) continue;

        p.life -= dt;
        p.vel = p.vel.scale(@exp(-dt * 2.6));
        p.vel.y += dt * 0.7;
        p.pos = p.pos.add(p.vel.scale(dt));
    }

    wake(g, dt);

    for (&bursts) |*b| b.age += dt;
    for (&blasts) |*b| b.age += dt;

    for (&trails) |*t| {
        for (&t.marks) |*m| m.age += dt;
    }

    for (&skids) |*t| {
        for (&t.marks) |*m| m.age += dt;
    }

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        const s = car.rush;

        burningWreck(g, car, i, dt);
        lean(&auras[i], if (s.wrecked()) .off else s.tier, dt);
        skid(i, car, dt, car.pos.sub(g.vehicles[race.player_slot].pos).length() < smoke_reach);

        if (s.tier == .yellow and s.tap_full and s.since < rush.tap_window) {
            const k = @min(1, dt * 4);

            for (&auras[i].color, tierColor(.shock)) |*c, want| c.* += (want - c.*) * k;
        }

        if (s.wrecked()) {
            auras[i] = .{};
            trails[i].live = false;

            continue;
        }

        const speed = car.forward().scale(car.speed);
        const painting = s.tier == .shock and car.grounded and s.since > 0.25;

        if (painting) stamp(i, car) else trails[i].live = false;

        if (!emit) continue;

        if (s.tier == .shock and i == driving.seat and s.since < 0.2 and @floor(s.since / 0.05) != @floor((s.since - dt) / 0.05)) {
            cloud(car, -1, s.since);
            cloud(car, 1, s.since);
        }

        if (s.tier == .shock and car.grounded) {
            const f = frame(g, car);

            for (0..2) |_| {
                const flank: f32 = if (rand() < 0.5) -1 else 1;
                const at = f.pos.add(f.basis.x.scale(flank * (0.8 + rand() * 1.6))).add(f.basis.z.scale(spread(2.5))).add(.{ .y = 0.1 });
                const pick = rand();

                spark(.{ .pos = at, .vel = speed.scale(0.45 + rand() * 0.3).add(f.basis.x.scale(flank * (2 + rand() * 6))).add(.{ .y = 1 + rand() * 4 }), .life = 0.25 + rand() * 0.35, .total = 0.6, .size = 0.06 + rand() * 0.05, .color = if (pick < 0.4) .{ 255, 150, 226 } else if (pick < 0.75) .{ 255, 120, 235 } else .{ 170, 100, 255 } });
            }
        }

        if (s.tier == .orange or s.tier == .shock) {
            const f = frame(g, car);
            const side: f32 = if (rand() < 0.5) -1 else 1;
            const at = f.pos.add(f.basis.x.scale(side * car.spec().width * 0.42)).add(f.basis.z.scale(-car.spec().length * 0.36)).add(.{ .y = 0.12 });

            spark(.{ .pos = at, .vel = speed.scale(0.55).add(f.basis.x.scale(side * rand() * 4)).add(.{ .y = 0.8 + rand() * 3 }), .life = 0.25 + rand() * 0.3, .total = 0.5, .size = 0.03 + rand() * 0.035, .color = if (s.tier == .shock) .{ 255, 110, 240 } else .{ 255, 170, 60 } });
        }

        if (car.grounded and s.lands > 0 and s.settle > 0.5 and s.settle < 0.83) sparksFrom(car, car.wheelAt(if (car.twoWheeled()) 1 else if (rand() < 0.5) 2 else 3));

        if (car.whirling()) {
            const turned = @abs(s.spin) * 180 / std.math.pi;

            if (car.grounded and turned > 246 and turned < 318) wheelSparks(car);
        } else if (s.spinning() and car.grounded) {
            const f = frame(g, car);

            for (0..2) |_| {
                const side: f32 = if (rand() < 0.5) -1 else 1;
                const at = f.pos.add(f.basis.x.scale(side * car.spec().width * 0.45)).add(f.basis.z.scale(spread(car.spec().length * 0.45))).add(.{ .y = 0.25 });

                puffAt(.{ .pos = at, .vel = speed.scale(0.35).add(f.basis.x.scale(side * rand() * 2)), .life = 0.5 + rand() * 0.35, .total = 0.85, .size = 0.45, .grow = 2.6, .shade = .{ 214, 212, 208 }, .alpha = 0.42 });
            }
        }
    }

    crash.update(g, dt);

    for (&wrecks) |*w| {
        if (w.age >= wreck_life) continue;

        w.age += dt;
        w.smoke += dt;

        const trail = w.smoke > 0.07 and w.age < 1.8;

        if (trail) w.smoke = 0;

        for (w.pieces[0..w.count], 0..) |*p, i| {
            if (!p.resting) {
                p.vel.y -= 19 * dt;
                p.pos = p.pos.add(p.vel.scale(dt));
                p.angle += p.rate * dt;

                const floor = terrain.height(p.pos.x, p.pos.z) + p.radius * 0.7;

                if (p.pos.y < floor) {
                    p.pos.y = floor;

                    if (p.vel.y < -4) {
                        shower(p.pos, p.vel.scale(0.4), 3, .{ 255, 180, 90 }, 4, 0.3);
                        p.vel.y = -p.vel.y * 0.34;
                    } else {
                        p.vel.y = 0;
                    }

                    p.vel.x *= 0.72;
                    p.vel.z *= 0.72;
                    p.rate *= 0.66;

                    if (p.vel.flatLength() < 0.7 and p.vel.y == 0) p.resting = true;
                }
            }

            if (trail and i % 5 == 1) puffAt(.{ .pos = p.pos, .vel = p.vel.scale(0.12).add(.{ .y = 0.6 }), .life = 0.9, .total = 0.9, .size = 0.5, .grow = 1.8, .shade = .{ 74, 70, 66 }, .alpha = 0.38, .soft = true, .kind = soft_kind, .angle = rand() * 6.28, .turn = spread(1) });

            if (trail and w.age < 1.0 and i % 4 == 2) spark(.{ .pos = p.pos.add(.{ .x = spread(0.15), .y = 0.1, .z = spread(0.15) }), .vel = p.vel.scale(0.25).add(.{ .y = 0.8 }), .life = 0.32, .total = 0.32, .size = 0.45 + rand() * 0.35, .fall = -2, .ember = true, .cool = 0.75, .spin = rand() * 6.28 });
        }
    }
}

fn wheelSparks(car: vehicle.Vehicle) void {
    const way = car.forward();
    const left = car.wheelAt(0);
    const right = car.wheelAt(1);

    sparksFrom(car, if (left.sub(right).dot(way) > 0) left else right);
}

fn sparksFrom(car: vehicle.Vehicle, wheel: Vec3) void {
    const way = car.forward();
    const low = Vec3{ .x = wheel.x, .y = car.pos.y + 0.06, .z = wheel.z };

    for (0..5) |_| {
        const vel = way.scale(car.speed * (0.45 + rand() * 0.25)).add(car.right().scale(spread(4))).add(.{ .y = 0.3 + rand() * 1.8 });

        spark(.{ .pos = low.add(.{ .x = spread(0.14), .z = spread(0.14) }), .vel = vel, .life = 0.2 + rand() * 0.16, .total = 0.36, .size = 0.012 + rand() * 0.012, .tail = 0.03 + rand() * 0.03, .color = .{ 255, 176, 92 } });
    }
}

fn skid(i: usize, car: vehicle.Vehicle, dt: f32, near: bool) void {
    const t = &skids[i];
    const whirling = car.whirling();
    const slide = if (whirling) @max(@abs(car.side), @abs(car.speed * @sin(car.rush.spin))) else @abs(car.side);
    const pressed = car.rush.landed > vehicle.landing_time - press_time and car.rush.force > 0.35;
    const sliding = car.grounded and car.paved and car.rush.air == .none and !car.rush.wrecked() and @abs(car.speed) > 8 and (slide > 3 or pressed or (whirling and t.live));

    if (!sliding) {
        t.live = false;

        return;
    }

    const two = car.twoWheeled();
    const first: usize = if (two) 1 else 2;
    const lift = Vec3{ .y = 0.07 };

    var pos: [4]Vec3 = undefined;

    for (&pos, 0..) |*p, k| {
        const w = car.wheelAt(if (two) first else (first + k) % 4);

        p.* = Vec3{ .x = w.x, .y = car.pos.y, .z = w.z };
        p.* = p.add(lift);
    }

    if (near and whirling) {
        smokeTyres(car, &.{ car.wheelAt(0), car.wheelAt(1), car.wheelAt(2), car.wheelAt(3) }, 0, dt);
    } else if (near and (car.drift_dir != 0 or slide > 5)) smokeTyres(car, pos[0..if (two) 1 else 2], slide, dt);

    const last = &t.marks[(t.head + skid_cap - 1) % skid_cap];

    if (t.live and last.pos[0].sub(pos[0]).flatLength() < skid_step) return;

    const dark = @max(if (pressed) car.rush.force * 0.55 else 0, smooth(3, 9, slide) * (if (car.drift_dir != 0 or whirling) @as(f32, if (whirling) 1.25 else 1) else 0.7));

    t.marks[t.head % skid_cap] = .{ .pos = pos, .wheels = if (two) 1 else if (whirling) 4 else 2, .age = 0, .joined = t.live, .dark = dark };
    t.head = (t.head + 1) % skid_cap;
    t.live = true;
}

fn smokeTyres(car: vehicle.Vehicle, wheels: []const Vec3, slide: f32, dt: f32) void {
    const drifting = car.drift_dir != 0 or car.whirling();
    const rate: f32 = if (car.whirling()) 26 else if (drifting) 22 + 1.2 * @min(slide, 16) else 10 + 1.0 * @min(slide, 12);

    for (wheels) |w| {
        if (rand() > rate * dt) continue;

        const life = (if (drifting) @as(f32, 1.0) else 0.7) + rand() * 0.4;
        const vel = car.forward().scale(car.speed * 0.12).add(car.right().scale(car.side * 0.18));

        puffAt(.{ .pos = w.add(.{ .x = spread(0.2), .y = 0.15, .z = spread(0.2) }), .vel = vel.add(.{ .x = spread(0.8), .y = 0.5 + rand() * 0.6, .z = spread(0.8) }), .life = life, .total = life, .size = (if (drifting) @as(f32, 0.7) else 0.5) + rand() * 0.25, .grow = (if (drifting) @as(f32, 3.0) else 2.0) + rand() * 0.8, .shade = .{ 236, 233, 230 }, .alpha = if (drifting) 0.85 else 0.55, .soft = true, .kind = tyre_kind });
    }
}

const smoke_reach: f32 = 60;
const press_time: f32 = 0.14;
const tyre_kind: u8 = 254;

fn skidsDraw(eye: Vec3) void {
    for (&skids) |*t| {
        for (0..skid_cap - 1) |n| {
            const i = (t.head + skid_cap - 1 - n) % skid_cap;
            const j = (i + skid_cap - 1) % skid_cap;
            const a = t.marks[i];
            const b = t.marks[j];

            if (!a.joined or a.age >= skid_life or b.age >= skid_life) continue;

            const gap = a.pos[0].sub(eye).flatLength();

            if (gap > skid_reach or a.pos[0].sub(b.pos[0]).flatLength() > 4 or !gfx.sphereVisible(a.pos[0], 3)) continue;

            const far = 1 - smooth(skid_reach * 0.6, skid_reach, gap);
            const aa = a.dark * (1 - smooth(skid_life * 0.4, skid_life, a.age)) * far * 0.7;
            const ab = b.dark * (1 - smooth(skid_life * 0.4, skid_life, b.age)) * far * 0.7;

            for (0..@min(a.wheels, b.wheels)) |w| {
                const d = a.pos[w].sub(b.pos[w]);
                const side = (Vec3{ .y = 1 }).cross(d).normalize();

                plane(.jet, b.pos[w], a.pos[w], side, 0.26, 0.26, .{ 18, 17, 16 }, ab, aa);
            }
        }
    }
}

fn stamp(i: usize, car: vehicle.Vehicle) void {
    const t = &trails[i];
    const fwd = car.forward();
    const right = car.right();
    const s = car.spec();
    const back = car.pos.sub(fwd.scale(s.length * 0.46));
    const half: f32 = if (car.twoWheeled()) 0.02 else s.width * 0.36;
    var pos = [2]Vec3{ back.sub(right.scale(half)), back.add(right.scale(half)) };

    for (&pos) |*p| p.y = @max(terrain.height(p.x, p.z), car.pos.y - 0.1) + 0.07;

    const last = &t.marks[(t.head + trail_cap - 1) % trail_cap];

    if (t.live and last.pos[0].sub(pos[0]).flatLength() < @as(f32, if (car.rush.tier == .shock) 1.5 else 0.9)) return;

    t.marks[t.head % trail_cap] = .{ .pos = pos, .age = 0, .tier = car.rush.tier, .joined = t.live, .lit = smooth(0.25, 0.6, car.rush.since) * smooth(0, 0.6, burnLeft(car)) };
    t.head = (t.head + 1) % trail_cap;
    t.live = true;
}

fn buildAtlas() rl.Texture2D {
    const w = tile_size * tile_count;
    const gpa = std.heap.page_allocator;
    const pixels = gpa.alloc(rl.Color, w * tile_size) catch unreachable;
    defer gpa.free(pixels);

    for (0..tile_count) |k| {
        for (0..tile_size) |y| {
            for (0..tile_size) |x| {
                const u = (@as(f32, @floatFromInt(x)) + 0.5) / tile_size * 2 - 1;
                const t = (@as(f32, @floatFromInt(y)) + 0.5) / tile_size;
                const v = t * 2 - 1;
                const r = @sqrt(u * u + v * v);
                const edge = 1 - smooth(0.8, 1, @max(@abs(u), @abs(v)));
                var lum: f32 = 1;
                const a: f32 = switch (@as(Tile, @fromBackingInt(@intCast(k)))) {
                    .glow => std.math.pow(f32, std.math.clamp(1 - r, 0, 1), 2.1),
                    .flame => flame: {
                        const wobble = 0.1 * @sin(t * 17 + u * 3) * t + 0.07 * @sin(t * 31 - u * 7) * t;
                        const wide = (0.35 + 0.6 * @sin(@min(1.0, t * 2.4) * std.math.pi * 0.5)) * std.math.pow(f32, 1 - t * 0.92, 0.8);
                        const d = @abs(u - wobble) / @max(wide, 0.05);
                        const tongue = 0.75 + 0.25 * @sin(t * 23 + @sin(u * 9) * 2.5);

                        break :flame std.math.clamp(1 - d * d, 0, 1) * smooth(0, 0.06, t) * (1 - smooth(0.55, 1, t)) * (1 - t * 0.35 * (1 - tongue));
                    },
                    .bolt => bolt: {
                        const cell = t * 9;
                        const n = @floor(cell);
                        const f = cell - n;
                        const a0 = (hash(3.1, n) - 0.5) * 0.7;
                        const a1 = (hash(3.1, n + 1) - 0.5) * 0.7;
                        const fine = (hash(7.7, @floor(t * 31)) - 0.5) * 0.07;
                        const path = (a0 + (a1 - a0) * f) * @sin(t * std.math.pi) + fine;
                        const d = u - path;

                        break :bolt std.math.clamp(@exp(-d * d / 0.0014) + @exp(-d * d / 0.012) * 0.45 + @exp(-d * d / 0.09) * 0.22, 0, 1) * @sqrt(@max(0, @sin(t * std.math.pi))) * edge;
                    },
                    .ring => std.math.clamp(@exp(-(r - 0.78) * (r - 0.78) / 0.004) + @exp(-(r - 0.7) * (r - 0.7) / 0.05) * 0.3, 0, 1) * (1 - smooth(0.92, 1, r)),
                    .streak => @exp(-u * u * 8) * std.math.pow(f32, @max(0, @sin(t * std.math.pi)), 0.7) * edge,
                    .flare => std.math.clamp(std.math.pow(f32, std.math.clamp(1 - r, 0, 1), 3) * 1.4 + (@exp(-u * u / 0.0016) + @exp(-v * v / 0.0016)) * std.math.clamp(1 - r, 0, 1) * 0.8, 0, 1),
                    .smoke => cloud: {
                        const lump = 0.6 + 0.24 * seededNoise((u + 1) * 2, (v + 1) * 2, 8, 91) + 0.14 * seededNoise((u + 1) * 5, (v + 1) * 5, 16, 92);
                        const grain = 0.72 + 0.28 * @sin(u * 11 + @sin(v * 9) * 2) * @sin(v * 13 + u * 5);

                        break :cloud std.math.clamp((lump - r) * 2.4, 0, 1) * grain;
                    },
                    .lick => lick: {
                        const wobble = 0.08 * @sin(t * 15 + u * 3) * t;
                        const wide = (0.55 + 0.45 * @sin(@min(1.0, t * 3.0) * std.math.pi * 0.5)) * std.math.pow(f32, 1 - t * 0.95, 0.9);
                        const d = @abs(u - wobble) / @max(wide, 0.04);
                        const rim = smooth(0.25, 0.75, d) * (1 - smooth(0.75, 1.0, d));
                        const body = std.math.clamp(1 - d * d, 0, 1) * 0.35;

                        break :lick (rim + body) * smooth(0, 0.04, t) * (1 - smooth(0.7, 1, t));
                    },
                    .jet => (1 - smooth(0.3, 1, @abs(u))) * (0.85 + 0.15 * (1 - smooth(0, 0.6, @abs(u)))),
                    .mist => mist: {
                        const m = mistAt(u, v);

                        lum = m[1];

                        break :mist m[0];
                    },
                    .fire => fire: {
                        const sd: u32 = 41;
                        const px = u + (seededNoise((u + 1) * 2, (v + 1) * 2, 64, sd) - 0.5) * 0.4;
                        const py = v + (seededNoise((u + 1) * 2 + 5, (v + 1) * 2 + 2, 64, sd + 1) - 0.5) * 0.4;
                        const rr = @sqrt(px * px + py * py);
                        const n = seededNoise((u + 1) * 3, (v + 1) * 3, 64, sd + 2) * 0.5 + seededNoise((u + 1) * 6.5, (v + 1) * 6.5, 64, sd + 3) * 0.3 + seededNoise((u + 1) * 13, (v + 1) * 13, 64, sd + 4) * 0.2;
                        const body = 1 - smooth(0.05, 0.92, rr);
                        const lobe = smooth(0.32, 0.68, n);
                        const fine = seededNoise((u + 1) * 21, (v + 1) * 21, 64, sd + 5);
                        const dens = std.math.clamp(body * (0.25 + 1.15 * lobe), 0, 1);

                        lum = 0.3 + 0.7 * smooth(0.12, 0.95, dens) * (0.75 + 0.25 * fine);

                        break :fire std.math.pow(f32, dens, 1.25) * (1 - smooth(0.85, 1, r));
                    },
                    .ribbon => std.math.clamp(@exp(-u * u * 14) * 0.7 + @exp(-u * u * 3) * 0.42, 0, 1) * (1 - smooth(0.82, 1, @abs(u))),
                    .cloud => cloud: {
                        const n = valueNoise((u + 1) * 2.5, (v + 1) * 2.5, 5) * 0.6 + valueNoise((u + 1) * 6, (v + 1) * 6, 12) * 0.4;
                        const rim = 0.5 + 0.42 * n;
                        const body = (1 - smooth(rim - 0.32, rim, r)) * (0.7 + 0.3 * n);

                        break :cloud std.math.clamp(body, 0, 1) * (1 - smooth(0.88, 1, r));
                    },
                    .cloud2, .cloud3, .cloud4 => |kind| puff: {
                        const seed: f32 = @floatFromInt(@backingInt(kind) - @backingInt(Tile.cloud));
                        const sd: u32 = @backingInt(kind) * 7 + 3;
                        const wx = (u + 1) * 1.7;
                        const wy = (v + 1) * 1.7;
                        const px = u + (seededNoise(wx, wy, 8, sd) - 0.5) * 0.7 + (seededNoise(wx * 2.3, wy * 2.3, 8, sd + 1) - 0.5) * 0.3;
                        const py = v + (seededNoise(wx + 3, wy + 1, 8, sd + 2) - 0.5) * 0.7 + (seededNoise(wx * 2.3, wy * 2.3, 8, sd + 3) - 0.5) * 0.3;
                        var mass: f32 = 0;

                        for (0..7) |lobe| {
                            const li: f32 = @floatFromInt(lobe);
                            const ang = hash(seed + 1.3, li) * 6.283;
                            const dist = 0.12 + hash(seed + 2.1, li) * 0.42;
                            const rad = 0.2 + hash(seed + 3.7, li) * 0.2;
                            const dx = px - @cos(ang) * dist;
                            const dy = py - @sin(ang) * dist;

                            mass += std.math.pow(f32, std.math.clamp(1 - (dx * dx + dy * dy) / (rad * rad), 0, 1), 1.4);
                        }

                        const fine = seededNoise((u + 1) * 4, (v + 1) * 4, 8, sd + 4) * 0.5 + seededNoise((u + 1) * 7.9, (v + 1) * 7.9, 16, sd + 5) * 0.5;
                        const curl = seededNoise((u + 1) * 11, (v + 1) * 11, 16, sd + 6);
                        const dens = mass * 0.85 + (fine - 0.5) * 0.85 + (curl - 0.5) * 0.35;
                        const alpha = std.math.pow(f32, smooth(-0.02, 0.62, dens), 1.2) * (1 - smooth(0.7, 0.98, r));

                        lum = std.math.clamp(0.52 + 0.44 * smooth(0.0, 1.0, t) - 0.2 * smooth(0.2, 1.1, dens) * (1 - t) + 0.14 * (1 - alpha) + 0.14 * (fine - 0.5), 0.4, 1);

                        break :puff alpha;
                    },
                };

                pixels[y * w + k * tile_size + x] = .{ .r = @intFromFloat(lum * 255), .g = @intFromFloat(lum * 255), .b = @intFromFloat(lum * 255), .a = @intFromFloat(std.math.clamp(a, 0, 1) * 255) };
            }
        }
    }

    const image: rl.Image = .{ .data = pixels.ptr, .width = w, .height = tile_size, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    var texture = rl.LoadTextureFromImage(image);

    rl.GenTextureMipmaps(&texture);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);

    return texture;
}

pub fn mistAt(u: f32, v: f32) [2]f32 {
    const px = u + (seededNoise((u + 1) * 2, (v + 1) * 2, 8, 77) - 0.5) * 0.5;
    const py = v + (seededNoise((u + 1) * 2 + 3, (v + 1) * 2 + 1, 8, 78) - 0.5) * 0.6;
    const n = seededNoise((u + 1) * 1.9, (v + 1) * 2.4, 16, 79) * 0.58 + seededNoise((u + 1) * 4.4, (v + 1) * 5.4, 16, 80) * 0.31 + seededNoise((u + 1) * 10, (v + 1) * 12, 64, 81) * 0.11;
    const body = smooth(0, 1, 0.62 + 0.62 * n - @sqrt(px * px + py * py) * 1.02);

    return .{
        body * (0.62 + 0.5 * n) * (1 - smooth(0.72, 1, @sqrt(u * u + v * v))),
        std.math.clamp(0.74 + 0.13 * v + (n - 0.5) * 0.42, 0.5, 1),
    };
}

fn lattice(x: u32, y: u32, period: u32, seed: u32) f32 {
    var h = (x % period) *% 374761393 +% (y % period) *% 668265263 +% seed *% 2246822519;

    h = (h ^ (h >> 13)) *% 1274126177;

    return @as(f32, @floatFromInt((h ^ (h >> 16)) & 0xFFFF)) / 65535.0;
}

fn seededNoise(x: f32, y: f32, period: u32, seed: u32) f32 {
    const ix: u32 = @intFromFloat(x);
    const iy: u32 = @intFromFloat(y);
    const fx = smooth(0, 1, x - @floor(x));
    const fy = smooth(0, 1, y - @floor(y));
    const a = lattice(ix, iy, period, seed);
    const b = lattice(ix + 1, iy, period, seed);
    const c = lattice(ix, iy + 1, period, seed);
    const d = lattice(ix + 1, iy + 1, period, seed);

    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
}

pub fn valueNoise(x: f32, y: f32, period: u32) f32 {
    const ix: u32 = @intFromFloat(x);
    const iy: u32 = @intFromFloat(y);
    const fx = smooth(0, 1, x - @floor(x));
    const fy = smooth(0, 1, y - @floor(y));
    const a = lattice(ix, iy, period, period);
    const b = lattice(ix + 1, iy, period, period);
    const c = lattice(ix, iy + 1, period, period);
    const d = lattice(ix + 1, iy + 1, period, period);

    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
}

fn buildNoise() rl.Texture2D {
    const n = 128;
    var pixels: [n * n]rl.Color = undefined;

    for (0..n) |y| {
        for (0..n) |x| {
            const u = @as(f32, @floatFromInt(x)) / n;
            const v = @as(f32, @floatFromInt(y)) / n;
            const k = valueNoise(u * 6, v * 6, 6) * 0.6 + valueNoise(u * 13, v * 13, 13) * 0.28 + valueNoise(u * 29, v * 29, 29) * 0.12;
            const c: u8 = @intFromFloat(std.math.clamp(k, 0, 1) * 255);

            pixels[y * n + x] = .{ .r = c, .g = c, .b = c, .a = 255 };
        }
    }

    const image: rl.Image = .{ .data = &pixels, .width = n, .height = n, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    const texture = rl.LoadTextureFromImage(image);

    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_REPEAT);

    return texture;
}

fn wrapper() Wrap {
    if (wrap_state) |w| return w;

    const shader = gfx.mediumShader(wrap_vs, wrap_fs);
    var material = rl.LoadMaterialDefault();

    if (noise == null) noise = buildNoise();

    material.shader = shader;
    material.maps[0].texture = noise.?;
    wrap_state = .{
        .shader = shader,
        .material = material,
        .view = rl.GetShaderLocation(shader, "eyeLocal"),
        .tone = rl.GetShaderLocation(shader, "tone"),
        .wrap = rl.GetShaderLocation(shader, "wrap"),
        .hot = rl.GetShaderLocation(shader, "hot"),
        .scale = rl.GetShaderLocation(shader, "wrapScale"),
        .lines = rl.GetShaderLocation(shader, "lines"),
        .body = rl.GetShaderLocation(shader, "body"),
        .lamp = rl.GetShaderLocation(shader, "lamp"),
    };

    return wrap_state.?;
}

const Builder = mesh.Builder;

fn tint(base: Rgb, k: f32) [3]u8 {
    return .{ @intFromFloat(std.math.clamp(base[0] * k, 0, 255)), @intFromFloat(std.math.clamp(base[1] * k, 0, 255)), @intFromFloat(std.math.clamp(base[2] * k, 0, 255)) };
}

fn paintQuad(b: *Builder, p: [4]Vec3, c: [4][3]u8, hint: Vec3) void {
    b.flatBlend(.{ p[0], p[1], p[2] }, .{ c[0], c[1], c[2] }, hint);
    b.flatBlend(.{ p[0], p[2], p[3] }, .{ c[0], c[2], c[3] }, hint);
}

fn rampNormal(r: ramps.Ramp, s: f32, u: f32) Vec3 {
    const ahead = r.point(@min(s + 0.2, r.length), u).sub(r.point(@max(s - 0.2, 0.01), u));
    const across = r.point(s, u + 0.2).sub(r.point(s, u - 0.2));
    const n = across.cross(ahead).normalize();

    return if (n.y < 0) n.neg() else n;
}

fn rampSheet(b: *Builder, r: ramps.Ramp, q: [4][2]f32, base: Rgb, lift: f32) void {
    var p: [4]Vec3 = undefined;
    var n: [4]Vec3 = undefined;
    var c: [4][3]u8 = undefined;

    for (q, &p, &n, &c) |at, *point, *normal, *color| {
        const lane = 1 - smooth(0.25, 0.75, @abs(@abs(at[1]) - 1.05));
        const wear = 0.9 + 0.2 * hash(at[0] * 1.7, at[1] * 3.1) - 0.2 * lane;

        point.* = r.point(at[0], at[1]).add(.{ .y = lift });
        normal.* = rampNormal(r, at[0], at[1]);
        color.* = tint(base, wear);
    }

    b.shadedQuad(p, n, c, .{ .y = 1 });
}

fn rampWall(b: *Builder, p: [4]Vec3, low: Rgb, high: Rgb, out: Vec3) void {
    const dark = tint(low, 1);
    const light = tint(high, 1);

    b.shadedQuad(p, @splat(out), .{ dark, dark, light, light }, out);
}

fn rampFoot(p: Vec3, reach: f32) Vec3 {
    return .{ .x = p.x, .y = @max(terrain.height(p.x, p.z) - 0.1, p.y - reach), .z = p.z };
}

const ramp_plate = 27;
const ramp_paint = 15;
const ramp_edge = 0.42;
const ramp_rows = [_]f32{ 0, 1.6, 2.1, 4.1, 4.6, 6.6, 7.1 };

fn buildRamp(r: ramps.Ramp) rl.Mesh {
    const jump = r.kind == .jump;
    const bright: Rgb = if (jump) .{ 178, 128, 20 } else .{ 118, 20, 14 };
    const second: Rgb = if (jump) .{ 26, 26, 29 } else .{ 142, 137, 126 };
    const plate: Rgb = if (jump) .{ 62, 64, 68 } else .{ 54, 54, 54 };
    const inner = r.width * 0.5 - ramp_edge;
    const end = r.length - 0.34;
    const blocks = 16;
    var b: Builder = .{};

    b.style = .{ .color = .{ 80, 80, 80 } };

    for (ramp_rows, 0..) |from, i| {
        const last = i == ramp_rows.len - 1;
        const painted = i % 2 == 1;

        b.style.layer = if (painted) ramp_paint else ramp_plate;

        for (0..4) |j| {
            const left = (inner + 0.1) * (@as(f32, @floatFromInt(j)) * 0.5 - 1);
            const right = left + (inner + 0.1) * 0.5;
            const near = [2]f32{ 0.9 * (1 - @abs(left) / inner), 0.9 * (1 - @abs(right) / inner) };
            const start: [2]f32 = if (i == 0) .{ 0, 0 } else .{ from + near[0], from + near[1] };
            const stop: [2]f32 = if (last) .{ end, end } else .{ ramp_rows[i + 1] + near[0], ramp_rows[i + 1] + near[1] };

            rampSheet(&b, r, .{ .{ start[0], left }, .{ stop[0], left }, .{ stop[1], right }, .{ start[1], right } }, if (painted) bright else plate, 0.035);
        }
    }

    b.style.layer = ramp_paint;
    rampSheet(&b, r, .{ .{ end, -inner - 0.1 }, .{ r.length, -inner - 0.1 }, .{ r.length, inner + 0.1 }, .{ end, inner + 0.1 } }, second, 0.035);

    for ([_]f32{ -1, 1 }) |side| {
        const rim = r.width * 0.5 * side;
        const out = r.right.scale(side);
        const step = r.length / @as(f32, blocks);

        for (0..blocks) |i| {
            const s0 = step * @as(f32, @floatFromInt(i));
            const s1 = s0 + step;
            const lean0: f32 = if (i == 0) 0 else 0.36;
            const lean1: f32 = if (i == blocks - 1) 0 else 0.36;

            rampSheet(&b, r, .{ .{ s0, rim }, .{ s1, rim }, .{ s1 + lean1, inner * side }, .{ s0 + lean0, inner * side } }, if (i % 2 == 0) bright else second, 0.065);
        }

        for (0..4) |i| {
            const a = r.point(r.length * @as(f32, @floatFromInt(i)) / 4, rim).add(.{ .y = 0.065 });
            const d = r.point(r.length * @as(f32, @floatFromInt(i + 1)) / 4, rim).add(.{ .y = 0.065 });

            rampWall(&b, .{ rampFoot(a, 0.26), rampFoot(d, 0.26), d, a }, .{ 62, 62, 64 }, .{ 104, 103, 101 }, out);
        }

        for (0..2) |i| {
            const a = r.point(r.length * @as(f32, @floatFromInt(i)) / 2, rim - 0.12 * side);
            const d = r.point(r.length * @as(f32, @floatFromInt(i + 1)) / 2, rim - 0.12 * side);

            rampWall(&b, .{ rampFoot(a, 9), rampFoot(d, 9), d, a }, .{ 38, 37, 38 }, .{ 24, 24, 26 }, out);
        }

        for ([_]f32{ 0.42, 0.62, 0.82 }) |k| {
            const foot = rampFoot(r.point(r.length * k, rim - 0.06 * side), 9);
            const head = r.point(r.length * (k + 0.16), rim - 0.06 * side);
            const wide = r.fwd.scale(0.07);

            rampWall(&b, .{ foot.sub(wide), foot.add(wide), head.add(wide), head.sub(wide) }, .{ 70, 69, 68 }, .{ 88, 87, 85 }, out);
        }
    }

    const back = r.point(r.length, -r.width * 0.5).add(.{ .y = 0.065 });
    const other = r.point(r.length, r.width * 0.5).add(.{ .y = 0.065 });
    const inset = r.fwd.scale(-0.12);

    rampWall(&b, .{ rampFoot(back, 0.26), rampFoot(other, 0.26), other, back }, .{ 62, 62, 64 }, .{ 104, 103, 101 }, r.fwd);
    rampWall(&b, .{ rampFoot(back, 9).add(inset), rampFoot(other, 9).add(inset), other.add(inset), back.add(inset) }, .{ 38, 37, 38 }, .{ 24, 24, 26 }, r.fwd);

    for ([_]f32{ -0.44, 0, 0.44 }) |k| {
        const head = r.point(r.length, r.width * k).add(r.fwd.scale(-0.05));
        const wide = r.right.scale(0.09);
        const foot = rampFoot(head, 9);

        rampWall(&b, .{ foot.sub(wide), foot.add(wide), head.add(wide), head.sub(wide) }, .{ 70, 69, 68 }, .{ 88, 87, 85 }, r.fwd);
    }

    return b.finish();
}

fn buildBottle() rl.Mesh {
    const profile = [_][2]f32{ .{ 0.0, 0.0 }, .{ 0.2, 0.01 }, .{ 0.25, 0.08 }, .{ 0.25, 0.3 }, .{ 0.23, 0.33 }, .{ 0.25, 0.36 }, .{ 0.25, 0.6 }, .{ 0.2, 0.7 }, .{ 0.09, 0.78 }, .{ 0.08, 0.86 }, .{ 0.12, 0.87 }, .{ 0.12, 0.98 }, .{ 0.0, 0.99 } };
    const segs = 12;
    var b: Builder = .{};

    b.style = .{ .color = .{ 60, 170, 255 }, .glow = 150 };

    for (0..profile.len - 1) |k| {
        const cap = k >= 9;
        const band = k == 3 or k == 4;

        b.style.glow = if (cap) 20 else if (band) 220 else 150;

        for (0..segs) |i| {
            const a0 = @as(f32, @floatFromInt(i)) / segs * std.math.tau;
            const a1 = @as(f32, @floatFromInt(i + 1)) / segs * std.math.tau;
            var p: [4]Vec3 = undefined;
            var c: [4][3]u8 = undefined;

            for (&p, &c, [4][2]f32{ .{ @floatFromInt(k), a0 }, .{ @floatFromInt(k + 1), a0 }, .{ @floatFromInt(k + 1), a1 }, .{ @floatFromInt(k), a1 } }) |*out, *col, q| {
                const q0: usize = @intFromFloat(q[0]);
                const row = profile[q0];
                const lit = 0.75 + 0.35 * @max(0, @cos(q[1] - 0.7));
                const base: Rgb = if (cap) .{ 205, 214, 226 } else if (band) .{ 215, 250, 255 } else .{ 24 + 120 * row[1], 105 + 140 * row[1], 250 };

                out.* = .{ .x = @cos(q[1]) * row[0], .y = row[1] - 0.5, .z = @sin(q[1]) * row[0] };
                col.* = tint(base, lit);
            }

            paintQuad(&b, p, c, .{ .x = @cos((a0 + a1) * 0.5), .y = if (k < 1) -1 else if (k >= profile.len - 2) 1 else 0.1, .z = @sin((a0 + a1) * 0.5) });
        }
    }

    return b.finish();
}

fn bottleAt(b: rush.Bottle, i: usize) Vec3 {
    return b.pos.add(.{ .y = 1.0 + 0.09 * @sin(clock * 2.6 + @as(f32, @floatFromInt(i)) * 1.9) });
}

pub fn solid(r: *gfx.Renderer, art: *const vehicleart.Art, g: *const Game, eye: Vec3) void {
    if (!nitro.extras) return;

    const shadow = r.phase == .shadow;

    if (ramps_stale and !shadow) {
        ramps_stale = false;

        for (&ramp_meshes) |*m| {
            if (m.*) |old| rl.UnloadMesh(old);

            m.* = null;
        }

        for (ramps.active(), 0..) |ramp, i| ramp_meshes[i] = buildRamp(ramp);
    }

    r.setSurface(.{ .roughness = 0.88 });
    r.setDeco(true);

    for (ramps.active(), 0..) |ramp, i| {
        const m = ramp_meshes[i] orelse continue;
        const at = ramp.point(ramp.length * 0.5, 0);
        const gap = at.sub(eye).length();

        if (gap > (if (shadow) @as(f32, 40) else 260)) continue;

        if (!shadow and gap > 12 and !gfx.sphereVisible(at, ramp.length)) continue;

        r.draw(m, mesh.identity, true);
    }

    r.setDeco(false);
    r.setSurface(.{ .roughness = 0.55, .metallic = 0.15 });

    if (!shadow) {
        if (bottle_mesh == null) bottle_mesh = buildBottle();

        for (nitro.field.bottles[0..nitro.field.bottle_count], 0..) |b, i| {
            if (b.wait > 0) continue;

            const at = bottleAt(b, i);
            const gap = at.sub(eye).length();

            if (gap > 130 or (gap > 5 and (!gfx.sphereVisible(at, 0.8) or !pvs.visible(eye, at, 1)))) continue;

            const turn = Basis.yawed(clock * 2.1 + @as(f32, @floatFromInt(i)));

            r.draw(bottle_mesh.?, mesh.transform(at, vehicleart.rotateBasis(turn, turn.z, 0.38), 1.15), false);
        }
    }

    if (nitro.skip & 256 == 0) debris(r, art, eye);

    _ = g;
}

fn debris(r: *gfx.Renderer, art: *const vehicleart.Art, eye: Vec3) void {
    const shadow = r.phase == .shadow;
    for (&wrecks) |*w| {
        if (w.age >= wreck_life) continue;

        const ha = if (art.models[w.kind]) |*model| model else continue;
        const hero = vehicleart.heroes[w.kind];
        const shrink = 1 - smooth(wreck_life - 0.5, wreck_life, w.age);

        for (w.pieces[0..w.count]) |p| {
            const gap = p.pos.sub(eye).length();

            if (gap > (if (shadow) @as(f32, 18) else 70) or (!shadow and gap < 3.2)) continue;

            if (!shadow and gap > 4 and !gfx.sphereVisible(p.pos, 1.6)) continue;

            const basis = vehicleart.rotateBasis(p.basis, p.axis, p.angle);
            const transform = mesh.transform(p.pos, basis, hero.scale * shrink * p.size);

            if (p.part >= front_wheel) {
                const wheel = if (p.part == front_wheel) ha.wheel else (ha.rear orelse ha.wheel);

                if (wheel) |m| r.drawModelLit(m, transform);

                continue;
            }

            const set = &chunks[w.kind];

            if (p.part >= set.count) continue;

            const c = &set.items[p.part];
            const model = oneMesh(&c.mesh, &c.material);
            const saved = c.material.maps[0].color;
            const burnt = 1 - 0.25 * smooth(0, 0.5, w.age);

            c.material.maps[0].color = .{ .r = @intFromFloat(@as(f32, @floatFromInt(saved.r)) * burnt), .g = @intFromFloat(@as(f32, @floatFromInt(saved.g)) * burnt), .b = @intFromFloat(@as(f32, @floatFromInt(saved.b)) * burnt), .a = saved.a };
            r.drawModelLit(model, transform);
            c.material.maps[0].color = saved;
        }
    }
}

fn channel(c: f32) u8 {
    return @intFromFloat(std.math.clamp(c, 0, 255));
}

fn quad(tile: Tile, p: [4]Vec3, col: Rgb, a0: f32, a1: f32) void {
    span(tile, p, col, a0, a1, 0.005, 0.995);
}

fn span(tile: Tile, p: [4]Vec3, col: Rgb, a0: f32, a1: f32, v0: f32, v1: f32) void {
    if (a0 <= 0.004 and a1 <= 0.004) return;

    const k: f32 = @floatFromInt(@backingInt(tile));
    const lo = (k + 0.01) / tile_count;
    const hi = (k + 0.99) / tile_count;
    const alpha0 = channel(a0 * 255);
    const alpha1 = channel(a1 * 255);

    _ = rlgl.rlCheckRenderBatchLimit(4);
    rlgl.rlSetTexture(atlas.?.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(channel(col[0]), channel(col[1]), channel(col[2]), alpha0);
    rlgl.rlTexCoord2f(lo, v0);
    rlgl.rlVertex3f(p[0].x, p[0].y, p[0].z);
    rlgl.rlTexCoord2f(hi, v0);
    rlgl.rlVertex3f(p[1].x, p[1].y, p[1].z);
    rlgl.rlColor4ub(channel(col[0]), channel(col[1]), channel(col[2]), alpha1);
    rlgl.rlTexCoord2f(hi, v1);
    rlgl.rlVertex3f(p[2].x, p[2].y, p[2].z);
    rlgl.rlTexCoord2f(lo, v1);
    rlgl.rlVertex3f(p[3].x, p[3].y, p[3].z);
    rlgl.rlEnd();
    quads += 1;
}

pub var quads: usize = 0;

fn sprite(v: View, tile: Tile, at: Vec3, size: f32, col: Rgb, alpha: f32) void {
    if (tile == .glow and size > 1) return facingOver(v, tile, at.sub(.{ .y = size * 0.22 }), size, col, alpha, -1e6);

    const fade = std.math.clamp((at.sub(v.eye).dot(v.forward) - 0.6) / (0.4 + size * 0.4), 0, 1);
    const rx = v.right.scale(size * 0.5);
    const uy = v.up.scale(size * 0.5);

    quad(tile, .{ at.sub(rx).sub(uy), at.add(rx).sub(uy), at.add(rx).add(uy), at.sub(rx).add(uy) }, col, alpha * fade, alpha * fade);
}

fn spinSprite(v: View, tile: Tile, at: Vec3, size: f32, angle: f32, col: Rgb, alpha: f32) void {
    const fade = std.math.clamp((at.sub(v.eye).dot(v.forward) - 0.6) / (0.4 + size * 0.4), 0, 1);
    const c = @cos(angle) * size * 0.5;
    const n = @sin(angle) * size * 0.5;
    const rx = v.right.scale(c).add(v.up.scale(n));
    const uy = v.up.scale(c).sub(v.right.scale(n));

    quad(tile, .{ at.sub(rx).sub(uy), at.add(rx).sub(uy), at.add(rx).add(uy), at.sub(rx).add(uy) }, col, alpha * fade, alpha * fade);
}

fn facing(v: View, tile: Tile, at: Vec3, size: f32, col: Rgb, alpha: f32) void {
    facingOver(v, tile, at, size, col, alpha, at.y - 0.5);
}

fn facingOver(v: View, tile: Tile, at: Vec3, size: f32, col: Rgb, alpha: f32, floor: f32) void {
    const centre = at.add(.{ .y = size * 0.22 });
    const reach = size * 0.5 * v.up.y;
    const fade = std.math.clamp((centre.sub(v.eye).dot(v.forward) - 0.6) / (0.4 + size * 0.4), 0, 1);
    const cut: f32 = if (reach < 0.05 or centre.y - reach >= floor) -round else @min((floor - centre.y) / reach, 0.6);
    const soft = cut > -round and cut < 0;
    const a = alpha * fade;
    var low = cut;

    for ([_]f32{ @max(-shoulder, cut), @max(0, cut), @max(shoulder, cut), round }) |high| {
        if (high - low < 0.001) continue;

        strip(v, tile, centre, size, col, low, high, if (soft) a * std.math.clamp((low - cut) / -cut, 0, 1) else a, if (soft) a * std.math.clamp((high - cut) / -cut, 0, 1) else a);
        low = high;
    }
}

const round: f32 = 0.92;
const shoulder: f32 = round * 0.4142;

fn strip(v: View, tile: Tile, centre: Vec3, size: f32, col: Rgb, low: f32, high: f32, a0: f32, a1: f32) void {
    const w0 = round - @max(@abs(low) - shoulder, 0);
    const w1 = round - @max(@abs(high) - shoulder, 0);
    const at = [4][2]f32{ .{ -w0, low }, .{ w0, low }, .{ w1, high }, .{ -w1, high } };
    var p: [4]Vec3 = undefined;
    var uv: [4][2]f32 = undefined;

    for (at, &p, &uv) |q, *world, *t| {
        world.* = centre.add(v.right.scale(q[0] * size * 0.5)).add(v.up.scale(q[1] * size * 0.5));
        t.* = .{ (q[0] + 1) * 0.5, texRow(q[1]) };
    }

    shape4(tile, p, uv, col, a0, a1);
}

fn shape4(tile: Tile, p: [4]Vec3, uv: [4][2]f32, col: Rgb, a0: f32, a1: f32) void {
    if (a0 <= 0.004 and a1 <= 0.004) return;

    const k: f32 = @floatFromInt(@backingInt(tile));
    const alphas = [4]u8{ channel(a0 * 255), channel(a0 * 255), channel(a1 * 255), channel(a1 * 255) };

    _ = rlgl.rlCheckRenderBatchLimit(4);
    rlgl.rlSetTexture(atlas.?.id);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (p, uv, alphas) |q, t, alpha| {
        rlgl.rlColor4ub(channel(col[0]), channel(col[1]), channel(col[2]), alpha);
        rlgl.rlTexCoord2f((k + 0.01 + 0.98 * t[0]) / tile_count, t[1]);
        rlgl.rlVertex3f(q.x, q.y, q.z);
    }

    rlgl.rlEnd();
    quads += 1;
}

fn texRow(s: f32) f32 {
    return 0.005 + 0.99 * (s + 1) * 0.5;
}

fn ribbon(v: View, tile: Tile, a: Vec3, b: Vec3, wa: f32, wb: f32, col: Rgb, aa: f32, ab: f32) void {
    const d = b.sub(a);

    if (d.dot(d) < 1e-6) return;

    const along = d.normalize();
    const side_a = along.cross(v.eye.sub(a)).normalize().scale(wa * 0.5);
    const side_b = along.cross(v.eye.sub(b)).normalize().scale(wb * 0.5);
    const near_a = std.math.clamp((a.sub(v.eye).dot(v.forward) - 0.4) / 1.2, 0, 1);
    const near_b = std.math.clamp((b.sub(v.eye).dot(v.forward) - 0.4) / 1.2, 0, 1);

    quad(tile, .{ a.sub(side_a), a.add(side_a), b.add(side_b), b.sub(side_b) }, col, aa * near_a, ab * near_b);
}

fn plane(tile: Tile, a: Vec3, b: Vec3, side: Vec3, wa: f32, wb: f32, col: Rgb, aa: f32, ab: f32) void {
    const sa = side.scale(wa * 0.5);
    const sb = side.scale(wb * 0.5);

    quad(tile, .{ a.sub(sa), a.add(sa), b.add(sb), b.sub(sb) }, col, aa, ab);
}

fn mix(a: Rgb, b: Rgb, t: f32) Rgb {
    return .{ a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t };
}

fn flames(v: View, car: vehicle.Vehicle, f: Frame, slot: usize, near: bool) void {
    const a = auras[slot];
    const tier = a.tier;

    if (tier == .shock) return;

    const level = a.level;
    const back = f.basis.z.neg();
    const count: usize = if (car.twoWheeled()) 1 else 2;
    const cw = car.spec().width;
    const ch = car.spec().height;
    const swell: f32 = 1 + 0.3 * @exp(-car.rush.since * 6);
    const pace = 0.8 + 0.2 * cruise(car);
    const reach: f32 = swell * pace * speedfx.flame_reach * switch (tier) {
        .yellow => cw * 0.95,
        .blue => cw * 1.8,
        else => ch * 2.1,
    };
    const root: f32 = cw * speedfx.flame_root * switch (tier) {
        .yellow => @as(f32, 0.17),
        .blue => 0.11,
        else => 0.14,
    };
    const body: Rgb = switch (tier) {
        .yellow => .{ 255, 170, 70 },
        .blue => .{ 42, 173, 248 },
        else => .{ 240, 84, 46 },
    };
    const core: Rgb = switch (tier) {
        .yellow => .{ 255, 240, 200 },
        .blue => .{ 200, 236, 255 },
        else => .{ 255, 190, 140 },
    };
    const ball: f32 = switch (tier) {
        .yellow => 0.75,
        .blue => 0.49,
        else => 0.45,
    };
    const own = slot == driving.seat;

    for (0..count) |p| {
        const side: f32 = if (count == 1) 0 else if (p == 0) -1 else 1;
        const tip = nozzle(car, f.pos, f.basis, side);
        const ph = side * 1.7 + @as(f32, @floatFromInt(slot));
        const flick = 0.9 + 0.07 * @sin(clock * 53 + ph) + 0.03 * @sin(clock * 13 + ph * 2);
        const curl = f.basis.x.scale(@sin(clock * 41 + ph) * 0.02 * cw).add(f.basis.y.scale(@sin(clock * 67 + ph) * 0.01 * cw));
        const base = tip.sub(back.scale(cw * 0.03));
        const end = base.add(back.scale(reach * flick)).add(curl);

        if (tier == .yellow) {
            const mid = base.add(back.scale(reach * flick * 0.55)).add(curl.scale(0.5));

            ribbon(v, .flame, base, end, root * 1.6, root * 1.6, body, 0.5 * level, 0.5 * level);
            ribbon(v, .flame, base, end, root, root, mix(body, core, 0.4), 0.85 * level, 0.85 * level);
            ribbon(v, .flame, base, mid, root * 0.6, root * 0.6, core, level, level);
        } else {
            const hot = base.add(back.scale(reach * 0.28 * flick)).add(curl.scale(0.3));
            const fade = base.add(back.scale(reach * 0.75 * flick)).add(curl.scale(0.7));

            ribbon(v, .ribbon, base, end, root * 2.6, root * 1.6, body, 0.35 * level, 0);
            ribbon(v, .ribbon, base, fade, root * 1.1, root * 0.36, body, 0.95 * level, 0.25 * level);
            ribbon(v, .ribbon, base, hot, root * 0.6, root * 0.45, core, level, 0.2 * level);
        }

        if (own) {
            rlgl.rlDrawRenderBatchActive();
            rlgl.rlDisableDepthTest();
        }

        sprite(v, .glow, tip.add(back.scale(0.12)), cw * 0.85 * ball * flick, body, 0.45 * level);
        sprite(v, .glow, tip.add(back.scale(0.06)), cw * 0.4 * ball * flick, core, level);
        sprite(v, .glow, tip.add(back.scale(0.04)), cw * 0.17 * ball, .{ 255, 255, 255 }, level);

        if (own) {
            rlgl.rlDrawRenderBatchActive();
            rlgl.rlEnableDepthTest();
        }
    }

    if (!near or !car.grounded) return;

    const s = car.spec();
    const pool = f.pos.add(back.scale(s.length * 0.5)).add(.{ .y = 0.08 });

    plane(.glow, pool.add(back.scale(0.15)), pool.add(back.scale(reach + 0.8)), f.basis.x, s.width * 1.1, s.width * 1.4, body, 0.12 * level, 0.0);
}

fn skin(car: vehicle.Vehicle, f: Frame, seed: f32, i: f32) Vec3 {
    const s = car.spec();
    const face = hash(seed, i);
    var x = (hash(seed, i + 1.3) - 0.5) * s.width;
    var y = 0.18 + hash(seed, i + 2.7) * s.height * 0.78;
    const z = (hash(seed, i + 4.1) - 0.5) * s.length * 0.98;

    if (face < 0.34) x = -s.width * 0.53 else if (face < 0.68) x = s.width * 0.53 else y = s.height * (0.62 + 0.4 * (1 - @min(1, @abs(z + s.length * 0.05) / (s.length * 0.36))));

    return f.pos.add(f.basis.x.scale(x)).add(f.basis.y.scale(y)).add(f.basis.z.scale(z));
}

fn arcs(v: View, car: vehicle.Vehicle, f: Frame, slot: usize) void {
    const tier = auras[slot].tier;
    const level = auras[slot].level;
    const count: usize = switch (tier) {
        .off, .yellow, .shock => 0,
        .blue => 0,
        .orange => 2,
    };

    if (count == 0) return;

    const glow_col: Rgb = if (tier == .orange) .{ 255, 110, 30 } else .{ 40, 150, 255 };
    const core: Rgb = if (tier == .orange) .{ 255, 236, 200 } else .{ 215, 245, 255 };
    const step = @floor(clock * 14 + @as(f32, @floatFromInt(slot)) * 0.37);

    for (0..count) |k| {
        const fk: f32 = @floatFromInt(k);
        const seed = @mod(step, 211) + fk * 13.7;

        if (hash(seed, 17) < 0.45) continue;

        const a = skin(car, f, seed, 0);
        var b = skin(car, f, seed, 9);
        const d = b.sub(a);
        const len = d.length();

        if (len > 0.9) b = a.add(d.scale(0.9 / len));

        ribbon(v, .bolt, a, b, 0.42, 0.42, glow_col, 0.35 * level, 0.35 * level);
        ribbon(v, .bolt, a, b, 0.12, 0.12, core, 0.95 * level, 0.95 * level);
    }
}

fn cruise(car: vehicle.Vehicle) f32 {
    return smooth(28, 70, car.speed) * (if (car.rush.spinning()) @as(f32, 0.5) else 1);
}

fn column(v: View, tile: Tile, from: Vec3, back: Vec3, reach: f32, wide: f32, root: f32, c0: Rgb, c1: Rgb, alpha: f32, power: f32) void {
    const parts = 6;

    for (0..parts) |i| {
        const ua = @as(f32, @floatFromInt(i)) / parts;
        const ub = @as(f32, @floatFromInt(i + 1)) / parts;
        const a0 = alpha * std.math.pow(f32, 1 - ua, power) * smooth(0, 0.06, ua);
        const a1 = alpha * std.math.pow(f32, 1 - ub, power) * smooth(0, 0.06, ub);

        ribbon(v, tile, from.add(back.scale(reach * ua)), from.add(back.scale(reach * ub)), columnWidth(wide, root, ua), columnWidth(wide, root, ub), mix(c0, c1, ua), a0, a1);
    }
}

fn columnWidth(wide: f32, root: f32, u: f32) f32 {
    return wide * (root + (1 - root) * @sqrt(@min(u / 0.28, 1))) * (1 - 0.3 * u);
}

fn flameWidth(wide: f32, root: f32, u: f32) f32 {
    return wide * (root + (1 - root) * @sqrt(@min(u / 0.28, 1))) * (1 + 0.7 * u);
}

fn beams(v: View, car: vehicle.Vehicle, f: Frame, slot: usize) void {
    const a = auras[slot];

    if (a.tier != .shock or a.level <= 0.01) return;

    const back = f.basis.z.neg();
    const ebb = ebbing(car.nitro);
    const grow = smooth(0, 0.12, car.rush.since);
    const toward = back.dot(v.forward);
    const lit = a.level * grow * smooth(0, 0.35, burnLeft(car));
    const ramp = 0.7 + 0.3 * smooth(0, 0.16, car.rush.since);
    const count: usize = if (car.twoWheeled()) 1 else 2;
    const sp = cruise(car);

    for (0..count) |p| {
        const side: f32 = if (count == 1) 0 else if (p == 0) -1 else 1;
        const from = nozzle(car, f.pos, f.basis, side).sub(f.basis.y.scale(car.spec().height * 0.04)).sub(back.scale(0.05)).add(f.basis.x.scale(side * car.spec().width * 0.05));
        const ahead = from.sub(v.eye).dot(v.forward);
        const room: f32 = if (toward < -0.2) (ahead - 0.6) / -toward else 30;
        const cw = car.spec().width;
        const reach = std.math.clamp(cw * (2.0 + 1.2 * sp) * (0.5 + 0.5 * ebb) * (0.97 + 0.03 * @sin(clock * 9)), 0.3, @max(room, 0.3));
        const own = slot == driving.seat;

        if (own) {
            rlgl.rlDrawRenderBatchActive();
            rlgl.rlDisableDepthTest();
        }

        const dir = back.add(f.basis.x.scale(side * 0.015)).normalize();
        const tail = from.add(dir.scale(reach));

        if (own) hairs(v, car, f, from, side, reach, lit * (0.25 + 0.75 * ramp));

        column(v, .ribbon, from, dir, reach, cw * 0.16, 0.5, .{ 229, 12, 213 }, .{ 144, 28, 250 }, 0.17 * lit, 0.7);
        column(v, .ribbon, from, dir, reach * 0.5, cw * 0.085, 0.65, .{ 252, 32, 189 }, .{ 218, 36, 245 }, 0.36 * lit, 0.6);
        column(v, .ribbon, from, dir, reach * 0.3, cw * 0.05, 0.75, .{ 255, 228, 246 }, .{ 255, 160, 232 }, 0.55 * lit, 0.5);

        flame(v, from, dir, f, side, cw * (0.9 + 0.3 * sp) * (0.6 + 0.4 * ebb) * (0.35 + 0.65 * ramp), cw, lit * ramp);

        for ([_]f32{ -1, 1 }) |edge_at| {
            const off = f.basis.x.scale(edge_at * cw * 0.11);
            const far = f.basis.x.scale(edge_at * cw * 0.16 + side * cw * 0.01);

            ribbon(v, .jet, from.add(off), tail.add(far), cw * 0.014, cw * 0.022, .{ 255, 70, 205 }, 0.3 * lit, 0.04 * lit);
        }
        sprite(v, .glow, from.add(back.scale(cw * 0.08)), cw * 0.16, .{ 255, 196, 234 }, 0.4 * lit);
        sprite(v, .glow, from.add(back.scale(cw * 0.35)), cw * 0.6, .{ 228, 85, 214 }, 0.3 * lit);

        if (own) {
            rlgl.rlDrawRenderBatchActive();
            rlgl.rlEnableDepthTest();
        }

        sprite(v, .glow, from.add(back.scale(0.05)), cw * 0.48, .{ 240, 120, 200 }, 0.2 * lit);
        sprite(v, .glow, from.sub(back.scale(cw * 0.05)), cw * 0.26, .{ 246, 96, 208 }, 0.3 * lit);
    }

    if (count == 2) bumper(v, car, f, slot, lit);

    if (slot != driving.seat or nitro.skip & 1048576 != 0 or car.twoWheeled()) return;

    const s = car.spec();
    const swell: f32 = 1.032;
    const sx = s.width / 1.98 * swell;
    const sy = s.height / 1.3 * swell;
    const shell = f.pos.add(f.basis.y.scale(-vehicleart.heroes[car.kind].ground - s.height * 0.5 * (swell - 1)));
    const settle = 0.42 + 0.58 * (1 - smooth(0.25, 1.1, car.rush.since));
    const starts = [_][4]f32{ .{ 0.98, 0.45, -0.5, 0.07 }, .{ 0.8, 0.8, -0.5, 0.045 }, .{ 0.52, 1.21, -0.05, 0.025 }, .{ 0.82, 1.03, -0.16, 0.09 } };

    for (0..8) |k| {
        const fk: f32 = @floatFromInt(k);
        const sign: f32 = if (k % 2 == 0) -1 else 1;
        const at = starts[k / 2];
        const start = shell.add(f.basis.x.scale(sign * at[0] * sx)).add(f.basis.y.scale(at[1] * sy)).add(f.basis.z.scale(at[2] * s.length * swell));
        const ahead = start.sub(v.eye).dot(v.forward);
        const room: f32 = if (toward < -0.2) (ahead - 0.9) / -toward else 16;
        const want = 10 + hash(fk, 3.7) * 4;
        const reach = std.math.clamp(room, 0.5, want) * (0.3 + 0.7 * ebb);
        const run = start.add(back.scale(reach)).add(f.basis.x.scale(sign * reach * at[3]));
        const end = Vec3{ .x = run.x, .y = @max(@min(run.y, start.y), terrain.height(run.x, run.z) + 0.06), .z = run.z };

        const thick = k < 2 or k >= 6;

        if (thick) ribbon(v, .streak, start, end, 0.16, 0.34, .{ 174, 18, 246 }, 0.4 * lit * settle, 0.0);

        ribbon(v, .streak, start, end, if (thick) 0.06 else 0.03, if (thick) 0.15 else 0.07, .{ 250, 28, 201 }, (if (thick) @as(f32, 1.0) else 0.7) * lit * settle, 0.05 * lit * settle);
    }

    for ([_]f32{ -1, 1 }) |sign| {
        const flare_at = shell.add(f.basis.x.scale(sign * 0.9 * sx)).add(f.basis.y.scale(0.55 * sy)).add(f.basis.z.scale(-0.5 * s.length * swell));

        sprite(v, .glow, flare_at, 1.0, .{ 250, 170, 220 }, 0.55 * lit);
    }

    if (car.grounded) {
        // The soft atlas falloff leaves the pavement visible between the exhausts.
        const surface = f.pos.add(f.basis.y.scale(0.09));
        const front = surface.sub(back.scale(s.length * 0.28));
        const rear = surface.add(back.scale(s.length * 1.02));
        const spill = lit * smooth(0.02, 0.2, car.rush.since) * (0.55 + 0.45 * settle);
        plane(.glow, front, rear, f.basis.x, s.width * 3.15, s.width * 3.55, .{ 247, 28, 198 }, 0.26 * spill, 0.14 * spill);
    }
}

fn flame(v: View, from: Vec3, dir: Vec3, f: Frame, side: f32, len: f32, cw: f32, lit: f32) void {
    const ph = side * 1.7;
    const flick = 0.9 + 0.06 * @sin(clock * 63 + ph) + 0.04 * @sin(clock * 11 * std.math.tau / 6.28 + ph * 2);
    const curl = f.basis.x.scale((@sin(clock * 62 + ph) * 0.035 + @sin(clock * 9.5 + ph) * 0.05) * cw).add(f.basis.y.scale(@sin(clock * 71 + ph) * 0.02 * cw));
    const base = from.sub(dir.scale(cw * 0.12));
    const tip = base.add(dir.scale(len * flick)).add(curl);
    const wide = cw * (0.17 + 0.015 * @sin(clock * 57 + ph));

    for (0..5) |i| {
        const u = (@as(f32, @floatFromInt(i)) + 0.5) / 5;

        sprite(v, .glow, base.add(tip.sub(base).scale(u)), wide * (1.3 - 0.6 * u), .{ 255, 90, 205 }, 0.14 * lit * (1 - 0.6 * u));
    }

    ribbon(v, .lick, base, tip, wide, wide, .{ 255, 50, 196 }, 0.7 * lit, 0.7 * lit);
    ribbon(v, .flame, base, tip, wide * 0.82, wide * 0.82, .{ 255, 178, 232 }, 0.7 * lit, 0.7 * lit);
    ribbon(v, .flame, base, base.add(dir.scale(len * flick * 0.75)).add(curl.scale(0.7)), wide * 0.6, wide * 0.6, .{ 255, 246, 253 }, lit, lit);
}

fn hairs(v: View, car: vehicle.Vehicle, f: Frame, from: Vec3, side: f32, reach: f32, lit: f32) void {
    const cw = car.spec().width;
    const h = car.spec().height;
    const back = f.basis.z.neg();

    for (0..5) |i| {
        const fi: f32 = @floatFromInt(i);
        const r0 = hash(fi + side * 7, 1.3);
        const r1 = hash(fi + side * 7, 2.9);
        const r2 = hash(fi + side * 7, 5.1);
        const wave = 0.85 + 0.15 * @sin(clock * (5 + r2 * 4) + fi);
        const start = from.add(f.basis.x.scale(side * (r0 - 0.35) * cw * 0.32)).add(f.basis.y.scale((r1 - 0.4) * h * 0.22));
        const dir = back.add(f.basis.x.scale(side * (0.01 + 0.07 * r0))).add(f.basis.y.scale(-0.02 - 0.05 * r1)).normalize();
        const len = reach * (0.9 + 1.1 * r2) * wave;
        const end = start.add(dir.scale(len));
        const hot = r2 > 0.7;
        const col: Rgb = if (hot) .{ 255, 200, 238 } else .{ 255, 70 + 50 * r1, 205 };
        const a0 = (0.14 + 0.16 * r1) * lit;

        ribbon(v, .ribbon, start, end, 0.02 + 0.02 * r0, 0.04 + 0.05 * r0, col, a0, a0 * 0.15);
    }
}

const neon_lines = [_][6]f32{
    .{ -0.55, 1.25, -0.17, -0.05, 1.12, -0.3 },
    .{ 0.1, 1.08, -0.33, 0.6, 1.0, -0.43 },
    .{ 0.5, 1.26, -0.16, 0.02, 1.14, -0.29 },
    .{ -0.12, 1.07, -0.34, -0.58, 1.0, -0.43 },
    .{ -0.3, 1.3, 0.25, -0.36, 1.29, -0.12 },
    .{ 0.3, 1.3, 0.25, 0.36, 1.29, -0.12 },
};

fn neon(v: View, car: vehicle.Vehicle, f: Frame, lit: f32) void {
    const s = car.spec();
    const swell: f32 = 1.032;
    const sx = s.width / 1.98 * swell;
    const sy = s.height / 1.3 * swell;
    const shell = f.pos.add(f.basis.y.scale(-vehicleart.heroes[car.kind].ground - s.height * 0.5 * (swell - 1)));

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthTest();

    if (pass == .hero) {
        rlgl.rlSetBlendFactors(0x0304, 1, 0x8006);
        rlgl.rlSetBlendMode(rlgl.RL_BLEND_CUSTOM);
    }

    var cores: [neon_lines.len * 5]struct { Vec3, Vec3, [4]f32 } = undefined;
    var count: usize = 0;

    for (neon_lines, 0..) |l, i| {
        const fi: f32 = @floatFromInt(i);
        const k = lit * (0.85 + 0.15 * @sin(clock * (13 + fi * 3) + fi));
        const t0 = 0.08 * hash(fi, 4.1);
        const t1 = 1 - 0.12 * hash(fi, 6.3);
        var prev: Vec3 = undefined;

        for (0..6) |n| {
            const u = t0 + (t1 - t0) * @as(f32, @floatFromInt(n)) / 5;
            const bow = @sin((u - t0) / @max(t1 - t0, 0.01) * std.math.pi);
            const jx = bow * (hash(fi, 2.2) - 0.5) * 0.07 + 0.01 * @sin(clock * 3 + fi + u * 5);
            const jy = bow * (hash(fi, 3.7) - 0.5) * 0.05;
            const p = shell.add(f.basis.x.scale((l[0] + (l[3] - l[0]) * u + jx) * sx * 0.84)).add(f.basis.y.scale((l[1] + (l[4] - l[1]) * u + jy) * sy * 0.93)).add(f.basis.z.scale((l[2] + (l[5] - l[2]) * u) * s.length * swell));

            if (n > 0) {
                const ua = t0 + (t1 - t0) * @as(f32, @floatFromInt(n - 1)) / 5;
                const taper_a = smooth(0, 0.25, ua - t0) * smooth(0, 0.25, t1 - ua);
                const taper_b = smooth(0, 0.25, u - t0) * smooth(0, 0.25, t1 - u);
                const wa = std.math.clamp(prev.sub(v.eye).length() * 0.0052, 0.011, 0.034) * (0.45 + 0.55 * taper_a);
                const wb = std.math.clamp(p.sub(v.eye).length() * 0.0052, 0.011, 0.034) * (0.45 + 0.55 * taper_b);

                ribbon(v, .ribbon, prev, p, wa * 2.6, wb * 2.6, .{ 255, 30, 180 }, 0.3 * k, 0.3 * k);
                cores[count] = .{ prev, p, .{ wa, wb, k * (0.6 + 0.4 * taper_a), k * (0.6 + 0.4 * taper_b) } };
                count += 1;
            }

            prev = p;
        }
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);

    for (cores[0..count]) |c| ribbon(v, .jet, c[0], c[1], c[2][0], c[2][1], .{ 255, 50, 190 }, c[2][2], c[2][3]);

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ADDITIVE);
    rlgl.rlEnableDepthTest();
}

fn bumper(v: View, car: vehicle.Vehicle, f: Frame, slot: usize, lit: f32) void {
    const cw = car.spec().width;
    const h = car.spec().height;
    const own = slot == driving.seat;
    const pipe = nozzle(car, f.pos, f.basis, 0);

    if (own) {
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlDisableDepthTest();
    }

    const twin: usize = if (car.twoWheeled()) 1 else 2;

    for (0..twin) |k| {
        const side: f32 = if (twin == 1) 0 else if (k == 0) -1 else 1;
        const at = nozzle(car, f.pos, f.basis, side).add(f.basis.z.scale(-0.04));

        sprite(v, .glow, at, cw * 0.3, .{ 255, 225, 248 }, 0.6 * lit);
    }

    const left = nozzle(car, f.pos, f.basis, -1);
    const right = nozzle(car, f.pos, f.basis, 1);

    if (!car.twoWheeled()) {
        for (0..7) |k| {
            const t = -0.45 + 1.9 * @as(f32, @floatFromInt(k)) / 6;
            const at = left.lerp(right, t).add(f.basis.y.scale(h * 0.04)).add(f.basis.z.scale(-0.1));

            sprite(v, .glow, at, cw * 0.46, .{ 255, 120, 215 }, 0.17 * lit);
        }
    }

    if (own) {
        rlgl.rlDrawRenderBatchActive();
        rlgl.rlEnableDepthTest();
    }

    sprite(v, .glow, pipe.sub(f.basis.z.scale(cw * 0.45)).sub(f.basis.y.scale(h * 0.15)), cw * 1.9, .{ 200, 80, 220 }, 0.08 * lit);
}

fn burst(v: View, g: *const Game, b: Burst) void {
    const car = g.vehicles[b.slot];

    if (car.rush.wrecked()) return;

    const f = frame(g, car);
    const col = tierColor(b.tier);
    const hot = hotColor(b.tier);
    const s = car.spec();
    const fwd = f.basis.z;
    const mid = f.pos.add(f.basis.y.scale(s.height * 0.5));
    const origin = mid.add(fwd.scale(s.length * 0.5 + 2.2)).add(.{ .y = 0.35 });
    if (b.tier == .shock) return;

    if (b.age < 0.26) {
        const k = b.age / 0.26;
        const fade = (1 - k) * (1 - k);
        const rear = nozzle(car, f.pos, f.basis, 0);

        const size: f32 = if (b.tier == .yellow) 0.6 else 1;

        sprite(v, .glow, rear.add(f.basis.z.scale(-0.3)), (1.4 + k * 3.2) * size, if (b.tier == .yellow) .{ 255, 160, 40 } else .{ 120, 225, 255 }, fade * 0.85);
        sprite(v, .flare, rear.add(f.basis.z.scale(-0.2)), (1.8 + k * 5) * size, if (b.tier == .yellow) .{ 255, 236, 190 } else .{ 235, 252, 255 }, fade * (0.5 + 0.5 * size));

        for (0..9) |i| {
            const fi: f32 = @floatFromInt(i);
            const ang = (fi / 9.0) * std.math.pi + 0.15;
            const out = f.basis.x.scale(@cos(ang)).add(f.basis.y.scale(@sin(ang)));

            ribbon(v, .streak, rear.add(out.scale((0.35 + k * 1.2) * size)), rear.add(out.scale((1.0 + k * 3.4) * size)).sub(f.basis.z.scale(k * 1.6)), 0.06, 0.16, if (b.tier == .yellow) (if (i % 2 == 0) .{ 255, 240, 200 } else .{ 255, 150, 30 }) else if (i % 2 == 0) .{ 220, 250, 255 } else .{ 90, 200, 255 }, fade, fade * 0.7);
        }
    }

    if (b.tier == .yellow) return;

    const life: f32 = 0.5;

    if (b.age >= life) return;

    const k = b.age / life;
    const fade = std.math.pow(f32, 1 - k, 1.4) * smooth(0, 0.04, b.age);

    if (b.age < 0.2) sprite(v, .glow, origin, 1.6 + b.age * 14, hot, (1 - b.age / 0.2) * 0.8);

    const rays: usize = 14;

    for (0..rays) |i| {
        const fi: f32 = @floatFromInt(i);
        const ang = (fi + hash(b.seed, fi)) / @as(f32, @floatFromInt(rays)) * std.math.tau;
        const out = f.basis.x.scale(@cos(ang)).add(f.basis.y.scale(@sin(ang) * 0.7 + 0.12));
        const pace = 8 + hash(b.seed, fi + 5) * 16;
        const r0 = 0.5 + b.age * pace * 0.5;
        const r1 = r0 + 1.2 + b.age * pace * 1.1;
        const a = origin.add(out.scale(r0)).sub(fwd.scale(b.age * pace * 0.5));
        const e = origin.add(out.scale(r1)).sub(fwd.scale(b.age * pace * 1.7 + 1));

        ribbon(v, .streak, a, e, 0.12, 0.4 + hash(b.seed, fi + 7) * 0.3, if (i % 3 == 0) hot else col, fade * 0.3, fade * 0.45);
    }
}

fn sway(age: f32, flank: f32) f32 {
    return flank * @sin(age * 8) * @min(age * 2.2, 0.85);
}

fn trailsDraw(eye: Vec3) void {
    for (&trails) |*t| {
        for (0..trail_cap - 1) |n| {
            const i = (t.head + trail_cap - 1 - n) % trail_cap;
            const j = (i + trail_cap - 1) % trail_cap;
            const a = t.marks[i];
            const b = t.marks[j];

            if (!a.joined) continue;

            const life: f32 = if (a.tier == .shock) 0.7 else 0.46;

            if (a.tier != .shock or a.age >= life or b.age >= life * 1.4) continue;

            if (a.pos[0].sub(eye).flatLength() > 130 or a.pos[0].sub(b.pos[0]).flatLength() > 8) continue;

            const shock = a.tier == .shock;
            const aa = std.math.clamp(1 - a.age / life, 0, 1) * 0.95;
            const ab = std.math.clamp(1 - b.age / life, 0, 1) * 0.95;
            _ = shock;

            for (0..2) |w| {
                const d = b.pos[w].sub(a.pos[w]);
                const side = (Vec3{ .y = 1 }).cross(d).normalize();

                plane(.ribbon, a.pos[w], b.pos[w], side, 0.34, 0.34, .{ 223, 12, 222 }, aa * 0.3 * a.lit, ab * 0.3 * b.lit);
                plane(.jet, a.pos[w].add(.{ .y = 0.02 }), b.pos[w].add(.{ .y = 0.02 }), side, 0.07, 0.07, .{ 255, 77, 217 }, aa * 0.8 * a.lit, ab * 0.8 * b.lit);
            }
        }
    }
}

fn chevrons(ramp: ramps.Ramp, eye: Vec3) void {
    const col: Rgb = if (ramp.kind == .jump) .{ 255, 178, 30 } else .{ 255, 40, 160 };
    const arm = ramp.width * 0.42;
    const raise = Vec3{ .y = 0.09 };

    for (0..4) |k| {
        const s0 = ramp.length * @as(f32, @floatFromInt(k)) / 4;
        const s1 = ramp.length * @as(f32, @floatFromInt(k + 1)) / 4;
        const near = std.math.clamp((ramp.point((s0 + s1) * 0.5, 0).sub(eye).length() - 8) / 10, 0, 1);
        const shine = (0.22 + 0.1 * @sin(clock * 5 - @as(f32, @floatFromInt(k)) * 1.3)) * near;

        quad(.glow, .{ ramp.point(s0, -ramp.width * 0.5).add(raise), ramp.point(s1, -ramp.width * 0.5).add(raise), ramp.point(s1, ramp.width * 0.5).add(raise), ramp.point(s0, ramp.width * 0.5).add(raise) }, col, shine, shine);
    }

    for (0..5) |i| {
        const fi: f32 = @floatFromInt(i);
        const run = @mod(clock * 1.1 + fi / 5.0, 1);
        const s = run * (ramp.length - 2.2);
        const alpha = 0.95 * smooth(0, 0.12, run) * (1 - smooth(0.85, 1, run));

        for ([_]f32{ -1, 1 }) |side| {
            const out0 = ramp.point(s, side * arm).add(raise);
            const out1 = ramp.point(s + 0.75, side * arm).add(raise);
            const mid1 = ramp.point(s + 2.2, 0).add(raise);
            const mid0 = ramp.point(s + 1.45, 0).add(raise);

            quad(.ribbon, .{ out0, out1, mid1, mid0 }, col, alpha, alpha);
        }
    }

    const pulse = 0.7 + 0.3 * @sin(clock * 7);

    for ([_]f32{ -0.5, 0.5 }) |side| {
        const foot = ramp.point(0.3, (ramp.width + 0.7) * side);

        plane(.ribbon, foot, foot.add(.{ .y = 4.6 }), ramp.right, 0.5, 0.35, col, 0.9, 0.45);
        plane(.ribbon, foot, foot.add(.{ .y = 4.6 }), ramp.fwd, 0.5, 0.35, col, 0.9, 0.45);
        plane(.glow, foot.add(.{ .y = 4.1 }), foot.add(.{ .y = 5.3 }), ramp.right, 1.2, 1.2, col, 0.8 * pulse, 0.8 * pulse);
    }

    const over = ramp.point(ramp.length * 0.55, 0);

    for (0..3) |i| {
        const fi: f32 = @floatFromInt(i);
        const lift = 3.4 + fi * 0.75 + 0.18 * @sin(clock * 3.4);
        const lit = (0.35 + 0.65 * smooth(0.2, 1, 1 - @abs(@mod(clock * 1.9 - fi / 3.0, 1) - 0.5) * 2)) * 0.95;
        const apex = over.add(.{ .y = lift + 0.7 });

        for ([_]f32{ -1, 1 }) |side| {
            const end = over.add(ramp.right.scale(side * ramp.width * 0.3)).add(.{ .y = lift });

            plane(.ribbon, end, apex, .{ .y = 1 }, 0.6, 0.6, col, lit, lit);
        }
    }

    for ([_]f32{ -0.5, 0.5 }) |side| {
        var prev = ramp.point(0, ramp.width * side).add(.{ .y = 0.1 });

        for (1..7) |k| {
            const next = ramp.point(ramp.length * @as(f32, @floatFromInt(k)) / 6, ramp.width * side).add(.{ .y = 0.1 });

            plane(.ribbon, prev, next, ramp.right, 0.36, 0.36, col, 0.55 * pulse, 0.55 * pulse);
            prev = next;
        }
    }

    plane(.ribbon, ramp.point(ramp.length - 0.18, -ramp.width * 0.5).add(.{ .y = 0.1 }), ramp.point(ramp.length - 0.18, ramp.width * 0.5).add(.{ .y = 0.1 }), ramp.fwd, 0.55, 0.55, col, pulse, pulse);
}

const wrap_reach: f32 = 50;

pub fn ebbing(fill: f32) f32 {
    return std.math.clamp((fill - 0.02) / 0.1, 0, 1);
}

fn charge(s: rush.State) f32 {
    if (s.tier == .yellow and s.tap_full and s.since < rush.tap_window) return 0.9;

    if (s.tier == .shock) return 0;

    return 0;
}
const wrap_cap = 3;
const shock_wrap_cap = 2;

fn wraps(art: *const vehicleart.Art, g: *const Game, v: View) void {
    var order: [race.racer_count]u8 = undefined;
    var gaps: [race.racer_count]f32 = undefined;
    var n: usize = 0;

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        const s = car.rush;

        if (!drawn(i) or s.wrecked() or auras[i].level <= 0.01) continue;

        const gap = car.pos.sub(v.eye).length();

        if (gap > wrap_reach or !gfx.sphereVisible(car.pos, 4)) continue;

        var at = n;

        while (at > 0 and gaps[at - 1] > gap) : (at -= 1) {
            gaps[at] = gaps[at - 1];
            order[at] = order[at - 1];
        }

        gaps[at] = gap;
        order[at] = @intCast(i);
        n += 1;
    }

    if (n == 0) return;

    const w = wrapper();

    var shocks: usize = 0;

    for (order[0..n]) |slot| {
        if (auras[slot].tier == .shock) shocks += 1;
    }

    for (order[0..@min(n, if (shocks > 0) shock_wrap_cap else @as(usize, wrap_cap))], 0..) |slot, rank| {
        const car = g.vehicles[slot];
        const ha = if (art.models[car.kind]) |*model| model else continue;
        const hero = vehicleart.heroes[car.kind];
        const s = car.rush;
        const f = frame(g, car);
        const close = driving.seat == slot or gaps[rank] < 12;
        const body_model = if (close) ha.mid orelse ha.body else ha.far orelse ha.mid orelse ha.body;
        const aura = auras[slot];
        const col = aura.color;
        const hot = aura.hot;
        const flash = @exp(-@max(0, s.since - 0.18) * 6) * smooth(0, 0.06, s.since);
        const shock = aura.tier == .shock;
        const ebb: f32 = if (shock) ebbing(car.nitro) else 1;
        const strength: f32 = @min(1, aura.strength * (1 + (if (shock) @as(f32, 0) else 0.25) * flash)) * (if (shock) aura.level * aura.level * aura.level else aura.level) * ebb;
        const cold = [3]f32{ 1.0, 0.62, 0.9 };
        const mixed: f32 = if (shock) std.math.clamp(1 - s.since / 0.22, 0, 1) else 0;
        const tone = [4]f32{ col[0] / 255, col[1] / 255, col[2] / 255, strength };
        const bright = [3]f32{ hot[0] / 255 + (cold[0] - hot[0] / 255) * mixed, hot[1] / 255 + (cold[1] - hot[1] / 255) * mixed, hot[2] / 255 + (cold[2] - hot[2] / 255) * mixed };
        const state = [2]f32{ @mod(clock + @as(f32, @floatFromInt(slot)), 64), charge(s) * aura.level };
        const scale = hero.scale;
        const grow: f32 = 1.032;
        const base = f.pos.add(f.basis.y.scale(-hero.ground - car.spec().height * 0.5 * (grow - 1)));
        const transform = mesh.transform(base, f.basis, scale * grow);
        const lines: f32 = if (aura.lines > 0.97) 1 else aura.lines;
        const model = if (!shock and lines <= 0.59 and state[1] == 0) ha.lampBody(body_model) else body_model;

        rl.SetShaderValue(w.shader, w.tone, &tone, rl.SHADER_UNIFORM_VEC4);
        // The shell uses a uniform scale and an orthonormal basis. Shading in
        // local metres avoids sending world position and normal per vertex.
        const relative = v.eye.sub(base).scale(1 / grow);
        const local_eye = [3]f32{ relative.dot(f.basis.x), relative.dot(f.basis.y), relative.dot(f.basis.z) };
        rl.SetShaderValue(w.shader, w.view, &local_eye, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(w.shader, w.wrap, &state, rl.SHADER_UNIFORM_VEC2);
        rl.SetShaderValue(w.shader, w.hot, &bright, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(w.shader, w.scale, &scale, rl.SHADER_UNIFORM_FLOAT);
        const dims = [3]f32{ car.spec().width, car.spec().height, car.spec().length };

        rl.SetShaderValue(w.shader, w.body, &dims, rl.SHADER_UNIFORM_VEC3);

        const lamp: [4]f32 = switch (aura.tier) {
            .orange => .{ 1.0, 0.28, 0.12, 1.3 * aura.level },
            .blue => .{ 0.12, 0.62, 1.0, 0.45 * aura.level },
            .shock => .{ 1.0, 0.35, 0.8, 5.0 * strength },
            .yellow => .{ 1.0, 0.62, 0.25, 0.6 * aura.level },
            else => .{ 0, 0, 0, 0 },
        };

        rl.SetShaderValue(w.shader, w.lamp, &lamp, rl.SHADER_UNIFORM_VEC4);
        rl.SetShaderValue(w.shader, w.lines, &lines, rl.SHADER_UNIFORM_FLOAT);

        for (0..@intCast(model.meshCount)) |i| {
            if (model.materials[@intCast(model.meshMaterial[i])].maps[0].color.a < 250) continue;

            gfx.tally(model.meshes[i], 1);
            rl.DrawMesh(model.meshes[i], w.material, transform);
        }
    }
}

pub fn glow(r: *gfx.Renderer, art: *const vehicleart.Art, g: *const Game, v: View) void {
    if (r.phase == .shadow or !nitro.extras) return;

    if (atlas == null) atlas = buildAtlas();

    fxlib.setAir(r.environment.id);
    quads = 0;
    r.blend(true);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendFactorsSeparate(0x0302, 0x0303, 1, 0x0303, 0x8006, 0x8006);
    rlgl.rlSetBlendMode(rlgl.RL_BLEND_CUSTOM_SEPARATE);

    wreckFires(g, v);

    if (pass != .hero and nitro.skip & 8 == 0) skidsDraw(v.eye);

    for (puffs, 0..) |p, index| {
        if (pass == .hero or p.life <= 0 or nitro.skip & (16 | 1024) != 0 or p.pos.sub(v.eye).length() > 110) continue;

        const k = 1 - std.math.clamp(p.life / p.total, 0, 1);
        const size = p.size + p.grow * k * (2 - k);

        if (p.kind == tyre_kind) {
            const near = @min(size, p.pos.sub(v.eye).length() * 0.55);

            const along = (Vec3{ .x = p.vel.x, .z = p.vel.z }).normalize();
            const at = p.pos.add(.{ .y = near * 0.3 });
            const half = fxlib.drawnOut(v.eye, v.up, at, along, near * (1.3 + 0.35 * (1 - k)), near * 0.7);
            const fade = std.math.clamp((at.sub(v.eye).dot(v.forward) - 0.6) / (0.4 + near * 0.4), 0, 1);
            const rx = if (index % 2 == 0) half[0] else half[0].neg();
            const alpha = p.alpha * std.math.pow(f32, 1 - k, 1.5) * smooth(0, 0.08, k) * fade;

            quad(.mist, .{ at.sub(rx).sub(half[1]), at.add(rx).sub(half[1]), at.add(rx).add(half[1]), at.sub(rx).add(half[1]) }, fxlib.inAir(p.shade), alpha, alpha);

            continue;
        }

        if (p.soft) {
            const near = @min(size, p.pos.sub(v.eye).length() * 0.55);
            const tile: Tile = if (p.kind == 255) .ring else @fromBackingInt(@intCast(@backingInt(Tile.cloud) + p.kind));
            const shade = if (p.warm > 0) mix(.{ 150, 82, 42 }, fxlib.inAir(p.shade), smooth(0, p.warm, k)) else fxlib.inAir(p.shade);

            spinSprite(v, tile, p.pos, near, if (p.kind == 255) 0 else p.angle + p.turn * k * p.total, shade, p.alpha * (1 - k * k) * smooth(0, 0.07, k));

            continue;
        }

        facingOver(v, .smoke, p.pos, size, fxlib.inAir(p.shade), p.alpha * (1 - k) * smooth(0, 0.08, k + 0.02), if (p.low) @min(p.pos.y - 0.06, terrain.height(p.pos.x, p.pos.z) + 0.08) else p.pos.y - 0.5);
    }

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA_PREMULTIPLY);

    if (nitro.skip & 1 == 0) wraps(art, g, v);

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ADDITIVE);

    if (nitro.skip & 8 == 0 and pass != .hero) trailsDraw(v.eye);

    for (if (pass == .hero) ramps.active()[0..0] else ramps.active()) |ramp| {
        const at = ramp.point(ramp.length * 0.5, 0);

        if (terrain.current != .forest_race and terrain.current != .desert_race and at.sub(v.eye).length() < 320 and gfx.sphereVisible(at, ramp.length)) chevrons(ramp, v.eye);
    }

    for (nitro.field.bottles[0..nitro.field.bottle_count], 0..) |b, i| {
        if (pass == .hero or b.wait > 0) continue;

        const at = bottleAt(b, i);
        const gap = at.sub(v.eye).length();

        if (gap > 130 or !gfx.sphereVisible(at, 2.5) or (gap > 5 and !pvs.visible(v.eye, at, 1))) continue;

        sprite(v, .glow, at, 2.1, .{ 40, 140, 255 }, 0.5);
        ribbon(v, .streak, b.pos, b.pos.add(.{ .y = 4.2 }), 0.75, 0.5, .{ 60, 170, 255 }, 0.55, 0.35);
        plane(.ring, b.pos.add(.{ .y = 0.1, .z = 1.0 }), b.pos.add(.{ .y = 0.1, .z = -1.0 }), .{ .x = 1 }, 2.0, 2.0, .{ 70, 180, 255 }, 0.6, 0.6);
    }

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        if (!drawn(i) or car.rush.wrecked() or auras[i].level <= 0.01) continue;

        const gap = car.pos.sub(v.eye).length();

        if (gap > 160 or (gap > 8 and !gfx.sphereVisible(car.pos, 6))) continue;

        const f = frame(g, car);

        if (nitro.skip & 2 == 0) flames(v, car, f, i, gap < 40);

        if (gap < 80 and nitro.skip & 4 == 0) beams(v, car, f, i);

        if (gap < 45 and nitro.skip & 2 == 0) arcs(v, car, f, i);
    }

    for (bursts) |b| {
        if (pass != .hero and b.age < 1.2 and nitro.skip & (16 | 4096) == 0) burst(v, g, b);
    }

    for (blasts) |b| {
        if (pass == .hero or b.age >= 0.4 or nitro.skip & (16 | 512) != 0) continue;

        const k = b.age / 0.4;

        facing(v, .glow, b.pos, b.size * (2 + k * 5), b.color, (1 - k) * (1 - k));
        facing(v, .flare, b.pos, b.size * (3 + k * 8), .{ 255, 240, 220 }, (1 - k) * (1 - k) * 0.9);
        facing(v, .ring, b.pos, b.size * (1 + k * 11), b.color, (1 - k) * 0.7);
    }

    for (sparks) |s| {
        if (pass == .hero or s.life <= 0 or nitro.skip & 16 != 0 or s.pos.sub(v.eye).length() > 100) continue;

        const k = std.math.clamp(s.life / s.total, 0, 1);

        if (s.ember) {
            if (nitro.skip & 2048 != 0) continue;

            const age = 1 - k;
            const grow = 1 - (1 - age) * (1 - age);

            spinSprite(v, .fire, s.pos, s.size * (0.75 + 0.6 * grow), s.spin + age * 0.8, heat(age * s.cool), 0.55 * std.math.pow(f32, k, 1.8) * smooth(0, 0.06, age));

            continue;
        }

        ribbon(v, .streak, s.pos, s.pos.sub(s.vel.scale(s.tail)), s.size * 1.6, s.size * 0.5, s.color, @min(1, k * 2), 0.1);
    }

    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlEnableDepthMask();
    rlgl.rlEnableBackfaceCulling();
    r.blend(false);
    gfx.draw_calls += 2;
    gfx.draw_tris += quads * 2;
}
