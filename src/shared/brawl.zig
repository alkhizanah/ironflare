const std = @import("std");
const math = @import("math.zig");
const vehicle = @import("vehicle.zig");
const race = @import("race.zig");
const terrain = @import("terrain.zig");
const clips = @import("brawlclips.zig");
const weapons = @import("weapons.zig");
const rush = @import("rush.zig");
const map = @import("map.zig");
const grid = @import("grid.zig");
const geom = @import("geom.zig");
const movement = @import("movement.zig");

const Vec3 = math.Vec3;

pub const slots = race.racer_count;
pub const none: u8 = 255;
pub const max_health: f32 = 100;

pub const Tool = enum(u8) {
    fists,
    bat,
    chain,
    axe,
    hammer,
    sword,
    _,

    pub fn of(comptime name: []const u8) Tool {
        return fromWeapon(comptime weapons.indexOf(name));
    }

    pub fn fromWeapon(w: u8) Tool {
        return @fromBackingInt(@intCast(first_gun + w));
    }

    pub fn weapon(t: Tool) u8 {
        return @backingInt(t) - first_gun;
    }

    pub fn gun(t: Tool) bool {
        const k = @backingInt(t);

        return k >= first_gun and weapons.specs[k - first_gun].fire != .melee;
    }

    pub fn bit(t: Tool) u64 {
        return @as(u64, 1) << @intCast(@backingInt(t));
    }
};

pub const first_gun: u8 = 6;
pub const tool_count = first_gun + weapons.count;
pub const pistol = Tool.of("Nine");
pub const smg = Tool.of("Whip");
pub const boomer = Tool.of("Bazooka");

pub const Category = enum(u8) { blunt, blade, guns, fists };

pub const category_count = @typeInfo(Category).@"enum".field_names.len;

pub const Pose = enum(u8) { hand, braced, shoulder };

pub const Gun = struct {
    name: []const u8,
    damage: f32,
    interval: f32,
    mag: u16,
    spare: u16,
    reload: f32,
    spread: f32,
    range: f32,
    wobble: f32,
    rarity: f32,
    pose: Pose = .braced,
    pellets: u8 = 1,
    burst: u8 = 1,
    burst_gap: f32 = 0,
    spinup: f32 = 0,
    rocket: bool = false,
};

const gun_table = [_]Gun{
    .{ .name = "Nine", .damage = 7, .interval = 0.22, .mag = 12, .spare = 36, .reload = 1.4, .spread = 0.035, .range = 40, .wobble = 0.06, .rarity = 12, .pose = .hand },
    .{ .name = "Hand Cannon", .damage = 17, .interval = 0.55, .mag = 7, .spare = 21, .reload = 1.8, .spread = 0.03, .range = 45, .wobble = 0.14, .rarity = 5, .pose = .hand },
    .{ .name = "Wheelgun", .damage = 13, .interval = 0.42, .mag = 7, .spare = 21, .reload = 2.1, .spread = 0.028, .range = 45, .wobble = 0.12, .rarity = 5, .pose = .hand },
    .{ .name = "Buzz", .damage = 4.2, .interval = 0.09, .mag = 36, .spare = 72, .reload = 1.6, .spread = 0.055, .range = 32, .wobble = 0.035, .rarity = 7, .pose = .hand },
    .{ .name = "Whip", .damage = 4, .interval = 0.085, .mag = 33, .spare = 66, .reload = 1.5, .spread = 0.05, .range = 32, .wobble = 0.035, .rarity = 7, .pose = .hand },
    .{ .name = "Liner", .damage = 5.8, .interval = 0.12, .mag = 30, .spare = 60, .reload = 1.9, .spread = 0.035, .range = 45, .wobble = 0.05, .rarity = 4 },
    .{ .name = "Brick", .damage = 7.2, .interval = 0.15, .mag = 30, .spare = 60, .reload = 2, .spread = 0.042, .range = 45, .wobble = 0.065, .rarity = 4 },
    .{ .name = "Tri-Shot", .damage = 6, .interval = 0.45, .mag = 30, .spare = 60, .reload = 1.9, .spread = 0.025, .range = 48, .wobble = 0.05, .rarity = 3, .burst = 3, .burst_gap = 0.07 },
    .{ .name = "Scout Carbine", .damage = 5.2, .interval = 0.11, .mag = 30, .spare = 60, .reload = 1.8, .spread = 0.033, .range = 45, .wobble = 0.045, .rarity = 4 },
    .{ .name = "Bruiser", .damage = 8.6, .interval = 0.18, .mag = 20, .spare = 40, .reload = 2, .spread = 0.03, .range = 50, .wobble = 0.08, .rarity = 3 },
    .{ .name = "Relic", .damage = 6.6, .interval = 0.14, .mag = 30, .spare = 60, .reload = 2, .spread = 0.036, .range = 45, .wobble = 0.06, .rarity = 4 },
    .{ .name = "Marksman", .damage = 19, .interval = 0.55, .mag = 10, .spare = 20, .reload = 2.3, .spread = 0.012, .range = 60, .wobble = 0.16, .rarity = 2.5 },
    .{ .name = "Tapper", .damage = 15, .interval = 0.42, .mag = 20, .spare = 20, .reload = 2.2, .spread = 0.016, .range = 55, .wobble = 0.12, .rarity = 2.5 },
    .{ .name = "Longshot", .damage = 44, .interval = 1.4, .mag = 5, .spare = 10, .reload = 2.8, .spread = 0.008, .range = 70, .wobble = 0.26, .rarity = 1.4 },
    .{ .name = "Ranger", .damage = 38, .interval = 1.15, .mag = 6, .spare = 12, .reload = 2.6, .spread = 0.009, .range = 70, .wobble = 0.24, .rarity = 1.4 },
    .{ .name = "Farsight", .damage = 60, .interval = 0.9, .mag = 1, .spare = 6, .reload = 2, .spread = 0.006, .range = 70, .wobble = 0.3, .rarity = 1 },
    .{ .name = "Scatter", .damage = 4.4, .interval = 0.85, .mag = 6, .spare = 18, .reload = 2.4, .spread = 0.085, .range = 20, .wobble = 0.24, .rarity = 4, .pellets = 9 },
    .{ .name = "Breacher", .damage = 3.8, .interval = 0.55, .mag = 7, .spare = 21, .reload = 2.6, .spread = 0.075, .range = 20, .wobble = 0.2, .rarity = 3, .pellets = 8 },
    .{ .name = "Chatter", .damage = 4.4, .interval = 0.095, .mag = 100, .spare = 100, .reload = 3.5, .spread = 0.06, .range = 45, .wobble = 0.045, .rarity = 2 },
    .{ .name = "Spinner", .damage = 3, .interval = 0.06, .mag = 150, .spare = 150, .reload = 3.5, .spread = 0.065, .range = 40, .wobble = 0.03, .rarity = 1, .spinup = 0.25 },
    .{ .name = "Bazooka", .damage = 60, .interval = 0.9, .mag = 1, .spare = 3, .reload = 2.4, .spread = 0, .range = 60, .wobble = 0.5, .rarity = 0.8, .pose = .shoulder, .rocket = true },
    .{ .name = "Prism", .damage = 5.6, .interval = 0.115, .mag = 36, .spare = 72, .reload = 2, .spread = 0.026, .range = 50, .wobble = 0.03, .rarity = 5 },
    .{ .name = "Needle", .damage = 3.4, .interval = 0.07, .mag = 50, .spare = 100, .reload = 1.8, .spread = 0.03, .range = 38, .wobble = 0.02, .rarity = 5, .pose = .hand },
    .{ .name = "Coil", .damage = 26, .interval = 0.8, .mag = 8, .spare = 16, .reload = 2.4, .spread = 0.01, .range = 62, .wobble = 0.2, .rarity = 2 },
    .{ .name = "Quartet", .damage = 9, .interval = 0.7, .mag = 8, .spare = 16, .reload = 2.5, .spread = 0.05, .range = 26, .wobble = 0.2, .rarity = 3, .pellets = 4 },
    .{ .name = "Redline", .damage = 6.4, .interval = 0.48, .mag = 27, .spare = 54, .reload = 2, .spread = 0.022, .range = 50, .wobble = 0.05, .rarity = 3, .burst = 3, .burst_gap = 0.07 },
    .{ .name = "Lancet", .damage = 30, .interval = 0.85, .mag = 8, .spare = 16, .reload = 2.5, .spread = 0.009, .range = 70, .wobble = 0.18, .rarity = 1.5 },
    .{ .name = "Twinrail", .damage = 3.4, .interval = 0.065, .mag = 120, .spare = 120, .reload = 3.5, .spread = 0.045, .range = 45, .wobble = 0.03, .rarity = 1.2, .spinup = 0.25 },
    .{ .name = "Spark", .damage = 8.4, .interval = 0.26, .mag = 14, .spare = 42, .reload = 1.4, .spread = 0.03, .range = 40, .wobble = 0.07, .rarity = 7, .pose = .hand },
    .{ .name = "Scorch", .damage = 4.6, .interval = 0.07, .mag = 80, .spare = 80, .reload = 2.4, .spread = 0.05, .range = 16, .wobble = 0.02, .rarity = 2.5 },
    .{ .name = "Murmur", .damage = 4.6, .interval = 0.095, .mag = 30, .spare = 60, .reload = 1.8, .spread = 0.04, .range = 34, .wobble = 0.03, .rarity = 5, .pose = .hand },
    .{ .name = "Zenith", .damage = 50, .interval = 1.95, .mag = 4, .spare = 8, .reload = 2.8, .spread = 0.006, .range = 70, .wobble = 0.24, .rarity = 1 },
    .{ .name = "Harrow", .damage = 38, .interval = 1.15, .mag = 6, .spare = 12, .reload = 2.7, .spread = 0.008, .range = 70, .wobble = 0.22, .rarity = 1.4 },
};

pub const gun_count = gun_table.len;

pub const gun_list: [gun_count]Tool = blk: {
    @setEvalBranchQuota(20000);

    var out: [gun_count]Tool = undefined;

    for (gun_table, &out) |g, *t| t.* = Tool.of(g.name);

    break :blk out;
};

const gun_stats: [weapons.count]Gun = blk: {
    @setEvalBranchQuota(20000);

    var out: [weapons.count]Gun = @splat(gun_table[0]);

    for (gun_table) |g| out[weapons.indexOf(g.name)] = g;

    for (weapons.specs, 0..) |s, i| {
        if (s.fire != .melee and !std.mem.eql(u8, out[i].name, s.name)) @compileError("no race stats for " ++ s.name);
    }

    break :blk out;
};

pub fn gunSpec(t: Tool) Gun {
    return gun_stats[t.weapon()];
}

pub fn members(c: Category) []const Tool {
    return switch (c) {
        .blunt => &.{ .bat, .hammer },
        .blade => &.{ .sword, .axe, .chain },
        .guns => &gun_list,
        .fists => &.{.fists},
    };
}

pub fn categoryOf(t: Tool) Category {
    return switch (t) {
        .bat, .hammer => .blunt,
        .sword, .axe, .chain => .blade,
        .fists => .fists,
        else => .guns,
    };
}

pub const bike_hull: f32 = 100;
pub const car_hull: f32 = 180;
pub const wreck_respawn: f32 = 3;
pub const splash_range: f32 = 6;
pub const splash_near: f32 = 60;
pub const splash_far: f32 = 15;
pub const rocket_speed: f32 = 55;
pub const rocket_life: f32 = 1.6;
pub const rocket_turn: f32 = 2.4;
pub const max_rockets = 8;
pub const tyre_time: f32 = vehicle.flat_time;
pub const tyre_damage: f32 = 0.5;
pub const wheel_look_bike: f32 = -0.24;
pub const wheel_look_car: f32 = 0.06;
pub const no_wheel: u8 = 255;
const rival_damage: f32 = 0.35;
pub const bot_damage = [3]f32{ 0.55, 0.75, 1 };
pub const arsenal_spare: u16 = 999;

pub fn hullOf(v: vehicle.Vehicle) f32 {
    return if (v.twoWheeled()) bike_hull else car_hull;
}

pub const Rocket = struct {
    active: bool = false,
    from: u8 = 0,
    target: u8 = none,
    wheel: u8 = no_wheel,
    life: f32 = 0,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
};

pub const melee_tools = [_]Tool{ .bat, .chain, .axe, .hammer, .sword };

pub const ToolSpec = struct {
    name: [:0]const u8,
    damage: f32,
    reach: f32,
    windup: f32,
    active: f32,
    recover: f32,
    shove: f32,
    wobble: f32,
};

pub const swing_active: f32 = 0.067;

pub fn clipContact(id: clips.Id) f32 {
    return @as(f32, @floatFromInt(clips.clips[@backingInt(id)].contact)) / clips.rate;
}

pub fn clipHold(id: clips.Id) f32 {
    return @as(f32, @floatFromInt(clips.clips[@backingInt(id)].hold)) / clips.rate;
}

pub fn clipLength(id: clips.Id) f32 {
    return @as(f32, @floatFromInt(clips.clips[@backingInt(id)].frames.len - 1)) / clips.rate;
}

pub fn swingClip(t: Tool, heavy: bool) clips.Id {
    return switch (t) {
        .fists => if (heavy) .punch_heavy else .punch,
        .bat => if (heavy) .bat_heavy else .bat,
        .chain => if (heavy) .chain_heavy else .chain,
        .axe => if (heavy) .axe_heavy else .axe,
        .hammer => if (heavy) .hammer_heavy else .hammer,
        .sword => if (heavy) .sword_heavy else .sword,
        else => if (heavy) .punch_heavy else .punch,
    };
}

