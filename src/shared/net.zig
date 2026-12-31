const std = @import("std");
const math = @import("math.zig");
const team = @import("team.zig");
const points = @import("points.zig");
const court = @import("badminton_match.zig");
const swordnet = @import("swordnet.zig");

const Vec3 = math.Vec3;

pub const port: u16 = 27015;
pub const magic: u16 = 0xDF1E;
pub const version: u8 = 33;
pub const max_slots = 16;
pub const max_humans = 12;
pub const max_packet = 1200;
pub const name_len = 12;
pub const callsigns = [max_slots][]const u8{ "Rook", "Viper", "Ghost", "Ranger", "Echo", "Falcon", "Nomad", "Cinder", "Jackal", "Raven", "Onyx", "Mako", "Talon", "Drift", "Bishop", "Hawk" };
pub const tick_hz = 60;
pub const snapshot_every = 2;
pub const tick_ms: f64 = 1000.0 / @as(f64, tick_hz);
pub const max_hits = 6;
pub const respawn_s: f32 = 3;
pub const none: u8 = 255;
pub const max_events = 10;
pub const max_out_events = 6;
pub const max_ground = 64;
pub const max_air = 32;
pub const max_parked = 20;

pub const Racket = struct {
    pub const count = 6;
    const tag = 0xd0;
    const slot_mask = 0x0f;

    comptime {
        std.debug.assert(max_slots <= slot_mask + 1);
        std.debug.assert(tag > @import("weapons.zig").specs.len);
    }

    pub fn valid(style: u8) u8 {
        return if (style < count) style else 0;
    }

    pub fn offer(style: u8) u8 {
        return tag | valid(style);
    }

    pub fn requested(weapon: u8) ?u8 {
        return if (weapon >= tag and weapon < tag + count) weapon - tag else null;
    }

    pub fn pack(slot: u8, style: u8) u8 {
        return slot | valid(style) << 4;
    }

    pub fn slotOf(raw: u8) u8 {
        return raw & slot_mask;
    }

    pub fn styleOf(raw: u8) u8 {
        return valid(raw >> 4);
    }
};

pub const Kind = enum(u8) { create, join, input, leave, joined, reject, snapshot, roster, probe, probe_reply, hello, challenge, login, profile, board, race_input, race_state, race_roster, drone_input, drone_state, jet_input, jet_state, _ };

pub const Reason = enum(u8) { no_room, full, bad_version, bad_map, busy, bad_login, locked, bad_name, bad_pass, no_login, private, _ };

pub const Header = struct {
    kind: Kind,
    code: u16 = 0,
    token: u32 = 0,
};

pub const header_len = 10;

pub const Writer = struct {
    buf: [max_packet]u8 = undefined,
    len: usize = 0,

    pub fn start(w: *Writer, h: Header) void {
        w.len = 0;
        w.u16v(magic);
        w.u8v(version);
        w.u8v(@backingInt(h.kind));
        w.u16v(h.code);
        w.u32v(h.token);
    }

    pub fn bytes(w: *const Writer) []const u8 {
        return w.buf[0..w.len];
    }

    pub fn u8v(w: *Writer, v: u8) void {
        if (w.len + 1 > w.buf.len) return;

        w.buf[w.len] = v;
        w.len += 1;
    }

    pub fn i8v(w: *Writer, v: i8) void {
        w.u8v(@bitCast(v));
    }

    pub fn u16v(w: *Writer, v: u16) void {
        w.u8v(@truncate(v));
        w.u8v(@truncate(v >> 8));
    }

    pub fn i16v(w: *Writer, v: i16) void {
        w.u16v(@bitCast(v));
    }

    pub fn u32v(w: *Writer, v: u32) void {
        w.u16v(@truncate(v));
        w.u16v(@truncate(v >> 16));
    }

    pub fn f32v(w: *Writer, v: f32) void {
        w.u32v(@bitCast(v));
    }

    pub fn vec(w: *Writer, v: Vec3) void {
        w.f32v(v.x);
        w.f32v(v.y);
        w.f32v(v.z);
    }

    pub fn name(w: *Writer, n: [name_len]u8) void {
        for (n) |ch| w.u8v(ch);
    }
};

pub const Reader = struct {
    data: []const u8,
    at: usize = 0,
    ok: bool = true,

    pub fn header(r: *Reader) ?Header {
        if (r.u16v() != magic) return null;

        const ver = r.u8v();
        const kind: Kind = @fromBackingInt(@intCast(r.u8v()));
        const code = r.u16v();
        const token = r.u32v();

        if (!r.ok) return null;

        if (ver != version) return .{ .kind = .reject, .code = code, .token = 0xFFFF_FFFF };

        return .{ .kind = kind, .code = code, .token = token };
    }

    pub fn u8v(r: *Reader) u8 {
        if (r.at + 1 > r.data.len) {
            r.ok = false;

            return 0;
        }

        r.at += 1;

        return r.data[r.at - 1];
    }

    pub fn i8v(r: *Reader) i8 {
        return @bitCast(r.u8v());
    }

    pub fn u16v(r: *Reader) u16 {
        const lo: u16 = r.u8v();
        const hi: u16 = r.u8v();

        return lo | hi << 8;
    }

    pub fn i16v(r: *Reader) i16 {
        return @bitCast(r.u16v());
    }

    pub fn u32v(r: *Reader) u32 {
        const lo: u32 = r.u16v();
        const hi: u32 = r.u16v();

        return lo | hi << 16;
    }

    pub fn f32v(r: *Reader) f32 {
        const v: f32 = @bitCast(r.u32v());

        return if (std.math.isFinite(v)) v else 0;
    }

    pub fn vec(r: *Reader) Vec3 {
        return .{ .x = r.f32v(), .y = r.f32v(), .z = r.f32v() };
    }

    pub fn name(r: *Reader) [name_len]u8 {
        var n: [name_len]u8 = @splat(0);

        for (&n) |*ch| {
            const v = r.u8v();

            ch.* = if (v >= 32 and v < 127) v else 0;
        }

        return n;
    }
};

pub fn qx(v: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * 32), -32767, 32767));
}

pub fn qy(v: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * 64), -32767, 32767));
}

pub fn dx(v: i16) f32 {
    return @as(f32, @floatFromInt(v)) / 32;
}

pub fn dy(v: i16) f32 {
    return @as(f32, @floatFromInt(v)) / 64;
}

pub fn qyaw(yaw: f32) u16 {
    const tau = std.math.pi * 2;
    const turns = @mod(yaw, tau) / tau;

    return @intFromFloat(@mod(@round(turns * 65536), 65536));
}

pub fn dyaw(v: u16) f32 {
    return @as(f32, @floatFromInt(v)) / 65536 * std.math.pi * 2;
}

pub fn qpitch(p: f32) i8 {
    return @intFromFloat(std.math.clamp(@round(p / 1.6 * 127), -127, 127));
}

pub fn dpitch(v: i8) f32 {
    return @as(f32, @floatFromInt(v)) / 127 * 1.6;
}

pub fn qvel(v: f32) i8 {
    return @intFromFloat(std.math.clamp(@round(v * 4), -127, 127));
}

pub fn dvel(v: i8) f32 {
    return @as(f32, @floatFromInt(v)) / 4;
}

pub fn qangle(a: f32) i16 {
    const tau = std.math.pi * 2;
    const wrapped = @mod(a + std.math.pi, tau) - std.math.pi;

    return @intFromFloat(std.math.clamp(@round(wrapped / std.math.pi * 32767), -32767, 32767));
}

pub fn dangle(v: i16) f32 {
    return @as(f32, @floatFromInt(v)) / 32767 * std.math.pi;
}

fn qsmall(v: f32, scale: f32) i8 {
    return @intFromFloat(std.math.clamp(@round(v * scale), -127, 127));
}

