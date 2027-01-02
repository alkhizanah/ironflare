// Water contacts are visual events. They never feed back into movement,
// collision, network prediction or the gameplay random stream.
const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const Game = @import("game.zig").Game;
const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const clamp01 = shared.math.clamp01;
const air = @import("air.zig");
const samtruck = @import("samtruck.zig");
const driving = @import("driving.zig");
const sound = @import("audio.zig");
const vehicleart = @import("vehicleart.zig");
const pvs = @import("pvs.zig");
const fx = @import("fx.zig");
const carwake = @import("carwake.zig");
const reach = 44.0;

fn capacity(comptime name: []const u8) usize {
    return @typeInfo(@FieldType(@FieldType(Game, name), "items")).array.len;
}

const Wave = struct {
    at: Vec3 = .{},
    axis: Vec3 = .{},
    age: f32 = 0,
    life: f32 = 0,
    strength: f32 = 0,
    wake: bool = false,
    tall: f32 = 0,
};
const Walker = struct {
    previous: ?Vec3 = null,
    wet: bool = false,
    phase: f32 = 0,
    right: bool = false,
    fall: f32 = 0,
};
pub const Contact = struct { level: f32, initial_life: f32 };
const State = struct {
    waves: [16]Wave = @splat(.{}),
    next: usize = 0,
    player: Walker = .{},
    others: [capacity("bots")]Walker = @splat(.{}),
    wheels: [shared.vehicle.count]f32 = @splat(0),
    aircraft: [air.crafts.len]f32 = @splat(0),
    impacts: [capacity("impacts")]f32 = @splat(0),
    wet_hits: [capacity("impacts")]?Contact = @splat(null),
    blasts: [capacity("explosions")]f32 = @splat(0),
    tracers: [capacity("tracers")]f32 = @splat(0),
    sound_delay: f32 = 0,
};
var state: State = .{};
var atlas: ?rl.Texture2D = null;

fn ridge(v: f32) f32 {
    const k = clamp01(1 - v * v);
    return k * k;
}

fn crown(x: f32, y: f32) f32 {
    var a: f32 = 0.62 * terrain.smooth(1, 0.35, @sqrt(x * x * 3.4 + y * y * 26)) * (0.7 + 0.3 * @sin(19 * x + 7 * y) * @sin(23 * y - 5 * x));

    for (0..9) |i| {
        const f: f32 = @floatFromInt(i);
        const lean = (f - 4) * 0.155 + 0.05 * @sin(f * 5.1);
        const tip = (0.80 - 0.105 * @abs(f - 4)) * (0.80 + 0.20 * @sin(f * 7.7 + 1));
        const s = y / tip;
        const off = x - lean * y * (0.72 + 0.4 * y);
        const wide = 0.028 + 0.062 * (1 - clamp01(s));
        const broken = 0.62 + 0.38 * @sin(y * 31 + f * 2.7);

        if (s < 1.05) a = @max(a, ridge(off / wide) * terrain.smooth(1.05, 0.7, s) * broken);

        for ([_][3]f32{ .{ 1.08, 0.02, 0.034 }, .{ 1.22, -0.03, 0.025 } }) |bead| {
            const by = tip * bead[0];
            const bx = lean * by * (0.72 + 0.4 * by) + bead[1];
            const dx = (x - bx) / bead[2];
            const dy = (y - by) / (bead[2] * 0.8);

            a = @max(a, 0.9 * ridge(@min(1, @sqrt(dx * dx + dy * dy))));
        }
    }

    return a * terrain.smooth(1, 0.94, @max(@abs(x), y)) * terrain.smooth(0, 0.07, y);
}

