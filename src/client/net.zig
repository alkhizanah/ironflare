const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const shared = @import("shared");
const game_mod = @import("game.zig");
const survival = @import("survival.zig");
const battle = @import("battle.zig");
const battleonline = @import("battleonline.zig");
const tennis = @import("tennis.zig");
const swordmode = @import("swordmode.zig");
const points = @import("points.zig");
const ui = @import("ui.zig");
const theme = @import("theme.zig");
const settings = @import("settings.zig");
const touch = @import("touch.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const profile = @import("profile.zig");
const leaderboard = @import("leaderboard.zig");
const haptics = @import("haptics.zig");
const hud = @import("hud.zig");
const kit = @import("kit.zig");
const creds = @import("creds.zig");
const netblock = @import("netblock.zig");
const matchboard = @import("matchboard.zig");
const raceonline = @import("raceonline.zig");
const droneonline = @import("droneonline.zig");
const jetonline = @import("jetonline.zig");
const energy = @import("energy.zig");
const parry = @import("parry.zig");

const c = std.c;
const net = shared.net;
const login = shared.login;
const math = shared.math;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const windows = builtin.os.tag == .windows;
const Addr = if (windows) extern struct { family: u16 = 2, port: u16, addr: u32, zero: [8]u8 = @splat(0) } else c.sockaddr.in;
const Sock = if (windows) usize else c_int;
const no_sock: Sock = if (windows) ~@as(usize, 0) else -1;

extern "c" fn recv(fd: c_int, buf: [*]u8, len: usize, flags: c_int) isize;
extern "c" fn inet_addr(cp: [*:0]const u8) u32;

const win = struct {
    extern "ws2_32" fn WSAStartup(version: u16, data: *[512]u8) callconv(.winapi) c_int;
    extern "ws2_32" fn socket(af: c_int, kind: c_int, proto: c_int) callconv(.winapi) usize;
    extern "ws2_32" fn sendto(s: usize, buf: [*]const u8, len: c_int, flags: c_int, to: *const anyopaque, tolen: c_int) callconv(.winapi) c_int;
    extern "ws2_32" fn recv(s: usize, buf: [*]u8, len: c_int, flags: c_int) callconv(.winapi) c_int;
    extern "ws2_32" fn ioctlsocket(s: usize, cmd: c_long, arg: *c_ulong) callconv(.winapi) c_int;
    extern "ws2_32" fn inet_addr(cp: [*:0]const u8) callconv(.winapi) u32;
    extern "kernel32" fn QueryPerformanceCounter(out: *i64) callconv(.winapi) c_int;
    extern "kernel32" fn QueryPerformanceFrequency(out: *i64) callconv(.winapi) c_int;
};

fn openSocket() Sock {
    if (!windows) return c.socket(c.AF.INET, c.SOCK.DGRAM, 0);

    var data: [512]u8 = undefined;

    if (win.WSAStartup(0x0202, &data) != 0) return no_sock;

    const s = win.socket(2, 2, 0);
    var nonblocking: c_ulong = 1;

    if (s != no_sock) _ = win.ioctlsocket(s, @bitCast(@as(u32, 0x8004667E)), &nonblocking);

    return s;
}

fn recvBytes(buf: []u8) isize {
    if (windows) return win.recv(fd, buf.ptr, @intCast(buf.len), 0);

    return recv(fd, buf.ptr, buf.len, c.MSG.DONTWAIT);
}

pub const default_server = "144.24.200.37";
const send_every: f64 = 1.0 / 30.0;
const resend_every: f64 = 0.3;
const give_up: f64 = 6;
const lost_after: f64 = 4;
const away_gap: f64 = 1;
const resume_window: f64 = 10;
const create_after: f64 = 4;
const room_retry: f64 = 7;
const rejoin_give_up: f64 = 30;
const knock_every: f64 = 0.25;
const drone_hold: f64 = 10;
const reject_quiet: f64 = 0.5;
const ring = 32;
const settle_after_exit: f64 = 3;
const event_repeats: u8 = 4;

pub const Status = enum { idle, waiting, joined, rejected, timeout };

const Ask = enum { create, join };

const Phase = enum { hello, login };

const Claim = struct {
    hit: net.Hit,
    sent: u8 = 0,
};

const Outgoing = struct {
    ev: net.Event,
    sent: u8 = 0,
    pair_start: bool = false,
};

const Kill = struct {
    killer: [net.name_len]u8,
    victim: [net.name_len]u8,
    mine: bool,
    life: f32,
};

pub var active = false;
pub var status: Status = .idle;
pub var reason: net.Reason = .no_room;
pub var code: u16 = 0;
pub var map: u8 = 0;
pub var environment: shared.environment.Id = .midday;
pub var slot: u8 = 0;
pub var ping_ms: f32 = 0;
pub var lost = false;
pub var resuming = false;
pub var gave_up = false;
pub var dropped = false;
pub var length: u8 = net.default_minutes;
pub var bots: u8 = 0;
pub var sniper_want = false;
pub var sniper_only = false;
pub var mode_want: shared.team.Mode = .ffa;
pub var play_want: ?shared.points.Mode = null;
pub var survival_want = false;
pub var survival_live = false;
pub var survival_level: u16 = 0;
pub var badminton_want: ?shared.badminton.Mode = null;
pub var sword_want: ?shared.swordroom.Mode = null;
pub var clock: net.Clock = .{};
pub var race_room = false;
pub var race_rules: u8 = 0;
pub var race_want = false;
pub var ranked_want = false;
pub var race_phase: ?shared.raceroom.Phase = null;
pub var drone_room = false;
pub var drone_want = false;
pub var drone_mode: shared.droneroom.Mode = .deathmatch;
pub var drone_pick: u8 = 0;
pub var jet_room = false;
pub var jet_want: ?shared.jetfight.Setup = null;

var token: u32 = 0;
var fd: Sock = no_sock;
var server: Addr = undefined;
var nonce: u32 = 0;
var ask: Ask = .create;
var ask_map: u8 = 0;
var asked_at: f64 = 0;
var first_ask: f64 = 0;
var my_name: [net.name_len]u8 = @splat(0);
var pass: [login.pass_max]u8 = @splat(0);
var pass_len: usize = 0;
var tried: creds.Login = .{};
var phase: Phase = .hello;
var keys: std.crypto.dh.X25519.KeyPair = undefined;
var sealed: [login.sealed_len]u8 = undefined;
var epoch: f64 = 0;
var last_recv: f64 = 0;
var send_at: f64 = 0;
var keep_at: f64 = 0;
var offset: f64 = 0;
var interp: net.Interp = .{};
var have_offset = false;
var snaps: [ring]net.Snapshot = undefined;
var snap_count: usize = 0;
var snap_head: usize = 0;
var claims: [32]Claim = undefined;
var claim_count: usize = 0;
var next_hit: u16 = 1;
var names: [net.max_slots][net.name_len]u8 = @splat(@splat(0));
var is_bot: [net.max_slots]bool = @splat(false);
var looks: [net.max_slots]u8 = @splat(net.none);
var outfits: [net.max_slots]u16 = @splat(0);
var seen_shots: [net.max_slots]u8 = @splat(0);
var seen_deaths: [net.max_slots]u8 = @splat(0);
var near_shots: [net.max_slots]u8 = @splat(0);
var seen_swing: [net.max_slots]bool = @splat(false);
const marked_for: f64 = 0.8;
var marked_at: [net.max_slots]f64 = @splat(-10);
var seen_health: [net.max_slots]@import("hitfeedback.zig").Health = @splat(.{});
var known: [net.max_slots]bool = @splat(false);
var my_deaths: u8 = 0;
var my_warp: u8 = 0;
var my_known = false;
var kills: [5]Kill = undefined;
var kill_count: usize = 0;
var prng = std.Random.DefaultPrng.init(0x5eed);
var rejoin_at: f64 = 0;
var lost_since: f64 = 0;
var seat_gone = false;
var held_car: ?shared.raceroom.Car = null;
var prev_frame: f64 = 0;
var resume_until: f64 = 0;
var creator = false;
var in_match = false;
var outbox: [24]Outgoing = undefined;
var outbox_count: usize = 0;
var next_event: u16 = 1;
var inbox: [32]net.Event = undefined;
var inbox_count: usize = 0;
var ev_last: u16 = 0;
var ev_known = false;
var parked: [net.max_parked]net.Ride = undefined;
var parked_count: usize = 0;
var parked_fresh = false;
var ground_was: [net.max_ground]bool = @splat(false);
var air_was: [net.max_air]bool = @splat(false);
var last_ride: net.Ride = .{};
var left_at: f64 = -100;
var clock_known = false;
var clock_left: f64 = 0;
var clock_at: f64 = 0;
var round_fresh = false;
pub var board_open = false;
pub var local = false;
var local_awarded = false;
var local_board: net.Snapshot = .{};
pub var board_rect: ?rl.Rectangle = null;
pub var board_dialog: ?rl.Rectangle = null;

fn now() f64 {
    if (windows) {
        var count: i64 = 0;
        var freq: i64 = 1;

        _ = win.QueryPerformanceCounter(&count);
        _ = win.QueryPerformanceFrequency(&freq);

        return @as(f64, @floatFromInt(count)) / @as(f64, @floatFromInt(freq));
    }

    var ts: c.timespec = undefined;

    _ = c.clock_gettime(c.CLOCK.MONOTONIC, &ts);

    return @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) / 1e9;
}

fn ms() u32 {
    return @truncate(@as(u64, @intFromFloat((now() - epoch) * 1000)));
}

fn resolve() void {
    var host_buf: [64:0]u8 = @splat(0);
    var port: u16 = net.port;
    var host: []const u8 = default_server;

    if (c.getenv("DF_SERVER")) |env| {
        const text = std.mem.sliceTo(env, 0);
        var it = std.mem.splitScalar(u8, text, ':');

        host = it.next() orelse default_server;

        if (it.next()) |p| port = std.fmt.parseInt(u16, p, 10) catch port;
    }

    @memcpy(host_buf[0..@min(host.len, 63)], host[0..@min(host.len, 63)]);
    server = .{ .port = std.mem.nativeToBig(u16, port), .addr = if (windows) win.inet_addr(&host_buf) else inet_addr(&host_buf) };
}

pub fn savedName() []const u8 {
    return std.mem.sliceTo(&settings.player_name, 0);
}

pub fn defaultName() [net.name_len]u8 {
    if (c.getenv("DF_NAME")) |n| return login.lowerName(net.nameOf(std.mem.sliceTo(n, 0)));

    if (savedName().len > 0) return login.lowerName(net.nameOf(savedName()));

    return net.nameOf("Player");
}

pub fn setName(text: []const u8) void {
    my_name = login.lowerName(net.nameOf(std.mem.trim(u8, text, " ")));

    if (my_name[0] == 0) my_name = net.nameOf("player");

    settings.player_name = @splat(0);
    @memcpy(settings.player_name[0..net.name_len], &my_name);
    named = true;
    settings.save();
}

var named = false;

pub fn nameText() []const u8 {
    if (my_name[0] == 0) pickName();

    return net.nameSlice(&my_name);
}

fn pickName() void {
    if (named) return;

    my_name = defaultName();
}

pub fn open() bool {
    if (fd != no_sock) return true;

    fd = openSocket();

    if (fd == no_sock) return false;

    epoch = now() - 1;
    prng = std.Random.DefaultPrng.init(@intFromFloat(now() * 1e6));
    resolve();
    pickName();

    if (pass_len == 0) {
        if (c.getenv("DF_PASS")) |p| setPassword(std.mem.sliceTo(p, 0));
    }

    return true;
}

pub fn sendRaw(data: []const u8) void {
    sendBytes(data);
}

fn sendBytes(data: []const u8) void {
    if (fd == no_sock) return;

    if (windows) {
        _ = win.sendto(fd, data.ptr, @intCast(data.len), 0, &server, @sizeOf(Addr));

        return;
    }

    netblock.sent(c.sendto(fd, data.ptr, data.len, 0, @ptrCast(&server), @sizeOf(Addr)));
}

pub fn loginFailure(why: net.Reason) bool {
    return switch (why) {
        .bad_login, .locked, .bad_name, .bad_pass, .no_login => true,
        else => false,
    };
}