fn melee(name: [:0]const u8, t: Tool, damage: f32, reach: f32, shove: f32, wobble: f32) ToolSpec {
    const id = swingClip(t, false);

    return .{ .name = name, .damage = damage, .reach = reach, .windup = clipContact(id), .active = swing_active, .recover = clipLength(id) - clipContact(id) - swing_active, .shove = shove, .wobble = wobble };
}

pub fn spec(t: Tool) ToolSpec {
    return switch (t) {
        .fists => melee("FISTS", t, 9, 1.55, 1.2, 0.18),
        .bat => melee("BAT", t, 17, 2.0, 2.0, 0.3),
        .chain => melee("CHAIN", t, 14, 2.45, 1.4, 0.24),
        .axe => melee("AXE", t, 25, 1.95, 2.2, 0.34),
        .hammer => melee("HAMMER", t, 29, 1.85, 3.0, 0.42),
        .sword => melee("SWORD", t, 21, 2.25, 1.6, 0.26),
        else => blk: {
            const g = gunSpec(t);

            break :blk .{ .name = weapons.specs[t.weapon()].name, .damage = g.damage * @as(f32, @floatFromInt(g.pellets)), .reach = g.range, .windup = 0, .active = 0, .recover = g.interval, .shove = 0, .wobble = g.wobble };
        },
    };
}

pub const kick_damage: f32 = 6;
pub const kick_reach: f32 = 1.45;
pub const kick_windup: f32 = clipContact(.kick);
pub const kick_active: f32 = 0.1;
pub const kick_recover: f32 = clipLength(.kick) - kick_windup - kick_active;
pub const kick_shove: f32 = 5.5;

pub const heavy_damage: f32 = 1.5;
pub const heavy_shove: f32 = 1.35;
pub const heavy_wobble: f32 = 1.4;
pub const charge_min: f32 = 0.25;
pub const charge_max: f32 = 1.5;

pub const block_from: f32 = 0.05;
pub const block_to: f32 = 0.45;

pub const grab_reach: f32 = 1.5;
pub const grab_break: f32 = 2.3;
pub const grab_time: f32 = 2.2;
pub const grab_gap: f32 = 0.76;
pub const slam_damage: f32 = 18;
pub const escape_press: f32 = 0.2;
pub const escape_fade: f32 = 0.22;
pub const strain_every: f32 = 0.45;
pub const choke_rate: f32 = 16;
pub const throw_damage: f32 = 14;
pub const throw_shove: f32 = 7;

pub const lean_in: f32 = 4.5;
pub const lean_out: f32 = 6;
pub const reload_time: f32 = clipLength(.gun_reload);
pub const draw_time: f32 = clipContact(.gun_draw);
pub const stow_time: f32 = clipContact(.gun_holster);
pub const lock_range: f32 = 60;
pub const lock_cone: f32 = 2.4;
pub const lock_settle: f32 = 0.15;
pub const assist_cone: f32 = 0.14;
pub const bike_on_car_scale: f32 = 0.45;
pub const flinch_time: f32 = 0.35;
pub const guard_time: f32 = 0.5;
pub const lunge: f32 = 12;
pub const lunge_cap: f32 = 3;

pub const max_pickups = 16;
pub const pickup_respawn: f32 = 14;
pub const pickup_reach: f32 = 0.9;

pub const Pickup = struct {
    pos: Vec3 = .{},
    tool: Tool = .bat,
    distance: f32 = 0,
    lateral: f32 = 0,
    wait: f32 = 0,

    pub fn ready(p: Pickup) bool {
        return p.wait <= 0;
    }
};

pub const Move = enum(u8) { none, swing, kick, grab, throw, block, recoil, swap, slam };

pub const Intent = struct {
    attack: bool = false,
    attack_held: bool = false,
    block: bool = false,
    kick: bool = false,
    grab: bool = false,
    lean: bool = false,
    fire: bool = false,
    side: f32 = 0,
    aim_yaw: f32 = 0,
    aim_pitch: f32 = 0,
    camera_aim: ?Vec3 = null,
    reload: bool = false,
    select: ?u8 = null,
    cycle: i8 = 0,
    next_target: bool = false,
    draw: ?Tool = null,
};

pub const Fighter = struct {
    health: f32 = max_health,
    tool: Tool = .fists,
    move: Move = .none,
    side: f32 = 1,
    timer: f32 = 0,
    struck: bool = false,
    heavy: bool = false,
    charge: f32 = 0,
    target: u8 = none,
    held: f32 = 0,
    held_by: u8 = none,
    escape: f32 = 0,
    lean: f32 = 0,
    aim_yaw: f32 = 0,
    aim_pitch: f32 = 0,
    owned: u64 = 1,
    melee: Tool = .fists,
    picked: [category_count]Tool = .{ .bat, .sword, pistol, .fists },
    mags: [weapons.count]u16 = @splat(0),
    spare: [weapons.count]u16 = @splat(0),
    hull: f32 = 1,
    burst: u8 = 0,
    spin: f32 = 0,
    wheel: u8 = no_wheel,
    lock: u8 = none,
    lock_time: f32 = 0,
    reload: f32 = 0,
    shot: f32 = 0,
    flinch: f32 = 0,
    flinch_side: f32 = 1,
    guard: f32 = 0,
    last_hit_by: u8 = none,
    knockouts: u16 = 0,
    out: bool = false,

    pub fn busy(f: Fighter) bool {
        return f.move != .none;
    }

    pub fn has(f: Fighter, t: Tool) bool {
        return f.owned & t.bit() != 0;
    }

    pub fn rounds(f: Fighter) u16 {
        return if (f.tool.gun()) f.mags[f.tool.weapon()] else 0;
    }

    pub fn reserve(f: Fighter) u16 {
        return if (f.tool.gun()) f.spare[f.tool.weapon()] else 0;
    }

    pub fn loaded(f: Fighter, t: Tool) bool {
        return t.gun() and f.has(t) and (f.mags[t.weapon()] > 0 or f.spare[t.weapon()] > 0);
    }

    pub fn nextGun(f: Fighter, dir: i8) ?Tool {
        const at = std.mem.indexOfScalar(Tool, &gun_list, f.tool) orelse 0;

        for (1..gun_count + 1) |k| {
            const t = gun_list[if (dir < 0) (at + gun_count - k % gun_count) % gun_count else (at + k) % gun_count];

            if (f.has(t)) return t;
        }

        return null;
    }

    pub fn guns(f: Fighter) u32 {
        var n: u32 = 0;

        for (gun_list) |t| n += @intFromBool(f.has(t));

        return n;
    }

    pub fn slot(f: Fighter, c: Category) ?Tool {
        if (categoryOf(f.tool) == c) return f.tool;

        const last = f.picked[@backingInt(c)];

        if (categoryOf(last) == c and f.has(last)) return last;

        for (members(c)) |t| {
            if (f.has(t)) return t;
        }

        return null;
    }

    pub fn after(f: Fighter, c: Category) ?Tool {
        if (categoryOf(f.tool) != c) return f.slot(c);

        const list = members(c);
        const at = std.mem.indexOfScalar(Tool, list, f.tool) orelse 0;

        for (1..list.len + 1) |k| {
            const t = list[(at + k) % list.len];

            if (f.has(t)) return t;
        }

        return null;
    }

    pub fn carried(f: Fighter, out: *[tool_count]Tool) []Tool {
        var n: usize = 0;

        for ([_]Tool{ .fists, .bat, .chain, .axe, .hammer, .sword } ++ gun_list) |t| {
            if (f.has(t)) {
                out[n] = t;
                n += 1;
            }
        }

        return out[0..n];
    }

    pub fn phase(f: Fighter) f32 {
        const t = f.length();

        return if (t > 0) math.clamp01(f.timer / t) else 0;
    }

    pub fn length(f: Fighter) f32 {
        return switch (f.move) {
            .none => 0,
            .swing => clipLength(swingClip(f.tool, f.heavy)),
            .kick => clipLength(.kick),
            .grab => grab_time,
            .throw => clipLength(.throw),
            .block => clipLength(.block),
            .recoil => clipLength(.blocked),
            .swap => if (f.tool.gun()) draw_time else stow_time,
            .slam => clipLength(.slam),
        };
    }

    pub fn contactAt(f: Fighter) f32 {
        return switch (f.move) {
            .swing => clipContact(swingClip(f.tool, f.heavy)),
            .kick => kick_windup,
            .grab => clipContact(.grab),
            .throw => clipContact(.throw),
            .slam => clipContact(.slam),
            else => 0,
        };
    }

    pub fn charging(f: Fighter) bool {
        return f.move == .swing and f.charge > 0 and f.timer <= clipHold(swingClip(f.tool, f.heavy)) + 0.001;
    }

    pub fn leaning(f: Fighter) bool {
        return f.lean > 0.02;
    }

    pub fn updateLean(f: *Fighter, lean: bool, dt: f32) void {
        f.lean = if (lean) @min(1, f.lean + dt * lean_in) else @max(0, f.lean - dt * lean_out);
    }
};

pub const EventKind = enum(u8) { swing, whoosh, hit, kick, grab, choke, throw, shot, impact, knockout, disarm, miss, pickup, block, slam, escape, pellet, rocket, blast, wrecked, tyre };

pub const Event = struct {
    kind: EventKind,
    from: u8,
    to: u8 = none,
    tool: Tool = .fists,
    at: Vec3 = .{},
    dir: Vec3 = .{},
    amount: f32 = 0,
    heavy: bool = false,
    wheel: u8 = no_wheel,
};

pub const event_cap = 64;

