const std = @import("std");
const shared = @import("shared");
const server = @import("main.zig");
const net = shared.net;
const jr = shared.jetroom;
const jf = shared.jetfight;
const clouds = shared.maps.airspace_clouds;
const Addr = server.Addr;
const c = std.c;

extern "c" fn recv(fd: c_int, buf: [*]u8, len: usize, flags: c_int) isize;
extern "c" fn send(fd: c_int, buf: [*]const u8, len: usize, flags: c_int) isize;

const Human = struct {
    addr: Addr,
    token: u32,
    nonce: u32,
    account: u32,
    seen: f64,
    flying: f64 = 0,
};

const Room = struct {
    code: u16,
    environment: shared.environment.Id,
    empty_since: f64,
    match: jr.Match = .{},
    names: jr.Names = @splat(@splat(0)),
    seats: [jf.seats]?Human = @splat(null),

    fn join(r: *Room, addr: Addr, nonce: u32, account: u32, name: [net.name_len]u8, now: f64) ?usize {
        var vacant: ?usize = null;
        const n = r.match.fight.setup.per_side * 2;
        for (r.seats[0..n], 0..) |seat, i| {
            const h = seat orelse {
                if (vacant == null) vacant = i;
                continue;
            };
            if (h.nonce == nonce and h.addr.addr == addr.addr and h.addr.port == addr.port) return i;
            if (account != 0 and h.account == account) {
                r.drop(i);
                vacant = i;
                break;
            }
        }
        const i = vacant orelse return null;
        r.seats[i] = .{ .addr = addr, .nonce = nonce, .token = shared.login.seatToken(), .seen = now, .account = account };
        r.names[i] = name;
        return i;
    }

    fn drop(r: *Room, i: usize) void {
        r.seats[i] = null;
        r.names[i] = @splat(0);
        r.match.drop(i);
    }

    fn find(r: *Room, token: u32) ?usize {
        for (r.seats, 0..) |seat, i| {
            if (seat) |h| if (h.token == token) return i;
        }
        return null;
    }

    fn step(r: *Room, now: f64) void {
        var live = false;
        for (&r.seats, 0..) |*seat, i| {
            const h = seat.* orelse continue;
            if (now - h.seen > 60) {
                r.drop(i);
                continue;
            }
            r.empty_since = now;
            if (r.match.inputs[i] == null) continue;
            live = true;
            if (now - h.flying > 0.4) r.match.fight.fighters[i].order = .{};
        }
        if (!live) return;
        clouds.field = switch (r.environment) {
            .rainy, .overcast => closed,
            else => broken,
        };
        r.match.step();
        if (r.match.tick % jr.send_every != 0) return;

        for (r.seats, 0..) |seat, i| {
            const h = seat orelse continue;
            if (r.match.inputs[i] == null) continue;
            const named = r.match.tick % 30 == 0 or r.match.tick == jr.send_every;
            var w: net.Writer = .{};
            w.start(.{ .kind = .jet_state, .code = r.code, .token = h.token });
            r.match.write(&w, i, if (named) &r.names else null);
            server.sendTo(udp_fd, h.addr, w.bytes());
        }
    }
};

var rooms: [1000]?*Room = @splat(null);
var udp_fd: c_int = -1;
var broken: []u8 = &.{};
var closed: []u8 = &.{};

fn refuse(addr: Addr, code: u16, reason: net.Reason, nonce: u32) void {
    var w: net.Writer = .{};
    w.start(.{ .kind = .reject, .code = code });
    w.u8v(@backingInt(reason));
    w.u32v(nonce);
    server.sendTo(udp_fd, addr, w.bytes());
}