pub fn setPassword(text: []const u8) void {
    std.crypto.secureZero(u8, &pass);

    pass_len = @min(text.len, pass.len);
    @memcpy(pass[0..pass_len], text[0..pass_len]);
}

pub fn passwordText() []const u8 {
    return pass[0..pass_len];
}

pub fn restoreLogin() void {
    var saved = creds.load() orelse return;

    defer saved.wipe();

    my_name = saved.name;
    named = true;
    settings.player_name = @splat(0);

    @memcpy(settings.player_name[0..net.name_len], &saved.name);
    setPassword(saved.password());
}

fn current(l: *const creds.Login) bool {
    var held = creds.Login.of(my_name, passwordText());

    defer held.wipe();

    return held.same(l);
}

pub fn confirmLogin(l: *const creds.Login) void {
    if (current(l)) creds.save(l);
}

pub fn denyLogin(l: *const creds.Login) void {
    if (creds.forget(l) and current(l)) setPassword("");
}

pub fn logout() void {
    creds.drop();
    setPassword("");
    tried.wipe();
}

fn wantedPlay() u8 {
    if (survival_want) return shared.survival.play_byte;
    if (badminton_want) |mode| return @backingInt(mode);
    if (sword_want) |mode| return shared.swordnet.playOf(mode);
    return net.playByte(play_want);
}

fn sendAsk() void {
    var w: net.Writer = .{};

    asked_at = now();

    switch (phase) {
        .hello => {
            w.start(.{ .kind = .hello });
            w.u32v(nonce);
            w.name(my_name);

            for (keys.public_key) |b| w.u8v(b);
        },
        .login => {
            w.start(.{ .kind = .login });
            w.u32v(nonce);

            for (sealed) |b| w.u8v(b);

            if (ask == .create and drone_want) {
                w.u8v(shared.droneroom.createBits(drone_mode, drone_pick, bots));
            } else if (ask == .create and (bots > 0 or sniper_want or mode_want.active() or wantedPlay() != 0)) {
                w.u8v(bots | (if (sniper_want) net.sniper_only_bit else 0) | shared.team.bits(mode_want));
                w.u8v(wantedPlay());
            }
        },
    }

    sendBytes(w.bytes());
}

fn onChallenge(r: *net.Reader) void {
    const n = r.u32v();
    var spub: [login.key_len]u8 = undefined;
    var chal: [login.challenge_len]u8 = undefined;

    for (&spub) |*b| b.* = r.u8v();

    for (&chal) |*b| b.* = r.u8v();

    if (!r.ok or status != .waiting or phase != .hello or n != nonce) return;

    var session = login.clientKey(keys, spub, chal, nonce, my_name) orelse return;
    const minutes = if (ask == .create and ask_map == @backingInt(shared.terrain.Map.airspace))
        shared.jetroom.rules(jet_want orelse .{})
    else if (ask == .create and race_want)
        race_rules
    else
        net.matchMinutes(length);
    var req: login.Request = .{ .intent = if (ask == .create) .create else .join, .code = code, .map = ask_map, .environment = if (active) environment else @import("environmentpicker.zig").Picker.current(), .minutes = minutes, .pass_len = @intCast(pass_len) };

    @memcpy(req.pass[0..pass_len], pass[0..pass_len]);

    sealed = login.seal(session, nonce, my_name, req);
    tried = creds.Login.of(my_name, req.password());
    req.wipe();
    session.wipe();
    std.crypto.secureZero(u8, &keys.secret_key);
    phase = .login;
    sendAsk();
}

fn begin(kind: Ask) void {
    if (!open()) {
        status = .timeout;

        return;
    }

    ask = kind;

    if (!login.validPassword(passwordText())) {
        status = .rejected;
        reason = .bad_pass;

        return;
    }

    nonce = prng.random().int(u32) | 1;
    keys = login.newKeyPair();
    phase = .hello;
    status = .waiting;
    first_ask = now();
    sendAsk();
}

pub fn create(m: u8) void {
    if (!shared.maps.roomAllowed(m)) {
        status = .rejected;
        reason = .bad_map;

        return;
    }

    if (!lost) code = 0;

    ask_map = m;
    creator = true;
    gave_up = false;
    dropped = false;
    begin(.create);
}

pub fn retryCreate() void {
    create(ask_map);
}

pub fn join(room: u16) void {
    code = room;
    creator = false;
    gave_up = false;
    dropped = false;
    begin(.join);
}

fn rejoin(room: u16) void {
    code = room;
    begin(.join);
}

fn awayBetween(prev: f64, t: f64) bool {
    return prev > 0 and t - prev > away_gap;
}

fn holdsSeat(gone: bool, drones: bool, waited: f64) bool {
    return !gone and (!drones or waited < drone_hold);
}

fn rejoinAction(is_creator: bool, waited: f64) enum { retry, create, give_up } {
    if (waited > rejoin_give_up) return .give_up;

    if (is_creator and waited > create_after) return .create;

    return .retry;
}

pub fn cancel() void {
    if (status == .joined) leave();

    status = .idle;
    sniper_only = false;
    game_mod.sniper_only = false;
}

pub fn leave() void {
    if (fd == no_sock or token == 0) return;

    var w: net.Writer = .{};

    w.start(.{ .kind = .leave, .code = code, .token = token });

    for (0..3) |_| sendBytes(w.bytes());

    token = 0;
}

pub fn reset() void {
    leave();
    if (active) battle.on = false;
    status = .idle;
    sniper_only = false;
    game_mod.sniper_only = false;
    active = false;
    game_mod.team_mode = .ffa;
    game_mod.my_slot = game_mod.you;
    lost = false;
    seat_gone = false;
    held_car = null;
    race_phase = null;
    in_match = false;
    board_open = false;
    kill_count = 0;
    drive_mode = .unset;
    placed = false;
    race_room = false;
    race_want = false;
    ranked_want = false;
    drone_room = false;
    drone_want = false;
    survival_want = false;
    survival_live = false;
    badminton_want = null;
    sword_want = null;
    tennis.leave();
    swordmode.leave();
    jet_room = false;
    jet_want = null;
    raceonline.reset();
    droneonline.reset();
    jetonline.reset();
    points.leave();
    resetMatch();
}

fn resetMatch() void {
    survival.hosted = survival_live;
    survival_level = 0;
    snap_count = 0;
    snap_head = 0;
    have_offset = false;
    interp.reset();
    claim_count = 0;
    my_known = false;
    known = @splat(false);
    ev_known = false;
    inbox_count = 0;
    parked_count = 0;
    clock_known = false;
    round_fresh = false;
}

fn newRound() void {
    survival_level = 0;
    my_known = false;
    known = @splat(false);
    kill_count = 0;
    round_fresh = true;
}

fn syncClock(k: net.Clock) void {
    const before = timeLeft();
    const target: f64 = k.seconds();
    const fresh = !clock_known or k.phase != clock.phase or k.round != clock.round;

    if (clock_known and k.round != clock.round) newRound();

    clock_left = if (fresh or @abs(target - before) > 0.5) target else before + (target - before) * 0.1;
    clock_at = now();
    clock = k;
    clock_known = true;
}

pub fn clockKnown() bool {
    return clock_known;
}

pub fn timeLeft() f64 {
    if (!clock_known) return 0;

    if (clock.phase == .waiting) return clock_left;
    if (survival_live and clock.phase == .live) return clock_left + (now() - clock_at);

    return @max(0, clock_left - (now() - clock_at));
}

pub fn localStart(you: u8, minutes: u8) void {
    slot = you;
    kill_count = 0;
    my_deaths = 0;
    board_open = false;
    local_awarded = false;
    names = @splat(@splat(0));
    is_bot = @splat(false);
    names[you] = my_name;

    if (names[you][0] == 0) names[you] = defaultName();

    localClock(.live, @as(f64, @floatFromInt(minutes)) * 60, minutes);
}

pub fn localName(i: usize, name: []const u8) void {
    names[i] = net.nameOf(name);
    is_bot[i] = true;
}

pub fn localClock(at: net.Phase, left: f64, minutes: u8) void {
    clock = .{ .phase = at, .minutes = minutes, .left_ds = @intFromFloat(@min(65535, @max(0, left * 10))) };
    clock_left = left;
    clock_at = now();
    clock_known = true;
}

pub fn localBoard(board: net.Snapshot, deaths: u8) void {
    local_board = board;
    my_deaths = deaths;
}

pub fn localSync(g: *const Game, fresh: bool) void {
    const you = game_mod.you;

    if (fresh) {
        local = true;
        localStart(you, net.default_minutes);

        for (0..g.bots.items.len) |i| {
            if (i < you) localName(i, net.callsigns[i]);
        }
    }

    var board: net.Snapshot = .{};

    for (g.bots.items, 0..) |b, i| {
        if (!b.active or i >= you or survival.active()) continue;

        board.ents[board.count] = .{ .slot = @intCast(i), .kills = b.kills, .deaths = b.deaths };
        board.count += 1;
    }

    board.ents[board.count] = .{ .slot = you, .kills = @intCast(@min(255, g.kills)), .deaths = g.deaths };
    board.count += 1;
    board.mode = game_mod.team_mode;
    board.score = .{ @intCast(@min(255, g.score[0])), @intCast(@min(255, g.score[1])) };
    localBoard(board, g.deaths);
    localClock(g.match_phase, g.match_left, net.default_minutes);

    if (g.match_phase != .results) {
        local_awarded = false;
    } else if (!local_awarded) {
        local_awarded = true;
        if (survival.active() or battle.active() or game_mod.difficulty == .easy or c.getenv("DF_TEST") != null) return;

        if (game_mod.team_mode.active()) {
            const mine_side = shared.team.of(you);

            if (if (points.active()) points.m.state.winner == mine_side else g.score[mine_side] > g.score[1 - mine_side]) {
                settings.offline_podiums +|= 1;
                settings.save();
            }

            return;
        }

        const mine: shared.economy.Score = .{ .kills = g.kills, .deaths = g.deaths, .slot = you };
        var place: u8 = 1;
        for (board.ents[0..board.count]) |e| {
            const score: shared.economy.Score = .{ .kills = e.kills, .deaths = e.deaths, .slot = e.slot };
            if (score.slot != you and score.ahead(mine)) place += 1;
        }
        if (place <= 3) {
            settings.offline_podiums +|= 1;
            settings.save();
        }
    }
}

pub fn localKill(killer: u8, victim: u8) void {
    feedKill(killer, victim);
}

pub fn localTick(dt: f32) void {
    for (kills[0..kill_count]) |*k| k.life -= dt;

    while (kill_count > 0 and kills[0].life <= 0) {
        std.mem.copyForwards(Kill, kills[0 .. kill_count - 1], kills[1..kill_count]);
        kill_count -= 1;
    }
}

pub fn over() bool {
    if (swordmode.active() and !swordmode.hosted) return false;

    if (local and !active) return clock_known and (clock.phase == .results or (clock.phase == .live and timeLeft() <= 0));

    if (!active or status != .joined or !clock_known or lost) return false;

    return clock.phase == .results or (!survival_live and !tennis.active() and !swordmode.active() and clock.phase == .live and timeLeft() <= 0);
}

pub fn dialogUp() bool {
    if (!active and !local) return false;

    return lost or over();
}

pub fn clockText(buf: []u8, seconds: f64) [:0]const u8 {
    const whole: u32 = @intFromFloat(@ceil(@max(0, seconds)));

    return print(buf, "{d}:{d:0>2}", .{ whole / 60, whole % 60 });
}