pub const Field = struct {
    fighters: [slots]Fighter = @splat(.{}),
    events: [event_cap]Event = undefined,
    event_head: u32 = 0,
    tick: u32 = 0,
    seed: u32 = 1,
    pickups: [max_pickups]Pickup = @splat(.{}),
    pickup_count: u8 = 0,
    rockets: [max_rockets]Rocket = @splat(.{}),
    pieces: []const map.Piece = &.{},
    mixed: bool = false,
    unlimited_ammo: [slots]bool = initialAmmoPolicy(),

    fn initialAmmoPolicy() [slots]bool {
        var policy: [slots]bool = @splat(false);
        policy[race.player_slot] = true;
        return policy;
    }

    pub fn fighter(f: *const Field, slot: usize) Fighter {
        return if (slot < f.fighters.len) f.fighters[slot] else .{};
    }

    pub fn init(f: *Field, seed: u32, cars: []const vehicle.Vehicle) void {
        f.* = .{ .seed = seed | 1 };

        for (&f.fighters, 0..) |*fi, i| {
            if (i >= cars.len) break;

            f.give(i, pistol, 0);

            if (cars[i].twoWheeled()) {
                f.mixed = true;
                f.arm(i, melee_tools[hash(seed, @intCast(i), 7) % melee_tools.len]);
                fi.spare[pistol.weapon()] = gunSpec(pistol).mag;
            } else {
                f.arm(i, pistol);
            }
        }
    }

    pub fn arsenal(f: *Field, slot: usize) void {
        for (gun_list) |t| {
            f.give(slot, t, 0);
            f.fighters[slot].mags[t.weapon()] = gunSpec(t).mag;
            f.fighters[slot].spare[t.weapon()] = arsenal_spare;
        }
    }

    fn roll(f: *const Field, k: u32, salt: u32) Tool {
        const chance = unitRand(f.seed, k *% 31 +% salt, salt);

        if (f.mixed and (k +% salt) % 5 < 2) return melee_tools[hash(f.seed, k, salt +% 3) % melee_tools.len];

        var total: f32 = 0;

        for (gun_table) |g| total += g.rarity;

        var at = chance * total;

        for (gun_table, gun_list) |g, t| {
            at -= g.rarity;

            if (at <= 0) return t;
        }

        return pistol;
    }

    pub fn onRoad(f: *const Field) []const Pickup {
        return f.pickups[0..f.pickup_count];
    }

    pub fn arm(f: *Field, slot: usize, tool: Tool) void {
        const fi = &f.fighters[slot];

        if (!fi.has(tool)) f.give(slot, tool, 0);

        fi.tool = tool;

        if (!tool.gun()) fi.melee = tool;
    }

    pub fn give(f: *Field, slot: usize, tool: Tool, extra: u16) void {
        const fi = &f.fighters[slot];

        if (tool.gun()) {
            const k = tool.weapon();
            const g = gunSpec(tool);

            if (!fi.has(tool)) fi.mags[k] = g.mag;

            fi.spare[k] = @min(@max(g.spare, fi.spare[k]), fi.spare[k] +| extra);
        }

        fi.owned |= tool.bit();
    }

    pub fn emit(f: *Field, e: Event) void {
        f.events[f.event_head % event_cap] = e;
        f.event_head +%= 1;
    }

    pub fn eventsSince(f: *const Field, cursor: u32) EventIter {
        const start = if (f.event_head -% cursor > event_cap) f.event_head -% event_cap else cursor;

        return .{ .field = f, .at = start };
    }

    pub fn threatened(f: *const Field, slot: usize) ?f32 {
        for (f.fighters, 0..) |a, i| {
            if (i == slot or a.target != slot) continue;

            if (a.move == .swing or a.move == .kick) {
                if (a.timer < windupOf(a)) return a.side;
            }

            if (a.leaning() and a.tool.gun()) return a.side;
        }

        return null;
    }

    pub fn step(f: *Field, state: *race.State, cars: []vehicle.Vehicle, intents: []const Intent, dt: f32) void {
        f.tick +%= 1;

        const n = @min(slots, @min(cars.len, intents.len));

        for (0..n) |i| f.refresh(state, cars, i, dt);

        if (!state.driving() and state.phase != .running) return;

        for (0..n) |i| f.act(state, cars, i, intents[i], dt);

        for (0..n) |i| f.resolve(state, cars, i, intents[i], dt);

        f.fly(state, cars[0..n], dt);
        f.gather(state, cars[0..n], dt);
    }

    fn gather(f: *Field, state: *race.State, cars: []const vehicle.Vehicle, dt: f32) void {
        for (f.pickups[0..f.pickup_count], 0..) |*p, k| {
            if (p.wait > 0) {
                p.wait = @max(0, p.wait - dt);

                if (p.wait <= 0) p.tool = f.roll(@intCast(k), f.tick);

                continue;
            }

            for (cars, 0..) |car, i| {
                const fi = &f.fighters[i];
                const bike = car.twoWheeled();

                if (!bike and !p.tool.gun()) continue;
                if (fi.out or (bike and fi.move != .none) or car.down > 0 or !state.racing(i)) continue;
                if (!wants(fi.*, car, p.tool, i == race.player_slot) or !passed(car, p.pos)) continue;

                const fresh = !fi.has(p.tool);
                const empty_handed = fi.tool == .fists or (!bike and fi.tool == pistol and fresh);

                f.give(i, p.tool, if (p.tool.gun()) gunSpec(p.tool).mag else 0);

                if (empty_handed) f.arm(i, p.tool);
                p.wait = pickup_respawn;
                f.emit(.{ .kind = .pickup, .from = @intCast(i), .tool = p.tool, .at = p.pos });

                break;
            }
        }
    }

    fn refresh(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, dt: f32) void {
        const fi = &f.fighters[i];
        const crashed = state.crashed(i);

        if (crashed) {
            if (!fi.out) f.release(i);

            fi.out = true;
            fi.lean = 0;

            return;
        }

        if (fi.out) {
            fi.out = false;
            fi.health = max_health;
            fi.hull = 1;
            fi.burst = 0;
            fi.spin = 0;
            cars[i].flat = @splat(0);
            fi.move = .none;
            fi.timer = 0;
            fi.flinch = 0;
            fi.guard = guard_time * 3;
            fi.reload = 0;
            fi.lean = 0;
            fi.lock = none;

            for (gun_list) |t| {
                if (fi.has(t) and !gunSpec(t).rocket) fi.mags[t.weapon()] = gunSpec(t).mag;
            }

            if (cars[i].twoWheeled() and fi.tool.gun()) fi.tool = fi.melee;
        }

        fi.flinch = @max(0, fi.flinch - dt);
        fi.guard = @max(0, fi.guard - dt);
        fi.shot = @max(0, fi.shot - dt);

        if (fi.reload > 0) {
            fi.reload -= dt;

            if (fi.reload <= 0) {
                fi.reload = 0;

                if (fi.tool.gun()) f.refill(i, endless(cars[i], fi.tool));
            }
        }
    }

    fn refill(f: *Field, i: usize, free: bool) void {
        const fi = &f.fighters[i];
        const k = fi.tool.weapon();
        const full = gunSpec(fi.tool).mag;

        if (free) {
            fi.mags[k] = full;

            return;
        }

        if (f.unlimited_ammo[i]) {
            fi.mags[k] = full;

            return;
        }

        const take = @min(full -| fi.mags[k], fi.spare[k]);

        fi.mags[k] += take;

        if (fi.spare[k] < arsenal_spare) fi.spare[k] -= take;
    }

    fn pick(f: *Field, i: usize, in: Intent) ?Tool {
        const fi = f.fighters[i];
        var list: [tool_count]Tool = undefined;
        const own = fi.carried(&list);

        if (in.draw) |t| return if (fi.has(t)) t else null;
        if (in.select) |k| return if (k < category_count) fi.after(@fromBackingInt(@intCast(k))) else null;

        if (in.cycle == 0) return null;

        const at: i32 = @intCast(std.mem.indexOfScalar(Tool, own, fi.tool) orelse 0);

        return own[@intCast(@mod(at + in.cycle, @as(i32, @intCast(own.len))))];
    }

    pub fn swapTo(f: *Field, i: usize, tool: Tool) void {
        const fi = &f.fighters[i];

        if (tool == fi.tool) return;

        fi.picked[@backingInt(categoryOf(fi.tool))] = fi.tool;
        fi.tool = tool;

        if (!tool.gun()) fi.melee = tool;

        fi.reload = 0;
        fi.burst = 0;
        fi.spin = 0;
        fi.move = .swap;
        fi.timer = 0;
        fi.target = none;
    }

    fn act(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, in: Intent, dt: f32) void {
        const fi = &f.fighters[i];
        const car = cars[i];

        if (fi.out or !state.racing(i) or !state.canDrive(i)) {
            fi.updateLean(false, dt);

            return;
        }

        if (!car.twoWheeled()) return f.drive(state, cars, i, in, dt);

        if (fi.held_by != none) return f.struggle(cars, i, in);

        if (fi.flinch > flinch_time * 0.5 or car.down > 0) return;

        f.track(cars, i, in, dt);

        if (car.rush.spinning() or car.rush.roll_goal != 0) return;

        if (!fi.busy() or fi.move == .swap) {
            if (f.pick(i, in)) |tool| f.swapTo(i, tool);
        }

        if (in.block and !fi.busy()) return f.begin(cars, i, .block, f.guardSide(cars, i, in.side));

        if (fi.tool.gun()) {
            const melee_wanted = in.attack or in.kick or in.grab;

            if (!melee_wanted) {
                if (fi.move == .none) f.trigger(state, cars, i, in, true, dt);

                return;
            }

            if (fi.move == .swap) fi.move = .none;

            if (fi.busy()) return;

            fi.tool = if (fi.has(fi.melee)) fi.melee else .fists;
            fi.reload = 0;
        }

        if (fi.move == .grab) {
            if (!f.holding(i)) return;

            if (in.attack) f.finish(i, .slam) else if (in.kick or in.grab) f.finish(i, .throw);

            return;
        }

        if (fi.busy()) return;

        if (in.grab) {
            const side = f.pickSide(cars, i, in.side, grab_reach);

            f.begin(cars, i, .grab, side);
        } else if (in.kick) {
            f.begin(cars, i, .kick, f.pickSide(cars, i, in.side, kick_reach));
        } else if (in.attack) {
            f.begin(cars, i, .swing, f.pickSide(cars, i, in.side, spec(fi.tool).reach));
        }
    }

    fn begin(f: *Field, cars: []vehicle.Vehicle, i: usize, move: Move, side: f32) void {
        const fi = &f.fighters[i];

        if (move != .block) fi.reload = 0;

        fi.move = move;
        fi.side = side;
        fi.timer = 0;
        fi.struck = false;
        fi.heavy = false;
        fi.charge = 0;
        fi.target = if (move == .block) none else f.nearestOn(cars, i, side, reachOf(fi.*, move) + 0.6);

        if (move == .block) return;

        const kind: EventKind = switch (move) {
            .kick => .kick,
            .grab => .grab,
            .throw => .throw,
            else => .swing,
        };

        if (move != .throw) f.emit(.{ .kind = kind, .from = @intCast(i), .to = fi.target, .tool = fi.tool, .at = riderAt(cars[i]), .dir = lateral(cars[i]).scale(side) });
    }

    pub fn holding(f: *const Field, i: usize) bool {
        const fi = f.fighters[i];

        return fi.move == .grab and fi.target != none and f.fighters[fi.target].held_by == i;
    }

    fn finish(f: *Field, i: usize, move: Move) void {
        const fi = &f.fighters[i];

        fi.move = move;
        fi.timer = 0;
        fi.struck = false;
    }

    fn struggle(f: *Field, cars: []const vehicle.Vehicle, i: usize, in: Intent) void {
        const fi = &f.fighters[i];
        const holder = fi.held_by;

        if (f.fighters[holder].move != .grab) return;

        if (in.attack or in.block or in.kick or in.grab) fi.escape += escape_press;

        if (fi.escape < 1) return;

        f.release(holder);
        f.fighters[holder].move = .recoil;
        fi.escape = 0;
        fi.guard = guard_time;
        f.emit(.{ .kind = .escape, .from = @intCast(i), .to = holder, .at = riderAt(cars[i]) });
    }

    fn drag(cars: []vehicle.Vehicle, i: usize, j: usize, side: f32, dt: f32) void {
        const across = lateral(cars[i]);
        const along = cars[i].forward();
        const rel = cars[j].pos.sub(cars[i].pos);
        const k = @min(1, dt * 11);
        const wide = (rel.dot(across) * side - grab_gap) * side * k * 0.5;
        const deep = rel.dot(along) * k * 0.5;
        const pull = across.scale(wide).add(along.scale(deep));
        const pace = (cars[i].speed + cars[j].speed) * 0.5;

        cars[i].pos = cars[i].pos.add(pull);
        cars[j].pos = cars[j].pos.sub(pull);
        cars[i].speed = pace;
        cars[j].speed = pace;
        cars[j].side *= 1 - k;
        cars[i].lean *= 1 - k;
        cars[j].lean *= 1 - k;
        cars[j].yaw += std.math.atan2(@sin(cars[i].yaw - cars[j].yaw), @cos(cars[i].yaw - cars[j].yaw)) * k;
    }

    fn trigger(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, in: Intent, ready: bool, dt: f32) void {
        const fi = &f.fighters[i];
        const g = gunSpec(fi.tool);
        const k = fi.tool.weapon();
        const free = endless(cars[i], fi.tool);
        const unlimited = f.unlimited_ammo[i];
        const stocked = free or unlimited or fi.spare[k] > 0;

        if (g.spinup > 0) fi.spin = if (in.fire and ready and fi.reload <= 0 and fi.mags[k] > 0) @min(g.spinup, fi.spin + dt) else @max(0, fi.spin - dt * 2);

        if (fi.reload > 0) return;

        if (fi.mags[k] == 0 and !stocked) return f.swapTo(i, fallback(fi.*, cars[i]));

        if (fi.mags[k] == 0 or (in.reload and fi.mags[k] < g.mag and stocked)) {
            if (fi.flinch > 0) return;

            fi.reload = g.reload;
            fi.burst = 0;

            return;
        }

        if (!ready or fi.shot > 0) return;

        if (fi.burst == 0) {
            if (!in.fire) return;

            fi.burst = g.burst;
        }

        fi.burst -= 1;

        fi.mags[k] -= 1;

        if (fi.mags[k] == 0) fi.burst = 0;

        fi.shot = if (fi.burst > 0) g.burst_gap else g.interval;
        f.shoot(state, cars, i, in.camera_aim);
    }

    fn fallback(fi: Fighter, car: vehicle.Vehicle) Tool {
        var k = std.mem.indexOfScalar(Tool, &gun_list, fi.tool) orelse 0;

        for (1..gun_count) |_| {
            k = (k + 1) % gun_count;

            if (fi.loaded(gun_list[k]) and !gunSpec(gun_list[k]).rocket) return gun_list[k];
        }

        if (!car.twoWheeled()) return pistol;

        return if (fi.has(fi.melee)) fi.melee else .fists;
    }

    fn lockScore(cars: []const vehicle.Vehicle, i: usize, j: usize, look: f32, range: f32) ?[2]f32 {
        const rel = cars[j].pos.sub(cars[i].pos);
        const dist = rel.flatLength();

        if (dist > range or dist < 0.2 or @abs(rel.y) > 8) return null;

        const bearing = std.math.atan2(rel.x, rel.z) - cars[i].yaw;
        const angle = std.math.atan2(@sin(bearing), @cos(bearing));

        if (@abs(angle) > lock_cone) return null;

        const off = angle - look;

        return .{ @abs(std.math.atan2(@sin(off), @cos(off))) * 14 + dist, angle };
    }

    fn track(f: *Field, cars: []const vehicle.Vehicle, i: usize, in: Intent, dt: f32) void {
        const fi = &f.fighters[i];

        if (!fi.tool.gun()) {
            fi.lock = none;
            fi.lock_time = 0;
            fi.wheel = no_wheel;

            return;
        }

        const range = @min(lock_range, gunSpec(fi.tool).range);
        const look: f32 = if (@abs(in.aim_yaw) > 0.35) in.aim_yaw else 0;
        var best: u8 = none;
        var best_score: f32 = 1e9;
        var kept: ?[2]f32 = null;

        for (cars, 0..) |_, j| {
            if (j == i or j >= slots or f.fighters[j].out) continue;

            const score = lockScore(cars, i, j, look, range) orelse continue;

            if (j == fi.lock) kept = score;

            if (score[0] < best_score) {
                best_score = score[0];
                best = @intCast(j);
            }
        }

        var next = if (kept) |k| (if (k[0] < best_score + 7) fi.lock else best) else best;

        if (in.next_target and kept != null) {
            var after: f32 = 1e9;
            var first: f32 = 1e9;
            var chosen: u8 = none;
            var wrap: u8 = fi.lock;

            for (cars, 0..) |_, j| {
                if (j == i or j >= slots or j == fi.lock or f.fighters[j].out) continue;

                const score = lockScore(cars, i, j, look, range) orelse continue;

                if (score[1] > kept.?[1] and score[1] < after) {
                    after = score[1];
                    chosen = @intCast(j);
                }

                if (score[1] < first) {
                    first = score[1];
                    wrap = @intCast(j);
                }
            }

            next = if (chosen != none) chosen else wrap;
            fi.lock_time = 0;
        }

        if (next != fi.lock) fi.lock_time = 0 else if (next != none) fi.lock_time += dt;

        fi.lock = next;
        fi.wheel = if (next != none and in.aim_pitch < wheel_look_bike) nearestWheel(cars[next], f.muzzleOf(cars[i], i), math.lookDir(cars[i].yaw + in.aim_yaw, 0)) else no_wheel;
    }

    pub fn muzzleOf(f: *const Field, car: vehicle.Vehicle, i: usize) Vec3 {
        const fi = f.fighters[i];

        if (!car.twoWheeled()) return windowMuzzle(car);

        const side: f32 = if (fi.side > 0) 1 else -1;

        if (fi.tool.gun() and gunSpec(fi.tool).pose == .shoulder) return riderAt(car).add(lateral(car).scale(-0.3)).add(car.forward().scale(0.8)).add(.{ .y = 0.34 });

        return riderAt(car).add(lateral(car).scale(side * 0.55)).add(car.forward().scale(0.35));
    }

    pub fn aimPoint(f: *const Field, cars: []const vehicle.Vehicle, i: usize) ?Vec3 {
        const fi = f.fighters[i];

        if (fi.lock == none) return null;

        const target = cars[fi.lock];

        if (fi.wheel != no_wheel) return target.wheelAt(fi.wheel);

        return riderAt(target).add(.{ .y = if (cars[i].twoWheeled()) -0.25 else -0.3 });
    }

    pub fn crosshairPoint(f: *const Field, cars: []const vehicle.Vehicle, i: usize, eye: Vec3, dir: Vec3) Vec3 {
        const gun = gunSpec(f.fighters[i].tool);
        const from = if (gun.rocket) carRocketMuzzle(cars[i]) else f.muzzleOf(cars[i], i);
        // Ignore the space behind the window, then intersect the camera
        // ray with the weapon's range sphere centred on its true muzzle.
        const offset = from.sub(eye);
        const along = offset.dot(dir);
        const side = offset.sub(dir.scale(along));
        const start = @max(0.05, along + 0.05);
        const origin = eye.add(dir.scale(start));
        const reach = @max(0, along + @sqrt(@max(0, gun.range * gun.range - side.dot(side))) - start);
        return f.cast(cars, i, origin, dir, f.worldReach(origin, dir, reach)).at;
    }

    fn worldReach(f: *const Field, origin: Vec3, dir: Vec3, range: f32) f32 {
        const limit = if (movement.raycast(f.pieces, origin, dir, range)) |hit| hit.t else range;
        // Match the asphalt lift in models.zig. Unpaved shoulders keep the
        // collision terrain, and nothing can extend a shot through cover.
        switch (terrain.current) {
            .forest_race, .desert_race, .neon_race => {
                if (terrain.raycast(origin.sub(.{ .y = 0.065 }), dir, limit)) |t| {
                    const p = origin.add(dir.scale(t));
                    if (terrain.onRoad(p.x, p.z)) return t;
                }
            },
            else => {},
        }
        return limit;
    }

    fn shoot(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, camera_aim: ?Vec3) void {
        const fi = &f.fighters[i];
        const car = cars[i];
        const g = gunSpec(fi.tool);
        const bike = car.twoWheeled();

        if (bike and fi.lock != none) fi.side = if (cars[fi.lock].pos.sub(car.pos).dot(lateral(car)) >= 0) 1 else -1;

        const muzzle = if (g.rocket and !bike) carRocketMuzzle(car) else f.muzzleOf(car, i);
        var dir = if (bike) car.forward() else math.lookDir(car.yaw + fi.aim_yaw, fi.aim_pitch);
        const manual = !bike and camera_aim != null;
        if (manual) {
            const delta = camera_aim.?.sub(muzzle);
            const distance = delta.length();
            if (!(distance > 0.001)) return;
            if (state.referee) {
                // The packet supplies a point, never a hit. Allow the camera
                // offset and quantised look angles, but reject a shot pointing
                // behind the driver or far outside the requested sightline.
                const depth = delta.dot(dir);
                if (depth < -0.15 or distance > g.range + 6 or delta.sub(dir.scale(depth)).length() > 3.5 + 0.12 * distance) return;
            }
            dir = delta.scale(1 / distance);
            if (g.rocket) return f.launch(cars, i, muzzle, dir, false);
        } else if (f.aimPoint(cars, i)) |at| {
            const to = at.sub(muzzle).normalize();

            dir = if (bike or fi.wheel != no_wheel) to else dir.lerp(to, 0.65).normalize();
        }

        if (g.rocket) {
            const from = if (bike) muzzle else carRocketMuzzle(car);

            return f.launch(cars, i, from, if (f.aimPoint(cars, i)) |at| at.sub(from).normalize() else dir, true);
        }

        const reach = if (fi.lock != none) cars[fi.lock].pos.distance(car.pos) else g.range;
        const pace = math.clamp01(@abs(car.speed) / @max(car.topSpeed(), 1));
        const settle: f32 = if (bike and fi.lock_time < lock_settle) 0.03 else 0;
        const wander: f32 = if (manual) 0 else if (g.pellets > 1) 0.015 + pace * 0.015 else g.spread * 0.7 + math.clamp01(reach / g.range) * (if (g.spread < 0.02) @as(f32, 0.012) else 0.05) + pace * (if (g.spread < 0.02) @as(f32, 0.008) else 0.022) + settle;
        const salt: u32 = @intCast(i * 64);
        const yaw = std.math.atan2(dir.x, dir.z) + (unitRand(f.seed, f.tick, salt) - 0.5) * 2 * wander;
        const pitch = std.math.asin(std.math.clamp(dir.y, -1, 1)) + (unitRand(f.seed, f.tick, salt + 1) - 0.5) * wander * (if (fi.wheel != no_wheel) @as(f32, 0.35) else 1);
        var dealt: [slots]f32 = @splat(0);
        var flats: [slots]u8 = @splat(0);
        var ends: [slots]Vec3 = @splat(.{});
        var first: Hit = .{};

        for (0..g.pellets) |k| {
            var a = yaw;
            var b = pitch;

            if (g.pellets > 1 and (!manual or k != 0)) {
                const turn = unitRand(f.seed, f.tick, salt +% 2 +% @as(u32, @intCast(k)) * 2) * std.math.tau;
                const out = @sqrt(unitRand(f.seed, f.tick, salt +% 3 +% @as(u32, @intCast(k)) * 2)) * g.spread;

                a += @cos(turn) * out;
                b += @sin(turn) * out * 0.6;
            }

            const ray = if (manual and k == 0) dir else math.lookDir(a, b);
            // Recast from the window on the authoritative simulation. A
            // camera sightline above a fence cannot shoot through that fence.
            const range = if (manual or (!bike and state.referee and state.external[i])) f.worldReach(muzzle, ray, g.range) else g.range;
            const hit = f.cast(cars, i, muzzle, ray, range);

            if (k == 0 or (!manual and first.victim == none and hit.victim != none)) first = hit;

            if (k > 0 and k < 5) f.emit(.{ .kind = .pellet, .from = @intCast(i), .to = hit.victim, .tool = fi.tool, .at = muzzle, .dir = muzzle.add(ray.scale(hit.distance)) });

            if (hit.victim == none) continue;

            const j = hit.victim;
            const far: f32 = if (g.pellets > 1) 1 - 0.6 * math.clamp01((hit.distance - g.range * 0.4) / (g.range * 0.6)) else 1;

            dealt[j] += g.damage * far * (if (hit.wheel != no_wheel) tyre_damage else 1);
            ends[j] = hit.at;

            if (hit.wheel != no_wheel) flats[j] |= @as(u8, 1) << @intCast(hit.wheel);
        }

        for (&dealt, 0..) |*d, j| {
            if (j < cars.len and (f.fighters[j].guard > 0 or cars[j].rush.immune())) d.* = 0;
        }

        f.emit(.{ .kind = .shot, .from = @intCast(i), .to = first.victim, .tool = fi.tool, .at = muzzle, .dir = first.at, .amount = if (first.victim == none) 0 else dealt[first.victim] });

        const tool = fi.tool;

        for (0..slots) |j| {
            if (dealt[j] <= 0) continue;

            const victim: u8 = @intCast(j);
            const side: f32 = if (lateral(cars[j]).dot(ends[j].sub(muzzle)) >= 0) 1 else -1;

            for (0..4) |w| {
                if (flats[j] & (@as(u8, 1) << @intCast(w)) != 0) f.puncture(cars, i, victim, @intCast(w));
            }

            f.harm(state, cars, i, victim, dealt[j], side, g.wobble, ends[j], tool);
        }
    }

    fn puncture(f: *Field, cars: []vehicle.Vehicle, from: usize, to: u8, wheel: u8) void {
        const target = f.fighters[to];

        if (target.out or target.guard > 0 or cars[to].rush.immune()) return;

        if (cars[to].puncture(wheel)) f.emit(.{ .kind = .tyre, .from = @intCast(from), .to = to, .tool = f.fighters[from].tool, .at = cars[to].wheelAt(wheel), .wheel = wheel });
    }

    fn harm(f: *Field, state: *race.State, cars: []vehicle.Vehicle, from: usize, to: u8, amount: f32, side: f32, wobble: f32, at: Vec3, tool: Tool) void {
        const target = &f.fighters[to];

        if (target.out or target.guard > 0 or cars[to].rush.immune()) return;

        const mercy: f32 = if (from == to or person(state, from)) 1 else if (person(state, to)) bot_damage[@backingInt(state.config.difficulty)] else rival_damage;

        target.hull = @max(0, target.hull - amount * mercy / hullOf(cars[to]));
        target.last_hit_by = @intCast(from);
        f.jolt(cars, from, to, side, 0, wobble);

        if (target.hull <= 0.001) f.wreck(state, cars, from, to, at, tool);
    }

    fn wreck(f: *Field, state: *race.State, cars: []vehicle.Vehicle, from: usize, to: u8, at: Vec3, tool: Tool) void {
        const car = &cars[to];
        const away = car.center().sub(at);
        const flat = Vec3{ .x = away.x, .z = away.z };
        const push = if (flat.length() > 0.05) flat.normalize() else lateral(car.*);
        const vel = car.forward().scale(car.speed * 0.6).add(push.scale(if (gunSpec(tool).rocket) @as(f32, 11) else 4)).add(.{ .y = if (gunSpec(tool).rocket) @as(f32, 7) else 4 });

        if (!rush.blow(state, car, to, from, vel)) return;

        state.racers[to].out = wreck_respawn;
        car.rush.wreck = wreck_respawn + 0.3;
        f.fighters[to].hull = 0;
        f.release(to);

        if (f.fighters[to].held_by != none) f.release(f.fighters[to].held_by);

        if (from != to) f.fighters[from].knockouts += 1;

        knocked[to] = true;
        f.emit(.{ .kind = .wrecked, .from = @intCast(from), .to = to, .tool = tool, .at = car.center(), .dir = vel });
    }

    fn launch(f: *Field, cars: []const vehicle.Vehicle, i: usize, muzzle: Vec3, dir: Vec3, guided: bool) void {
        const fi = f.fighters[i];
        var free: usize = 0;

        for (f.rockets, 0..) |r, k| {
            if (!r.active) {
                free = k;

                break;
            }

            if (r.life < f.rockets[free].life) free = k;
        }

        const speed = rocket_speed + @max(0, cars[i].speed * cars[i].forward().dot(dir));
        const target = if (guided) fi.lock else none;
        const wheel = if (guided) fi.wheel else no_wheel;

        f.rockets[free] = .{ .active = true, .from = @intCast(i), .target = target, .wheel = wheel, .life = rocket_life, .pos = muzzle, .prev = muzzle, .vel = dir.scale(speed) };
        f.emit(.{ .kind = .rocket, .from = @intCast(i), .to = target, .tool = fi.tool, .at = muzzle, .dir = dir });
    }

    fn home(f: *const Field, r: *Rocket, cars: []const vehicle.Vehicle, speed: f32, dt: f32) void {
        if (r.target == none or r.target >= cars.len or f.fighters[r.target].out) return;

        const mark = if (r.wheel != no_wheel) cars[r.target].wheelAt(r.wheel) else cars[r.target].center();
        const want = mark.sub(r.pos).normalize();
        const heading = r.vel.scale(1 / @max(speed, 0.001));

        if (heading.dot(want) > 0.55) r.vel = heading.lerp(want, @min(1, rocket_turn * dt)).normalize().scale(speed);
    }

    pub fn shadowRocket(f: *Field, cars: []const vehicle.Vehicle, e: Event) void {
        const speed = rocket_speed + @max(0, cars[e.from].speed * cars[e.from].forward().dot(e.dir));

        for (&f.rockets) |*r| {
            if (r.active) continue;

            r.* = .{ .active = true, .from = e.from, .target = e.to, .life = rocket_life, .pos = e.at, .prev = e.at, .vel = e.dir.scale(speed) };

            return;
        }
    }

    pub fn endRocket(f: *Field, from: u8, at: Vec3) void {
        var nearest: ?*Rocket = null;

        for (&f.rockets) |*r| {
            if (!r.active or r.from != from) continue;
            if (nearest == null or r.pos.distance(at) < nearest.?.pos.distance(at)) nearest = r;
        }

        if (nearest) |r| r.active = false;
    }

    pub fn glide(f: *Field, cars: []const vehicle.Vehicle, dt: f32) void {
        for (&f.rockets) |*r| {
            if (!r.active) continue;

            r.prev = r.pos;
            r.life -= dt;

            const speed = r.vel.length();

            f.home(r, cars, speed, dt);
            r.pos = r.pos.add(r.vel.scale(dt));

            if (r.life <= -0.3 or solid(f.pieces, r.pos)) r.active = false;
        }
    }

    pub fn feel(f: *Field, cars: []vehicle.Vehicle, e: Event) void {
        if (e.from >= cars.len or e.to >= cars.len) return;

        const s = spec(e.tool);
        const force: [2]f32 = switch (e.kind) {
            .impact => .{ kick_shove, 0.2 },
            .hit => .{ s.shove * (if (e.heavy) heavy_shove else 1), s.wobble * (if (e.heavy) heavy_wobble else 1) },
            .throw => .{ throw_shove, 0.55 },
            .slam => .{ 1.5, 0.55 },
            .shot => .{ 0, if (e.amount > 0) gunSpec(e.tool).wobble else 0 },
            else => return,
        };
        const side: f32 = if (cars[e.to].pos.sub(cars[e.from].pos).dot(lateral(cars[e.from])) >= 0) 1 else -1;

        f.jolt(cars, e.from, e.to, side, force[0], force[1]);
    }

    fn fly(f: *Field, state: *race.State, cars: []vehicle.Vehicle, dt: f32) void {
        for (&f.rockets) |*r| {
            if (!r.active) continue;

            r.prev = r.pos;
            r.life -= dt;

            const speed = r.vel.length();

            f.home(r, cars, speed, dt);

            const step_len = speed * dt;
            const dir = r.vel.normalize();
            var best = step_len;
            var victim: u8 = none;

            for (cars, 0..) |other, j| {
                if (j == r.from or j >= slots or f.fighters[j].out or !other.alive() or other.rush.wrecked()) continue;

                if (rayBox(r.pos, dir, other, best)) |d| {
                    best = d;
                    victim = @intCast(j);
                }
            }

            var struck = victim != none;
            const samples: usize = @intFromFloat(@ceil(step_len / 0.5));

            for (1..samples + 1) |k| {
                const d = step_len * @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(samples));

                if (d > best) break;

                if (solid(f.pieces, r.pos.add(dir.scale(d)))) {
                    best = d;
                    victim = none;
                    struck = true;

                    break;
                }
            }

            r.pos = r.pos.add(dir.scale(best));

            if (struck or r.life <= 0) {
                r.active = false;
                f.explode(state, cars, r.from, r.pos, victim);
            }
        }
    }

    fn explode(f: *Field, state: *race.State, cars: []vehicle.Vehicle, from: u8, at: Vec3, direct: u8) void {
        f.emit(.{ .kind = .blast, .from = from, .to = direct, .tool = boomer, .at = at, .amount = splash_range });

        if (direct != none) {
            const target = &f.fighters[direct];

            if (!target.out and target.guard <= 0) f.wreck(state, cars, from, direct, at, boomer);
        }

        for (cars, 0..) |car, j| {
            if (j >= slots or j == direct or f.fighters[j].out or !car.alive()) continue;

            const gap = car.center().sub(at);
            const d = @max(0, gap.length() - car.spec().width * 0.5);

            if (d > splash_range) continue;

            const k = math.clamp01((d - 0.8) / (splash_range - 0.8));
            const side: f32 = if (lateral(car).dot(gap) >= 0) 1 else -1;
            const wobble = gunSpec(boomer).wobble * (1 - k * 0.7);

            if (j == from) {
                f.jolt(cars, j, @intCast(j), side, 0, wobble * 0.5);

                continue;
            }

            const hurt = splash_near + (splash_far - splash_near) * k;

            cars[j].side -= lateral(car).scale(side).dot(car.right()) * -5 * (1 - k) * (if (car.twoWheeled()) @as(f32, 1) else 0.4);
            f.harm(state, cars, from, @intCast(j), hurt, side, wobble, at, boomer);
        }
    }

    fn jolt(f: *Field, cars: []vehicle.Vehicle, from: usize, to: u8, side: f32, shove: f32, wobble: f32) void {
        const target = &f.fighters[to];
        const car = &cars[to];
        const push = lateral(cars[from]).scale(side);
        const push_side = -push.dot(car.right());

        if (wobble > 0.1) {
            target.reload = 0;

            if (target.move == .grab or target.move == .throw or target.move == .slam) f.release(to);

            if (target.held_by != none and target.held_by != from) f.release(target.held_by);

            target.flinch = flinch_time;
            target.flinch_side = if (push_side >= 0) 1 else -1;

            if (target.move == .swing or target.move == .kick or target.move == .block) {
                if (target.move == .block or target.timer < windupOf(target.*) * 0.6) {
                    target.move = .none;
                    target.timer = 0;
                }
            }

            if (car.twoWheeled()) {
                car.lean += push_side * wobble;
                car.yaw_kick += push_side * wobble * 0.6;
            } else {
                car.yaw_kick += push_side * wobble * 0.5;
            }

            car.impact = @max(car.impact, @min(1, wobble * 1.6));
        }

        if (shove > 0) car.side -= push_side * shove * (if (car.twoWheeled()) @as(f32, 1) else 0.35);
    }

    fn guardSide(f: *const Field, cars: []const vehicle.Vehicle, i: usize, wanted: f32) f32 {
        for (f.fighters, 0..) |a, k| {
            if (k == i or a.target != i or (a.move != .swing and a.move != .kick)) continue;

            return if (cars[k].pos.sub(cars[i].pos).dot(lateral(cars[i])) >= 0) 1 else -1;
        }

        return f.pickSide(cars, i, wanted, 2.4);
    }

    fn drive(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, in: Intent, dt: f32) void {
        const fi = &f.fighters[i];

        fi.updateLean(in.lean, dt);
        fi.aim_yaw = clampAim(in.aim_yaw);
        fi.aim_pitch = clampPitch(in.aim_pitch);
        fi.side = 1;

        if (!fi.busy() or fi.move == .swap) {
            const asked = if (in.select) |k| k == @backingInt(Category.guns) else false;

            if (in.draw) |tool| {
                if (tool.gun() and fi.has(tool)) f.swapTo(i, tool);
            } else if (asked or in.cycle != 0) {
                if (fi.nextGun(if (asked) 1 else in.cycle)) |tool| f.swapTo(i, tool);
            }
        }

        if (!fi.tool.gun()) f.arm(i, pistol);

        fi.target = if (fi.lean > 0.5) f.aimedAt(cars, i) else none;
        fi.lock = if (fi.lean > 0.5) f.assisted(cars, i) else none;

        if (fi.lock != none) fi.target = fi.lock;

        fi.wheel = no_wheel;

        if (fi.lock != none) {
            const rel = cars[fi.lock].center().sub(windowMuzzle(cars[i]));

            if (fi.aim_pitch < std.math.atan2(rel.y, @max(rel.flatLength(), 0.1)) - wheel_look_car) fi.wheel = nearestWheel(cars[fi.lock], windowMuzzle(cars[i]), math.lookDir(cars[i].yaw + fi.aim_yaw, fi.aim_pitch));
        }

        if (fi.move != .none) return;

        f.trigger(state, cars, i, in, fi.lean >= 0.85 and fi.flinch <= flinch_time * 0.6, dt);
    }

    fn assisted(f: *const Field, cars: []const vehicle.Vehicle, i: usize) u8 {
        const fi = f.fighters[i];
        const direct = f.aimedAt(cars, i);

        if (direct != none) return direct;

        const muzzle = windowMuzzle(cars[i]);
        const dir = math.lookDir(cars[i].yaw + fi.aim_yaw, fi.aim_pitch);
        const range = @min(lock_range, gunSpec(fi.tool).range);
        var best: f32 = @cos(assist_cone);
        var victim: u8 = none;

        for (cars, 0..) |other, j| {
            if (j == i or j >= slots or f.fighters[j].out or !other.alive()) continue;

            const to = riderAt(other).add(.{ .y = -0.3 }).sub(muzzle);

            if (to.length() > range) continue;

            const facing = to.normalize().dot(dir);

            if (facing > best) {
                best = facing;
                victim = @intCast(j);
            }
        }

        return victim;
    }

    fn cast(f: *const Field, cars: []const vehicle.Vehicle, i: usize, muzzle: Vec3, dir: Vec3, range: f32) Hit {
        var out: Hit = .{ .distance = range };

        for (cars, 0..) |other, j| {
            if (j == i or j >= slots or f.fighters[j].out or !other.alive() or other.rush.wrecked()) continue;

            if (rayBox(muzzle, dir, other, out.distance)) |d| {
                out.distance = d;
                out.victim = @intCast(j);
                out.wheel = no_wheel;
            }

            for (0..other.wheelCount()) |w| {
                const hub = other.wheelAt(w).sub(muzzle);
                const along = hub.dot(dir);

                if (along <= 0 or along > range) continue;

                const r = other.spec().wheel * 1.1;

                if (hub.sub(dir.scale(along)).length() > r) continue;

                if (along - r - other.spec().width * 0.5 - 0.2 > out.distance) continue;
                if (out.victim != none and out.victim != j and along > out.distance) continue;

                out.distance = @min(out.distance, along);
                out.victim = @intCast(j);
                out.wheel = @intCast(w);
            }
        }

        out.at = muzzle.add(dir.scale(out.distance));

        return out;
    }

    fn resolve(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, in: Intent, dt: f32) void {
        const fi = &f.fighters[i];

        if (fi.move == .none) return;

        if (fi.out or (cars[i].twoWheeled() and cars[i].down > 0)) {
            f.release(i);

            return;
        }

        if (fi.move == .swing and !fi.struck) {
            const hold = clipHold(swingClip(fi.tool, fi.heavy));
            const reached = fi.timer <= hold + 0.001 and fi.timer + dt >= hold;

            if (reached and in.attack_held and fi.charge < charge_max) {
                fi.timer = hold;
                fi.charge += dt;

                if (fi.charge >= charge_min) fi.heavy = true;

                return;
            }
        }

        const before = fi.timer;

        fi.timer += dt;

        if ((fi.move == .swing or fi.move == .kick) and before < windupOf(fi.*) and fi.timer >= windupOf(fi.*)) {
            f.emit(.{ .kind = .whoosh, .from = @intCast(i), .tool = if (fi.move == .kick) .fists else fi.tool, .at = riderAt(cars[i]), .amount = if (fi.move == .kick) 1 else 0 });
        }

        switch (fi.move) {
            .swing, .kick => {
                const windup = windupOf(fi.*);
                const active = if (fi.move == .kick) kick_active else swing_active;

                if (fi.target != none and fi.timer < windup + active and !fi.struck) {
                    const rel = cars[fi.target].pos.sub(cars[i].pos);
                    const lat = rel.dot(lateral(cars[i])) * fi.side;

                    if (lat > reachOf(fi.*, fi.move) * 0.6 and lat < reachOf(fi.*, fi.move) + 1.4) cars[i].side = std.math.clamp(cars[i].side - fi.side * lunge * dt, -lunge_cap, lunge_cap);
                }

                if (!fi.struck and fi.timer >= windup and fi.timer <= windup + active) {
                    if (f.contact(cars, i, reachOf(fi.*, fi.move))) |j| {
                        fi.struck = true;
                        f.strike(state, cars, i, j);
                    }
                }

                if (fi.timer >= windup + active and !fi.struck) {
                    fi.struck = true;
                    f.emit(.{ .kind = .miss, .from = @intCast(i), .tool = fi.tool, .at = riderAt(cars[i]) });
                }
            },
            .grab => {
                if (fi.target == none or f.fighters[fi.target].out) {
                    if (fi.timer >= clipLength(.grab_miss)) return f.release(i);

                    if (fi.timer < clipContact(.grab) or fi.timer > clipContact(.grab) + 0.12) return;

                    if (f.contact(cars, i, grab_reach)) |j| {
                        if (f.fighters[j].held_by == none and f.fighters[j].guard <= 0) {
                            fi.target = j;
                            f.fighters[j].held_by = @intCast(i);
                            f.fighters[j].escape = 0;
                            fi.timer = 0;
                            f.emit(.{ .kind = .choke, .from = @intCast(i), .to = j, .at = riderAt(cars[j]) });
                        }
                    }

                    return;
                }

                const j = fi.target;

                if (f.fighters[j].held_by != i) {
                    if (fi.timer >= clipLength(.grab_miss)) return f.release(i);

                    if (fi.timer < clipContact(.grab) or fi.timer > clipContact(.grab) + 0.12) return;

                    if (f.contact(cars, i, grab_reach)) |k| {
                        if (k == j and f.fighters[j].held_by == none and f.fighters[j].guard <= 0) {
                            f.fighters[j].held_by = @intCast(i);
                            f.fighters[j].escape = 0;
                            fi.timer = 0;
                            f.emit(.{ .kind = .choke, .from = @intCast(i), .to = j, .at = riderAt(cars[j]) });
                        }
                    }

                    return;
                }

                const rel = cars[j].pos.sub(cars[i].pos);

                if (rel.flatLength() > grab_break or !cars[j].twoWheeled() or @max(cars[i].impact, cars[j].impact) > 0.55) return f.release(i);

                if (fi.timer >= grab_time) return f.finish(i, .throw);

                drag(cars, i, j, fi.side, dt);
                f.fighters[j].escape = @max(0, f.fighters[j].escape - escape_fade * dt);

                if (@floor(fi.timer / strain_every) != @floor(before / strain_every)) f.emit(.{ .kind = .choke, .from = @intCast(i), .to = j, .at = riderAt(cars[j]) });

                f.damage(cars, i, j, choke_rate * dt, fi.side, 0, 0, riderAt(cars[j]), .fists);

                if (f.fighters[j].out) f.release(i);
            },
            .throw => {
                if (!fi.struck and fi.timer >= clipContact(.throw)) {
                    fi.struck = true;

                    const j = fi.target;

                    if (j != none and f.fighters[j].held_by == i) {
                        f.release(i);
                        fi.move = .throw;
                        fi.timer = clipContact(.throw);
                        fi.struck = true;
                        f.emit(.{ .kind = .throw, .from = @intCast(i), .to = j, .at = riderAt(cars[j]) });
                        f.damage(cars, i, j, throw_damage, fi.side, throw_shove, 0.55, riderAt(cars[j]), .fists);
                    }
                }

                if (fi.timer >= clipLength(.throw)) f.release(i);
            },
            .slam => {
                if (!fi.struck and fi.timer >= clipContact(.slam)) {
                    fi.struck = true;

                    const j = fi.target;

                    if (j != none and f.fighters[j].held_by == i) {
                        f.fighters[j].held_by = none;
                        f.emit(.{ .kind = .slam, .from = @intCast(i), .to = j, .at = riderAt(cars[j]), .dir = lateral(cars[i]).scale(fi.side), .amount = slam_damage, .heavy = true });
                        f.damage(cars, i, j, slam_damage, fi.side, 1.5, 0.55, riderAt(cars[j]), .fists);
                    }
                }

                if (fi.timer >= clipLength(.slam)) f.release(i);
            },
            .block, .recoil, .swap, .none => {},
        }

        if (fi.move != .grab and fi.move != .none and fi.timer >= fi.length()) {
            fi.move = .none;
            fi.timer = 0;
            fi.target = none;
        }
    }

    fn guarded(f: *const Field, cars: []const vehicle.Vehicle, i: usize, j: u8) bool {
        const target = f.fighters[j];

        if (target.move != .block or target.timer < block_from or target.timer > block_to) return false;

        const from: f32 = if (cars[i].pos.sub(cars[j].pos).dot(lateral(cars[j])) >= 0) 1 else -1;

        return from == target.side;
    }

    fn strike(f: *Field, state: *race.State, cars: []vehicle.Vehicle, i: usize, j: u8) void {
        _ = state;

        const fi = &f.fighters[i];
        const kick = fi.move == .kick;
        const heavy = !kick and fi.heavy;
        const s = spec(fi.tool);
        var amount = if (kick) kick_damage else s.damage * (if (heavy) heavy_damage else 1);

        if (!cars[j].twoWheeled()) amount *= bike_on_car_scale;

        const shove = if (kick) kick_shove else s.shove * (if (heavy) heavy_shove else 1);
        const wobble = if (kick) 0.2 else s.wobble * (if (heavy) heavy_wobble else 1);
        const at = riderAt(cars[j]);

        if (!kick and f.guarded(cars, i, j)) {
            f.emit(.{ .kind = .block, .from = j, .to = @intCast(i), .tool = fi.tool, .at = riderAt(cars[i]).lerp(at, 0.5), .heavy = heavy });
            fi.move = .recoil;
            fi.timer = 0;

            return;
        }

        f.emit(.{ .kind = if (kick) .impact else .hit, .from = @intCast(i), .to = j, .tool = if (kick) .fists else fi.tool, .at = at, .dir = lateral(cars[i]).scale(fi.side), .amount = amount, .heavy = heavy or kick });
        f.damage(cars, i, j, amount, fi.side, shove, wobble, at, if (kick) .fists else fi.tool);
    }

    fn damage(f: *Field, cars: []vehicle.Vehicle, from: usize, to: u8, amount: f32, side: f32, shove: f32, wobble: f32, at: Vec3, tool: Tool) void {
        const target = &f.fighters[to];

        if (target.out or target.guard > 0 or cars[to].rush.immune()) return;

        target.health -= amount;
        target.last_hit_by = @intCast(from);
        f.jolt(cars, from, to, side, shove, wobble);

        if (target.health > 0) return;

        target.health = 0;
        f.knockOut(cars, from, to, side, at, tool);
    }

    fn knockOut(f: *Field, cars: []vehicle.Vehicle, from: usize, to: u8, side: f32, at: Vec3, tool: Tool) void {
        const target = &f.fighters[to];
        const car = &cars[to];
        const attacker = &f.fighters[from];

        f.release(to);

        if (target.held_by != none) f.release(target.held_by);

        attacker.knockouts += 1;
        knocked[to] = true;

        if (car.twoWheeled()) {
            const push_side = -lateral(cars[from]).scale(side).dot(car.right());

            car.lean += push_side * 0.6;
            vehicle.fall(car);
            car.down_side = if (push_side >= 0) 1 else -1;
        } else {
            car.yaw_kick += side * 2.2;
            car.impact = 1;
        }

        f.emit(.{ .kind = .knockout, .from = @intCast(from), .to = to, .tool = tool, .at = at, .dir = lateral(car.*).scale(car.down_side) });

        const prize = if (target.tool.gun()) target.melee else target.tool;

        if (prize != .fists and (!attacker.has(prize) or attacker.tool == .fists) and cars[from].twoWheeled()) {
            f.give(from, prize, 0);

            if (attacker.tool == .fists) f.arm(from, prize);

            target.owned &= ~prize.bit();
            target.tool = .fists;
            target.melee = .fists;
            f.emit(.{ .kind = .disarm, .from = @intCast(from), .to = to, .tool = prize, .at = at });
        }
    }

    fn release(f: *Field, i: usize) void {
        const fi = &f.fighters[i];

        if (fi.move == .grab or fi.move == .throw or fi.move == .slam) {
            if (fi.target != none and f.fighters[fi.target].held_by == i) f.fighters[fi.target].held_by = none;
        }

        fi.move = .none;
        fi.timer = 0;
        fi.target = none;
    }

    fn pickSide(f: *const Field, cars: []const vehicle.Vehicle, i: usize, wanted: f32, reach: f32) f32 {
        const left = f.nearestOn(cars, i, 1, reach + 0.8);
        const right = f.nearestOn(cars, i, -1, reach + 0.8);

        if (wanted != 0) {
            const s: f32 = if (wanted > 0) 1 else -1;

            if (f.nearestOn(cars, i, s, reach + 0.8) != none) return s;
            if (left == none and right == none) return s;
        }

        if (left != none and right == none) return 1;
        if (right != none and left == none) return -1;
        if (left == none) return if (wanted < 0) -1 else 1;

        const dl = cars[left].pos.distance(cars[i].pos);
        const dr = cars[right].pos.distance(cars[i].pos);

        return if (dl <= dr) 1 else -1;
    }

    fn nearestOn(f: *const Field, cars: []const vehicle.Vehicle, i: usize, side: f32, reach: f32) u8 {
        var best: u8 = none;
        var best_d: f32 = 1e9;

        for (cars, 0..) |other, j| {
            if (j == i or j >= slots or f.fighters[j].out) continue;

            if (sideGap(cars[i], other, side, reach)) |d| {
                if (d < best_d) {
                    best_d = d;
                    best = @intCast(j);
                }
            }
        }

        return best;
    }

    fn contact(f: *const Field, cars: []const vehicle.Vehicle, i: usize, reach: f32) ?u8 {
        const fi = f.fighters[i];
        const j = f.nearestOn(cars, i, fi.side, reach);

        return if (j == none) null else j;
    }

    fn aimedAt(f: *const Field, cars: []const vehicle.Vehicle, i: usize) u8 {
        const fi = f.fighters[i];
        const muzzle = windowMuzzle(cars[i]);
        const dir = math.lookDir(cars[i].yaw + fi.aim_yaw, fi.aim_pitch);
        var best: f32 = if (fi.tool.gun()) gunSpec(fi.tool).range else 40;
        var victim: u8 = none;

        for (cars, 0..) |other, j| {
            if (j == i or j >= slots or f.fighters[j].out) continue;

            if (rayBox(muzzle, dir, other, best)) |d| {
                best = d;
                victim = @intCast(j);
            }
        }

        return victim;
    }
};

