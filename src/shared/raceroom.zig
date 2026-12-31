const std = @import("std");
const brawl = @import("brawl.zig");
const math = @import("math.zig");
const net = @import("net.zig");
const race = @import("race.zig");
const rush = @import("rush.zig");
const terrain = @import("terrain.zig");
const vehicle = @import("vehicle.zig");
const maps = @import("maps/registry.zig");

const Vec3 = math.Vec3;
const Writer = net.Writer;
const Reader = net.Reader;
const tau = std.math.tau;

pub const slots = race.racer_count;
pub const max_humans: u8 = 8;
pub const countdown_s: f32 = 3;
pub const results_s: f32 = 15;
pub const lobby_wait_s: f32 = 40;
pub const finish_grace_s: f32 = 45;
pub const max_speed: f32 = 120;
pub const move_slack: f32 = 6;
pub const lead_s: f32 = 0.5;
pub const human_timeout: f64 = 20;
pub const human_ghost: f64 = 2;
pub const roster_every: u64 = net.tick_hz / 2;

pub const Phase = enum(u8) { lobby, countdown, running, results, _ };

pub fn isRaceMap(m: terrain.Map) bool {
    const d = maps.get(m) orelse return false;

    return d.mode == .racing;
}

pub fn isRaceMapIndex(m: u8) bool {
    if (m >= std.enums.values(terrain.Map).len) return false;

    return isRaceMap(@fromBackingInt(@intCast(m)));
}

pub const Rules = struct {
    laps: u8 = 3,
    bike: bool = false,
    level: race.Difficulty = .normal,
    bots: bool = true,
    ranked: bool = false,

    const ranked_level: u8 = 3;

    pub const solo: Rules = .{ .laps = 3, .bots = false, .ranked = true };

    pub fn encode(r: Rules) u8 {
        if (r.ranked) return solo.laps | ranked_level << 5 | 128;

        const laps = std.math.clamp(r.laps, 1, 9);

        return laps | @as(u8, @intFromBool(r.bike)) << 4 | @as(u8, @backingInt(r.level)) << 5 | @as(u8, @intFromBool(!r.bots)) << 7;
    }

    pub fn decode(b: u8) Rules {
        const level: u8 = (b >> 5) & 3;

        if (level == ranked_level) return solo;

        return .{ .laps = std.math.clamp(b & 15, 1, 9), .bike = b & 16 != 0, .level = @fromBackingInt(@intCast(level)), .bots = b & 128 == 0 };
    }

    pub fn class(r: Rules) @FieldType(vehicle.Spec, "class") {
        return if (r.bike) .bike else .car;
    }

    pub fn fits(r: Rules, kind: u8) bool {
        return kind < vehicle.count and vehicle.specs[kind].open and vehicle.specs[kind].class == r.class();
    }

    pub fn firstKind(r: Rules) u8 {
        return race.kindOf(r.class(), 0);
    }

    pub fn botKind(r: Rules, slot: usize) u8 {
        return race.gridKind(r.class(), slot);
    }
};

pub const InFlag = struct {
    pub const ready: u8 = 1;
    pub const start: u8 = 2;
    pub const loading: u8 = 4;
    pub const boosting: u8 = 8;
    pub const grounded: u8 = 16;
    pub const reset: u8 = 32;
    pub const leaning: u8 = 64;
};

pub const CarFlag = struct {
    pub const boosting: u8 = 1;
    pub const grounded: u8 = 2;
    pub const ready: u8 = 4;
    pub const bot: u8 = 8;
    pub const host: u8 = 16;
    pub const watching: u8 = 32;
    pub const warp: u8 = 64;
    pub const leaning: u8 = 128;
};

fn qangle8(a: f32) i8 {
    const wrapped = @mod(a + std.math.pi, tau) - std.math.pi;

    return @intFromFloat(std.math.clamp(@round(wrapped / std.math.pi * 127), -127, 127));
}

fn dangle8(v: i8) f32 {
    return @as(f32, @floatFromInt(v)) / 127 * std.math.pi;
}

fn qturn(a: f32) u8 {
    return @intFromFloat(@mod(@round(@mod(a, tau) / tau * 256), 256));
}

fn dturn(v: u8) f32 {
    return @as(f32, @floatFromInt(v)) / 256 * tau;
}

fn qspin(a: f32) u8 {
    const size: u8 = @intFromFloat(@round(@min(@abs(a) / tau, 1) * 127));

    return if (a < 0 and size > 0) size | 128 else size;
}

fn dspin(v: u8) f32 {
    const size = @as(f32, @floatFromInt(v & 127)) / 127 * tau;

    return if (v & 128 != 0) -size else size;
}

fn qs8(v: f32, scale: f32) i8 {
    return @intFromFloat(std.math.clamp(@round(v * scale), -127, 127));
}

fn qs16(v: f32, scale: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * scale), -32767, 32767));
}

fn qu8(v: f32, scale: f32) u8 {
    return @intFromFloat(std.math.clamp(@round(v * scale), 0, 255));
}