fn onJoined(r: *net.Reader, h: net.Header) void {
    const s = r.u8v();
    const m = r.u8v();
    const sky = r.u8v();
    const n = r.u32v();
    const k = net.Clock.read(r);
    const complete = r.ok;
    const rules = r.u8v();
    const race_byte = r.u8v();

    if (!complete or n != nonce) return;

    if (status == .joined and h.code == code) {
        if (m != map or !shared.maps.roomAllowed(m)) return;
        token = h.token;
        slot = s;
        game_mod.my_slot = s;

        return;
    }

    if (status != .waiting) return;

    if (sky >= shared.environment.choices.len or (active and (sky != @backingInt(environment) or m != map)) or !shared.maps.roomAllowed(m)) {
        code = h.code;
        token = h.token;
        leave();
        status = .rejected;
        reason = .bad_map;
        return;
    }

    race_room = rules & 2 != 0;
    drone_room = rules & shared.droneroom.rules_drone != 0;
    jet_room = m == @backingInt(shared.terrain.Map.airspace);
    battle.on = !race_room and !drone_room and !jet_room and shared.maps.battle.get(@fromBackingInt(@intCast(m))) != null;
    if (battle.on and !in_match) battle.state = .{};

    if (race_room) race_rules = race_byte;

    const play_byte = if (race_room or drone_room or jet_room) 0 else race_byte;
    points.enter(net.playOf(play_byte));
    survival_live = play_byte == shared.survival.play_byte;
    tennis.enter(shared.badminton.Mode.fromByte(play_byte));
    swordmode.enter(shared.swordnet.modeOf(play_byte));

    if (drone_room) {
        drone_mode = shared.droneroom.joinMode(race_byte);
        drone_pick = shared.droneroom.joinPick(race_byte);
    }

    code = h.code;
    token = h.token;
    slot = s;
    game_mod.my_slot = s;
    map = m;
    environment = shared.environment.Id.fromByte(sky);
    sniper_only = rules & 1 != 0;
    game_mod.sniper_only = sniper_only;
    status = .joined;
    confirmLogin(&tried);
    last_recv = now();
    lost = false;
    seat_gone = false;
    held_car = null;
    race_phase = null;

    if (in_match and race_room) {
        raceonline.reset();
        raceonline.configure(race_rules);
    }

    if (in_match and drone_room) droneonline.reset();
    if (jet_room) jetonline.configure(race_byte, jet_want);

    resetMatch();
    syncClock(k);
}

fn onReject(r: *net.Reader) void {
    const why: net.Reason = @fromBackingInt(@intCast(r.u8v()));
    const n = r.u32v();

    if (status == .waiting and (n == nonce or (n == 0 and why != .no_room))) {
        status = .rejected;
        reason = why;

        if (phase == .login and n == nonce) switch (why) {
            .bad_login => denyLogin(&tried),
            .no_room, .full, .bad_map, .private => confirmLogin(&tried),
            else => {},
        };

        return;
    }

    if (status == .joined and n == 0 and (why == .no_room or why == .bad_version) and now() - last_recv > reject_quiet) seat_gone = true;
}

fn heard() void {
    last_recv = now();
    seat_gone = false;

    if (!lost) return;

    lost = false;
    interp.reset();
    claim_count = 0;
    outbox_count = 0;
}

fn store(s: net.Snapshot) void {
    if (snap_count > 0) {
        const last = snaps[(snap_head + ring - 1) % ring];

        if (s.time <= last.time) return;
    }

    game_mod.team_mode = s.mode;
    points.hear(s.points);
    snaps[snap_head] = s;
    snap_head = (snap_head + 1) % ring;
    snap_count = @min(snap_count + 1, ring);
    interp.snapshot((now() - epoch) * 1000, @floatFromInt(s.time));
    syncClock(s.clock);

    const sample = @as(f64, @floatFromInt(s.time)) - (now() - epoch) * 1000;

    if (!have_offset or @abs(sample - offset) > 400) {
        offset = sample;
        have_offset = true;
    } else {
        offset += (sample - offset) * 0.08;
    }
}

fn onSnapshot(r: *net.Reader, h: net.Header) void {
    if (h.token != token or status != .joined) return;

    const s = net.Snapshot.read(r);

    if (!r.ok) return;

    heard();

    if (s.echo != 0) {
        const rtt = @as(f32, @floatFromInt(ms() -% s.echo)) - @as(f32, @floatFromInt(s.held));

        if (rtt >= 0 and rtt < 5000) ping_ms = if (ping_ms == 0) rtt else ping_ms + (rtt - ping_ms) * 0.2;
    }

    var keep: usize = 0;

    for (claims[0..claim_count]) |cl| {
        if (net.newer(cl.hit.id, s.hit_ack)) {
            claims[keep] = cl;
            keep += 1;
        }
    }

    claim_count = keep;
    store(s);

    for (s.events[0..s.event_count]) |e| {
        if (ev_known and !net.newer(e.seq, ev_last)) continue;

        const first = !ev_known;

        ev_last = e.seq;
        ev_known = true;

        const visual = battle.on and e.kind == .salvo and e.slot != slot;
        if (!visual and (first or !(e.duel() or (e.valid() and e.slot != slot)))) continue;

        if (inbox_count == inbox.len) {
            std.mem.copyForwards(net.Event, inbox[0 .. inbox.len - 1], inbox[1..]);
            inbox_count -= 1;
        }

        inbox[inbox_count] = e;
        inbox_count += 1;
    }
}

fn onRaceState(r: *net.Reader, h: net.Header) void {
    if (h.token != token or status != .joined) return;

    const s = shared.raceroom.State.read(r);

    if (!r.ok) return;

    if (lost and s.phase == .running) {
        if (s.find(s.you)) |car| held_car = car.*;
    }

    heard();
    race_phase = s.phase;
    raceonline.onState(s, now());
}

pub fn wallNow() f64 {
    return now();
}

pub fn clockMs() u32 {
    return ms();
}

pub fn sendRace(in: shared.raceroom.Input) void {
    if (token == 0) return;

    var w: net.Writer = .{};

    w.start(.{ .kind = .race_input, .code = code, .token = token });
    in.write(&w);
    sendBytes(w.bytes());
}

fn onRoster(r: *net.Reader, h: net.Header) void {
    if (h.token != token) return;

    const count = @min(r.u8v(), net.max_slots);
    var rackets: [net.max_slots]u8 = @splat(0);

    for (0..count) |_| {
        const raw = r.u8v();
        const s = if (tennis.hosted) net.Racket.slotOf(raw) else raw;
        const bot = r.u8v() != 0;
        const n = r.name();
        const look = r.u8v();
        const colors = r.u16v();

        if (!r.ok or s >= net.max_slots) return;

        names[s] = n;
        is_bot[s] = bot;
        looks[s] = if (bot) net.none else shared.characters.normalize(look);
        outfits[s] = colors;
        if (tennis.hosted and !bot) rackets[s] = net.Racket.styleOf(raw);
    }

    const n = @min(r.u8v(), net.max_parked);
    if (tennis.hosted and r.ok) tennis.setRackets(rackets);
    var got: usize = 0;

    for (0..n) |_| {
        const d = net.Ride.read(r);

        if (!r.ok) break;

        if (!d.valid()) continue;

        parked[got] = d;
        got += 1;
    }

    parked_count = got;
    parked_fresh = true;
}

fn retryBlocked() void {
    if (status == .timeout) begin(ask);

    if (profile.state == .failed) profile.retry();

    if (leaderboard.state == .failed) leaderboard.fetch(leaderboard.sort, true);
}

pub fn pump() void {
    if (fd == no_sock) return;

    if (netblock.cameBack()) retryBlocked();

    var count: u32 = 0;

    while (count < 256) : (count += 1) {
        var buf: [net.max_packet]u8 = undefined;
        const n = recvBytes(&buf);

        if (n <= 0) break;

        var r: net.Reader = .{ .data = buf[0..@intCast(n)] };
        const h = r.header() orelse continue;

        if (profile.claim(h.kind, r) or leaderboard.claim(h.kind, r)) continue;

        switch (h.kind) {
            .joined => onJoined(&r, h),
            .reject => onReject(&r),
            .challenge => onChallenge(&r),
            .snapshot => onSnapshot(&r, h),
            .roster => onRoster(&r, h),
            .race_state => onRaceState(&r, h),
            .race_roster => if (h.token == token and status == .joined) raceonline.onRoster(shared.raceroom.Roster.read(&r)),
            .drone_state => if (h.token == token and status == .joined) {
                heard();
                droneonline.onState(&r, now());
            },
            .jet_state => if (jet_room and h.code == code and h.token == token and status == .joined) {
                heard();
                jetonline.onState(&r, now());
            },
            else => {},
        }
    }

    const t = now();

    profile.tick();
    leaderboard.tick();

    if (status == .waiting) {
        if (t - first_ask > give_up) {
            status = .timeout;
        } else if (t - asked_at > resend_every) {
            sendAsk();
        }
    }

    if (status == .joined and !in_match and t - keep_at > 0.5) {
        keep_at = t;
        sendInput(.{ .time = ms(), .flags = net.InFlag.loading });
    }
}

pub fn droneSend(in: shared.droneroom.Input) void {
    if (status != .joined) return;

    var w: net.Writer = .{};

    w.start(.{ .kind = .drone_input, .code = code, .token = token });
    in.write(&w);
    sendBytes(w.bytes());
}

pub fn jetSend(in: shared.jetroom.Input) void {
    if (!jet_room or status != .joined) return;

    var w: net.Writer = .{};

    w.start(.{ .kind = .jet_input, .code = code, .token = token });
    in.write(&w);
    sendBytes(w.bytes());
}

fn sendInput(in: net.Input) void {
    var w: net.Writer = .{};

    w.start(.{ .kind = .input, .code = code, .token = token });
    in.write(&w);
    sendBytes(w.bytes());
}

fn serverNow() f64 {
    return (now() - epoch) * 1000 + offset;
}

fn renderTime() u32 {
    return @intFromFloat(@max(0, interp.playback orelse (serverNow() - interp.ms)));
}

pub fn hit(index: usize, amount: f32, at: Vec3, head: bool, splash: bool) void {
    queueHit(index, amount, at, head, splash, false);
}

pub fn hullHit(index: usize, amount: f32, at: Vec3) void {
    queueHit(index, amount, at, false, false, true);
}

fn queueHit(index: usize, amount: f32, at: Vec3, head: bool, splash: bool, hull: bool) void {
    if (index >= net.max_slots or amount <= 0) return;
    if (survival_live and index < shared.survival.crew_slots) return;

    const target: u8 = @intCast(index);

    marked_at[index] = now();

    const paired = hull and amount == shared.carguns.paired_damage;
    if (paired and claim_count + 1 >= claims.len) {
        for (claims[0..claim_count]) |*cl| {
            if (cl.sent != 0 or !cl.hit.hull or cl.hit.target != target or cl.hit.amount != shared.carguns.paired_damage) continue;
            if (cl.hit.shot != game_mod.hit_shot or cl.hit.soft != game_mod.hit_soft or cl.hit.view != renderTime()) continue;
            cl.hit.amount += amount;
            return;
        }
    }

    if (claim_count > 0 and !paired) {
        const last = &claims[claim_count - 1];
        const missile = hull and (last.hit.amount == shared.carguns.paired_damage or last.hit.amount == shared.carguns.damage);

        if (!missile and last.sent == 0 and last.hit.target == target and last.hit.hull == hull and last.hit.splash == splash and last.hit.shot == game_mod.hit_shot and last.hit.soft == game_mod.hit_soft) {
            last.hit.amount += amount;
            last.hit.head = last.hit.head or head;

            return;
        }
    }

    if (claim_count == claims.len) {
        std.mem.copyForwards(Claim, claims[0 .. claims.len - 1], claims[1..]);
        claim_count -= 1;
    }

    claims[claim_count] = .{ .hit = .{ .id = next_hit, .target = target, .amount = amount, .at = at, .head = head, .splash = splash, .hull = hull, .view = renderTime(), .soft = game_mod.hit_soft, .shot = game_mod.hit_shot } };
    claim_count += 1;
    next_hit +%= 1;
}

fn shotOf(kind: game_mod.ProjectileKind) u8 {
    return switch (kind) {
        .grenade => net.Shot.grenade,
        .fireball => net.Shot.fireball,
        else => net.Shot.rocket,
    };
}

fn kindOf(what: u8) game_mod.ProjectileKind {
    return switch (what) {
        net.Shot.grenade => .grenade,
        net.Shot.fireball => .fireball,
        else => .rocket,
    };
}

fn queue(e: net.Event) void {
    if (status != .joined) return;

    var ev = e;

    ev.seq = next_event;
    next_event +%= 1;

    if (outbox_count == outbox.len) {
        const discard: usize = if (outbox[0].pair_start) 2 else 1;
        outbox_count -= discard;
        std.mem.copyForwards(Outgoing, outbox[0..outbox_count], outbox[discard..]);
    }

    outbox[outbox_count] = .{ .ev = ev };
    outbox_count += 1;
}