// Bake broken wave crests, darker troughs and a narrow wake into one 48 KiB
// atlas. The same soft masks work with the default GLES alpha shader.
fn makeAtlas() rl.Texture2D {
    var pixels: [192 * 64]rl.Color = undefined;
    for (&pixels, 0..) |*pixel, i| {
        const wake = i % 192 >= 64;
        const x = (@as(f32, @floatFromInt(i % 64)) + 0.5) / 32 - 1;
        const y = (@as(f32, @floatFromInt(i / 192)) + 0.5) / 32 - 1;
        if (i % 192 >= 128) {
            const up = 0.5 - 0.5 * y;

            pixel.* = .{ .r = 214, .g = 232, .b = 237, .a = @intFromFloat(255 * clamp01(crown(x, up))) };

            continue;
        }

        const chop = @sin(11 * x + 4 * y) * @sin(13 * y - 7 * x);
        // A foot displaces water backwards and to either side. Offset
        // the inner wave so adjacent contacts never form a bullseye.
        const sway = 0.07 * @sin(8 * y + 2 * x);
        const radius = @sqrt((x + sway) * (x + sway) + y * y);
        const d = if (wake) x + 0.22 * y * y + 0.035 * chop else radius - 0.68 + 0.034 * chop + 0.025 * @sin(5 * x + y);
        const edge = if (wake) ridge(y * 1.05) else 1 - terrain.smooth(0.79, 0.96, radius);
        const broken = terrain.smooth(-0.30, 0.53, chop + 0.48 * @sin(7 * x - 4 * y));
        const shoulder = if (wake) @as(f32, 1) else 0.15 + 0.85 * terrain.smooth(0.08, 0.52, @abs(x) - y * 0.29);
        const crest = ridge(d * 15) * shoulder + 0.29 * ridge((d + 0.21 + 0.15 * y) * 12);
        const trough = 0.78 * ridge((d + 0.09) * 10) * shoulder;
        const spray = ridge(radius * 1.95) * clamp01(chop + 0.18);
        const opacity = (crest + trough + spray) * edge * (0.10 + 0.90 * broken);
        pixel.* = if (trough > crest + spray) .{ .r = 21, .g = 55, .b = 61, .a = 0 } else .{ .r = 176, .g = 211, .b = 218, .a = 0 };
        pixel.a = @intFromFloat(255 * clamp01(opacity));
    }
    const image: rl.Image = .{ .data = &pixels, .width = 192, .height = 64, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
    var texture = rl.LoadTextureFromImage(image);
    rl.GenTextureMipmaps(&texture);
    rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);
    return texture;
}

pub fn reset() void {
    carwake.reset();
    state = .{};
    if (terrain.sea() != null and atlas == null) atlas = makeAtlas();
}

pub fn deinit() void {
    carwake.reset();
    if (atlas) |t| rl.UnloadTexture(t);
    atlas = null;
    state = .{};
}

fn emit(at: Vec3, axis: Vec3, strength: f32, wake: bool, tall: f32) void {
    state.waves[state.next] = .{ .at = at, .axis = axis, .strength = strength, .life = 0.60 + 0.54 * strength, .wake = wake, .tall = tall };
    state.next = (state.next + 1) % state.waves.len;
    if (state.sound_delay <= 0) {
        sound.waterSplash(at, strength);
        state.sound_delay = if (wake) 0.23 else 0.08;
    }
}

fn nearby(eye: Vec3, at: Vec3) bool {
    const d = eye.sub(at);
    return d.dot(d) < reach * reach;
}

