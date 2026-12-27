const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const game_mod = @import("game.zig");
const audio = @import("audio.zig");
const driving = @import("driving.zig");
const vehicleart = @import("vehicleart.zig");
const nitrofx = @import("nitrofx.zig");
const nitroview = @import("nitroview.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");
const haptics = @import("haptics.zig");
const brawl = @import("brawl.zig");
const speedfx = @import("speedfx.zig");

const Game = game_mod.Game;
const Controls = game_mod.Controls;
const Vec3 = shared.math.Vec3;
const rush = shared.rush;
const vehicle = shared.vehicle;
const race = shared.race;

pub var field: rush.Field = .{};

var cursor: u32 = 0;
var boost_was = false;
var trick_latch = false;
var shock_latch = false;
var strike_swallowed = false;
const rival_reach: f32 = 6.5;
var queued: u8 = 0;
var sent = false;
var pinch_view: f32 = 0;
var rise_view: f32 = 0;
var sway_view: f32 = 0;
var sway_clock: f32 = 0;
var lift_view: f32 = 0;
var air_view: f32 = 0;
var dive_view: f32 = 0;
var rolled: u8 = 0;
var lag_y: f32 = 0;
var height_view: f32 = 0;
var hop_view: f32 = 0;
var kick: f32 = 0;
var jolt: f32 = 0;
var slow_left: f32 = 0;
var punch_view: f32 = 0;

const slow_time: f32 = 0.9;
const drift_called: f32 = 0.45;

pub fn start(g: *Game) void {
    field.start(g.vehicles[0..race.racer_count]);
    field.seed = if (std.c.getenv("DF_NITRO") != null) 7 else g.prng.random().int(u32);
    extras = readExtras();
    skip = readSkip();

    if (!extras or skip & 32 != 0) shared.ramps.clear();

    if (!extras or skip & 128 != 0) field.bottle_count = 0;
    cursor = field.head;
    boost_was = false;
    queued = 0;
    sent = false;
    trick_latch = false;
    shock_latch = false;
    pinch_view = 0;
    sway_view = 0;
    sway_clock = 0;
    rise_view = 0;
    lift_view = 0;
    air_view = 0;
    dive_view = 0;
    rolled = 0;
    kick = 0;
    jolt = 0;
    slow_left = 0;
    punch_view = 0;
    stress_on = readStress();
    logging = std.c.getenv("DF_RUSHLOG") != null;
    nitrofx.reset();
    nitroview.reset();
}

pub fn route(g: *const Game, c: *Controls) void {
    const me = race.player_slot;
    const v = g.vehicles[me];

    if (!v.twoWheeled()) return;

    if (c.trick and c.strike[0]) {
        var near = false;

        for (g.vehicles[0..race.racer_count], 0..) |other, i| {
            if (i == me or !other.alive() or other.rush.wrecked() or g.race.crashed(i)) continue;

            if (other.pos.sub(v.pos).flatLength() < rival_reach) near = true;
        }

        if (near) c.trick = false else strike_swallowed = true;
    }

    if (strike_swallowed) {
        if (!c.strike_down[0]) strike_swallowed = false;

        c.strike[0] = false;
        c.strike_down[0] = false;
    }

    if (v.rush.spinning() or v.rush.roll_goal != 0 or brawl.fighter(me).held_by != shared.brawl.none or brawl.field.holding(me)) c.trick = false;
}

pub fn collect(c: Controls) void {
    if (c.boost and !boost_was) queued = @min(queued + 1, 3);

    boost_was = c.boost;

    if (c.trick) trick_latch = true;

    if (c.shock) shock_latch = true;
}

pub fn playerInput(g: *Game, input: *vehicle.Input) void {
    if (!g.race.canDrive(race.player_slot)) {
        queued = 0;
        sent = false;
        trick_latch = false;
        shock_latch = false;
        input.boost = false;
        input.trick = false;
        input.shock = false;

        return;
    }

    sent = !sent and queued > 0;

    if (sent) queued -= 1;

    input.boost = sent;
    input.trick = trick_latch;
    input.shock = shock_latch;
    trick_latch = false;
    shock_latch = false;

    script(g, input);
}

