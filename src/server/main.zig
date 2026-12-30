const std = @import("std");
const shared = @import("shared");
const room_mod = @import("room.zig");
const auth_mod = @import("auth.zig");
const gate_mod = @import("gate.zig");

const c = std.c;
const net = shared.net;
const Map = shared.terrain.Map;
const map_count = std.enums.values(Map).len;
const reclaim_s = 60;

extern "c" fn signal(sig: c_int, handler: ?*const anyopaque) ?*const anyopaque;
extern "c" fn recv(fd: c_int, buf: [*]u8, len: usize, flags: c_int) isize;
extern "c" fn send(fd: c_int, buf: [*]const u8, len: usize, flags: c_int) isize;
extern "c" fn inet_addr(cp: [*:0]const u8) u32;

pub const Addr = c.sockaddr.in;

pub fn now() f64 {
    var ts: c.timespec = undefined;

    _ = c.clock_gettime(c.CLOCK.MONOTONIC, &ts);

    return @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) / 1e9;
}

pub fn log(comptime fmt: []const u8, args: anytype) void {
    if (@import("builtin").is_test) return;

    var buf: [512]u8 = undefined;
    const line = std.fmt.bufPrint(&buf, fmt ++ "\n", args) catch return;

    _ = c.write(1, line.ptr, line.len);
}

pub fn sendTo(fd: c_int, addr: Addr, data: []const u8) void {
    _ = c.sendto(fd, data.ptr, data.len, 0, @ptrCast(&addr), @sizeOf(Addr));
}

pub fn addrText(addr: Addr, buf: []u8) []const u8 {
    const ip: [4]u8 = @bitCast(addr.addr);

    return std.fmt.bufPrint(buf, "{d}.{d}.{d}.{d}:{d}", .{ ip[0], ip[1], ip[2], ip[3], std.mem.bigToNative(u16, addr.port) }) catch "?";
}

const Route = struct {
    map: ?u8 = null,
    nonce: u32 = 0,
    addr: u32 = 0,
    port: u16 = 0,
    owner: u32 = 0,
    held_until: f64 = 0,
};

const Worker = struct {
    pid: c.pid_t,
    fd: c_int,
};

var routes: [1000]Route = @splat(.{});
var workers: [map_count]?Worker = @splat(null);
var udp: c_int = -1;
var fill: u8 = 6;
var data_path: [:0]const u8 = "battle.db";
var prng: std.Random.DefaultPrng = undefined;
var gate: gate_mod.Gate = undefined;
var accounts: *auth_mod.Auth = undefined;

fn reject(addr: Addr, code: u16, reason: net.Reason, nonce: u32) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .reject, .code = code });

    w.u8v(@backingInt(reason));
    w.u32v(nonce);
    sendTo(udp, addr, w.bytes());
}

fn spawnWorker(map: u8) ?Worker {
    var pair: [2]c.fd_t = undefined;

    if (c.socketpair(c.AF.UNIX, c.SOCK.SEQPACKET, 0, &pair) != 0) return null;

    const pid = c.fork();

    if (pid < 0) {
        _ = c.close(pair[0]);
        _ = c.close(pair[1]);

        return null;
    }

    if (pid == 0) {
        _ = c.close(pair[0]);
        _ = c.prctl(1, @as(c_ulong, 15));

        for (workers) |maybe| {
            if (maybe) |w| _ = c.close(w.fd);
        }

        room_mod.worker(@fromBackingInt(@intCast(map)), udp, pair[1], fill);
        c._exit(0);
    }

    _ = c.close(pair[1]);
    log("worker {s} pid {d}", .{ @tagName(@as(Map, @fromBackingInt(@intCast(map)))), pid });

    return .{ .pid = pid, .fd = pair[0] };
}