pub fn roomForPair() bool {
    return status == .joined and outbox_count + 2 <= outbox.len;
}

pub fn groupPair() void {
    std.debug.assert(outbox_count >= 2);
    outbox[outbox_count - 2].pair_start = true;
}

fn writeEvents(in: *net.Input) bool {
    var available = @min(outbox_count, net.max_out_events - in.event_count);
    if (available > 0 and outbox[available - 1].pair_start) available -= 1;
    var keep: usize = 0;
    var pending = false;
    for (outbox[0..outbox_count], 0..) |*o, i| {
        if (i < available) {
            in.events[in.event_count] = o.ev;
            in.event_count += 1;
            o.sent += 1;
        } else if (o.pair_start and o.sent == 0) pending = true;
        if (o.sent < event_repeats) {
            outbox[keep] = o.*;
            keep += 1;
        }
    }
    outbox_count = keep;
    return pending;
}

pub fn groundSalvo(target: shared.guided.Target, pos: Vec3, vel: Vec3) void {
    const ship = target == .ship;
    queue(.{ .kind = .salvo, .what = @backingInt(if (ship) shared.guided.Kind.surface else shared.guided.Kind.air), .id = if (ship) target.ship else target.jet, .pos = pos, .vel = vel, .radius = shared.carguns.ground_event });
}

pub fn airSalvo(id: u16, pos: Vec3, vel: Vec3, ordinal: u8) void {
    if (ordinal >= shared.carguns.air_count) return;
    queue(.{ .kind = .salvo, .what = @backingInt(shared.guided.Kind.air), .id = id, .pos = pos, .vel = vel, .radius = @floatFromInt(ordinal + 1) });
}

pub fn salvo(what: u8, target: u16, pos: Vec3, vel: Vec3) void {
    queue(.{ .kind = .salvo, .what = what, .id = target, .pos = pos, .vel = vel });
}

pub fn fire(p: game_mod.Projectile) void {
    queue(.{ .kind = .fire, .id = p.net_id, .what = shotOf(p.kind), .pos = p.pos, .vel = p.vel, .radius = p.splash, .gravity = p.gravity, .life = p.life, .damage = p.damage, .knockback = p.knockback });
}

pub fn boom(p: game_mod.Projectile, at: Vec3) void {
    queue(.{ .kind = .boom, .id = p.net_id, .what = shotOf(p.kind), .pos = at, .radius = p.splash, .damage = p.damage, .knockback = p.knockback });
}

fn seenTime() u32 {
    return if (have_offset) @intFromFloat(@max(1, serverNow())) else 0;
}

pub fn press(touched: bool) void {
    queue(.{ .kind = .swing, .what = @intFromBool(touched), .at = seenTime() });
    send_at = 0;
}

pub fn claim(p: parry.Claim) void {
    queue(.{
        .kind = .claim,
        .id = p.id,
        .what = shotOf(p.before.kind),
        .pos = p.before.pos,
        .vel = p.after.vel,
        .at = seenTime(),
        .age_ms = @intFromFloat(@min(60000, p.age * 1000)),
        .yaw = p.yaw,
        .pitch = p.pitch,
        .from = p.from,
        .old = p.old,
    });
    send_at = 0;
}

fn projectile(e: net.Event) game_mod.Projectile {
    return .{
        .kind = kindOf(e.what),
        .pos = e.pos,
        .vel = e.vel,
        .life = @max(0.1, e.life),
        .damage = e.damage,
        .splash = e.radius,
        .knockback = e.knockback,
        .gravity = e.gravity,
        .heading = e.vel.normalize(),
        .owner = e.slot,
        .net_id = e.id,
        .rally = e.rally,
        .lived = e.lived,
    };
}

fn deliver(g: *Game) void {
    for (inbox[0..inbox_count]) |e| {
        const kind = kindOf(e.what);

        switch (e.kind) {
            .salvo => battleonline.receive(g, e),
            .fire => g.remoteFire(projectile(e), e.ticks),
            .back => parry.returned(g, projectile(e), e.from, e.old, e.ticks),
            .block => parry.deflects(g, e.slot, e.from, if (e.what == @backingInt(shared.parry.Kind.melee)) .melee else .bullet, e.pos, e.rally != 0),
            .deny => parry.denied(g, e.slot, e.id),
            .boom => if (!parry.holds(g, e.slot, e.id, e.pos)) g.remoteBoom(e.slot, e.id, kind, e.pos, e.radius, e.damage, e.knockback),
            else => {},
        }
    }

    inbox_count = 0;
}

fn rideOf(e: net.Ent) ?net.Ride {
    if (e.flags & net.EntFlag.riding == 0 or !e.ride.valid()) return null;

    return e.ride;
}

fn blendRide(a: ?net.Ride, z: ?net.Ride, k: f32) ?net.Ride {
    const to = z orelse return a;
    const from = a orelse return to;

    if (from.kind != to.kind or from.index != to.index or from.pos.distance(to.pos) > 40) return to;

    var out = to;

    out.pos = from.pos.lerp(to.pos, k);
    out.yaw = lerpAngle(from.yaw, to.yaw, k);
    out.pitch = lerpAngle(from.pitch, to.pitch, k);
    out.roll = lerpAngle(from.roll, to.roll, k);
    out.speed = from.speed + (to.speed - from.speed) * k;
    out.steer = from.steer + (to.steer - from.steer) * k;
    out.gun = from.gun + (to.gun - from.gun) * k;

    return out;
}

fn applyRide(g: *Game, d: net.Ride, first: ?net.Ride, last: ?net.Ride, k: f32, dt: f32) void {
    switch (d.kind) {
        net.RideKind.ground => {
            if (d.index >= g.vehicles.len or driving.drives(d.index)) return;

            const v = &g.vehicles[d.index];

            if (d.flags & net.RideFlag.wrecked != 0) {
                if (v.alive()) driving.wreckRemote(g, d.index);

                return;
            }

            if (v.wreck > 1e8 and !battle.online()) return;

            if (!v.alive()) {
                v.wreck = 0;
                v.hp = v.spec().hp;
            }

            const fell = if (v.grounded or !v.remote) 0 else -v.vy;
            const rate = if (dt > 0 and v.remote) std.math.clamp((d.pos.y - v.pos.y) / dt, -30, 30) else 0;

            v.remote = true;
            v.pos = d.pos;
            v.prev = d.pos;
            v.yaw = d.yaw;
            v.pitch = d.pitch;
            v.roll = if (v.twoWheeled()) 0 else d.roll;
            v.lean = if (v.twoWheeled()) d.roll else 0;
            v.wheelie = if (v.twoWheeled()) d.gun else 0;
            v.speed = d.speed;
            v.side = 0;
            v.steer = d.steer;
            v.occupied = d.flags & net.RideFlag.occupied != 0;
            v.boosting = d.flags & net.RideFlag.boosting != 0;
            if (battle.active()) v.rush.tier = if (v.boosting and d.drives()) @fromBackingInt(1 + ((d.flags & net.RideFlag.seat_bits) >> 5)) else .off;
            v.grounded = d.flags & net.RideFlag.grounded != 0;
            driving.honking[d.index] = d.flags & net.RideFlag.horn != 0;
            v.vy = if (v.grounded) 0 else v.vy + (rate - v.vy) * 0.4;
            if (battle.online() and !v.twoWheeled()) {
                // Blend angles, never the packed byte (which wraps at half travel).
                const end = last orelse first orelse d;
                const start = first orelse end;
                const from = if (start.kind == end.kind and start.index == end.index and start.pos.distance(end.pos) <= 40) start.folds() else end.folds();
                const to = end.folds();
                shared.vehicle.mimicMarine(v, std.math.lerp(from[0], to[0], k), std.math.lerp(from[1], to[1], k), dt);
            } else if (battle.online()) shared.vehicle.amphibious.follow(v, dt);
            const road_spin = d.speed * dt / @max(v.spec().wheel, 0.1);
            v.spin += shared.vehicle.amphibious.spinStep(v, road_spin, dt);
            shared.vehicle.mimic(v, fell, dt);
            ground_was[d.index] = true;
        },
        net.RideKind.ship, net.RideKind.truck => battleonline.applySpecial(d),
        net.RideKind.air, net.RideKind.fighter => {
            if (d.index >= air.crafts.len or air.seat == d.index) return;

            const a = &air.crafts[d.index];
            if (d.kind == net.RideKind.fighter and battle.online() and (!a.active or a.kind != d.model)) {
                air.fetch(d.model);
                air.stand(d.index, d.model, d.pos.x, d.pos.z, d.yaw);
            }

            if (!a.active) return;

            if (d.flags & net.RideFlag.wrecked != 0) {
                if (a.alive()) air.wreckRemote(g, d.index);

                return;
            }

            if (a.hp <= 0) {
                a.hp = a.spec().hp;
                a.wreck = 0;
            }

            a.remote = true;
            a.pos = d.pos;
            a.prev = d.pos;
            a.yaw = d.yaw;
            a.pitch = d.pitch;
            a.roll = d.roll;
            a.speed = d.speed;
            a.vel = math.lookDir(d.yaw, d.pitch).scale(d.speed);
            a.lift = d.steer;
            a.throttle = math.clamp01(d.gun * 2);
            a.grounded = d.flags & net.RideFlag.grounded != 0;
            air_was[d.index] = true;
        },
        else => {},
    }
}

fn applyParked(g: *Game) void {
    if (!parked_fresh) return;

    parked_fresh = false;

    for (parked[0..parked_count]) |d| {
        if (d.kind == last_ride.kind and d.index == last_ride.index and now() - left_at < settle_after_exit * 2) continue;

        switch (d.kind) {
            net.RideKind.ground => {
                if (d.index >= g.vehicles.len or driving.seat == d.index) continue;

                const v = &g.vehicles[d.index];

                if (v.remote or !v.alive()) continue;

                if (v.pos.distance(d.pos) < 1 and @abs(lerpAngle(v.yaw, d.yaw, 1) - v.yaw) < 0.2) continue;

                v.pos = d.pos;
                v.prev = d.pos;
                v.yaw = d.yaw;
                v.pitch = d.pitch;
                v.roll = if (v.twoWheeled()) 0 else d.roll;
                v.lean = if (v.twoWheeled()) d.roll else 0;
                v.wheelie = 0;
                if (battle.online() and !v.twoWheeled()) {
                    const axles = d.folds();
                    shared.vehicle.mimicMarine(v, axles[0], axles[1], shared.movement.dt);
                } else if (battle.online()) shared.vehicle.amphibious.follow(v, shared.movement.dt);
                v.speed = 0;
                v.side = 0;
                v.vy = 0;
            },
            net.RideKind.air => {
                if (d.index >= air.crafts.len or air.seat == d.index) continue;

                const a = &air.crafts[d.index];

                if (a.remote or !a.alive()) continue;

                if (a.pos.distance(d.pos) < 1) continue;

                a.pos = d.pos;
                a.prev = d.pos;
                a.yaw = d.yaw;
                a.pitch = d.pitch;
                a.roll = d.roll;
                a.speed = 0;
                a.vel = .{};
                a.grounded = d.flags & net.RideFlag.grounded != 0;
            },
            else => {},
        }
    }
}

fn releaseRides(g: *Game) void {
    for (&g.vehicles, 0..) |*v, i| {
        if (i >= ground_was.len) break;

        if (v.remote and !ground_was[i] and !driving.drives(i)) {
            v.remote = false;
            v.occupied = false;
            driving.honking[i] = false;
            v.speed = 0;
            v.side = 0;
            v.vy = 0;
        }
    }

    for (&air.crafts, 0..) |*a, i| {
        if (i >= air_was.len) break;

        if (a.remote and !air_was[i]) {
            a.remote = false;

            if (a.grounded) {
                a.speed = 0;
                a.vel = .{};
            }
        }
    }
}