pub fn begin(g: *Game) void {
    field.prepare(&g.race, g.vehicles[0..race.racer_count]);
}

pub fn botInput(g: *Game, slot: usize, input: *vehicle.Input, dt: f32) void {
    const t = &shared.race.route.track;
    const ahead = g.race.racers[slot].route_distance + @max(g.vehicles[slot].speed, 10) * 1.3;

    const scripted = slot == race.player_slot and std.c.getenv("DF_NITRO") != null;

    if (!scripted) field.botInput(&g.race, g.vehicles[0..race.racer_count], slot, input, g.race_bots.plannedSpeed(g.vehicles[slot].kind, t.indexAt(ahead)), dt);

    stress(g, slot, input);

    if (slot == race.player_slot) script(g, input);
}

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

var stress_on = false;
var logging = false;
pub var extras = true;
pub var skip: u32 = 0;

fn readSkip() u32 {
    if (std.c.getenv("DF_NITROSKIP")) |text| return std.fmt.parseInt(u32, std.mem.span(text), 10) catch 0;

    if (!assets.mobile) return 0;

    var prop: [92]u8 = @splat(0);
    const len = __system_property_get("debug.df.nitroskip", &prop);

    if (len <= 0) return 0;

    return std.fmt.parseInt(u32, prop[0..@intCast(len)], 10) catch 0;
}

fn readExtras() bool {
    if (std.c.getenv("DF_NONITROFX") != null) return false;

    if (!assets.mobile) return true;

    var prop: [92]u8 = @splat(0);

    return __system_property_get("debug.df.nitrofx", &prop) <= 0 or prop[0] != '0';
}

fn readStress() bool {
    if (std.c.getenv("DF_SHOCKS") != null) return true;

    if (!assets.mobile) return false;

    var prop: [92]u8 = @splat(0);

    return __system_property_get("debug.df.shocks", &prop) > 0 and prop[0] == '1';
}

fn stress(g: *Game, slot: usize, input: *vehicle.Input) void {
    if (!stress_on or !g.race.canDrive(slot)) return;

    if (slot != race.player_slot and slot % 3 != 0) return;

    const phase = @mod(g.race.clock + 4.5, 6);

    if (phase < 0.04) g.vehicles[slot].nitro = 1;

    if (phase >= 0.05 and phase < 0.09) input.boost = true;
    if (phase >= 0.09 and phase < 0.16) input.boost = false;
    if (phase >= 0.16 and phase < 0.2) input.boost = true;
}

pub fn tick(g: *Game, dt: f32) void {
    field.step(&g.race, g.vehicles[0..race.racer_count], dt);
    drain(g);

    if (logging and field.tick % 60 == 0) {
        std.debug.print("RUSH t={d:.1}", .{g.race.clock});

        for (g.vehicles[0..race.racer_count], g.race.racers) |v, r| std.debug.print(" {d:.0}/{d:.0}/{s}/{d}", .{ r.progress, v.speed, @tagName(v.rush.tier), r.resets });

        std.debug.print("\n", .{});
    }
}