fn forward(map: u8, addr: Addr, data: []const u8) bool {
    if (workers[map] == null) workers[map] = spawnWorker(map);

    const w = workers[map] orelse return false;
    var buf: [net.max_packet + @sizeOf(Addr)]u8 = undefined;

    @memcpy(buf[0..@sizeOf(Addr)], std.mem.asBytes(&addr));
    @memcpy(buf[@sizeOf(Addr)..][0..data.len], data);

    return send(w.fd, &buf, @sizeOf(Addr) + data.len, c.MSG.DONTWAIT) > 0;
}

fn heldCode(code: usize, t: f64) bool {
    return routes[code].map == null and t < routes[code].held_until;
}

fn freeCode(t: f64) ?u16 {
    var tries: u32 = 0;

    while (tries < 400) : (tries += 1) {
        const code = prng.random().intRangeAtMost(u16, 100, 999);

        if (routes[code].map == null and !heldCode(code, t)) return code;
    }

    for (100..1000) |code| {
        if (routes[code].map == null and !heldCode(code, t)) return @intCast(code);
    }

    return null;
}

fn pickCode(wanted: u16, account: u32, t: f64) ?u16 {
    if (account != 0 and wanted < routes.len and heldCode(wanted, t) and routes[wanted].owner == account) return wanted;

    return freeCode(t);
}

fn holdLostRooms() void {
    var lost: [routes.len]auth_mod.LostRoom = undefined;
    const t = now();

    for (accounts.lostRooms(wallTime(), reclaim_s, &lost)) |l| {
        if (l.code < routes.len) routes[l.code] = .{ .owner = l.account, .held_until = t + @as(f64, @floatFromInt(l.left)) };
    }
}

fn wallTime() i64 {
    var ts: c.timespec = undefined;

    _ = c.clock_gettime(c.CLOCK.REALTIME, &ts);

    return @intCast(ts.sec);
}

fn sendProfile(addr: Addr, go: gate_mod.Go) void {
    var card = accounts.card(go.account) orelse return reject(addr, 0, .busy, go.nonce);
    var w: net.Writer = .{};

    card.now = shared.profile.clamp32(wallTime());

    w.start(.{ .kind = .profile });
    card.write(&w, go.nonce);
    sendTo(udp, addr, w.bytes());
}

fn buySkin(addr: Addr, go: gate_mod.Go) void {
    const result = accounts.buySkin(go.account, go.code);
    var card = accounts.card(go.account) orelse return reject(addr, 0, .busy, go.nonce);
    card.now = shared.profile.clamp32(wallTime());
    card.purchase = result;

    var w: net.Writer = .{};
    w.start(.{ .kind = .profile });
    card.write(&w, go.nonce);
    sendTo(udp, addr, w.bytes());
}

fn sendBoard(addr: Addr, r: *net.Reader, len: usize) void {
    if (len < shared.profile.board_request_len) return;

    const nonce = r.u32v();
    const sort = r.u8v();
    const name = r.name();

    if (!r.ok) return;

    const b = accounts.board(shared.profile.Sort.known(sort) orelse return, name, now());
    var w: net.Writer = .{};

    w.start(.{ .kind = .board });
    b.write(&w, nonce);
    if (len >= shared.profile.board_level_request_len) b.writeLevels(&w);
    sendTo(udp, addr, w.bytes());
}

fn admit(addr: Addr, go: gate_mod.Go) void {
    var w: net.Writer = .{};

    switch (go.intent) {
        .profile => return sendProfile(addr, go),
        .buy_skin => return buySkin(addr, go),
        .create => {
            w.start(.{ .kind = .create, .code = go.code });
            w.u8v(go.map);
            w.u32v(go.nonce);
            w.name(go.name);
        },
        .join => {
            if (go.code >= routes.len) return reject(addr, go.code, .no_room, go.nonce);

            w.start(.{ .kind = .join, .code = go.code });
            w.name(go.name);
            w.u32v(go.nonce);
        },
    }

    w.u32v(go.account);

    if (go.intent == .create) {
        const rules = go.bots | (if (go.sniper_only) net.sniper_only_bit else 0) | shared.team.bits(go.mode) | (if (go.drone) net.drone_bit else 0);
        if ((go.play_byte > shared.survival.play_byte and (shared.swordnet.modeOf(go.play_byte) == null or !room_mod.allowsSword(go.map, rules))) or
            (shared.badminton.Mode.fromByte(go.play_byte) != null and !room_mod.allowsBadminton(go.map, rules)))
            return reject(addr, 0, .bad_map, go.nonce);
        w.u8v(go.minutes);
        w.u8v(rules);
        w.u8v(@backingInt(go.environment));
        w.u8v(go.play_byte);
    }

    deliver(addr, w.buf[0..w.len]);
}