pub const Motion = struct {
    pos: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    speed: f32 = 0,
    side: f32 = 0,
    vy: f32 = 0,
    steer: f32 = 0,
    tier: u8 = 0,
    air: u8 = 0,
    trick: f32 = 0,
    spin: f32 = 0,
    nitro: f32 = 0,
    crash: u8 = 0,
    crash_yaw: f32 = 0,
    crash_into: f32 = 0,

    pub fn of(v: vehicle.Vehicle) Motion {
        return .{
            .pos = v.pos,
            .yaw = v.yaw,
            .pitch = v.pitch,
            .roll = v.roll + v.lean,
            .speed = v.speed,
            .side = v.side,
            .vy = v.vy,
            .steer = v.steer,
            .tier = @backingInt(v.rush.tier),
            .air = @backingInt(v.rush.air),
            .trick = v.rush.roll,
            .spin = v.rush.spin,
            .nitro = v.nitro,
            .crash = if (v.smash.on()) 128 | (v.smash.serial & 127) else 0,
            .crash_yaw = std.math.atan2(v.smash.n.x, v.smash.n.z),
            .crash_into = if (v.smash.cause == .wall) v.smash.into else 0,
        };
    }

    pub fn velocity(m: Motion) Vec3 {
        const fwd = math.flatDir(m.yaw);
        const right = fwd.cross(math.up);

        return fwd.scale(m.speed).add(right.scale(m.side)).add(.{ .y = m.vy });
    }

    pub fn ahead(m: Motion, seconds: f32, turn_rate: f32) Motion {
        var out = m;
        const t = std.math.clamp(seconds, 0, 0.3);
        const yaw = m.yaw + turn_rate * t;
        const mid = m.yaw + turn_rate * t * 0.5;
        const fwd = math.flatDir(mid);
        const right = fwd.cross(math.up);

        out.pos = m.pos.add(fwd.scale(m.speed * t)).add(right.scale(m.side * t));
        out.yaw = yaw;
        out.spin = rush.whirlNext(m.spin, t, m.air != 0);

        return out;
    }

    fn writeCrash(m: Motion, w: *Writer) void {
        w.u8v(m.crash);

        if (m.crash == 0) return;

        w.u8v(qturn(m.crash_yaw));
        w.u8v(qu8(m.crash_into, 1));
    }

    fn readCrash(m: *Motion, r: *Reader) void {
        m.crash = r.u8v();

        if (m.crash == 0) return;

        m.crash_yaw = dturn(r.u8v());
        m.crash_into = @floatFromInt(r.u8v());
    }

    fn writeFine(m: Motion, w: *Writer) void {
        w.vec(m.pos);
        w.u16v(net.qyaw(m.yaw));
        w.i8v(qangle8(m.pitch));
        w.i8v(qangle8(m.roll));
        w.i16v(qs16(m.speed, 64));
        w.i8v(qs8(m.side, 4));
        w.i8v(qs8(m.vy, 4));
        w.i8v(qs8(m.steer, 100));
        w.u8v((m.tier & 15) | (m.air & 15) << 4);
        w.u8v(qturn(m.trick));
        w.u8v(qspin(m.spin));
        w.u8v(qu8(m.nitro, 250));
        m.writeCrash(w);
    }

    fn readFine(r: *Reader) Motion {
        var m: Motion = .{};

        m.pos = r.vec();
        m.yaw = net.dyaw(r.u16v());
        m.pitch = dangle8(r.i8v());
        m.roll = dangle8(r.i8v());
        m.speed = @as(f32, @floatFromInt(r.i16v())) / 64;
        m.side = @as(f32, @floatFromInt(r.i8v())) / 4;
        m.vy = @as(f32, @floatFromInt(r.i8v())) / 4;
        m.steer = @as(f32, @floatFromInt(r.i8v())) / 100;

        const packed_tier = r.u8v();

        m.tier = @min(4, packed_tier & 15);
        m.air = @min(2, packed_tier >> 4);
        m.trick = dturn(r.u8v());
        m.spin = dspin(r.u8v());
        m.nitro = @as(f32, @floatFromInt(r.u8v())) / 250;
        m.readCrash(r);

        return m;
    }

    fn writeCoarse(m: Motion, w: *Writer) void {
        w.i16v(net.qx(m.pos.x));
        w.i16v(net.qy(m.pos.y));
        w.i16v(net.qx(m.pos.z));
        w.u16v(net.qyaw(m.yaw));
        w.i8v(qangle8(m.pitch));
        w.i8v(qangle8(m.roll));
        w.i16v(qs16(m.speed, 64));
        w.i8v(qs8(m.side, 4));
        w.i8v(qs8(m.vy, 4));
        w.i8v(qs8(m.steer, 100));
        w.u8v((m.tier & 15) | (m.air & 15) << 4);
        w.u8v(qturn(m.trick));
        w.u8v(qspin(m.spin));
        w.u8v(qu8(m.nitro, 250));
        m.writeCrash(w);
    }

    fn readCoarse(r: *Reader) Motion {
        var m: Motion = .{};

        m.pos.x = net.dx(r.i16v());
        m.pos.y = net.dy(r.i16v());
        m.pos.z = net.dx(r.i16v());
        m.yaw = net.dyaw(r.u16v());
        m.pitch = dangle8(r.i8v());
        m.roll = dangle8(r.i8v());
        m.speed = @as(f32, @floatFromInt(r.i16v())) / 64;
        m.side = @as(f32, @floatFromInt(r.i8v())) / 4;
        m.vy = @as(f32, @floatFromInt(r.i8v())) / 4;
        m.steer = @as(f32, @floatFromInt(r.i8v())) / 100;

        const packed_tier = r.u8v();

        m.tier = @min(4, packed_tier & 15);
        m.air = @min(2, packed_tier >> 4);
        m.trick = dturn(r.u8v());
        m.spin = dspin(r.u8v());
        m.nitro = @as(f32, @floatFromInt(r.u8v())) / 250;
        m.readCrash(r);

        return m;
    }
};