fn qbyte(v: f32, scale: f32) u8 {
    return @intFromFloat(std.math.clamp(@round(v * scale), 0, 255));
}

pub const RideKind = struct {
    pub const none: u8 = 0;
    pub const ground: u8 = 1;
    pub const air: u8 = 2;
    pub const ship: u8 = 3;
    pub const truck: u8 = 4;
    pub const fighter: u8 = 5;
};

pub const RideFlag = struct {
    pub const occupied: u8 = 1;
    pub const grounded: u8 = 2;
    pub const boosting: u8 = 4;
    pub const wrecked: u8 = 8;
    pub const passenger: u8 = 16;
    pub const seat_bits: u8 = 96;
    pub const horn: u8 = 128;
};

pub const Ride = struct {
    kind: u8 = RideKind.none,
    index: u8 = 0,
    model: u8 = 0,
    flags: u8 = 0,
    pos: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    speed: f32 = 0,
    steer: f32 = 0,
    gun: f32 = 0,

    // Ground cars have no wheelie angle. Reuse its signed byte for the two
    // independent pivots, including during a reversing or aborted launch.
    pub fn setFolds(d: *Ride, front: f32, rear: f32) void {
        const a = qbyte(std.math.clamp(front, 0, 1), 15);
        const b = qbyte(std.math.clamp(rear, 0, 1), 15);
        const raw: i8 = @bitCast(a | (b << 4));
        d.gun = @as(f32, @floatFromInt(raw)) / 200;
    }

    pub fn folds(d: Ride) [2]f32 {
        const raw: u8 = @bitCast(d.gunByte());
        return .{ @as(f32, @floatFromInt(raw & 15)) / 15, @as(f32, @floatFromInt(raw >> 4)) / 15 };
    }

    fn gunByte(d: Ride) i8 {
        if (d.kind == RideKind.ground and d.gun <= -0.64) return -128;

        return qsmall(d.gun, 200);
    }

    pub fn write(d: Ride, w: *Writer) void {
        w.u8v(d.kind);

        if (d.kind == RideKind.none) return;

        w.u8v(d.index);
        if (d.kind == RideKind.fighter) w.u8v(d.model);
        w.u8v(d.flags);
        w.vec(d.pos);
        w.u16v(qyaw(d.yaw));
        w.i16v(qangle(d.pitch));
        w.i16v(qangle(d.roll));
        w.i16v(@intFromFloat(std.math.clamp(@round(d.speed * 64), -32767, 32767)));
        w.i8v(qsmall(d.steer, 100));
        w.i8v(d.gunByte());
    }

    pub fn read(r: *Reader) Ride {
        var d: Ride = .{ .kind = r.u8v() };

        if (d.kind == RideKind.none) return d;

        d.index = r.u8v();
        if (d.kind == RideKind.fighter) d.model = r.u8v();
        d.flags = r.u8v();
        d.pos = r.vec();
        d.yaw = dyaw(r.u16v());
        d.pitch = dangle(r.i16v());
        d.roll = dangle(r.i16v());
        d.speed = @as(f32, @floatFromInt(r.i16v())) / 64;
        d.steer = @as(f32, @floatFromInt(r.i8v())) / 100;
        d.gun = @as(f32, @floatFromInt(r.i8v())) / 200;

        if (d.kind > RideKind.fighter) d.kind = RideKind.none;

        return d;
    }

    pub fn seat(d: Ride) u8 {
        if (d.flags & RideFlag.passenger == 0) return 0;

        return ((d.flags & RideFlag.seat_bits) >> 5) + 1;
    }

    pub fn sitIn(d: *Ride, slot: u8) void {
        d.flags &= ~(RideFlag.passenger | RideFlag.seat_bits);

        if (slot == 0) return;

        d.flags |= RideFlag.passenger | (((slot - 1) << 5) & RideFlag.seat_bits);
    }

    pub fn drives(d: Ride) bool {
        return d.flags & RideFlag.occupied != 0 and d.flags & RideFlag.passenger == 0;
    }

    pub fn carriesCar(d: Ride) bool {
        return d.flags & RideFlag.passenger == 0 or d.flags & RideFlag.occupied == 0;
    }

    pub fn valid(d: Ride) bool {
        return switch (d.kind) {
            RideKind.ground => d.index < max_ground,
            RideKind.air => d.index < max_air,
            RideKind.fighter => d.index < max_air and d.model < @import("hangar.zig").fleet.len,
            RideKind.ship, RideKind.truck => d.index < @import("maps/battle_maps.zig").most_berths,
            else => false,
        };
    }
};

pub const EventKind = enum(u8) { fire, boom, swing, claim, back, block, deny, salvo, _ };

// Salvos carry effects only. Hull damage is acknowledged separately.
pub const Salvo = struct {
    pub const tracer: u8 = 3;
    pub const flare: u8 = 4;
};

pub const Shot = struct {
    pub const rocket: u8 = 0;
    pub const grenade: u8 = 1;
    pub const fireball: u8 = 2;
    pub const count: u8 = 3;
};

pub const Event = struct {
    seq: u16 = 0,
    kind: EventKind = .fire,
    slot: u8 = 0,
    id: u16 = 0,
    what: u8 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    radius: f32 = 0,
    gravity: f32 = 0,
    life: f32 = 0,
    damage: f32 = 0,
    knockback: f32 = 0,
    ticks: u8 = 0,
    from: u8 = none,
    old: u16 = 0,
    rally: u8 = 0,
    lived: f32 = 0,
    at: u32 = 0,
    age_ms: u16 = 0,
    yaw: f32 = 0,
    pitch: f32 = 0,

    pub fn write(e: Event, w: *Writer) void {
        w.u16v(e.seq);
        w.u8v(@backingInt(e.kind));
        w.u8v(e.slot);
        w.u16v(e.id);
        w.u8v(e.what);

        switch (e.kind) {
            .swing => w.u32v(e.at),
            .claim => {
                w.vec(e.pos);
                w.vec(e.vel);
                w.u32v(e.at);
                w.u16v(e.age_ms);
                w.i16v(qangle(e.yaw));
                w.i16v(qangle(e.pitch));
                w.u8v(e.from);
                w.u16v(e.old);
            },
            .block => {
                w.vec(e.pos);
                w.u8v(e.from);
                w.u8v(e.rally);
            },
            .deny => {
                w.u8v(e.from);
                w.u16v(e.old);
            },
            .back => {
                e.writeShot(w);
                w.u8v(e.from);
                w.u16v(e.old);
                w.u8v(e.rally);
                w.u8v(qbyte(e.lived, 20));
            },
            else => e.writeShot(w),
        }
    }

    fn writeShot(e: Event, w: *Writer) void {
        w.vec(e.pos);
        w.i16v(@intFromFloat(std.math.clamp(@round(e.vel.x * 16), -32767, 32767)));
        w.i16v(@intFromFloat(std.math.clamp(@round(e.vel.y * 16), -32767, 32767)));
        w.i16v(@intFromFloat(std.math.clamp(@round(e.vel.z * 16), -32767, 32767)));
        w.u8v(qbyte(e.radius, 10));
        w.u8v(qbyte(e.gravity, 4));
        w.u8v(qbyte(e.life, 20));
        w.u16v(@intFromFloat(std.math.clamp(@round(e.damage), 0, 65535)));
        w.u8v(qbyte(e.knockback, 4));
        w.u8v(e.ticks);
    }

    pub fn read(r: *Reader) Event {
        var e: Event = .{};

        e.seq = r.u16v();
        e.kind = @fromBackingInt(@intCast(r.u8v()));
        e.slot = r.u8v();
        e.id = r.u16v();
        e.what = r.u8v();

        switch (e.kind) {
            .swing => e.at = r.u32v(),
            .claim => {
                e.pos = r.vec();
                e.vel = r.vec();
                e.at = r.u32v();
                e.age_ms = r.u16v();
                e.yaw = dangle(r.i16v());
                e.pitch = dangle(r.i16v());
                e.from = r.u8v();
                e.old = r.u16v();
            },
            .block => {
                e.pos = r.vec();
                e.from = r.u8v();
                e.rally = r.u8v();
            },
            .deny => {
                e.from = r.u8v();
                e.old = r.u16v();
            },
            .back => {
                e.readShot(r);
                e.from = r.u8v();
                e.old = r.u16v();
                e.rally = r.u8v();
                e.lived = @as(f32, @floatFromInt(r.u8v())) / 20;
            },
            else => e.readShot(r),
        }

        return e;
    }

    fn readShot(e: *Event, r: *Reader) void {
        e.pos = r.vec();
        e.vel = .{ .x = @as(f32, @floatFromInt(r.i16v())) / 16, .y = @as(f32, @floatFromInt(r.i16v())) / 16, .z = @as(f32, @floatFromInt(r.i16v())) / 16 };
        e.radius = @as(f32, @floatFromInt(r.u8v())) / 10;
        e.gravity = @as(f32, @floatFromInt(r.u8v())) / 4;
        e.life = @as(f32, @floatFromInt(r.u8v())) / 20;
        e.damage = @floatFromInt(r.u16v());
        e.knockback = @as(f32, @floatFromInt(r.u8v())) / 4;
        e.ticks = r.u8v();
    }

    pub fn valid(e: Event) bool {
        return (e.kind == .fire or e.kind == .boom) and e.what < Shot.count;
    }

    pub fn duel(e: Event) bool {
        return e.kind == .back or e.kind == .block or e.kind == .deny;
    }
};