fn handle(addr: Addr, data: []u8) void {
    var r: net.Reader = .{ .data = data };
    const h = r.header() orelse return;

    if (h.kind == .reject and h.token == 0xFFFF_FFFF) return reject(addr, h.code, .bad_version, 0);

    const now_s = now();
    var out: net.Writer = .{};

    switch (h.kind) {
        .hello => if (gate.hello(addr.addr, addr.port, &r, now_s, &out) == .reply) sendTo(udp, addr, out.bytes()),
        .login => switch (gate.login_(addr.addr, addr.port, &r, now_s, wallTime(), &out)) {
            .reply => sendTo(udp, addr, out.bytes()),
            .go => |go| admit(addr, go),
            .none => {},
        },
        .board => sendBoard(addr, &r, data.len),
        .create, .join => {
            if (h.kind == .create) _ = r.u8v() else _ = r.name();

            reject(addr, h.code, .no_login, r.u32v());
        },
        else => deliver(addr, data),
    }
}

fn deliver(addr: Addr, data: []u8) void {
    var r: net.Reader = .{ .data = data };
    const h = r.header() orelse return;

    if (h.kind == .reject and h.token == 0xFFFF_FFFF) return reject(addr, h.code, .bad_version, 0);

    switch (h.kind) {
        .probe => {
            var w: net.Writer = .{};

            w.start(.{ .kind = .probe_reply });

            w.u32v(r.u32v());
            sendTo(udp, addr, w.bytes());
        },
        .create => {
            const map = r.u8v();
            const nonce = r.u32v();

            _ = r.name();

            const account = r.u32v();

            if (!r.ok) return;

            if (map != @backingInt(Map.airspace) and !shared.maps.playable(map)) return reject(addr, 0, .bad_map, nonce);

            var code: ?u16 = null;
            var before: Route = .{};

            for (routes, 0..) |route, i| {
                if (route.map != null and route.nonce == nonce and route.addr == addr.addr and route.port == addr.port) code = @intCast(i);
            }

            if (code == null) {
                code = pickCode(h.code, account, now()) orelse return reject(addr, 0, .busy, nonce);
                before = routes[code.?];
                routes[code.?] = .{ .map = map, .nonce = nonce, .addr = addr.addr, .port = addr.port, .owner = account };
                accounts.openRoom(code.?, account);

                var text: [32]u8 = undefined;

                log("room {d} created on {s} by {s}", .{ code.?, @tagName(@as(Map, @fromBackingInt(@intCast(map)))), addrText(addr, &text) });
            }

            std.mem.writeInt(u16, data[4..6], code.?, .little);

            if (!forward(map, addr, data)) {
                routes[code.?] = before;

                if (before.owner == 0) accounts.closeRoom(code.?);

                reject(addr, 0, .busy, nonce);
            }
        },
        else => {
            if (h.code >= routes.len) return;

            const map = routes[h.code].map orelse {
                if (h.kind == .join or h.kind == .input or h.kind == .race_input or h.kind == .drone_input or h.kind == .jet_input) {
                    const nonce = if (h.kind == .join) blk: {
                        _ = r.name();

                        break :blk r.u32v();
                    } else 0;

                    reject(addr, h.code, .no_room, nonce);
                }

                return;
            };

            if (!forward(map, addr, data)) reject(addr, h.code, .busy, 0);
        },
    }
}

