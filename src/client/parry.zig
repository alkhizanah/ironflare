const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const feel = @import("feel.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const dronemode = @import("dronemode.zig");
const haptics = @import("haptics.zig");
const touch = @import("touch.zig");
const kit = @import("kit.zig");
const ui = @import("ui.zig");

const rules = shared.parry;
const math = shared.math;
const geom = shared.geom;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const Projectile = game_mod.Projectile;

pub const shipped = false;

const bot_slots = 16;
const lead_s: f32 = 0.12;
const wind_s: f32 = 0.07;
const body_r: f32 = 0.6;
const rally_shown_s: f32 = 1.8;
const contact_s: f32 = 0.085;
pub const spark_s: f32 = 0.16;

pub const Note = struct {
    kind: enum { swing, bullet, grenade, rocket } = .swing,
    at: Vec3 = .{},
    own: bool = false,
    pitch: f32 = 1,
};

pub const Spark = struct {
    active: bool = false,
    pos: Vec3 = .{},
    life: f32 = 0,
    seed: f32 = 0,
    size: f32 = 1,
};

pub const State = struct {
    sparks: game_mod.Pool(Spark, 6) = .{},
    swat: rules.Swat = .{},
    bots: [bot_slots]rules.Swat = @splat(.{}),
    shots: u64 = 0,
    hold: f32 = 0,
    rally: u8 = 0,
    rally_t: f32 = 0,
    notes: [8]Note = @splat(.{}),
    noted: u32 = 0,

    fn note(s: *State, n: Note) void {
        s.notes[s.noted % s.notes.len] = n;
        s.noted +%= 1;
    }
};

pub fn listed() bool {
    return shipped and !game_mod.online;
}

pub fn allowed(g: *const Game) bool {
    return listed() and !g.racing and g.dead <= 0 and g.match_phase != .results and !driving.driving() and !air.flying() and !dronemode.active;
}

fn free(g: *const Game) bool {
    return allowed(g) and g.arsenal.switching <= 0 and g.melee_state.kind == .none and g.melee_state.stagger <= 0;
}

pub fn swinging(g: *const Game) bool {
    return g.parry.swat.swinging();
}

pub fn update(g: *Game, dt: f32, pressed: bool) void {
    const s = &g.parry;

    s.swat.step(dt);
    s.rally_t = @max(0, s.rally_t - dt);

    s.sparks.age(dt);

    for (&s.bots) |*b| b.step(dt);

    if (g.dead > 0) s.swat = .{};

    if (!pressed or !free(g) or !s.swat.press(touch.shown)) return;

    const m = &g.melee_state;

    m.holding = false;
    m.hold = 0;
    m.block = -1;
    g.arsenal.burst_left = 0;
    s.note(.{ .kind = .swing, .own = true });
    haptics.play(.swing, 0.6);
}

pub fn slowed(g: *Game, dt: f32) f32 {
    if (game_mod.online or g.parry.hold <= 0) return dt;

    g.parry.hold -= dt;

    return dt * 0.05;
}

fn look(g: *const Game) Vec3 {
    return math.lookDir(g.yaw, g.pitch);
}

fn clear(from: Vec3, to: Vec3) bool {
    const way = to.sub(from);
    const len = way.length();

    if (len < 0.3) return true;

    return movement.raycast(shared.world.pieces, from, way.scale(1 / len), len - 0.25) == null;
}

fn kindOf(kind: game_mod.ProjectileKind) ?rules.Kind {
    return switch (kind) {
        .grenade => .grenade,
        .rocket => .rocket,
        else => null,
    };
}

fn slotOf(owner: u8) u8 {
    return if (owner == game_mod.local_owner) game_mod.you else owner;
}

fn skill() rules.Skill {
    return switch (game_mod.difficulty) {
        .easy => .easy,
        .normal => .normal,
        .hard => .hard,
    };
}

pub fn meet(g: *Game, p: *Projectile, dt: f32) void {
    if (!listed()) return;

    const kind = kindOf(p.kind) orelse return;

    p.lived += dt;
    p.leg += dt;

    if (!rules.returnable(kind, p.lived)) return;

    const travel = p.vel.scale(dt);

    if (!byPlayer(g, p, kind, travel)) byBot(g, p, kind, travel);
}

fn handOver(p: *Projectile, kind: rules.Kind, to: u8, way: Vec3) void {
    const back = rules.back(kind, p.life, p.lived, p.rally);

    p.rally = back.rally;
    p.life = back.life;
    p.owner = to;
    p.live = true;
    p.leg = 0;
    p.asked = 0;
    p.boom = null;
    p.lag = .{};
    p.vel = way;

    if (kind == .rocket) p.heading = way.normalize();
}

fn rallied(g: *Game, p: Projectile) void {
    g.parry.rally = p.rally;
    g.parry.rally_t = rally_shown_s;
}

fn flash(g: *Game, at: Vec3, size: f32) void {
    g.parry.sparks.spawn(.{ .pos = at, .life = spark_s, .seed = g.rand(), .size = size });
}

fn felt(g: *Game, kind: rules.Kind) void {
    g.parry.hold = rules.hold_s;
    g.melee_state.shake = @max(g.melee_state.shake, @as(f32, if (kind == .rocket) 0.2 else 0.1));
    haptics.play(.parry, if (kind == .bullet) 0.6 else 1);
}

fn byPlayer(g: *Game, p: *Projectile, kind: rules.Kind, travel: Vec3) bool {
    const s = &g.parry;

    if (!s.swat.openFor(kind) or !allowed(g)) return false;
    if (!rules.free(slotOf(p.owner) == game_mod.you, p.leg)) return false;

    const ahead = look(g);
    const eye = g.player.eye();

    if (!rules.reachable(kind, g.player.center(), ahead, p.pos, travel) or !clear(eye, p.pos)) return false;

    _ = s.swat.take(kind);

    const sight = movement.raycast(shared.world.pieces, eye, ahead, 60);
    const spot = eye.add(ahead.scale(if (sight) |h| @max(4, h.t) else 60));
    const way = spot.sub(p.pos).normalize();
    const pace = rules.speed(kind, p.rally +| 1);
    const lift: Vec3 = .{ .y = if (kind == .grenade) rules.grenade_lift else 0 };

    handOver(p, kind, game_mod.local_owner, way.scale(pace).add(lift));
    rallied(g, p.*);
    flash(g, contact(g), 0.75 * nearness(g));
    felt(g, kind);
    s.note(.{ .kind = if (kind == .rocket) .rocket else .grenade, .own = true, .pitch = rules.ringPitch(p.rally) });

    return true;
}

fn contact(g: *const Game) Vec3 {
    const ahead = look(g);
    const right = ahead.cross(math.up).normalize();
    const above = right.cross(ahead);
    const spot: [2]f32 = switch (g.arsenal.current().weapon) {
        comptime weapons.indexOf("Edge") => .{ -0.01, -0.28 },
        comptime weapons.indexOf("Machete") => .{ 0.05, -0.17 },
        comptime weapons.indexOf("Scimitar") => .{ 0.085, -0.02 },
        else => .{ -0.54, -0.22 },
    };

    return g.player.eye().add(ahead.scale(0.8).add(right.scale(spot[0])).add(above.scale(spot[1])).scale(nearness(g)));
}

fn nearness(g: *const Game) f32 {
    return if (g.tps > 0.1) 1 else 0.6;
}

fn byBot(g: *Game, p: *Projectile, kind: rules.Kind, travel: Vec3) void {
    const owner = slotOf(p.owner);

    for (&g.bots.items, 0..) |*b, i| {
        if (!b.alive() or b.remote or b.riding or b.stagger > 0 or i >= bot_slots) continue;
        if (!game_mod.hostileSlot(i, owner)) continue;

        const s = &g.parry.bots[i];
        const facing = math.flatDir(b.yaw);
        const body = b.body.center();

        if (s.openFor(kind) and s.age >= wind_s and rules.reachable(kind, body, facing, p.pos, travel)) {
            _ = s.take(kind);
            botReturn(g, p, kind, @intCast(i), owner);

            return;
        }

        const bit = @as(u16, 1) << @intCast(i);

        if (p.asked & bit != 0 or !rules.reachable(kind, body, facing, p.pos, p.vel.scale(lead_s))) continue;

        p.asked |= bit;

        const chance = if (stage.active) 1 else rules.botChance(kind, skill(), p.rally);

        if (g.rand() >= chance or !clear(b.body.eye(), p.pos) or !s.press(false)) continue;

        b.fire_cd = @max(b.fire_cd, rules.swing_s);
        g.parry.note(.{ .kind = .swing, .at = b.chest() });
    }
}

fn botReturn(g: *Game, p: *Projectile, kind: rules.Kind, bot: u8, owner: u8) void {
    const b = &g.bots.items[bot];
    const foe = g.foeAt(owner) orelse g.foeAt(b.foe) orelse b.body.center().add(math.flatDir(b.yaw).scale(12));
    const off = if (stage.active) 0 else rules.botMiss(skill());
    const spot = foe.add(.{ .x = (g.rand() - 0.5) * 2 * off, .y = 0, .z = (g.rand() - 0.5) * 2 * off });
    const pace = rules.speed(kind, p.rally +| 1);
    const way = if (kind == .grenade) rules.lob(p.pos, spot, pace, p.gravity) else spot.sub(p.pos).normalize().scale(pace);
    const at = p.pos;

    handOver(p, kind, bot, way);

    if (owner == game_mod.you) rallied(g, p.*);

    flash(g, at, 2.6);
    g.parry.note(.{ .kind = if (kind == .rocket) .rocket else .grenade, .at = at, .pitch = rules.ringPitch(p.rally) });
}

pub fn touched(g: *const Game, p: Projectile, dir: Vec3, limit: f32) ?game_mod.BotHit {
    var best: ?game_mod.BotHit = null;
    var reach = limit;

    for (g.bots.items, 0..) |b, i| {
        if (!b.alive() or b.riding or !game_mod.hostileSlot(p.owner, i)) continue;

        const t = geom.raySphere(p.pos, dir, reach, b.chest(), body_r) orelse continue;

        reach = t;
        best = .{ .index = i, .t = t, .head = false };
    }

    if (g.dead > 0 or !game_mod.hostileSlot(p.owner, game_mod.you)) return best;

    const t = geom.raySphere(p.pos, dir, reach, g.player.center(), body_r) orelse return best;

    return .{ .index = game_mod.you, .t = t, .head = false };
}

pub fn shot(g: *Game) u64 {
    g.parry.shots += 1;

    return g.parry.shots;
}

pub fn stops(g: *const Game, dir: Vec3) bool {
    const s = g.parry.swat;

    return allowed(g) and rules.faces(look(g), dir) and (s.openFor(.bullet) or (s.caught == .bullet and s.since <= 0));
}

pub fn bullet(g: *Game, bot: usize, id: u64, muzzle: Vec3, dir: Vec3, amount: f32) bool {
    const s = &g.parry;
    const ahead = look(g);

    if (!allowed(g) or !rules.faces(ahead, dir)) return false;

    const fresh = s.swat.caught != .bullet;

    if (!s.swat.takeShot(id)) return false;
    if (!fresh) return true;

    const at = contact(g);
    const eye = g.player.eye();

    flash(g, at, 0.55 * nearness(g));
    felt(g, .bullet);
    s.note(.{ .kind = .bullet, .own = true, .pitch = 0.94 + g.rand() * 0.12 });

    if (rules.ricochets(ahead, eye, g.bots.items[bot].chest())) {
        g.tracers.spawn(.{ .from = at, .to = muzzle, .life = 0.07 });
        g.damageBot(bot, rules.ricochetDamage(amount), g.bots.items[bot].chest(), false);

        return true;
    }

    const wall = movement.raycast(shared.world.pieces, eye, ahead, 80);
    const end = eye.add(ahead.scale(if (wall) |h| h.t else 80));

    g.tracers.spawn(.{ .from = at, .to = end, .life = 0.07 });

    if (wall != null) g.impacts.spawn(.{ .pos = end, .life = 1.2, .seed = g.rand() });

    return true;
}

pub fn melee(g: *Game, toward: Vec3) bool {
    if (!allowed(g) or !rules.faces(look(g), toward.neg()) or !g.parry.swat.take(.melee)) return false;

    flash(g, contact(g), 0.75 * nearness(g));

    return true;
}

fn bump(x: f32, from: f32, top: f32, to: f32) f32 {
    if (x <= from or x >= to) return 0;

    const k = if (x < top) (x - from) / (top - from) else (to - x) / (to - top);

    return k * k * (3 - 2 * k);
}

fn arc(age: f32) [2]f32 {
    return .{ bump(age, -0.03, 0.025, contact_s), bump(age, 0.02, contact_s, rules.swing_s) };
}

fn shown(s: rules.Swat) f32 {
    return if (s.caught != null) @max(s.age, contact_s) else s.age;
}

pub fn swat(g: *const Game) feel.Offset {
    const s = g.parry.swat;

    if (!s.swinging()) return .{};

    const move = arc(shown(s));
    const knock: f32 = if (s.caught != null) @max(0, 1 - s.since / 0.12) else 0;
    const wind = move[0];
    const hit = move[1];

    if (g.arsenal.current().weapon == comptime weapons.indexOf("Edge")) return .{
        .x = wind * 0.04 - hit * 0.15,
        .y = hit * 0.02,
        .z = hit * 0.03 - knock * 0.03,
        .cant = -wind * 0.1 + hit * 0.45,
        .tip = -wind * 0.18 + hit * 0.4,
        .rise = hit * 0.55,
    };

    if (weapons.isMelee(g.arsenal.spec())) return .{
        .x = wind * 0.04 - hit * 0.15,
        .y = hit * 0.02,
        .z = hit * 0.03 - knock * 0.03,
        .cant = hit * 0.12,
        .tip = -wind * 0.2 + hit * 0.62,
        .rise = hit * 0.35,
    };

    return .{
        .x = wind * 0.04 - hit * 0.08,
        .y = -wind * 0.01 + hit * 0.02,
        .z = -wind * 0.02 + hit * 0.02 - knock * 0.03,
        .cant = -wind * 0.15 + hit * 0.6,
        .tip = -wind * 0.2 + hit * 0.5,
        .rise = hit * 0.6,
    };
}

fn ageOf(g: *const Game, slot: usize) f32 {
    if (slot >= g.bots.items.len) return shown(g.parry.swat);
    if (slot >= bot_slots) return rules.swing_s;

    return shown(g.parry.bots[slot]);
}

fn spun(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn turned(b: Basis, axis: Vec3, angle: f32) Basis {
    return .{ .x = spun(b.x, axis, angle), .y = spun(b.y, axis, angle), .z = spun(b.z, axis, angle) };
}

pub fn carried(g: *const Game, slot: usize, basis: Basis) Basis {
    const age = ageOf(g, slot);

    if (age >= rules.swing_s) return basis;

    const move = arc(age);
    const swept = turned(basis, math.up, move[1] * 1.0 - move[0] * 0.45);

    return turned(swept, swept.z, move[1] * 0.8);
}

pub fn wielded(g: *const Game, slot: usize, basis: Basis) Basis {
    const age = ageOf(g, slot);

    if (age >= rules.swing_s) return basis;

    const blade = basis.z.neg();
    const along = math.clamp01((age - 0.02) / 0.09);
    const kept = math.clamp01(age / 0.05) * math.clamp01((rules.swing_s - age) / 0.14);
    const level = spun((Vec3{ .x = blade.x, .z = blade.z }).normalize(), math.up, -0.9 + 2.2 * along);

    return Basis.facing(blade.lerp(level.add(.{ .y = 0.22 }), kept));
}

pub fn carriedShift(g: *const Game, slot: usize) Vec3 {
    const age = ageOf(g, slot);

    if (age >= rules.swing_s) return .{};

    const move = arc(age);

    return .{ .x = move[1] * 0.10 - move[0] * 0.06, .y = move[1] * 0.10, .z = move[1] * 0.12 - move[0] * 0.05 };
}

pub fn draw(g: *const Game, font: rl.Font, cx: f32, cy: f32, u: f32) void {
    const s = g.parry;

    if (s.rally < 2 or s.rally_t <= 0) return;

    var buf: [24]u8 = undefined;
    const text = std.fmt.bufPrintSentinel(&buf, "Rally {d}", .{s.rally}, 0) catch return;
    const size = 24 * u * (1 + @max(0, s.rally_t - rally_shown_s + 0.12) * 1.4);

    ui.outlined(font, text, cx - ui.width(font, text, size) / 2, cy * 0.46, size, ui.fade(kit.cream, math.clamp01(s.rally_t / 0.35)));
}

const Partial = struct { hz: f32, gain: f32, decay: f32 };

fn noise(seed: *u32) f32 {
    seed.* = seed.* *% 1664525 +% 1013904223;

    return @as(f32, @floatFromInt(seed.* >> 9)) / 4194304.0 - 1;
}

fn struck(out: []f32, rate: f32, partials: []const Partial, click: f32, thud_hz: f32, thud: f32) void {
    var seed: u32 = 0x51f15e;
    var last: f32 = 0;
    var peak: f32 = 1e-6;
    const n: f32 = @floatFromInt(out.len);

    for (out, 0..) |*o, i| {
        const t = @as(f32, @floatFromInt(i)) / rate;
        const raw = noise(&seed);
        const hiss = raw - last;
        var v = hiss * click * @exp(-t * 240);

        last = raw;

        for (partials, 0..) |p, k| {
            const beat = 1 + 0.0021 * @as(f32, @floatFromInt(k % 3));

            v += p.gain * @exp(-t * p.decay) * (@sin(std.math.tau * p.hz * t) + 0.55 * @sin(std.math.tau * p.hz * beat * t + 0.7));
        }

        v += thud * @exp(-t * 26) * @sin(std.math.tau * thud_hz * t * (1 - 0.6 * @min(t, 0.2)));
        o.* = std.math.tanh(v * 0.9) * @min(1, t * 2500) * @min(1, (1 - @as(f32, @floatFromInt(i)) / n) * 8);
        peak = @max(peak, @abs(o.*));
    }

    for (out) |*o| o.* /= peak;
}

pub fn fillBullet(out: []f32, rate: f32) void {
    struck(out, rate, &.{
        .{ .hz = 2730, .gain = 0.55, .decay = 13 },
        .{ .hz = 4180, .gain = 0.42, .decay = 17 },
        .{ .hz = 5910, .gain = 0.26, .decay = 24 },
        .{ .hz = 8350, .gain = 0.14, .decay = 34 },
    }, 0.55, 420, 0.25);
}

pub fn fillGrenade(out: []f32, rate: f32) void {
    struck(out, rate, &.{
        .{ .hz = 742, .gain = 0.52, .decay = 9 },
        .{ .hz = 1187, .gain = 0.46, .decay = 8 },
        .{ .hz = 1934, .gain = 0.40, .decay = 10 },
        .{ .hz = 2871, .gain = 0.26, .decay = 13 },
        .{ .hz = 4390, .gain = 0.16, .decay = 19 },
    }, 0.5, 168, 0.75);
}

pub fn fillRocket(out: []f32, rate: f32) void {
    struck(out, rate, &.{
        .{ .hz = 296, .gain = 0.60, .decay = 6 },
        .{ .hz = 517, .gain = 0.52, .decay = 6.5 },
        .{ .hz = 823, .gain = 0.42, .decay = 7.5 },
        .{ .hz = 1376, .gain = 0.32, .decay = 9 },
        .{ .hz = 2240, .gain = 0.20, .decay = 12 },
        .{ .hz = 3610, .gain = 0.12, .decay = 18 },
    }, 0.65, 92, 1.1);
}

pub fn fillSwing(out: []f32, rate: f32) void {
    var seed: u32 = 0x7a3d11;
    var low: f32 = 0;
    var band: f32 = 0;
    var peak: f32 = 1e-6;
    const n: f32 = @floatFromInt(out.len);

    for (out, 0..) |*o, i| {
        const t = @as(f32, @floatFromInt(i)) / n;
        const hump = @sin(std.math.pi * std.math.pow(f32, t, 0.7));
        const hz = 300 + 850 * hump;
        const f = 2 * @sin(std.math.pi * hz / rate);
        const high = noise(&seed) - low - 0.75 * band;

        band += f * high;
        low += f * band;
        o.* = band * hump * hump;
        peak = @max(peak, @abs(o.*));
    }

    for (out) |*o| o.* /= peak;
}

pub const stage = struct {
    pub var active = false;
    var case: enum { grenade, rocket, bullet, burst, melee, miss, rally, guns } = .miss;
    var distance: f32 = 9;
    var done = false;
    var looked = false;

    pub fn init() void {
        const name = std.c.getenv("DF_PARRYCASE") orelse return;

        case = std.meta.stringToEnum(@TypeOf(case), std.mem.sliceTo(name, 0)) orelse return;
        active = true;

        if (std.c.getenv("DF_PARRYDIST")) |v| distance = std.fmt.parseFloat(f32, std.mem.sliceTo(v, 0)) catch distance;
    }

    fn foe(g: *Game) *game_mod.Bot {
        const b = &g.bots.items[0];
        const at = g.player.pos.add(math.flatDir(g.yaw).scale(distance));
        const floor: Vec3 = .{ .x = at.x, .y = shared.terrain.height(at.x, at.z), .z = at.z };

        for (g.bots.items[1..]) |*o| o.active = false;

        if (!b.active) b.* = .{ .active = true, .body = movement.Player.spawn(floor), .prev = floor, .weapon = comptime weapons.indexOf("Liner"), .mag = 30 };

        b.body.pos = floor;
        b.body.vel = .{};
        b.prev = floor;
        b.yaw = g.yaw + std.math.pi;
        b.pitch = 0;
        b.frozen = true;
        b.hp = b.max_hp;

        return b;
    }

    fn incoming(g: *const Game) bool {
        for (g.projectiles.items) |p| {
            const kind = kindOf(p.kind) orelse continue;

            if (p.active and p.owner != game_mod.local_owner and rules.reachable(kind, g.player.center(), look(g), p.pos, p.vel.scale(0.034))) return true;
        }

        return false;
    }

    pub fn run(g: *Game, frame: u32, c: *game_mod.Controls) void {
        const b = foe(g);
        const chest = b.chest();
        const target = g.player.center();

        if (!looked) g.pitch = 0.03;

        looked = true;

        switch (case) {
            .miss => c.parry = frame == 6,
            .guns => {
                const at = frame / 12;

                if (at >= weapons.specs.len) return;

                if (frame % 12 == 0) {
                    g.arsenal.slots[0] = game_mod.Held.fresh(@intCast(at), .common);
                    g.arsenal.active = 0;
                }

                g.arsenal.switching = 0;
                g.arsenal.reloading = 0;
                g.parry.swat.rest = 0;
                c.parry = frame % 12 == 2;
            },
            .grenade, .rocket, .rally => {
                if (frame == 4 and !done) {
                    done = true;

                    const rocket = case == .rocket;
                    const spec = weapons.specs[comptime weapons.indexOf("Bazooka")];
                    const way = if (rocket) target.sub(chest).normalize().scale(spec.speed * 0.35) else rules.lob(chest, target, 16, weapons.grenade.gravity);

                    g.projectiles.spawn(.{ .kind = if (rocket) .rocket else .grenade, .pos = chest, .vel = way, .heading = way.normalize(), .life = if (rocket) game_mod.rocket_life else 2.1, .gravity = if (rocket) game_mod.rocket_drop else weapons.grenade.gravity, .damage = 110, .splash = 5, .knockback = 11, .owner = 0, .live = true, .asked = if (case == .rally) 0 else 1 });
                }

                c.parry = incoming(g);
            },
            .bullet, .burst => {
                c.parry = frame == 6;

                const fires = frame == 9 or (case == .burst and frame > 9 and frame < 24 and frame % 3 == 0);

                if (!fires) return;

                const muzzle = b.body.eye().add(math.flatDir(b.yaw).scale(0.6));
                const dir = target.sub(muzzle).normalize();
                const end = if (stops(g, dir)) target.sub(dir.scale(1.2)) else target;
                const blocked = bullet(g, 0, shot(g), muzzle, dir, 24);

                g.tracers.spawn(.{ .from = muzzle, .to = end, .life = 0.07 });
                b.shot = 0.12;

                if (!blocked) g.hurt(24, muzzle);
            },
            .melee => {
                b.weapon = comptime weapons.indexOf("Machete");
                b.frozen = false;
                b.foe = game_mod.you;
                b.seen = 2;
                c.parry = b.swing > 0.36 and b.swing < 0.45;
            },
        }
    }
};
