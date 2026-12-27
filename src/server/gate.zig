const std = @import("std");
const shared = @import("shared");
const auth = @import("auth.zig");

const login = shared.login;
const net = shared.net;

const challenged_ttl: f64 = 30;
const settled_ttl: f64 = 60;
const per_ip = 32;
const pending_max = 512;

const State = enum { free, challenged, accepted, refused };

pub const Go = struct {
    intent: login.Intent,
    code: u16,
    map: u8,
    environment: shared.environment.Id = .midday,
    minutes: u8 = net.default_minutes,
    bots: u8 = 0,
    sniper_only: bool = false,
    mode: shared.team.Mode = .ffa,
    play_byte: u8 = 0,
    drone: bool = false,
    nonce: u32,
    account: u32,
    name: [net.name_len]u8,
};

pub const Result = union(enum) {
    none,
    reply,
    go: Go,
};

const Pending = struct {
    state: State = .free,
    ip: u32 = 0,
    port: u16 = 0,
    nonce: u32 = 0,
    name: [net.name_len]u8 = @splat(0),
    server_pub: [login.key_len]u8 = @splat(0),
    challenge: [login.challenge_len]u8 = @splat(0),
    session: login.Session = .{ .key = @splat(0) },
    expires: f64 = 0,
    verdict: net.Reason = .no_login,
    go: Go = undefined,
};

pub const Gate = struct {
    auth: *auth.Auth,
    pending: [pending_max]Pending = @splat(.{}),

    fn find(g: *Gate, ip: u32, port: u16, nonce: u32, now: f64) ?*Pending {
        for (&g.pending) |*p| {
            if (p.state == .free) continue;

            if (now > p.expires) {
                p.session.wipe();
                p.state = .free;

                continue;
            }

            if (p.ip == ip and p.port == port and p.nonce == nonce) return p;
        }

        return null;
    }

    fn slot(g: *Gate, ip: u32, now: f64) ?*Pending {
        var mine: usize = 0;
        var oldest: ?*Pending = null;

        for (&g.pending) |*p| {
            if (p.state != .free and now > p.expires) {
                p.session.wipe();
                p.state = .free;
            }

            if (p.state == .free) continue;

            if (p.ip == ip) mine += 1;

            if (oldest == null or p.expires < oldest.?.expires) oldest = p;
        }

        if (mine >= per_ip) return null;

        for (&g.pending) |*p| {
            if (p.state == .free) return p;
        }

        return oldest;
    }

    fn refuse(out: *net.Writer, reason: net.Reason, nonce: u32) Result {
        out.start(.{ .kind = .reject });
        out.u8v(@backingInt(reason));
        out.u32v(nonce);

        return .reply;
    }

    fn challenge(p: *const Pending, out: *net.Writer) Result {
        out.start(.{ .kind = .challenge });
        out.u32v(p.nonce);

        for (p.server_pub) |b| out.u8v(b);

        for (p.challenge) |b| out.u8v(b);

        return .reply;
    }

    pub fn hello(g: *Gate, ip: u32, port: u16, r: *net.Reader, now: f64, out: *net.Writer) Result {
        const nonce = r.u32v();
        const name = r.name();
        var client_pub: [login.key_len]u8 = undefined;

        for (&client_pub) |*b| b.* = r.u8v();

        if (!r.ok) return .none;

        if (g.find(ip, port, nonce, now)) |p| {
            if (p.state == .challenged) return challenge(p, out);

            return .none;
        }

        if (!login.validName(net.nameSlice(&name))) return refuse(out, .bad_name, nonce);

        if (g.auth.locked(ip, net.nameSlice(&name), now)) return refuse(out, .locked, nonce);

        const p = g.slot(ip, now) orelse return .none;
        const kp = login.newKeyPair();

        p.* = .{ .state = .challenged, .ip = ip, .port = port, .nonce = nonce, .name = name, .server_pub = kp.public_key, .expires = now + challenged_ttl };
        login.randomBytes(&p.challenge);

        p.session = login.serverKey(kp.secret_key, client_pub, kp.public_key, p.challenge, nonce, name) orelse {
            p.state = .free;

            return .none;
        };

        return challenge(p, out);
    }

    pub fn login_(g: *Gate, ip: u32, port: u16, r: *net.Reader, now: f64, wall: i64, out: *net.Writer) Result {
        const nonce = r.u32v();
        var sealed: [login.sealed_len]u8 = undefined;

        for (&sealed) |*b| b.* = r.u8v();

        if (!r.ok) return .none;

        const bots = r.u8v();
        const play_byte = r.u8v();
        const p = g.find(ip, port, nonce, now) orelse return .none;

        switch (p.state) {
            .accepted => return .{ .go = p.go },
            .refused => return refuse(out, p.verdict, nonce),
            else => {},
        }

        var req = login.open(p.session, nonce, p.name, &sealed) orelse return .none;

        defer req.wipe();

        p.session.wipe();
        p.expires = now + settled_ttl;

        switch (g.auth.attempt(ip, net.nameSlice(&p.name), req.password(), now, wall)) {
            .ok => |account| {
                p.state = .accepted;

                if (req.intent == .create or req.intent == .join) g.auth.noteLogin(account.id, wall);

                const packed_rules = shared.raceroom.isRaceMapIndex(req.map) or req.map == @backingInt(shared.terrain.Map.airspace);
                p.go = .{ .intent = req.intent, .code = req.code, .map = req.map, .environment = req.environment, .minutes = if (packed_rules and req.intent == .create) req.minutes else net.matchMinutes(req.minutes), .bots = net.roomBots(bots), .sniper_only = net.roomSniperOnly(bots), .mode = net.roomMode(bots), .play_byte = play_byte, .drone = bots & net.drone_bit != 0, .nonce = nonce, .account = account.id, .name = account.name };

                return .{ .go = p.go };
            },
            .refused => |why| {
                p.state = .refused;
                p.verdict = why;

                return refuse(out, why, nonce);
            },
        }
    }
};

