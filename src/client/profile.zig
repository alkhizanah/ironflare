const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const net = @import("net.zig");
const settings = @import("settings.zig");
const creds = @import("creds.zig");

const wire = shared.net;
const login = shared.login;
const Card = shared.profile.Card;

pub const State = enum { idle, waiting, ready, failed };

const Phase = enum { hello, login };

const resend_every: f64 = 0.3;
const give_up: f64 = 6;
const fresh_for: f64 = 20;

pub var state: State = .idle;
pub var reason: ?wire.Reason = null;
pub var card: Card = .{};

var name: [wire.name_len]u8 = @splat(0);
var nonce: u32 = 0;
var phase: Phase = .hello;
var keys: std.crypto.dh.X25519.KeyPair = undefined;
var sealed: [login.sealed_len]u8 = undefined;
var asked_at: f64 = 0;
var first_ask: f64 = 0;
var got_at: f64 = -1e9;
var tried: creds.Login = .{};
var purchase_id: ?u16 = null;

pub fn signedIn() bool {
    return login.validPassword(net.passwordText()) and login.validName(net.nameText());
}

pub fn fetch() void {
    const now = rl.GetTime();
    const online = net.open();

    if (!signedIn()) {
        state = .idle;

        return;
    }

    if (state == .waiting) return;

    if (state == .ready and std.mem.eql(u8, &name, &wire.nameOf(net.nameText())) and now - got_at < fresh_for) return;

    if (!online) {
        fail(null);

        return;
    }

    begin(now, null);
}

pub fn walletReady() bool {
    return signedIn() and card.level_points != 0 and std.ascii.eqlIgnoreCase(wire.nameSlice(&card.name), net.nameText());
}

pub fn equippedFinish(weapon: u8) ?shared.economy.Skin {
    if (settings.equipped_skins == 0 or !walletReady()) return null;
    for (shared.economy.skins, 0..) |finish, id| {
        if (finish.weapon == weapon and shared.economy.owns(card.skins & settings.equipped_skins, id)) return finish;
    }
    return null;
}

pub fn buySkin(id: usize) bool {
    if (state == .waiting or !walletReady() or id >= shared.economy.skins.len or !net.open()) return false;
    card.purchase = .none;
    begin(rl.GetTime(), @intCast(id));
    return true;
}

fn begin(now: f64, buying: ?u16) void {
    purchase_id = buying;
    name = wire.nameOf(net.nameText());
    login.randomBytes(std.mem.asBytes(&nonce));
    nonce |= 1;
    keys = login.newKeyPair();
    phase = .hello;
    state = .waiting;
    reason = null;
    first_ask = now;
    send();
}

pub fn retry() void {
    if (state == .waiting) return;

    state = .idle;
    fetch();
}

pub fn forget() void {
    std.crypto.secureZero(u8, &keys.secret_key);
    tried.wipe();

    state = .idle;
    reason = null;
    card = .{};
    purchase_id = null;
    got_at = -1e9;
}

fn fail(why: ?wire.Reason) void {
    std.crypto.secureZero(u8, &keys.secret_key);
    state = .failed;
    reason = why;
    if (purchase_id != null) card.purchase = .unavailable;
    purchase_id = null;
}

fn send() void {
    var w: wire.Writer = .{};

    asked_at = rl.GetTime();

    switch (phase) {
        .hello => {
            w.start(.{ .kind = .hello });
            w.u32v(nonce);
            w.name(name);

            for (keys.public_key) |b| w.u8v(b);
        },
        .login => {
            w.start(.{ .kind = .login });
            w.u32v(nonce);

            for (sealed) |b| w.u8v(b);
        },
    }

    net.sendRaw(w.bytes());
}

pub fn tick() void {
    if (state != .waiting) return;

    const now = rl.GetTime();

    if (now - first_ask > give_up) return fail(null);

    if (now - asked_at > resend_every) send();
}

pub fn claim(kind: wire.Kind, packet: wire.Reader) bool {
    if (state != .waiting) return false;

    var r = packet;

    switch (kind) {
        .challenge => {
            if (r.u32v() != nonce or phase != .hello) return false;

            var spub: [login.key_len]u8 = undefined;
            var chal: [login.challenge_len]u8 = undefined;

            for (&spub) |*b| b.* = r.u8v();

            for (&chal) |*b| b.* = r.u8v();

            if (!r.ok) return true;

            var session = login.clientKey(keys, spub, chal, nonce, name) orelse return true;
            const pass = net.passwordText();
            var req: login.Request = .{
                .intent = if (purchase_id == null) .profile else .buy_skin,
                .code = purchase_id orelse 0,
                .pass_len = @intCast(pass.len),
            };

            @memcpy(req.pass[0..pass.len], pass);

            sealed = login.seal(session, nonce, name, req);
            tried = creds.Login.of(name, pass);
            req.wipe();
            session.wipe();
            std.crypto.secureZero(u8, &keys.secret_key);
            phase = .login;
            send();

            return true;
        },
        .reject => {
            const why: wire.Reason = @fromBackingInt(@intCast(r.u8v()));
            const n = r.u32v();

            if (n != nonce and n != 0) return false;

            fail(why);

            if (why == .bad_login and phase == .login and n == nonce) net.denyLogin(&tried);

            return true;
        },
        .profile => {
            if (r.u32v() != nonce) return false;

            var next: Card = .{};

            Card.read(&r, &next);

            if (!r.ok) return true;

            card = next;
            if (purchase_id != null and card.purchase == .none) card.purchase = .unavailable;
            purchase_id = null;
            settings.remember(wire.nameSlice(&card.name), card.level(0).level);
            state = .ready;
            got_at = rl.GetTime();
            net.confirmLogin(&tried);

            return true;
        },
        else => return false,
    }
}