fn walk(w: *Walker, body: shared.movement.Player, yaw: f32, local: ?f32, level: f32) void {
    const pos = body.pos;
    const last = w.previous orelse pos;
    const delta = pos.sub(last);
    const travelled = delta.flatLength();
    const fresh = w.previous == null or travelled > 3 or @abs(delta.y) > 3;
    w.previous = pos;
    const fall = @max(w.fall, -body.vel.y);
    w.fall = @max(0, -body.vel.y);
    const was_wet = w.wet and !fresh;
    if (!fresh and travelled == 0 and delta.y == 0) return;
    w.wet = level - pos.y >= -0.035 and level - pos.y < shared.movement.height and terrain.waterSurface(pos.x, pos.z) != null;
    if (!w.wet) return;

    const speed = body.vel.flatLength();
    const forward = shared.math.flatDir(yaw);
    const right = forward.cross(shared.math.up);
    const before = w.right;
    if (local) |phase| {
        w.right = @mod(phase, std.math.tau) >= std.math.pi;
    } else if (travelled > 0 and !fresh) {
        const pace = @max(speed, 0.01);
        const lateral = clamp01(@abs(body.vel.dot(right)) / pace);
        const retreat = clamp01(-body.vel.dot(forward) / pace);
        const stride = @import("locomotion.zig").strideLength(speed, lateral, retreat, terrain.smooth(6, 7.8, pace));
        w.phase = @mod(w.phase + travelled / stride, 1);
        w.right = w.phase >= 0.5;
    }
    if (fresh) return;
    const entry = !was_wet;
    if (!entry and (!body.grounded or before == w.right)) return;
    const dir = if (travelled > 0.001) delta.mul(.{ .x = 1, .z = 1 }).scale(1 / travelled) else forward;
    var hit = pos.add(right.scale(if (w.right) 0.12 else -0.12)).add(dir.scale(0.12));
    if (terrain.waterSurface(hit.x, hit.z) == null) hit = pos;
    hit.y = level;
    const force = clamp01(0.26 + speed * 0.052 + fall * 0.065 + @max(0, level - pos.y) * 0.15);
    emit(hit, dir, force, false, 0.08 + 0.34 * force);
}

fn tracks(pos: Vec3, dir: Vec3, span: f32, offset: f32, force: f32) void {
    const axle = dir.scale(offset);
    for ([_]f32{ -1, 1 }) |sign| {
        const lateral = dir.cross(shared.math.up).scale(sign);
        const side = pos.add(lateral.scale(span));
        var point = side.add(axle);
        point.y = terrain.waterSurface(point.x, point.z) orelse rear: {
            // Keep a trailing wheel wake while climbing out of a shallow bank.
            point = side.sub(axle);
            break :rear terrain.waterSurface(point.x, point.z) orelse continue;
        };
        // The two diverging wakes drift away from the moving wheel tracks.
        const axis = dir.scale(0.92).sub(lateral.scale(0.39)).scale(sign);
        emit(point, axis, force, true, 0.10 + 0.62 * force);
    }
}

fn drive(delay: *f32, car: *const shared.vehicle.Vehicle, level: f32, dt: f32) void {
    delay.* -= dt;
    if (delay.* > 0 or !car.alive() or car.pos.y > level + 0.05 or car.pos.y < level - car.spec().height) return;
    const speed = @abs(car.speed) + @abs(car.side);
    if (speed < 0.55 and @abs(car.vy) < 1.5) return;
    const dir = car.forward().scale(if (car.speed < 0) -1 else 1);
    const force = clamp01(0.35 + speed * 0.03 + @abs(car.vy) * 0.05);
    delay.* = std.math.clamp(1.3 / @max(speed, 1), 0.11, 0.26);
    tracks(car.pos, dir, if (car.twoWheeled()) 0.04 else 0.39 * car.spec().width, car.spec().length * 0.31, force);
}

fn born(previous: *f32, active: bool, life: f32) bool {
    const new = active and life > previous.*;
    previous.* = if (active) life else 0;
    return new;
}

fn impact(pos: Vec3, strength: f32, eye: Vec3, tall: f32) void {
    if (!nearby(eye, pos)) return;
    const y = terrain.waterSurface(pos.x, pos.z) orelse return;
    if (pos.y > y + @max(0.12, tall * 0.45) or pos.y < y - 2.6) return;
    const at = Vec3{ .x = pos.x, .y = y, .z = pos.z };
    // Tracer and terrain impact often describe the same disturbance.
    for (state.waves) |wave| {
        if (wave.life == 0 or wave.age > 0.065) continue;
        const d = wave.at.sub(at);
        if (d.dot(d) < 0.36) return;
    }
    emit(at, shared.math.flatDir(pos.x + pos.z), strength, false, tall);
}