pub const FightInput = struct {
    flags: u16 = 0,
    yaw: i8 = 0,
    pitch: i8 = 0,
    cycle: i8 = 0,
    select: u8 = net.none,
    side: f32 = 0,
    camera_aim: Vec3 = .{},

    pub const fire = 1;
    pub const tap = 2;
    pub const reload = 4;
    pub const target = 8;
    pub const attack = 16;
    pub const attack_held = 32;
    pub const block = 64;
    pub const kick = 128;
    pub const grab = 256;
    // Reuse the existing optional point field for all manually aimed guns.
    pub const camera = 512;

    pub const once: u16 = tap | reload | target | attack | block | kick | grab;

    pub fn hold(f: *FightInput, in: brawl.Intent) void {
        // A tap can be released before the next network packet.
        f.flags &= once | (if (f.flags & tap != 0) @as(u16, camera) else 0);

        inline for (.{ .{ in.fire, fire }, .{ in.reload, reload }, .{ in.next_target, target }, .{ in.attack, attack }, .{ in.attack_held, attack_held }, .{ in.block, block }, .{ in.kick, kick }, .{ in.grab, grab }, .{ in.camera_aim != null, camera } }) |bit| {
            if (bit[0]) f.flags |= bit[1];
        }

        if (in.camera_aim) |at| f.camera_aim = at;
        if (in.side != 0 or f.flags & (attack | block | kick | grab) == 0) f.side = in.side;
        if (in.cycle != 0) f.cycle = in.cycle;
        if (in.select) |selection| f.select = selection;

        f.angles(in.aim_yaw, in.aim_pitch);
    }

    pub fn merge(f: *FightInput, pending: FightInput) void {
        f.flags |= pending.flags & once;
        if (pending.flags & (tap | camera) == tap | camera and f.flags & camera == 0) {
            f.flags |= camera;
            f.camera_aim = pending.camera_aim;
        }

        if (f.side == 0 and pending.flags & (attack | block | kick | grab) != 0) f.side = pending.side;
        if (f.cycle == 0) f.cycle = pending.cycle;
        if (f.select == net.none) f.select = pending.select;
    }

    pub fn spend(f: *FightInput) void {
        f.flags &= fire | attack_held | camera;
        f.cycle = 0;
        f.select = net.none;
    }

    pub fn intent(f: FightInput, leaning: bool) brawl.Intent {
        return .{
            .lean = leaning,
            .fire = f.flags & (fire | tap) != 0,
            .reload = f.flags & reload != 0,
            .next_target = f.flags & target != 0,
            .aim_yaw = dangle8(f.yaw),
            .aim_pitch = dangle8(f.pitch),
            .cycle = std.math.clamp(f.cycle, -1, 1),
            .select = if (f.select < brawl.category_count) f.select else null,
            .attack = f.flags & attack != 0,
            .attack_held = f.flags & attack_held != 0,
            .block = f.flags & block != 0,
            .kick = f.flags & kick != 0,
            .grab = f.flags & grab != 0,
            .side = f.side,
            .camera_aim = if (f.flags & camera != 0 and inside(f.camera_aim)) f.camera_aim else null,
        };
    }

    pub fn angles(f: *FightInput, yaw: f32, pitch: f32) void {
        f.yaw = qangle8(yaw);
        f.pitch = qangle8(pitch);
    }
};

pub const Loadout = struct {
    pub const slot_count = 4;

    revision: u16 = 0,
    guns: [slot_count]u8 = @splat(net.none),
    selected: u8 = net.none,
};

pub const Input = struct {
    time: u32 = 0,
    ping: u16 = 0,
    flags: u8 = 0,
    kind: u8 = 0,
    motion: Motion = .{},

    fight: FightInput = .{},
    loadout: Loadout = .{},

    pub fn write(in: Input, w: *Writer) void {
        w.u32v(in.time);
        w.u16v(in.ping);
        w.u8v(in.flags);
        w.u8v(in.kind);
        in.motion.writeFine(w);
        w.u16v(in.fight.flags);
        w.i8v(in.fight.yaw);
        w.i8v(in.fight.pitch);
        w.i8v(in.fight.cycle);
        w.u8v(in.fight.select);
        w.i8v(qs8(in.fight.side, 100));

        if (in.fight.flags & FightInput.camera != 0) w.vec(in.fight.camera_aim);

        w.u16v(in.loadout.revision);
        for (in.loadout.guns) |gun| w.u8v(gun);
        w.u8v(in.loadout.selected);
    }

    pub fn read(r: *Reader) Input {
        var in: Input = .{};

        in.time = r.u32v();
        in.ping = r.u16v();
        in.flags = r.u8v();
        in.kind = r.u8v();
        in.motion = Motion.readFine(r);
        in.fight = .{ .flags = r.u16v(), .yaw = r.i8v(), .pitch = r.i8v(), .cycle = r.i8v(), .select = r.u8v(), .side = @as(f32, @floatFromInt(r.i8v())) / 100 };

        if (in.fight.flags & FightInput.camera != 0) in.fight.camera_aim = r.vec();

        in.loadout.revision = r.u16v();
        for (&in.loadout.guns) |*gun| gun.* = r.u8v();
        in.loadout.selected = r.u8v();

        return in;
    }
};

pub const combat_events = 16;

pub const FightState = struct {
    tool: brawl.Tool = .fists,
    mag: u16 = 0,
    spare: u16 = 0,
    health: f32 = brawl.max_health,
    hull: f32 = 1,
    reload: f32 = 0,
    out: bool = false,
    flat: [4]u8 = @splat(0),
    lock: u8 = brawl.none,
    wheel: u8 = brawl.no_wheel,
    aim: Vec3 = .{},
    side: f32 = 1,
    move: brawl.Move = .none,
    timer: f32 = 0,
    charge: f32 = 0,
    heavy: bool = false,
    target: u8 = brawl.none,
    held_by: u8 = brawl.none,
    spin: f32 = 0,
};