var test_name: [64]u8 = undefined;

fn testPath() [:0]const u8 {
    return auth.testFile(&test_name, "gate");
}

fn wipeTest() void {
    auth.wipeFile(testPath());
}

const Client = struct {
    kp: std.crypto.dh.X25519.KeyPair,
    nonce: u32,
    name: [net.name_len]u8,

    fn helloPacket(c: Client) net.Writer {
        var w: net.Writer = .{};

        w.start(.{ .kind = .hello });
        w.u32v(c.nonce);
        w.name(c.name);

        for (c.kp.public_key) |b| w.u8v(b);

        return w;
    }

    fn loginPacket(c: Client, reply: *net.Writer, password: []const u8, intent: login.Intent) ?net.Writer {
        var r: net.Reader = .{ .data = reply.bytes() };
        const h = r.header().?;

        if (h.kind != .challenge) return null;

        _ = r.u32v();

        var spub: [login.key_len]u8 = undefined;
        var chal: [login.challenge_len]u8 = undefined;

        for (&spub) |*b| b.* = r.u8v();

        for (&chal) |*b| b.* = r.u8v();

        const session = login.clientKey(c.kp, spub, chal, c.nonce, c.name).?;
        var req: login.Request = .{ .intent = intent, .code = 321, .map = 1, .minutes = 99, .pass_len = @intCast(password.len) };

        @memcpy(req.pass[0..password.len], password);

        const sealed = login.seal(session, c.nonce, c.name, req);
        var w: net.Writer = .{};

        w.start(.{ .kind = .login });
        w.u32v(c.nonce);

        for (sealed) |b| w.u8v(b);

        return w;
    }
};

test "the bot choice is an optional trailing byte of the login packet" {
    wipeTest();

    defer wipeTest();

    var a = try auth.Auth.open(testPath());

    defer a.close();

    var g: Gate = .{ .auth = a };

    for ([_]?u8{ null, 1, net.sniper_only_bit | 5 }, 0..) |extra, i| {
        const port: u16 = @intCast(2000 + i);
        const c: Client = .{ .kp = login.newKeyPair(), .nonce = @as(u32, port) * 7 + 1, .name = net.nameOf("Rex") };
        var hello_pkt = c.helloPacket();
        var reply: net.Writer = .{};
        var hr: net.Reader = .{ .data = hello_pkt.bytes() };

        _ = hr.header().?;
        _ = g.hello(1, port, &hr, 1, &reply);

        var pkt = c.loginPacket(&reply, "hunter22", .create).?;

        if (extra) |b| pkt.u8v(b);

        var lr: net.Reader = .{ .data = pkt.bytes() };

        _ = lr.header().?;

        var out: net.Writer = .{};
        const res = g.login_(1, port, &lr, 1, 5000, &out);

        try std.testing.expect(res == .go);
        try std.testing.expectEqual((extra orelse 0) & ~net.sniper_only_bit, res.go.bots);
        try std.testing.expectEqual(net.roomSniperOnly(extra orelse 0), res.go.sniper_only);
    }
}