fn ownRide(g: *Game) net.Ride {
    var d: net.Ride = .{};

    if (driving.seat) |i| {
        d = groundRide(g, i);

        if (driving.place == 0 or g.vehicles[i].remote) d.flags |= net.RideFlag.occupied;

        if (driving.drives(i) and driving.honking[i]) d.flags |= net.RideFlag.horn;

        d.sitIn(driving.place);
        // Drivers have no passenger index. Use its two bits for the four
        // active tiers while keeping the boosting flag and packet size.
        const tier = g.vehicles[i].rush.tier;
        if (battle.active() and driving.place == 0 and tier != .off) d.flags |= (@backingInt(tier) - 1) << 5;
    } else if (air.seat) |i| {
        d = airRide(i);
        d.flags |= net.RideFlag.occupied;
        if (battle.online()) {
            d.kind = net.RideKind.fighter;
            d.model = air.crafts[i].kind;
        }
    } else if (battle.online()) {
        return battleonline.special();
    } else if (last_ride.kind != net.RideKind.none and now() - left_at < settle_after_exit and !stolen(g, last_ride)) {
        d = if (last_ride.kind == net.RideKind.ground) groundRide(g, last_ride.index) else airRide(last_ride.index);
    }

    if (!battle.online() and d.kind != net.RideKind.none and d.carriesCar() and (driving.seat != null or air.seat != null)) {
        last_ride = d;
        left_at = now();
    }

    return d;
}

fn stolen(g: *Game, d: net.Ride) bool {
    if (d.kind != net.RideKind.ground or d.index >= g.vehicles.len) return false;

    return g.vehicles[d.index].remote;
}

fn groundRide(g: *Game, i: usize) net.Ride {
    if (i >= g.vehicles.len or i >= net.max_ground) return .{};

    const v = g.vehicles[i];
    var d: net.Ride = .{ .kind = net.RideKind.ground, .index = @intCast(i), .pos = v.pos, .yaw = v.yaw, .pitch = v.pitch, .roll = v.roll + v.lean, .speed = v.speed, .steer = v.steer, .gun = v.wheelie };

    if (battle.online() and !v.twoWheeled()) d.setFolds(v.marine.front, v.marine.rear);
    if (v.grounded) d.flags |= net.RideFlag.grounded;
    if (v.boosting) d.flags |= net.RideFlag.boosting;
    if (!v.alive()) d.flags |= net.RideFlag.wrecked;

    return d;
}

fn airRide(i: usize) net.Ride {
    if (i >= air.crafts.len or i >= net.max_air) return .{};

    const a = air.crafts[i];
    var d: net.Ride = .{ .kind = net.RideKind.air, .index = @intCast(i), .pos = a.pos, .yaw = a.yaw, .pitch = a.pitch, .roll = a.roll, .speed = a.speed, .steer = a.lift, .gun = a.throttle * 0.5 };

    if (a.grounded) d.flags |= net.RideFlag.grounded;
    if (!a.alive()) d.flags |= net.RideFlag.wrecked;

    return d;
}

fn findEnt(s: *const net.Snapshot, which: u8) ?net.Ent {
    for (s.ents[0..s.count]) |e| {
        if (e.slot == which) return e;
    }

    return null;
}

fn newest() ?*const net.Snapshot {
    if (local and !active) return &local_board;

    if (snap_count == 0) return null;

    return &snaps[(snap_head + ring - 1) % ring];
}

fn bracket(t: f64) struct { a: *const net.Snapshot, b: *const net.Snapshot, k: f32 } {
    const last = newest().?;
    var first = last;
    var i: usize = 0;

    while (i + 1 < snap_count) : (i += 1) {
        const older = &snaps[(snap_head + ring * 2 - 2 - i) % ring];
        const newer_s = &snaps[(snap_head + ring * 2 - 1 - i) % ring];
        const ta: f64 = @floatFromInt(older.time);
        const tb: f64 = @floatFromInt(newer_s.time);

        if (ta <= t and t <= tb) return .{ .a = older, .b = newer_s, .k = @floatCast((t - ta) / @max(1, tb - ta)) };
        first = older;
    }

    const edge = if (t < @as(f64, @floatFromInt(first.time))) first else last;
    return .{ .a = edge, .b = edge, .k = 0 };
}

fn lerpAngle(a: f32, b: f32, k: f32) f32 {
    const tau = std.math.pi * 2;
    const d = @mod(b - a + std.math.pi, tau) - std.math.pi;

    return a + d * k;
}

pub fn slotName(i: usize) []const u8 {
    return net.nameSlice(&names[i]);
}

pub fn slotBot(i: usize) bool {
    return is_bot[i];
}

fn feedName(who: u8) [net.name_len]u8 {
    return if (who == slot) net.nameOf("You") else names[who];
}

fn feedKill(killer: u8, victim: u8) void {
    var k: Kill = .{ .killer = @splat(0), .victim = feedName(victim), .mine = killer == slot or victim == slot, .life = 5 };

    if (killer < net.max_slots and killer != victim) k.killer = feedName(killer);

    if (kill_count == kills.len) {
        std.mem.copyForwards(Kill, kills[0 .. kills.len - 1], kills[1..]);
        kill_count -= 1;
    }

    kills[kill_count] = k;
    kill_count += 1;
}

fn faceSpawn(g: *Game, pos: Vec3) void {
    for (shared.world.spawns, 0..) |at, i| {
        if (at.distance(pos) < 1 and i < shared.world.spawn_yaws.len) g.yaw = Game.openView(g.player.eye(), shared.world.spawn_yaws[i]);
    }
}

fn applySelf(g: *Game, me: net.Ent, latest: *const net.Snapshot) void {
    if (!my_known) {
        if (survival_live and g.dead > 0 and me.flags & net.EntFlag.alive != 0) g.respawn();
        my_known = true;
        my_deaths = me.deaths;
        my_warp = me.warp;

        points.land(me.pos);

        if (!battle.online() and me.pos.distance(g.player.pos) > 3) {
            g.player.pos = me.pos;
            g.prev_pos = me.pos;
            g.player.vel = .{};
            g.resetTraversal();
            faceSpawn(g, me.pos);
        }
    }

    if (me.warp != my_warp) {
        my_warp = me.warp;
        g.player.pos = me.pos;
        g.prev_pos = me.pos;
        g.player.vel = .{};
        g.resetTraversal();
        points.land(me.pos);

        if (points.playing(g) and points.m.state.phase == .prepare) g.yaw = points.facing(me.pos);
    }

    g.kills = me.kills;

    if (survival_live) {
        const level = survival.levelAt(crewKills(latest));
        if (!sniper_only and survival_level != 0 and level > survival_level) g.arsenal.grenades = @max(g.arsenal.grenades, 2);
        survival_level = level;
    }

    if (me.deaths != my_deaths or (survival_live and me.flags & net.EntFlag.alive == 0 and g.dead <= 0)) {
        my_deaths = me.deaths;
        feedKill(me.attacker, slot);

        if (g.dead <= 0) {
            g.hp = 0;
            if (survival_live) {
                driving.exit(g);
                air.exit(g);
            }
            g.dead = if (points.playing(g)) points.wait() else net.respawn_s;
            g.banner = g.dead;
            g.banner_kind = .erased;
            haptics.play(.death, 1);
        }

        if (battle.online()) {
            const replay = @import("killcam.zig").fell(g, me.attacker);
            battleonline.down(g);
            if (replay) {
                battle.state.picking = false;
                battle.state.go = false;
            }
        }

        return;
    }

    points.wake(g, me.flags & net.EntFlag.alive != 0);

    if (me.flags & net.EntFlag.alive == 0 or g.dead > 0) return;

    const hp: f32 = @floatFromInt(me.hp);

    if (hp < g.hp - 0.5) {
        var from = g.player.center().add(math.flatDir(g.yaw).scale(5));

        if (me.attacker < net.max_slots) {
            if (findEnt(latest, me.attacker)) |a| from = a.pos.add(.{ .y = 1.4 });
        }

        const to = from.sub(g.player.center());
        const amount = g.hp - hp;

        g.since_hurt = 0;
        g.hurt_flash = 0.45;
        g.hurt_dir = std.math.atan2(to.x, to.z) - g.yaw;
        haptics.hurt(amount, haptics.bearing(to.x, to.z, g.yaw));
    }

    g.hp = hp;
}

fn applyOthers(g: *Game, dt: f32) void {
    const latest = newest() orelse return;
    const span = bracket(@as(f64, @floatFromInt(renderTime())));

    ground_was = @splat(false);
    air_was = @splat(false);

    for (&g.bots.items, 0..) |*b, i| {
        const s: u8 = @intCast(i);

        b.riding = false;
        b.seat = null;
        b.place = 0;

        if (s == slot or s >= net.max_slots) {
            b.active = false;

            continue;
        }

        const now_e = findEnt(latest, s) orelse {
            b.active = false;
            known[i] = false;

            continue;
        };
        const a = findEnt(span.a, s) orelse now_e;
        const z = findEnt(span.b, s) orelse a;
        var pos = a.pos.lerp(z.pos, span.k);
        const jetpack = a.flags & net.EntFlag.jetpack != 0;
        const flight = jetpack and z.flags & net.EntFlag.jetpack != 0 and a.warp == z.warp;
        const seconds = @as(f32, @floatFromInt(span.b.time - span.a.time)) / 1000;
        const have_flight_velocity = span.a.flight_velocity and span.b.flight_velocity;
        if (flight and have_flight_velocity and seconds > 0 and seconds <= 0.12) {
            pos.y = net.flightHeight(a.pos.y, z.pos.y, a.vel.y, z.vel.y, seconds, span.k);
        } else if ((jetpack or z.flags & net.EntFlag.jetpack != 0) and a.warp != z.warp) {
            pos = if (span.k < 1) a.pos else z.pos;
        }

        if (blendRide(rideOf(a), rideOf(z), span.k)) |d| {
            if (d.carriesCar()) applyRide(g, d, rideOf(a), rideOf(z), span.k, dt);

            if ((d.drives() or d.seat() > 0) and d.flags & net.RideFlag.wrecked == 0) {
                b.riding = true;
                b.place = d.seat();

                if (d.kind == net.RideKind.ground) b.seat = d.index;
            }
        }

        if (!known[i]) {
            known[i] = true;
            seen_shots[i] = now_e.shots;
            seen_deaths[i] = now_e.deaths;
            near_shots[i] = now_e.shots;
            seen_swing[i] = now_e.flags & net.EntFlag.swing != 0;
            seen_health[i] = .{};
            b.* = .{ .remote = true, .active = true, .anim = @floatFromInt(i) };
        }

        if (now_e.shots != near_shots[i]) {
            near_shots[i] = now_e.shots;
            parry.shotAt(g, s, now_e.pos.add(.{ .y = if (now_e.flags & net.EntFlag.low != 0) shared.movement.low_eye else shared.movement.eye_height }), math.lookDir(now_e.yaw, now_e.pitch), now_e.weapon);
        }

        const swing = now_e.flags & net.EntFlag.swing != 0;

        if (swing != seen_swing[i]) {
            seen_swing[i] = swing;
            parry.swung(g, s);
        }

        if (seen_health[i].update(now_e.hp, now_e.attacker, slot)) {
            if (now() - marked_at[i] > marked_for) {
                g.confirmHit();
                b.flash = 0.12;
            }
        }

        if (now_e.deaths != seen_deaths[i]) {
            seen_deaths[i] = now_e.deaths;
            feedKill(now_e.attacker, s);

            if (now_e.attacker == slot) {
                g.feed.spawn(.{ .kind = .eliminated, .name = names[s], .life = game_mod.eliminated_life });
                g.confirmKill();
            }
        }

        b.active = true;
        b.remote = true;
        const limp = b.dead >= 0 and !b.riding and a.flags & net.EntFlag.alive == 0;

        if (!limp) {
            b.body.pos = pos;
            b.prev = pos;
            b.body.vel = .{ .x = a.vel.x + (z.vel.x - a.vel.x) * span.k, .z = a.vel.z + (z.vel.z - a.vel.z) * span.k };
        }

        if (limp) {} else if (flight and have_flight_velocity) {
            b.body.vel.y = std.math.lerp(a.vel.y, z.vel.y, span.k);
        } else if (flight and seconds > 0) {
            b.body.vel.y = std.math.clamp((z.pos.y - a.pos.y) / seconds, -32, 32);
        }
        if (!limp) b.body.grounded = a.flags & net.EntFlag.grounded != 0;

        b.body.jetpack = jetpack and !b.riding and !limp;
        b.body.low = a.flags & net.EntFlag.low != 0 and !b.riding;
        b.body.slide = b.body.low and a.flags & net.EntFlag.slide != 0;
        b.human = a.flags & net.EntFlag.bot == 0;
        b.seen = if (a.flags & net.EntFlag.aiming != 0) 1 else 0;
        b.attacker = if (now_e.attacker == slot) game_mod.you else now_e.attacker;
        const robot = if (survival_live and !b.human) shared.robots.slotKind(i) else null;

        b.look = if (robot) |kind| shared.robots.lookOf(kind) else looks[i];
        b.charging = robot != null and !b.body.low and a.flags & net.EntFlag.slide != 0 and a.flags & net.EntFlag.alive != 0;

        b.colors = outfits[i];
        b.yaw = lerpAngle(a.yaw, z.yaw, span.k);
        b.pitch = a.pitch + (z.pitch - a.pitch) * span.k;
        b.weapon = if (a.weapon < shared.weapons.specs.len) a.weapon else 0;
        b.hp = @floatFromInt(a.hp);
        b.max_hp = if (robot) |kind| 100 * shared.robots.health(kind, survival.levelAt(crewKills(latest))) else 100;
        b.anim += dt;
        b.flash = @max(0, b.flash - dt);
        b.wind(dt);
        b.shot = @max(0, b.shot - dt);

        if (a.flags & net.EntFlag.alive == 0) {
            b.dead = if (b.dead < 0) 0 else @min(3.5, b.dead + dt);
        } else {
            if (b.dead >= 0) b.anim = 0;

            b.dead = -1;
        }

        if (a.shots != seen_shots[i]) {
            seen_shots[i] = a.shots;

            if (b.dead < 0 and !(battle.online() and b.riding)) {
                const aim = math.lookDir(b.yaw, b.pitch);
                const eye = b.body.eye();
                const muzzle = eye.add(aim.scale(0.6)).add(.{ .y = -0.15 });
                const spec = shared.weapons.specs[b.weapon];
                const span_max: f32 = if (energy.of(b.weapon) != null) @min(120, spec.range) else 120;
                const wall = shared.movement.raycast(shared.world.pieces, muzzle, aim, span_max);
                const reach = if (wall) |w| w.t else span_max;

                b.shot = 0.12;

                g.tracers.spawn(.{ .from = muzzle, .to = muzzle.add(aim.scale(reach)), .life = energy.shotLife(b.weapon, 0.07, reach), .gun = b.weapon });

                if (spec.fire == .hitscan) if (wall) |w| g.land(muzzle.add(aim.scale(reach)), w, aim, b.weapon, 1.2, reach);

                if (spec.blast > 0) if (g.landsAt(i, muzzle, aim, reach, wall != null)) |t| g.laserVisual(i, b.weapon, muzzle.add(aim.scale(@max(0, t - 0.2))), muzzle);
            }
        }
    }

    releaseRides(g);
    applyParked(g);
}

