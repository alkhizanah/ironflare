const std = @import("std");
const shared = @import("shared");
const server = @import("main.zig");

const c = std.c;
const net = shared.net;
const dr = shared.droneroom;
const Addr = server.Addr;

extern "c" fn send(fd: c_int, buf: [*]const u8, len: usize, flags: c_int) isize;

const room_idle: f64 = 300;
const send_every: u32 = 3;
const names_every: u32 = 30;

const Human = struct {
    addr: Addr,
    token: u32,
    nonce: u32,
    acct: u32,
    seen: f64,
};

const Room = struct {
    environment: shared.environment.Id = .midday,
    code: u16,
    match: dr.Match,
    humans: [dr.slots]?Human = @splat(null),
    empty_since: f64,
    start: f64,

    fn humanCount(r: *const Room) usize {
        var n: usize = 0;

        for (r.humans) |h| {
            if (h != null) n += 1;
        }

        return n;
    }

    fn find(r: *const Room, token: u32) ?usize {
        for (r.humans, 0..) |h, i| {
            if (h) |x| {
                if (x.token == token) return i;
            }
        }

        return null;
    }
};

var rooms: [1000]?*Room = @splat(null);
var prng = std.Random.DefaultPrng.init(0xD20E);

pub fn has(code: u16) bool {
    return code < rooms.len and rooms[code] != null;
}

fn joined(udp: c_int, addr: Addr, r: *Room, slot: usize, nonce: u32) void {
    var w: net.Writer = .{};
    const left: f32 = if (r.match.mode == .free) 6553.5 else r.match.left;
    const clock: net.Clock = .{ .phase = .live, .minutes = net.default_minutes, .left_ds = @intFromFloat(@min(65535, left * 10)) };

    w.start(.{ .kind = .joined, .code = r.code, .token = r.humans[slot].?.token });
    w.u8v(@intCast(slot));
    w.u8v(@backingInt(shared.terrain.current));
    w.u8v(@backingInt(r.environment));
    w.u32v(nonce);
    clock.write(&w);
    w.u8v(dr.rules_drone | (if (r.match.tdm()) dr.rules_tdm else 0));
    w.u8v(dr.joinByte(r.match.mode, r.match.pick));
    server.sendTo(udp, addr, w.bytes());
}

fn seat(udp: c_int, r: *Room, addr: Addr, name: [net.name_len]u8, acct: u32, nonce: u32, now: f64) bool {
    for (r.humans, 0..) |h, i| {
        if (h) |x| {
            if (x.nonce == nonce and x.addr.addr == addr.addr and x.addr.port == addr.port) {
                joined(udp, addr, r, i, nonce);

                return true;
            }
        }
    }

    const slot = r.match.addHuman(name) orelse return false;

    r.humans[slot] = .{ .addr = addr, .token = shared.login.seatToken(), .nonce = nonce, .acct = acct, .seen = now };
    joined(udp, addr, r, slot, nonce);
    server.log("drone room {d}: {s} joined slot {d}", .{ r.code, net.nameSlice(&name), slot });

    return true;
}

pub fn create(udp: c_int, code: u16, addr: Addr, name: [net.name_len]u8, acct: u32, nonce: u32, minutes: u8, raw: u8, environment: shared.environment.Id, now: f64) bool {
    if (code >= rooms.len) return false;

    if (rooms[code] == null) {
        const r = std.heap.page_allocator.create(Room) catch return false;
        const mode = dr.modeOf(raw);
        const pick = dr.pickOf(raw);
        const combat = mode == .ffa or mode == .deathmatch;

        r.* = .{ .code = code, .environment = environment, .match = dr.Match.init(mode, pick, if (combat and net.roomBots(raw) > 0) net.roomBots(raw) else if (combat) dr.slots else 0, minutes, prng.random().int(u64)), .empty_since = now, .start = now };
        rooms[code] = r;
        server.log("drone room {d} created ({s}, mission {d})", .{ code, @tagName(mode), pick });
    }

    return seat(udp, rooms[code].?, addr, name, acct, nonce, now);
}

pub fn join(udp: c_int, code: u16, addr: Addr, name: [net.name_len]u8, acct: u32, nonce: u32, now: f64) bool {
    const r = rooms[code] orelse return false;

    return seat(udp, r, addr, name, acct, nonce, now);
}

pub fn keep(code: u16, token: u32, addr: Addr, now: f64) bool {
    const r = rooms[code] orelse return false;
    const slot = r.find(token) orelse return false;

    r.humans[slot].?.addr = addr;
    r.humans[slot].?.seen = now;

    return true;
}

pub fn input(code: u16, token: u32, addr: Addr, rd: *net.Reader, now: f64) bool {
    const r = rooms[code] orelse return false;
    const slot = r.find(token) orelse return false;
    const in = dr.Input.read(rd);

    if (!rd.ok) return true;

    r.humans[slot].?.addr = addr;
    r.humans[slot].?.seen = now;
    r.match.input(slot, in);

    return true;
}

pub fn leave(code: u16, token: u32) void {
    const r = rooms[code] orelse return;
    const slot = r.find(token) orelse return;

    r.humans[slot] = null;
    r.match.remove(slot);
    server.log("drone room {d}: slot {d} left", .{ code, slot });
}

fn broadcast(udp: c_int, r: *Room, now: f64) void {
    const time: u32 = @intFromFloat(@max(0, (now - r.start) * 1000));
    const named = r.match.tick % names_every == 0;

    for (r.humans, 0..) |h, i| {
        const x = h orelse continue;
        const s = r.match.state(i, time, named);
        var w: net.Writer = .{};

        w.start(.{ .kind = .drone_state, .code = r.code, .token = x.token });
        s.write(&w);
        server.sendTo(udp, x.addr, w.bytes());
    }
}

pub fn step(udp: c_int, master: c_int, dt: f32, now: f64) void {
    for (&rooms, 0..) |*slot, code| {
        const r = slot.* orelse continue;

        for (&r.humans, 0..) |*h, i| {
            const x = h.* orelse continue;

            if (now - x.seen > dr.human_timeout) {
                h.* = null;
                r.match.remove(i);
            }
        }

        r.match.step(dt);

        if (r.match.tick % send_every == 0) broadcast(udp, r, now);

        if (r.humanCount() > 0) {
            r.empty_since = now;
        } else if (now - r.empty_since > room_idle) {
            std.heap.page_allocator.destroy(r);
            slot.* = null;

            const msg = [3]u8{ 'x', @truncate(code), @truncate(code >> 8) };

            _ = send(master, &msg, msg.len, c.MSG.DONTWAIT);
            server.log("drone room {d} expired", .{code});
        }
    }
}