pub var knocked: [slots]bool = @splat(false);

pub const EventIter = struct {
    field: *const Field,
    at: u32,

    pub fn next(it: *EventIter) ?Event {
        if (it.at == it.field.event_head) return null;

        const e = it.field.events[it.at % event_cap];

        it.at +%= 1;

        return e;
    }
};

fn windupOf(f: Fighter) f32 {
    return f.contactAt();
}

fn reachOf(f: Fighter, move: Move) f32 {
    return switch (move) {
        .kick => kick_reach,
        .grab, .throw => grab_reach,
        else => spec(f.tool).reach,
    };
}

pub fn lateral(v: vehicle.Vehicle) Vec3 {
    return v.right().neg();
}

pub fn riderAt(v: vehicle.Vehicle) Vec3 {
    const s = v.spec();

    return v.pos.add(.{ .y = if (v.twoWheeled()) s.seat + 0.55 else s.seat + 0.5 });
}

pub fn windowMuzzle(v: vehicle.Vehicle) Vec3 {
    const s = v.spec();

    return v.pos.add(lateral(v).scale(s.width * 0.5 + 0.32)).add(v.forward().scale(s.seatZ() + 0.2)).add(.{ .y = s.seat + 0.62 });
}

fn carRocketMuzzle(v: vehicle.Vehicle) Vec3 {
    return windowMuzzle(v).add(.{ .y = 0.14 });
}