pub const Car = struct {
    slot: u8 = 0,
    flags: u8 = 0,
    kind: u8 = 0,
    lap: u8 = 0,
    gate: u8 = 0,
    place: u8 = 0,
    age_ms: u16 = 0,
    progress: f32 = 0,
    motion: Motion = .{},

    fight: FightState = .{},

    pub fn ahead(a: Car, b: Car) bool {
        if (a.place != b.place) {
            if (a.place == 0) return false;
            if (b.place == 0) return true;
            return a.place < b.place;
        }
        if (a.progress != b.progress) return a.progress > b.progress;
        return a.slot < b.slot;
    }

    pub fn write(c: Car, w: *Writer) void {
        w.u8v(c.slot);
        w.u8v(c.flags);
        w.u8v(c.kind);
        w.u8v(c.lap);
        w.u8v(c.gate);
        w.u8v(c.place);
        w.u8v(@intCast(@min(255, c.age_ms / 4)));
        w.i16v(qs16(c.progress, 2));
        c.motion.writeCoarse(w);
        w.u8v(@backingInt(c.fight.tool));
        w.u16v(c.fight.mag);
        w.u16v(c.fight.spare);
        w.u8v(qu8(c.fight.health, 1));
        w.u8v(qu8(c.fight.hull, 255));
        w.u8v(qu8(c.fight.reload, 50));
        w.u8v(@intFromBool(c.fight.out));
        for (c.fight.flat) |flat| w.u8v(flat);
        w.u8v(c.fight.lock);
        w.u8v(c.fight.wheel);
        w.i8v(qangle8(c.fight.aim.x));
        w.i8v(qangle8(c.fight.aim.y));
        w.i8v(qs8(c.fight.side, 100));

        const held = c.fight.held_by != brawl.none;
        const busy = c.fight.move != .none or held;

        w.u8v(@backingInt(c.fight.move) | @as(u8, if (c.fight.heavy) 16 else 0) | @as(u8, if (busy) 32 else 0) | @as(u8, if (c.fight.spin > 0) 64 else 0));

        if (busy) {
            w.u8v(qu8(c.fight.timer, 80));
            w.u8v(qu8(c.fight.charge, 80));
            w.u8v(c.fight.target);
            w.u8v(c.fight.held_by);
        }

        if (c.fight.spin > 0) w.u8v(qu8(c.fight.spin, 80));
    }

    pub fn read(r: *Reader) Car {
        var c: Car = .{};

        c.slot = r.u8v();
        c.flags = r.u8v();
        c.kind = r.u8v();
        c.lap = r.u8v();
        c.gate = r.u8v();
        c.place = r.u8v();
        c.age_ms = @as(u16, r.u8v()) * 4;
        c.progress = @as(f32, @floatFromInt(r.i16v())) / 2;
        c.motion = Motion.readCoarse(r);
        c.fight.tool = @fromBackingInt(@intCast(@min(r.u8v(), brawl.tool_count - 1)));
        c.fight.mag = r.u16v();
        c.fight.spare = r.u16v();
        c.fight.health = @floatFromInt(r.u8v());
        c.fight.hull = @as(f32, @floatFromInt(r.u8v())) / 255;
        c.fight.reload = @as(f32, @floatFromInt(r.u8v())) / 50;
        c.fight.out = r.u8v() != 0;
        for (&c.fight.flat) |*flat| flat.* = r.u8v();
        c.fight.lock = r.u8v();
        c.fight.wheel = r.u8v();
        c.fight.aim = .{ .x = dangle8(r.i8v()), .y = dangle8(r.i8v()) };
        c.fight.side = @as(f32, @floatFromInt(r.i8v())) / 100;

        const doing = r.u8v();

        c.fight.move = @fromBackingInt(@intCast(@min(doing & 15, @backingInt(brawl.Move.slam))));
        c.fight.heavy = doing & 16 != 0;

        if (doing & 32 != 0) {
            c.fight.timer = @as(f32, @floatFromInt(r.u8v())) / 80;
            c.fight.charge = @as(f32, @floatFromInt(r.u8v())) / 80;
            c.fight.target = r.u8v();
            c.fight.held_by = r.u8v();
        }

        if (doing & 64 != 0) c.fight.spin = @as(f32, @floatFromInt(r.u8v())) / 80;

        if (c.kind >= vehicle.count) c.kind = 0;

        return c;
    }
};