fn drain(g: *Game) void {
    const me = race.player_slot;

    while (field.event(&cursor)) |e| {
        const mine = e.from == me;
        const hit = e.to == me;

        if (logging) std.debug.print("RUSH t={d:.2} {s} from={d} to={d} tier={s} value={d:.2} at={d:.0} speed={d:.0}\n", .{ g.race.clock, @tagName(e.kind), e.from, e.to, @tagName(e.tier), e.value, g.race.racers[e.from].route_distance, g.vehicles[e.from].speed });

        nitrofx.event(g, e);

        switch (e.kind) {
            .boost => {
                const at: ?Vec3 = if (mine) null else e.at;
                const level: f32 = if (mine) 1 else 0.6;

                switch (e.tier) {
                    .off, .yellow => {},
                    .blue => {
                        audio.cue(.nitro, at, level, 1.35);
                        audio.cue(.charge, at, level * 0.8, 1.5);
                    },
                    .orange => {
                        audio.cue(.nitro, at, level, 0.85);
                        audio.cue(.fire_blast, at, level * 0.55, 1.3);
                    },
                    .shock => {
                        audio.cue(.boom_big, at, level * 0.8, 1.45);
                        audio.cue(.fire_blast, at, level, 0.75);
                        audio.cue(.nitro, at, level, 0.65);
                    },
                }

                if (mine) {
                    nitroview.activated(e.tier);

                    if (e.tier != .yellow and e.tier != .shock) kick = @max(kick, 0.5);

                    switch (e.tier) {
                        .off => {},
                        .yellow => haptics.play(.nitro_yellow, 1),
                        .blue => haptics.play(.nitro_blue, 1),
                        .orange => haptics.play(.nitro_orange, 1),
                        .shock => haptics.play(.nitro_shock, 1),
                    }
                } else if (e.tier == .shock) {
                    const to = e.at.sub(g.vehicles[me].pos);
                    const near = 1 - to.flatLength() / 30;

                    if (near > 0) haptics.playFrom(.shockwave_near, near, haptics.bearing(to.x, to.z, g.yaw));
                }
            },
            .wreck => {
                audio.cue(.crash_metal, e.at, 1, 0.75);
                audio.cue(.crash, e.at, 0.8, 0.9);
            },
            .pickup => {
                if (mine) {
                    audio.cue(.pickup, null, 1, 1.35);
                    audio.cue(.charge, null, 0.4, 1.8);
                    nitroview.filled();
                    haptics.play(.pickup, 1);
                }
            },
            .near => if (mine) {
                audio.cue(.swing1, null, 0.5, 1.5);
                nitroview.callout(.near, 0);
                haptics.play(.near_miss, 1);
            },
            .launch => {
                audio.cue(.swing3, if (mine) null else e.at, 0.8, 0.7);
                if (mine) haptics.play(.launch, 1);
            },
            .land => {
                const force = if (e.from < g.vehicles.len) g.vehicles[e.from].rush.force else 0.7;

                audio.cue(.land, if (mine) null else e.at, 0.35 + 0.6 * force, 0.8);

                if (mine) haptics.play(.vehicle_land, 0.25 + 0.75 * force);
            },
            .spin => if (mine) {
                nitroview.callout(if (whipping(g.vehicles[me])) .whip else .spin, e.value);
                haptics.play(.spin, 1);
            },
            .drift => if (mine and e.value >= drift_called) {
                if (e.tier == .blue) {
                    audio.cue(.charge, null, 0.55, 1.6);
                    nitroview.callout(.perfect, e.value);
                    nitroview.filled();
                    haptics.play(.near_miss, 1);
                }
            },
            .stray => {},
            .knock => {
                audio.cue(.crash_metal, e.at, 0.8, 0.95);
                audio.cue(.boom2, e.at, 0.45, 1.3);

                const near = g.vehicles[me].pos.sub(e.at).flatLength();

                if (mine) {
                    nitroview.callout(.knockdown, 0);
                    slow_left = slow_time;
                    jolt = @max(jolt, 0.55);
                    haptics.play(.knockdown, 1);
                    audio.cue(.headshot, null, 0.8, 0.8);
                } else if (hit) {
                    nitroview.callout(.knocked, 0);
                    jolt = 0.8;
                    haptics.play(.wreck, 0.7);
                } else if (near < 30) {
                    const to = e.at.sub(g.vehicles[me].pos);

                    jolt = @max(jolt, 0.3 * (1 - near / 30));
                    haptics.blast(2.5, near, haptics.bearing(to.x, to.z, g.yaw));
                }
            },
        }
    }
}

pub fn wreckFeedback(g: *const Game, e: rush.Event) void {
    const me = race.player_slot;
    const to = e.at.sub(g.vehicles[me].pos);
    const near = to.flatLength();

    audio.cue(.boom2, e.at, 0.7, 1.15);
    if (e.from == me) {
        nitroview.callout(.knockdown, 0);
        slow_left = slow_time;
        jolt = @max(jolt, 0.55);
        haptics.play(.knockdown, 1);
        audio.cue(.headshot, null, 0.8, 0.8);
    } else if (e.to == me) {
        nitroview.callout(.wrecked, 0);
        slow_left = slow_time;
        jolt = 1;
        haptics.play(.wreck, 1);
    } else if (near < 30) {
        jolt = @max(jolt, 0.35 * (1 - near / 30));
        haptics.blast(3, near, haptics.bearing(to.x, to.z, g.yaw));
    }
}