pub const Hit = struct {
    id: u16,
    target: u8,
    amount: f32,
    at: Vec3,
    head: bool,
    splash: bool,
    view: u32,
    soft: bool = false,
    hull: bool = false,
    shot: u16 = 0,

    pub fn write(h: Hit, w: *Writer) void {
        w.u16v(h.id);
        w.u8v(h.target);
        w.u16v(@intFromFloat(std.math.clamp(h.amount * 10, 0, 65535)));
        w.vec(h.at);
        w.u8v(@as(u8, @intFromBool(h.head)) | @as(u8, @intFromBool(h.splash)) << 1 | @as(u8, @intFromBool(h.soft)) << 2 | @as(u8, @intFromBool(h.hull)) << 3);
        w.u32v(h.view);
        w.u16v(h.shot);
    }

    pub fn read(r: *Reader) Hit {
        const id = r.u16v();
        const target = r.u8v();
        const amount = @as(f32, @floatFromInt(r.u16v())) / 10;
        const at = r.vec();
        const flags = r.u8v();
        const view = r.u32v();
        const shot = r.u16v();

        return .{ .id = id, .target = target, .amount = amount, .at = at, .head = flags & 1 != 0, .splash = flags & 2 != 0, .view = view, .soft = flags & 4 != 0, .hull = flags & 8 != 0, .shot = shot };
    }
};

pub const InFlag = struct {
    pub const alive: u8 = 1;
    pub const aiming: u8 = 2;
    pub const grounded: u8 = 4;
    pub const loading: u8 = 8;
    pub const jetpack: u8 = 16;
    pub const wrecked: u8 = 32;
    pub const low: u8 = 64;
    pub const slide: u8 = 128;
};

pub const Input = struct {
    time: u32 = 0,
    view: u32 = 0,
    seen: u32 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    flags: u8 = 0,
    weapon: u8 = 0,
    shots: u8 = 0,
    hits: [max_hits]Hit = undefined,
    hit_count: u8 = 0,
    ride: Ride = .{},
    events: [max_out_events]Event = undefined,
    event_count: u8 = 0,
    look: u8 = none,
    colors: u16 = 0,

    badminton: ?court.Press = null,
    sword: ?swordnet.Keys = null,

    pub fn write(in: Input, w: *Writer) void {
        w.u32v(in.time);
        w.u32v(in.view);
        w.u32v(in.seen);
        w.vec(in.pos);
        w.i16v(qx(in.vel.x));
        w.i16v(qx(in.vel.y));
        w.i16v(qx(in.vel.z));
        w.u16v(qyaw(in.yaw));
        w.i8v(qpitch(in.pitch));
        w.u8v(in.flags);
        w.u8v(in.weapon);
        w.u8v(in.shots);
        w.u8v(in.hit_count);

        for (in.hits[0..in.hit_count]) |h| h.write(w);

        in.ride.write(w);
        w.u8v(in.event_count);

        for (in.events[0..in.event_count]) |e| e.write(w);

        w.u8v(in.look);
        w.u16v(in.colors);
        if (in.badminton) |p| {
            w.u8v(court.tag);
            p.write(w);
        }
        if (in.sword) |k| {
            w.u8v(swordnet.tag);
            k.write(w);
        }
    }

    pub fn read(r: *Reader) Input {
        var in: Input = .{};

        in.time = r.u32v();
        in.view = r.u32v();
        in.seen = r.u32v();
        in.pos = r.vec();
        in.vel = .{ .x = dx(r.i16v()), .y = dx(r.i16v()), .z = dx(r.i16v()) };
        in.yaw = dyaw(r.u16v());
        in.pitch = dpitch(r.i8v());
        in.flags = r.u8v();
        in.weapon = r.u8v();
        in.shots = r.u8v();
        in.hit_count = @min(r.u8v(), max_hits);

        for (in.hits[0..in.hit_count]) |*h| h.* = Hit.read(r);

        in.ride = Ride.read(r);
        in.event_count = @min(r.u8v(), max_out_events);

        for (in.events[0..in.event_count]) |*e| e.* = Event.read(r);

        in.look = r.u8v();
        in.colors = r.u16v();
        if (r.ok and r.at < r.data.len and r.data[r.at] == court.tag) {
            r.at += 1;
            in.badminton = court.Press.read(r);
        }
        if (r.ok and r.at < r.data.len and r.data[r.at] == swordnet.tag) {
            r.at += 1;
            in.sword = swordnet.Keys.read(r);
        }

        return in;
    }
};

pub const EntFlag = struct {
    pub const alive: u16 = 1;
    pub const bot: u16 = 2;
    pub const aiming: u16 = 4;
    pub const grounded: u16 = 8;
    pub const riding: u16 = 16;
    pub const jetpack: u16 = 32;
    pub const swing: u16 = 64;
    pub const wide: u16 = 128;
    pub const low: u16 = 256;
    pub const slide: u16 = 512;
};

const weapon_mask: u8 = 63;

comptime {
    std.debug.assert(@import("weapons.zig").specs.len <= weapon_mask);
}

pub const Ent = struct {
    slot: u8 = 0,
    flags: u16 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    hp: u8 = 0,
    weapon: u8 = 0,
    shots: u8 = 0,
    kills: u8 = 0,
    deaths: u8 = 0,
    attacker: u8 = none,
    warp: u8 = 0,
    ride: Ride = .{},

    pub fn write(e: Ent, w: *Writer) void {
        const scale: f32 = if (e.flags & EntFlag.wide != 0) 0.25 else 1;
        w.u8v(e.slot);
        w.u8v(@truncate(e.flags));
        w.i16v(qx(e.pos.x * scale));
        w.i16v(qy(e.pos.y * scale));
        w.i16v(qx(e.pos.z * scale));
        w.i8v(qvel(e.vel.x));
        w.i8v(qvel(e.vel.z));
        w.u16v(qyaw(e.yaw));
        w.i8v(qpitch(e.pitch));
        w.u8v(e.hp);
        w.u8v((e.weapon & weapon_mask) | @as(u8, @truncate(e.flags >> 8)) << 6);
        w.u8v(e.shots);
        w.u8v(e.kills);
        w.u8v(e.deaths);
        w.u8v(e.attacker);
        w.u8v(e.warp);

        if (e.flags & EntFlag.riding != 0) e.ride.write(w);
    }

    pub fn read(r: *Reader) Ent {
        var e: Ent = .{};

        e.slot = r.u8v();
        e.flags = r.u8v();
        const scale: f32 = if (e.flags & EntFlag.wide != 0) 4 else 1;
        e.pos.x = dx(r.i16v()) * scale;
        e.pos.y = dy(r.i16v()) * scale;
        e.pos.z = dx(r.i16v()) * scale;
        e.vel.x = dvel(r.i8v());
        e.vel.z = dvel(r.i8v());
        e.yaw = dyaw(r.u16v());
        e.pitch = dpitch(r.i8v());
        e.hp = r.u8v();
        const packed_gun = r.u8v();

        e.weapon = packed_gun & weapon_mask;
        e.flags |= @as(u16, packed_gun >> 6) << 8;
        e.shots = r.u8v();
        e.kills = r.u8v();
        e.deaths = r.u8v();
        e.attacker = r.u8v();
        e.warp = r.u8v();

        if (e.flags & EntFlag.riding != 0) e.ride = Ride.read(r);

        return e;
    }
};