// The impact pool reuses slots. Keep the surface classification for
// the lifetime of each effect so neither pass draws dirt in the water.
pub fn wetHit(index: usize) ?Contact {
    return state.wet_hits[index];
}

pub fn update(g: *const Game, dt: f32) void {
    const sea = terrain.sea() orelse return;
    if (dt <= 0) return;
    state.sound_delay = @max(0, state.sound_delay - dt);
    for (&state.waves) |*wave| {
        if (wave.life == 0) continue;
        wave.age += dt;
        if (wave.age >= wave.life) wave.life = 0;
    }
    const eye = vehicleart.eye;
    if (g.dead <= 0 and !driving.driving() and !air.flying() and !@import("dronemode.zig").active) {
        walk(&state.player, g.player, g.yaw, g.bob, sea.level);
    } else state.player = .{};

    for (&g.bots.items, &state.others) |*bot, *w| {
        if (!bot.active or bot.dead >= 0 or bot.riding or !nearby(eye, bot.body.pos)) {
            w.* = .{};
            continue;
        }
        walk(w, bot.body, bot.yaw, null, sea.level);
    }
    const amphibious = @import("battle.zig").active();
    const alpha = clamp01(g.accumulator / shared.movement.dt);
    if (amphibious) {
        carwake.advance(dt);
        if (driving.seat) |i| {
            const car = &g.vehicles[i];
            carwake.drive(i, car, eye, alpha, dt);
        }

        for (&samtruck.trucks, 0..) |*t, n| carwake.haul(n, t, eye, alpha, dt);
    }
    for (&g.vehicles, &state.wheels, 0..) |*car, *delay, i| {
        if (amphibious) {
            if (driving.seat != i) carwake.drive(i, car, eye, alpha, dt);
        } else if (nearby(eye, car.pos)) drive(delay, car, sea.level, dt);
    }
    for (&air.crafts, &state.aircraft) |*craft, *delay| {
        if (!craft.active or craft.pos.y > sea.level or !nearby(eye, craft.pos)) continue;
        delay.* -= dt;
        if (delay.* > 0 or craft.pos.y < sea.level - craft.spec().height) continue;
        if (craft.speed < 0.55 and craft.vel.y > -1.5) continue;
        delay.* = 0.16;
        tracks(craft.pos, shared.math.flatDir(craft.yaw), 0.14 * craft.spec().radius, 0.9, clamp01(0.45 + craft.vel.length() * 0.04));
    }
    for (&g.explosions.items, &state.blasts) |*e, *last| {
        if (born(last, e.active, e.life) and e.radius > 0.5) impact(e.pos, clamp01(0.5 + e.radius * 0.13), eye, @min(1 + e.radius * 0.35, 2.6));
    }
    for (&g.tracers.items, &state.tracers) |*line, *last| {
        if (!born(last, line.active, line.life)) continue;
        if (line.from.y <= sea.level or line.to.y >= sea.level) continue;
        const k = (line.from.y - sea.level) / (line.from.y - line.to.y);
        impact(line.from.lerp(line.to, k), 0.44, eye, 0.85);
    }
    for (&g.impacts.items, &state.impacts, &state.wet_hits) |*hit, *last, *contact| {
        if (!born(last, hit.active, hit.life)) continue;
        contact.* = null;
        if (hit.pos.y > sea.level + 0.025 or terrain.waterSurface(hit.pos.x, hit.pos.z) == null) continue;
        contact.* = .{ .level = sea.level, .initial_life = hit.life };
        impact(hit.pos, 0.46, eye, 0.85);
    }
}

fn tinted(tone: [3]f32, alpha: f32) void {
    rlgl.rlColor4ub(@intFromFloat(@min(255, tone[0])), @intFromFloat(@min(255, tone[1])), @intFromFloat(@min(255, tone[2])), @intFromFloat(std.math.clamp(alpha, 0, 255)));
}