var drift_run: f32 = 0;
var slip_run: f32 = 0;
var air_run: f32 = 0;

fn runs(v: vehicle.Vehicle, dt: f32) void {
    const s = v.rush;
    const step = @abs(v.speed) * dt;
    const out = s.wrecked();

    drift_run = if (v.drift_dir != 0 and !out) drift_run + step else 0;
    slip_run = if (s.draft_time > 0 and !out) slip_run + step else 0;
    air_run = if (s.air == .jump and !v.grounded and !out) air_run + dt else 0;

    if (air_run > 0.5) {
        nitroview.tallyUp(.air, air_run);
    } else if (drift_run > 0 and v.drift_time >= drift_called) {
        nitroview.tallyUp(.drift, drift_run);
    } else if (s.draft_time > 0.6) nitroview.tallyUp(.slip, slip_run);
}

pub fn update(g: *Game, dt: f32) void {
    const v = g.vehicles[race.player_slot];
    const s = v.rush;
    const tier: rush.Tier = if (s.wrecked()) .off else s.tier;

    punch_view = if (tier == .shock) punch(s.since + g.accumulator) else @max(0, punch_view - dt * 2);
    pinch_view = if (tier == .off or tier == .shock or !v.twoWheeled()) 0 else std.math.clamp(1 - (s.since + g.accumulator) / speedfx.pinch_time, 0, 1);

    const flying = s.air != .none and !v.grounded;
    const at = v.prev.lerp(v.pos, g.accumulator / shared.movement.dt);

    hop_view = if (s.hopping) @max(0, at.y - shared.terrain.height(at.x, at.z)) else 0;

    const height = v.pos.y - hop_view;

    if (!flying and air_view < 0.01) lag_y = height;

    height_view = height;

    lag_y += (height - lag_y) * ease(dt, if (flying) 2.4 else if (s.landed > 0) @as(f32, 3.5) else 7);
    air_view += ((if (flying) @as(f32, 1) else 0) - air_view) * ease(dt, if (flying) 7 else 3);

    const path = if (flying) std.math.atan2(v.vy, @max(v.speed, 8)) else 0;

    dive_view += (std.math.clamp(path * (if (path < 0) @as(f32, 0.3) else 0.15), -0.09, 0.06) - dive_view) * ease(dt, 8);

    if (s.turns > rolled and s.air == .barrel) nitroview.callout(if (v.twoWheeled()) .flip else .roll, @floatFromInt(s.turns));

    rolled = if (s.air == .barrel) s.turns else 0;
    rise_view += ((if (tier == .shock and !flying) @as(f32, 0.08) else 0) - rise_view) * ease(dt, if (tier == .shock) 12 else 4);
    sway_view += ((if (tier == .shock) @as(f32, 1) else 0) - sway_view) * ease(dt, if (tier == .shock) 5 else 1.25);
    sway_clock += dt;

    const lift: f32 = switch (tier) {
        .off => 0,
        .yellow => 0.1,
        .blue => 0.1,
        .orange => 0.1,
        .shock => 0,
    };

    lift_view += (lift - lift_view) * ease(dt, 6);
    kick = @max(0, kick - dt * 2.4);
    jolt = @max(0, jolt - dt * 2.2);

    runs(v, dt);

    nitroview.feed(tier, s.since + g.accumulator, v.nitro, @abs(v.speed) / v.topSpeed(), g.racing, dt);
    nitrofx.update(g, dt);
    nitroview.update(dt);
}

const edge_most: f32 = 0.7;

fn ease(dt: f32, rate: f32) f32 {
    return 1 - @exp(-dt * rate);
}

pub fn fov() f32 {
    const widen: f32 = if (driving.camera == .chase) 24 else 6;
    return punch_view * widen + pinch_view * speedfx.punch_fov;
}

pub fn snapping() bool {
    return punch_view > 0.01 or pinch_view > 0.01;
}

pub fn punch(since: f32) f32 {
    const rise = std.math.clamp(since / 0.29, 0, 1);
    const fall = std.math.clamp((since - 0.34) / 0.75, 0, 1);

    return rise * rise * (3 - 2 * rise) * (1 - fall * fall * (3 - 2 * fall));
}