fn onPacket(addr: Addr, data: []const u8, now: f64) void {
    var rd: net.Reader = .{ .data = data };
    const h = rd.header() orelse return;
    if (h.code >= rooms.len) return;

    switch (h.kind) {
        .create, .join => {
            var nonce: u32 = undefined;
            var name: [net.name_len]u8 = undefined;
            if (h.kind == .create) {
                if (rd.u8v() != @backingInt(shared.terrain.Map.airspace)) return;
                nonce = rd.u32v();
                name = rd.name();
            } else {
                name = rd.name();
                nonce = rd.u32v();
            }
            const account = rd.u32v();
            if (!rd.ok) return;
            if (h.kind == .create and rooms[h.code] == null) {
                var config = jr.setup(rd.u8v());
                _ = rd.u8v();
                const env = shared.environment.Id.fromByte(rd.u8v());
                if (!rd.ok) return;
                const r = std.heap.page_allocator.create(Room) catch return refuse(addr, 0, .busy, nonce);
                r.* = .{ .code = h.code, .environment = env, .empty_since = now };
                config.seed = nonce;
                r.match.fight.ground = shared.maps.airspace.surface;
                r.match.fight.cloud = clouds.density;
                r.match.begin(config);
                rooms[h.code] = r;
                server.log("jet room {d} created, {d}v{d} to {d}", .{ h.code, config.per_side, config.per_side, config.goal });
            }
            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, nonce);
            const i = r.join(addr, nonce, account, name, now) orelse return refuse(addr, h.code, .full, nonce);
            if (account != 0) for (rooms) |maybe| {
                const other = maybe orelse continue;
                if (other == r) continue;
                for (other.seats, 0..) |seat, k| {
                    if (seat) |pilot| if (pilot.account == account) other.drop(k);
                }
            };
            var w: net.Writer = .{};
            w.start(.{ .kind = .joined, .code = h.code, .token = r.seats[i].?.token });
            w.u8v(@intCast(i));
            w.u8v(@backingInt(shared.terrain.Map.airspace));
            w.u8v(@backingInt(r.environment));
            w.u32v(nonce);
            (net.Clock{}).write(&w);
            w.u8v(0);
            w.u8v(jr.rules(r.match.fight.setup));
            server.sendTo(udp_fd, addr, w.bytes());
        },
        .jet_input, .input, .leave => {
            const r = rooms[h.code] orelse return refuse(addr, h.code, .no_room, 0);
            const i = r.find(h.token) orelse return refuse(addr, h.code, .no_room, 0);
            if (h.kind == .leave) return r.drop(i);
            const pilot = &r.seats[i].?;
            if (h.kind == .jet_input) {
                const in = jr.Input.read(&rd);
                if (!rd.ok) return;
                r.match.input(i, in);
                pilot.flying = now;
            }
            pilot.seen = now;
            pilot.addr = addr;
        },
        else => {},
    }
}

// Match the two client cloud fields for missile locks. The worker is single
// threaded, so every room can reuse the same two read-only density volumes.
fn weather() void {
    const alloc = std.heap.page_allocator;
    if (!clouds.prepare(alloc, .broken)) return;
    for (0..clouds.slices) |z| clouds.fillSlice(z);
    broken = clouds.field;
    if (alloc.dupe(u8, broken)) |copy| {
        broken = copy;
        if (!clouds.prepare(alloc, .closed)) return;
        for (0..clouds.slices) |z| clouds.fillSlice(z);
    } else |_| {}
    closed = clouds.field;
}