pub const aim_pitch_limit: f32 = 1.2;

pub fn clampAim(yaw: f32) f32 {
    return std.math.atan2(@sin(yaw), @cos(yaw));
}

pub fn clampPitch(pitch: f32) f32 {
    return std.math.clamp(pitch, -aim_pitch_limit, aim_pitch_limit);
}

pub fn botArc(yaw: f32) f32 {
    return std.math.clamp(clampAim(yaw), -0.5, 2.6);
}

fn sideGap(self: vehicle.Vehicle, other: vehicle.Vehicle, side: f32, reach: f32) ?f32 {
    const rel = other.pos.sub(self.pos);
    const lat = rel.dot(lateral(self)) * side;
    const lon = rel.dot(self.forward());
    const half = (self.spec().width + other.spec().width) * 0.5;
    const span = (self.spec().length + other.spec().length) * 0.25 + 0.35;

    if (@abs(rel.y) > 1.6) return null;
    if (lat < 0.15 or lat > reach + half * 0.5) return null;
    if (@abs(lon) > span) return null;

    return lat + @abs(lon) * 0.5;
}

pub const Hit = struct { victim: u8 = none, wheel: u8 = no_wheel, distance: f32 = 0, at: Vec3 = .{} };

fn person(state: *const race.State, slot: usize) bool {
    return if (state.referee) state.external[slot] else slot == race.player_slot;
}