pub const State = struct {
    time: u32 = 0,
    echo: u32 = 0,
    held: u16 = 0,
    phase: Phase = .lobby,
    heat: u8 = 0,
    timer_ds: u16 = 0,
    clock_ms: u32 = 0,
    you: u8 = 0,
    count: u8 = 0,
    cars: [slots]Car = undefined,

    owned: u64 = 1,
    event_head: u32 = 0,
    event_count: u8 = 0,
    events: [combat_events]brawl.Event = undefined,

    pub fn write(s: State, w: *Writer) void {
        w.u32v(s.time);
        w.u32v(s.echo);
        w.u16v(s.held);
        w.u8v(@backingInt(s.phase));
        w.u8v(s.heat);
        w.u16v(s.timer_ds);
        w.u32v(s.clock_ms);
        w.u8v(s.you);
        w.u8v(s.count);

        for (s.cars[0..s.count]) |c| c.write(w);
        w.u32v(@truncate(s.owned));
        w.u32v(@truncate(s.owned >> 32));
        w.u32v(s.event_head);
        w.u8v(s.event_count);
        for (s.events[0..s.event_count]) |e| {
            w.u8v(@backingInt(e.kind));
            w.u8v(e.from);
            w.u8v(e.to);
            w.u8v(@backingInt(e.tool));
            w.i16v(net.qx(e.at.x));
            w.i16v(net.qy(e.at.y));
            w.i16v(net.qx(e.at.z));
            w.vec(e.dir);
            w.f32v(e.amount);
            w.u8v(e.wheel);
            w.u8v(@intFromBool(e.heavy));
        }
    }

    pub fn read(r: *Reader) State {
        var s: State = .{};

        s.time = r.u32v();
        s.echo = r.u32v();
        s.held = r.u16v();
        s.phase = @fromBackingInt(@intCast(@min(3, r.u8v())));
        s.heat = r.u8v();
        s.timer_ds = r.u16v();
        s.clock_ms = r.u32v();
        s.you = r.u8v();
        s.count = @min(r.u8v(), slots);

        for (s.cars[0..s.count]) |*c| c.* = Car.read(r);
        s.owned = @as(u64, r.u32v()) | (@as(u64, r.u32v()) << 32);
        s.event_head = r.u32v();
        s.event_count = @min(r.u8v(), combat_events);
        for (s.events[0..s.event_count]) |*e| {
            e.* = .{
                .kind = @fromBackingInt(@intCast(@min(r.u8v(), @backingInt(brawl.EventKind.tyre)))),
                .from = r.u8v(),
                .to = r.u8v(),
                .tool = @fromBackingInt(@intCast(@min(r.u8v(), brawl.tool_count - 1))),
                .at = .{ .x = net.dx(r.i16v()), .y = net.dy(r.i16v()), .z = net.dx(r.i16v()) },
                .dir = r.vec(),
                .amount = r.f32v(),
                .wheel = r.u8v(),
                .heavy = r.u8v() != 0,
            };
        }

        return s;
    }

    pub fn find(s: *const State, slot: u8) ?*const Car {
        for (s.cars[0..s.count]) |*c| {
            if (c.slot == slot) return c;
        }

        return null;
    }

    pub fn position(s: *const State, slot: u8) ?u8 {
        const own = s.find(slot) orelse return null;
        if (own.flags & CarFlag.watching != 0) return null;
        if (own.place > 0) return own.place;

        var result: u8 = 1;
        for (s.cars[0..s.count]) |c| {
            if (c.slot != slot and c.flags & CarFlag.watching == 0 and c.ahead(own.*)) result += 1;
        }
        return result;
    }
};

pub const Entry = struct {
    slot: u8 = 0,
    flags: u8 = 0,
    kind: u8 = 0,
    name: [net.name_len]u8 = @splat(0),
    best_ms: u32 = 0,
    last_ms: u32 = 0,
    finish_ms: u32 = 0,

    pub fn write(e: Entry, w: *Writer) void {
        w.u8v(e.slot);
        w.u8v(e.flags);
        w.u8v(e.kind);
        w.name(e.name);
        w.u32v(e.best_ms);
        w.u32v(e.last_ms);
        w.u32v(e.finish_ms);
    }

    pub fn read(r: *Reader) Entry {
        var e: Entry = .{};

        e.slot = r.u8v();
        e.flags = r.u8v();
        e.kind = r.u8v();
        e.name = r.name();
        e.best_ms = r.u32v();
        e.last_ms = r.u32v();
        e.finish_ms = r.u32v();

        if (e.kind >= vehicle.count) e.kind = 0;

        return e;
    }
};

pub const Roster = struct {
    rules: u8 = 0,
    count: u8 = 0,
    entries: [slots]Entry = undefined,

    pub fn write(ro: Roster, w: *Writer) void {
        w.u8v(ro.rules);
        w.u8v(ro.count);

        for (ro.entries[0..ro.count]) |e| e.write(w);
    }

    pub fn read(r: *Reader) Roster {
        var ro: Roster = .{};

        ro.rules = r.u8v();
        ro.count = @min(r.u8v(), slots);

        for (ro.entries[0..ro.count]) |*e| e.* = Entry.read(r);

        return ro;
    }
};

pub fn secondsOf(ms: u32) f32 {
    return @as(f32, @floatFromInt(ms)) / 1000;
}

pub fn millisOf(s: f32) u32 {
    return @intFromFloat(std.math.clamp(@round(s * 1000), 0, 4e9));
}

pub const Lead = struct {
    left: f32 = 0,

    pub fn allows(l: *Lead, from: Vec3, to: Vec3, dt: f32) bool {
        const time = std.math.clamp(dt, 0, 2);
        const d = to.sub(from);
        const far = d.flatLength();

        l.left = @min(l.left + max_speed * time, max_speed * @max(time, lead_s));

        if (far > l.left + move_slack or @abs(d.y) > @max(l.left, 0) + move_slack) return false;

        l.left -= far;

        return true;
    }
};

const best_pace = blk: {
    var top: f32 = 0;

    for (vehicle.race_setups) |s| top = @max(top, s.top);

    break :blk top * vehicle.racephys.nitro_top[3] * (1 + rush.draft_top);
};

pub fn leastTime(length: f32, laps: u8) f32 {
    return length * @as(f32, @floatFromInt(laps)) / best_pace;
}

pub fn inside(p: Vec3) bool {
    const bound = terrain.half + 20;

    return @abs(p.x) < bound and @abs(p.z) < bound and p.y > -80 and p.y < 600;
}

pub fn localIndex(slot: usize, me: usize) usize {
    if (slot == me) return race.player_slot;

    if (slot == race.player_slot) return me;

    return slot;
}