fn run(g: *Gate, ip: u32, port: u16, name: []const u8, password: []const u8, now: f64) !Result {
    const c: Client = .{ .kp = login.newKeyPair(), .nonce = @as(u32, port) * 7 + 1, .name = net.nameOf(name) };
    var hello_pkt = c.helloPacket();
    var reply: net.Writer = .{};
    var hr: net.Reader = .{ .data = hello_pkt.bytes() };

    _ = hr.header().?;

    const res = g.hello(ip, port, &hr, now, &reply);

    if (res != .reply) return res;

    var login_pkt = c.loginPacket(&reply, password, .create) orelse return .reply;
    var lr: net.Reader = .{ .data = login_pkt.bytes() };

    _ = lr.header().?;

    var out: net.Writer = .{};

    return g.login_(ip, port, &lr, now, 5000, &out);
}

test "full handshake: create, login, wrong password, bad name, restart" {
    wipeTest();

    defer wipeTest();

    const ip: u32 = 0x0100007f;
    var a = try auth.Auth.open(testPath());
    var g: Gate = .{ .auth = a };

    const first = try run(&g, ip, 1000, "Rex", "hunter22", 1);

    try std.testing.expect(first == .go);
    try std.testing.expectEqual(@as(u16, 321), first.go.code);
    try std.testing.expectEqual(@as(u8, 20), first.go.minutes);
    try std.testing.expectEqualStrings("rex", net.nameSlice(&first.go.name));

    const wrong = try run(&g, ip, 1001, "rex", "hunter23", 2);

    try std.testing.expect(wrong == .reply);

    const bad_name = try run(&g, ip, 1002, "x!", "hunter22", 3);

    try std.testing.expect(bad_name == .reply);

    a.close();

    a = try auth.Auth.open(testPath());
    g = .{ .auth = a };

    defer a.close();

    const again = try run(&g, ip, 1003, "REX", "hunter22", 10);

    try std.testing.expect(again == .go);
    try std.testing.expectEqual(first.go.account, again.go.account);

    var i: u16 = 0;

    while (i < 5) : (i += 1) _ = try run(&g, ip, 2000 + i, "Rex", "badbadbad", 20 + @as(f64, @floatFromInt(i)));

    const locked = try run(&g, ip, 3000, "Rex", "hunter22", 30);

    try std.testing.expect(locked == .reply);
}

test "wrong password reply carries bad_login and replay is cached" {
    wipeTest();

    defer wipeTest();

    var a = try auth.Auth.open(testPath());

    defer a.close();

    var g: Gate = .{ .auth = a };
    const ip: u32 = 0x0100007f;

    try std.testing.expect((try run(&g, ip, 1, "Amy", "hunter22", 1)) == .go);

    const c: Client = .{ .kp = login.newKeyPair(), .nonce = 99, .name = net.nameOf("Amy") };
    var hello_pkt = c.helloPacket();
    var reply: net.Writer = .{};
    var hr: net.Reader = .{ .data = hello_pkt.bytes() };

    _ = hr.header().?;

    try std.testing.expect(g.hello(ip, 77, &hr, 5, &reply) == .reply);

    var login_pkt = c.loginPacket(&reply, "wrongpass", .join).?;
    var out: net.Writer = .{};
    var lr: net.Reader = .{ .data = login_pkt.bytes() };

    _ = lr.header().?;

    try std.testing.expect(g.login_(ip, 77, &lr, 5, 1, &out) == .reply);

    var rr: net.Reader = .{ .data = out.bytes() };

    _ = rr.header().?;

    try std.testing.expectEqual(net.Reason.bad_login, @as(net.Reason, @fromBackingInt(@intCast(rr.u8v()))));

    lr = .{ .data = login_pkt.bytes() };
    _ = lr.header().?;

    try std.testing.expect(g.login_(ip, 77, &lr, 6, 1, &out) == .reply);
}

test "friends behind one address all get an answer and a flood does not" {
    wipeTest();

    defer wipeTest();

    var a = try auth.Auth.open(testPath());

    defer a.close();

    var g: Gate = .{ .auth = a };
    const kp = login.newKeyPair();
    const home: u32 = 0x0100007f;
    var answered: usize = 0;

    for (0..per_ip * 3) |i| {
        const c: Client = .{ .kp = kp, .nonce = @intCast(i + 1), .name = net.nameOf("Rex") };
        var pkt = c.helloPacket();
        var r: net.Reader = .{ .data = pkt.bytes() };
        var out: net.Writer = .{};

        _ = r.header().?;

        if (g.hello(home, @intCast(1000 + i), &r, 1, &out) == .reply) answered += 1;
    }

    try std.testing.expectEqual(@as(usize, per_ip), answered);
    try std.testing.expect((try run(&g, home + 1, 9000, "Amy", "hunter22", 1)) == .go);
    try std.testing.expect((try run(&g, home, 9001, "Zed", "hunter22", 2 + challenged_ttl)) == .go);
}