pub fn unlimitedAmmo(slot: usize) bool {
    return slot == race.player_slot;
}

pub fn endless(car: vehicle.Vehicle, t: Tool) bool {
    return !car.twoWheeled() and t == pistol;
}

pub fn nearestWheel(car: vehicle.Vehicle, from: Vec3, dir: Vec3) u8 {
    var best: u8 = 0;
    var score: f32 = 1e9;

    for (0..car.wheelCount()) |w| {
        const rel = car.wheelAt(w).sub(from);
        const along = @max(0, rel.dot(dir));
        const k = rel.sub(dir.scale(along)).length() + rel.length() * 0.25;

        if (k < score) {
            score = k;
            best = @intCast(w);
        }
    }

    return best;
}

fn solid(pieces: []const map.Piece, p: Vec3) bool {
    if (p.y < terrain.height(p.x, p.z) + 0.05) return true;

    const box: geom.Rect = .{ .min_x = p.x - 0.1, .max_x = p.x + 0.1, .min_z = p.z - 0.1, .max_z = p.z + 0.1 };
    var near = grid.rect(pieces, box);

    while (near.next()) |pc| {
        const top = pc.shape.topOver(box) orelse continue;

        if (top > p.y and pc.shape.bottom() < p.y) return true;
    }

    return false;
}

fn wants(fi: Fighter, car: vehicle.Vehicle, found: Tool, player: bool) bool {
    if (found.gun()) {
        if (endless(car, found)) return false;

        if (player) return !fi.has(found);

        return !fi.has(found) or fi.spare[found.weapon()] < gunSpec(found).spare;
    }

    if (player) return !fi.has(found);

    return !fi.has(found) and (fi.melee == .fists or spec(found).damage > spec(fi.melee).damage);
}

fn passed(car: vehicle.Vehicle, at: Vec3) bool {
    const step = car.pos.sub(car.prev);
    const rel = at.sub(car.prev);
    const len2 = step.x * step.x + step.z * step.z;
    const k = if (len2 > 1e-4 and len2 < 64) math.clamp01((rel.x * step.x + rel.z * step.z) / len2) else 1;
    const on = car.prev.lerp(car.pos, k);
    const dx = at.x - on.x;
    const dz = at.z - on.z;
    const reach = car.spec().width * 0.5 + pickup_reach;

    return dx * dx + dz * dz < reach * reach and @abs(at.y - on.y) < 2;
}

fn rayBox(origin: Vec3, dir: Vec3, v: vehicle.Vehicle, limit: f32) ?f32 {
    const s = v.spec();
    const fwd = v.forward();
    const side = lateral(v);
    const extra: f32 = if (v.twoWheeled()) 0.95 else 0;
    const half = [3]f32{ s.width * 0.5 + 0.1, (s.height + extra) * 0.5, s.length * 0.5 };
    const c = v.pos.add(.{ .y = (s.height + extra) * 0.5 });
    const rel = origin.sub(c);
    const o = [3]f32{ rel.dot(side), rel.y, rel.dot(fwd) };
    const d = [3]f32{ dir.dot(side), dir.y, dir.dot(fwd) };
    var lo: f32 = 0;
    var hi: f32 = limit;

    for (0..3) |k| {
        if (@abs(d[k]) < 1e-6) {
            if (@abs(o[k]) > half[k]) return null;

            continue;
        }

        const a = (-half[k] - o[k]) / d[k];
        const b = (half[k] - o[k]) / d[k];

        lo = @max(lo, @min(a, b));
        hi = @min(hi, @max(a, b));

        if (lo > hi) return null;
    }

    return lo;
}

fn hash(seed: u32, a: u32, b: u32) u32 {
    var x = seed ^ (a *% 0x9E3779B1) ^ (b *% 0x85EBCA77);

    x ^= x >> 15;
    x *%= 0x2C1B3C6D;
    x ^= x >> 12;
    x *%= 0x297A2D39;
    x ^= x >> 15;

    return x;
}

fn unitRand(seed: u32, tick: u32, k: u32) f32 {
    return @as(f32, @floatFromInt(hash(seed, tick, k) & 0xFFFF)) / 65535.0;
}

fn testBikes(count: usize) [slots]vehicle.Vehicle {
    var cars: [slots]vehicle.Vehicle = undefined;
    const bike = blk: {
        for (vehicle.specs, 0..) |s, k| {
            if (s.class == .bike) break :blk @as(u8, @intCast(k));
        }

        unreachable;
    };

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(bike, .{ .x = @as(f32, @floatFromInt(i)) * 40, .z = 0 }, 0);
        c.occupied = true;
        c.speed = 30;
    }

    _ = count;

    return cars;
}