fn drawSurface(w: Wave, tone: [3]f32, alpha: f32) void {
    const t = w.age / w.life;
    const width = (0.15 + (1.25 - 0.39 * t) * t) * (0.44 + w.strength);
    const length = if (w.wake) 1.00 + 1.15 * w.strength else width * (1.0 + 0.2 * w.strength);
    const side = w.axis.cross(shared.math.up).scale(width);
    const axis = w.axis.scale(length);
    const at = w.at.add(.{ .y = 0.012 }).add(side.scale(if (w.wake) 0.45 else 0)).add(axis.scale(if (w.wake) 0 else -0.16));
    const start: f32 = if (w.wake) 1.0 / 3.0 else 0;
    tinted(tone, alpha * (1 - t) * (1 - t));
    for ([_][2]f32{ .{ -1, -1 }, .{ -1, 1 }, .{ 1, 1 }, .{ 1, -1 } }) |uv| {
        const p = at.add(side.scale(uv[0])).add(axis.scale(uv[1]));
        rlgl.rlTexCoord2f(start + (0.5 + uv[0] * 0.49) / 3, 0.5 + uv[1] * 0.49);
        rlgl.rlVertex3f(p.x, p.y, p.z);
    }
}

fn drawCrown(w: Wave, eye: Vec3, tone: [3]f32, alpha: f32) void {
    const q = w.age / @min(w.life, 0.28 + 0.38 * @sqrt(w.tall));

    if (q >= 1) return;

    const rise = (1 - (1 - q) * (1 - q)) * (1 - 0.55 * q * q);
    const height = w.tall * (0.25 + 0.95 * rise);
    const half = (0.10 + 0.30 * w.tall + 0.05 * w.tall * w.tall) * (0.55 + 0.6 * q);
    const flat = eye.sub(w.at).mul(.{ .x = 1, .z = 1 });
    const side = shared.math.up.cross(flat.normalize()).scale(half);
    const flip: f32 = if (@mod(w.at.x * 3.1 + w.at.z * 1.7, 2.0) < 1) -1 else 1;

    tinted(tone, alpha * terrain.smooth(0, 0.06, q) * (1 - q * q));

    for ([_][2]f32{ .{ -1, 0 }, .{ 1, 0 }, .{ 1, 1 }, .{ -1, 1 } }) |uv| {
        const p = w.at.add(side.scale(uv[0])).add(.{ .y = height * uv[1] - 0.05 * w.tall });

        rlgl.rlTexCoord2f((2.5 + uv[0] * flip * 0.49) / 3.0, 0.99 - 0.98 * uv[1]);
        rlgl.rlVertex3f(p.x, p.y, p.z);
    }
}

pub fn draw(r: *gfx.Renderer) void {
    const tex = atlas orelse return;
    if (r.phase != .main or r.skip or terrain.sea() == null) return;
    const eye = vehicleart.eye;
    var view: ?pvs.View = null;
    var strength: [state.waves.len]f32 = @splat(0);
    var visible: usize = 0;
    const light = 1 - r.environment.night * 0.25;
    fx.setAir(r.environment.id);
    const tone = fx.inAir(.{ 255, 255, 255 });
    for (state.waves, &strength) |w, *a| {
        if (w.life == 0 or eye.y < w.at.y) continue;
        const d = eye.sub(w.at);
        const d2 = d.dot(d);
        if (d2 > reach * reach or !gfx.sphereVisible(w.at, 2.5)) continue;
        if (view == null) view = pvs.fromEye(eye);
        if (!view.?.visible(w.at, 2.5)) continue;
        const fade = clamp01((reach * reach - d2) / (reach * reach * 0.5));
        a.* = (82 + 110 * w.strength) * fade * light;
        visible += 1;
    }
    if (visible == 0) return;

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rlgl.rlSetTexture(tex.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    for (state.waves, strength) |w, a| {
        if (a > 0) drawSurface(w, tone, a);
    }
    for (state.waves, strength) |w, a| {
        if (a > 0 and w.tall > 0) drawCrown(w, eye, tone, a * 1.35);
    }
    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    gfx.draw_calls += 1;
    gfx.draw_tris += visible * 4;
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
}