pub const Snapshot = struct {
    const compact_y_max = std.math.maxInt(i16);

    time: u32 = 0,
    echo: u32 = 0,
    held: u16 = 0,
    hit_ack: u16 = 0,
    clock: Clock = .{},
    mode: team.Mode = .ffa,
    score: [2]u8 = .{ 0, 0 },
    points: ?points.State = null,
    you: u8 = 0,
    count: u8 = 0,
    ents: [max_slots]Ent = undefined,
    events: [max_events]Event = undefined,
    event_count: u8 = 0,
    flight_velocity: bool = false,
    badminton: ?court.Update = null,
    sword: ?swordnet.Update = null,

    pub fn write(s: Snapshot, w: *Writer) void {
        w.u32v(s.time);
        w.u32v(s.echo);
        w.u16v(s.held);
        w.u16v(s.hit_ack);
        s.clock.write(w);
        w.u8v(@backingInt(s.mode));
        w.u8v(s.score[0]);
        w.u8v(s.score[1]);
        w.u8v(@intFromBool(s.points != null));

        if (s.points) |*p| points.write(p, w);

        w.u8v(s.you);
        w.u8v(s.count);

        for (s.ents[0..s.count]) |e| e.write(w);

        w.u8v(s.event_count);

        for (s.events[0..s.event_count]) |e| e.write(w);

        // Extend only saturated heights. Older clients can still read the
        // original snapshot and leave the extra altitude words unread.
        const base_len = w.len;
        for (s.ents[0..s.count]) |e| {
            if (e.flags & EntFlag.wide != 0 or qy(e.pos.y) != compact_y_max) continue;
            if (w.buf.len - w.len < @sizeOf(f32)) {
                w.len = base_len;
                return;
            }
            w.f32v(e.pos.y);
        }

        // Keep the base packet and the high-altitude extension readable by
        // earlier clients. Send one extra byte for each active jetpack only.
        const flight_start = w.len;
        for (s.ents[0..s.count]) |e| {
            if (e.flags & EntFlag.jetpack == 0) continue;
            if (w.len == w.buf.len) {
                w.len = flight_start;
                return;
            }
            w.i8v(qvel(e.vel.y));
        }
        if (s.badminton) |update| {
            w.u8v(court.tag);
            update.write(w);
        }
        if (s.sword) |*update| {
            w.u8v(swordnet.tag);
            update.write(w);
        }
    }

    pub fn read(r: *Reader) Snapshot {
        var s: Snapshot = .{};

        s.time = r.u32v();
        s.echo = r.u32v();
        s.held = r.u16v();
        s.hit_ack = r.u16v();
        s.clock = Clock.read(r);
        s.mode = @fromBackingInt(@intCast(r.u8v()));
        s.score = .{ r.u8v(), r.u8v() };

        if (r.u8v() != 0) s.points = points.read(r);

        s.you = r.u8v();
        s.count = @min(r.u8v(), max_slots);

        for (s.ents[0..s.count]) |*e| e.* = Ent.read(r);

        s.event_count = @min(r.u8v(), max_events);

        for (s.events[0..s.event_count]) |*e| e.* = Event.read(r);

        if (r.ok and r.at < r.data.len) {
            for (s.ents[0..s.count]) |*e| {
                if (e.flags & EntFlag.wide == 0 and e.pos.y == dy(compact_y_max)) e.pos.y = r.f32v();
            }
        }
        if (r.ok and r.at < r.data.len) {
            for (s.ents[0..s.count]) |*e| {
                if (e.flags & EntFlag.jetpack != 0) e.vel.y = dvel(r.i8v());
            }
            s.flight_velocity = r.ok;
        }
        if (r.ok and r.at < r.data.len and r.data[r.at] == court.tag) {
            r.at += 1;
            s.badminton = court.Update.read(r);
        }
        if (r.ok and r.at < r.data.len and r.data[r.at] == swordnet.tag) {
            r.at += 1;
            s.sword = swordnet.Update.read(r);
        }

        return s;
    }
};

pub const round_lengths = [_]u8{ 10, 15, 20 };
pub const default_minutes: u8 = round_lengths[0];
pub const results_s: f32 = 15;
pub const bot_respawn_s: f32 = 4;
pub const bot_fill: u8 = 6;
pub const offline_bots: u8 = max_slots - 1;
pub const max_room_bots: u8 = max_slots - 1;
pub const sniper_only_bit: u8 = 0x80;
pub const drone_bit: u8 = 0x10;

pub fn roomBots(b: u8) u8 {
    return @min(b & ~(sniper_only_bit | team.flag_mask | drone_bit), max_room_bots);
}

pub fn roomMode(b: u8) team.Mode {
    return team.fromBits(b);
}

pub fn playByte(play: ?points.Mode) u8 {
    return if (play) |m| @as(u8, @backingInt(m)) + 1 else 0;
}

pub fn playOf(b: u8) ?points.Mode {
    return switch (b) {
        1 => .hill,
        2 => .push,
        else => null,
    };
}

pub fn roomSniperOnly(b: u8) bool {
    return b & sniper_only_bit != 0;
}

pub const foe_pick_s: f32 = 0.6;

pub fn foeScore(dist: f32, current: bool, revenge: bool, jitter: f32) f32 {
    var score = dist + jitter * 6;

    if (current) score -= 12;
    if (revenge) score -= 30;

    return score;
}

pub fn matchMinutes(asked: u8) u8 {
    if (asked < 13) return 10;

    if (asked < 18) return 15;

    return 20;
}

pub const Phase = enum(u2) { waiting, live, results, _ };

pub const Clock = struct {
    phase: Phase = .waiting,
    minutes: u8 = default_minutes,
    round: u4 = 0,
    left_ds: u16 = 0,

    pub const wire_len = 3;

    pub fn write(k: Clock, w: *Writer) void {
        const length: u8 = switch (matchMinutes(k.minutes)) {
            10 => 0,
            15 => 1,
            else => 2,
        };

        w.u8v(@as(u8, @backingInt(k.phase)) | length << 2 | @as(u8, k.round) << 4);
        w.u16v(k.left_ds);
    }

    pub fn read(r: *Reader) Clock {
        const b = r.u8v();
        const left = r.u16v();

        return .{ .phase = @fromBackingInt(@as(u2, @truncate(b))), .minutes = round_lengths[@min(2, (b >> 2) & 3)], .round = @truncate(b >> 4), .left_ds = left };
    }

    pub fn seconds(k: Clock) f32 {
        return @as(f32, @floatFromInt(k.left_ds)) / 10;
    }
};

pub fn newer(a: u16, b: u16) bool {
    return @as(i16, @bitCast(a -% b)) > 0;
}