pub fn shockPulse() f32 {
    return punch_view;
}

pub fn swayRoll() f32 {
    const k = sway_view * sway_view * (3 - 2 * sway_view);

    return k * (0.1 + 0.025 * @sin(sway_clock * 1.3)) + k * 0.004 * @sin(sway_clock * 23);
}

pub fn swayYaw() f32 {
    const k = sway_view * sway_view * (3 - 2 * sway_view);

    return k * (0.07 + 0.02 * @sin(sway_clock * 0.9 + 1));
}

pub fn raise() f32 {
    return rise_view;
}

pub fn airborne() f32 {
    return air_view;
}

pub fn dive() f32 {
    return dive_view;
}

pub fn drop() f32 {
    return std.math.clamp(height_view - lag_y, -0.5, 0.6) * 0.85 * air_view + lift_view * (1 - air_view) + hop_view;
}

pub fn shake(v: vehicle.Vehicle) f32 {
    const base: f32 = switch (v.rush.tier) {
        .off => 0,
        .yellow => 0.025,
        .blue => 0.045,
        .orange => 0.065,
        .shock => 0.07,
    };
    const fade = @exp(-v.rush.since * 10);

    const slam = kick * kick * 0.85;

    return @max(base * fade + slam, jolt * 0.75);
}

pub fn timeScale(dt: f32) f32 {
    if (slow_left <= 0) return 1;

    slow_left = @max(0, slow_left - dt);

    const k = slow_left / slow_time;

    return 1 - 0.78 * std.math.clamp(@sin(k * std.math.pi) * 1.6, 0, 1);
}

pub fn whipping(v: vehicle.Vehicle) bool {
    return v.twoWheeled() and (if (v.remote) v.rush.air != .none else v.rush.whirl_flying);
}

fn trickPose(v: vehicle.Vehicle, roll: f32, spin: f32, next: mesh.Basis) mesh.Basis {
    var b = next;

    if (roll != 0) b = vehicleart.rotateBasis(b, b.x, -roll);

    if (spin == 0) return b;

    const side: f32 = std.math.sign(spin);
    const swell = @sin(@abs(spin) * 0.5);

    if (whipping(v)) {
        const out = vehicle.rideOf(v.kind).whip * swell * swell;

        b = vehicleart.rotateBasis(b, .{ .y = 1 }, -side * out);

        return vehicleart.rotateBasis(b, b.z, side * out * 0.95);
    }

    b = vehicleart.rotateBasis(b, .{ .y = 1 }, -spin);

    return vehicleart.rotateBasis(b, b.z, side * 0.5 * swell);
}

pub fn spun(v: vehicle.Vehicle, alpha: f32) vehicle.Vehicle {
    var turned = v;

    turned.yaw -= v.rush.spin_prev + (v.rush.spin - v.rush.spin_prev) * alpha;

    return turned;
}

pub fn pose(v: vehicle.Vehicle, alpha: f32, pos: *Vec3, basis: *mesh.Basis) void {
    const s = v.rush;
    const squash = s.squash_prev + (s.squash - s.squash_prev) * alpha;

    if (@abs(squash) > 0.002) pos.* = pos.add(basis.y.scale(squash));

    if (s.roll == 0 and s.spin == 0 and s.roll_prev == 0 and s.spin_prev == 0) return;

    const roll = s.roll_prev + (s.roll - s.roll_prev) * alpha;
    const spin = s.spin_prev + (s.spin - s.spin_prev) * alpha;
    const two = v.twoWheeled();
    const pivot = v.prev.lerp(v.pos, alpha).add(basis.y.scale(if (two and spin != 0 and !whipping(v)) 0 else v.spec().height * 0.5));
    const off = pos.sub(pivot);
    const local = Vec3{ .x = off.dot(basis.x), .y = off.dot(basis.y), .z = off.dot(basis.z) };
    var next = basis.*;

    if (two) next = trickPose(v, roll, spin, next) else {
        if (roll != 0) next = vehicleart.rotateBasis(next, next.z, roll);
        if (spin != 0) next = vehicleart.rotateBasis(next, .{ .y = 1 }, -spin);
    }

    const lean = rush.leaning(v, spin);
    var heart = pivot;

    if (lean != 0) {
        next = vehicleart.rotateBasis(next, shared.math.flatDir(v.yaw - spin), lean);
        heart = pivot.add(.{ .y = v.spec().width * 0.42 * @sin(@abs(lean)) });
    } else if (!two and roll != 0) {
        const over = @abs(std.math.atan2(@sin(roll), @cos(roll)));
        const at = v.prev.lerp(v.pos, alpha);
        const need = if (over < edge_most) @sin(over) * v.spec().width * 0.42 else 0;

        heart = pivot.add(.{ .y = std.math.clamp(need - @max(0, at.y - shared.terrain.height(at.x, at.z)), 0, need) });
    }

    pos.* = heart.add(next.x.scale(local.x)).add(next.y.scale(local.y)).add(next.z.scale(local.z));
    basis.* = next;
}