pub const Smooth = struct {
    shown: Motion = .{},
    turn: f32 = 0,
    last_yaw: f32 = 0,
    last_at: f64 = 0,
    have: bool = false,

    pub const snap_dist: f32 = 12;
    pub const settle_s: f32 = 0.18;

    pub fn feed(s: *Smooth, m: Motion, at: f64) void {
        if (s.last_at > 0 and at > s.last_at) {
            const dt: f32 = @floatCast(at - s.last_at);
            const d = std.math.atan2(@sin(m.yaw - s.last_yaw), @cos(m.yaw - s.last_yaw));

            if (dt > 0.005) s.turn = std.math.clamp(d / dt, -4, 4);
        }

        s.last_yaw = m.yaw;
        s.last_at = at;
    }

    pub fn reset(s: *Smooth) void {
        s.* = .{};
    }

    pub fn step(s: *Smooth, target: Motion, dt: f32) Motion {
        if (!s.have or s.shown.pos.distance(target.pos) > snap_dist) {
            s.have = true;
            s.shown = target;

            return target;
        }

        const keep = @exp(-dt / settle_s);
        const predicted = s.shown.pos.add(s.shown.velocity().scale(dt));
        const err = predicted.sub(target.pos);
        const guess = s.shown.yaw + s.turn * dt;
        const yaw_err = std.math.atan2(@sin(guess - target.yaw), @cos(guess - target.yaw));
        var out = target;

        out.pos = target.pos.add(err.scale(keep));
        out.yaw = target.yaw + yaw_err * keep;

        const whirl = if (target.spin == 0) s.shown.spin else rush.whirlNext(s.shown.spin, dt, target.air != 0);
        const whirl_err = std.math.atan2(@sin(whirl - target.spin), @cos(whirl - target.spin));

        out.spin = if (@abs(whirl_err) * keep < 0.004) target.spin else target.spin + whirl_err * keep;
        s.shown = out;

        return out;
    }
};

test "rules round trip and clamp" {
    const r: Rules = .{ .laps = 5, .bike = true, .level = .hard, .bots = false };
    const back = Rules.decode(r.encode());

    try std.testing.expectEqual(@as(u8, 5), back.laps);
    try std.testing.expect(back.bike);
    try std.testing.expectEqual(race.Difficulty.hard, back.level);
    try std.testing.expect(!back.bots);
    try std.testing.expectEqual(@as(u8, 1), Rules.decode(0).laps);
    try std.testing.expectEqual(@as(u8, 9), Rules.decode(15).laps);
    try std.testing.expect(Rules.decode(3).bots);
    try std.testing.expect(!Rules.decode(3).bike);
}

test "ranked rules survive the trip and always mean three laps alone in cars" {
    const back = Rules.decode((Rules{ .laps = 1, .bike = true, .ranked = true }).encode());

    try std.testing.expectEqual(Rules.solo, back);
    try std.testing.expect(!(Rules.decode((Rules{ .level = .hard, .bots = false }).encode())).ranked);
}

test "rules keep every racer in one vehicle class" {
    for ([_]bool{ false, true }) |bike| {
        const r: Rules = .{ .bike = bike };

        try std.testing.expect(r.fits(r.firstKind()));

        var used: [vehicle.count]bool = @splat(false);
        for (0..race.kindCount(r.class())) |slot| {
            const kind = r.botKind(slot);
            try std.testing.expect(r.fits(kind));
            try std.testing.expect(!used[kind]);
            used[kind] = true;
        }
        for (used, 0..) |found, i| try std.testing.expectEqual(r.fits(@intCast(i)), found);
    }

    try std.testing.expect(!(Rules{}).fits(255));
}

test "race state snapshot round trips within quantisation" {
    var s: State = .{ .time = 77, .echo = 5, .held = 12, .phase = .running, .heat = 3, .timer_ds = 31, .clock_ms = 61234, .you = 2, .count = 2 };

    s.cars[0] = .{ .slot = 2, .flags = CarFlag.boosting | CarFlag.grounded, .kind = 1, .lap = 1, .gate = 4, .place = 0, .age_ms = 48, .progress = 812.5, .motion = .{ .pos = .{ .x = 412.3, .y = 7.25, .z = -311.8 }, .yaw = 2.1, .pitch = -0.2, .roll = 0.4, .speed = 48.7, .side = -3.5, .vy = 2, .steer = -0.6, .tier = 3, .air = 1, .trick = 1, .spin = 4, .nitro = 0.75 } };
    s.cars[1] = .{ .slot = 7, .flags = CarFlag.bot, .kind = 27, .place = 1 };

    var w: Writer = .{};

    w.start(.{ .kind = .race_state, .code = 101, .token = 9 });
    s.write(&w);

    try std.testing.expect(w.len < 200);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = State.read(&r);
    const c = out.cars[0].motion;

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(Phase.running, out.phase);
    try std.testing.expectEqual(@as(u32, 61234), out.clock_ms);
    try std.testing.expectEqual(@as(u8, 4), out.cars[0].gate);
    try std.testing.expect(@abs(out.cars[0].progress - 812.5) < 0.01);
    try std.testing.expect(c.pos.distance(s.cars[0].motion.pos) < 0.05);
    try std.testing.expect(@abs(c.speed - 48.7) < 0.02);
    try std.testing.expect(@abs(c.side + 3.5) < 0.2);
    try std.testing.expect(@abs(c.roll - 0.4) < 0.03);
    try std.testing.expectEqual(@as(u8, 3), c.tier);
    try std.testing.expectEqual(@as(u8, 1), c.air);
    try std.testing.expect(@abs(c.nitro - 0.75) < 0.01);
    try std.testing.expectEqual(@as(u8, 1), out.cars[1].place);
    try std.testing.expectEqual(s.cars[1].kind, out.cars[1].kind);
    try std.testing.expect(out.find(7) != null);
    try std.testing.expect(out.find(3) == null);
}