pub fn nameOf(text: []const u8) [name_len]u8 {
    var n: [name_len]u8 = @splat(0);
    var i: usize = 0;

    for (text) |ch| {
        if (i >= name_len) break;

        if (ch < 32 or ch >= 127) continue;

        n[i] = ch;
        i += 1;
    }

    return n;
}

pub fn nameSlice(n: *const [name_len]u8) []const u8 {
    return std.mem.sliceTo(n, 0);
}

test "roundtrip" {
    var in: Input = .{ .time = 5, .pos = .{ .x = 1, .y = 2, .z = 3 }, .yaw = 1.2, .pitch = -0.4, .hit_count = 1 };

    in.hits[0] = .{ .id = 7, .target = 3, .amount = 12.5, .at = .{ .x = 4 }, .head = true, .splash = false, .view = 99 };

    var w: Writer = .{};

    w.start(.{ .kind = .input, .code = 427, .token = 1234 });

    in.write(&w);

    var r: Reader = .{ .data = w.bytes() };
    const h = r.header().?;
    const out = Input.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(@as(u16, 427), h.code);
    try std.testing.expectEqual(@as(u16, 7), out.hits[0].id);
    try std.testing.expect(@abs(out.yaw - 1.2) < 0.001);
    try std.testing.expect(newer(2, 65535));
}

test "snapshot rides and events" {
    var s: Snapshot = .{ .time = 9, .count = 1 };

    s.ents[0] = .{ .slot = 2, .flags = EntFlag.riding, .ride = .{ .kind = RideKind.air, .index = 5, .flags = RideFlag.occupied, .pos = .{ .x = 10, .y = 700, .z = -3 }, .yaw = 1, .pitch = -0.3, .roll = 0.5, .speed = 80 } };
    s.events[0] = .{ .seq = 4, .kind = .boom, .slot = 2, .id = 77, .what = Shot.grenade, .pos = .{ .x = 1, .y = 2, .z = 3 }, .radius = 6.5, .damage = 120 };
    s.event_count = 1;

    var w: Writer = .{};

    w.start(.{ .kind = .snapshot, .code = 1, .token = 1 });
    s.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Snapshot.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(@as(u8, 5), out.ents[0].ride.index);
    try std.testing.expect(@abs(out.ents[0].ride.pos.y - 700) < 0.01);
    try std.testing.expect(@abs(out.ents[0].ride.roll - 0.5) < 0.001);
    try std.testing.expectEqual(@as(u16, 77), out.events[0].id);
    try std.testing.expectEqual(EventKind.boom, out.events[0].kind);
    try std.testing.expect(@abs(out.events[0].radius - 6.5) < 0.01);
}

test "parry events round trip" {
    var in: Input = .{ .seen = 77, .event_count = 2 };

    in.events[0] = .{ .seq = 1, .kind = .swing, .what = 1, .at = 90210 };
    in.events[1] = .{ .seq = 2, .kind = .claim, .id = 9, .what = Shot.grenade, .pos = .{ .x = 3 }, .vel = .{ .z = 21.7 }, .at = 90300, .age_ms = 640, .yaw = -1.1, .pitch = 0.3, .from = 4, .old = 31 };

    var w: Writer = .{};

    in.write(&w);

    var r: Reader = .{ .data = w.bytes() };
    const got = Input.read(&r);

    try std.testing.expect(r.ok and r.at == w.len);
    try std.testing.expectEqual(@as(u32, 77), got.seen);
    try std.testing.expectEqual(@as(u32, 90210), got.events[0].at);
    try std.testing.expectEqual(@as(u16, 31), got.events[1].old);
    try std.testing.expectEqual(@as(u16, 640), got.events[1].age_ms);
    try std.testing.expectApproxEqAbs(@as(f32, -1.1), got.events[1].yaw, 0.001);

    var s: Snapshot = .{ .event_count = 3 };

    s.events[0] = .{ .seq = 5, .kind = .back, .slot = 2, .id = 9, .what = Shot.grenade, .life = 1.5, .ticks = 3, .from = 4, .old = 31, .rally = 6, .lived = 2.5 };
    s.events[1] = .{ .seq = 6, .kind = .block, .slot = 2, .from = 4, .pos = .{ .y = 1 }, .rally = 1 };
    s.events[2] = .{ .seq = 7, .kind = .deny, .slot = 1, .id = 12, .from = 4, .old = 31 };
    w = .{};
    s.write(&w);
    r = .{ .data = w.bytes() };

    const back = Snapshot.read(&r);

    try std.testing.expect(r.ok and r.at == w.len);
    try std.testing.expectEqual(@as(u8, 3), back.events[0].ticks);
    try std.testing.expectEqual(@as(u8, 6), back.events[0].rally);
    try std.testing.expectEqual(@as(f32, 2.5), back.events[0].lived);
    try std.testing.expectEqual(@as(u8, 4), back.events[1].from);
    try std.testing.expectEqual(@as(u16, 12), back.events[2].id);
}

test "the largest snapshot and input fit in one packet" {
    var s: Snapshot = .{ .count = max_slots, .event_count = max_events };

    for (&s.ents, 0..) |*e, i| e.* = .{ .slot = @intCast(i), .flags = EntFlag.alive | EntFlag.riding, .pos = .{ .y = 900 }, .ride = .{ .kind = RideKind.air, .index = 1, .flags = RideFlag.occupied } };

    for (&s.events, 0..) |*e, i| e.* = .{ .seq = @intCast(i), .kind = .back, .what = Shot.rocket };

    var w: Writer = .{};

    w.start(.{ .kind = .snapshot });
    s.write(&w);

    try std.testing.expect(w.len < max_packet);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Snapshot.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(@as(f32, 900), out.ents[max_slots - 1].pos.y);
    try std.testing.expectEqual(EventKind.back, out.events[max_events - 1].kind);

    var in: Input = .{ .hit_count = max_hits, .event_count = max_out_events, .ride = .{ .kind = RideKind.air } };

    for (&in.hits) |*h| h.* = .{ .id = 1, .target = 1, .amount = 1, .at = .{}, .head = false, .splash = true, .view = 1, .shot = 4 };

    for (&in.events) |*e| e.* = .{ .kind = .claim };

    w.start(.{ .kind = .input });
    in.write(&w);

    try std.testing.expect(w.len < max_packet);
}

test "snapshots retain high player altitudes" {
    var s: Snapshot = .{ .count = 3 };
    s.ents[0] = .{ .slot = 0, .pos = .{ .y = 550 } };
    s.ents[1] = .{ .slot = 1, .pos = .{ .y = 20 } };
    s.ents[2] = .{ .slot = 2, .pos = .{ .y = 2400 } };

    var writer: Writer = .{};
    s.write(&writer);
    var reader: Reader = .{ .data = writer.bytes() };
    const decoded = Snapshot.read(&reader);

    try std.testing.expect(reader.ok);
    for (s.ents[0..s.count], decoded.ents[0..decoded.count]) |before, after| {
        try std.testing.expectEqual(before.pos.y, after.pos.y);
    }
}

test "jetpack snapshots add vertical speed after the legacy altitude fields" {
    var s: Snapshot = .{ .count = 3 };
    s.ents[0] = .{ .slot = 0, .flags = EntFlag.alive | EntFlag.jetpack, .pos = .{ .y = 550 }, .vel = .{ .y = 19.5 } };
    s.ents[1] = .{ .slot = 1, .flags = EntFlag.alive | EntFlag.grounded, .pos = .{ .y = 20 } };
    s.ents[2] = .{ .slot = 2, .flags = EntFlag.alive | EntFlag.jetpack, .pos = .{ .y = 31 }, .vel = .{ .y = -12 } };

    var writer: Writer = .{};
    s.write(&writer);
    var modern: Reader = .{ .data = writer.bytes() };
    const full = Snapshot.read(&modern);
    try std.testing.expect(modern.ok and full.flight_velocity);
    try std.testing.expectEqual(@as(f32, 550), full.ents[0].pos.y);
    try std.testing.expectEqual(@as(f32, 19.5), full.ents[0].vel.y);
    try std.testing.expectEqual(@as(f32, -12), full.ents[2].vel.y);

    var legacy: Reader = .{ .data = writer.bytes()[0 .. writer.len - 2] };
    const old = Snapshot.read(&legacy);
    try std.testing.expect(legacy.ok and !old.flight_velocity);
    try std.testing.expectEqual(@as(f32, 550), old.ents[0].pos.y);
}