fn runningState() race.State {
    var s: race.State = .{};

    s.phase = .running;

    return s;
}

test "every vehicle outside a race reads as a calm fighter" {
    var f: Field = .{};

    for (&f.fighters) |*fi| fi.shot = 1;

    for (0..vehicle.count) |slot| {
        const seen = f.fighter(slot);

        try std.testing.expectEqual(@as(f32, if (slot < slots) 1 else 0), seen.shot);
        try std.testing.expect(!seen.leaning());
    }
}

test "a bat swing alongside hits after the windup and only once" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .bat);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.3));
    intents[0].attack = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].attack = false;

    var t: f32 = 0;

    while (t < 0.15) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(max_health, f.fighters[1].health);

    while (t < 1) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(max_health - spec(.bat).damage, f.fighters[1].health, 0.01);
    try std.testing.expectEqual(Move.none, f.fighters[0].move);
}

test "holding attack charges a heavy swing that hits harder" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .bat);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.3));
    intents[0].attack = true;
    intents[0].attack_held = true;

    var t: f32 = 0;

    while (t < 1) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expect(f.fighters[0].heavy);
    try std.testing.expectEqual(max_health, f.fighters[1].health);

    intents[0].attack_held = false;

    while (t < 2.4) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectApproxEqAbs(max_health - spec(.bat).damage * heavy_damage, f.fighters[1].health, 0.01);
    try std.testing.expectEqual(Move.none, f.fighters[0].move);
}

test "a hit lands on the contact frame of the clip" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .axe);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.3));
    intents[0].attack = true;

    var t: f32 = 0;

    while (f.fighters[1].health == max_health and t < 2) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expectApproxEqAbs(clipContact(.axe), f.fighters[0].timer, 1.01 / 60.0);
}

test "a deflect toward the attacker stops the hit" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .bat);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.3));
    intents[0].attack = true;

    var t: f32 = 0;

    while (t < 1) : (t += 1.0 / 60.0) {
        intents[1].block = t > 0.2 and t < 0.22;
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expectEqual(max_health, f.fighters[1].health);
}

test "picking up adds to the inventory and switching cycles it" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);

    for (&cars) |*c| c.prev = c.pos;

    f.arm(0, .bat);
    f.pickups[0] = .{ .pos = cars[0].pos, .tool = smg };
    f.pickup_count = 1;
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.fighters[0].has(smg));
    try std.testing.expect(f.fighters[0].has(.bat));
    try std.testing.expectEqual(Tool.bat, f.fighters[0].tool);

    intents[0].cycle = -1;
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(Tool.fists, f.fighters[0].tool);
}

test "a category slot selects directly and repeats cycle inside it" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .bat);
    f.give(0, .sword, 0);
    f.give(0, .axe, 0);

    const press = struct {
        fn go(field: *Field, s: *race.State, c: []vehicle.Vehicle, in: []Intent, k: Category) void {
            in[0].select = @backingInt(k);
            field.step(s, c, in, 1.0 / 60.0);
            in[0].select = null;

            var t: f32 = 0;

            while (t < 0.2) : (t += 1.0 / 60.0) field.step(s, c, in, 1.0 / 60.0);
        }
    }.go;

    press(&f, &state, &cars, &intents, .blade);
    try std.testing.expectEqual(Tool.sword, f.fighters[0].tool);
    try std.testing.expectEqual(Move.none, f.fighters[0].move);

    press(&f, &state, &cars, &intents, .blade);
    try std.testing.expectEqual(Tool.axe, f.fighters[0].tool);

    press(&f, &state, &cars, &intents, .guns);
    try std.testing.expectEqual(pistol, f.fighters[0].tool);

    press(&f, &state, &cars, &intents, .blade);
    try std.testing.expectEqual(Tool.axe, f.fighters[0].tool);

    press(&f, &state, &cars, &intents, .fists);
    try std.testing.expectEqual(Tool.fists, f.fighters[0].tool);
    try std.testing.expect(draw_time <= 0.15 and stow_time <= 0.15);
}

test "a rider's pistol locks the rival ahead, hits it and runs out into a reload" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, pistol);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(2.5)).add(cars[0].forward().scale(6));
    intents[0].fire = true;

    var t: f32 = 0;

    while (t < 0.3) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(@as(u8, 1), f.fighters[0].lock);

    while (t < 3.4) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.fighters[1].hull < 0.8);
    try std.testing.expectEqual(max_health, f.fighters[1].health);
    try std.testing.expect(f.fighters[0].reload > 0 or f.fighters[0].spare[pistol.weapon()] < gunSpec(pistol).mag);
}

test "rivals behind the shoulder cone are not locked" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, pistol);
    cars[1].pos = cars[0].pos.add(cars[0].forward().scale(-8));
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(none, f.fighters[0].lock);
}

test "a held rider breaks free by struggling" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.1));
    intents[0].grab = true;

    var t: f32 = 0;

    while (t < 0.4) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].grab = false;
    }

    try std.testing.expect(f.holding(0));

    for (0..8) |_| {
        intents[1].block = true;
        f.step(&state, &cars, &intents, 1.0 / 60.0);
    }

    try std.testing.expectEqual(none, f.fighters[1].held_by);
    try std.testing.expectEqual(Move.recoil, f.fighters[0].move);
}

test "attacking while holding slams the rival once" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(-1.1));
    intents[0].grab = true;

    var t: f32 = 0;

    while (t < 0.4) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].grab = false;
    }

    const before = f.fighters[1].health;

    intents[0].attack = true;

    while (t < 1.6) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expect(f.fighters[1].health < before - slam_damage + 1);
    try std.testing.expectEqual(none, f.fighters[1].held_by);
    try std.testing.expectEqual(Move.none, f.fighters[0].move);
}

test "a swing at empty air misses" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .sword);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(-5));
    intents[0].attack = true;
    intents[0].side = 1;

    var t: f32 = 0;

    while (t < 1) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expectEqual(max_health, f.fighters[1].health);
}

test "enough hits knock a rider off and the fists attacker takes the weapon" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    f.arm(0, .fists);
    f.arm(1, .axe);
    f.fighters[1].health = 5;
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(-1.2));
    intents[0].attack = true;

    var t: f32 = 0;

    while (t < 1) : (t += 1.0 / 60.0) {
        f.step(&state, &cars, &intents, 1.0 / 60.0);
        intents[0].attack = false;
    }

    try std.testing.expect(cars[1].down > 0);
    try std.testing.expectEqual(Tool.axe, f.fighters[0].tool);
    try std.testing.expectEqual(Tool.fists, f.fighters[1].tool);
}

test "a choke drains health while alongside and breaks when apart" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(1.1));
    intents[0].grab = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].grab = false;

    var t: f32 = 0;

    while (t < 0.6) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.fighters[1].health < max_health - 5);
    try std.testing.expectEqual(@as(u8, 0), f.fighters[1].held_by);

    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(4));
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(none, f.fighters[1].held_by);
    try std.testing.expectEqual(Move.none, f.fighters[0].move);
}

test "leaning car guns keep the first pellet on the crosshair at any range and speed" {
    var cars = [_]vehicle.Vehicle{
        vehicle.spawn(0, .{ .y = 200 }, 0),
        vehicle.spawn(1, .{ .y = 200, .x = 4, .z = 10 }, 0),
    };
    var state = runningState();
    var f: Field = .{};
    f.init(5, &cars);
    cars[0].speed = 60;
    f.fighters[0].lock = 1;
    const eye: Vec3 = .{ .y = 201.9, .z = -3 };
    const dir = (Vec3{ .y = -0.03, .z = 1 }).normalize();
    for (gun_list) |tool| {
        if (gunSpec(tool).rocket) continue;
        f.arm(0, tool);
        const at = f.crosshairPoint(&cars, 0, eye, dir);
        const head = f.event_head;
        f.shoot(&state, &cars, 0, at);
        var events = f.eventsSince(head);
        var central = false;
        while (events.next()) |event| {
            if (event.kind != .shot) continue;
            central = true;
            try std.testing.expect(event.dir.distance(at) < 0.001);
            try std.testing.expect(event.at.distance(windowMuzzle(cars[0])) < 0.001);
            try std.testing.expectApproxEqAbs(gunSpec(tool).range, event.at.distance(event.dir), 0.001);
        }
        try std.testing.expect(central);
    }
}

test "leaning car shots cross the reticle on a rival but stop at muzzle-side cover" {
    var cars = [_]vehicle.Vehicle{
        vehicle.spawn(0, .{ .y = 200 }, 0),
        vehicle.spawn(0, .{ .y = 200, .z = 14 }, 0),
    };
    var state = runningState();
    state.referee = true;
    state.external[0] = true;
    var f: Field = .{};
    f.init(7, &cars);
    const eye: Vec3 = .{ .y = 200.8, .z = -3 };
    const dir: Vec3 = .{ .z = 1 };
    const at = f.crosshairPoint(&cars, 0, eye, dir);
    try std.testing.expectApproxEqAbs(14 - cars[1].spec().length * 0.5, at.z, 0.001);
    f.shoot(&state, &cars, 0, at);
    try std.testing.expect(f.events[0].dir.distance(at) < 0.001);
    try std.testing.expectEqual(@as(u8, 1), f.events[0].to);
    const before = f.fighters[1].hull;
    const x = windowMuzzle(cars[0]).x;
    const fence = [_]map.Piece{.{ .shape = .{ .box = .{
        .min = .{ .x = x - 0.6, .y = 200, .z = 1.5 },
        .max = .{ .x = x + 0.6, .y = 202, .z = 2 },
    } } }};
    f.pieces = &fence;
    try std.testing.expect(f.crosshairPoint(&cars, 0, eye, dir).distance(at) < 0.001);
    const head = f.event_head;
    f.shoot(&state, &cars, 0, at);
    const stopped = f.events[head % event_cap];
    try std.testing.expectEqual(none, stopped.to);
    try std.testing.expectApproxEqAbs(@as(f32, 1.5), stopped.dir.z, 0.001);
    try std.testing.expectEqual(before, f.fighters[1].hull);
    f.shoot(&state, &cars, 0, .{ .y = 201, .z = -15 });
    try std.testing.expectEqual(head + 1, f.event_head);
}

test "leaning car shots converge on the raised racing road" {
    const old = terrain.current;
    defer {
        terrain.current = old;
        terrain.configure();
    }
    terrain.current = .neon_race;
    terrain.configure();
    const grid_slot = @import("maps/neon_race.zig").route.grid[0];
    const base = math.vec(grid_slot.x, terrain.height(grid_slot.x, grid_slot.z), grid_slot.z);
    var cars = [_]vehicle.Vehicle{vehicle.spawn(0, base, grid_slot.yaw)};
    var state = runningState();
    var f: Field = .{};
    f.init(8, &cars);
    const eye = base.sub(cars[0].forward().scale(3)).add(.{ .y = 2 });
    const ray = cars[0].forward().add(.{ .y = -0.24 }).normalize();
    const at = f.crosshairPoint(&cars, 0, eye, ray);
    f.shoot(&state, &cars, 0, at);
    try std.testing.expectApproxEqAbs(terrain.height(at.x, at.z) + 0.065, at.y, 0.001);
    try std.testing.expect(f.events[0].dir.distance(at) < 0.01);
}

test "a manually aimed car rocket converges on the camera ray" {
    var cars = [_]vehicle.Vehicle{
        vehicle.spawn(0, .{ .y = 200 }, 0),
        vehicle.spawn(0, .{ .y = 200, .z = 24 }, 0),
    };
    var state = runningState();
    var f: Field = .{};
    f.init(5, &cars);
    f.arm(0, boomer);
    f.fighters[0].lock = 1;

    const eye: Vec3 = .{ .y = 201, .z = -3 };
    const dir: Vec3 = .{ .z = 1 };
    const aim = f.crosshairPoint(&cars, 0, eye, dir);
    try std.testing.expectApproxEqAbs(@as(f32, 24) - cars[1].spec().length * 0.5, aim.z, 0.001);

    f.shoot(&state, &cars, 0, aim);
    const rocket = f.rockets[0];
    const heading = rocket.vel.normalize();
    const projected = rocket.pos.add(heading.scale(aim.distance(rocket.pos)));
    try std.testing.expect(rocket.active);
    try std.testing.expectEqual(none, rocket.target);
    try std.testing.expect(projected.distance(aim) < 0.001);
}

test "a leaning driver can shoot the car beside it" {
    var cars: [slots]vehicle.Vehicle = undefined;
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(0, .{ .x = @as(f32, @floatFromInt(i)) * 60, .z = 0 }, 0);
        c.occupied = true;
    }

    f.init(5, &cars);
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(6));
    intents[0].lean = true;
    intents[0].fire = true;
    intents[0].aim_yaw = std.math.atan2(lateral(cars[0]).x, lateral(cars[0]).z) - cars[0].yaw;
    intents[0].aim_pitch = -0.08;

    var t: f32 = 0;

    while (t < 1.5) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.fighters[0].leaning());
    try std.testing.expect(f.fighters[1].hull < 1);
    try std.testing.expect(f.fighters[0].mags[pistol.weapon()] < gunSpec(pistol).mag);
}