pub fn release() void {
    nitrofx.release();
    @import("look.zig").dropRaceLut();
}

var record_frame: u32 = 0;

fn setting(name: [*:0]const u8, fallback: f32) f32 {
    const text = std.c.getenv(name) orelse return fallback;

    return std.fmt.parseFloat(f32, std.mem.sliceTo(text, 0)) catch fallback;
}

pub fn capture(g: *const Game) void {
    const dir = std.c.getenv("DF_NITRO_REC") orelse return;
    const t = g.race.clock;

    if (t < setting("DF_NITRO_FROM", 1)) return;

    if (t > setting("DF_NITRO_TO", 3)) std.c.exit(0);

    var buf: [300]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/f{d:0>4}.ppm", .{ std.mem.sliceTo(dir, 0), record_frame }, 0) catch return;

    record_frame += 1;
    rlgl.rlDrawRenderBatchActive();

    var image = rl.LoadImageFromScreen();
    defer rl.UnloadImage(image);

    rl.ImageFormat(&image, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8);

    const file = std.c.fopen(path.ptr, "wb") orelse return;
    defer _ = std.c.fclose(file);

    var head: [64]u8 = undefined;
    const text = std.fmt.bufPrint(&head, "P6\n{d} {d}\n255\n", .{ image.width, image.height }) catch return;

    _ = std.c.fwrite(text.ptr, 1, text.len, file);
    const pixels: [*]const u8 = @ptrCast(image.data.?);

    _ = std.c.fwrite(pixels, 1, @intCast(image.width * image.height * 3), file);

    const index = std.fmt.bufPrintSentinel(&buf, "{s}/frames.txt", .{std.mem.sliceTo(dir, 0)}, 0) catch return;
    const log = std.c.fopen(index.ptr, "a") orelse return;
    defer _ = std.c.fclose(log);

    const car = g.vehicles[race.player_slot];
    const me = car.rush;
    const at = car.prev.lerp(car.pos, g.accumulator / shared.movement.dt);
    const off = driving.last_eye.sub(at);
    const fwd = car.forward();
    const side = car.right();
    var line: [160]u8 = undefined;
    const row = std.fmt.bufPrint(&line, "{d} {d:.3} {s} {d:.3} {d:.4} {d:.4} {d:.4} {d:.3} {d:.3}\n", .{ record_frame - 1, t, @tagName(me.tier), me.since, -off.dot(fwd), off.dot(side), off.y, @import("render.zig").base_fov + driving.fov_extra, car.speed }) catch return;

    _ = std.c.fwrite(row.ptr, 1, row.len, log);
}

var script_spec: ?[]const u8 = null;
var script_lane: ?f32 = null;
var script_read = false;
var boomed: f32 = -1;