fn workerMessage(map: u8) void {
    const w = workers[map] orelse return;
    var buf: [64]u8 = undefined;

    while (true) {
        const n = recv(w.fd, &buf, buf.len, c.MSG.DONTWAIT);

        if (n == 0 or (n < 0 and c.errno(n) != .AGAIN)) {
            log("worker {s} gone", .{@tagName(@as(Map, @fromBackingInt(@intCast(map))))});
            _ = c.close(w.fd);
            workers[map] = null;

            for (&routes) |*route| {
                if (route.map == map) route.* = .{ .owner = route.owner, .held_until = now() + reclaim_s };
            }

            return;
        }

        if (n < 0) return;

        if (auth_mod.Session.decode(buf[0..@intCast(n)])) |m| {
            const s = m.session;

            if (!accounts.addStats(m.account, s)) log("stats lost for account {d}: kills {d} deaths {d} headshots {d} streak {d} seconds {d}", .{ m.account, s.kills, s.deaths, s.headshots, s.best_streak, s.seconds });

            continue;
        }

        if (auth_mod.RaceAward.decode(buf[0..@intCast(n)])) |award| {
            if (!accounts.credit(award.account, shared.economy.placementCoins(award.place), 0)) {
                log("race reward lost for account {d}: place {d}", .{ award.account, award.place });
            }
            continue;
        }

        if (auth_mod.RaceTime.decode(buf[0..@intCast(n)])) |t| {
            const name = @tagName(@as(Map, @fromBackingInt(@intCast(map))));
            const kept = if (shared.profile.Sort.ofRace(name)) |sort| accounts.addRaceTime(sort, t, wallTime()) else false;

            log("ranked time on {s} for account {d}: {d} ms{s}", .{ name, t.account, t.ms, if (kept) "" else ", lost" });

            continue;
        }

        if (n >= 3 and buf[0] == 'x') {
            const code = std.mem.readInt(u16, buf[1..3], .little);

            if (code < routes.len and routes[code].map == map) {
                routes[code] = .{};
                accounts.closeRoom(code);
                log("room {d} closed", .{code});
            }
        }
    }
}

fn probe(host: [:0]const u8, port: u16) void {
    const fd = c.socket(c.AF.INET, c.SOCK.DGRAM, 0);
    const addr: Addr = .{ .port = std.mem.nativeToBig(u16, port), .addr = inet_addr(host.ptr) };
    var got: u32 = 0;
    var best: f64 = 1e9;
    var sum: f64 = 0;
    var i: u32 = 0;

    while (i < 10) : (i += 1) {
        const start = now();
        var w: net.Writer = .{};

        w.start(.{ .kind = .probe });

        w.u32v(i);
        sendTo(fd, addr, w.bytes());

        var fds = [_]c.pollfd{.{ .fd = fd, .events = c.POLL.IN, .revents = 0 }};

        while (now() - start < 1) {
            const left: c_int = @intFromFloat((1 - (now() - start)) * 1000);

            if (c.poll(&fds, 1, @max(1, left)) <= 0) continue;

            var buf: [64]u8 = undefined;
            const n = recv(fd, &buf, buf.len, 0);

            if (n <= 0) continue;

            var r: net.Reader = .{ .data = buf[0..@intCast(n)] };
            const h = r.header() orelse continue;

            if (h.kind != .probe_reply or r.u32v() != i) continue;

            const rtt = (now() - start) * 1000;

            got += 1;
            sum += rtt;
            best = @min(best, rtt);
            log("reply {d}: {d:.1} ms", .{ i, rtt });

            break;
        }
    }

    if (got == 0) {
        log("no reply from {s}:{d}", .{ host, port });
        c._exit(1);
    }

    log("{d}/10 replies, min {d:.1} ms, avg {d:.1} ms", .{ got, best, sum / @as(f64, @floatFromInt(got)) });
}