pub fn frame(g: *Game, dt: f32) void {
    if (!active) {
        if (local) localTick(dt);

        return;
    }

    in_match = true;
    pump();

    const t = now();
    const elapsed = if (prev_frame > 0) t - prev_frame else dt;

    if (awayBetween(prev_frame, t)) {
        last_recv = t;
        lost = status != .joined or (race_room and t - prev_frame > shared.raceroom.human_ghost - 0.25);
        lost_since = 0;
        interp.reset();
        resume_until = t + resume_window;
        send_at = 0;
    }

    prev_frame = t;
    resuming = t < resume_until;

    for (kills[0..kill_count]) |*k| k.life -= dt;

    while (kill_count > 0 and kills[0].life <= 0) {
        std.mem.copyForwards(Kill, kills[0 .. kill_count - 1], kills[1..kill_count]);
        kill_count -= 1;
    }

    if (status == .joined and (seat_gone or t - last_recv > lost_after)) lost = true;

    if (!lost) lost_since = 0 else if (lost_since == 0) lost_since = t;

    if (lost) {
        reconnect(g, t, dt);

        for (&g.bots.items) |*b| {
            if (b.remote) b.active = false;
        }

        return;
    }

    if (status != .joined) return;

    if (race_room) {
        takeCar(g);

        return raceonline.frame(g, dt);
    }

    if (drone_room) return droneonline.frame(g, dt);
    if (jet_room) return jetonline.frame(g, dt);

    if (battle.online() and (round_fresh or !battle.state.live)) {
        round_fresh = false;
        battleonline.start(g);
    }

    if (round_fresh) {
        round_fresh = false;
        driving.exit(g);
        air.exit(g);
        g.respawn();
        g.kills = 0;

        if (newest()) |latest| {
            if (findEnt(latest, slot)) |me| {
                g.player.pos = me.pos;
                g.prev_pos = me.pos;
                faceSpawn(g, me.pos);
            }
        }
    }

    if (newest()) |latest| {
        if (!swordmode.hosted) if (findEnt(latest, slot)) |me| applySelf(g, me, latest);
    }

    deliver(g);

    if (newest()) |latest| {
        const server_ms = serverNow();
        interp.step(elapsed, server_ms - @as(f64, @floatFromInt(latest.time)));
        interp.advanceView(elapsed, server_ms - interp.ms);
    }

    applyOthers(g, dt);
    if (battle.online()) battleonline.frame(g, dt, newest(), ownRide(g));
    points.pass(g, dt);
    if (newest()) |latest| tennis.sync(g, latest, dt);
    if (newest()) |latest| swordmode.sync(g, latest);

    if (t - send_at < send_every) return;

    send_at = t;

    var in: net.Input = .{
        .time = ms(),
        .view = renderTime(),
        .seen = seenTime(),
        .pos = g.player.pos,
        .vel = g.player.vel,
        .yaw = g.yaw,
        .pitch = g.pitch,
        .weapon = g.arsenal.current().weapon,
        .shots = g.shots,
    };

    if (g.dead <= 0) in.flags |= net.InFlag.alive;
    if (g.ads > 0.5) in.flags |= net.InFlag.aiming;
    if (g.player.grounded) in.flags |= net.InFlag.grounded;
    if (g.player.low and g.stoop > 0.2) in.flags |= net.InFlag.low;
    if (g.player.low and g.player.slide) in.flags |= net.InFlag.slide;

    in.look = shared.characters.normalize(settings.character);
    in.colors = settings.outfit();
    if (tennis.hosted) in.weapon = net.Racket.offer(settings.badminton_racket);
    in.badminton = tennis.net_press;
    if (swordmode.hosted) in.sword = swordmode.net_keys;

    in.ride = ownRide(g);
    if (battle.online()) {
        if (battleonline.wrecked) in.flags |= net.InFlag.wrecked;
        if (battle.picking() or battle.holding()) in.flags |= net.InFlag.loading;
    }
    if (g.canJetpack() and in.ride.kind == net.RideKind.none) {
        if (g.player.jetpack) in.flags |= net.InFlag.jetpack;
    }

    const pending_pair = writeEvents(&in);

    for (claims[0..claim_count]) |*cl| {
        if (pending_pair and cl.sent == 0 and cl.hit.hull and (cl.hit.amount == shared.carguns.paired_damage or cl.hit.amount == shared.carguns.damage)) break;
        if (in.hit_count >= net.max_hits) break;

        in.hits[in.hit_count] = cl.hit;
        in.hit_count += 1;
        cl.sent +|= 1;
    }

    sendInput(in);
}

fn takeCar(g: *Game) void {
    const car = held_car orelse return;

    held_car = null;

    if (!g.racing or car.place > 0 or car.fight.out or car.flags & shared.raceroom.CarFlag.watching != 0) return;

    const track = &shared.race.route.track;
    const at = track.locate(car.motion.pos);
    const v = &g.vehicles[shared.race.player_slot];
    const nitro = v.nitro;

    v.* = shared.vehicle.spawn(car.kind, car.motion.pos, track.yawAt(at.index));
    v.occupied = true;
    v.racing = true;
    v.nitro = nitro;
    shared.vehicle.settle(v, shared.world.pieces);
    v.prev = v.pos;
    v.speed = @max(0, car.motion.speed);
    g.race.racers[shared.race.player_slot].hint = at.index;
    g.yaw = v.yaw;
    driving.recenterRace(v.*);
}

fn knock(g: *Game, t: f64, dt: f32) void {
    if (drone_room) return droneonline.frame(g, dt);
    if (jet_room) return jetonline.frame(g, dt);

    if (t - keep_at < knock_every) return;

    keep_at = t;
    sendInput(.{ .time = ms(), .flags = net.InFlag.loading });
}

fn reconnect(g: *Game, t: f64, dt: f32) void {
    const waited = t - lost_since;
    const action = rejoinAction(creator, waited);

    if (action == .give_up) {
        gave_up = true;
        dropped = true;

        return;
    }

    if (status == .waiting) return;

    if (status == .joined) {
        if (holdsSeat(seat_gone, drone_room, waited)) return knock(g, t, dt);

        leave();
    }

    if (t < rejoin_at) return;

    rejoin_at = t + 1;

    if (status == .rejected and loginFailure(reason)) return;

    if (status == .rejected and reason == .no_room and action == .create) {
        create(map);

        return;
    }

    if (status == .rejected and t - first_ask < room_retry) return;

    rejoin(code);
}

const Drive = enum { unset, off, shoot, walk, watch, rocket, nade, cruise };

var drive_mode: Drive = .unset;
var drive_t: f32 = 0;
var placed = false;

fn humanTarget(g: *Game) ?Vec3 {
    const eye = g.player.eye();
    var best: ?Vec3 = null;
    var best_d: f32 = 1e9;

    for (g.bots.items, 0..) |b, i| {
        if (!b.remote or !b.active or b.dead >= 0 or is_bot[i]) continue;

        var at = b.chest();

        if (b.seat) |k| at = g.vehicles[k].center();

        const d = at.distance(eye);

        if (d < best_d) {
            best_d = d;
            best = at;
        }
    }

    return best;
}

fn placeNear(g: *Game) void {
    if (placed) return;

    placed = true;

    var at: ?Vec3 = null;
    var face: f32 = 0;

    if (c.getenv("DF_WATCHCAR")) |t| {
        const i = std.fmt.parseInt(usize, std.mem.sliceTo(t, 0), 10) catch 0;

        if (i < g.vehicles.len) {
            const v = g.vehicles[i];

            at = v.pos.add(v.right().scale(-9)).add(v.forward().scale(-6));
            face = v.yaw;
        }
    }

    if (c.getenv("DF_WATCHAIR")) |t| {
        const kind = std.fmt.parseInt(u8, std.mem.sliceTo(t, 0), 10) catch 0;

        for (air.crafts) |a| {
            if (a.active and a.kind == kind) {
                at = a.pos.add(math.flatDir(a.yaw + 1.3).scale(a.spec().radius + 14));
                face = a.yaw;
            }
        }
    }

    if (c.getenv("DF_WATCHRUNWAY")) |t| {
        const r = shared.terrain.runway;
        const along = std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 30;

        at = .{ .x = r[0] + along, .y = 0, .z = r[1] + 9 };
        face = std.math.pi;
    }

    const p = at orelse return;
    const ground = shared.terrain.height(p.x, p.z);

    g.player = shared.movement.Player.spawn(.{ .x = p.x, .y = @max(p.y, ground) + 0.5, .z = p.z });
    g.prev_pos = g.player.pos;
    g.yaw = face;
}