pub fn worker(map: shared.terrain.Map, udp: c_int, fd: c_int) void {
    udp_fd = udp;
    shared.terrain.current = map;
    shared.terrain.configure();
    weather();
    server.log("jet world ready", .{});

    const tick: f64 = 1.0 / @as(f64, net.tick_hz);
    var next = server.now();
    while (true) {
        const wait: c_int = @intFromFloat(@max(0, (next - server.now()) * 1000));
        var fds = [_]c.pollfd{.{ .fd = fd, .events = c.POLL.IN, .revents = 0 }};
        if (c.poll(&fds, 1, wait) > 0) {
            if (fds[0].revents & (c.POLL.HUP | c.POLL.ERR) != 0) c._exit(0);
            for (0..512) |_| {
                var buf: [net.max_packet + @sizeOf(Addr)]u8 = undefined;
                const n = recv(fd, &buf, buf.len, c.MSG.DONTWAIT);
                if (n == 0) c._exit(0);
                if (n < @as(isize, @sizeOf(Addr))) break;
                var addr: Addr = undefined;
                @memcpy(std.mem.asBytes(&addr), buf[0..@sizeOf(Addr)]);
                onPacket(addr, buf[@sizeOf(Addr)..@intCast(n)], server.now());
            }
        }
        var steps: u32 = 0;
        while (server.now() >= next and steps < 10) : (steps += 1) {
            next += tick;
            const now = server.now();
            for (&rooms, 0..) |*slot, code| {
                const r = slot.* orelse continue;
                r.step(now);
                if (now - r.empty_since <= 300) continue;
                std.heap.page_allocator.destroy(r);
                slot.* = null;
                const msg = [3]u8{ 'x', @truncate(code), @truncate(code >> 8) };
                _ = send(fd, &msg, msg.len, c.MSG.DONTWAIT);
            }
        }
        if (server.now() > next + 1) next = server.now();
    }
}

test "online jets worker routes host, guest, loading keepalive, controls and departure" {
    const old = shared.terrain.current;
    defer {
        shared.terrain.current = old;
        shared.terrain.configure();
    }
    shared.terrain.current = .airspace;
    shared.terrain.configure();
    const host: Addr = .{ .port = 4010, .addr = 0x0100007f };
    const guest: Addr = .{ .port = 4011, .addr = 0x0100007f };
    const code = 841;
    var w: net.Writer = .{};
    w.start(.{ .kind = .create, .code = code });
    w.u8v(@backingInt(shared.terrain.Map.airspace));
    w.u32v(77);
    w.name(net.nameOf("Host"));
    w.u32v(1);
    w.u8v(jr.rules(.{ .per_side = 1, .goal = 15, .level = .hard }));
    w.u8v(0);
    w.u8v(@backingInt(shared.environment.Id.dawn));
    onPacket(host, w.bytes(), 1);
    const r = rooms[code] orelse return error.TestUnexpectedResult;
    defer {
        std.heap.page_allocator.destroy(r);
        rooms[code] = null;
    }
    const a = r.seats[0].?.token;
    onPacket(host, w.bytes(), 1.1);
    try std.testing.expect(r.seats[0].?.token == a and r.seats[1] == null);
    try std.testing.expect(r.match.fight.setup.goal == 15 and r.match.fight.setup.level == .hard and r.environment == .dawn);
    w.start(.{ .kind = .join, .code = code });
    w.name(net.nameOf("Guest"));
    w.u32v(42);
    w.u32v(2);
    onPacket(guest, w.bytes(), 2);
    const b = r.seats[1].?.token;
    try std.testing.expect(r.join(guest, 43, 3, net.nameOf("Late"), 2) == null);

    w.start(.{ .kind = .input, .code = code, .token = b });
    onPacket(guest, w.bytes(), 4);
    r.step(4);
    try std.testing.expect(r.match.tick == 0 and r.seats[1].?.seen == 4);
    for ([_]u32{ a, b }, [_]Addr{ host, guest }, 0..) |token, addr, i| {
        w.start(.{ .kind = .jet_input, .code = code, .token = token });
        (jr.Input{ .seq = 1, .kind = @intCast(i + 1), .order = .{ .gun = true } }).write(&w);
        onPacket(addr, w.bytes(), 5);
    }
    for (0..3) |_| r.step(5.1);
    try std.testing.expect(!r.match.fight.fighters[0].bot and !r.match.fight.fighters[1].bot);
    try std.testing.expect(r.match.fight.fighters[0].kind == 1 and r.match.fight.fighters[1].kind == 2);
    try std.testing.expect(r.match.fight.bullets[0].active and r.match.fight.bullets[1].active);
    w.start(.{ .kind = .leave, .code = code, .token = b });
    onPacket(guest, w.bytes(), 5.2);
    try std.testing.expect(r.seats[1] == null and r.match.fight.fighters[1].bot);
    r.step(70);
    try std.testing.expect(r.seats[0] == null and r.match.fight.fighters[0].bot);
}