pub fn main(init: std.process.Init.Minimal) void {
    var port: u16 = net.port;
    var args = init.args.iterate();

    _ = args.next();

    while (args.next()) |arg| {
        if (std.mem.eql(u8, arg, "--port")) port = std.fmt.parseInt(u16, args.next() orelse "", 10) catch port;

        if (std.mem.eql(u8, arg, "--fill")) fill = std.fmt.parseInt(u8, args.next() orelse "", 10) catch fill;

        if (std.mem.eql(u8, arg, "--data")) data_path = args.next() orelse data_path;

        if (std.mem.eql(u8, arg, "--hashbench")) return auth_mod.benchHash();

        if (std.mem.eql(u8, arg, "--backup")) {
            const target = args.next() orelse return log("usage: --data DB --backup OUT", .{});

            if (!auth_mod.backup(data_path, target)) {
                log("backup failed", .{});
                c._exit(1);
            }

            return log("backup written to {s}", .{target});
        }

        if (std.mem.eql(u8, arg, "--probe")) return probe(args.next() orelse "127.0.0.1", port);
    }

    prng = std.Random.DefaultPrng.init(@intFromFloat(now() * 1e6));

    if (c.getenv("BATTLE_DATA")) |env| {
        if (std.mem.eql(u8, data_path, "battle.db")) data_path = std.mem.sliceTo(env, 0);
    }

    accounts = auth_mod.Auth.open(data_path) catch {
        log("cannot open account database {s}", .{data_path});
        c._exit(1);
    };
    gate = .{ .auth = accounts };
    holdLostRooms();
    log("accounts in {s}", .{data_path});

    _ = signal(17, @ptrFromInt(1));
    _ = signal(13, @ptrFromInt(1));

    udp = c.socket(c.AF.INET, c.SOCK.DGRAM, 0);

    const bind_addr: Addr = .{ .port = std.mem.nativeToBig(u16, port), .addr = 0 };

    if (c.bind(udp, @ptrCast(&bind_addr), @sizeOf(Addr)) != 0) {
        log("bind udp {d} failed", .{port});
        c._exit(1);
    }

    log("battle-server listening on udp {d}, bot fill {d}", .{ port, fill });

    while (true) {
        var fds: [1 + map_count]c.pollfd = undefined;
        var owners: [1 + map_count]usize = undefined;
        var n: usize = 1;

        fds[0] = .{ .fd = udp, .events = c.POLL.IN, .revents = 0 };

        for (workers, 0..) |maybe, m| {
            const w = maybe orelse continue;

            fds[n] = .{ .fd = w.fd, .events = c.POLL.IN, .revents = 0 };
            owners[n] = m;
            n += 1;
        }

        if (c.poll(&fds, @intCast(n), 1000) <= 0) continue;

        if (fds[0].revents != 0) {
            var count: u32 = 0;

            while (count < 512) : (count += 1) {
                var buf: [net.max_packet]u8 = undefined;
                var from: Addr = undefined;
                var len: c.socklen_t = @sizeOf(Addr);
                const got = c.recvfrom(udp, &buf, buf.len, c.MSG.DONTWAIT, @ptrCast(&from), &len);

                if (got <= 0) break;

                handle(from, buf[0..@intCast(got)]);
            }
        }

        for (fds[1..n], owners[1..n]) |f, m| {
            if (f.revents != 0) workerMessage(@intCast(m));
        }
    }
}

test "a lost room code only goes back to the account that made the room" {
    routes = @splat(.{});
    prng = std.Random.DefaultPrng.init(4);

    defer routes = @splat(.{});

    routes[321] = .{ .owner = 7, .held_until = 60 };
    routes[322] = .{ .map = 0, .owner = 7 };

    try std.testing.expectEqual(@as(?u16, 321), pickCode(321, 7, 10));
    try std.testing.expect(pickCode(321, 8, 10).? != 321);
    try std.testing.expect(pickCode(321, 0, 10).? != 321);
    try std.testing.expect(pickCode(322, 7, 10).? != 322);
    try std.testing.expect(pickCode(400, 7, 10).? != 400);

    for (routes[100..], 100..) |*route, code| {
        if (code != 321) route.map = 0;
    }

    try std.testing.expect(freeCode(10) == null);
    try std.testing.expectEqual(@as(?u16, 321), freeCode(61));
}