test "jetpack height stays within the measured segment" {
    try std.testing.expectApproxEqAbs(@as(f32, 10.5), flightHeight(10, 11, 20, 20, 0.05, 0.5), 0.001);
    for (0..101) |frame| {
        const k = @as(f32, @floatFromInt(frame)) / 100;
        const y = flightHeight(9, 8.7, -20, 20, 0.05, k);
        try std.testing.expect(y >= 8.7 - 0.001 and y <= 9.001);
    }
}

test "Battle axle positions round trip through the existing ground ride byte" {
    for (0..256) |pair| {
        const front = @as(f32, @floatFromInt(pair & 15)) / 15;
        const rear = @as(f32, @floatFromInt(pair >> 4)) / 15;
        var d: Ride = .{ .kind = RideKind.ground };
        d.setFolds(front, rear);
        var w: Writer = .{};
        d.write(&w);
        var r: Reader = .{ .data = w.bytes() };
        const out = Ride.read(&r);
        try std.testing.expect(r.ok);
        try std.testing.expectEqual([2]f32{ front, rear }, out.folds());
    }
}

test "passenger seats" {
    var d: Ride = .{ .kind = RideKind.ground, .index = 3, .flags = RideFlag.occupied | RideFlag.horn };

    try std.testing.expect(d.drives());
    try std.testing.expect(d.carriesCar());
    try std.testing.expectEqual(@as(u8, 0), d.seat());

    d.sitIn(3);

    try std.testing.expect(!d.drives());
    try std.testing.expect(!d.carriesCar());
    try std.testing.expectEqual(@as(u8, 3), d.seat());

    d.flags &= ~RideFlag.occupied;

    try std.testing.expect(d.carriesCar());

    var w: Writer = .{};

    w.start(.{ .kind = .input, .code = 0, .token = 1 });
    d.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Ride.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(@as(u8, 3), out.seat());
    try std.testing.expect(out.flags & RideFlag.horn != 0);

    d.sitIn(1);

    try std.testing.expectEqual(@as(u8, 1), d.seat());

    d.sitIn(0);

    try std.testing.expectEqual(@as(u8, 0), d.seat());
}

test "match length clamps and clock round trips" {
    try std.testing.expectEqual(@as(u8, 10), matchMinutes(0));
    try std.testing.expectEqual(@as(u8, 10), matchMinutes(12));
    try std.testing.expectEqual(@as(u8, 15), matchMinutes(15));
    try std.testing.expectEqual(@as(u8, 20), matchMinutes(18));
    try std.testing.expectEqual(@as(u8, 20), matchMinutes(255));

    var s: Snapshot = .{ .time = 3, .clock = .{ .phase = .results, .minutes = 15, .round = 11, .left_ds = 12000 } };
    var w: Writer = .{};

    w.start(.{ .kind = .snapshot, .code = 1, .token = 1 });
    s.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Snapshot.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(Phase.results, out.clock.phase);
    try std.testing.expectEqual(@as(u8, 15), out.clock.minutes);
    try std.testing.expectEqual(@as(u4, 11), out.clock.round);
    try std.testing.expectEqual(@as(u16, 12000), out.clock.left_ds);
}

test "snapshots carry the team mode and score" {
    var s: Snapshot = .{ .time = 3, .mode = .tdm5, .score = .{ 12, 30 }, .count = 1 };

    s.ents[0] = .{ .slot = 7, .kills = 4 };

    var w: Writer = .{};

    w.start(.{ .kind = .snapshot, .code = 1, .token = 1 });
    s.write(&w);

    var r: Reader = .{ .data = w.bytes() };

    _ = r.header().?;

    const out = Snapshot.read(&r);

    try std.testing.expect(r.ok);
    try std.testing.expectEqual(team.Mode.tdm5, out.mode);
    try std.testing.expectEqual(@as(u8, 12), out.score[0]);
    try std.testing.expectEqual(@as(u8, 30), out.score[1]);
    try std.testing.expectEqual(@as(u8, 7), out.ents[0].slot);
}

test "snapshots carry the points of both modes" {
    for ([_]points.Mode{ .hill, .push }) |mode| {
        var p = points.State.init(mode, 1);

        p.phase = .live;
        p.prepare = 0;
        p.clock = 91.4;
        p.overtime = true;
        p.on = .{ 2, 5 };
        p.wave = .{ 3.5, 9.8 };

        if (mode == .hill) {
            p.hold = .{ 119.9, 12.5 };
            p.points[0] = .{ .owner = 0, .taker = 1, .progress = 0.6, .contested = true };
        } else {
            p.points[0].owner = 1;
            p.active = 1;
            p.regroup = 7.25;
            p.points[1] = .{ .owner = 0, .taker = 1, .progress = 0.6, .contested = true };
        }

        var s: Snapshot = .{ .time = 3, .mode = .tdm5, .points = p, .count = 1 };

        s.ents[0] = .{ .slot = 7, .kills = 4 };

        var w: Writer = .{};
        var plain: Writer = .{};

        w.start(.{ .kind = .snapshot });
        s.write(&w);
        s.points = null;
        plain.start(.{ .kind = .snapshot });
        s.write(&plain);

        try std.testing.expectEqual(points.wire_len, w.len - plain.len);

        var r: Reader = .{ .data = w.bytes() };

        _ = r.header().?;

        const out = Snapshot.read(&r);
        const q = out.points.?;

        try std.testing.expect(r.ok);
        try std.testing.expectEqual(@as(u8, 7), out.ents[0].slot);
        try std.testing.expectEqual(mode, q.mode);
        try std.testing.expectEqual(points.Phase.live, q.phase);
        try std.testing.expectEqual(p.attackers, q.attackers);
        try std.testing.expectEqual(p.active, q.active);
        try std.testing.expectEqual(p.on, q.on);
        try std.testing.expect(q.overtime and q.point().contested);
        try std.testing.expectEqual(@as(?u8, null), q.winner);
        try std.testing.expectEqual(p.score(), q.score());
        try std.testing.expectApproxEqAbs(p.clock, q.clock, 0.11);
        try std.testing.expectApproxEqAbs(p.regroup, q.regroup, 0.11);
        try std.testing.expectApproxEqAbs(p.wave[1], q.wave[1], 0.11);
        try std.testing.expectApproxEqAbs(p.point().progress, q.point().progress, 0.003);

        for (p.points, q.points) |a, b| try std.testing.expectEqual(a.owner, b.owner);

        var full: Snapshot = .{ .mode = .tdm5, .points = p, .count = team.Mode.capacity(.tdm5), .event_count = max_events };
        var big: Writer = .{};

        for (&full.ents, 0..) |*e, i| e.* = .{ .slot = @intCast(i), .flags = EntFlag.alive | EntFlag.jetpack, .pos = .{ .y = 900 } };
        for (&full.events, 0..) |*e, i| e.* = .{ .seq = @intCast(i), .kind = .back, .what = Shot.rocket };

        big.start(.{ .kind = .snapshot });
        full.write(&big);

        try std.testing.expect(big.len < max_packet);

        try std.testing.expectEqual(p.point().taker, q.point().taker);
    }

    p_over: {
        var p = points.State.init(.push, 0);

        p.phase = .over;
        p.active = points.push.points;
        p.winner = 0;

        for (&p.points) |*k| k.owner = 0;

        var w: Writer = .{};

        points.write(&p, &w);

        var r: Reader = .{ .data = w.bytes() };
        const q = points.read(&r);

        try std.testing.expectEqual(@as(?u8, 0), q.winner);
        try std.testing.expectEqual(p.score(), q.score());

        break :p_over;
    }
}