test "a full race snapshot fits one packet and stays phone sized" {
    var s: State = .{ .count = slots };

    for (&s.cars, 0..) |*c, i| c.* = .{ .slot = @intCast(i) };

    var w: Writer = .{};

    w.start(.{ .kind = .race_state });
    s.write(&w);

    try std.testing.expect(w.len <= 580);

    s.event_head = combat_events;
    s.event_count = combat_events;
    for (&s.cars) |*c| {
        c.motion.crash = 130;
        c.fight = .{ .tool = brawl.pistol, .move = .swing, .spin = 0.1 };
    }

    s.cars[0].fight = .{ .tool = brawl.pistol, .mag = 8, .hull = 0.5, .move = .grab, .timer = 0.5, .target = 3, .held_by = 4, .heavy = true };
    for (&s.events) |*event| event.* = .{ .kind = .shot, .from = 0, .to = 1, .tool = brawl.pistol, .dir = .{ .x = 10 } };

    w.start(.{ .kind = .race_state });
    s.write(&w);
    try std.testing.expect(w.len < net.max_packet);
    var reader: Reader = .{ .data = w.bytes() };
    _ = reader.header() orelse return error.TestUnexpectedResult;
    const received = State.read(&reader);
    try std.testing.expect(reader.ok);
    try std.testing.expectEqual(s.event_count, received.event_count);
    try std.testing.expectEqual(s.events[combat_events - 1], received.events[combat_events - 1]);
    try std.testing.expectEqual(s.cars[0].fight.mag, received.cars[0].fight.mag);
    try std.testing.expectEqual(brawl.Move.grab, received.cars[0].fight.move);
    try std.testing.expectEqual(@as(u8, 4), received.cars[0].fight.held_by);
    try std.testing.expect(received.cars[0].fight.heavy);
    try std.testing.expectEqual(@as(u8, 130), received.cars[5].motion.crash);

    var ro: Roster = .{ .count = slots };

    for (&ro.entries, 0..) |*e, i| e.* = .{ .slot = @intCast(i), .name = net.nameOf("Racer") };
    ro.entries[0].kind = 28;

    var rw: Writer = .{};

    rw.start(.{ .kind = .race_roster });
    ro.write(&rw);

    try std.testing.expect(rw.len < net.max_packet);
    var rr: Reader = .{ .data = rw.bytes() };
    _ = rr.header() orelse return error.TestUnexpectedResult;
    const roster = Roster.read(&rr);
    try std.testing.expect(rr.ok);
    try std.testing.expectEqual(ro.count, roster.count);
    try std.testing.expectEqual(ro.entries[0].kind, roster.entries[0].kind);
}

test "race state snapshot ranks all drivers consistently for different recipients" {
    var snapshot: State = .{ .count = 5, .you = 8 };
    snapshot.cars[0] = .{ .slot = 8, .progress = 100 };
    snapshot.cars[1] = .{ .slot = 4, .progress = 100 };
    snapshot.cars[2] = .{ .slot = 6, .place = 1 };
    snapshot.cars[3] = .{ .slot = 0, .flags = CarFlag.watching, .progress = 200 };
    snapshot.cars[4] = .{ .slot = 9, .progress = 111 };

    try std.testing.expectEqual(@as(?u8, 4), snapshot.position(snapshot.you));
    snapshot.you = 6;
    try std.testing.expectEqual(@as(?u8, 1), snapshot.position(snapshot.you));
    try std.testing.expectEqual(@as(?u8, 2), snapshot.position(9));
    try std.testing.expectEqual(@as(?u8, 3), snapshot.position(4));
    try std.testing.expectEqual(@as(?u8, 4), snapshot.position(8));
    try std.testing.expectEqual(@as(?u8, null), snapshot.position(0));
}

test "race aim survives tap release, packet merging and continuous fire" {
    const at: Vec3 = .{ .x = 12, .y = 3, .z = -40 };
    var held: FightInput = .{};
    held.hold(.{ .fire = true, .camera_aim = at });
    held.spend();
    try std.testing.expectEqual(at, held.intent(true).camera_aim.?);
    held.flags |= FightInput.tap;
    held.hold(.{});
    var w: Writer = .{};
    (Input{ .fight = held }).write(&w);
    var reader: Reader = .{ .data = w.bytes() };
    var merged: FightInput = .{};
    merged.merge(Input.read(&reader).fight);
    try std.testing.expect(reader.ok and merged.intent(true).fire);
    try std.testing.expectEqual(at, merged.intent(true).camera_aim.?);
    merged.spend();
    merged.hold(.{});
    try std.testing.expect(merged.intent(true).camera_aim == null);
}

test "a rider's punches survive the trip and wait for the next tick" {
    var held: FightInput = .{};

    held.hold(.{ .kick = true, .attack = true, .side = -1, .camera_aim = .{ .x = 12, .y = 3, .z = -40 } });
    held.hold(.{ .attack_held = true });

    var w: Writer = .{};

    w.start(.{ .kind = .race_state });
    (Input{ .fight = held }).write(&w);

    var reader: Reader = .{ .data = w.bytes() };

    _ = reader.header() orelse return error.TestUnexpectedResult;

    const in = Input.read(&reader).fight.intent(false);

    try std.testing.expect(reader.ok);
    try std.testing.expect(in.kick and in.attack and in.attack_held and !in.grab);
    try std.testing.expectEqual(@as(f32, -1), in.side);

    held.spend();

    try std.testing.expect(!held.intent(false).kick);
}

test "input round trips its car" {
    const in: Input = .{ .time = 999, .ping = 63, .flags = InFlag.ready | InFlag.boosting, .kind = 29, .motion = .{ .pos = .{ .x = -301.5, .y = 3, .z = 44.25 }, .yaw = 5.9, .speed = -4, .steer = 1 } };
    var w: Writer = .{};

    w.start(.{ .kind = .race_input, .code = 3, .token = 4 });
    in.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Input.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(in.kind, out.kind);
    try std.testing.expect(out.motion.pos.distance(in.motion.pos) < 0.001);
    try std.testing.expect(@abs(out.motion.yaw - 5.9) < 0.001);
    try std.testing.expect(@abs(out.motion.steer - 1) < 0.01);
}

