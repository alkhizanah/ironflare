const std = @import("std");
const shared = @import("shared");

const math = shared.math;
const geom = shared.geom;
const map = shared.map;
const movement = shared.movement;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Rarity = weapons.Rarity;
const world = shared.world;
const terrain = shared.terrain;
const vehicle = shared.vehicle;
const race_rules = shared.race;
const nitro = @import("nitro.zig");
const brawl = @import("brawl.zig");
const driving = @import("driving.zig");
const thirdcam = @import("thirdcam.zig");
const vehicleart = @import("vehicleart.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const dronemode = @import("dronemode.zig");
const jobs = @import("jobs.zig");
const feel = @import("feel.zig");
const settings = @import("settings.zig");
const haptics = @import("haptics.zig");
const parry = @import("parry.zig");
const survival = @import("survival.zig");
const robofx = @import("robofx.zig");
const robots = shared.robots;
const battle = @import("battle.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const points = @import("points.zig");
const sniper = @import("sniper.zig");
const energy = @import("energy.zig");
const surface = @import("surface.zig");
const aimhold = @import("aimhold.zig");
const mouselook = @import("mouselook.zig");
const aimdebug = @import("aimdebug.zig");

var pieces: []const map.Piece = &.{};
var bot_clear: [16]bool = @splat(false);
var chases: shared.nav.Pool(8) = .{ .per_field = 1000, .per_tick = 1200 };
var hub_fields: shared.nav.Pool(4) = .{ .per_field = 800, .per_tick = 800 };
var hubs: [4]Vec3 = undefined;
var hub_count: usize = 0;
var hub_key: usize = 0;
var nav_frame: u64 = 0;

fn refreshHubs() void {
    const key = @intFromPtr(world.weapon_spots.ptr) +% world.weapon_spots.len *% 31 +% @intFromPtr(world.spawns.ptr) +% world.spawns.len;

    if (key == hub_key) return;

    var spots: [64]Vec3 = undefined;
    var n: usize = 0;

    for (world.weapon_spots) |s| {
        if (n == spots.len) break;

        spots[n] = s;
        n += 1;
    }

    for (world.spawns) |s| {
        if (n == spots.len) break;

        spots[n] = s;
        n += 1;
    }

    hub_key = key;
    hub_count = shared.botmind.pickHubs(spots[0..n], &hubs);
}

fn hubField(hub: u8) ?*shared.nav.Field {
    if (hub >= hub_count) return null;

    return hub_fields.get(hub, shared.nav.goalFor(hubs[hub]), nav_frame);
}

fn homeField() ?*shared.nav.Field {
    refreshHubs();

    const f = hubField(0) orelse return null;

    if (!f.valid) f.update(shared.nav.goalFor(hubs[0]), std.math.maxInt(usize));

    return if (f.valid) f else null;
}

var unsettled: [shared.net.max_slots]bool = @splat(false);
var settled: u32 = 0;

pub const you: u8 = shared.net.max_slots - 1;
const nobody: u8 = shared.net.none;
const tau: f32 = std.math.pi * 2;

pub const max_hp: f32 = 100;

pub const fire_max: f32 = 3;
pub const fire_recharge: f32 = 2.4;
pub const fire_charge_time: f32 = 0.55;
const fire_speed: f32 = 36;
const fire_radius: f32 = 3.4;
const fire_push: f32 = 15.5;

pub var god_mode = false;
pub var bot_rockets = false;

pub var bots_passive = false;

pub const Difficulty = enum { easy, normal, hard };

pub var difficulty: Difficulty = .normal;
pub var team_mode: shared.team.Mode = .ffa;
pub var my_slot: u8 = you;
pub var online = false;
pub var on_kill: ?*const fn (killer: u8, victim: u8) void = null;
pub var on_match: ?*const fn (g: *const Game, fresh: bool) void = null;
pub var net_hit: ?*const fn (index: usize, amount: f32, at: Vec3, head: bool, splash: bool) void = null;
pub var net_fire: ?*const fn (p: Projectile) void = null;
pub var net_boom: ?*const fn (p: Projectile, at: Vec3) void = null;
pub const local_owner: u8 = 255;

var next_shot: u16 = 1;
pub var hit_shot: u16 = 0;
pub var hit_soft = false;
var blasted: [32]struct { owner: u8, id: u16 } = @splat(.{ .owner = local_owner, .id = 0 });
var blasted_at: usize = 0;

var splash_hit = false;

pub fn shotId() u16 {
    const id = next_shot;

    next_shot = if (id == std.math.maxInt(u16)) 1 else id + 1;

    return id;
}

fn botReaction() f32 {
    return reaction() * (if (survival.active()) survival.calm(survival.level()) else 1);
}

fn reaction() f32 {
    return switch (difficulty) {
        .easy => 0.8,
        .normal => bot_reaction,
        .hard => 0.25,
    };
}

fn botSpread() f32 {
    return switch (difficulty) {
        .easy => 1.5,
        .normal => 1,
        .hard => 0.72,
    };
}

const team = shared.team;
var side_map: ?terrain.Map = null;
var side_cache: team.Sides = .{};

fn sideLists() *const team.Sides {
    if (side_map == null or side_map.? != terrain.current) {
        side_cache = team.Sides.build(world.spawns);
        side_map = terrain.current;
    }

    return &side_cache;
}

pub fn friendly(slot: usize) bool {
    if (survival.coop()) return slot < shared.survival.crew_slots and slot != my_slot;
    if (battle.active()) return battle.mates(you, slot);

    return team_mode.active() and slot < shared.net.max_slots and team.allied(team_mode, my_slot, @intCast(slot));
}

pub fn hostileSlot(a: usize, b: usize) bool {
    if (battle.active()) return a != b and !battle.mates(a, b);

    if (survival.coop()) return (a < shared.survival.crew_slots) != (b < shared.survival.crew_slots);
    if (survival.active() and a != you and b != you) return false;

    return a < shared.net.max_slots and b < shared.net.max_slots and team.hostile(team_mode, @intCast(a), @intCast(b));
}

fn hostileToPlayer(shooter: usize) bool {
    // The offline player index can belong to an enemy in a full co-op room.
    return hostileSlot(shooter, if (survival.coop()) my_slot else you);
}

pub fn winScore() u16 {
    if (std.c.getenv("DF_TDMWIN")) |v| return std.fmt.parseInt(u16, std.mem.sliceTo(v, 0), 10) catch team_mode.winScore();

    if (battle.online()) return battle.goal();
    if (points.active()) return points.m.state.goal();

    return if (tennis.active()) tennis.goal else team_mode.winScore();
}

fn killed(killer: u8, victim: u8) void {
    if (on_kill) |f| f(killer, victim);
}

fn botEase() f32 {
    return switch (difficulty) {
        .easy => 1.5,
        .normal => 1,
        .hard => 0.4,
    };
}

fn botDamage() f32 {
    return switch (difficulty) {
        .easy => 0.75,
        .normal, .hard => 1,
    };
}

fn botToughness() f32 {
    return switch (difficulty) {
        .easy => 0.7,
        .normal => 1,
        .hard => 1.35,
    };
}

fn bot_index(g: *Game, b: *const Bot) usize {
    return (@intFromPtr(b) - @intFromPtr(&g.bots.items[0])) / @sizeOf(Bot);
}
const regen_delay: f32 = 5;
const regen_rate: f32 = 14;
const respawn_time: f32 = 3;
const switch_time: f32 = 0.32;
const bot_reaction: f32 = 0.45;
const bot_strike: f32 = 0.45;
const bot_swing: f32 = 0.85;
const melee_bot_share: f32 = 0.3;
const farsight_bot_share: f32 = 0.04;
const max_alive: usize = 6;
fn bounds() f32 {
    return terrain.play - 4;
}
const pickup_reach: f32 = 2.2;
const spot_respawn: f32 = 30;
const step_threshold: f32 = 0.1;
pub const gun_slots = shared.raceroom.Loadout.slot_count;
pub const knife_slot = gun_slots;

pub fn Pool(comptime T: type, comptime n: usize) type {
    return struct {
        items: [n]T = @splat(.{}),
        next: usize = 0,

        const Self = @This();

        pub fn spawn(self: *Self, item: T) void {
            for (&self.items) |*slot| {
                if (slot.active) continue;

                slot.* = item;
                slot.active = true;

                return;
            }

            self.items[self.next] = item;
            self.items[self.next].active = true;
            self.next = (self.next + 1) % n;
        }

        pub fn age(self: *Self, dt: f32) void {
            for (&self.items) |*slot| {
                if (!slot.active) continue;

                slot.life -= dt;

                if (slot.life <= 0) slot.active = false;
            }
        }

        pub fn countActive(self: Self) usize {
            var total: usize = 0;

            for (self.items) |slot| {
                if (slot.active) total += 1;
            }

            return total;
        }
    };
}

pub const Tracer = struct {
    active: bool = false,
    from: Vec3 = .{},
    to: Vec3 = .{},
    life: f32 = 0,
    gun: u8 = energy.bullet,
    mine: bool = false,
};

pub const Mark = struct {
    active: bool = false,
    pos: Vec3 = .{},
    normal: Vec3 = .{},
    size: f32 = 0,
    life: f32 = 0,
    total: f32 = 0,
    seed: f32 = 0,
    gun: u8 = energy.bullet,
    big: bool = false,
    material: surface.Material = .concrete,
    spots: [fine * fine][3]f16 = @splat(@splat(0)),
    peel: u32 = 0,
    raw: bool = false,

    pub const fine = 6;
    pub const coarse = 3;

    pub fn across(m: Mark) usize {
        return if (m.big) fine else coarse;
    }

    pub fn reach(m: Mark) f32 {
        return if (m.big) @min(0.6, m.size * 0.16) else 0.05 + m.size * 0.2;
    }

    pub fn axes(m: Mark) [2]Vec3 {
        const lean: Vec3 = if (@abs(m.normal.y) > 0.9) .{ .x = 1 } else math.up;
        const flat = lean.cross(m.normal).normalize();
        const rise = m.normal.cross(flat);
        const turn = m.seed * std.math.tau;

        return .{ flat.scale(@cos(turn)).add(rise.scale(@sin(turn))), rise.scale(@cos(turn)).sub(flat.scale(@sin(turn))) };
    }

    fn settle(m: *Mark, on: *surface.Patch) void {
        const n = m.across();
        const side = m.axes();
        const depth = m.reach();

        on.gather(m.pos, side, m.normal, m.size * 0.5, depth);

        for (m.spots[0 .. n * n], 0..) |*spot, i| {
            const a = (@as(f32, @floatFromInt(i % n)) / @as(f32, @floatFromInt(n - 1)) - 0.5) * m.size;
            const b = (@as(f32, @floatFromInt(i / n)) / @as(f32, @floatFromInt(n - 1)) - 0.5) * m.size;
            var share: f32 = 1;
            var out = under(on, a, b, depth);

            if (out == null) {
                var step: f32 = 0.5;

                share = 0;

                for (0..5) |_| {
                    if (under(on, a * (share + step), b * (share + step), depth)) |rise| {
                        share += step;
                        out = rise;
                    }

                    step *= 0.5;
                }
            }

            spot.* = .{ @floatCast(a * share), @floatCast(b * share), @floatCast(out orelse 0) };
        }
    }

    fn char(m: *Mark) bool {
        if (cutting == null or cutting.? != m or m.pos.distance(cut_at) > 0.001 or m.size != cut_size) {
            m.settle(&cutter);
            cutter.begin(m.size * 0.5);
            cutting = m;
            cut_at = m.pos;
            cut_size = m.size;

            return false;
        }

        if (!cutter.split(4000)) return false;

        cutting = null;

        const slot = &peels[(peeled + 1) % peels.len];

        slot.stamp = 0;
        slot.count = cutter.finish(&slot.quads);

        if (slot.count == 0) return true;

        peeled += 1;
        slot.stamp = peeled;
        m.peel = peeled;

        return true;
    }

    fn under(on: *const surface.Patch, a: f32, b: f32, depth: f32) ?f32 {
        return on.rise(a, b, depth) orelse if (surface.ready() or on.count > 0) null else 0;
    }

    pub fn skin(m: *const Mark) ?[]const [4][3]f16 {
        const slot = &peels[m.peel % peels.len];

        return if (m.peel > 0 and slot.stamp == m.peel) slot.quads[0..slot.count] else null;
    }
};

const Peel = struct { stamp: u32 = 0, count: usize = 0, quads: [288][4][3]f16 = undefined };

var patch: surface.Patch = .{};
var cutter: surface.Patch = .{};
var cutting: ?*Mark = null;
var cut_at: Vec3 = .{};
var cut_size: f32 = 0;
var peels: [16]Peel = @splat(.{});
var peeled: u32 = 0;

const Struck = struct { slot: ?u8 = null, jet: bool = false, beam: bool = false };

const mark_stay: f32 = 15;

fn markSize(gun: u8) f32 {
    if (energy.of(gun)) |style| return 0.3 * style.mark;

    if (gun >= weapons.specs.len) return 0.08;

    return switch (weapons.specs[gun].class) {
        .shotgun => 0.056,
        .pistol, .smg => 0.066,
        .sniper => 0.112,
        else => 0.08,
    };
}

pub const turn_rate: f32 = 26;

pub const Impact = struct {
    material: surface.Material = .concrete,
    initial_life: f32 = 1.6,
    active: bool = false,
    pos: Vec3 = .{},
    life: f32 = 0,
    seed: f32 = 0,
    gun: u8 = energy.bullet,
    normal: Vec3 = .{},
};

pub const Burn = struct {
    index: u8 = 0,
    left: f32 = 0,
    rate: f32 = 0,
    step: f32 = 0,
};

pub const Explosion = struct {
    active: bool = false,
    pos: Vec3 = .{},
    radius: f32 = 0,
    life: f32 = 0,
    total: f32 = 0,
    fire: bool = false,
    fuel: bool = false,
    frag: bool = false,
    own: bool = false,
    loud: f32 = 0,
    gun: u8 = energy.bullet,

    pub fn waiting(e: Explosion) bool {
        return e.life > e.total;
    }
};

pub const Popup = struct {
    active: bool = false,
    pos: Vec3 = .{},
    value: u32 = 0,
    life: f32 = 0,
};

pub const ProjectileKind = enum { rocket, grenade, orb, gun, fireball };

pub const Projectile = struct {
    active: bool = false,
    kind: ProjectileKind = .orb,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    damage: f32 = 0,
    splash: f32 = 0,
    knockback: f32 = 0,
    gravity: f32 = 0,
    spin: f32 = 0,
    heading: Vec3 = .{ .z = -1 },
    item: ?Held = null,
    owner: u8 = local_owner,
    net_id: u16 = 0,
    boom: ?Vec3 = null,
    lag: Vec3 = .{},
    trail: ?Vec3 = null,
    trail_t: f32 = 0,
    live: bool = false,
    rally: u8 = 0,
    lived: f32 = 0,
    leg: f32 = 0,
    asked: u16 = 0,
    ball: bool = false,

    pub fn remote(p: Projectile) bool {
        return p.owner != local_owner;
    }

    pub fn synced(kind: ProjectileKind) bool {
        return kind == .rocket or kind == .grenade or kind == .fireball;
    }

    pub fn age(p: Projectile) f32 {
        return rocket_life - p.life;
    }

    pub fn shown(p: Projectile) Vec3 {
        const k = math.clamp01(1 - p.age() / rocket_settle);

        return p.pos.add(p.lag.scale(k * k));
    }

    pub fn burning(p: Projectile) bool {
        return p.kind == .rocket and p.age() >= rocket_ignite;
    }
};

pub const rocket_life: f32 = 6;
pub const rocket_ignite: f32 = 0.06;
pub const rocket_settle: f32 = 0.14;
pub const rocket_exit: f32 = 0.35;
pub const rocket_thrust: f32 = 520;
pub const rocket_drop: f32 = 1.6;
const rocket_top = weapons.specs[weapons.indexOf("Bazooka")].speed;
const trail_life: f32 = 1.6;
const trail_gap: f32 = 1.0 / 40.0;

pub const Puff = struct {
    active: bool = false,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    total: f32 = 1,
    size: f32 = 0.3,
    grow: f32 = 1,
    shade: f32 = 180,
    drag: f32 = 2,
    rise: f32 = 0.3,
    hot: bool = false,
    tint: [3]f32 = .{ 1, 0.97, 0.92 },
    alpha: f32 = 1,
};

pub const Trail = struct {
    active: bool = false,
    a: Vec3 = .{},
    b: Vec3 = .{},
    life: f32 = 0,
    total: f32 = 1,
    gap: f32 = 0,
    seed: f32 = 0,
};

pub const Swing = enum { none, light, heavy };

pub const Cue = enum { none, parry, blocked, clash, counter, staggered };

pub const Melee = struct {
    weapon: u8 = 255,
    kind: Swing = .none,
    arc: u8 = 0,
    t: f32 = 0,
    length: f32 = 0,
    struck: bool = false,
    queued: bool = false,
    chain: f32 = 0,
    hold: f32 = 0,
    holding: bool = false,
    power: f32 = 0,
    block: f32 = -1,
    stagger: f32 = 0,
    counter: f32 = 0,
    lunge: f32 = 0,
    lunge_vel: Vec3 = .{},
    hitstop: f32 = 0,
    shake: f32 = 0,
    cue: Cue = .none,
    cue_t: f32 = 0,

    pub const strike_at: f32 = 0.38;
    pub const heavy_after: f32 = 0.2;
    pub const heavy_full: f32 = 0.75;
    pub const parry_window: f32 = 0.2;

    pub fn progress(m: Melee) f32 {
        if (m.kind == .none or m.length <= 0) return 0;

        return math.clamp01(m.t / m.length);
    }

    pub fn striking(m: Melee) bool {
        const p = m.progress();

        return m.kind != .none and p > strike_at - 0.14 and p < strike_at + 0.08;
    }

    pub fn charging(m: Melee) f32 {
        if (!m.holding or m.hold < heavy_after) return 0;

        return math.clamp01((m.hold - heavy_after) / (heavy_full - heavy_after));
    }
};

pub const Bot = struct {
    active: bool = false,
    body: movement.Player = .{ .pos = .{} },
    prev: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    hp: f32 = 100,
    max_hp: f32 = 100,
    weapon: u8 = 0,
    mag: u16 = 0,
    reload: f32 = 0,
    fire_cd: f32 = 0,
    seen: f32 = 0,
    stuck: f32 = 0,
    foe: u8 = nobody,
    attacker: u8 = nobody,
    hurt_t: f32 = 10,
    kills: u8 = 0,
    deaths: u8 = 0,
    mark: Vec3 = .{},
    mark_t: f32 = 0,
    detour_t: f32 = 0,
    detour_dir: Vec3 = .{},
    replanned: bool = false,
    input: movement.Input = .{},
    dead: f32 = -1,
    flash: f32 = 0,
    turn: f32 = 0,
    pace: f32 = 0,
    anim: f32 = 0,
    shot: f32 = 0,
    life: f32 = 1,
    frozen: bool = false,
    swing: f32 = -1,
    struck: bool = false,
    guard: f32 = -1,
    parry: bool = false,
    stagger: f32 = 0,
    melee_cd: f32 = 0,
    remote: bool = false,
    human: bool = false,
    riding: bool = false,
    seat: ?u8 = null,
    place: u8 = 0,
    look: u8 = 255,
    colors: u16 = 0,
    mind: shared.botmind.Mind = .{},
    minded: bool = false,
    charging: bool = false,
    way: ?Vec3 = null,
    way_key: usize = 0,
    way_at: u64 = 0,

    pub fn wind(b: *Bot, dt: f32) void {
        if (weapons.specs[b.weapon].spinup <= 0) return;

        b.pace = if (b.shot > 0) @min(turn_rate, b.pace + turn_rate * 3 * dt) else @max(0, b.pace - turn_rate * dt);
        b.turn = @mod(b.turn + b.pace * dt, std.math.tau);
    }

    pub fn alive(b: Bot) bool {
        return b.active and b.dead < 0;
    }

    pub fn chest(b: Bot) Vec3 {
        return b.body.pos.add(.{ .y = if (b.body.low) 0.75 else 1.2 });
    }
};

pub const BotHit = struct {
    index: usize,
    t: f32,
    head: bool,
    zone: weapons.Zone = .torso,
};

pub const Held = struct {
    weapon: u8,
    rarity: Rarity = .common,
    mag: u16,
    reserve: u16,

    pub fn fresh(weapon: u8, rarity: Rarity) Held {
        const s = weapons.specs[weapon];

        return .{ .weapon = weapon, .rarity = rarity, .mag = s.mag, .reserve = s.reserve };
    }

    pub fn spec(h: Held) weapons.Spec {
        return weapons.specs[h.weapon];
    }
};

pub const Drop = struct {
    active: bool = false,
    held: Held = .{ .weapon = 0, .mag = 0, .reserve = 0 },
    pos: Vec3 = .{},
    life: f32 = 0,
    phase: f32 = 0,
    spot: ?u8 = null,
};

pub const FeedKind = enum { weapon, eliminated };

pub const eliminated_life: f32 = 2.6;

pub const Feed = struct {
    active: bool = false,
    kind: FeedKind = .weapon,
    value: u32 = 0,
    weapon: u8 = 0,
    rarity: Rarity = .common,
    name: [shared.net.name_len]u8 = @splat(0),
    life: f32 = 0,
};

pub const Banner = enum { none, erased };

pub const Assist = aimhold.State;

fn gunFeel(spec: weapons.Spec) haptics.Kind {
    if (spec.fire == .grenade) return .grenade_throw;

    return switch (spec.class) {
        .pistol => if (spec.damage >= 40) .magnum else .pistol,
        .smg => .smg,
        .rifle => .rifle,
        .dmr => .dmr,
        .sniper => .sniper,
        .shotgun => .shotgun,
        .lmg => .lmg,
        .special => .spinner,
        .launcher => .rocket,
        .melee => .swing,
    };
}

fn wrapAngle(a: f32) f32 {
    return a - tau * @round(a / tau);
}

pub const Controls = struct {
    forward: f32 = 0,
    right: f32 = 0,
    steer_from: shared.steering.Device = .keys,
    gas: f32 = 0,
    brake_pedal: f32 = 0,
    boost: bool = false,
    jump: bool = false,
    jetpack: bool = false,
    jet_ascend: bool = false,
    jet_descend: bool = false,
    fire_down: bool = false,
    fire_pressed: bool = false,
    turret: bool = false,
    aim: bool = false,
    shoulder_aim: bool = false,
    aim_pull: f32 = 1,
    reload: bool = false,
    grenade: bool = false,
    interact: bool = false,
    select: ?u8 = null,
    cycle: i32 = 0,
    quick_swap: bool = false,
    zoom_step: i32 = 0,
    steady: bool = false,
    throw_gun: bool = false,
    sprint: bool = false,
    fireball: bool = false,
    enter: bool = false,
    reset: bool = false,
    horn: bool = false,
    kick: bool = false,
    camera: bool = false,
    third: bool = false,
    seat: ?u8 = null,
    strike: [2]bool = .{ false, false },
    strike_down: [2]bool = .{ false, false },
    block: bool = false,
    grab: bool = false,
    shoot: bool = false,
    shoot_pressed: bool = false,
    next_target: bool = false,
    trick: bool = false,
    special: bool = false,
    shock: bool = false,
    parry: bool = false,
    shots: [4]bool = @splat(false),
    dash: bool = false,
    crouch: bool = false,
    crouch_tap: bool = false,
    grip: bool = false,
};

pub const View = struct {
    eye: Vec3,
    forward: Vec3,
    right: Vec3,
    up: Vec3,
    muzzle: Vec3,
    steady: Vec3 = .{},
    shoulder: Vec3 = .{},
    shoulder_distance: f32 = 0,
    shoulder_fov: f32 = 0,
    shoulder_frame: f32 = 0,
    shoulder_width: f32 = 82,
    shoulder_wide: f32 = 0,
    boom_clearance: f32 = 1,
    shoulder_sight: ?Game.SightHit = null,
    flight_camera: bool = false,
    poise: Vec3 = .{},

    pub fn thirdPerson(v: View) bool {
        return v.flight_camera or thirdcam.visible(v.shoulder_distance);
    }

    fn hasSteadyAim(v: View) bool {
        return v.steady.dot(v.steady) >= 0.25;
    }

    pub fn shoulderWeaponAim(v: View) ?Vec3 {
        const sight = v.shoulder_sight orelse return null;
        const target = v.eye.add(v.shoulder).add(v.forward.scale(sight.distance));
        const line = target.sub(v.poise);

        return if (line.dot(v.forward) > 0.1) line.normalize() else null;
    }
};

pub var sniper_only = false;
pub var only_weapon: ?u8 = null;

pub fn lockedWeapon() ?u8 {
    if (sniper_only) return weapons.sniper_only_gun;

    if (tennis.active()) return comptime weapons.indexOf("Edge");
    if (swordmode.active()) return swordmode.lockedWeapon();

    return if (online) null else only_weapon;
}

pub fn lockedSlot() ?u8 {
    const w = lockedWeapon() orelse return null;

    return if (weapons.isMelee(weapons.specs[w])) knife_slot else 0;
}

pub const Arsenal = struct {
    slots: [gun_slots]?Held = .{ Held.fresh(weapons.indexOf("Liner"), .common), Held.fresh(weapons.indexOf("Nine"), .common), null, null },
    blade: Held = Held.fresh(weapons.knife, .common),
    active: u8 = 0,
    previous: u8 = 1,
    cooldown: f32 = 0,
    reloading: f32 = 0,
    switching: f32 = 0,
    grenades: u8 = 3,
    throw_cd: f32 = 0,
    kick: f32 = 0,
    swing: f32 = 0,
    flash: f32 = 0,
    spin: f32 = 0,
    turn: f32 = 0,
    idle: f32 = 0,
    chill: f32 = 0,
    burst_left: u8 = 0,
    burst_timer: f32 = 0,
    shown: f32 = 2.5,

    pub fn held(a: *Arsenal) *Held {
        if (a.active == knife_slot) return &a.blade;

        return &a.slots[a.active].?;
    }

    pub fn current(a: Arsenal) Held {
        if (a.active == knife_slot) return a.blade;

        return a.slots[a.active].?;
    }

    pub fn spec(a: Arsenal) weapons.Spec {
        return a.current().spec();
    }

    fn has(a: Arsenal, slot: u8) bool {
        if (lockedSlot()) |only| return slot == only;

        return slot == knife_slot or (slot < gun_slots and a.slots[slot] != null);
    }

    pub fn lock(a: *Arsenal, gun: u8) void {
        const only: u8 = if (weapons.isMelee(weapons.specs[gun])) knife_slot else 0;
        const ready = a.active == only and (if (only == knife_slot) a.blade.weapon == gun else if (a.slots[0]) |h| h.weapon == gun else false);

        if (!ready) {
            if (only == knife_slot) a.blade = Held.fresh(gun, .common) else a.slots[0] = Held.fresh(gun, .common);

            a.active = only;
            a.reloading = 0;
            a.switching = switch_time;
            a.cooldown = 0;
            a.shown = 2.5;
        }

        for (&a.slots, 0..) |*s, i| {
            if (i != only) s.* = null;
        }

        a.grenades = 0;
    }

    fn chillDown(a: *Arsenal, own: *Held, dt: f32) void {
        const gun = weapons.specs[own.weapon];

        a.idle += dt;

        if (a.idle < weapons.cooling_delay or a.reloading > 0 or own.mag >= gun.mag) {
            a.chill = 0;

            return;
        }

        a.chill += gun.cooling * dt;

        const rounds = @floor(a.chill);

        a.chill -= rounds;
        own.mag = @min(gun.mag, own.mag + @as(u16, @intFromFloat(rounds)));
    }

    pub fn equip(a: *Arsenal, slot: u8) void {
        if (slot == a.active or !a.has(slot)) return;

        a.previous = a.active;
        a.active = slot;
        a.reloading = 0;
        a.switching = switch_time;
        a.cooldown = 0;
        a.swing = 0;
        a.spin = 0;
        a.burst_left = 0;
        a.shown = 2.5;
    }

    fn cycle(a: *Arsenal, dir: i32) void {
        var slot: i32 = a.active;
        var tries: u8 = 0;

        while (tries < gun_slots + 1) : (tries += 1) {
            slot = @mod(slot + dir, gun_slots + 1);

            if (a.has(@intCast(slot))) {
                a.equip(@intCast(slot));

                return;
            }
        }
    }
};

const scope_look: f32 = 0.79;
const flight_aim: f32 = 0.32;
const burst_gap: f32 = 0.07;

pub const Game = struct {
    prng: std.Random.DefaultPrng,
    time: f32 = 0,
    player: movement.Player,
    prev_pos: Vec3,
    accumulator: f32 = 0,
    step_offset: f32 = 0,
    stoop: f32 = 0,
    crouched: bool = false,
    sprint_was: bool = false,
    jump_latch: bool = false,
    move_taps: movement.parkour.Taps = .{},
    move_debug: bool = false,
    move_fov: f32 = 0,
    jetpack_latch: bool = false,
    yaw: f32,
    pitch: f32 = 0,
    recoil: f32 = 0,
    recoil_yaw: f32 = 0,
    ads: f32 = 0,
    tps: f32 = 0,
    tps_motion: thirdcam.Motion = .{},
    tps_clearance: f32 = 1,
    tps_drift: thirdcam.Drift = .{},
    shoulder_aim: bool = false,
    flight_scope: bool = false,
    hp: f32 = max_hp,
    since_hurt: f32 = 10,
    dead: f32 = 0,
    arsenal: Arsenal = .{},
    melee_state: Melee = .{},
    melee_auto: bool = false,
    melee_auto_down: bool = false,
    tracers: Pool(Tracer, 64) = .{},
    stream: energy.Stream = .{},
    impacts: Pool(Impact, 48) = .{},
    marks: Pool(Mark, 160) = .{},
    shards: Pool(Impact, 16) = .{},
    explosions: Pool(Explosion, 16) = .{},
    popups: Pool(Popup, 32) = .{},
    projectiles: Pool(Projectile, 96) = .{},
    puffs: Pool(Puff, 128) = .{},
    trails: Pool(Trail, 256) = .{},
    burns: [8]Burn = @splat(.{}),
    bots: Pool(Bot, 16) = .{},
    loud: f32 = 9,
    drops: Pool(Drop, 40) = .{},
    spot_timers: [128]f32 = @splat(0.1),
    feed: Pool(Feed, 5) = .{},
    near_drop: ?usize = null,
    bots_off: bool = false,
    score: [2]u16 = .{ 0, 0 },
    match_phase: shared.net.Phase = .waiting,
    match_left: f32 = 0,
    match_sync: f32 = 0,
    banner: f32 = 0,
    banner_kind: Banner = .none,
    kills: u32 = 0,
    deaths: u8 = 0,
    hit_by: u8 = nobody,
    hit_marker: f32 = 0,
    hit_kill: bool = false,
    hurt_flash: f32 = 0,
    hurt_dir: f32 = 0,
    bob: f32 = 0,
    assist: Assist = .{},
    vehicles: [vehicle.count]vehicle.Vehicle = undefined,
    racing: bool = false,
    race: race_rules.State = .{},
    race_bots: shared.racebot.Field = .{},
    fire_charges: f32 = fire_max,
    fire_cd: f32 = 0,
    fire_hold: f32 = 0,
    fire_held: bool = false,
    scope_level: u8 = 0,
    scope_gun: u8 = 255,
    breath: f32 = 4,
    steadying: bool = false,
    sway_x: f32 = 0,
    sway_y: f32 = 0,
    shots: u8 = 0,
    feel: feel.State = .{},
    parry: parry.State = .{},
    blast_by: u8 = local_owner,

    pub fn init(seed: u64) Game {
        const start = world.spawns[0];

        pieces = world.pieces;

        return .{
            .prng = std.Random.DefaultPrng.init(seed),
            .player = movement.Player.spawn(start),
            .prev_pos = start,
            .yaw = openView(start.add(.{ .y = movement.eye_height }), world.spawn_yaws[0]),
        };
    }

    pub fn rand(g: *Game) f32 {
        return g.prng.random().float(f32);
    }

    pub fn maxZoom(g: *const Game) f32 {
        const spec = g.arsenal.spec();

        return switch (spec.class) {
            .pistol, .smg, .shotgun, .launcher => 2,
            .rifle, .lmg => 4,
            .dmr => 6,
            .sniper => if (spec.look.optic == .scope12) 12 else 8,
            .special => 8,
            else => 0,
        };
    }

    pub fn magnified(g: *const Game) bool {
        return weapons.magnified(g.arsenal.spec().look.optic);
    }

    fn scopeTrim(g: *const Game) f32 {
        if (!g.magnified()) return 1;

        return 1 + (scope_look - 1) * g.ads;
    }

    pub fn currentZoom(g: *const Game) f32 {
        if (!g.magnified()) return g.arsenal.spec().ads_zoom;

        return @min(2 + 2 * @as(f32, @floatFromInt(g.scope_level)), g.maxZoom());
    }

    pub fn scopeMultiplier(g: *const Game) f32 {
        if (!g.hasScope()) return 1;

        return @max(1, g.currentZoom() / 2);
    }

    pub fn hasScope(g: *const Game) bool {
        return g.maxZoom() >= 2;
    }

    pub fn flightAimLimited(g: *const Game) bool {
        return settings.jetpack_third and g.player.jetpack and g.arsenal.spec().class != .sniper;
    }

    pub fn zoom(g: *const Game) f32 {
        const full = if (g.hasScope()) g.currentZoom() else g.arsenal.spec().ads_zoom;
        const limit = if (g.flightAimLimited()) @min(full, 1.7) else full;

        return 1 + (limit - 1) * g.ads;
    }

    pub fn scopeCover(g: *const Game) f32 {
        if (g.dead > 0 or g.arsenal.spec().class != .sniper) return 0;

        return sniper.cover(g.ads);
    }

    pub fn sinceShot(g: *const Game) ?f32 {
        const spec = g.arsenal.spec();

        if (!weapons.boltAction(spec) or g.arsenal.cooldown <= 0) return null;

        return spec.interval - g.arsenal.cooldown;
    }

    pub fn scoped(g: *const Game) bool {
        return g.zooming() and g.currentZoom() >= 4;
    }

    pub fn zooming(g: *const Game) bool {
        return !g.flightAimLimited() and g.hasScope() and g.magnified() and g.ads > 0.85;
    }

    pub fn aimSpread(g: *const Game) f32 {
        const moving = math.clamp01(g.player.vel.flatLength() / movement.combat_walk_speed);

        return weapons.spreadFor(g.arsenal.spec(), g.ads, moving, g.player.grounded);
    }

    pub fn look(g: *Game, dx: f32, dy: f32, sensitivity: f32) void {
        if (g.dead > 0) return;

        const s = sensitivity / g.zoom() * g.scopeTrim();

        mouselook.apply(&g.yaw, &g.pitch, dx, dy, s);
    }

    pub fn lookMouse(g: *Game, dx: f32, dy: f32, sensitivity: f32, unzoomed_fov: f32) void {
        if (g.dead > 0) return;

        mouselook.apply(&g.yaw, &g.pitch, dx, dy, mouselook.projectedGain(sensitivity, unzoomed_fov, g.zoom()));
    }

    pub fn turn(g: *Game, dyaw: f32, dpitch: f32) void {
        if (g.dead > 0) return;

        const s = g.scopeTrim() / g.zoom();

        g.yaw += dyaw * s;
        g.pitch = std.math.clamp(g.pitch + dpitch * s, -1.5, 1.5);
    }

    pub fn aimAssist(g: *Game, in: aimhold.Input) f32 {
        if (g.dead > 0 or g.arsenal.spec().fire == .melee) {
            g.assist = .{};

            return 1;
        }

        const eye = g.player.eye();
        const forward = math.lookDir(g.yaw, g.pitch);
        var found: [16]aimhold.Target = undefined;
        var count: usize = 0;

        for (g.bots.items, 0..) |d, i| {
            if (!d.alive() or count == found.len) continue;

            const to = d.chest().sub(eye);
            const dist = to.length();

            if (dist > 70 or dist < 0.5) continue;

            const dir = to.scale(1 / dist);
            const angle = std.math.acos(std.math.clamp(dir.dot(forward), -1, 1));
            const cone = std.math.atan(1.3 / dist) + 0.03 + 0.02 * g.ads;

            if (angle > cone * 2.6) continue;

            if (movement.raycast(pieces, eye, dir, dist) != null) continue;

            found[count] = .{ .index = i, .angle = angle, .cone = cone, .yaw = std.math.atan2(dir.x, dir.z), .pitch = std.math.asin(std.math.clamp(dir.y, -1, 1)) };
            count += 1;
        }

        var frame = in;

        frame.yaw = g.yaw;
        frame.pitch = g.pitch;

        const out = aimhold.step(&g.assist, found[0..count], frame);

        g.yaw += out.yaw;
        g.pitch = std.math.clamp(g.pitch + out.pitch, -1.5, 1.5);

        return out.slow;
    }

    pub fn canJetpack(g: *const Game) bool {
        return !g.racing and g.dead <= 0 and !air.flying() and !driving.driving() and !battle.active() and !tennis.active();
    }

    pub fn parkourEnabled(g: *const Game) bool {
        return settings.parkour and !g.racing and !tennis.active() and !swordmode.active() and
            !(points.playing(g) and points.m.state.held(points.mine())) and
            !dronemode.active and !@import("jetmode.zig").active and g.dead <= 0 and !g.player.jetpack and
            !driving.driving() and !air.flying() and !battle.airborne() and !arms.riding();
    }

    pub fn resetTraversal(g: *Game) void {
        g.player.parkour = .{};
        g.player.gripping = false;
        g.player.buffer = 0;
        g.move_taps = .{};
        g.move_fov = 0;
        g.jump_latch = false;
    }

    pub fn simulate(g: *Game, frame_dt: f32, given: Controls) void {
        if (swordmode.active()) return swordmode.simulate(g, frame_dt);

        var c = given;

        movement.pads = !tennis.active();
        tennis.drive(g, &c);
        points.drive(g, &c);

        const alive = g.dead <= 0;
        const guard: f32 = if (g.meleeBlocking()) 0.5 else 1;
        g.jump_latch = alive and (g.jump_latch or c.jump);
        if (g.canJetpack()) {
            g.jetpack_latch = !g.player.jetpack and (g.jetpack_latch or c.jetpack);
        } else {
            g.jetpack_latch = false;
            g.player.jetpack = false;
        }

        const agile = !tennis.active();
        const v4 = g.parkourEnabled();
        if (!v4) {
            g.move_taps = .{};
            if (g.player.parkour.attached()) g.resetTraversal();
        }

        if (c.crouch_tap) g.crouched = !g.crouched;
        if (!alive or !agile or (!v4 and c.jump) or c.jetpack or g.player.jetpack or (!v4 and c.sprint and !g.sprint_was)) g.crouched = false;

        g.sprint_was = c.sprint;

        var input: movement.Input = .{
            .agile = agile,
            .traversal = v4,
            .stick = @import("touch.zig").active() or @import("theme.zig").pad_live,
            .walk = c.steady and !c.sprint, // Shift or L3, independent of touch auto-sprint.
            .taps = if (v4) &g.move_taps else null,
            .crouch = alive and (c.crouch or g.crouched),
            .grip = alive and (c.grip or c.jump),
            .forward = if (alive) c.forward * guard else 0,
            .right = if (alive) c.right * guard else 0,
            .walk_pace = movement.combat_walk_speed,
            .jump = g.jump_latch or (v4 and c.grip),
            .jet_ascend = alive and c.jet_ascend,
            .jet_descend = alive and c.jet_descend,
            .aiming = g.ads > 0.5,
            .sprint = alive and c.sprint,
            .yaw = g.yaw,
        };

        g.accumulator += @min(frame_dt, 0.25);

        var race_c = c;

        if (g.racing) {
            if (c.reset or c.reload) g.race.requestReset();

            race_c.enter = false;
            race_c.seat = null;
            race_c.grenade = false;

            if (!g.race.driving() or !g.race.canDrive(race_rules.player_slot)) {
                race_c.fire_down = false;
                race_c.fire_pressed = false;
                race_c.aim = false;
                race_c.interact = false;
                race_c.kick = false;
                race_c.strike = .{ false, false };
                race_c.strike_down = .{ false, false };
                race_c.block = false;
                race_c.grab = false;
                race_c.shoot = false;
                race_c.shoot_pressed = false;
                race_c.forward = 0;
                race_c.right = 0;
                race_c.gas = 0;
                race_c.brake_pedal = 0;
                race_c.boost = false;
                race_c.trick = false;
                race_c.shock = false;
                race_c.jump = false;
                race_c.reset = false;
            }
        }

        if (g.racing) {
            nitro.route(g, &race_c);
            brawl.collect(race_c);
            brawl.feedLean(race_c.aim);
            nitro.collect(race_c);
        } else if (battle.active() and driving.seat != null and driving.place == 0) {
            nitro.collect(.{ .boost = c.boost });
        }

        while (g.accumulator >= movement.dt) {
            g.prev_pos = g.player.pos;

            if (g.racing) {
                driving.tick(g, race_c);
                g.race.step(&g.vehicles, movement.dt);

                if (g.race.takeResetNotice()) {
                    const car = g.vehicles[race_rules.player_slot];

                    g.yaw = car.yaw;
                    g.pitch = driving.followPitch();
                    driving.recenterRace(car);
                }
            } else {
                if (g.jetpack_latch) {
                    g.player.jetpack = true;
                    g.jetpack_latch = false;
                    const limited = g.flightAimLimited();
                    if (settings.jetpack_third and (limited or (!c.aim and g.ads < 0.02))) g.tps = @max(g.tps, 0.3);
                    if (limited) g.ads = @min(g.ads, flight_aim);

                    haptics.play(.launch, 0.45);
                }

                if (dronemode.active) dronemode.tick(g) else if (air.flying()) air.tick(g, c) else if (driving.driving()) driving.tick(g, c) else if (battle.airborne()) battle.fly(g, input) else g.walk(input);

                if (battle.active()) battle.step(g);

                input.jump = alive and (c.jump or (v4 and c.grip));
                input.taps = null;
                g.move_taps = .{};
                g.jump_latch = false;

                if (!air.flying()) air.tick(g, .{});

                if (!driving.driving()) driving.tick(g, .{});

                shared.grid.prepare(pieces);
                jobs.each(g.bots.items.len, g, stepBot);

                driving.solid(g);
                air.solid(g);

                for (&g.bots.items, 0..) |*b, i| {
                    if (b.active and !b.remote and b.dead < 0 and b.body.pos.y < movement.kill_y) if (battle.active()) battle.rescue(g, i) else g.damageBot(i, 1e6, b.body.pos, false);
                }
            }

            g.accumulator -= movement.dt;
        }

        if (!g.racing and g.player.pos.y < movement.kill_y) {
            if (survival.coop()) {
                // Keep the fall visible to the server until it confirms death.
                g.player.pos.y = movement.kill_y - 1;
                g.player.vel = .{};
            } else if (battle.active()) battle.rescue(g, you) else g.respawn();
        }
    }

    fn stepBot(g: *Game, i: usize) void {
        const b = &g.bots.items[i];

        if (!b.active or battle.carried(i) or arms.carries(i)) return;

        b.prev = b.body.pos;

        if (b.dead >= 0) {
            if (!b.riding) movement.limp(&b.body, pieces);
        } else if (!b.remote) movement.stepBot(&b.body, b.input, pieces);

        tennis.guide(i, &b.body);
    }

    fn lookBot(g: *Game, i: usize) void {
        const b = g.bots.items[i];
        const eye = b.body.eye();
        const at = g.foeAt(b.foe) orelse {
            bot_clear[i] = false;

            return;
        };
        if ((nav_frame +% @as(@TypeOf(nav_frame), @intCast(i))) & 1 == 1) return;

        const to = at.sub(eye);
        const dist = @max(to.length(), 0.01);

        bot_clear[i] = b.active and !b.remote and b.dead < 0 and dist < 70 and movement.raycast(pieces, eye, to.scale(1 / dist), dist - 0.5) == null;
    }

    pub fn foeAt(g: *const Game, foe: u8) ?Vec3 {
        if (foe == you) return if (g.dead <= 0) g.player.center() else null;

        if (foe >= g.bots.items.len) return null;

        const o = g.bots.items[foe];

        return if (o.alive() and !o.remote) o.body.center() else null;
    }

    fn botBurst(g: *Game, from: usize, at: Vec3, muzzle: Vec3, direct: ?u8) void {
        g.blast_by = @intCast(from);
        g.laserBurst(g.bots.items[from].weapon, at, muzzle, weapons.bot_blast, .{ .slot = direct });
        g.blast_by = local_owner;
    }

    pub fn botHurtBot(g: *Game, vi: usize, amount: f32, from: usize) void {
        const v = &g.bots.items[vi];

        if (!v.alive() or points.safe(vi)) return;

        v.hp -= battle.soak(vi, amount);
        v.flash = 0.12;
        v.seen = @max(v.seen, botReaction());
        v.attacker = @intCast(from);
        v.hurt_t = 0;

        if (v.hp > 0) return;

        v.dead = 0;
        v.anim = 0;
        v.deaths +|= 1;
        g.bots.items[from].kills +|= 1;

        if (g.match_phase == .live) {
            killed(@intCast(from), @intCast(vi));
            g.scoreKill(@intCast(from), @intCast(vi));
        }
    }

    fn scoreKill(g: *Game, killer: u8, victim: u8) void {
        if (!team_mode.active() or online or points.active() or !hostileSlot(killer, victim)) return;

        g.score[team.of(killer)] += 1;

        if (g.score[team.of(killer)] >= winScore() and g.match_phase == .live) {
            g.match_phase = .results;
            g.match_left = shared.net.results_s;
            g.match_sync = 0;
        }
    }

    fn sideSpawn(g: *Game, side: u8) Vec3 {
        if (points.active()) return points.seat(side);

        const list = sideLists().list(side);

        if (list.len == 0) return g.spawnSpot();

        var best: usize = 0;
        var best_score: f32 = -1e9;
        var looks: u32 = 0;

        for (list, 0..) |si, k| {
            const at = world.spawns[si];
            var nearest: f32 = 1e9;
            var crowd: f32 = 1e9;

            for (g.bots.items, 0..) |o, j| {
                if (!o.alive()) continue;

                crowd = @min(crowd, o.body.pos.distance(at));

                if (team.of(@intCast(j)) != side) nearest = @min(nearest, o.body.pos.distance(at));
            }

            if (g.dead <= 0) {
                crowd = @min(crowd, g.player.pos.distance(at));

                if (team.of(my_slot) != side) nearest = @min(nearest, g.player.pos.distance(at));
            }

            const blocked: f32 = if (crowd < 3) 200 else 0;
            var score = @min(nearest, 80) + g.rand() * 14 - blocked;

            if (score > best_score and nearest < 60 and looks < 4) {
                looks += 1;

                if (g.watched(at.add(.{ .y = movement.height / 2 }), side)) score -= 45;
            }

            if (score > best_score) {
                best_score = score;
                best = k;
            }
        }

        return world.spawns[list[best]];
    }

    fn faceFoes(side: u8, at: Vec3) f32 {
        const list = sideLists().list(1 - side);

        if (list.len == 0) return 0;

        var x: f32 = 0;
        var z: f32 = 0;

        for (list) |si| {
            x += world.spawns[si].x;
            z += world.spawns[si].z;
        }

        const n: f32 = @floatFromInt(list.len);

        return std.math.atan2(x / n - at.x, z / n - at.z);
    }

    fn spawnYaw(g: *Game, side: u8, at: Vec3) f32 {
        const wanted = if (points.active()) points.facing(at) else if (team_mode.active()) faceFoes(side, at) else std.math.atan2(-at.x, -at.z) + (g.rand() - 0.5) * 2;

        const eye = at.add(.{ .y = movement.eye_height });

        var best = wanted;
        var most: f32 = 0;

        for (0..16) |i| {
            const off: f32 = @floatFromInt((i + 1) / 2);
            const yaw = wanted + @as(f32, if (i % 2 == 0) off else -off) * tau / 16;
            const reach = viewReach(eye, yaw, 13);

            if (reach >= 12) return yaw;

            if (reach > most) {
                most = reach;
                best = yaw;
            }
        }

        return best;
    }

    fn respawnBot(g: *Game, b: *Bot) void {
        const side = team.of(@intCast(bot_index(g, b)));
        const at = if (team_mode.active()) g.sideSpawn(side) else g.spawnSpot();
        const weapon = g.botWeapon();

        b.body = movement.Player.spawn(at);
        b.prev = at;
        b.yaw = g.spawnYaw(side, at);
        b.hp = b.max_hp;
        b.dead = -1;
        b.weapon = weapon;
        b.mag = weapons.specs[weapon].mag;
        b.reload = 0;
        b.fire_cd = 1 + g.rand();
        b.foe = nobody;
        b.attacker = nobody;
        b.seen = 0;
        b.mark = at;
        b.mark_t = 0;
        b.detour_t = 0;
        b.way = null;
        b.hurt_t = 10;
        b.mind.respawn();
        points.spawned(bot_index(g, b));
    }

    fn walk(g: *Game, input: movement.Input) void {
        const was = g.player.grounded;
        const from = g.player.pos.y;
        const sink = -g.player.vel.y;
        const sliding = g.player.slide;

        const tucked = g.player.parkour.tucked;
        movement.step(&g.player, input, pieces);
        if (tucked != g.player.parkour.tucked and !g.player.grounded) {
            // Keep the eye in place while the feet tuck up in midair.
            const delta = (movement.height - movement.low_height) * (if (tucked) @as(f32, -1) else 1);
            g.prev_pos.y += delta;
            g.stoop += delta;
        }
        tennis.guide(you, &g.player);

        if (!was and g.player.grounded) haptics.landing(sink);

        if (g.player.launched) {
            haptics.play(.launch, 0.7);
            g.feel.camera_dip.kick(-0.05, feel.tuning.camera_hz);
            g.recoil -= 0.03;
        } else if (g.player.wall_jumped or (was and !g.player.grounded and g.player.vel.y > 2)) haptics.play(.jump, 0.7);

        if (g.player.slide and !sliding) haptics.play(.jump, 0.45);

        const rise = g.player.pos.y - from;

        const run = g.player.vel.flatLength() * movement.dt;

        if (was and g.player.grounded and @abs(rise) > @max(step_threshold, run * 1.3)) {
            g.prev_pos.y += rise;
            g.step_offset = std.math.clamp(g.step_offset + rise, -movement.step_height, movement.step_height);
        }
    }

    pub fn view(g: *const Game) View {
        if (dronemode.view(g)) |v| return v;

        if (swordmode.camera(g)) |v| return v;

        if (battle.view(g)) |v| return v;

        if (air.view(g)) |v| return v;

        if (driving.view(g)) |v| return v;

        const alpha = g.accumulator / movement.dt;
        const pos = g.prev_pos.lerp(g.player.pos, alpha);
        const shake = g.meleeShake();

        if (tennis.view(g, pos.add(.{ .y = movement.eye_height - g.step_offset - g.stoop }))) |v| return v;

        const pitch = std.math.clamp(g.pitch + g.recoil + g.sway_y + shake[1], -1.55, 1.55);
        const forward = math.lookDir(g.yaw + g.recoil_yaw + g.sway_x + shake[0], pitch);
        const right = forward.cross(math.up).normalize();
        const up = right.cross(forward);
        const eye = pos.add(.{ .y = movement.eye_height - g.step_offset - g.stoop });
        const side = 0.17 * (1 - g.ads);
        const reach = 0.32 + g.arsenal.spec().reach();
        const steady = math.lookDir(g.yaw + g.recoil_yaw + g.sway_x, std.math.clamp(g.pitch + g.recoil + g.sway_y, -1.55, 1.55));

        var shoulder: Vec3 = .{};
        var shoulder_distance: f32 = 0;
        var shoulder_fov: f32 = 0;
        var shoulder_frame: f32 = 0;
        var clearance: f32 = 1;
        const flight_camera = g.player.jetpack and !g.flight_scope;
        const boom = if (g.flight_scope) @min(g.tps, 1 - g.ads) else g.tps;
        if (boom > 0 and !g.racing) {
            const p = thirdcam.normal.moved(g.tps_motion);
            const pivot_shift: Vec3 = .{ .y = p.pivot - g.tps_drift.lag };
            // Orbit and check clearance from the upper torso. The aim ray
            // still follows player look input as the camera moves around it.
            const pivot = eye.add(pivot_shift);
            const offset = right.scale(p.side).add(up.scale(p.rise)).sub(forward.scale(p.back));
            const want = offset.length();
            var direction = offset.scale(1 / want);
            const hit = movement.raycast(pieces, pivot, direction, want + thirdcam.margin);
            var allowed = thirdcam.pulled(if (hit) |h| h.t else null, want);

            if (g.player.jetpack and hit != null and !thirdcam.visible(allowed)) {
                const high = up.scale(1.3).sub(forward).normalize();
                const ceiling = movement.raycast(pieces, pivot, high, want + thirdcam.margin);
                const high_distance = thirdcam.pulled(if (ceiling) |h| h.t else null, want);

                if (high_distance > allowed) {
                    direction = high;
                    allowed = high_distance;
                }
            }

            clearance = allowed / want;
            shoulder_distance = thirdcam.distance(@min(allowed, want * g.tps_clearance), boom);
            shoulder_frame = thirdcam.framed(shoulder_distance);
            shoulder_fov = g.tps_motion.fov * shoulder_frame;
            if (shoulder_distance > 0) {
                const bob = feel.camera(g.feel, g.bob, settings.head_bob, !g.player.jetpack).y * 0.35;
                const orbit = pivot_shift.scale(thirdcam.eased(shoulder_distance / thirdcam.shown_from));
                shoulder = orbit.add(direction.scale(shoulder_distance)).add(up.scale(bob));
            }
        }

        const from_behind = flight_camera or boom > 0.5;
        const poise = eye.add(right.scale(0.22)).add(up.scale(-0.12)).add(forward.scale(0.75));
        const muzzle = if (from_behind)
            (if (feel.body_muzzle) |m| eye.add(m) else poise)
        else if (feel.muzzle_seen) |m|
            eye.add(right.scale(m.x)).add(up.scale(m.y)).add(forward.scale(m.z))
        else
            eye.add(right.scale(side)).add(up.scale(-0.12 + 0.06 * g.ads)).add(forward.scale(reach));

        return .{
            .eye = eye,
            .forward = forward,
            .right = right,
            .up = up,
            .muzzle = muzzle,
            .poise = poise,
            .steady = steady,
            .shoulder = shoulder,
            .shoulder_distance = shoulder_distance,
            .shoulder_fov = shoulder_fov + g.move_fov * (1 - g.ads),
            .shoulder_frame = shoulder_frame,
            .shoulder_width = thirdcam.normal.width,
            .shoulder_wide = g.tps_motion.wide,
            .boom_clearance = clearance,
            .flight_camera = flight_camera,
        };
    }

    pub fn update(g: *Game, dt: f32, c: Controls, v: View) void {
        if (g.racing) {
            g.time += dt;
            g.tps = 0;
            driving.update(g, dt, c);
            brawl.update(g, dt);
            nitro.update(g, dt);

            return;
        }

        if (dronemode.active) return dronemode.update(g, dt);

        if (@import("jetmode.zig").active) return @import("jetmode.zig").update(g, dt);

        g.time += dt;

        if (c.third) settings.third_person = !settings.third_person;

        const riding = driving.driving() or air.flying();
        g.flight_scope = g.player.jetpack and (!settings.jetpack_third or (!g.flightAimLimited() and (c.aim or g.ads >= 0.02)));
        const third = !riding and ((g.player.jetpack and !g.flight_scope) or (settings.third_person and !tennis.active() and !swordmode.active() and !c.aim and g.ads < 0.02)) and g.dead <= 0;
        g.shoulder_aim = third and c.shoulder_aim and !g.player.jetpack;
        g.tps = thirdcam.blend(g.tps, third, dt);
        const motion: thirdcam.Motion = if (g.player.jetpack) .flight else if (g.shoulder_aim or (settings.third_person and c.aim and g.tps > 0)) .aim else if (!g.player.grounded) .jump else if (g.feel.dash > 0.45) .sprint else .{};
        if (g.tps > 0) {
            g.tps_motion.step(motion, dt);
            g.tps_clearance = thirdcam.recover(g.tps_clearance, v.boom_clearance, dt);
            g.tps_drift.step(v.eye.y, dt);

            if (g.player.jetpack) g.tps_drift.lag = 0;
        } else {
            g.tps_motion = .{};
            g.tps_clearance = 1;
            g.tps_drift = .{};
        }
        g.hit_marker = @max(0, g.hit_marker - dt);
        g.hurt_flash = @max(0, g.hurt_flash - dt);
        g.banner = @max(0, g.banner - dt);
        g.since_hurt += dt;
        g.recoil *= @exp(-dt * 6);
        g.recoil_yaw *= @exp(-dt * 6);
        g.step_offset *= @exp(-dt * 14);
        const glide = g.player.parkour.glide > 0;
        const target_fov: f32 = if (!g.parkourEnabled() or g.player.boost) 0 else if (glide) 10 else 10 * @max(if (g.player.slide) @as(f32, 0.42) else 0, math.clamp01((g.player.vel.flatLength() - 7) / 5.4));
        g.move_fov += (target_fov - g.move_fov) * (1 - @exp(-dt * 14));
        g.stoop += ((if (g.player.low) @as(f32, movement.eye_height - movement.low_eye) else 0) - g.stoop) * (1 - @exp(-dt * 13));

        g.scald(dt);
        g.tracers.age(dt);
        g.impacts.age(dt);
        g.ageMarks(dt);
        g.shards.age(dt);
        g.explosions.age(dt);
        @import("boom.zig").step(g, dt);
        g.popups.age(dt);
        g.trails.age(dt);
        g.puffs.age(dt);

        for (&g.puffs.items) |*p| {
            if (!p.active) continue;

            p.vel = p.vel.scale(@exp(-dt * p.drag));
            p.vel.y += p.rise * dt;
            p.pos = p.pos.add(p.vel.scale(dt));
        }
        g.feed.age(dt);

        for (&g.popups.items) |*p| {
            if (p.active) p.pos.y += dt * 1.2;
        }

        if (swordmode.active()) return swordmode.update(g, dt);

        var gun_c = c;

        battle.filter(g, &gun_c);

        tennis.filter(g, &gun_c);

        if (tennis.active()) g.arsenal.switching = 0;

        points.filter(g, &gun_c);

        if (driving.driver()) {
            gun_c.aim = false;
            gun_c.zoom_step = 0;
        }

        if (!driving.canShoot(g, v.forward)) {
            gun_c.fire_down = false;
            gun_c.fire_pressed = false;
            gun_c.grenade = false;
            gun_c.throw_gun = false;
            gun_c.fireball = false;
        }

        g.tickMelee(dt);
        parry.update(g, dt, gun_c.parry);
        g.updateScope(dt, gun_c);
        g.findNearDrop();
        var car_c = c;

        if (battle.hops(g, c)) car_c.enter = true;

        if (battle.active()) @import("battleaa.zig").route(g, dt, &car_c);
        if (air.update(g, dt, car_c) or air.flying()) car_c.enter = false;

        if (arms.update(g, dt, car_c)) car_c.enter = false;

        driving.update(g, dt, car_c);

        if (g.dead > 0) {
            g.dead -= dt;
            g.ads = 0;

            if (g.dead <= 0) if (battle.active() or survival.coop()) {
                g.dead = 0.01;
            } else g.respawn();
        } else {
            if (g.since_hurt > regen_delay) g.hp = @min(max_hp, g.hp + regen_rate * dt);

            if (c.interact and !driving.driving()) g.pickUp();

            if (!air.flying() and !driving.driver()) g.updateArsenal(dt, gun_c, v);

            g.updateStream(dt, v);

            if (!driving.driver()) g.updateFireball(dt, gun_c, v);
        }

        const speed = g.player.vel.flatLength();

        if (g.player.grounded and speed > 0.5 and !g.player.slide) {
            // Footstep sounds, camera and wrist animation share a distance clock.
            const forward = math.flatDir(g.yaw);
            const along = g.player.vel.dot(forward) / speed;
            const side = @abs(g.player.vel.x * forward.z - g.player.vel.z * forward.x) / speed;
            const turned = g.tps > 0.5 and !g.shoulder_aim and !c.fire_down;
            const stride = @import("locomotion.zig").strideLength(speed, if (turned) 0 else side, @max(-along, 0), g.feel.dash);
            g.bob += dt * speed * (2 * std.math.pi) / stride;
        }

        g.feel.update(.{
            .yaw = g.yaw,
            .pitch = g.pitch,
            .vel = g.player.vel,
            .grounded = g.player.grounded,
            .slide = g.player.slide,
            .ads = g.ads,
            .reloading = g.arsenal.reloading,
            .mag = g.arsenal.current().mag,
        }, dt);

        g.updateProjectiles(dt);
        g.updateBots(dt);
        g.updateMatch(dt);
    }

    fn updateScope(g: *Game, dt: f32, c: Controls) void {
        const scoped_in = g.scoped();

        const gun = g.arsenal.held().weapon;

        if (gun != g.scope_gun) {
            if (weapons.specs[gun].class == .sniper) {
                g.scope_level = @intFromFloat((g.maxZoom() - 2) / 2);
            } else if (g.scope_gun < weapons.count and weapons.specs[g.scope_gun].class == .sniper) {
                g.scope_level = 0;
            }

            g.scope_gun = gun;
        }

        if (!g.hasScope() or !g.magnified()) g.scope_level = 0;

        if (g.magnified() and g.currentZoom() < 2 + 2 * @as(f32, @floatFromInt(g.scope_level))) g.scope_level = @intFromFloat((g.maxZoom() - 2) / 2);

        if (g.zooming() and c.zoom_step != 0) {
            const next = @as(i32, g.scope_level) + c.zoom_step;

            const levels: i32 = @intFromFloat((g.maxZoom() - 2) / 2);

            g.scope_level = @intCast(std.math.clamp(next, 0, levels));
        }

        g.steadying = scoped_in and c.steady and g.breath > 0;

        if (g.steadying) g.breath = @max(0, g.breath - dt) else g.breath = @min(4, g.breath + dt * (if (c.steady) @as(f32, 0) else @as(f32, 0.8)));

        const amount: f32 = if (!scoped_in) 0 else if (g.steadying) 0.0004 else 0.0035 / @sqrt(g.scopeMultiplier());
        const t = g.time;
        const target_x = (@sin(t * 0.9) + @sin(t * 2.3) * 0.35) * amount;
        const target_y = (@cos(t * 0.7) * 0.8 + @sin(t * 1.9) * 0.3) * amount;
        const k = @min(1, dt * 6);

        g.sway_x += (target_x - g.sway_x) * k;
        g.sway_y += (target_y - g.sway_y) * k;
    }

    fn findNearDrop(g: *Game) void {
        const center = g.player.center();
        var best: f32 = pickup_reach;

        g.near_drop = null;

        if (lockedWeapon() != null) return;

        for (g.drops.items, 0..) |d, i| {
            if (!d.active) continue;

            const dist = d.pos.distance(center);

            if (dist < best) {
                best = dist;
                g.near_drop = i;
            }
        }
    }

    fn pickUp(g: *Game) void {
        const index = g.near_drop orelse return;
        const drop = &g.drops.items[index];
        const a = &g.arsenal;
        var target: ?u8 = null;

        for (a.slots, 0..) |s, i| {
            if (s == null) {
                target = @intCast(i);

                break;
            }
        }

        const slot: u8 = target orelse (if (a.active == knife_slot) 0 else a.active);
        const old = a.slots[slot];

        a.slots[slot] = drop.held;

        if (drop.spot) |spot| g.spot_timers[spot] = spot_respawn;

        g.feed.spawn(.{ .kind = .weapon, .weapon = drop.held.weapon, .rarity = drop.held.rarity, .life = 2.5 });
        drop.active = false;
        g.near_drop = null;

        if (old) |o| {
            g.drops.spawn(.{ .held = o, .pos = g.player.pos.add(.{ .y = 0.5 }), .life = 40, .phase = g.rand() * tau });
        }

        a.active = slot +% 1;
        a.equip(slot);
        haptics.play(.pickup, 1);
    }

    fn updateArsenal(g: *Game, dt: f32, c: Controls, v: View) void {
        const a = &g.arsenal;

        if (lockedWeapon()) |gun| a.lock(gun);

        a.cooldown = weapons.cool(a.cooldown, dt);
        a.kick = @max(0, a.kick - dt * 8);
        a.swing = @max(0, a.swing - dt);
        a.flash = @max(0, a.flash - dt);

        if (a.spec().spinup > 0) a.turn = @mod(a.turn + turn_rate * dt * a.spin / a.spec().spinup, std.math.tau);

        a.throw_cd = @max(0, a.throw_cd - dt);
        a.shown = @max(0, a.shown - dt);

        const drawn = a.active;

        if (c.select) |slot| a.equip(slot);

        if (c.quick_swap) a.equip(a.previous);

        if (c.cycle != 0) a.cycle(c.cycle);

        if (a.active != drawn) haptics.play(.swap, 1);

        const spec = a.spec();
        const cycling = if (g.sinceShot()) |since| sniper.cycling(since) else false;
        const aim_pull: f32 = if (spec.class == .sniper) 1 else c.aim_pull;
        const pull = if (g.flightAimLimited()) @min(aim_pull, flight_aim) else aim_pull;
        const aim_target: f32 = if (c.aim and !cycling and !parry.swinging(g) and spec.fire != .melee and a.switching <= 0 and a.reloading <= 0) pull else 0;
        const ads_rate: f32 = if (aim_target > g.ads) spec.ads_speed else 9;

        g.ads = math.approach(g.ads, aim_target, dt * ads_rate);

        if (a.switching > 0) {
            a.switching -= dt;

            return;
        }

        if (parry.swinging(g)) return;

        const held = a.held();

        if (a.reloading > 0) {
            a.reloading -= dt;

            if (a.reloading <= 0) {
                a.reloading = 0;
                held.mag = weapons.reloaded(spec.mag);
            }
        }

        if (spec.cooling > 0) a.chillDown(held, dt);

        const reload_time = spec.reload * weapons.rarity_reload[@backingInt(held.rarity)];

        if (c.reload and spec.mag > 0 and weapons.canReload(spec.mag, held.mag) and a.reloading <= 0) {
            a.reloading = reload_time;
            a.burst_left = 0;
        }

        if (c.throw_gun and lockedWeapon() == null and a.active != knife_slot and a.throw_cd <= 0) {
            if (a.slots[a.active]) |thrown| {
                a.slots[a.active] = null;
                a.throw_cd = 0.4;
                haptics.play(.gun_throw, 1);
                const ahead = movement.raycast(pieces, v.eye, v.forward, 0.5);

                g.projectiles.spawn(.{
                    .kind = .gun,
                    .pos = v.eye.add(v.forward.scale(if (ahead) |h| @max(0, h.t - 0.15) else 0.5)),
                    .vel = v.forward.scale(24).add(.{ .y = 2.5 }).add(g.player.vel.scale(0.6)),
                    .life = 6,
                    .damage = 60,
                    .gravity = weapons.grenade.gravity,
                    .heading = v.forward,
                    .item = thrown,
                });
                a.cycle(1);

                return;
            }
        }

        if (c.grenade and a.grenades > 0 and a.throw_cd <= 0) {
            a.grenades -= 1;
            a.throw_cd = weapons.grenade.interval;
            haptics.play(.grenade_throw, 1);
            g.throwGrenade(v, weapons.grenade, 4.5, 1);
        }

        if (spec.fire == .melee) {
            g.updateMelee(dt, if (g.melee_auto) g.autoMelee(c) else c, v, spec, held.rarity);

            return;
        }

        if (a.burst_left > 0) {
            a.burst_timer = weapons.cool(a.burst_timer, dt);

            if (a.burst_timer <= 0 and held.mag > 0) {
                const late = a.burst_timer;

                g.shoot(v, spec, held, 1);
                a.burst_left -= 1;
                a.burst_timer = weapons.rearm(late, burst_gap);
                a.cooldown = weapons.rearm(late, spec.interval);
            }

            if (held.mag == 0) a.burst_left = 0;

            return;
        }

        if (spec.spinup > 0) a.spin = if (c.fire_down and a.reloading <= 0) @min(spec.spinup, a.spin + dt) else @max(0, a.spin - dt * 0.5);

        if (a.reloading > 0 or a.cooldown > 0) return;

        const wants = if (spec.auto) c.fire_down else c.fire_pressed;

        if (!wants) return;

        if (spec.fire == .melee) {
            a.cooldown = spec.interval;
            a.swing = 0.28;
            g.melee(v, spec);

            return;
        }

        if (held.mag == 0) {
            a.reloading = reload_time;

            return;
        }

        const late = a.cooldown;

        g.shoot(v, spec, held, 1);

        if (spec.burst > 1) {
            a.burst_left = spec.burst - 1;
            a.burst_timer = weapons.rearm(late, burst_gap);
        }
    }

    pub fn shotView(seen: View) View {
        if (!seen.hasSteadyAim()) return seen;

        const right = seen.steady.cross(math.up).normalize();

        return .{ .eye = seen.eye, .forward = seen.steady, .right = right, .up = right.cross(seen.steady), .muzzle = seen.muzzle, .steady = seen.steady };
    }

    fn firingView(g: *const Game, seen: View, spec: weapons.Spec) View {
        var v = shotView(seen);

        if (seen.shoulder_distance > 0 and spec.fire != .grenade and spec.fire != .melee and spec.range > 0) {
            const origin = seen.eye.add(seen.shoulder);
            const sight = g.sightHit(origin, seen.forward, spec.range, true);
            if (thirdcam.aimFromEye(seen.shoulder, seen.forward, sight.distance)) |forward| {
                v.forward = forward;
                v.right = forward.cross(math.up).normalize();
                v.up = v.right.cross(forward);
            }
        }

        return v;
    }

    fn updateStream(g: *Game, dt: f32, seen: View) void {
        const spec = g.arsenal.spec();
        const gun = g.arsenal.current().weapon;

        g.stream.update(gun, spec.interval, dt);

        if (!g.stream.streaming(gun)) return;

        const v = g.firingView(seen, spec);
        const way = v.forward.add(v.right.scale(g.stream.x)).add(v.up.scale(g.stream.y)).normalize();

        g.stream.to = v.eye.add(way.scale(g.sightHit(v.eye, way, spec.range, true).distance));
    }

    fn shoot(g: *Game, seen: View, spec: weapons.Spec, held: *Held, power: f32) void {
        const a = &g.arsenal;
        const damage = weapons.gunDamage(spec, held.rarity, power);
        const v = g.firingView(seen, spec);

        if (aimdebug.on) aimdebug.shot(v.eye, v.forward, seen.forward);

        held.mag -= 1;
        g.shots +%= 1;
        a.idle = 0;

        if (!spec.quiet) g.loud = 0;

        a.cooldown = weapons.rearm(a.cooldown, spec.interval);
        a.kick = 1;
        a.flash = 0.05;
        g.feel.shot(spec, if (energy.of(held.weapon)) |style| style.held else false);
        g.recoil += spec.recoil * (1 - 0.4 * g.ads);
        g.recoil_yaw += (g.rand() - 0.5) * spec.recoil * 0.6 * (1 - g.ads);
        haptics.play(gunFeel(spec), 1);

        switch (spec.fire) {
            .hitscan => g.fireHitscan(v, spec, damage),
            .rocket => {
                const cover = if (seen.shoulder_distance > 0) movement.raycast(pieces, v.eye, v.forward, 0.3) else null;
                const start = v.eye.add(v.forward.scale(if (cover) |h| @max(0, h.t - 0.02) else 0.3));
                const side = 0.15 * (1 - g.ads);
                const tube = v.eye.add(v.right.scale(side)).add(v.up.scale(-0.07 + 0.03 * g.ads));

                g.feel.fire(1 - 0.4 * g.ads);
                g.launch(.{
                    .kind = .rocket,
                    .pos = start,
                    .vel = v.forward.scale(spec.speed * rocket_exit),
                    .life = rocket_life,
                    .gravity = rocket_drop,
                    .damage = damage,
                    .splash = spec.splash,
                    .knockback = spec.knockback,
                    .heading = v.forward,
                    .lag = tube.add(v.forward.scale(0.75)).sub(start),
                });
                g.backblast(tube.sub(v.forward.scale(0.75)), tube.add(v.forward.scale(0.8)), v.forward);
            },
            .grenade => g.throwGrenade(v, spec, 3, damage / spec.damage),
            .melee => {},
        }

        if (spec.class == .sniper) {
            g.recoil += spec.recoil * 0.4 * g.ads;

            if (spec.recoil > 0) g.feel.fire(1);

            if (g.hit_marker > 0.1) g.hit_marker = 0.35;
        }

        if (held.mag == 0) a.reloading = spec.reload * weapons.rarity_reload[@backingInt(held.rarity)];
    }

    fn spreadDir(g: *Game, v: View, spread: f32) Vec3 {
        const r = spread * @sqrt(g.rand());
        const ang = g.rand() * tau;

        return v.forward.add(v.right.scale(@cos(ang) * r)).add(v.up.scale(@sin(ang) * r)).normalize();
    }

    fn fireHitscan(g: *Game, v: View, spec: weapons.Spec, damage: f32) void {
        const spread = g.aimSpread();
        const gun = g.arsenal.current().weapon;
        var pellet: u8 = 0;

        while (pellet < spec.pellets) : (pellet += 1) {
            const dir = g.spreadDir(v, spread);
            const wall_hit = movement.raycast(pieces, v.eye, dir, spec.range);
            const arms_hit = arms.ray(v.eye, dir, if (wall_hit) |h| h.t else spec.range);
            const wall_t = if (arms_hit) |h| h.t else if (wall_hit) |h| h.t else spec.range;

            const car_hit = driving.hitVehicle(g, v.eye, dir, wall_t);
            const cover_t = if (car_hit) |h| h.t else wall_t;
            const jet_hit = air.hitCraft(v.eye, dir, cover_t, air.seat);
            const struck = g.hitBot(v.eye, dir, if (jet_hit) |h| h.t else cover_t, null);
            const limit = if (struck) |hit| hit.t else if (jet_hit) |h| h.t else cover_t;

            if (struck == null) {
                if (jet_hit) |h| {
                    arms.hitJet(g, @intCast(h.index), damage);
                    g.hit_marker = 0.12;
                } else if (car_hit) |h| driving.damage(g, h.index, damage, v.eye.add(dir.scale(h.t))) else if (arms_hit) |h| arms.shot(g, h, damage, v.eye);
            }

            const end = v.eye.add(dir.scale(limit));
            const vehicle_hit = jet_hit != null or car_hit != null or arms_hit != null;
            const landed = struck != null or vehicle_hit or wall_hit != null;

            if (aimdebug.on and pellet == 0) aimdebug.impact(dir, end);

            defer if (pellet == 0 and landed) g.laserBurst(gun, v.eye.add(dir.scale(@max(0, limit - 0.2))), v.muzzle, damage / spec.damage, .{ .slot = if (struck) |hit| @intCast(hit.index) else null, .jet = struck == null and jet_hit != null });

            const far = if (spec.pierce > 0 and struck != null) v.eye.add(dir.scale(cover_t)) else end;

            if (pellet == 0) g.stream.shot(gun, dir.dot(v.right) / dir.dot(v.forward), dir.dot(v.up) / dir.dot(v.forward));

            if (pellet < 3 or g.rand() < 0.4) g.tracers.spawn(.{ .from = v.muzzle, .to = far, .life = energy.shotLife(gun, 0.07, v.muzzle.distance(far)), .gun = gun, .mine = true });

            if (struck) |hit| {
                g.damageBot(hit.index, weapons.zoneHit(spec, damage, limit, hit.zone, g.killHealth(hit.index, hit.zone)), end, hit.head);

                if (spec.burn > 0) g.ignite(hit.index, spec.burn);

                if (spec.pierce > 0) g.pierceOn(v.eye, dir, limit, cover_t, spec, damage, if (vehicle_hit) null else wall_hit, gun);
            } else if (vehicle_hit) {
                // Give the hull an impact without projecting a stationary mark onto scenery behind it.
                g.land(end, null, dir, gun, 1.6, limit);
            } else if (wall_hit != null) {
                if (world.breakGlass(end)) |at| {
                    g.shards.spawn(.{ .pos = at, .life = 1.4, .seed = g.rand() });
                } else {
                    g.land(end, wall_hit, dir, gun, 1.6, limit);
                }
            }
        }
    }

    fn pierceOn(g: *Game, eye: Vec3, dir: Vec3, first: f32, cover: f32, spec: weapons.Spec, damage: f32, wall: ?shared.geom.Hit, gun: u8) void {
        var at = first + 0.8;
        var left = spec.pierce;

        while (left > 0 and at < cover) : (left -= 1) {
            const from = eye.add(dir.scale(at));
            const hit = g.hitBot(from, dir, cover - at, null) orelse break;
            const reach = at + hit.t;

            g.damageBot(hit.index, weapons.zoneHit(spec, damage, reach, hit.zone, g.killHealth(hit.index, hit.zone)), eye.add(dir.scale(reach)), hit.head);
            at = reach + 0.8;
        }

        if (wall) |w| g.land(eye.add(dir.scale(cover)), w, dir, gun, 1.6, cover);
    }

    fn ignite(g: *Game, index: usize, total: f32) void {
        const rate = total / weapons.burn_time;
        var slot = &g.burns[0];

        for (&g.burns) |*b| {
            if (b.left > 0 and b.index == index) {
                b.left = weapons.burn_time;
                b.rate = @max(b.rate, rate);

                return;
            }

            if (b.left < slot.left) slot = b;
        }

        slot.* = .{ .index = @intCast(index), .left = weapons.burn_time, .rate = rate, .step = weapons.burn_step };
    }

    fn scald(g: *Game, dt: f32) void {
        for (&g.burns) |*b| {
            if (b.left <= 0) continue;

            const target = g.bots.items[b.index];

            if (!target.alive() or friendly(b.index)) {
                b.left = 0;

                continue;
            }

            b.left -= dt;
            b.step -= dt;

            if (b.step > 0) continue;

            b.step += weapons.burn_step;
            splash_hit = true;
            g.damageBot(b.index, b.rate * weapons.burn_step, target.chest(), false);
            splash_hit = false;
        }
    }

    fn tickMelee(g: *Game, dt: f32) void {
        const m = &g.melee_state;

        m.shake *= @exp(-dt * 9);
        m.cue_t = @max(0, m.cue_t - dt);

        if (weapons.isMelee(g.arsenal.spec()) and g.dead <= 0) return;

        m.* = .{ .shake = m.shake, .cue = m.cue, .cue_t = m.cue_t };
    }

    pub fn feelBlast(g: *const Game, at: Vec3, radius: f32) void {
        const to = at.sub(g.player.center());

        haptics.blast(radius, to.length(), haptics.bearing(to.x, to.z, g.yaw));
    }

    pub fn blastShake(g: *Game, at: Vec3, radius: f32) void {
        const reach = 10 + radius * 6;
        const near = math.clamp01(1 - g.player.center().distance(at) / reach);

        if (near <= 0) return;

        g.melee_state.shake = @max(g.melee_state.shake, near * near * (1.2 + radius * 0.25));
        arms.kick(@min(1.6, near * near * (0.35 + radius * 0.13)));
        driving.jolt(@min(0.7, near * near * (0.2 + radius * 0.06)));
    }

    pub fn meleeShake(g: *const Game) [2]f32 {
        const k = if (aimdebug.force_shake > 0) aimdebug.force_shake else g.melee_state.shake;

        return .{ @sin(g.time * 53) * k * 0.025, @sin(g.time * 41 + 1.3) * k * 0.025 };
    }

    pub fn confirmKill(g: *Game) void {
        g.hit_marker = 0.35;
        g.hit_kill = true;
        haptics.play(.kill, 1);
    }

    pub fn confirmHit(g: *Game) void {
        if (g.hit_kill and g.hit_marker > 0) return;

        g.hit_marker = 0.15;
        g.hit_kill = false;
    }

    pub fn meleeBlocking(g: *const Game) bool {
        return g.melee_state.block >= 0;
    }

    fn cueMelee(g: *Game, cue: Cue) void {
        g.melee_state.cue = cue;
        g.melee_state.cue_t = 0.8;
    }

    fn autoMelee(g: *Game, c: Controls) Controls {
        var out = c;
        var best: f32 = 1e9;

        for (g.bots.items) |b| {
            if (!b.alive()) continue;

            const to = b.body.pos.sub(g.player.pos);
            const d = to.flatLength();

            if (d < best) {
                best = d;
                g.yaw = std.math.atan2(to.x, to.z);
            }
        }

        const t = @mod(g.time, 7);
        const down = if (t < 2.2) @mod(t, 0.22) < 0.06 else t >= 2.6 and t < 3.6;

        out.fire_down = down;
        out.fire_pressed = down and !g.melee_auto_down;
        out.aim = t >= 4.2 and t < 6.6;
        g.melee_auto_down = down;

        return out;
    }

    fn updateMelee(g: *Game, dt: f32, c: Controls, v: View, spec: weapons.Spec, rarity: Rarity) void {
        const m = &g.melee_state;
        const weapon = g.arsenal.current().weapon;

        if (m.weapon != weapon) m.* = .{ .weapon = weapon, .shake = m.shake, .cue = m.cue, .cue_t = m.cue_t };

        m.chain = @max(0, m.chain - dt);
        m.counter = @max(0, m.counter - dt);

        if (m.lunge > 0) {
            m.lunge -= dt;
            g.player.vel.x = m.lunge_vel.x;
            g.player.vel.z = m.lunge_vel.z;
        }

        if (m.hitstop > 0) {
            m.hitstop -= dt;

            return;
        }

        if (m.stagger > 0) {
            m.stagger -= dt;
            m.block = -1;
            m.holding = false;
            m.hold = 0;

            return;
        }

        if (m.kind != .none) {
            m.t += dt;

            if (!m.struck and m.progress() >= Melee.strike_at) {
                m.struck = true;
                g.strike(v, spec, rarity);
            }

            if (m.kind == .none) return;

            if (c.fire_pressed and m.kind == .light and m.arc < 2 and m.progress() > 0.2) m.queued = true;

            if (m.t >= m.length) {
                const next = m.queued;
                const arc = m.arc;

                m.kind = .none;
                m.queued = false;
                m.chain = if (arc < 2) 0.4 else 0;

                if (next) g.startSwing(v, spec, .light, arc + 1, 0);
            }

            return;
        }

        if (c.aim) {
            m.block = if (m.block < 0) 0 else m.block + dt;
            m.holding = false;
            m.hold = 0;

            return;
        }

        m.block = -1;

        if (c.fire_down) {
            if (!m.holding) {
                if (!c.fire_pressed) return;

                m.holding = true;
                m.hold = 0;
            }

            m.hold += dt;

            return;
        }

        if (!m.holding) return;

        m.holding = false;

        if (m.hold >= Melee.heavy_after) {
            g.startSwing(v, spec, .heavy, 3, math.clamp01((m.hold - Melee.heavy_after) / (Melee.heavy_full - Melee.heavy_after)));
        } else {
            const arc: u8 = if (m.chain > 0) (m.arc + 1) % 3 else 0;

            g.startSwing(v, spec, .light, arc, 0);
        }

        m.hold = 0;
    }

    fn startSwing(g: *Game, v: View, spec: weapons.Spec, kind: Swing, arc: u8, power: f32) void {
        const m = &g.melee_state;

        m.kind = kind;
        m.arc = arc;
        m.t = 0;
        m.struck = false;
        m.queued = false;
        m.power = power;
        haptics.play(if (kind == .heavy) .swing_heavy else .swing, 1);
        m.length = switch (kind) {
            .heavy => spec.interval * 1.7,
            else => if (arc == 2) spec.interval * 1.25 else spec.interval,
        };

        g.lungeToward(v, spec, if (kind == .heavy) 1.4 + power else 1);
        g.botsReact(spec);
    }

    fn lungeToward(g: *Game, v: View, spec: weapons.Spec, strength: f32) void {
        const m = &g.melee_state;
        const flat = (Vec3{ .x = v.forward.x, .z = v.forward.z }).normalize();
        var best: ?Vec3 = null;
        var best_d: f32 = spec.range + 3.5 * strength;

        for (g.bots.items) |b| {
            if (!b.alive()) continue;

            const to = b.body.pos.sub(g.player.pos);
            const d = to.flatLength();

            if (d > best_d or d < spec.range * 0.6) continue;

            const dir = (Vec3{ .x = to.x, .z = to.z }).scale(1 / @max(d, 0.01));

            if (dir.dot(flat) < 0.82) continue;

            best_d = d;
            best = dir;
        }

        const dir = best orelse flat;
        const speed: f32 = if (best != null) std.math.clamp((best_d - spec.range * 0.55) / 0.16, 2, 11) else 3 * strength;

        m.lunge = 0.16;
        m.lunge_vel = dir.scale(speed);
    }

    fn botsReact(g: *Game, spec: weapons.Spec) void {
        for (&g.bots.items) |*b| {
            if (!b.alive() or b.swing >= 0 or b.stagger > 0) continue;

            if (!weapons.isMelee(weapons.specs[b.weapon])) continue;

            if (b.body.pos.sub(g.player.pos).flatLength() > spec.range + 2) continue;

            if (g.rand() > 0.4) continue;

            b.guard = 0;
            b.parry = g.rand() < 0.35;
        }
    }

    fn sparks(g: *Game, at: Vec3, count: u8) void {
        const size = 0.1 + @as(f32, @floatFromInt(count)) * 0.025;

        g.explosions.spawn(.{ .pos = at, .radius = size, .life = 0.16, .total = 0.16 });
    }

    fn strike(g: *Game, v: View, spec: weapons.Spec, rarity: Rarity) void {
        const m = &g.melee_state;
        const heavy = m.kind == .heavy;
        const reach = spec.range * (if (heavy) @as(f32, 1.15) else 1);
        const cone: f32 = if (heavy) 0.42 else 0.6;
        const finisher = m.arc == 2 and !heavy;
        var damage = spec.damage * weapons.rarity_damage[@backingInt(rarity)];
        var push = spec.knockback;

        if (heavy) {
            damage *= 1.6 + m.power * 0.9;
            push *= 1.6 + m.power;
        } else if (finisher) {
            damage *= 1.4;
            push *= 1.5;
        }

        if (m.counter > 0) {
            damage *= 1.5;
            m.counter = 0;
            g.cueMelee(.counter);
        }

        var hits: u8 = 0;

        for (&g.bots.items, 0..) |*b, i| {
            if (!b.alive()) continue;

            const center = b.body.pos.add(.{ .y = 1.1 });
            const to = center.sub(v.eye);
            const d = to.length();

            if (d > reach + 0.45) continue;

            const dir = to.scale(1 / @max(d, 0.01));

            if (dir.dot(v.forward) < cone) continue;

            if (movement.raycast(pieces, v.eye, dir, d - 0.4) != null) continue;

            const contact = v.eye.add(dir.scale(@max(0.3, d - 0.35)));
            const flat = (Vec3{ .x = dir.x, .z = dir.z }).normalize();
            const facing = math.flatDir(b.yaw).dot(flat.neg()) > 0.3;
            var dealt = damage;

            if (b.swing >= 0 and !b.struck and b.swing > bot_strike - 0.16 and facing) {
                g.clash(b, contact, flat);

                return;
            }

            if (b.guard >= 0 and facing) {
                if (b.parry and !heavy) {
                    m.stagger = 0.7;
                    m.kind = .none;
                    m.shake = 0.5;
                    m.hitstop = 0.07;
                    b.guard = -1;
                    b.melee_cd = 0;
                    g.sparks(contact, 6);
                    g.cueMelee(.staggered);
                    haptics.play(.blocked, 1);

                    return;
                }

                dealt *= if (heavy) @as(f32, 0.6) else 0.2;
                b.guard = -1;
                g.sparks(contact, 3);
                g.cueMelee(.blocked);
                haptics.play(.blocked, 0.75);
            }

            g.damageBot(i, dealt, contact, false);
            b.body.vel = b.body.vel.add(flat.scale(push)).add(.{ .y = 1.6 + push * 0.18 });
            b.body.grounded = false;
            b.stagger = @max(b.stagger, if (heavy) @as(f32, 0.55) else 0.22);
            b.swing = -1;
            hits += 1;
            g.sparks(contact, 2);

            if (!heavy) break;
        }

        if (hits > 0) {
            m.hitstop = if (heavy) 0.11 else 0.055;
            m.shake = @max(m.shake, if (heavy) @as(f32, 0.45) else 0.22);
            haptics.play(if (heavy) .hit_heavy else .hit_light, 1);

            return;
        }

        if (movement.raycast(pieces, v.eye, v.forward, reach)) |h| {
            g.sparks(v.eye.add(v.forward.scale(h.t)), 1);
            m.shake = @max(m.shake, 0.12);
            haptics.play(.wall_hit, 1);
        }
    }

    fn clash(g: *Game, b: *Bot, at: Vec3, flat: Vec3) void {
        const m = &g.melee_state;

        b.swing = -1;
        b.stagger = 0.35;
        b.melee_cd = 0.4;
        b.body.vel = b.body.vel.add(flat.scale(4)).add(.{ .y = 1.5 });
        g.player.vel = g.player.vel.add(flat.scale(-4));
        m.kind = .none;
        m.stagger = 0.25;
        m.hitstop = 0.09;
        m.shake = 0.5;
        g.sparks(at, 8);
        haptics.play(.clash, 1);
        g.cueMelee(.clash);
    }

    fn botMelee(g: *Game, b: *Bot, dt: f32, dist: f32, los: bool) void {
        const spec = weapons.specs[b.weapon];

        b.melee_cd -= dt;

        if (b.swing >= 0) {
            b.swing += dt;
            b.input.forward = if (dist > spec.range * 0.7) 0.6 else 0;
            b.input.right = 0;

            if (!b.struck and b.swing >= bot_strike) {
                b.struck = true;
                g.botStrike(b, spec, dist);
            }

            if (b.swing >= bot_swing) {
                b.swing = -1;
                b.melee_cd = 0.5 + g.rand() * 0.7;
            }

            return;
        }

        if (b.guard >= 0) {
            b.guard += dt;
            b.input.forward = 0;
            b.input.right *= 0.3;

            if (b.guard > 0.8) b.guard = -1;

            return;
        }

        if (!los) return;

        if (b.mind.mode != .fall_back) {
            b.input.forward = if (dist > spec.range * 0.85) 1 else if (dist < 1.9) -0.6 else 0;
            b.input.right = if (dist < 5) b.mind.strafe * 0.35 else b.mind.strafe * 0.6;
        }

        if (dist < spec.range + 0.4 and b.melee_cd <= 0 and b.seen > botReaction() and survival.mayAttack(bot_index(g, b), b.look)) {
            b.swing = 0;
            b.struck = false;
        }
    }

    fn botStrike(g: *Game, b: *Bot, spec: weapons.Spec, dist: f32) void {
        if (b.foe != you) {
            const at = g.foeAt(b.foe) orelse return;
            const reach = at.sub(b.body.eye());
            const facing = (Vec3{ .x = reach.x, .z = reach.z }).normalize();

            if (dist > spec.range + 0.5 or math.flatDir(b.yaw).dot(facing) < 0.5) return;

            g.botHurtBot(b.foe, spec.damage * botDamage(), bot_index(g, b));

            return;
        }

        const m = &g.melee_state;
        const to = g.player.center().sub(b.body.eye());
        const flat = (Vec3{ .x = to.x, .z = to.z }).normalize();

        if (g.dead > 0 or dist > spec.range + 0.5 or math.flatDir(b.yaw).dot(flat) < 0.5) return;

        const at = b.body.eye().add(to.scale(0.6));

        if (m.striking()) {
            g.clash(b, at, flat.neg());

            return;
        }

        const swatted = parry.melee(g, flat.neg());
        const guarded = m.block >= 0 and math.flatDir(g.yaw).dot(flat.neg()) > 0.4;

        if (swatted or (guarded and m.block <= Melee.parry_window)) {
            b.stagger = 1.1;
            b.swing = -1;
            b.body.vel = b.body.vel.add(flat.scale(-3));
            m.counter = 1.2;
            m.hitstop = if (swatted) shared.parry.hold_s else 0.08;
            m.shake = if (swatted) 0.1 else 0.35;

            if (!swatted) g.sparks(at, 8);

            haptics.play(.parry, 1);
            g.cueMelee(.parry);

            return;
        }

        if (guarded) {
            m.shake = 0.25;
            g.sparks(at, 4);
            g.cueMelee(.blocked);
            haptics.play(.blocked, 1);
            g.player.vel = g.player.vel.add(flat.scale(2.5));
        } else {
            g.player.vel = g.player.vel.add(flat.scale(spec.knockback * 0.8)).add(.{ .y = 1.5 + spec.knockback * 0.15 });
            g.player.grounded = false;
            m.kind = .none;
            m.stagger = @max(m.stagger, 0.2);
            m.shake = @max(m.shake, 0.3);
        }

        g.hit_by = @intCast(bot_index(g, b));
        g.hurt(spec.damage * botDamage() * (if (guarded) @as(f32, 0.15) else 1), b.body.eye());
    }

    fn melee(g: *Game, v: View, spec: weapons.Spec) void {
        const wall_hit = movement.raycast(pieces, v.eye, v.forward, spec.range);
        const limit = if (wall_hit) |h| h.t else spec.range;

        if (g.hitBot(v.eye, v.forward, limit, 0.25)) |hit| {
            haptics.play(.hit_light, 1);
            g.damageBot(hit.index, spec.damage, v.eye.add(v.forward.scale(hit.t)), false);

            return;
        }

        if (wall_hit) |h| g.impacts.spawn(.{ .pos = v.eye.add(v.forward.scale(h.t)), .life = 1.6, .seed = g.rand() });
    }

    fn throwGrenade(g: *Game, v: View, spec: weapons.Spec, lift: f32, damage_scale: f32) void {
        g.launch(.{
            .kind = .grenade,
            .pos = v.eye.add(v.forward.scale(0.4)).add(v.right.scale(0.1)),
            .vel = v.forward.scale(spec.speed).add(.{ .y = lift }).add(g.player.vel.scale(0.5)),
            .life = 2.1,
            .damage = spec.damage * damage_scale,
            .splash = spec.splash,
            .knockback = spec.knockback,
            .gravity = spec.gravity,
        });
    }

    fn killHealth(g: *const Game, index: usize, zone: weapons.Zone) f32 {
        const b = g.bots.items[index];

        if (robots.kindOf(b.look)) |kind| if (robots.of(kind).sturdy) return 0;

        if (!b.remote) return b.hp;

        if (zone == .head) return @min(b.hp, 400);

        return @min(@max(b.hp, b.max_hp), 400);
    }

    const SightHit = struct { distance: f32, enemy: bool = false };

    fn sightHit(g: *const Game, origin: Vec3, forward: Vec3, range: f32, aircraft: bool) SightHit {
        const wall = movement.raycast(pieces, origin, forward, range);
        const wall_t = if (wall) |h| h.t else range;
        const car = driving.hitVehicle(g, origin, forward, wall_t);
        const car_t = if (car) |h| h.t else wall_t;
        const craft = if (aircraft) air.hitCraft(origin, forward, car_t, air.seat) else null;
        const limit = if (craft) |h| h.t else car_t;

        if (g.hitBot(origin, forward, limit, null)) |hit| return .{ .distance = hit.t, .enemy = true };

        return .{ .distance = limit };
    }

    pub fn enemyInSights(g: *const Game, v: View) bool {
        const spec = g.arsenal.spec();

        if (g.dead > 0 or spec.fire == .melee or spec.range <= 0) return false;

        const sight = v.shoulder_sight orelse {
            const forward = if (v.hasSteadyAim()) v.steady else v.forward;

            return g.sightHit(v.eye, forward, spec.range, false).enemy;
        };
        if (!sight.enemy) return false;

        const forward = thirdcam.aimFromEye(v.shoulder, v.forward, sight.distance) orelse return false;

        return g.sightHit(v.eye, forward, spec.range, true).enemy;
    }

    pub fn renderView(g: *const Game) View {
        var v = g.view();
        const spec = g.arsenal.spec();
        if (v.shoulder_distance > 0 and g.dead <= 0 and spec.fire != .grenade and spec.fire != .melee and spec.range > 0) {
            v.shoulder_sight = g.sightHit(v.eye.add(v.shoulder), v.forward, spec.range, true);
        }

        return v;
    }

    fn hitBot(g: *const Game, origin: Vec3, dir: Vec3, limit: f32, pad: ?f32) ?BotHit {
        const extra = pad orelse 0;
        var best: ?BotHit = null;
        var reach = limit;

        for (g.bots.items, 0..) |b, i| {
            if (!b.alive() or friendly(i)) continue;

            const base = b.body.pos;
            const Part = struct { y: f32, r: f32, zone: weapons.Zone, ahead: f32 = 0 };
            const frame: robots.Spec = if (robots.kindOf(b.look)) |kind| robots.of(kind) else .{};
            const parts: [3]Part = if (b.body.low) .{
                .{ .y = 0.3, .r = 0.3, .zone = .legs },
                .{ .y = 0.75, .r = 0.34, .zone = .torso },
                .{ .y = 1.2, .r = 0.2, .zone = .head },
            } else .{
                .{ .y = frame.legs.y, .r = frame.legs.r, .zone = .legs },
                .{ .y = frame.torso.y, .r = frame.torso.r, .zone = .torso },
                .{ .y = frame.top.y, .r = frame.top.r, .zone = .head, .ahead = frame.top.ahead },
            };

            for (parts) |part| {
                const t = geom.raySphere(origin, dir, reach, base.add(.{ .y = part.y }).add(math.flatDir(b.yaw).scale(part.ahead)), part.r + extra) orelse continue;

                reach = t;
                best = .{ .index = i, .t = t, .head = part.zone == .head, .zone = part.zone };
            }
        }

        return best;
    }

    fn markHit(g: *Game, index: usize, amount: f32, at: Vec3) void {
        g.bots.items[index].flash = 0.12;
        g.hit_marker = 0.15;
        g.hit_kill = false;
        if (amount < 1e4) g.popups.spawn(.{ .pos = at.add(.{ .y = 0.3 }), .value = @intFromFloat(@max(1, @round(amount))), .life = 0.8 });
    }

    fn armoured(g: *const Game, b: Bot, amount: f32, head: bool) f32 {
        const kind = robots.kindOf(b.look) orelse return amount;

        if (head and !robots.of(kind).sturdy) return amount;

        return robots.soak(kind, amount, g.player.pos, b.body.pos, b.yaw, head, splash_hit);
    }

    pub fn damageBot(g: *Game, index: usize, amount: f32, at: Vec3, head: bool) void {
        const b = &g.bots.items[index];

        if (!b.alive() or points.safe(index)) return;

        if (friendly(index)) {
            if (amount < 1e5) return;

            b.hp = 0;
            b.dead = 0;
            b.anim = 0;
            b.deaths +|= 1;

            return;
        }

        if (b.remote) {
            if (net_hit) |send| send(index, amount, at, head, splash_hit);

            const felt = g.armoured(b.*, amount, head);

            robofx.struck(b.*, index, at, felt / @max(1, amount));
            g.markHit(index, felt, at);

            return;
        }

        const amount_felt = g.armoured(b.*, amount, head);
        const before = b.hp;

        robofx.struck(b.*, index, at, amount_felt / @max(1, amount));
        b.hp -= battle.soak(index, amount_felt);

        if (robots.kindOf(b.look)) |kind| if (survival.active()) {
            if (robots.broke(before, b.hp, b.max_hp)) {
                b.stagger = robots.of(kind).stagger;
                survival.run.attackers.cancel(index, b.stagger + 0.4);
            }

            if (b.hp <= 0) survival.run.attackers.cancel(index, 0);
        };
        b.seen = @max(b.seen, botReaction());
        b.attacker = you;
        b.hurt_t = 0;
        g.markHit(index, amount_felt, at);

        if (b.hp > 0) return;

        b.dead = 0;
        b.anim = 0;
        b.deaths +|= 1;
        g.kills += 1;
        g.hit_kill = true;
        haptics.play(.kill, 1);

        if (g.match_phase == .live) {
            killed(you, @intCast(index));
            g.scoreKill(you, @intCast(index));
        }
    }

    pub fn hurt(g: *Game, amount: f32, from: Vec3) void {
        if (g.dead > 0) return;

        const to = from.sub(g.player.center());

        if (driving.absorb(g, amount, from)) return;

        if (god_mode or online or points.safe(you) or battle.protected(you)) return;

        battle.struck(g.hit_by);
        g.hp -= battle.soak(you, amount);
        g.since_hurt = 0;
        g.hurt_flash = 0.45;
        g.hurt_dir = std.math.atan2(to.x, to.z) - g.yaw;
        haptics.hurt(amount, haptics.bearing(to.x, to.z, g.yaw));

        if (g.hp > 0) return;

        haptics.play(.death, 1);
        g.hp = 0;
        g.dead = if (points.playing(g)) points.wait() else respawn_time;
        g.banner = g.dead;
        g.banner_kind = .erased;

        if (g.match_phase == .live) {
            g.deaths +|= 1;

            if (g.hit_by < g.bots.items.len) {
                g.bots.items[g.hit_by].kills +|= 1;
                killed(g.hit_by, you);
                g.scoreKill(g.hit_by, you);
            } else {
                killed(nobody, you);
            }
        }

        g.hit_by = nobody;

        if (survival.active() and g.match_phase == .live) {
            survival.lose(g);
            g.banner = 0;
            g.match_phase = .results;
            g.match_left = shared.net.results_s;
            g.match_sync = 0;
        }

        if (driving.passenger()) driving.exit(g);

        if (arms.riding()) arms.exit(g);
    }

    pub fn explode(g: *Game, at: Vec3, radius: f32, damage: f32, knockback: f32) void {
        g.detonate(at, radius, damage, knockback, false);
    }

    fn detonate(g: *Game, at: Vec3, radius: f32, damage: f32, knockback: f32, frag: bool) void {
        g.explosions.spawn(.{ .pos = at, .radius = radius, .life = 1.8, .total = 1.8, .frag = frag });
        g.scorch(at, radius, energy.bullet);
        g.explodeAround(at, radius, damage, knockback, .{});
    }

    pub fn laserBlast(g: *Game, gun: u8, at: Vec3, from: Vec3) void {
        if (atBorder(at)) return;

        const spec = weapons.specs[gun];
        const total = energy.blast_life;

        g.explosions.spawn(.{ .pos = at, .radius = spec.splash, .life = total + energy.delay(gun, from.distance(at)), .total = total, .gun = gun });
        g.scorch(at, spec.splash, gun);
    }

    pub fn land(g: *Game, hit: Vec3, wall: ?shared.geom.Hit, way: Vec3, gun: u8, life: f32, len: f32) void {
        const seed = g.rand();
        var at = hit;
        var normal: Vec3 = .{};
        var marked = false;
        var material: surface.Material = .concrete;

        if (wall) |w| {
            normal = w.normal;

            if (shown(hit.sub(way.scale(len)), way, len, 250, if (w.skin == .open) null else .{ .t = len, .normal = w.normal })) |spot| {
                at = hit.add(way.scale(spot.t - len));
                normal = spot.normal;
                if (energy.of(gun) == null) material = spot.material orelse surface.structureMaterial(at, normal);
                marked = true;
            }
        }

        g.impacts.spawn(.{ .pos = at, .life = energy.markLife(gun, life, len), .material = material, .initial_life = life, .seed = seed, .gun = gun, .normal = normal });

        if (marked) g.brand(.{ .pos = at, .normal = normal, .size = markSize(gun), .material = material, .life = mark_stay + energy.delay(gun, len), .total = mark_stay, .seed = seed, .gun = gun });
    }

    fn shown(from: Vec3, way: Vec3, solid: f32, reach: f32, wall: ?surface.Spot) ?surface.Spot {
        const back = @max(0, solid - 0.1);
        const start = from.add(way.scale(back));
        const deep = if (shared.terrain.raycast(start, way, reach - back)) |t| back + t else null;
        const ground = if (deep) |t| (if (outside(from.add(way.scale(t)))) null else deep) else null;
        const seen = if (surface.ready()) surface.trace(from, way, ground orelse reach) else if (atBorder(from.add(way.scale(solid)))) null else wall;

        if (seen) |spot| if (ground == null or spot.t <= ground.? + 0.02) return spot;

        const t = ground orelse return null;
        const at = from.add(way.scale(t));

        return .{ .t = t, .normal = shared.terrain.normal(at.x, at.z), .material = .concrete };
    }

    pub fn brand(g: *Game, mark: Mark) void {
        if (submerged(mark.pos) or mark.pos.distance(g.player.eye()) > 95) return;

        var made = mark;

        if (made.big and g.merged(mark)) return;

        if (made.big) made.raw = true else made.settle(&patch);

        g.marks.spawn(made);
    }

    fn merged(g: *Game, mark: Mark) bool {
        var oldest: ?*Mark = null;
        var near: usize = 0;

        for (&g.marks.items) |*m| {
            if (!m.active or !m.big or m.normal.dot(mark.normal) < 0.9) continue;

            const off = mark.pos.sub(m.pos);
            const size = @min(m.size, mark.size);

            if (@abs(off.dot(m.normal)) > 0.4 or off.length() > size * 0.6) continue;

            if (off.length() < size * 0.3) {
                if (m.size < mark.size * 0.9) {
                    m.active = false;

                    continue;
                }

                m.life = mark.life;
                m.total = mark.total;
                m.gun = mark.gun;

                return true;
            }

            near += 1;

            if (oldest == null or m.life < oldest.?.life) oldest = m;
        }

        if (near > 2) oldest.?.active = false;

        return false;
    }

    pub fn ageMarks(g: *Game, dt: f32) void {
        var free = true;

        g.marks.age(dt);

        for (&g.marks.items) |*m| {
            if (!m.active or !m.raw or !free) continue;

            if (m.char()) m.raw = false;

            free = false;
        }
    }

    fn outside(at: Vec3) bool {
        return @max(@abs(at.x), @abs(at.z)) > shared.terrain.half;
    }

    fn atBorder(at: Vec3) bool {
        return @max(@abs(at.x), @abs(at.z)) > shared.terrain.half - 0.3;
    }

    fn submerged(at: Vec3) bool {
        const level = shared.terrain.waterSurface(at.x, at.z) orelse return false;

        return at.y <= level + 0.03;
    }

    pub fn scorch(g: *Game, at: Vec3, radius: f32, gun: u8) void {
        const probes = [_]Vec3{ math.up.neg(), .{ .x = 1 }, .{ .x = -1 }, .{ .z = 1 }, .{ .z = -1 }, math.up };
        const back: f32 = 0.4;
        const reach = back + @max(0.7, radius * 0.45);
        var made: [probes.len]Mark = undefined;
        var count: usize = 0;

        probing: for (probes) |way| {
            var from = at.sub(way.scale(back));
            var line = way;
            const wall: ?surface.Spot = if (surface.ready()) null else if (movement.raycast(pieces, from, way, reach)) |w| (if (w.skin == .open) null else .{ .t = w.t, .normal = w.normal }) else null;
            var spot = shown(from, way, 0, reach, wall) orelse continue;

            if (spot.t <= 0 or spot.normal.dot(way) > -0.3) continue;

            if (surface.ready() and spot.normal.dot(way) > -0.97) {
                const inward = spot.normal.neg();
                const start = at.sub(inward.scale(back));

                if (shown(start, inward, 0, reach, null)) |nearer| if (nearer.t > 0 and nearer.normal.dot(spot.normal) > 0.6) {
                    from = start;
                    line = inward;
                    spot = nearer;
                };
            }

            const mark: Mark = .{ .pos = from.add(line.scale(spot.t)), .normal = spot.normal, .size = @min(radius * 1.15, @as(f32, if (spot.normal.y > 0.6) 9 else 3.4)), .life = mark_stay, .total = mark_stay, .seed = g.rand(), .gun = gun, .big = true };

            for (made[0..count]) |m| {
                if (m.normal.dot(mark.normal) > 0.8 and @abs(m.pos.sub(mark.pos).dot(mark.normal)) < 0.4) continue :probing;
            }

            made[count] = mark;
            count += 1;
            g.brand(mark);
        }
    }

    pub fn landsAt(g: *const Game, shooter: usize, from: Vec3, way: Vec3, reach: f32, solid: bool) ?f32 {
        var best = reach;
        var landed = solid;

        for (g.bots.items, 0..) |b, i| {
            if (i == shooter or !b.alive() or !hostileSlot(shooter, i)) continue;

            best = geom.raySphere(from, way, best, b.body.center(), 0.6) orelse continue;
            landed = true;
        }

        if (g.dead <= 0 and hostileToPlayer(shooter)) if (geom.raySphere(from, way, best, g.player.center(), 0.6)) |t| {
            best = t;
            landed = true;
        };

        return if (landed) best else null;
    }

    pub fn laserVisual(g: *Game, shooter: usize, gun: u8, at: Vec3, from: Vec3) void {
        if (atBorder(at)) return;

        const spec = weapons.specs[gun];

        g.laserBlast(gun, at, from);
        g.blastShake(at, spec.splash);
        g.feelBlast(at, spec.splash);

        if (g.dead > 0 or !hostileToPlayer(shooter)) return;

        driving.splash(g, at, spec.splash, spec.blast * (if (g.bots.items[shooter].human) @as(f32, 1) else weapons.bot_blast));

        if (driving.driving() or air.flying()) return;

        g.shove(at, spec.splash, spec.knockback);
    }

    fn shove(g: *Game, at: Vec3, radius: f32, knockback: f32) void {
        const center = g.player.center();
        const f = weapons.splashFalloff(center.distance(at), radius);

        if (f <= 0) return;

        var dir = center.sub(at).normalize();

        if (dir.length() < 0.5) dir = math.up;

        movement.launch(&g.player, dir.scale(knockback * f * 1.15).add(.{ .y = knockback * f * 0.55 }));
    }

    fn laserBurst(g: *Game, gun: u8, at: Vec3, from: Vec3, power: f32, struck: Struck) void {
        const spec = weapons.specs[gun];

        if (spec.blast <= 0 or atBorder(at)) return;

        g.laserBlast(gun, at, from);
        g.explodeAround(at, spec.splash, spec.blast * power, spec.knockback, .{ .slot = struck.slot, .jet = struck.jet, .beam = true });
    }

    fn explodeAround(g: *Game, at: Vec3, radius: f32, damage: f32, knockback: f32, struck: Struck) void {
        const bots_beam = struck.beam and g.blast_by != local_owner;
        const harmless = bots_beam and !hostileToPlayer(g.blast_by);

        if (!harmless) {
            driving.splash(g, at, radius, damage);

            if (!struck.jet) air.splash(g, at, radius, damage);
        }

        g.feelBlast(at, radius);
        g.blastShake(at, radius);

        for (g.bots.items, 0..) |d, i| {
            if (!d.alive() or struck.slot == @as(u8, @intCast(i)) or arms.carries(i)) continue;

            const f = weapons.splashFalloff(d.chest().distance(at), radius + 0.5);

            splash_hit = true;

            if (f > 0) if (g.blast_by == local_owner) g.damageBot(i, damage * f, d.chest(), false) else if (hostileSlot(g.blast_by, i)) g.botHurtBot(i, damage * f, g.blast_by);

            splash_hit = false;
        }

        if (g.dead > 0 or arms.riding()) return;

        const center = g.player.center();
        const f = weapons.splashFalloff(center.distance(at), radius);

        if (f <= 0 or harmless) return;

        var dir = center.sub(at).normalize();

        if (bots_beam and dir.length() > 0.5 and movement.raycast(pieces, at, dir, center.distance(at)) != null) return;
        if (dir.length() < 0.5) dir = math.up;

        movement.launch(&g.player, dir.scale(knockback * f * 1.15).add(.{ .y = knockback * f * 0.55 }));

        if (g.blast_by == local_owner) return g.hurt(damage * f * 0.12, at);

        if (struck.slot == you or !hostileToPlayer(g.blast_by)) return;

        g.hit_by = g.blast_by;
        g.hurt(damage * f * botDamage(), at);
    }

    fn burst(g: *Game, p: Projectile, at: Vec3) void {
        g.blast_by = p.owner;
        hit_shot = if (p.remote()) 0 else p.net_id;
        g.detonate(at, p.splash, p.damage, p.knockback, p.kind == .grenade);
        hit_shot = 0;
        g.blast_by = local_owner;
    }

    fn edgeAhead(pos: Vec3, input: movement.Input) bool {
        return shared.botmind.edgeAhead(pieces, pos, input);
    }

    fn updateFireball(g: *Game, dt: f32, c: Controls, v: View) void {
        g.fire_cd = @max(0, g.fire_cd - dt);

        if (g.fire_charges < fire_max) g.fire_charges = @min(fire_max, g.fire_charges + dt / fire_recharge);

        if (c.fireball and lockedWeapon() == null and g.fire_charges >= 1 and g.fire_cd <= 0) {
            g.fire_held = true;
            g.fire_hold = @min(fire_charge_time, g.fire_hold + dt);

            return;
        }

        if (!g.fire_held) return;

        const power = g.fire_hold / fire_charge_time;

        g.fire_held = false;
        g.fire_hold = 0;
        g.fire_charges -= 1;
        g.fire_cd = 0.18;
        g.launch(.{
            .kind = .fireball,
            .pos = v.eye.add(v.forward.scale(0.45)),
            .vel = v.forward.scale(fire_speed).add(g.player.vel.scale(0.35)),
            .life = 2.5,
            .gravity = 3,
            .splash = fire_radius * (1 + 0.45 * power),
            .knockback = fire_push * (1 + 0.5 * power),
            .heading = v.forward,
        });
        haptics.play(.fireball, 0.5 + 0.5 * power);
    }

    fn fireballBlast(g: *Game, at: Vec3, radius: f32, push: f32) void {
        g.explosions.spawn(.{ .pos = at, .radius = radius, .life = 2.0, .total = 2.0, .fire = true });
        g.scorch(at, radius, energy.bullet);
        g.blastShake(at, radius);
        g.feelBlast(at, radius);

        for (&g.bots.items, 0..) |*d, i| {
            if (!d.alive()) continue;

            const f = fireFalloff(d.body.center().distance(at), radius);

            if (f <= 0) continue;

            fling(&d.body, d.body.center().sub(at), push * 1.15 * f);
            g.damageBot(i, 12 * f, d.chest(), false);
        }

        if (g.dead > 0) return;

        const f = fireFalloff(g.player.center().distance(at), radius);

        if (f <= 0) return;

        fling(&g.player, g.player.center().sub(at), push * f);
        g.hurt(4 * f, at);
    }

    fn fireFalloff(dist: f32, radius: f32) f32 {
        if (dist >= radius) return 0;

        return @sqrt(1 - dist / radius);
    }

    fn fling(body: *movement.Player, away: Vec3, strength: f32) void {
        var dir = away.normalize();

        if (away.length() < 0.2) dir = math.up;

        const impulse = dir.scale(strength).add(.{ .y = strength * 0.22 });

        if (impulse.y > 0) body.vel.y = @max(body.vel.y, 0);

        movement.launch(body, impulse);
    }

    fn updateProjectiles(g: *Game, dt: f32) void {
        for (&g.projectiles.items) |*p| {
            if (!p.active) continue;

            if (p.ball) {
                tennis.fly(g, p, dt);

                continue;
            }

            parry.meet(g, p, dt);

            if (p.remote() and !p.live) {
                g.ghost(p, dt);

                continue;
            }

            p.life -= dt;
            p.spin += dt * 12;

            if (p.life <= 0) {
                p.active = false;

                if (p.kind == .grenade) {
                    announce(p.*, p.pos);
                    g.burst(p.*, p.pos);
                }

                if (p.kind == .fireball) {
                    announce(p.*, p.pos);
                    g.fireballBlast(p.pos, p.splash, p.knockback);
                }

                if (p.kind == .gun) g.landGun(p.*, p.pos);

                continue;
            }

            rocketMotor(p, dt);
            p.vel.y -= p.gravity * dt;

            const travel = p.vel.scale(dt);
            const len = travel.length();

            if (len < 1e-6) continue;

            const dir = travel.scale(1 / len);
            const wall = arms.block(p.pos, dir, len, air.block(p.pos, dir, len, movement.raycast(pieces, p.pos, dir, len)));
            var limit = if (wall) |h| h.t else len;
            var struck: ?usize = null;

            if (p.kind != .orb) {
                if (if (p.remote()) parry.touched(g, p.*, dir, limit) else g.hitBot(p.pos, dir, limit, if (p.kind == .fireball) 0.25 else 0.05)) |hit| {
                    limit = hit.t;
                    struck = hit.index;
                }
            }

            if (p.kind == .gun) {
                if (struck) |i| if (p.damage > 0) {
                    hit_soft = true;
                    g.damageBot(i, p.damage, p.pos.add(dir.scale(limit)), false);
                    hit_soft = false;
                    p.vel = p.vel.scale(-0.2);
                    p.damage = 0;
                };

                if (wall) |h| {
                    const at = p.pos.add(dir.scale(@max(0, h.t - 0.02))).add(h.normal.scale(0.12));

                    if (h.normal.y > 0.6) {
                        p.active = false;
                        g.landGun(p.*, at);
                    } else {
                        p.pos = at;
                        p.vel = p.vel.sub(h.normal.scale(p.vel.dot(h.normal) * 1.25)).scale(0.3);
                        p.damage = 0;
                    }

                    continue;
                }

                p.pos = p.pos.add(travel);

                continue;
            }

            switch (p.kind) {
                .gun => {},
                .fireball => {
                    if (wall != null or struck != null) {
                        const at = p.pos.add(dir.scale(@max(0, limit - 0.1)));

                        p.active = false;
                        announce(p.*, at);
                        g.fireballBlast(at, p.splash, p.knockback);

                        continue;
                    }

                    p.pos = p.pos.add(travel);
                },
                .rocket => {
                    if (wall != null or struck != null) {
                        const at = p.pos.add(dir.scale(@max(0, limit - 0.15)));

                        p.active = false;
                        g.smokeTrail(p, at, dt, true);
                        announce(p.*, at);
                        g.burst(p.*, at);

                        continue;
                    }

                    p.pos = p.pos.add(travel);
                    p.heading = dir;
                    g.smokeTrail(p, p.shown(), dt, false);
                },
                .grenade => {
                    if (struck != null) {
                        const at = p.pos.add(dir.scale(limit));

                        p.active = false;
                        announce(p.*, at);
                        g.burst(p.*, at);

                        continue;
                    }

                    if (wall) |h| {
                        const vn = p.vel.dot(h.normal);

                        p.pos = p.pos.add(dir.scale(@max(0, h.t - 0.02))).add(h.normal.scale(0.12));
                        p.vel = p.vel.sub(h.normal.scale(vn * 1.55)).scale(0.62);
                    } else {
                        p.pos = p.pos.add(travel);
                    }
                },
                .orb => {
                    if (g.dead <= 0) {
                        const center = g.player.center();
                        const along = std.math.clamp(center.sub(p.pos).dot(dir), 0, limit);
                        const closest = p.pos.add(dir.scale(along));

                        if (closest.distance(center) < 0.75) {
                            p.active = false;
                            g.hurt(p.damage, p.pos);

                            continue;
                        }
                    }

                    if (wall != null) {
                        p.active = false;
                        g.impacts.spawn(.{ .pos = p.pos.add(dir.scale(limit)), .life = 1, .seed = g.rand() });

                        continue;
                    }

                    p.pos = p.pos.add(travel);
                },
            }
        }
    }

    fn landGun(g: *Game, p: Projectile, at: Vec3) void {
        const item = p.item orelse return;
        const floor = movement.raycast(pieces, at.add(.{ .y = 0.1 }), .{ .y = -1 }, 60) orelse return;

        g.drops.spawn(.{ .held = item, .pos = at.add(.{ .y = 0.6 - floor.t }), .life = 40, .phase = g.rand() * tau });
    }

    pub fn launch(g: *Game, p: Projectile) void {
        var shot = p;

        if (online and Projectile.synced(shot.kind)) {
            shot.net_id = shotId();

            if (net_fire) |send| send(shot);
        }

        g.projectiles.spawn(shot);
    }

    fn announce(p: Projectile, at: Vec3) void {
        if (!online or p.net_id == 0 or p.remote()) return;

        if (net_boom) |send| send(p, at);
    }

    fn markBlast(owner: u8, id: u16) void {
        blasted[blasted_at] = .{ .owner = owner, .id = id };
        blasted_at = (blasted_at + 1) % blasted.len;
    }

    fn wasBlasted(owner: u8, id: u16) bool {
        for (blasted) |b| {
            if (b.owner == owner and b.id == id) return true;
        }

        return false;
    }

    fn follow(g: *Game, p: Projectile, ticks: u8) void {
        var shot = p;

        shot.active = true;

        for (0..ticks) |_| {
            if (!shot.active) return;

            g.ghost(&shot, movement.dt);
            shot.lived += movement.dt;
            shot.leg += movement.dt;
        }

        if (shot.active) g.projectiles.spawn(shot);
    }

    pub fn remoteBack(g: *Game, p: Projectile, from: u8, old: u16, ticks: u8) void {
        if (!wasBlasted(from, old)) markBlast(from, old);

        if (!wasBlasted(p.owner, p.net_id)) g.follow(p, ticks);
    }

    pub fn resumeShot(g: *Game, p: Projectile, seconds: f32) void {
        if (p.remote()) return g.follow(p, @intFromFloat(std.math.clamp(seconds / movement.dt, 0, 60)));

        g.projectiles.spawn(p);
    }

    pub fn wonClash(g: *Game) void {
        g.melee_state.counter = 1.2;
        g.melee_state.shake = 0.1;
        haptics.play(.parry, 1);
        g.cueMelee(.parry);
    }

    pub fn lostClash(g: *Game) void {
        const m = &g.melee_state;

        m.stagger = 0.7;
        m.kind = .none;
        m.shake = 0.5;
        g.cueMelee(.staggered);
        haptics.play(.blocked, 1);
    }

    pub fn remoteFire(g: *Game, p: Projectile, ticks: u8) void {
        if (!p.remote() or wasBlasted(p.owner, p.net_id)) return;

        g.follow(p, ticks);

        if (p.kind == .rocket) g.backblast(p.pos.sub(p.heading.scale(0.9)), p.pos.add(p.heading.scale(0.4)), p.heading);
    }

    pub fn remoteBoom(g: *Game, owner: u8, id: u16, kind: ProjectileKind, at: Vec3, radius: f32, damage: f32, knockback: f32) void {
        if (wasBlasted(owner, id)) return;

        markBlast(owner, id);

        for (&g.projectiles.items) |*p| {
            if (!p.active or p.owner != owner or p.net_id != id) continue;

            const speed = @max(p.vel.length(), 1);
            const eta = p.pos.distance(at) / speed;

            if (eta < 2.5) {
                p.boom = at;
                p.life = @min(p.life, eta);

                return;
            }

            p.active = false;
        }

        g.blastVisual(kind, at, radius, damage, knockback);
    }

    fn ghost(g: *Game, p: *Projectile, dt: f32) void {
        p.life -= dt;
        p.spin += dt * 12;

        if (p.life <= 0) {
            p.active = false;

            if (p.boom) |at| {
                if (p.kind == .rocket) g.smokeTrail(p, at, dt, true);

                g.ghostBlast(p.*, at);
            } else if (p.kind != .rocket) g.ghostBlast(p.*, p.pos);

            return;
        }

        rocketMotor(p, dt);
        p.vel.y -= p.gravity * dt;

        const travel = p.vel.scale(dt);
        const len = travel.length();

        if (len < 1e-6) return;

        const dir = travel.scale(1 / len);
        const wall = arms.block(p.pos, dir, len, air.block(p.pos, dir, len, movement.raycast(pieces, p.pos, dir, len)));
        var limit = if (wall) |h| h.t else len;
        var struck = false;

        for (g.bots.items, 0..) |b, i| {
            if (i == p.owner or !b.alive() or b.riding) continue;

            const t = geom.raySphere(p.pos, dir, limit, b.chest(), 0.6) orelse continue;

            limit = t;
            struck = true;
        }

        if (g.dead <= 0) {
            const reach: f32 = if (driving.driving() or air.flying()) 1.6 else 0.6;

            if (geom.raySphere(p.pos, dir, limit, g.player.center(), reach)) |t| {
                limit = t;
                struck = true;
            }
        }

        if (driving.hitVehicle(g, p.pos, dir, limit)) |h| {
            const seat = if (p.owner < g.bots.items.len) g.bots.items[p.owner].seat else null;
            const own = if (seat) |k| k == h.index else false;

            if (!own) {
                limit = h.t;
                struck = true;
            }
        }

        if (p.kind == .rocket) p.heading = dir;

        if (p.kind == .grenade and !struck) {
            if (wall) |h| {
                const vn = p.vel.dot(h.normal);

                p.pos = p.pos.add(dir.scale(@max(0, h.t - 0.02))).add(h.normal.scale(0.12));
                p.vel = p.vel.sub(h.normal.scale(vn * 1.55)).scale(0.62);
            } else {
                p.pos = p.pos.add(travel);
            }

            return;
        }

        if (wall != null or struck) {
            const at = p.pos.add(dir.scale(@max(0, limit - 0.15)));

            p.active = false;

            if (p.kind == .rocket) g.smokeTrail(p, at, dt, true);

            g.ghostBlast(p.*, at);

            return;
        }

        p.pos = p.pos.add(travel);

        if (p.kind == .rocket) g.smokeTrail(p, p.shown(), dt, false);
    }

    fn rocketMotor(p: *Projectile, dt: f32) void {
        if (!p.burning()) return;

        const speed = p.vel.length();

        if (speed >= rocket_top or speed < 1e-3) return;

        p.vel = p.vel.scale(@min(rocket_top, speed + rocket_thrust * dt) / speed);
    }

    fn smokeTrail(g: *Game, p: *Projectile, to: Vec3, dt: f32, last: bool) void {
        p.trail_t += dt;

        const from = p.trail orelse {
            p.trail = to;
            p.trail_t = 0;

            return;
        };

        if (!last and p.trail_t < trail_gap) return;

        g.trails.spawn(.{ .a = from, .b = to, .life = trail_life, .total = trail_life, .gap = p.trail_t, .seed = g.rand() });
        p.trail = to;
        p.trail_t = 0;
    }

    pub fn backblast(g: *Game, rear: Vec3, front: Vec3, heading: Vec3) void {
        for (0..10) |i| {
            const fi: f32 = @floatFromInt(i);
            const jitter: Vec3 = .{ .x = g.rand() - 0.5, .y = (g.rand() - 0.35) * 0.6, .z = g.rand() - 0.5 };
            const life = 1.3 + g.rand() * 0.9;

            g.puffs.spawn(.{
                .pos = rear.sub(heading.scale(fi * 0.1)),
                .vel = heading.scale(-(4 + g.rand() * 10)).add(jitter.scale(5)),
                .life = life,
                .total = life,
                .size = 0.9 + g.rand() * 0.4,
                .grow = 2.6 + g.rand() * 1.2,
                .shade = 60 + g.rand() * 30,
                .drag = 3.2,
                .rise = 0.35,
            });
        }

        g.puffs.spawn(.{ .pos = rear, .vel = heading.scale(-5), .life = 0.13, .total = 0.13, .size = 0.6, .grow = 7, .drag = 6, .hot = true });

        for (0..4) |_| {
            const life = 0.9 + g.rand() * 0.4;

            g.puffs.spawn(.{
                .pos = front.add(heading.scale(g.rand() * 0.3)),
                .vel = heading.scale(1 + g.rand() * 2).add(.{ .x = (g.rand() - 0.5) * 0.6, .y = 0.4 + g.rand() * 0.4, .z = (g.rand() - 0.5) * 0.6 }),
                .life = life,
                .total = life,
                .size = 0.3,
                .grow = 1.4 + g.rand() * 0.6,
                .shade = 80 + g.rand() * 25,
                .drag = 2.2,
                .rise = 0.4,
            });
        }

        const across = heading.cross(math.up).normalize();

        for (0..2) |i| {
            const side: f32 = if (i % 2 == 0) 1 else -1;
            const life = 1.1 + g.rand() * 0.6;

            g.puffs.spawn(.{
                .pos = rear.add(heading.scale(0.4)),
                .vel = across.scale(side * (3 + g.rand() * 3)).add(heading.scale(g.rand() * 2)).add(.{ .y = 0.3 }),
                .life = life,
                .total = life,
                .size = 0.5,
                .grow = 1.4,
                .shade = 68 + g.rand() * 26,
                .drag = 3,
                .rise = 0.3,
            });
        }

        for (0..10) |_| {
            const jitter: Vec3 = .{ .x = g.rand() - 0.5, .y = g.rand() - 0.4, .z = g.rand() - 0.5 };
            const life = 0.75 + g.rand() * 0.25;

            g.puffs.spawn(.{
                .pos = front.add(heading.scale(1.2 + g.rand() * 1.4)).add(jitter.scale(0.5)),
                .vel = heading.scale(1.5 + g.rand() * 3).add(jitter.scale(2.4)),
                .life = life,
                .total = life,
                .size = 2 + g.rand() * 0.6,
                .grow = 3.4 + g.rand() * 1,
                .shade = 55 + g.rand() * 25,
                .drag = 2.5,
                .rise = 0.25,
            });
        }
    }

    fn ghostBlast(g: *Game, p: Projectile, at: Vec3) void {
        markBlast(p.owner, p.net_id);
        g.blastVisual(p.kind, at, p.splash, p.damage, p.knockback);
    }

    pub fn blastVisual(g: *Game, kind: ProjectileKind, at: Vec3, radius: f32, damage: f32, knockback: f32) void {
        const fire = kind == .fireball;
        const life: f32 = if (fire) 2.0 else 1.8;

        g.explosions.spawn(.{ .pos = at, .radius = radius, .life = life, .total = life, .fire = fire, .frag = kind == .grenade });
        g.scorch(at, radius, energy.bullet);
        g.blastShake(at, radius);
        g.feelBlast(at, radius);

        if (!fire) driving.splash(g, at, radius, damage);

        if (g.dead > 0 or driving.driving() or air.flying()) return;

        const center = g.player.center();

        if (fire) {
            const f = fireFalloff(center.distance(at), radius);

            if (f > 0) fling(&g.player, center.sub(at), knockback * f);

            return;
        }

        g.shove(at, radius, knockback);
    }

    pub fn botWeapon(g: *Game) u8 {
        var attempt: u32 = 0;

        if (lockedWeapon()) |gun| return gun;

        if (bot_rockets) return comptime weapons.indexOf("Bazooka");

        if (g.rand() < melee_bot_share) return weapons.swords[g.prng.random().uintLessThan(usize, weapons.swords.len)];

        if (g.rand() < farsight_bot_share) return comptime weapons.indexOf("Farsight");

        while (attempt < 40) : (attempt += 1) {
            const pick = g.prng.random().uintLessThan(u8, weapons.count);
            const spec = weapons.specs[pick];

            if (spec.fire != .hitscan or spec.spinup > 0) continue;

            switch (spec.class) {
                .pistol, .smg, .rifle, .shotgun, .dmr, .lmg => return pick,
                else => {},
            }
        }

        return comptime weapons.indexOf("Liner");
    }

    fn routeOf(b: *Bot, i: usize, field: ?*shared.nav.Field) ?Vec3 {
        const f = field orelse {
            b.way = null;

            return null;
        };
        const due = if (b.way) |w| w.sub(b.body.pos).flatLength() < 0.7 or nav_frame -% b.way_at > 24 else (nav_frame +% i) % 4 == 0;

        if (due or b.way_key != @intFromPtr(f)) {
            b.way = f.ahead(b.body.pos);
            b.way_key = @intFromPtr(f);
            b.way_at = nav_frame;
        }

        const to = (b.way orelse return null).sub(b.body.pos);

        return if (to.flatLength() < 0.2) null else .{ .x = to.x, .z = to.z };
    }

    fn updateBots(g: *Game, dt: f32) void {
        const player_at = g.player.center();

        shared.grid.prepare(pieces);
        jobs.each(g.bots.items.len, g, lookBot);

        if (!online and !g.racing and !battle.wide()) shared.nav.prepare(pieces, bounds());

        refreshHubs();
        nav_frame +%= 1;

        if (!online and !g.racing and !battle.active()) g.settleBots();

        g.loud += dt;

        var others: [shared.net.max_slots]shared.botmind.Other = undefined;
        var count: usize = 0;

        if (g.dead <= 0) {
            others[0] = .{ .slot = you, .center = player_at, .look = math.flatDir(g.yaw), .hp = g.hp / max_hp, .loud = g.loud < shared.botmind.loud_s };
            count = 1;
        }

        for (g.bots.items, 0..) |o, j| {
            if (j >= you or !o.alive() or o.remote or arms.carries(j)) continue;

            others[count] = .{ .slot = @intCast(j), .center = o.body.center(), .look = math.flatDir(o.yaw), .hp = o.hp / o.max_hp, .loud = o.mind.isLoud() };
            count += 1;
        }

        var by_team: [2][shared.net.max_slots]shared.botmind.Other = undefined;
        var n_team: [2]usize = .{ 0, 0 };

        if (team_mode.active()) {
            for (others[0..count]) |o| {
                const side = team.of(o.slot);

                by_team[side][n_team[side]] = o;
                n_team[side] += 1;
            }
        }

        for (&g.bots.items, 0..) |*b, bot_i| {
            if (!b.active) continue;

            if (b.remote) continue;

            b.flash = @max(0, b.flash - dt);
            b.wind(dt);
            b.shot = @max(0, b.shot - dt);
            b.anim += dt;
            b.charging = survival.active() and b.dead < 0 and survival.run.attackers.warning(bot_i);

            if (b.dead >= 0) {
                b.dead += dt;
                b.input = .{ .yaw = b.yaw };

                if (!survival.active() and !battle.active() and g.match_phase != .waiting and (if (points.active()) points.back(bot_i, b.dead) else b.dead > shared.net.bot_respawn_s)) {
                    if (g.match_phase == .live) g.respawnBot(b);
                } else if (b.dead > (if (robots.kindOf(b.look) != null) robots.return_s else 6) and !points.active()) b.active = false;

                continue;
            }

            if (bots_passive and !b.frozen) {
                const ahead = math.flatDir(g.yaw);
                const side = ahead.cross(math.up);
                const spot = player_at.add(ahead.scale(12)).add(side.scale((@as(f32, @floatFromInt(bot_index(g, b))) - 2.5) * 2.5));
                const to = spot.sub(b.body.pos);
                const far = to.flatLength() > 0.8;
                const face = player_at.sub(b.body.pos);

                b.yaw = std.math.atan2(-face.x, -face.z);
                b.input = .{ .yaw = b.yaw, .forward = if (far) 1 else 0 };

                if (far) b.yaw = std.math.atan2(-to.x, -to.z);

                b.input.yaw = b.yaw;

                if (edgeAhead(b.body.pos, b.input)) b.input.forward = 0;

                continue;
            }

            if (b.frozen) {
                b.input = .{ .yaw = b.yaw };
                b.seen = 1;

                continue;
            }

            if (b.stagger > 0) {
                b.stagger -= dt;
                b.swing = -1;
                b.guard = -1;
                b.input = .{ .yaw = b.yaw };

                continue;
            }

            if (g.match_phase == .results) {
                b.input = .{ .yaw = b.yaw };

                continue;
            }

            if (arms.carries(bot_i)) continue;

            if (tennis.playing(g)) {
                tennis.steer(g, bot_i, dt);

                continue;
            }

            if (!b.minded) {
                b.mind = shared.botmind.Mind.init(bot_i);
                b.minded = true;

                if (robots.kindOf(b.look)) |kind| b.mind.persona = robots.persona(kind, bot_i);
            }

            const had = b.foe;

            b.hurt_t += dt;

            if (b.hurt_t > regen_delay and robots.kindOf(b.look) == null) b.hp = @min(b.max_hp, b.hp + regen_rate * b.max_hp / max_hp * dt);

            const spec_now = weapons.specs[b.weapon];
            var me: shared.botmind.Me = .{
                .slot = @intCast(bot_i),
                .pos = b.body.pos,
                .eye = b.body.eye(),
                .yaw = b.yaw,
                .hp = b.hp / b.max_hp,
                .hurt = b.hurt_t,
                .attacker = b.attacker,
                .spec = spec_now,
                .mag = b.mag,
                .reloading = b.reload > 0,
                .ease = botEase(),
                .hubs = hubs[0..hub_count],
            };

            const side = team.of(@intCast(bot_i));
            var sight_list: []const shared.botmind.Other = others[0..count];
            var mate_list: []const shared.botmind.Other = &.{};

            if (team_mode.active()) {
                sight_list = by_team[1 - side][0..n_team[1 - side]];
                mate_list = by_team[side][0..n_team[side]];
            }

            if (survival.active()) sight_list = others[0..@intFromBool(g.dead <= 0)];

            var foes: [shared.net.max_slots]shared.botmind.Other = undefined;

            if (battle.active()) sight_list = battle.foes(bot_i, others[0..count], &foes);
            if (points.playing(g)) sight_list = points.sight(sight_list);

            me.mates = mate_list;
            b.mind.update(me, sight_list, pieces, g.prng.random(), dt);
            const duty = if (points.playing(g)) points.order(&b.mind, bot_i, b.body.pos) else null;

            b.foe = b.mind.foe;

            const target = g.foeAt(b.foe);
            const eye = me.eye;
            const dist: f32 = if (target) |t| @max(t.distance(eye), 0.01) else 1e9;

            const los = target != null and b.foe == had and dist < 70 and bot_clear[bot_i];

            b.seen = if (los) b.seen + dt else @max(0, b.seen - dt * 0.5);

            if (battle.steer(g, bot_i, los, dist, dt)) continue;

            var input: movement.Input = .{};
            const hunted: ?u8 = if (survival.active() and g.dead <= 0 and b.mind.mode != .fall_back) you else null;
            const chase = b.mind.chase() orelse hunted;
            const chase_at = if (chase) |c| g.foeAt(c) else null;
            const field = if (duty != null and (chase_at == null or duty.?.urgent)) points.field(duty.?, b.body.pos, nav_frame) else if (chase_at != null and (!los or dist > 24) and (hunted != null or b.mind.trusts(chase.?, chase_at.?))) chases.get(chase.?, if (survival.active()) shared.nav.robotGoal(chase_at.?.sub(.{ .y = movement.height / 2 })) else shared.nav.goalFor(chase_at.?.sub(.{ .y = movement.height / 2 })), nav_frame) else if (b.mind.escort()) |mate| (if (g.foeAt(mate)) |at| chases.get(mate, shared.nav.goalFor(at.sub(.{ .y = movement.height / 2 })), nav_frame) else null) else if (chase == null and !online) (if (b.mind.hubAt()) |h| hubField(h) else null) else null;
            const route = routeOf(b, bot_i, field);

            b.mark_t += dt;

            if (b.body.pos.distance(b.mark) > 1.5 or b.mind.holding() or (duty != null and points.resting(&b.mind, duty.?, b.body.pos))) {
                b.mark = b.body.pos;
                b.mark_t = 0;
                b.replanned = false;
            }

            b.detour_t = @max(-5, b.detour_t - dt);

            if (b.mark_t > 2.5 and b.detour_t < -1.1 and !(los and dist < 24) and !(b.mind.mode == .fall_back and b.mind.cover)) {
                b.detour_t = 0.9;
                b.detour_dir = shared.nav.Field.detour(b.body.pos, g.rand()) orelse math.flatDir(b.yaw + std.math.pi);
                input.jump = true;
            }

            const cut_off = field != null and field.?.valid and !field.?.reaches(b.body.pos);

            if (!los and b.mind.mode != .fall_back and !b.replanned and (b.mark_t > 4 or (b.mark_t > 3 and cut_off))) {
                b.mind.replan();
                b.replanned = true;
            }

            if (!battle.active() and !los and b.mind.mode != .fall_back and (b.mark_t > 9 or (b.mark_t > 6 and cut_off))) {
                if (g.playerSees(b.body.center())) {
                    b.mark_t -= 1;
                } else {
                    const spot = if (team_mode.active()) g.sideSpawn(team.of(@intCast(bot_i))) else (if (survival.active()) g.robotSpot(robots.patience) else null) orelse g.spawnSpot();

                    b.body = movement.Player.spawn(spot);
                    b.prev = spot;
                    b.mark = spot;
                    b.mark_t = 0;
                }
            }

            if (b.detour_t > 0) {
                b.mind.turnTo(&b.yaw, b.detour_dir, dt, 8);
                input.forward = 1;
            } else {
                const jump = input.jump;

                input = b.mind.steer(me, &b.yaw, &b.pitch, if (los) target else null, route, dt, g.prng.random());
                input.jump = input.jump or jump;
            }

            if (duty) |d| input = points.steer(&b.mind, d, bot_i, b.body.pos, &b.yaw, route, input, dt);

            if (b.body.vel.flatLength() < 0.6 and (input.forward != 0 or input.right != 0)) b.stuck += dt else b.stuck = 0;

            if (b.stuck > 0.5) {
                input.jump = true;
                b.mind.strafe = -b.mind.strafe;
                b.mind.roam_t = 0;
                b.stuck = 0;
            }

            if (robots.kindOf(b.look)) |kind| input = robots.drive(kind, &b.mind, input, if (los) dist else null);

            input.yaw = b.yaw;

            if (b.body.boost) {
                input.forward = 0;
                input.right = 0;
            } else if (edgeAhead(b.body.pos, input)) {
                input.forward = 0;
                input.right = 0;
                b.mind.roam_t = 0;
                b.mind.cover = false;
            }

            b.input = input;

            if (weapons.isMelee(weapons.specs[b.weapon])) {
                g.botMelee(b, dt, dist, los);

                continue;
            }

            b.fire_cd -= dt;

            if (b.reload > 0) {
                b.reload -= dt;

                if (b.reload <= 0) b.mag = weapons.specs[b.weapon].mag;

                continue;
            }

            const spec = weapons.specs[b.weapon];

            if (b.mind.want_reload and b.mag < spec.mag) {
                b.reload = spec.reload * 1.2;

                continue;
            }

            const aim_at = target orelse continue;

            if (!los or b.seen < botReaction() * b.mind.persona.react or b.fire_cd > 0 or !b.mind.aim) continue;

            if (difficulty != .easy and !b.mind.scoped(spec)) continue;

            if (b.mag > 0 and !survival.mayAttack(bot_i, b.look)) continue;

            if (b.mag == 0) {
                b.reload = spec.reload * 1.2;

                continue;
            }

            b.mag -= 1;
            b.fire_cd = shared.botmind.cadence(spec, g.rand());
            b.shot = 0.12;
            b.mind.fired();

            const right = (Vec3{ .x = @cos(b.yaw), .z = -@sin(b.yaw) }).neg();
            const muzzle = eye.add(math.flatDir(b.yaw).scale(0.6)).add(right.scale(0.18)).add(.{ .y = -0.15 });
            const foe_speed = if (b.foe == you) g.player.vel.flatLength() else if (b.foe < g.bots.items.len) g.bots.items[b.foe].body.vel.flatLength() else 0;
            const spread = (0.5 + dist * 0.05 + foe_speed * 0.07) * botSpread() * b.mind.loose();
            const lead = shared.botmind.shotPoint(eye, b.yaw, b.pitch, dist);

            if (spec.fire == .rocket) {
                const miss: Vec3 = .{ .x = (g.rand() - 0.5) * 2 * spread, .y = (g.rand() - 0.5) * 2 * spread, .z = (g.rand() - 0.5) * 2 * spread };
                const aim = lead.add(miss).sub(muzzle).normalize();

                g.projectiles.spawn(.{ .kind = .rocket, .pos = muzzle, .vel = aim.scale(spec.speed * rocket_exit), .life = rocket_life, .gravity = rocket_drop, .damage = spec.damage * botDamage(), .splash = spec.splash, .knockback = spec.knockback, .heading = aim, .owner = @intCast(bot_i) });
                g.backblast(muzzle.sub(aim.scale(1.1)), muzzle.add(aim.scale(0.3)), aim);

                continue;
            }
            const shot = parry.shot(g);
            var pellet: u8 = 0;

            while (pellet < spec.pellets) : (pellet += 1) {
                const miss: Vec3 = .{ .x = (g.rand() - 0.5) * 2 * spread, .y = (g.rand() - 0.5) * 2 * spread, .z = (g.rand() - 0.5) * 2 * spread };
                const aim = lead.add(miss).sub(muzzle);
                const len = aim.length();
                const shot_dir = aim.scale(1 / len);
                const wall = movement.raycast(pieces, muzzle, shot_dir, len + 30);
                const reach = if (wall) |h| h.t else len + 30;
                const along = std.math.clamp(aim_at.sub(muzzle).dot(shot_dir), 0, reach);
                const closest = muzzle.add(shot_dir.scale(along));
                const past: f32 = if (b.foe == you and parry.stops(g, shot_dir)) -1.2 else 0.5;
                const end = muzzle.add(shot_dir.scale(@min(reach, @max(0, along + past))));

                g.tracers.spawn(.{ .from = muzzle, .to = if (closest.distance(aim_at) < 0.5) end else muzzle.add(shot_dir.scale(reach)), .life = energy.shotLife(b.weapon, 0.07, reach), .gun = b.weapon });

                if (closest.distance(aim_at) < 0.5 and along < reach) {
                    const one_shot = b.foe == you and difficulty != .easy;
                    const amount = if (one_shot) shared.botmind.zoneDamage(spec, along, closest.y - (aim_at.y - movement.height / 2), g.hp) else shared.botmind.shotDamage(spec, along) * botDamage();

                    if (b.foe == you and parry.bullet(g, bot_i, shot, muzzle, shot_dir, amount * @as(f32, @floatFromInt(spec.pellets)))) continue;

                    b.mind.dealt(b.foe, amount);

                    if (b.foe == you) {
                        g.hit_by = @intCast(bot_i);
                        g.hurt(amount, muzzle);
                    } else g.botHurtBot(b.foe, amount, bot_i);

                    if (pellet == 0) g.botBurst(bot_i, end, muzzle, b.foe);
                } else if (wall != null) {
                    g.land(muzzle.add(shot_dir.scale(reach)), wall, shot_dir, b.weapon, 1.2, reach);

                    if (pellet == 0) g.botBurst(bot_i, muzzle.add(shot_dir.scale(@max(0, reach - 0.2))), muzzle, null);
                }
            }
        }
    }

    pub fn startRace(g: *Game, config: race_rules.Config) void {
        g.racing = true;
        g.race = race_rules.State.init(config);
        g.race_bots.init(config);
        g.accumulator = 0;
        g.bots_off = true;
        g.bots = .{};
        const requested = config.player_car;
        const player_kind = if (requested < vehicle.count) requested else race_rules.carKind(0);

        for (&g.vehicles, 0..) |*v, i| {
            if (i >= race_rules.racer_count) {
                v.* = vehicle.spawn(@intCast(i), .{ .y = -100 }, 0);
                v.wreck = 1e9;

                continue;
            }

            const pose = race_rules.gridPose(i);
            const kind = if (i == race_rules.player_slot) player_kind else race_rules.botKind(player_kind, i);

            v.* = vehicle.spawn(kind, pose.pos, pose.yaw);
            v.occupied = true;
            v.racing = true;
            vehicle.settle(v, world.pieces);
        }

        driving.resetRace();
        driving.start(g, race_rules.player_slot);
        driving.place = 0;
        g.vehicles[race_rules.player_slot].occupied = true;
        g.yaw = g.vehicles[race_rules.player_slot].yaw;
        g.pitch = driving.followPitch();
        brawl.start(g);
        nitro.start(g);
    }

    pub fn parkVehicles(g: *Game) void {
        if (lockedWeapon() != null or points.active()) return driving.putAway(g);

        air.park(g);
        arms.park(g);
        driving.park(g);
        @import("carguns.zig").park(g);
    }

    pub fn spotlight(g: *Game, index: usize) void {
        const fwd = math.flatDir(g.yaw);
        const dist: f32 = if (std.c.getenv("DF_CARDIST")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 6.5 else 6.5;
        const car_turn: f32 = if (std.c.getenv("DF_CARTURN")) |d| std.fmt.parseFloat(f32, std.mem.sliceTo(d, 0)) catch 2.3 else 2.3;
        const at = g.player.pos.add(fwd.scale(dist));

        if (index >= g.vehicles.len) return;

        g.bots_off = true;

        for (&g.vehicles) |*v| v.pos = v.pos.add(.{ .y = -50 });

        g.vehicles[index] = vehicle.spawn(@intCast(index), .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }, g.yaw + car_turn);
        vehicle.settle(&g.vehicles[index], world.pieces);

        const next = if (std.c.getenv("DF_CARNEXT")) |d| std.fmt.parseInt(usize, std.mem.sliceTo(d, 0), 10) catch return else return;

        if (next >= g.vehicles.len or next == index) return;

        const beside = at.add(fwd.cross(math.up).scale(-3.2));

        g.vehicles[next] = vehicle.spawn(@intCast(next), .{ .x = beside.x, .y = terrain.height(beside.x, beside.z), .z = beside.z }, g.yaw + car_turn);
        vehicle.settle(&g.vehicles[next], world.pieces);
    }

    pub fn parade(g: *Game) void {
        const fwd = math.flatDir(g.yaw);
        const side = fwd.cross(math.up);
        var slot: usize = 0;

        g.bots_off = true;

        for (&g.vehicles) |*v| v.pos = v.pos.add(.{ .y = -50 });

        for ([_]bool{ false, true }) |bikes| {
            if (bikes and slot % 7 != 0) slot += 7 - slot % 7;

            for (0..g.vehicles.len) |kind| {
                if ((vehicle.specs[kind].class == .bike) != bikes) continue;

                const row: f32 = @floatFromInt(slot / 7);
                const col: f32 = @as(f32, @floatFromInt(slot % 7)) - 3;
                const at = g.player.pos.add(fwd.scale(12 + row * 9)).add(side.scale(col * 7));

                g.vehicles[kind] = vehicle.spawn(@intCast(kind), .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }, g.yaw + std.math.pi + 0.5);
                vehicle.settle(&g.vehicles[kind], world.pieces);
                slot += 1;
            }
        }
    }

    pub fn vehicleTest(g: *Game) void {
        const fwd = math.flatDir(g.yaw);
        const side = fwd.cross(math.up);

        for ([_]f32{ 14, 18, 22, 26, 10, 30 }) |ahead| {
            for ([_]f32{ 0, 6, -6, 12, -12 }) |shift| {
                if (g.placeTestRow(g.player.pos.add(fwd.scale(ahead)).add(side.scale(shift)), side)) return;
            }
        }

        _ = g.placeTestRow(g.player.pos.add(fwd.scale(14)), side);
    }

    fn placeTestRow(g: *Game, base: Vec3, side: Vec3) bool {
        var clear = true;

        for (&g.vehicles, 0..) |*v, kind| {
            const fk: f32 = @floatFromInt(kind);
            const at = base.add(side.scale((fk - 1) * 9));

            v.* = vehicle.spawn(@intCast(kind), .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }, g.yaw + std.math.pi * 0.5);
            vehicle.settle(v, world.pieces);
            v.home = v.pos;

            if (!driving.clearOfProps(v.*) or @abs(v.pos.y - at.y) > 0.6) clear = false;
        }

        return clear;
    }

    pub fn vehicleCamera(g: *Game, kind: u8) void {
        if (kind >= g.vehicles.len) return;

        const v = g.vehicles[kind];
        const b = vehicleart.bodyBasis(v);
        const s = v.spec();
        const target = v.pos.add(.{ .y = s.height * 0.45 });
        const eye = v.pos.add(b.x.scale(6.8 * 0.5)).add(b.z.scale(8.8 * 0.5)).add(.{ .y = 4.3 * 0.5 });
        const d = target.sub(eye);

        g.player.pos = eye.sub(.{ .y = movement.eye_height });
        g.prev_pos = g.player.pos;
        g.yaw = std.math.atan2(d.x, d.z);
        g.pitch = std.math.atan2(d.y, @sqrt(d.x * d.x + d.z * d.z));
        g.bots_off = true;
    }

    pub fn garage(g: *Game, start: usize) void {
        const fwd = math.flatDir(g.yaw);
        const side = fwd.cross(math.up);
        const base = g.player.pos.add(fwd.scale(8));

        g.bots_off = true;

        for (&g.vehicles, 0..) |*v, i| {
            if (i < start or i >= start + 5) {
                v.wreck = 1e9;
                v.pos = v.pos.add(.{ .y = -100 });

                continue;
            }

            const fi: f32 = @floatFromInt(i - start);
            const at = base.add(side.scale((fi - 1) * 5.4));

            v.* = vehicle.spawn(@intCast(i), .{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }, g.yaw + std.math.pi + 0.7);
            vehicle.settle(v, world.pieces);
        }
    }

    pub fn gunEquip(g: *Game, name: []const u8) void {
        for (weapons.specs, 0..) |sp, i| {
            if (!std.ascii.eqlIgnoreCase(sp.name, name)) continue;

            if (g.arsenal.slots[0] == null or g.arsenal.slots[0].?.weapon != i) g.arsenal.slots[0] = Held.fresh(@intCast(i), .rare);

            g.arsenal.active = 0;
        }
    }

    pub fn gunTest(g: *Game, name: []const u8) void {
        var weapon: ?u8 = null;

        for (weapons.specs, 0..) |sp, i| {
            if (std.ascii.eqlIgnoreCase(sp.name, name)) weapon = @intCast(i);
        }

        const w = weapon orelse return;
        const at = g.player.pos.add(math.flatDir(g.yaw).scale(4.5)).add(math.flatDir(g.yaw + std.math.pi / 2.0).scale(-1.2));

        g.arsenal.slots[0] = Held.fresh(w, .rare);
        g.arsenal.active = 0;
        g.bots_off = true;
        g.bots.spawn(.{
            .active = true,
            .body = movement.Player.spawn(.{ .x = at.x, .y = terrain.height(at.x, at.z) + 0.5, .z = at.z }),
            .prev = at,
            .yaw = g.yaw + std.math.pi * 0.6,
            .weapon = w,
            .hp = 400,
            .max_hp = 400,
        });
    }

    pub fn swordTest(g: *Game, name: []const u8) void {
        var weapon: u8 = weapons.swords[0];

        for (weapons.specs, 0..) |sp, i| {
            if (std.ascii.eqlIgnoreCase(sp.name, name)) weapon = @intCast(i);
        }

        g.arsenal.slots[0] = Held.fresh(weapon, .rare);
        g.melee_auto = std.c.getenv("DF_SWORD_AUTO") != null;
        g.arsenal.active = 0;
        g.bots_off = true;

        var k: u32 = 0;

        while (k < 3) : (k += 1) {
            const ang = g.yaw + (@as(f32, @floatFromInt(k)) - 1) * 0.7;
            const at = g.player.pos.add(math.flatDir(ang).scale(7 + @as(f32, @floatFromInt(k))));

            g.bots.spawn(.{
                .active = true,
                .body = movement.Player.spawn(.{ .x = at.x, .y = terrain.height(at.x, at.z) + 0.5, .z = at.z }),
                .prev = at,
                .yaw = g.yaw + std.math.pi,
                .weapon = weapons.swords[k % weapons.swords.len],
                .hp = 400,
                .max_hp = 400,
                .seen = 1,
            });
        }
    }

    pub fn showcase(g: *Game, angle: f32, dist: f32) void {
        const ahead = g.player.pos.add(math.flatDir(g.yaw + angle).scale(dist));

        g.bots_off = true;
        g.bots.spawn(.{
            .body = movement.Player.spawn(.{ .x = ahead.x, .y = terrain.height(ahead.x, ahead.z), .z = ahead.z }),
            .prev = ahead,
            .yaw = g.yaw + std.math.pi + 0.5,
            .weapon = comptime weapons.indexOf("Liner"),
            .mag = 30,
            .frozen = true,
            .seen = 1,
        });
    }

    pub fn lineup(g: *Game, list: []const u8, dist: f32, facing: f32, gap: f32) void {
        var count: f32 = 0;
        var it = std.mem.tokenizeScalar(u8, list, ',');

        while (it.next()) |_| count += 1;

        const fwd = math.flatDir(g.yaw);
        const side: Vec3 = .{ .x = fwd.z, .z = -fwd.x };
        var k: f32 = 0;

        g.bots_off = true;
        it.reset();

        while (it.next()) |tok| : (k += 1) {
            const pick = std.fmt.parseInt(u8, tok, 10) catch continue;
            const at = g.player.pos.add(fwd.scale(dist)).add(side.scale((k - (count - 1) / 2) * gap));

            g.bots.spawn(.{
                .body = movement.Player.spawn(.{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }),
                .prev = at,
                .yaw = g.yaw + std.math.pi + facing,
                .weapon = comptime weapons.indexOf("Liner"),
                .mag = 30,
                .frozen = true,
                .seen = 1,
                .look = if (robots.kindOf(pick) != null) pick else shared.characters.normalize(pick),
            });
        }
    }

    pub fn openView(eye: Vec3, wanted: f32) f32 {
        const enough = 12;
        const ahead = viewReach(eye, wanted, 60);

        if (ahead >= enough) return wanted;

        var best = wanted;
        var reach = ahead;

        for (1..16) |i| {
            const yaw = wanted + tau * @as(f32, @floatFromInt(i)) / 16;
            const seen = viewReach(eye, yaw, 60);

            if (seen <= reach) continue;

            best = yaw;
            reach = seen;
        }

        return best;
    }

    fn viewReach(eye: Vec3, yaw: f32, reach: f32) f32 {
        var least: f32 = reach;

        for ([_]f32{ -0.35, 0, 0.35 }) |off| {
            const hit = movement.raycast(pieces, eye, math.flatDir(yaw + off), reach) orelse continue;

            least = @min(least, hit.t);
        }

        return least;
    }

    fn spawnSpot(g: *Game) Vec3 {
        var best: Vec3 = g.player.pos;
        var best_score: f32 = -1e9;
        var attempt: u32 = 0;
        const early = !shared.nav.readyFor(pieces);
        const rim = bounds() - 5;
        const opening = g.match_left > @as(f32, @floatFromInt(shared.net.default_minutes)) * 60 - 1;
        var looks: u32 = 0;

        if (early) {
            if (g.openSpawn(opening)) |at| return at;
        }

        const home = if (early) null else homeField();

        if (!early) _ = shared.nav.spread(world.spawns, std.math.maxInt(usize));

        while (attempt < 48) : (attempt += 1) {
            const ang = g.rand() * tau;
            const dist = 32 + g.rand() * @as(f32, if (attempt < 16) 26 else 60);
            const x = std.math.clamp(g.player.pos.x + @sin(ang) * dist, -rim, rim);
            const z = std.math.clamp(g.player.pos.z + @cos(ang) * dist, -rim, rim);
            const p = if (early) looseSpot(x, z) orelse continue else shared.nav.floorAt(x, z) orelse continue;

            if (!early and !shared.nav.joined(p)) continue;

            if (home) |h| {
                if (!h.reaches(p)) continue;
            }

            const near = g.nearestTo(p);
            const check = near >= 14 and near < 45 and !opening;
            const seen = check and g.watched(p.add(.{ .y = movement.height / 2 }), null);

            if (check) looks += 1;

            const score = @min(near, 30) - @as(f32, if (near < 14) 30 else if (seen) 12 else 0);

            if (score > best_score) {
                best_score = score;
                best = p;
            }

            if (near > 22 and !seen) break;
            if (looks >= 8) break;
        }

        return if (best_score > -1e8 or world.spawns.len == 0) best else world.spawns[g.prng.random().uintLessThan(usize, world.spawns.len)];
    }

    fn openSpawn(g: *Game, opening: bool) ?Vec3 {
        var best: ?Vec3 = null;
        var best_score: f32 = -1e9;
        var free: usize = 0;
        var looks: u32 = 0;

        for (world.spawns) |s| {
            const near = g.nearestTo(s);

            if (near < 14) continue;

            free += 1;

            var score = @min(near, 30) + g.rand() * 14;

            if (score <= best_score) continue;

            if (near < 45 and !opening and looks < 8) {
                looks += 1;

                if (g.watched(s.add(.{ .y = movement.height / 2 }), null)) score -= 12;
            }

            if (score <= best_score) continue;

            best_score = score;
            best = s;
        }

        return if (free > 1) best else null;
    }

    fn settleBots(g: *Game) void {
        if (team_mode.active() or !shared.nav.readyFor(pieces)) return;

        const now = shared.nav.stamp();

        if (settled != now) {
            const home = hubField(0);

            if (!shared.nav.spread(world.spawns, 1200) or home == null or !home.?.valid) return;

            settled = now;
            unsettled = @splat(true);
        }

        for (&g.bots.items, 0..) |*b, i| {
            if (i >= unsettled.len) break;

            if (!unsettled[i] or (nav_frame +% i) % 8 != 0) continue;

            if (!b.alive() or b.remote or b.riding or b.seat != null) {
                unsettled[i] = false;

                continue;
            }

            if (!b.body.grounded) continue;

            const home = homeField();

            if (shared.nav.joined(b.body.pos) and (home == null or home.?.reaches(b.body.pos))) {
                unsettled[i] = false;

                continue;
            }

            if (g.playerSees(b.body.center())) continue;

            const at = g.spawnSpot();

            if (g.playerSees(at.add(.{ .y = movement.height / 2 }))) continue;

            b.body = movement.Player.spawn(at);
            b.prev = at;
            b.yaw = g.spawnYaw(0, at);
            b.mark = at;
            b.mark_t = 0;
            b.detour_t = 0;
            b.way = null;
            b.mind.respawn();
            unsettled[i] = false;
        }
    }

    fn looseSpot(x: f32, z: f32) ?Vec3 {
        const p: Vec3 = .{ .x = x, .y = terrain.height(x, z), .z = z };

        return if (movement.solidAt(pieces, p) or movement.adrift(pieces, p) or p.y < movement.kill_y + 6) null else p;
    }

    fn nearestTo(g: *const Game, at: Vec3) f32 {
        var near: f32 = if (g.dead <= 0) g.player.pos.distance(at) else 1e9;

        for (g.bots.items) |o| {
            if (o.alive()) near = @min(near, o.body.pos.distance(at));
        }

        return near;
    }

    fn watched(g: *const Game, at: Vec3, side: ?u8) bool {
        if ((side == null or team.of(my_slot) != side.?) and g.playerSees(at)) return true;

        for (g.bots.items, 0..) |o, j| {
            if (!o.alive() or (side != null and team.of(@intCast(j)) == side.?)) continue;

            const to = at.sub(o.body.eye());
            const d = @max(to.length(), 0.01);

            if (d < 45 and movement.raycast(pieces, o.body.eye(), to.scale(1 / d), d - 0.5) == null) return true;
        }

        return false;
    }

    fn playerSees(g: *const Game, at: Vec3) bool {
        if (g.dead > 0) return false;

        const eye = g.player.eye();
        const to = at.sub(eye);
        const d = to.length();

        return d < 90 and movement.raycast(pieces, eye, to.scale(1 / @max(d, 0.01)), d - 0.5) == null;
    }

    fn spawnTeamBot(g: *Game, index: usize) void {
        const side = team.of(@intCast(index));
        const at = if (tennis.active()) tennis.home(@intCast(index)) else g.sideSpawn(side);
        const weapon = g.botWeapon();
        const hp = 100 * botToughness();

        g.bots.items[index] = .{
            .active = true,
            .body = movement.Player.spawn(at),
            .prev = at,
            .yaw = g.spawnYaw(side, at),
            .hp = hp,
            .max_hp = hp,
            .weapon = weapon,
            .mag = weapons.specs[weapon].mag,
            .fire_cd = 1 + g.rand(),
            .anim = g.rand() * 3,
        };
    }

    fn robotSpot(g: *Game, misses: u8) ?Vec3 {
        if (g.dead > 0) return null;

        var others: [shared.net.max_slots]Vec3 = undefined;
        var n: usize = 0;

        for (g.bots.items) |o| {
            if (!o.alive() or n == others.len) continue;

            others[n] = o.body.pos;
            n += 1;
        }

        const crew = [_]robots.Watcher{.{ .pos = g.player.pos, .look = math.flatDir(g.yaw) }};
        const field = if (shared.nav.ready()) chases.get(you, shared.nav.robotGoal(g.player.pos), nav_frame) else null;

        return robots.place(g.prng.random(), &crew, others[0..n], field, bounds() - 5, misses);
    }

    pub fn spawnRobot(g: *Game, kind: robots.Kind, at_level: u16, misses: u8) bool {
        const at = g.robotSpot(misses) orelse if (misses < robots.patience) return false else g.spawnSpot();
        const weapon = lockedWeapon() orelse robots.weapon(g.prng.random(), kind, at_level);
        const hp = 100 * botToughness() * robots.health(kind, at_level);

        g.bots.spawn(.{
            .body = movement.Player.spawn(at),
            .prev = at,
            .yaw = g.spawnYaw(0, at),
            .hp = hp,
            .max_hp = hp,
            .weapon = weapon,
            .mag = weapons.specs[weapon].mag,
            .fire_cd = 1 + g.rand(),
            .anim = g.rand() * 3,
            .look = robots.lookOf(kind),
        });

        return true;
    }

    pub fn spawnBot(g: *Game) void {
        const at = g.spawnSpot();
        const weapon = g.botWeapon();
        const hp = 100 * botToughness();

        g.bots.spawn(.{
            .body = movement.Player.spawn(at),
            .prev = at,
            .yaw = g.spawnYaw(0, at),
            .hp = hp,
            .max_hp = hp,
            .weapon = weapon,
            .mag = weapons.specs[weapon].mag,
            .fire_cd = 1 + g.rand(),
            .anim = g.rand() * 3,
        });
    }

    pub fn fill(g: *Game, count: usize) void {
        var tries: usize = 0;

        while (g.bots.countActive() < count and tries < count) : (tries += 1) {
            const slot = g.bots.countActive();

            g.spawnBot();

            if (slot % 2 != 0) continue;

            const ang = g.yaw + (g.rand() - 0.5) * 1.6;
            const dist = 8 + g.rand() * 18;
            const x = std.math.clamp(g.player.pos.x + @sin(ang) * dist, -bounds(), bounds());
            const z = std.math.clamp(g.player.pos.z + @cos(ang) * dist, -bounds(), bounds());
            const p: Vec3 = .{ .x = x, .y = terrain.height(x, z), .z = z };

            if (movement.solidAt(pieces, p) or movement.adrift(pieces, p)) continue;

            for (&g.bots.items) |*b| {
                if (!b.active or b.fire_cd < 1 or b.body.pos.distance(g.player.pos) < 30) continue;

                b.body = movement.Player.spawn(p);
                b.prev = p;

                break;
            }
        }
    }

    fn updateMatch(g: *Game, dt: f32) void {
        if (online or g.racing or g.bots_off) return;

        if (g.match_phase == .waiting) return g.startMatch();

        g.match_left -= dt;
        g.match_sync -= dt;

        if (survival.active() and g.match_phase == .live) {
            g.match_left = @as(f32, @floatFromInt(shared.net.default_minutes)) * 60;
            survival.tick(g, dt);
        }

        if (tennis.playing(g)) {
            g.match_left = @as(f32, @floatFromInt(shared.net.default_minutes)) * 60;
            tennis.tick(g, dt);

            if (tennis.finished(g)) {
                g.match_phase = .results;
                g.match_left = shared.net.results_s;
                g.match_sync = 0;
            }
        }

        if (battle.playing(g)) {
            g.match_left = @as(f32, @floatFromInt(shared.net.default_minutes)) * 60;
            battle.tick(g, dt);

            if (battle.finished()) {
                g.match_phase = .results;
                g.match_left = shared.net.results_s;
                g.match_sync = 0;
            }
        }

        if (points.playing(g)) {
            g.match_left = @as(f32, @floatFromInt(shared.net.default_minutes)) * 60;
            points.tick(g, dt);

            if (points.finished()) {
                g.match_phase = .results;
                g.match_left = shared.net.results_s;
                g.match_sync = 0;
            }
        }

        if (g.match_phase == .live) {
            if (!team_mode.active() and !survival.active() and !battle.active() and g.bots.countActive() < shared.net.offline_bots) g.spawnBot();

            if (g.match_left <= 0) {
                g.match_phase = .results;
                g.match_left = shared.net.results_s;
                g.match_sync = 0;
            }
        } else if (g.match_left <= 0) {
            return g.startMatch();
        }

        if (g.match_sync > 0) return;

        g.match_sync = 0.5;

        if (on_match) |f| f(g, false);
    }

    fn startMatch(g: *Game) void {
        g.match_phase = .live;
        g.match_left = @as(f32, @floatFromInt(shared.net.default_minutes)) * 60;
        g.match_sync = 0.5;
        g.kills = 0;
        g.deaths = 0;
        g.hit_by = nobody;
        g.bots = .{};
        g.projectiles = .{};
        g.banner = 0;
        g.banner_kind = .none;

        g.score = .{ 0, 0 };
        my_slot = you;

        if (tennis.active()) tennis.start(g);
        if (points.active()) points.start();

        if (battle.active()) {
            battle.start(g);
        } else if (survival.active()) {
            survival.start();
        } else if (team_mode.active()) {
            const size: usize = if (tennis.active()) tennis.teamSize() else team_mode.size();
            const mine = team.of(you);

            for (0..2) |side| {
                const count = if (side == mine and !points.ghost) size - 1 else size;

                for (0..count) |k| g.spawnTeamBot(k * 2 + side);
            }
        } else {
            for (0..shared.net.offline_bots) |_| g.spawnBot();
        }

        g.respawn();

        if (battle.active()) battle.seat(g);

        if (on_match) |f| f(g, true);
    }

    pub fn respawn(g: *Game) void {
        var best: usize = 0;
        var best_score: f32 = -1e9;
        const mine = team.of(my_slot);
        const list = if (team_mode.active()) sideLists().list(mine) else &[_]u16{};

        if (list.len > 0) {
            for (list) |i| {
                var nearest: f32 = 1e9;

                var crowd: f32 = 1e9;

                for (g.bots.items, 0..) |d, j| {
                    if (!d.alive()) continue;

                    crowd = @min(crowd, d.body.pos.distance(world.spawns[i]));

                    if (team.of(@intCast(j)) != mine) nearest = @min(nearest, d.body.pos.distance(world.spawns[i]));
                }

                nearest = @min(nearest, 80) + g.rand() * 14 - @as(f32, if (crowd < 3) 200 else 0);

                if (nearest > best_score) {
                    best_score = nearest;
                    best = i;
                }
            }
        } else for (world.spawns, 0..) |s, i| {
            var nearest: f32 = 1e9;

            for (g.bots.items) |d| {
                if (d.alive()) nearest = @min(nearest, d.body.pos.distance(s));
            }

            if (nearest > best_score) {
                best_score = nearest;
                best = i;
            }
        }

        g.player = movement.Player.spawn(if (tennis.active()) tennis.home(you) else if (points.active()) points.seat(mine) else world.spawns[best]);
        points.spawned(you);
        g.prev_pos = g.player.pos;
        g.step_offset = 0;
        g.stoop = 0;
        g.crouched = false;
        g.resetTraversal();
        g.jetpack_latch = false;
        g.yaw = if (tennis.active()) tennis.facing(team.of(you)) else if (points.active()) g.spawnYaw(mine, g.player.pos) else openView(g.player.eye(), world.spawn_yaws[best]);
        g.pitch = 0;
        g.recoil = 0;
        g.recoil_yaw = 0;
        g.hp = max_hp;
        g.dead = 0;
        g.parry.swat = .{};

        const kept = g.arsenal;

        g.arsenal = .{};
        g.arsenal.blade = Held.fresh(kept.blade.weapon, kept.blade.rarity);

        for (kept.slots, 0..) |slot, i| g.arsenal.slots[i] = if (slot) |h| Held.fresh(h.weapon, h.rarity) else null;

        if (lockedWeapon()) |gun| {
            g.arsenal.lock(gun);
            g.arsenal.switching = 0;
        } else if (g.arsenal.slots[0] == null) {
            g.arsenal.active = for (g.arsenal.slots, 0..) |slot, i| {
                if (slot != null) break @intCast(i);
            } else knife_slot;
        }
    }
};