test "the play byte round trips and unknown bytes mean a normal match" {
    for ([_]?points.Mode{ null, .hill, .push }) |play| try std.testing.expectEqual(play, playOf(playByte(play)));

    try std.testing.expectEqual(@as(?points.Mode, null), playOf(9));
}

test "room flags keep the bot count apart from the mode" {
    const raw = 5 | sniper_only_bit | team.bits(.tdm3);

    try std.testing.expectEqual(@as(u8, 5), roomBots(raw));
    try std.testing.expect(roomSniperOnly(raw));
    try std.testing.expectEqual(team.Mode.tdm3, roomMode(raw));
    try std.testing.expectEqual(team.Mode.ffa, roomMode(5));
}

test "crouch and slide survive the trip both ways" {
    var w: Writer = .{};
    const e: Ent = .{ .slot = 3, .weapon = 29, .flags = EntFlag.alive | EntFlag.low | EntFlag.slide };

    e.write(&w);

    var r: Reader = .{ .data = w.buf[0..w.len] };

    const back = Ent.read(&r);

    try std.testing.expectEqual(e.flags, back.flags);
    try std.testing.expectEqual(e.weapon, back.weapon);

    var sent: Writer = .{};
    const in: Input = .{ .flags = InFlag.alive | InFlag.low | InFlag.slide };

    in.write(&sent);
    r = .{ .data = sent.buf[0..sent.len] };
    try std.testing.expectEqual(in.flags, Input.read(&r).flags);
}

test "a packet from an older protocol reads as a version reject" {
    var w: Writer = .{};

    w.start(.{ .kind = .hello, .code = 5 });
    w.buf[2] = version - 1;

    var r: Reader = .{ .data = w.bytes() };
    const h = r.header().?;

    try std.testing.expectEqual(Kind.reject, h.kind);
    try std.testing.expectEqual(@as(u32, 0xFFFF_FFFF), h.token);
}

pub const Interp = struct {
    pub const interval: f64 = tick_ms * snapshot_every;
    pub const fixed_ms: f64 = 110;
    pub const start_ms: f64 = 90;
    pub const floor_ms: f64 = 50;
    pub const ceil_ms: f64 = 130;
    pub const margin_ms: f64 = interval * 2;
    pub const late_k: f64 = 0.75;
    pub const grow_per_s: f64 = 120;
    pub const shrink_per_s: f64 = 20;
    pub const warm_samples: u32 = 60;
    pub const loss_high: f64 = 0.05;
    pub const loss_low: f64 = 0.03;
    pub const window_s: f64 = 1.5;
    pub const starve_bump_ms: f64 = 6;
    pub const starve_cap_ms: f64 = 30;
    pub const starve_decay_per_s: f64 = 1;

    ms: f64 = start_ms,
    jitter: f64 = 0,
    prev_transit: f64 = 0,
    prev_time: f64 = 0,
    have_prev: bool = false,
    samples: u32 = 0,
    age_now: f64 = 0,
    age_old: f64 = 0,
    window_t: f64 = 0,
    heard: f64 = 0,
    lost: f64 = 0,
    degraded: bool = false,
    bonus: f64 = 0,
    starved: u32 = 0,
    starving: bool = false,
    rate: f64 = 0,
    rate_count: u32 = 0,
    rate_at: f64 = 0,
    playback: ?f64 = null,

    pub fn reset(i: *Interp) void {
        i.* = .{};
    }

    pub fn snapshot(i: *Interp, arrival_ms: f64, time_ms: f64) void {
        const transit = arrival_ms - time_ms;

        if (!i.have_prev) {
            i.have_prev = true;
            i.prev_transit = transit;
            i.prev_time = time_ms;
            i.rate_at = arrival_ms;
            i.samples = 1;

            return;
        }

        const slots = @max(1, @round((time_ms - i.prev_time) / interval));
        const keep = std.math.pow(f64, 0.99, slots);

        i.heard = i.heard * keep + 1;
        i.lost = i.lost * keep + (slots - 1);

        const loss = i.lossRate();

        if (loss > loss_high) i.degraded = true else if (loss < loss_low) i.degraded = false;

        i.jitter += (@abs(transit - i.prev_transit) - i.jitter) / 16;
        i.prev_transit = transit;
        i.prev_time = time_ms;
        i.samples +|= 1;
        i.rate_count += 1;

        if (arrival_ms - i.rate_at >= 1000) {
            i.rate = @as(f64, @floatFromInt(i.rate_count)) * 1000 / (arrival_ms - i.rate_at);
            i.rate_count = 0;
            i.rate_at = arrival_ms;
        }
    }

    pub fn lossRate(i: Interp) f64 {
        return if (i.heard + i.lost > 0) i.lost / (i.heard + i.lost) else 0;
    }

    pub fn worstAge(i: Interp) f64 {
        return @max(i.age_now, i.age_old);
    }

    pub fn target(i: Interp) f64 {
        if (i.samples < warm_samples) return start_ms;

        if (i.degraded) return fixed_ms;

        const late = @max(0, i.worstAge() - interval);

        return std.math.clamp(margin_ms + late_k * late + i.bonus, floor_ms, ceil_ms);
    }

    pub fn step(i: *Interp, dt: f64, age_ms: f64) void {
        const span = std.math.clamp(dt, 0, 0.1);
        const starved = age_ms > i.ms;

        i.window_t += span;

        if (i.window_t >= window_s) {
            i.age_old = i.age_now;
            i.age_now = 0;
            i.window_t = 0;
        }

        i.age_now = @max(i.age_now, age_ms);

        if (starved and !i.starving) {
            i.starved +|= 1;
            i.bonus = @min(starve_cap_ms, i.bonus + starve_bump_ms);
        }

        i.starving = starved;
        i.bonus = @max(0, i.bonus - starve_decay_per_s * span);

        const goal = i.target();

        if (goal > i.ms) i.ms = @min(goal, i.ms + grow_per_s * span) else i.ms = @max(goal, i.ms - shrink_per_s * span);
    }

    pub fn advanceView(i: *Interp, dt: f64, target_ms: f64) void {
        const last = i.playback orelse target_ms;
        const frame_ms = std.math.clamp(dt, 0, 0.1) * 1000;
        const next = last + frame_ms;
        const error_ms = target_ms - next;
        if (i.playback == null or @abs(error_ms) > 400) {
            i.playback = target_ms;
        } else {
            // Clock-offset and buffer updates change the playback rate
            // gradually, so an airborne player never briefly moves backward.
            i.playback = next + std.math.clamp(error_ms, -frame_ms * 0.15, frame_ms * 0.15);
        }
    }
};

pub fn flightHeight(a: f32, b: f32, va: f32, vb: f32, seconds: f32, k: f32) f32 {
    const lo = @min(a, b);
    const hi = @max(a, b);
    const c0 = std.math.clamp(a + va * seconds / 3, lo, hi);
    const c1 = std.math.clamp(b - vb * seconds / 3, lo, hi);
    const u = 1 - k;
    return u * u * (u * a + 3 * k * c0) + k * k * (3 * u * c1 + k * b);
}

test "snapshot playback slews when the estimated server clock moves backward" {
    var interp: Interp = .{};
    const frame_seconds: f64 = 1.0 / 60.0;
    interp.advanceView(frame_seconds, 1000);
    interp.advanceView(frame_seconds, 948);
    const slowed = interp.playback.?;
    try std.testing.expect(slowed > 1000 and slowed < 1016.667);
    interp.advanceView(frame_seconds, 1080);
    try std.testing.expect(interp.playback.? > slowed + 16.666 and interp.playback.? < 1080);
    interp.reset();
    interp.advanceView(frame_seconds, 250);
    try std.testing.expectEqual(@as(f64, 250), interp.playback.?);
}