test "moves past the top speed count as teleports" {
    const a: Vec3 = .{ .x = 0, .z = 0 };
    const frame: f32 = 1.0 / 30.0;

    for ([_]struct { to: Vec3, dt: f32, ok: bool }{
        .{ .to = .{ .x = 4 }, .dt = frame, .ok = true },
        .{ .to = .{ .x = 9 }, .dt = frame, .ok = true },
        .{ .to = .{ .x = 30 }, .dt = frame, .ok = false },
        .{ .to = .{ .z = 400 }, .dt = 1, .ok = false },
    }) |case| {
        var lead: Lead = .{};

        try std.testing.expectEqual(case.ok, lead.allows(a, case.to, case.dt));
    }

    var fast: Lead = .{};
    var gone: f32 = 0;

    for (0..600) |_| {
        while (fast.allows(.{ .x = gone }, .{ .x = gone + 5 }, 0)) gone += 5;

        if (fast.allows(.{ .x = gone }, .{ .x = gone + 5 }, 1.0 / 60.0)) gone += 5;
    }

    try std.testing.expect(gone <= max_speed * 10 + move_slack);
}

test "moves held up on the way and delivered together are still believed" {
    var lead: Lead = .{};
    var x: f32 = 0;

    for (0..60) |_| {
        try std.testing.expect(lead.allows(.{ .x = x }, .{ .x = x + 1.4 }, 1.0 / 60.0));
        x += 1.4;
    }

    try std.testing.expect(lead.allows(.{ .x = x }, .{ .x = x + 25 }, 0.02));
    try std.testing.expect(!lead.allows(.{ .x = x }, .{ .x = x + 90 }, 0.02));
}

test "the least ranked time is quicker than any car can average" {
    for (vehicle.race_setups) |s| {
        for (vehicle.racephys.nitro_top) |boost| try std.testing.expect(leastTime(1000, 3) <= 3000 / (s.top * boost));
    }

    try std.testing.expect(leastTime(1000, 3) > 3000 / max_speed);
}

test "the local player always sits in the player slot" {
    try std.testing.expectEqual(race.player_slot, localIndex(3, 3));
    try std.testing.expectEqual(@as(usize, 3), localIndex(race.player_slot, 3));
    try std.testing.expectEqual(@as(usize, 5), localIndex(5, 3));
    try std.testing.expectEqual(race.player_slot, localIndex(race.player_slot, race.player_slot));
}

test "smoothing hides a correction without lagging a moving car" {
    var s: Smooth = .{};
    var m: Motion = .{ .pos = .{ .x = 0 } };

    _ = s.step(m, 1.0 / 60.0);

    m.pos.x = 1.5;

    const first = s.step(m, 1.0 / 60.0);

    try std.testing.expect(first.pos.x < 1.5 and first.pos.x > 0);

    var shown = first;

    for (0..90) |_| shown = s.step(m, 1.0 / 60.0);

    try std.testing.expect(@abs(shown.pos.x - 1.5) < 0.01);

    var fast: Smooth = .{};
    var car: Motion = .{ .speed = 50 };

    for (0..120) |_| {
        car.pos = car.pos.add(car.velocity().scale(1.0 / 60.0));
        shown = fast.step(car, 1.0 / 60.0);
    }

    try std.testing.expect(shown.pos.distance(car.pos) < 0.01);

    m.pos.x = 100;

    try std.testing.expect(@abs(s.step(m, 1.0 / 60.0).pos.x - 100) < 0.001);
}

test "extrapolation follows the heading" {
    const m: Motion = .{ .pos = .{}, .yaw = 0, .speed = 50 };
    const later = m.ahead(0.1, 0);

    try std.testing.expect(later.pos.distance(math.flatDir(0).scale(5)) < 0.01);
    try std.testing.expect(m.ahead(2, 0).pos.length() <= 50 * 0.3 + 0.01);
}

test "a room opens only on a map that is ready to play" {
    for (std.enums.values(terrain.Map)) |m| {
        const d = maps.get(m);

        try std.testing.expectEqual(d != null and d.?.ready, maps.playable(@backingInt(m)));
    }

    for ([_]terrain.Map{ .desert, .islands, .alpine, .construction, .japan, .forest, .neon, .forest_race, .desert_race, .neon_race, .battle_island, .battle_volcano }) |m| try std.testing.expect(maps.playable(@backingInt(m)));

    try std.testing.expectEqual(@as(u8, 19), @backingInt(terrain.Map.battle_island));
    try std.testing.expectEqual(@as(u8, 20), @backingInt(terrain.Map.retired_fjord));
    try std.testing.expectEqual(@as(u8, 21), @backingInt(terrain.Map.battle_volcano));
    try std.testing.expect(terrain.selected("battle_fjord") == null);
    try std.testing.expect(terrain.selected("retired_fjord") == null);
    try std.testing.expect(maps.get(.retired_fjord) == null);
    try std.testing.expect(maps.battle.get(.retired_fjord) == null);
    for ([_]u8{ 14, 20, 255 }) |id| try std.testing.expect(!maps.roomAllowed(id));
    for ([_]u8{ 18, 19, 21 }) |id| try std.testing.expect(maps.roomAllowed(id));

    try std.testing.expect(isRaceMapIndex(23));
    try std.testing.expect(!isRaceMapIndex(@backingInt(terrain.Map.neon)));
    const skyline = maps.get(.neon_race).?;
    try std.testing.expectEqualStrings("Skyline Circuit", skyline.name);
    try std.testing.expect(skyline.route != null);

    for ([_]terrain.Map{ .airspace, .retired_lab, .retired_fjord, .town }) |m| try std.testing.expect(!maps.playable(@backingInt(m)));

    for ([_]u8{ std.enums.values(terrain.Map).len, 200, 255 }) |m| try std.testing.expect(!maps.playable(m));
}
