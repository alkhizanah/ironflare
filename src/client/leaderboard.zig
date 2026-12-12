const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const net = @import("net.zig");
const profile = @import("profile.zig");

const wire = shared.net;
const stats = shared.profile;
const login = shared.login;

pub const State = enum { idle, waiting, ready, failed };

const resend_every: f64 = 0.4;
const give_up: f64 = 6;
const fresh_for: f64 = 30;

pub var state: State = .idle;
pub var sort: stats.Sort = .xp;
pub var board: stats.Board = .{};

var nonce: u32 = 0;
var asked_at: f64 = 0;
var first_ask: f64 = 0;
var got_at: f64 = -1e9;

pub fn me() [wire.name_len]u8 {
    return if (profile.signedIn()) wire.nameOf(net.nameText()) else @splat(0);
}

pub fn fetch(want: stats.Sort, force: bool) void {
    const now = rl.GetTime();

    if (state == .waiting and want == sort) return;

    if (!force and state == .ready and want == board.sort and now - got_at < fresh_for) return;

    sort = want;

    if (!net.open()) {
        state = .failed;

        return;
    }

    login.randomBytes(std.mem.asBytes(&nonce));
    nonce |= 1;
    state = .waiting;
    first_ask = now;
    send();
}

fn send() void {
    var w: wire.Writer = .{};

    asked_at = rl.GetTime();
    stats.boardRequest(&w, nonce, sort, me());
    net.sendRaw(w.bytes());
}

pub fn tick() void {
    if (state != .waiting) return;

    const now = rl.GetTime();

    if (now - first_ask > give_up) {
        state = .failed;

        return;
    }

    if (now - asked_at > resend_every) send();
}

pub fn claim(kind: wire.Kind, packet: wire.Reader) bool {
    if (kind != .board or state != .waiting) return false;

    var r = packet;

    if (r.u32v() != nonce) return false;

    var next: stats.Board = .{};

    stats.Board.read(&r, &next);

    if (!r.ok) return true;

    board = next;
    state = .ready;
    got_at = rl.GetTime();

    return true;
}