test "a leaning driver aims all the way round and never at their own car" {
    var cars: [slots]vehicle.Vehicle = undefined;
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(0, .{ .x = @as(f32, @floatFromInt(i)) * 60, .z = 0 }, 0);
        c.occupied = true;
    }

    f.init(5, &cars);
    intents[0].lean = true;

    const spots = [_][2]f32{ .{ 3.0, 1.0 }, .{ -2.0, -1.0 }, .{ std.math.pi, 0 }, .{ -std.math.pi / 2.0, 1.2 }, .{ 0, -1.5 } };
    const kept = [_][2]f32{ .{ 3.0, 1.0 }, .{ -2.0, -1.0 }, .{ std.math.pi, 0 }, .{ -std.math.pi / 2.0, 1.2 }, .{ 0, -1.2 } };

    for (spots, kept) |aim, want| {
        intents[0].aim_yaw = aim[0];
        intents[0].aim_pitch = aim[1];

        for (0..30) |_| f.step(&state, &cars, &intents, 1.0 / 60.0);

        try std.testing.expectApproxEqAbs(std.math.atan2(@sin(want[0]), @cos(want[0])), f.fighters[0].aim_yaw, 0.0001);
        try std.testing.expectApproxEqAbs(want[1], f.fighters[0].aim_pitch, 0.0001);
        try std.testing.expect(f.fighters[0].target != 0);
        try std.testing.expect(f.fighters[0].lock != 0);
    }
}

test "a rider shoots a car behind and above the roof line" {
    var cars: [slots]vehicle.Vehicle = undefined;
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(0, .{ .x = @as(f32, @floatFromInt(i)) * 60, .z = 0 }, 0);
        c.occupied = true;
    }

    f.init(5, &cars);
    cars[1].pos = cars[0].pos.sub(cars[0].forward().scale(8));
    intents[0].lean = true;
    intents[0].fire = true;
    intents[0].aim_yaw = std.math.pi;
    intents[0].aim_pitch = -0.08;

    var t: f32 = 0;

    while (t < 1.5) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.fighters[1].hull < 1);
    try std.testing.expectEqual(@as(f32, 1), f.fighters[0].hull);
}

test "a held lean stays fully out while the car turns" {
    var cars: [slots]vehicle.Vehicle = undefined;
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(0, .{ .x = @as(f32, @floatFromInt(i)) * 60, .z = 0 }, 0);
        c.occupied = true;
    }

    f.init(5, &cars);
    intents[0].lean = true;
    intents[0].aim_yaw = 1.2;

    for (0..30) |_| f.step(&state, &cars, &intents, 1.0 / 60.0);

    for (0..120) |k| {
        cars[0].yaw += 0.02;
        intents[0].aim_yaw = 1.2 - 0.02 * @as(f32, @floatFromInt(k));
        f.step(&state, &cars, &intents, 1.0 / 60.0);

        try std.testing.expectEqual(@as(f32, 1), f.fighters[0].lean);
    }
}

test "the same inputs give the same result" {
    var a = testBikes(2);
    var b = testBikes(2);
    var sa = runningState();
    var sb = runningState();
    var fa: Field = .{};
    var fb: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    fa.init(9, &a);
    fb.init(9, &b);
    a[1].pos = a[0].pos.add(lateral(a[0]).scale(1.4));
    b[1].pos = b[0].pos.add(lateral(b[0]).scale(1.4));

    for (0..240) |k| {
        intents[0].attack = k % 40 == 0;
        intents[1].kick = k % 50 == 7;
        fa.step(&sa, &a, &intents, 1.0 / 60.0);
        fb.step(&sb, &b, &intents, 1.0 / 60.0);
    }

    try std.testing.expectEqual(fa.fighters[0].health, fb.fighters[0].health);
    try std.testing.expectEqual(fa.fighters[1].health, fb.fighters[1].health);
    try std.testing.expectEqual(fa.event_head, fb.event_head);
}

test "a rider takes a weapon from the road once and it comes back" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});

    f.init(3, &cars);

    for (&cars) |*c| c.prev = c.pos;

    f.arm(0, .fists);
    f.arm(1, .hammer);
    f.pickups[0] = .{ .pos = cars[0].pos, .tool = .sword };
    f.pickups[1] = .{ .pos = cars[1].pos, .tool = .bat };
    f.pickup_count = 2;
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(Tool.sword, f.fighters[0].tool);
    try std.testing.expectEqual(Tool.hammer, f.fighters[1].tool);
    try std.testing.expect(!f.pickups[0].ready());
    try std.testing.expect(f.pickups[1].ready());

    var t: f32 = 0;

    f.arm(0, .fists);
    cars[0].pos.x += 500;
    cars[0].prev = cars[0].pos;

    while (t < pickup_respawn + 0.1) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(f.pickups[0].ready());
}

fn duel(f: *Field, cars: []vehicle.Vehicle, tool: Tool, side: f32, ahead: f32) [slots]Intent {
    f.init(3, cars);
    f.pickup_count = 0;
    f.give(0, tool, 0);
    f.arm(0, tool);
    f.fighters[0].mags[tool.weapon()] = gunSpec(tool).mag;
    f.fighters[0].spare[tool.weapon()] = arsenal_spare;
    cars[1].pos = cars[0].pos.add(lateral(cars[0]).scale(side)).add(cars[0].forward().scale(ahead));
    cars[1].prev = cars[1].pos;

    return @splat(.{});
}

fn run(f: *Field, state: *race.State, cars: []vehicle.Vehicle, intents: []const Intent, seconds: f32) void {
    var t: f32 = 0;

    while (t < seconds - 0.001) : (t += 1.0 / 60.0) f.step(state, cars, intents, 1.0 / 60.0);
}

test "every gun fires from a bike, hurts the vehicle ahead and reloads" {
    for (gun_list) |tool| {
        var cars = testBikes(2);
        var state = runningState();
        var f: Field = .{};
        var intents = duel(&f, &cars, tool, 1.5, 8);

        intents[0].fire = true;
        run(&f, &state, &cars, &intents, 2.5);

        try std.testing.expect(f.fighters[1].hull < 1 or state.crashed(1));
        try std.testing.expect(f.fighters[0].mags[tool.weapon()] < gunSpec(tool).mag or f.fighters[0].reload > 0);
    }
}

test "a heavy hit cancels a reload and it starts again once steady" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, pistol, 1.5, 8);

    f.fighters[0].mags[pistol.weapon()] = 0;
    run(&f, &state, &cars, &intents, 0.2);

    try std.testing.expect(f.fighters[0].reload > 0);

    f.jolt(&cars, 1, 0, 1, 0, 0.3);

    try std.testing.expectEqual(@as(f32, 0), f.fighters[0].reload);

    run(&f, &state, &cars, &intents, 0.1);

    try std.testing.expectEqual(@as(f32, 0), f.fighters[0].reload);

    run(&f, &state, &cars, &intents, flinch_time + 0.2);

    try std.testing.expect(f.fighters[0].reload > 0);
}

test "no gun but the rocket destroys a bike with one trigger pull" {
    for (gun_list) |tool| {
        if (gunSpec(tool).rocket) continue;

        const g = gunSpec(tool);
        const volley = g.damage * @as(f32, @floatFromInt(g.pellets)) * @as(f32, @floatFromInt(g.burst));

        try std.testing.expect(volley <= bike_hull * 0.61);
    }
}

test "sustained pistol fire wrecks a bike and it returns whole after three seconds" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, pistol, 1.5, 7);

    intents[0].fire = true;
    run(&f, &state, &cars, &intents, 1);

    try std.testing.expect(!state.crashed(1));

    var t: f32 = 0;

    while (!state.crashed(1) and t < 12) : (t += 1.0 / 60.0) f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expect(state.crashed(1));
    try std.testing.expect(cars[1].rush.wrecked());
    try std.testing.expectApproxEqAbs(wreck_respawn, state.racers[1].out, 0.05);
}

test "a car takes more fire than a bike" {
    try std.testing.expect(car_hull > bike_hull * 1.5);
}

test "a rocket that touches destroys the vehicle in one hit" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, boomer, 1.5, 14);

    intents[0].fire = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].fire = false;

    try std.testing.expect(f.rockets[0].active);
    try std.testing.expect(!state.crashed(1));

    run(&f, &state, &cars, &intents, 0.6);

    try std.testing.expect(state.crashed(1));
    try std.testing.expect(!state.crashed(0));
}

test "a rocket near miss only splashes" {
    var cars = testBikes(3);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, boomer, 1.5, 14);

    cars[2].pos = cars[1].pos.add(lateral(cars[0]).scale(3.2));
    intents[0].fire = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].fire = false;
    run(&f, &state, &cars, &intents, 0.6);

    try std.testing.expect(state.crashed(1) != state.crashed(2));

    const spared: usize = if (state.crashed(1)) 2 else 1;

    try std.testing.expect(f.fighters[spared].hull < 1 and f.fighters[spared].hull > 0.35);
}

test "a shockwave rider ignores bullets and rockets" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, boomer, 1.5, 12);

    cars[1].rush.tier = .shock;
    intents[0].fire = true;
    run(&f, &state, &cars, &intents, 1);

    try std.testing.expect(!state.crashed(1));
    try std.testing.expectEqual(@as(f32, 1), f.fighters[1].hull);
}

test "a burst rifle sends three rounds for one trigger" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    const tool = Tool.of("Tri-Shot");
    var intents = duel(&f, &cars, tool, 1.5, 8);

    intents[0].fire = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].fire = false;
    run(&f, &state, &cars, &intents, 0.4);

    try std.testing.expectEqual(gunSpec(tool).mag - 3, f.fighters[0].mags[tool.weapon()]);
}

test "every gun fires on the first press" {
    for (gun_list) |tool| {
        var cars = testBikes(2);
        var state = runningState();
        var f: Field = .{};
        var intents = duel(&f, &cars, tool, 1.5, 8);
        const before = f.fighters[0].mags[tool.weapon()];

        intents[0].fire = true;
        run(&f, &state, &cars, &intents, 0.05);

        try std.testing.expect(f.fighters[0].mags[tool.weapon()] < before);
    }
}

test "aiming low flats a tyre that repairs itself after three seconds" {
    var cars = testBikes(2);
    var state = runningState();
    var f: Field = .{};
    var intents = duel(&f, &cars, Tool.of("Marksman"), 2.5, 6);

    intents[0].aim_pitch = -0.4;
    run(&f, &state, &cars, &intents, 0.4);

    try std.testing.expect(f.fighters[0].wheel != no_wheel);

    intents[0].fire = true;
    f.step(&state, &cars, &intents, 1.0 / 60.0);
    intents[0].fire = false;

    try std.testing.expect(cars[1].flat[0] > 2.9 or cars[1].flat[1] > 2.9);
    try std.testing.expect(!state.crashed(1));

    for (0..181) |_| {
        for (cars[0..2]) |*c| vehicle.step(c, .{}, &.{}, 1.0 / 60.0);
    }

    try std.testing.expectEqual(@as(f32, 0), cars[1].flat[0] + cars[1].flat[1]);
}

test "a car driver collects guns and cycles only through guns" {
    var cars: [slots]vehicle.Vehicle = undefined;
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});
    const found = Tool.of("Longshot");

    for (&cars, 0..) |*c, i| {
        c.* = vehicle.spawn(0, .{ .x = @as(f32, @floatFromInt(i)) * 60, .z = 0 }, 0);
        c.occupied = true;
        c.prev = c.pos;
    }

    f.init(5, &cars);

    try std.testing.expect(!f.mixed);

    f.pickups[0] = .{ .pos = cars[0].pos, .tool = found };
    f.pickups[1] = .{ .pos = cars[1].pos, .tool = .bat };
    f.pickup_count = 2;
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(found, f.fighters[0].tool);
    try std.testing.expect(!f.fighters[1].has(.bat));

    run(&f, &state, &cars, &intents, 0.3);
    intents[0].cycle = 1;
    f.step(&state, &cars, &intents, 1.0 / 60.0);

    try std.testing.expectEqual(pistol, f.fighters[0].tool);
}

test "road weapons are mostly guns of mixed rarity" {
    var f: Field = .{ .seed = 7, .mixed = true };
    var guns: u32 = 0;
    var rockets: u32 = 0;

    for (0..2000) |k| {
        const t = f.roll(@intCast(k), 17);

        guns += @intFromBool(t.gun());
        rockets += @intFromBool(t == boomer);
    }

    try std.testing.expect(guns > 1000 and guns < 1400);
    try std.testing.expect(rockets > 0 and rockets < 40);
}

test "the racer reloads from a full magazine and the reserve never runs out" {
    var cars = testBikes(slots);
    var state = runningState();
    var f: Field = .{};
    var intents: [slots]Intent = @splat(.{});
    const tool = Tool.of("Tapper");
    const gun = gunSpec(tool);
    const me = race.player_slot;
    const k = tool.weapon();
    var shots: u32 = 0;
    var reloads: u32 = 0;
    var reload_frames: u32 = 0;
    var was_reloading = false;
    var bot_reloaded = false;

    f.init(3, &cars);
    f.give(me, tool, 0);
    f.arm(me, tool);
    f.give(0, tool, 0);
    f.arm(0, tool);
    f.fighters[me].spare[k] = 0;
    intents[me].fire = true;
    intents[0].fire = true;

    var guard: u32 = 0;

    while (shots < 200 and guard < 60000) : (guard += 1) {
        const before = f.fighters[me].shot;

        f.step(&state, &cars, &intents, 1.0 / 60.0);

        if (f.fighters[me].shot > before) shots += 1;

        const reloading = f.fighters[me].reload > 0;

        if (reloading) reload_frames += 1;
        if (reloading and !was_reloading) reloads += 1;

        was_reloading = reloading;

        try std.testing.expect(f.fighters[me].mags[k] <= gun.mag);
        try std.testing.expectEqual(@as(u16, 0), f.fighters[me].spare[k]);

        if (f.fighters[0].reload > 0) bot_reloaded = true;
    }

    try std.testing.expectEqual(@as(u32, 200), shots);
    try std.testing.expect(reloads >= 200 / gun.mag - 1);
    try std.testing.expect(reload_frames >= reloads * @as(u32, @intFromFloat(gun.reload * 60)) - reloads * 2);
    try std.testing.expect(bot_reloaded);
}