pub fn drive(g: *Game, controls: *game_mod.Controls) void {
    if (drive_mode == .unset) {
        const env = std.mem.sliceTo(c.getenv("DF_NETTEST") orelse "off", 0);

        drive_mode = std.meta.stringToEnum(Drive, env) orelse .off;
    }

    if (drive_mode == .off or !active or g.dead > 0) return;

    drive_t += rl.GetFrameTime();

    if (drive_mode == .walk) {
        controls.forward = if (@mod(drive_t, 6) < 3) 1 else -1;
        controls.right = @sin(drive_t * 1.3);

        return;
    }

    if (drive_mode == .cruise) {
        if (!placed) {
            placed = true;

            if (driving.seat) |i| {
                const r = shared.terrain.runway;
                const v = &g.vehicles[i];

                v.pos = .{ .x = r[0], .y = shared.terrain.height(r[0], r[1]), .z = r[1] };
                v.yaw = std.math.pi * 0.5;
                shared.vehicle.settle(v, shared.world.pieces);
                g.yaw = v.yaw;
            }
        }

        if (humanTarget(g) == null) return;

        controls.forward = if (@mod(drive_t, 12) < 6) 0.3 else -0.3;

        return;
    }

    if (drive_mode == .watch or drive_mode == .rocket or drive_mode == .nade) {
        placeNear(g);

        if (drive_mode == .rocket) {
            g.gunEquip("Bazooka");
            g.arsenal.held().reserve = 12;
        }

        const seen = humanTarget(g) orelse return;
        const eye = g.player.eye();
        const side = seen.sub(eye).cross(math.up).normalize().scale(12);
        const aim = switch (drive_mode) {
            .rocket => seen.add(side).add(.{ .y = -1.4 }),
            .nade => eye.lerp(seen.add(side), 0.6),
            else => if (c.getenv("DF_WATCHSIDE") != null) seen.lerp(eye.sub(side), 0.5) else seen,
        };
        const to = aim.sub(g.player.eye()).normalize();

        g.yaw = std.math.atan2(to.x, to.z);
        g.pitch = std.math.asin(std.math.clamp(to.y, -1, 1));

        if (drive_mode == .rocket) {
            controls.fire_down = @mod(drive_t, 2.5) < 0.6;
            controls.fire_pressed = controls.fire_down;
        }

        if (drive_mode == .nade) {
            g.pitch += 0.25;
            g.arsenal.grenades = 3;
            controls.grenade = @mod(drive_t, 3) < 0.5;
        }

        return;
    }

    placeNear(g);

    const eye = g.player.eye();
    var best: ?Vec3 = null;
    var best_d: f32 = 1e9;

    for (g.bots.items) |b| {
        if (!b.remote or !b.alive()) continue;

        const d = b.chest().distance(eye);

        if (d < best_d) {
            best_d = d;
            best = b.chest();
        }
    }

    const target = best orelse return;
    const to = target.sub(eye).normalize();

    g.yaw = std.math.atan2(to.x, to.z);
    g.pitch = std.math.asin(std.math.clamp(to.y, -1, 1));
    controls.fire_down = true;
    controls.fire_pressed = @mod(drive_t, 0.2) < 0.1;
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn pingColor() rl.Color {
    if (ping_ms < 90) return ui.green;

    if (ping_ms < 170) return ui.yellow;

    return ui.red;
}

pub fn scoreboardHeld(pad: ?c_int) bool {
    const binds = @import("binds.zig");

    return binds.down(.keys, .scores) or (pad != null and binds.down(.pad, .scores));
}

pub fn teamMode() shared.team.Mode {
    return game_mod.team_mode;
}

const Standing = struct { ally: u8, foe: u8 };

fn standing() Standing {
    const latest = newest() orelse return .{ .ally = 0, .foe = 0 };
    const mine = shared.team.of(slot);

    return .{ .ally = latest.score[mine], .foe = latest.score[1 - mine] };
}

fn teamCells(text: *[112]u8, cells: *[4]kit.Cell, remaining: f64, urgent: bool, blink: bool) []const kit.Cell {
    const sc = standing();
    const ending = clock.phase == .results or remaining <= 0;

    cells[0] = .{ .text = print(text[48..64], "BLUE {d}", .{sc.ally}), .dot = kit.ally, .min = "BLUE 00" };
    cells[1] = .{ .text = clockText(text[96..112], remaining), .min = "00:00", .dot = if (urgent) (if (blink) kit.red else kit.line) else kit.muted, .color = if (urgent) kit.red else if (ending) kit.muted else kit.cream };
    cells[2] = .{ .text = print(text[64..80], "RED {d}", .{sc.foe}), .dot = kit.red, .min = "RED 00" };

    if (tennis.active()) cells[1] = .{ .text = print(text[80..96], "FIRST TO {d}", .{tennis.goal}), .color = kit.muted };

    if (!active) return cells[0..3];

    cells[3] = .{ .text = print(text[24..48], "{d} MS", .{@as(u32, @intFromFloat(@round(ping_ms)))}), .dot = pingColor() };

    return cells[0..4];
}

fn teamStrip(x: f32, y: f32, w: f32, u: f32) void {
    const sc = standing();
    const goal: f32 = @floatFromInt(@max(1, game_mod.winScore()));
    const half = w / 2;
    const h = @max(2, @round(3 * u));
    const left = std.math.clamp(@as(f32, @floatFromInt(sc.ally)) / goal, 0, 1);
    const right = std.math.clamp(@as(f32, @floatFromInt(sc.foe)) / goal, 0, 1);

    kit.fill(.{ .x = x, .y = y, .width = w, .height = h }, kit.slab, 0.9);
    kit.fill(.{ .x = x + half - half * left, .y = y, .width = half * left, .height = h }, kit.ally, 1);
    kit.fill(.{ .x = x + half, .y = y, .width = half * right, .height = h }, kit.red, 1);
    kit.fill(.{ .x = x + half - 1, .y = y, .width = 2, .height = h }, kit.cream, 0.6);
}

fn pointCells(text: *[112]u8, cells: *[4]kit.Cell) []const kit.Cell {
    const shown = @import("pointshud.zig").cells(text, cells);

    if (!active) return shown;

    cells[shown.len] = .{ .text = print(text[96..112], "{d} MS", .{@as(u32, @intFromFloat(@round(ping_ms)))}), .dot = pingColor() };

    return cells[0 .. shown.len + 1];
}

fn crewKills(s: *const net.Snapshot) u16 {
    return shared.survival.decodeKills(s.score);
}

fn crewCells(text: *[112]u8, cells: *[4]kit.Cell) []const kit.Cell {
    const latest = newest() orelse return &.{};
    var alive: u8 = 0;

    for (latest.ents[0..latest.count]) |e| {
        if (e.flags & (net.EntFlag.bot | net.EntFlag.alive) == net.EntFlag.alive) alive += 1;
    }

    const total = crewKills(latest);
    cells[0] = .{ .text = print(text[0..24], "ROOM {d:0>3}", .{code}), .dot = pingColor() };
    cells[1] = .{ .text = print(text[24..48], "LEVEL {d}", .{survival.levelAt(total)}) };
    cells[2] = .{ .text = print(text[48..80], "TEAM KILLS {d}", .{total}), .dot = kit.red };
    cells[3] = .{ .text = print(text[80..112], "{d} ALIVE", .{alive}), .dot = kit.ally };
    return cells;
}

fn survivalCells(text: *[112]u8, cells: *[4]kit.Cell) []const kit.Cell {
    const r = survival.run;

    cells[0] = .{ .text = clockText(text[0..16], @floor(r.time)), .min = "00:00", .dot = kit.muted };
    cells[1] = .{ .text = print(text[16..48], "KILLS {d}", .{r.kills}), .dot = kit.red, .min = "KILLS 000" };
    cells[2] = .{ .text = print(text[48..80], "BEST {d}", .{survival.best()}), .color = kit.muted };

    return cells[0..3];
}

pub fn matchCells(g: *const Game, text: *[112]u8, cells: *[4]kit.Cell) []const kit.Cell {
    if (!active and !local) return &.{};

    if (lost) {
        cells[0] = .{ .text = if (resuming) "Reconnecting" else "Connection lost, reconnecting", .color = kit.red, .dot = kit.red };

        return cells[0..1];
    }

    const room = print(text[0..24], "ROOM {d:0>3}", .{code});
    const ping = print(text[24..48], "{d} MS", .{@as(u32, @intFromFloat(@round(ping_ms)))});
    const score = print(text[48..96], "KILLS {d}   DEATHS {d}", .{ g.kills, my_deaths });
    const ending = clock.phase == .results or timeLeft() <= 0;
    const remaining = if (clock.phase == .results) 0 else timeLeft();
    const urgent = clock_known and clock.phase == .live and remaining <= 30 and remaining > 0;
    const blink = urgent and @mod(timeLeft(), 1) > 0.5;

    if (survival_live) return crewCells(text, cells);
    if (survival.active()) return survivalCells(text, cells);

    if (battle.active()) return @import("battlehud.zig").cells(g, text, cells);
    if (points.active() and clock.phase != .results) return pointCells(text, cells);

    if (game_mod.team_mode.active()) return teamCells(text, cells, remaining, urgent, blink);

    const time_text = clockText(text[96..112], remaining);

    cells[0] = .{ .text = time_text, .min = "00:00", .dot = if (urgent) (if (blink) kit.red else kit.line) else kit.muted, .color = if (urgent) kit.red else if (ending) kit.muted else kit.cream };

    if (!active) {
        cells[1] = .{ .text = score, .color = kit.muted };

        return cells[0..2];
    }

    cells[1] = .{ .text = room };
    cells[2] = .{ .text = ping, .dot = pingColor() };
    cells[3] = .{ .text = score, .color = kit.muted };

    return cells[0..4];
}

pub fn draw(g: *const Game, font: rl.Font, pad: ?c_int, touch_ui: bool, paused: bool) void {
    board_rect = null;
    board_dialog = null;

    if (std.c.getenv("DF_LOSTVIEW") != null) drawLost();
    if (std.c.getenv("DF_ROUNDVIEW") != null) drawRoundPreview();
    if (std.c.getenv("DF_BOARDVIEW") != null) drawBoardPreview();

    if ((!active and !local) or paused) return;

    if (race_room or drone_room or jet_room or (swordmode.active() and !over())) {
        if (lost) drawLost();

        return;
    }

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const y = if (touch_ui) @round(touch.besidePause(w, h).y - 17 * u) else @round(22 * u);

    if (!over() and !lost and !board_open and hud.scopeFilled(g) and !scoreboardHeld(pad)) return;

    if (!over() and !lost) {
        var text: [112]u8 = undefined;
        var held: [4]kit.Cell = undefined;
        const cells = matchCells(g, &text, &held);
        const total = kit.infoWidth(u, cells);

        kit.infoBar(@round(w / 2 - total / 2), y, u, cells);

        if (game_mod.team_mode.active() and !(points.active() and points.mode == .push)) teamStrip(@round(w / 2 - total / 2), y + @round(38 * u), total, u);

        if (active and netstatOn()) drawNetStat(w, y + 40 * u, u);

        if (touch_ui and !dialogUp()) board_rect = touch.boardButton(w / 2 + total / 2, y + 17 * u, board_open);

        const kill_left = if (touch_ui and !board_open) hud.touchHealthLeft(w, h, u) else if (touch_ui) touch.feedLeft(w, h) else 22 * u;
        const kill_top = if (touch_ui and !board_open) @max(76 * u, hud.touchHealthBase(u) + 18 * u) else if (touch_ui) 76 * u else 68 * u;
        drawKills(font, u, hud.left_edge orelse kill_left, kill_top);
    }

    if (over() and battle.active() and !active) {} else if (over() and !survival.active()) drawResults(pad) else if (!lost and (scoreboardHeld(pad) or board_open)) drawBoard(if (board_rect) |r| @max(y + 34 * u, r.y + r.height * 0.86) else y + 34 * u);

    if (lost) drawLost();
}

fn netstatOn() bool {
    return c.getenv("DF_NETSTAT") != null;
}

fn drawNetStat(w: f32, y: f32, u: f32) void {
    var text: [4][32]u8 = undefined;
    const cells = [_]kit.Cell{
        .{ .text = print(&text[0], "JITTER {d:.1} MS", .{interp.jitter}) },
        .{ .text = print(&text[1], "BUFFER {d:.0} MS", .{interp.ms}), .dot = if (interp.degraded) kit.red else null },
        .{ .text = print(&text[2], "{d:.0} SNAP/S", .{interp.rate}) },
        .{ .text = print(&text[3], "{d} STARVED", .{interp.starved}) },
    };

    kit.infoBar(@round(w / 2 - kit.infoWidth(u, &cells) / 2), y, u, &cells);
}

fn drawKills(font: rl.Font, u: f32, x: f32, top: f32) void {
    var row: f32 = 0;
    var buf: [64]u8 = undefined;

    for (kills[0..kill_count]) |k| {
        const size = 15 * u;
        const line = if (k.killer[0] == 0)
            print(&buf, "{s} {s}", .{ net.nameSlice(&k.victim), if (battle.active()) "crashed" else "fell" })
        else
            print(&buf, "{s}  >  {s}", .{ net.nameSlice(&k.killer), net.nameSlice(&k.victim) });
        const tw = ui.width(font, line, size);
        const alpha = @min(1, k.life * 2);
        const yy = top + row * 34 * u;
        const color = if (k.mine) ui.accent else ui.red;

        ui.card(x, yy, tw + 30 * u, 28 * u, alpha);
        rl.DrawRectangleRec(.{ .x = x, .y = yy + 6 * u, .width = 2 * u, .height = 16 * u }, ui.fade(color, alpha));
        ui.text(font, line, x + 16 * u, yy + 6 * u, size, ui.fade(ui.white, alpha * 0.92));
        row += 1;
    }
}

fn ranked(order: *[net.max_slots]net.Ent) usize {
    const latest = newest() orelse return 0;
    var n: usize = 0;

    for (latest.ents[0..latest.count]) |e| {
        if (survival_live and e.flags & net.EntFlag.bot != 0) continue;
        order[n] = e;
        n += 1;
    }

    const Order = struct {
        tdm: bool,
        mine: u8,

        fn more(o: @This(), a: net.Ent, b: net.Ent) bool {
            if (o.tdm) {
                const a_mine = shared.team.of(a.slot) == o.mine;
                const b_mine = shared.team.of(b.slot) == o.mine;

                if (a_mine != b_mine) return a_mine;
            }

            const left: shared.economy.Score = .{ .kills = a.kills, .deaths = a.deaths, .slot = a.slot };
            return left.ahead(.{ .kills = b.kills, .deaths = b.deaths, .slot = b.slot });
        }
    };

    std.mem.sort(net.Ent, order[0..n], Order{ .tdm = game_mod.team_mode.active(), .mine = shared.team.of(slot) }, Order.more);

    return n;
}

fn boardRows(order: []const net.Ent, text: *[net.max_slots][24]u8, out: *[net.max_slots]matchboard.Row) []const matchboard.Row {
    for (order, 0..) |e, i| {
        const side: u8 = if (!game_mod.team_mode.active()) 2 else if (shared.team.of(e.slot) == shared.team.of(slot)) 0 else 1;

        out[i] = .{ .name = print(&text[i], "{s}", .{net.nameSlice(&names[e.slot])}), .kills = e.kills, .deaths = e.deaths, .you = e.slot == slot, .team = side };
    }

    return out[0..order.len];
}

fn drawResults(pad: ?c_int) void {
    var order: [net.max_slots]net.Ent = undefined;
    const n = ranked(&order);

    if (n == 0) return;

    var text: [net.max_slots][24]u8 = undefined;
    var list: [net.max_slots]matchboard.Row = undefined;
    var buf: [128]u8 = undefined;
    var shout: [net.name_len]u8 = undefined;
    const top = order[0];
    const sc = standing();
    const tdm = game_mod.team_mode.active();
    const draw_game = n > 1 and order[1].kills == top.kills and order[1].deaths == top.deaths;
    const next = print(buf[0..32], "Next round {s}", .{clockText(buf[32..48], if (clock.phase == .results) timeLeft() else net.results_s)});
    const winner = if (survival_live) print(buf[48..96], "SURVIVAL   LEVEL {d}", .{survival.levelAt(crewKills(newest().?))}) else if (points.verdict()) |text_won| print(buf[48..96], "{s}", .{text_won}) else if (tdm) (if (sc.ally == sc.foe) print(buf[48..96], "DRAW", .{}) else if (sc.ally > sc.foe) print(buf[48..96], "BLUE TEAM WINS", .{}) else print(buf[48..96], "RED TEAM WINS", .{})) else if (draw_game) print(buf[48..96], "DRAW", .{}) else if (top.slot == slot) print(buf[48..96], "YOU WIN", .{}) else print(buf[48..96], "{s} WINS", .{std.ascii.upperString(&shout, net.nameSlice(&names[top.slot]))});
    const score = if (survival_live) print(buf[96..128], "{d} team kills", .{crewKills(newest().?)}) else if (tdm) print(buf[96..112], "{d} - {d}", .{ sc.ally, sc.foe }) else print(buf[96..112], "{d} {s}", .{ top.kills, if (swordmode.active() and !swordmode.brawl) (if (top.kills == 1) "round" else "rounds") else if (top.kills == 1) "kill" else "kills" });
    var room_buf: [48]u8 = undefined;
    const room = if (active) print(&room_buf, "ROOM {d:0>3}   {d} MS", .{ code, @as(u32, @intFromFloat(@round(ping_ms))) }) else "";
    const key: ?[:0]const u8 = if (!theme.screenView().keyed()) null else if (pad != null and theme.pad_live) "Start" else "Esc";

    matchboard.count_word = if (swordmode.active() and !swordmode.brawl) "ROUNDS" else "KILLS";
    matchboard.roundOver(boardRows(order[0..n], &text, &list), .{ .winner = winner, .score = score, .next = next, .room = room, .key = key });
}

pub fn runResults(pad: bool) matchboard.Choice {
    if (!over()) return .none;

    var text: [5][32]u8 = undefined;
    const r = survival.run;

    return matchboard.runOver(.{
        .kills = print(&text[0], "{d}", .{r.kills}),
        .best = print(&text[1], "{d}", .{survival.best()}),
        .time = clockText(&text[2], @floor(r.time)),
        .record = r.record,
        .next = print(&text[3], "Next run {s}", .{clockText(&text[4], timeLeft())}),
        .ready = net.results_s - timeLeft() > 0.8,
    }, pad);
}

fn drawBoard(under: f32) void {
    var order: [net.max_slots]net.Ent = undefined;
    const n = ranked(&order);

    if (n == 0) return;

    var text: [net.max_slots][24]u8 = undefined;
    var list: [net.max_slots]matchboard.Row = undefined;

    board_dialog = matchboard.board(boardRows(order[0..n], &text, &list), under);
}

fn drawBoardPreview() void {
    const sample = [_][:0]const u8{ "You", "Falcon", "Moss", "Ridge", "Talon", "Nova", "Quinn", "Onyx", "Cruz", "Kilo", "Jett", "Rook", "Vex", "Zane", "Ace", "Bolt" };
    const count = if (std.c.getenv("DF_BOARDVIEW")) |t| std.math.clamp(std.fmt.parseInt(usize, std.mem.sliceTo(t, 0), 10) catch 6, 1, sample.len) else 6;
    var rows: [sample.len]matchboard.Row = undefined;

    for (0..count) |i| rows[i] = .{ .name = sample[i], .kills = @intCast(20 - i), .deaths = @intCast(2 + i), .you = i == 0 };

    board_dialog = matchboard.board(rows[0..count], 90 * theme.layoutScale());
}

fn drawRoundPreview() void {
    const rows = [_]matchboard.Row{
        .{ .name = "You", .kills = 14, .deaths = 3, .you = true },
        .{ .name = "Falcon", .kills = 11, .deaths = 5, .you = false },
        .{ .name = "Moss", .kills = 8, .deaths = 7, .you = false },
        .{ .name = "Ridge", .kills = 4, .deaths = 9, .you = false },
    };
    const key: ?[:0]const u8 = if (theme.screenView().keyed()) "Esc" else null;

    matchboard.roundOver(&rows, .{ .winner = "YOU WIN", .score = "14 kills", .next = "Next round 0:12", .room = "ROOM 042   38 MS", .key = key });
}

fn drawLost() void {
    const closed = status == .rejected and reason == .no_room;
    const note: [:0]const u8 = if (closed and creator and lost_since > 0) "Room closed, opening a new one" else if (closed) "Looking for your room" else "Reconnecting to the server";

    matchboard.lost(note, resuming);
}

test "a long gap between frames counts as a suspend, a short one does not" {
    try std.testing.expect(awayBetween(10, 25));
    try std.testing.expect(!awayBetween(10, 10.05));
    try std.testing.expect(!awayBetween(0, 500));
}

test "a player who lost the network keeps knocking for the held seat until the server says it is gone" {
    try std.testing.expect(holdsSeat(false, false, 25));
    try std.testing.expect(!holdsSeat(true, false, 1));
    try std.testing.expect(holdsSeat(false, true, 5));
    try std.testing.expect(!holdsSeat(false, true, 11));
}

test "a lost room is only recreated by its creator after the grace" {
    try std.testing.expectEqual(.retry, rejoinAction(false, 12));
    try std.testing.expectEqual(.retry, rejoinAction(true, 3));
    try std.testing.expectEqual(.create, rejoinAction(true, 12));
    try std.testing.expectEqual(.retry, rejoinAction(false, 29));
    try std.testing.expectEqual(.give_up, rejoinAction(false, 31));
    try std.testing.expectEqual(.give_up, rejoinAction(true, 31));
}

test "battle matches send both roof missiles together on every retry without evicting unrelated events" {
    const previous = status;
    const seq = next_event;
    const saved = outbox;
    const size = outbox_count;
    defer {
        status = previous;
        next_event = seq;
        outbox = saved;
        outbox_count = size;
    }
    status = .joined;
    outbox_count = 0;
    for (0..net.max_out_events - 1) |k| queue(.{ .id = @intCast(k) });
    try std.testing.expect(roomForPair());
    next_event = std.math.maxInt(u16);
    for ([_]f32{ -0.48, 0.48 }) |x| salvo(@backingInt(shared.guided.Kind.air), 7, .{ .x = x }, .{ .z = 48 });
    groupPair();
    queue(.{ .id = 11 });
    for (0..event_repeats) |_| {
        var input: net.Input = .{};
        try std.testing.expect(writeEvents(&input));
        try std.testing.expectEqual(net.max_out_events - 1, input.event_count);
        for (input.events[0..input.event_count], 0..) |e, k| try std.testing.expectEqual(k, e.id);
    }
    for (0..event_repeats) |_| {
        var input: net.Input = .{};
        try std.testing.expect(!writeEvents(&input));
        try std.testing.expectEqual(@as(u8, 3), input.event_count);
        for (input.events[0..2]) |e| try std.testing.expect(e.kind == .salvo and e.radius == 0 and e.id == 7);
        try std.testing.expectEqual(std.math.maxInt(u16), input.events[0].seq);
        try std.testing.expectEqual(@as(u16, 0), input.events[1].seq);
        try std.testing.expectEqual(@as(u16, 11), input.events[2].id);
    }
    try std.testing.expectEqual(@as(usize, 0), outbox_count);
    for (0..outbox.len - 1) |_| queue(.{});
    try std.testing.expect(!roomForPair());
    try std.testing.expectEqual(outbox.len - 1, outbox_count);
}

test "battle matches separate paired hull hits from splash and combine only matching missiles under pressure" {
    const saved = claims;
    const size = claim_count;
    const id = next_hit;
    const view = interp.playback;
    const before = marked_at[1];
    const survival_before = survival_live;
    defer {
        claims = saved;
        claim_count = size;
        next_hit = id;
        interp.playback = view;
        marked_at[1] = before;
        survival_live = survival_before;
    }
    claim_count = 0;
    interp.playback = 250;
    survival_live = false;
    hullHit(1, 35, .{});
    hullHit(1, shared.carguns.paired_damage, .{});
    hullHit(1, 45, .{});
    hullHit(1, shared.carguns.paired_damage, .{});
    try std.testing.expectEqual(@as(usize, 4), claim_count);
    try std.testing.expectEqual(@as(f32, 35), claims[0].hit.amount);
    try std.testing.expectEqual(@as(f32, 45), claims[2].hit.amount);
    claims[1].sent = 1;
    for (claims[claim_count..]) |*cl| cl.* = claims[0];
    claim_count = claims.len;
    hullHit(1, shared.carguns.paired_damage, .{});
    try std.testing.expectEqual(shared.carguns.damage, claims[3].hit.amount);
    try std.testing.expectEqual(shared.carguns.paired_damage, claims[1].hit.amount);
}