const InterpSim = struct {
    interp: Interp = .{},
    clock: f64 = 0,
    prng: std.Random.DefaultPrng,
    queue: [64]struct { at: f64, time: f64 } = undefined,
    queued: usize = 0,
    newest: f64 = 0,
    sent: f64 = 0,

    fn run(s: *InterpSim, seconds: f64, jitter: f64, loss: f64) void {
        const rng = s.prng.random();
        const frame = 1.0 / 60.0;
        const end = s.clock + seconds;

        while (s.clock < end) : (s.clock += frame) {
            const now_ms = s.clock * 1000;

            while (s.sent + Interp.interval <= now_ms) {
                s.sent += Interp.interval;

                if (rng.float(f64) < loss or s.queued == s.queue.len) continue;

                s.queue[s.queued] = .{ .at = s.sent + 60 + (rng.float(f64) * 2 - 1) * jitter, .time = s.sent };
                s.queued += 1;
            }

            var keep: usize = 0;

            for (s.queue[0..s.queued]) |q| {
                if (q.at <= now_ms) {
                    s.interp.snapshot(q.at, q.time);
                    s.newest = @max(s.newest, q.time);
                } else {
                    s.queue[keep] = q;
                    keep += 1;
                }
            }

            s.queued = keep;
            s.interp.step(frame, now_ms - 60 - s.newest);
        }
    }
};

test "interp starts at 90 and settles near two snapshots on a clean link" {
    var s: InterpSim = .{ .prng = std.Random.DefaultPrng.init(1) };

    try std.testing.expectEqual(Interp.start_ms, s.interp.ms);

    s.run(20, 2, 0);

    try std.testing.expect(s.interp.ms >= 66 and s.interp.ms < 80);
}

test "interp grows with jitter and stays inside the clamp" {
    var s: InterpSim = .{ .prng = std.Random.DefaultPrng.init(2) };

    s.run(20, 2, 0);

    const clean = s.interp.ms;

    s.run(30, 12, 0.01);

    const wifi = s.interp.ms;

    try std.testing.expect(wifi > clean and wifi <= Interp.ceil_ms);

    s.run(30, 80, 0.01);

    try std.testing.expect(s.interp.ms <= Interp.ceil_ms);
    try std.testing.expect(s.interp.ms >= wifi);
}

test "interp falls back to 110 under heavy loss and recovers" {
    var s: InterpSim = .{ .prng = std.Random.DefaultPrng.init(3) };

    s.run(30, 3, 0.15);

    try std.testing.expect(s.interp.degraded);
    try std.testing.expectApproxEqAbs(Interp.fixed_ms, s.interp.ms, 0.5);

    s.run(40, 3, 0);

    try std.testing.expect(!s.interp.degraded);
    try std.testing.expect(s.interp.ms < 90);
}

test "interp shrinks no faster than the slew rate" {
    var i: Interp = .{ .samples = 1000, .ms = 120 };
    var prev = i.ms;

    for (0..600) |_| {
        i.step(1.0 / 60.0, 10);

        try std.testing.expect(prev - i.ms <= Interp.shrink_per_s / 60.0 + 1e-9);
        prev = i.ms;
    }

    try std.testing.expect(i.ms < 120);
}

test "interp counts a starvation once and resets on reconnect" {
    var i: Interp = .{ .samples = 1000 };

    i.step(0.016, 200);
    i.step(0.016, 200);
    i.step(0.016, 10);
    i.step(0.016, 200);

    try std.testing.expectEqual(@as(u32, 2), i.starved);

    i.reset();

    try std.testing.expectEqual(Interp.start_ms, i.ms);
    try std.testing.expectEqual(@as(u32, 0), i.starved);
}

test "battle room keeps wide coordinates, fighter models and hull claims on the wire" {
    var w: Writer = .{};
    const e: Ent = .{ .slot = 2, .flags = EntFlag.wide | EntFlag.riding, .pos = .{ .x = 2180.25, .y = 763, .z = -1912.5 }, .ride = .{ .kind = RideKind.fighter, .index = 9, .model = 7, .flags = RideFlag.occupied } };
    e.write(&w);
    const h: Hit = .{ .id = 1, .target = 2, .amount = 520, .at = e.pos, .head = false, .splash = false, .hull = true, .view = 0 };
    h.write(&w);
    var rd: Reader = .{ .data = w.bytes() };
    const got = Ent.read(&rd);
    try std.testing.expectEqual(e.pos, got.pos);
    try std.testing.expectEqual(e.ride.model, got.ride.model);
    try std.testing.expect(got.ride.valid());
    try std.testing.expectEqual(h, Hit.read(&rd));
    try std.testing.expect(rd.ok and rd.at == w.len);
}

test "badminton racket offers leave input size, strokes and all three outfit dyes unchanged" {
    const old: Input = .{ .weapon = 16, .colors = 0x0abc, .badminton = .{ .seq = 9, .serial = 12, .button = .smash } };
    var baseline: Writer = .{};
    old.write(&baseline);
    try std.testing.expect(Racket.requested(old.weapon) == null);
    for (0..Racket.count) |i| {
        const style: u8 = @intCast(i);
        var in = old;
        in.weapon = Racket.offer(style);
        var w: Writer = .{};
        in.write(&w);
        try std.testing.expectEqual(baseline.len, w.len);
        var reader: Reader = .{ .data = w.bytes() };
        const back = Input.read(&reader);
        try std.testing.expect(reader.ok and reader.at == w.len);
        try std.testing.expectEqual(style, Racket.requested(back.weapon).?);
        try std.testing.expectEqual(old.colors, back.colors);
        try std.testing.expectEqual(old.badminton.?, back.badminton.?);
        for (0..max_slots) |slot| {
            const raw = Racket.pack(@intCast(slot), style);
            try std.testing.expectEqual(slot, Racket.slotOf(raw));
            try std.testing.expectEqual(style, Racket.styleOf(raw));
        }
    }
    for (0..256) |n| {
        const raw: u8 = @intCast(n);
        try std.testing.expectEqual(raw >= 0xd0 and raw <= 0xd5, Racket.requested(raw) != null);
        if (n >= 0x60 or n < max_slots) try std.testing.expectEqual(0, Racket.styleOf(raw));
    }
}

test "badminton online input and full 3v3 snapshot are self-contained" {
    var w: Writer = .{};
    const in: Input = .{ .badminton = .{ .seq = 65535, .serial = 7, .button = .smash, .x = -100, .z = 80, .sight = true } };
    in.write(&w);
    var r: Reader = .{ .data = w.bytes() };
    const received = Input.read(&r);
    try std.testing.expect(r.ok and r.at == w.len);
    try std.testing.expectEqual(in.badminton.?, received.badminton.?);
    w.buf[w.len - 3] = 9;
    r = .{ .data = w.bytes() };
    _ = Input.read(&r);
    try std.testing.expect(!r.ok);

    var s: Snapshot = .{ .count = 6, .badminton = .{ .phase = .rally, .by = 5, .server = 3, .serial = 7, .hits = 4, .from = .{ .y = 2, .z = 4 }, .to = .{ .z = -5 } } };
    for (s.ents[0..6], 0..) |*e, i| e.* = .{ .slot = @intCast(i) };
    w = .{};
    s.write(&w);
    r = .{ .data = w.bytes() };
    const out = Snapshot.read(&r);
    try std.testing.expect(r.ok and r.at == w.len and w.len < max_packet);
    try std.testing.expectEqual(s.badminton.?, out.badminton.?);
    const a = s.badminton.?.flight();
    const b = out.badminton.?.flight();
    try std.testing.expectEqual(a.landing(), b.landing());
    r = .{ .data = w.bytes()[0 .. w.len - 1] };
    _ = Snapshot.read(&r);
    try std.testing.expect(!r.ok);
}