fn put(g: *Game, slot: usize, distance: f32, lateral: f32, speed: f32) void {
    const t = &shared.race.route.track;
    const car = &g.vehicles[slot];
    var pos = t.point(distance, lateral);

    pos.y = shared.terrain.height(pos.x, pos.z);
    car.pos = pos;
    car.yaw = t.yawAt(t.indexAt(distance));
    car.speed = speed;
    car.side = 0;
    car.yaw_rate = 0;
    car.steer = 0;
    vehicle.settle(car, shared.world.pieces);
    car.speed = speed;
    const racer = &g.race.racers[slot];

    racer.hint = @intCast(t.indexAt(distance));
    racer.route_distance = distance;
    racer.progress = @as(f32, @floatFromInt(racer.lap)) * t.length + distance;
    racer.reset_pos = car.pos;
    racer.reset_yaw = car.yaw;

    for (t.gates[0..t.gate_count], 0..) |gate, k| {
        if (gate.distance <= distance) continue;

        racer.next_gate = @intCast(k);

        break;
    }

    if (slot == race.player_slot) {
        g.yaw = car.yaw;
        g.pitch = -0.12;
        driving.recenterRace(car.*);
    }
}

fn script(g: *Game, input: *vehicle.Input) void {
    if (!script_read) {
        script_read = true;

        if (std.c.getenv("DF_NITRO")) |s| script_spec = std.mem.sliceTo(s, 0);
    }

    const spec = script_spec orelse return;
    const t = g.race.clock;
    var it = std.mem.splitScalar(u8, spec, ',');

    input.boost = false;
    input.trick = false;

    if (script_lane) |lane| {
        const racer = g.race.racers[race.player_slot];
        const car = g.vehicles[race.player_slot];
        const track = &shared.race.route.track;
        const off = car.yaw - track.yawAt(track.indexAt(racer.route_distance + car.speed * 0.5));

        input.steer = std.math.clamp(std.math.atan2(@sin(off), @cos(off)) * 2.2 + (lane - racer.lateral) * 0.12, -1, 1);
        input.throttle = 1;
    }

    while (it.next()) |part| {
        if (part.len < 2) continue;

        var fields = std.mem.splitScalar(u8, part[1..], '@');
        const at = std.fmt.parseFloat(f32, fields.first()) catch continue;

        switch (part[0]) {
            'b' => if (t >= at and t < at + 0.05) {
                input.boost = true;
            },
            'd' => if ((t >= at and t < at + 0.05) or (t >= at + 0.12 and t < at + 0.17)) {
                input.boost = true;
            },
            'x' => if (t >= at and t < at + 0.05) {
                input.trick = true;
            },
            'f' => if (t >= at and t < at + 0.05) {
                g.vehicles[race.player_slot].nitro = 1;
            },
            'h' => if (t >= at and t < at + 0.05) {
                g.vehicles[race.player_slot].nitro = 0.6;
            },
            'n' => if (t >= at and t < at + 0.05) {
                g.vehicles[race.player_slot].nitro = std.fmt.parseFloat(f32, fields.next() orelse "1") catch 1;
            },
            't' => {
                const length = std.fmt.parseFloat(f32, fields.next() orelse "1") catch 1;

                if (t >= at and t < at + length) input.throttle = std.fmt.parseFloat(f32, fields.next() orelse "-1") catch -1;
            },
            'k', 's' => {
                const length = std.fmt.parseFloat(f32, fields.next() orelse "1") catch 1;

                if (t >= at and t < at + length) {
                    input.steer = std.fmt.parseFloat(f32, fields.next() orelse "0") catch 0;
                    input.brake = part[0] == 'k';
                }
            },
            'e' => if (t >= at and t < at + 0.025 and boomed != at) {
                boomed = at;
                const distance = std.fmt.parseFloat(f32, fields.next() orelse "0") catch 0;
                const lateral = std.fmt.parseFloat(f32, fields.next() orelse "0") catch 0;
                var pos = shared.race.route.track.point(distance, lateral);

                pos.y = shared.terrain.height(pos.x, pos.z) + 0.8;
                nitrofx.wreckBlast(pos, .{});
            },
            'p', 'q', 'r' => if (t >= at and t < at + 0.025) {
                const distance = std.fmt.parseFloat(f32, fields.next() orelse "0") catch 0;
                const lateral = std.fmt.parseFloat(f32, fields.next() orelse "0") catch 0;
                const speed = std.fmt.parseFloat(f32, fields.next() orelse "30") catch 30;
                const slot: usize = switch (part[0]) {
                    'p' => race.player_slot,
                    'q' => 9,
                    else => 8,
                };

                if (slot == race.player_slot) script_lane = lateral;

                put(g, slot, distance, lateral, speed);
            },
            else => {},
        }
    }
}
