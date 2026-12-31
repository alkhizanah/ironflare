const std = @import("std");
const shared = @import("shared");
const rl = @import("raylib");
const game_mod = @import("game.zig");
const style = @import("courtstyle.zig");
const effects = @import("courtfx.zig");
const parry = @import("parry.zig");
const touch = @import("touch.zig");
const settings = @import("settings.zig");
const thirdcam = @import("thirdcam.zig");

const math = shared.math;
const movement = shared.movement;
const world = shared.world;
const shuttle = shared.badminton;
const team = shared.team;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Projectile = game_mod.Projectile;

pub var half_length: f32 = shuttle.squad.half_length;
pub var half_width: f32 = shuttle.squad.half_width;
pub const net_height = shuttle.net_height;
pub const net_drop = shuttle.net_drop;
pub const short_line: f32 = 0.295;
pub const long_line: f32 = 0.885;
pub const single_line: f32 = 0.85;
pub const line_half: f32 = 0.032;
pub const goal = shuttle.goal;

const serve_wait: f32 = 1.4;
const point_wait = shuttle.online.point_wait;
const blast = shared.weapons.grenade.splash;
const inset: f32 = 0.45;
const near_side: f32 = 0.45;
const net_near: f32 = 1.05;
const through_s: f32 = 0.42;
const busy_s: f32 = 0.2;
const early_most: f32 = 0.42;
const dash_s: f32 = 0.2;
const dash_speed: f32 = 9.5;
const dash_rest: f32 = 0.9;
const hop: f32 = 4.9;
const serve_lead: f32 = 0.24;
const idle_wait: f32 = 6;
const touch_ease: f32 = 1.35;
pub const call_s: f32 = 0.9;

pub const floor_across = 8;
pub const floor_along = 14;

pub const Court = shuttle.placement.Court;

pub const Phase = shuttle.online.Phase;

pub const Shot = shuttle.Shot;
pub const Grade = shuttle.Grade;
pub const Button = shuttle.Button;
pub const Stroke = shuttle.Stroke;
pub const Verdict = shuttle.online.Verdict;
const Miss = enum { none, whiff, net, out };

pub const slots = game_mod.you + 1;

pub const Swing = struct {
    button: Button = .drive,
    shot: Shot = .drive,
    stroke: Stroke = .forehand,
    t: f32 = 9,
    lead: f32 = 0.16,
    live: bool = false,
    met: bool = false,
    serve: bool = false,
    at: Vec3 = .{},
    stand: Vec3 = .{},
    meet: f32 = 0,
    grade: Grade = .good,
    miss: Miss = .none,
    climb: f32 = 0,
    slide: f32 = 0,
    dash: f32 = 9,
    way: Vec3 = .{},

    pub fn since(s: Swing) f32 {
        return s.t - s.lead;
    }

    pub fn winding(s: Swing) bool {
        return s.t < s.lead;
    }

    pub fn shown(s: Swing) bool {
        return s.t < s.lead + through_s;
    }

    fn busy(s: Swing) bool {
        return s.t < s.lead + busy_s;
    }
};

const Plan = struct {
    ready: bool = false,
    slot: u8 = 0,
    contact: ?shuttle.Contact = null,
    button: Button = .drive,
    lead: f32 = 0.26,
    react: f32 = 0.2,
    miss: Miss = .none,
    grade: Grade = .good,
    pressed: bool = false,
};

pub const Tap = struct { x: f32 = 0, y: f32 = 0, push: f32 = 0, time: f32 = -99 };

pub const Burn = struct { x: f32 = 0, y: f32 = 0, time: f32 = -99 };

pub const Prism = struct {
    const palette = [_][3]f32{
        .{ 0, 138, 255 }, .{ 255, 0, 117 }, .{ 255, 103, 0 },
        .{ 0, 255, 118 }, .{ 140, 0, 255 }, .{ 255, 49, 0 },
        .{ 0, 138, 255 }, .{ 255, 0, 110 }, .{ 255, 86, 0 },
    };
    const Mark = struct { at: Vec3, tint: [3]f32, time: f32 };

    strikes: u16 = 0,
    id: style.Id = .glacier,
    tint: [3]f32 = style.rgb(.glacier),
    perfect: bool = false,
    marks: [16]Mark = undefined,
    count: usize = 0,
    next: usize = 0,

    fn strike(p: *Prism, grade: Grade) void {
        p.id = style.forStrike(p.strikes);
        p.tint = if (style.legacy) palette[p.strikes % palette.len] else style.rgb(p.id);
        p.strikes +%= 1;
        p.perfect = grade == .perfect;
    }

    fn land(p: *Prism, at: Vec3, time: f32) void {
        p.marks[p.next] = .{ .at = at, .time = time, .tint = p.tint };
        p.next = (p.next + 1) % p.marks.len;
        p.count = @min(p.count + 1, p.marks.len);
    }
};

pub const State = struct {
    prism: Prism = .{},
    tap: Tap = .{},
    burns: [3]Burn = @splat(.{}),
    tap_due: ?f32 = null,
    tap_push: f32 = 0,
    swings: [slots]Swing = @splat(.{}),
    plans: [2]Plan = @splat(.{}),
    flight: shuttle.Flight = .{},
    t: f32 = 0,
    ideal: ?shuttle.Contact = null,
    pressing: [4]bool = @splat(false),
    queued: ?Button = null,
    queue_t: f32 = 0,
    dashing: bool = false,
    steer: [2]f32 = .{ 0, 0 },
    held: bool = false,
    grade: Grade = .good,
    call_t: f32 = 9,
    said: [:0]const u8 = "",
    kmh: f32 = 0,
    shot: Shot = .drive,
    force: f32 = 0,
    court: Court = .{},
    phase: Phase = .serve,
    wait: f32 = serve_wait,
    server: u8 = 0,
    hitter: u8 = 0,
    hits: u16 = 0,
    best: u16 = 0,
    landing: Vec3 = .{},
    winner: u8 = 0,
    verdict: Verdict = .in,
    fell: Vec3 = .{},
    last: shuttle.Flight = .{},
    last_t: f32 = 0,
    last_shot: Shot = .drive,
    hit_at: Vec3 = .{},
    hit_age: f32 = 9,
    hit_by: u8 = 0,
    held_for: f32 = 0,
    hit_way: Vec3 = .{},
    own_spot: Vec3 = .{ .x = 0.1, .z = 1 },
    nudge: f32 = 0,
    since: f32 = 0,
    cam_x: f32 = 0,
    cam_z: f32 = 0,
    cam_up: f32 = 0,
    head: f32 = 0,
    cam_room: f32 = 1,

    pub fn due(s: *const State) f32 {
        return @max(0, s.flight.lasts() - s.t);
    }
};

pub var on = false;
pub var auto = false;
pub var duel = false;
pub var state: State = .{};
pub var spread: f32 = 0;
var found_court: Court = .{};
var court_map: ?shared.terrain.Map = null;
var court_duel = false;
var floor: [floor_along + 1][floor_across + 1]f32 = @splat(@splat(0));

pub var hosted = false;
var rackets: [shared.net.max_slots]u8 = @splat(0);
var serial: ?u16 = null;
var net_server: u8 = 0;
var packet_at: ?u32 = null;
var sequence: u16 = 0;
pub var net_press: ?shuttle.online.Press = null;

pub fn enter(mode: ?shuttle.Mode) void {
    if (hosted and mode == null) effects.deinit();
    hosted = mode != null;
    rackets = @splat(0);
    on = hosted;
    if (mode) |size| duel = size == .duel;
    serial = null;
    packet_at = null;
    net_press = null;
    state = .{};
    court_map = null;
}

pub fn leave() void {
    if (hosted) enter(null);
}

pub fn active() bool {
    return on and (!game_mod.online or hosted);
}

pub fn setRackets(styles: [shared.net.max_slots]u8) void {
    rackets = styles;
}

pub fn racketStyle(slot: usize) u8 {
    const racket = shared.net.Racket;
    comptime std.debug.assert(settings.badminton_rackets.len == racket.count);
    if (slot == game_mod.you or (hosted and slot == game_mod.my_slot)) return racket.valid(settings.badminton_racket);
    if (slot >= rackets.len) return 0;
    if (hosted) return rackets[slot];
    return @intCast(1 + slot % (racket.count - 1));
}

pub fn sideOfSlot(slot: usize) u8 {
    return team.of(if (hosted and slot == game_mod.you) game_mod.my_slot else @intCast(slot));
}

fn displaySlot(slot: u8) u8 {
    return if (slot == game_mod.my_slot) game_mod.you else slot;
}

pub fn teamSize() usize {
    return if (duel) 1 else 3;
}

pub fn playing(g: *const Game) bool {
    return active() and !g.racing and g.match_phase == .live;
}

fn sign(side: u8) f32 {
    return if (side == 0) -1 else 1;
}

pub fn home(slot: u8) Vec3 {
    const row: f32 = @floatFromInt(slot / 2 % 3);
    const mine = slot == game_mod.you;
    const out = half_width * 0.55;
    const x: f32 = if (mine or duel) 0 else if (row == 0) -out else if (row == 1) out else 0;
    const z: f32 = if (duel) 0.56 else if (mine or row == 2) 0.7 else 0.42;

    return state.court.spot(x, z * half_length * sign(sideOfSlot(slot)));
}

pub fn facing(side: u8) f32 {
    const way = state.court.along.scale(-sign(side));

    return std.math.atan2(way.x, way.z);
}

fn levelAt(court: Court, p: Vec3) f32 {
    const y = shuttle.placement.floorAt(p.x, p.z, court.at.y) orelse return court.at.y;

    return if (@abs(y - court.at.y) > spread + 0.12) court.at.y else y;
}

fn measure(court: Court) void {
    for (&floor, 0..) |*row, j| {
        for (row, 0..) |*y, i| {
            const p = floorSpot(court, i, j);

            y.* = levelAt(court, p);
        }
    }
}

pub fn ground(x: f32, z: f32) Vec3 {
    const u = std.math.clamp((x / half_width + 1) / 2 * floor_across, 0, floor_across - 0.001);
    const v = std.math.clamp((z / half_length + 1) / 2 * floor_along, 0, floor_along - 0.001);
    const i: usize = @intFromFloat(u);
    const j: usize = @intFromFloat(v);
    const fu = u - @floor(u);
    const fv = v - @floor(v);

    return corner(i, j).lerp(corner(i + 1, j), fu).lerp(corner(i, j + 1).lerp(corner(i + 1, j + 1), fu), fv);
}

fn floorSpot(court: Court, i: usize, j: usize) Vec3 {
    const x = (@as(f32, @floatFromInt(i)) / floor_across * 2 - 1) * half_width;
    const z = (@as(f32, @floatFromInt(j)) / floor_along * 2 - 1) * half_length;

    return court.spot(x, z);
}

pub fn corner(i: usize, j: usize) Vec3 {
    const p = floorSpot(state.court, i, j);

    return .{ .x = p.x, .y = floor[j][i], .z = p.z };
}

pub fn start(g: *Game) void {
    effects.reset();
    const map = shared.terrain.current;

    if (court_map != map or court_duel != duel) {
        const layout = shuttle.placement.locate(duel, false);
        found_court = layout.court;
        half_width = layout.width;
        half_length = layout.length;
        spread = layout.spread;
        court_map = map;
        court_duel = duel;
        measure(found_court);
    }

    state = .{ .court = found_court, .server = if (auto) sideOfSlot(game_mod.you) else if (g.rand() < 0.5) 0 else 1 };
}

fn ballOf(g: *Game) ?*Projectile {
    for (&g.projectiles.items) |*p| {
        if (p.active and p.ball) return p;
    }

    return null;
}

pub fn ball(g: *const Game) ?Projectile {
    for (g.projectiles.items) |p| {
        if (p.active and p.ball) return p;
    }

    return null;
}

fn within(x: f32, z: f32, side: u8) Vec3 {
    const wide = half_width - inset;

    return state.court.spot(std.math.clamp(x, -wide, wide), std.math.clamp(@abs(z), net_near, half_length - inset) * sign(side));
}

fn bodyOf(g: *const Game, slot: usize) movement.Player {
    return if (slot == game_mod.you) g.player else g.bots.items[slot].body;
}

fn yawOf(g: *const Game, slot: usize) f32 {
    return if (slot == game_mod.you) g.yaw else g.bots.items[slot].yaw;
}

pub fn chase(g: *const Game) bool {
    _ = g;

    return settings.badminton_third;
}

fn serverSlot() usize {
    if (hosted) return displaySlot(net_server);
    return if (state.server == sideOfSlot(game_mod.you)) game_mod.you else state.server;
}

fn serving(slot: usize) bool {
    return state.phase == .serve and slot == serverSlot();
}

fn ahead(side: u8) Vec3 {
    return state.court.along.scale(-sign(side));
}

pub fn surface(x: f32, z: f32) f32 {
    return levelAt(state.court, state.court.spot(x, z));
}

pub fn standing(g: *const Game, slot: usize) ?Vec3 {
    return if (playerIn(g, slot)) bodyOf(g, slot).pos else null;
}

pub fn matted(x: f32, z: f32) bool {
    if (!active()) return false;

    const l = state.court.local(.{ .x = x, .y = state.court.at.y, .z = z });

    return nearLine(l[0], l[1], 0.13);
}

pub const Line = struct { a: [2]f32, b: [2]f32 };

pub fn lines(out: *[12]Line) []Line {
    const wide = half_width - line_half;
    const far = half_length - line_half;
    var n: usize = 0;

    for ([_]f32{ -1, 1 }) |end| {
        const own = [_]Line{
            .{ .a = .{ end * wide, -far }, .b = .{ end * wide, far } },
            .{ .a = .{ -wide, end * far }, .b = .{ wide, end * far } },
            .{ .a = .{ -wide, end * far * short_line }, .b = .{ wide, end * far * short_line } },
            .{ .a = .{ 0, end * far * short_line }, .b = .{ 0, end * far } },
            .{ .a = .{ end * wide * single_line, -far }, .b = .{ end * wide * single_line, far } },
            .{ .a = .{ -wide, end * far * long_line }, .b = .{ wide, end * far * long_line } },
        };
        const used: usize = if (duel) 4 else own.len;

        @memcpy(out[n..][0..used], own[0..used]);
        n += used;
    }

    return out[0..n];
}

pub fn nearLine(x: f32, z: f32, gap: f32) bool {
    var all: [12]Line = undefined;

    for (lines(&all)) |l| {
        const lo = [2]f32{ @min(l.a[0], l.b[0]), @min(l.a[1], l.b[1]) };
        const hi = [2]f32{ @max(l.a[0], l.b[0]), @max(l.a[1], l.b[1]) };

        if (x > lo[0] - gap and x < hi[0] + gap and z > lo[1] - gap and z < hi[1] + gap) return true;
    }

    return false;
}

pub fn floorY(p: Vec3) f32 {
    const l = state.court.local(p);

    return ground(l[0], l[1]).y;
}

pub fn servedBy(slot: usize) bool {
    return serving(slot);
}

pub fn sincePoint() f32 {
    return point_wait - state.wait;
}

pub fn slid(slot: usize) f32 {
    return state.swings[slot].slide;
}

pub fn heldAt(g: *const Game, slot: usize) Vec3 {
    const way = ahead(sideOfSlot(slot));
    const pos = bodyOf(g, slot).pos;

    return pos.add(way.scale(0.62)).add(way.cross(math.up).scale(0.12)).add(.{ .y = 0.98 });
}

fn hold(g: *Game) void {
    const by = serverSlot();

    g.projectiles.spawn(.{ .kind = .grenade, .ball = true, .pos = heldAt(g, by), .vel = .{}, .life = 60, .gravity = shuttle.gravity, .splash = blast, .damage = 0, .knockback = 9, .owner = @intCast(by), .live = true });
    state.held = true;
    state.hitter = sideOfSlot(by);
    state.hits = 0;
}

fn asking(g: *const Game, slot: usize, from: f32) shuttle.Asking {
    const side = sideOfSlot(slot);
    const body = bodyOf(g, slot).pos;
    const local = state.court.local(body);
    const own = slot == game_mod.you;

    return .{
        .body = body,
        .ahead = ahead(side),
        .net = state.court.spot(local[0], 0),
        .from = from,
        .now = state.t,
        .room = if (own and !touch.shown) 1.7 else shuttle.lunge_most,
        .sight = own and !chase(g),
    };
}

fn preferred(button: Button) f32 {
    return if (button == .smash) 2.72 else 0;
}

fn meetingFor(g: *const Game, slot: usize, button: Button, until: f32) ?shuttle.Contact {
    var a = asking(g, slot, state.t + shuttle.quick_s);

    a.until = until;
    a.want = preferred(button);

    if (shuttle.contact(&state.flight, a)) |c| return c;
    if (a.want == 0) return null;

    a.want = 0;

    return shuttle.contact(&state.flight, a);
}

fn ease() f32 {
    return if (touch.shown) touch_ease else 1;
}

fn incoming(side: u8) bool {
    return state.phase == .rally and state.hitter != side;
}

fn press(g: *Game, slot: usize, button: Button) bool {
    const s = &state.swings[slot];

    if (s.busy()) return false;

    const own = slot == game_mod.you;
    const dash = s.dash;
    const way = s.way;

    s.* = .{ .button = button, .t = 0, .lead = shuttle.swing_s, .dash = dash, .way = way };

    if (serving(slot)) {
        if (!state.held) return false;

        s.live = true;
        s.serve = true;
        s.lead = serve_lead;
        s.stroke = .low_forehand;
        s.at = heldAt(g, slot);
        s.stand = bodyOf(g, slot).pos;

        return true;
    }

    const c: ?shuttle.Contact = if (incoming(sideOfSlot(slot))) meetingFor(g, slot, button, state.t + early_most) else null;

    if (c) |m| {
        s.live = true;
        s.at = m.at;
        s.stand = m.stand;
        s.meet = m.t;
        s.stroke = m.stroke;
        s.slide = m.slide;
        s.lead = @max(1.0 / 60.0, m.t - state.t);

        if (m.stroke == .jump) s.climb = std.math.clamp(m.at.y - m.stand.y - 2.36, 0.16, shuttle.jump_most);

        if (own) {
            const best = if (state.ideal) |i| i.t else m.t;

            s.grade = shuttle.gradeOf(state.t - (best - shuttle.swing_s), ease());
        }

        return true;
    }

    const pos = bodyOf(g, slot).pos;
    const near = if (ball(g)) |p| p.pos else pos.add(ahead(sideOfSlot(slot)));
    const right = ahead(sideOfSlot(slot)).cross(math.up);
    const across = near.sub(pos).dot(right);

    s.stand = pos;
    s.stroke = if (button == .smash or button == .clear) .overhead else if (across >= 0) .forehand else .backhand;
    s.at = pos.add(ahead(sideOfSlot(slot)).scale(0.6)).add(right.scale(if (s.stroke == .backhand) -0.6 else 0.45)).add(.{ .y = if (s.stroke == .overhead) 2.25 else 1.3 });

    return true;
}

fn deepOf(shot: Shot) f32 {
    return shuttle.shotDepth(shot, half_length);
}

fn ownTarget(g: *const Game, shot: Shot, grade: Grade, serve: bool) Vec3 {
    const side = sideOfSlot(game_mod.you);
    const right = ahead(side).cross(math.up).dot(state.court.across);
    const weak = grade == .early or grade == .late;
    const deep = deepOf(shot);
    var x: f32 = state.steer[0] * right * half_width * @as(f32, if (weak) 0.45 else if (grade == .perfect) 0.88 else 0.76);

    if (!chase(g)) {
        const way = math.flatDir(g.yaw);
        const from = state.court.local(g.player.pos);
        const along = way.dot(ahead(side));

        x += if (along > 0.2) from[0] + way.dot(state.court.across) / along * (@abs(from[1]) + deep) else 0;
    }

    return within(x, shuttle.aimDepth(shot, half_length, state.steer[1], grade, serve), 1 - side);
}

fn emptiest(g: *const Game, side: u8) f32 {
    var sum: f32 = 0;
    var n: f32 = 0;

    for (0..slots) |i| {
        if (sideOfSlot(i) != side or !playerIn(g, i)) continue;

        sum += state.court.local(bodyOf(g, i).pos)[0];
        n += 1;
    }

    return if (n == 0) 0 else sum / n;
}

fn playerIn(g: *const Game, slot: usize) bool {
    if (slot == game_mod.you) return g.dead <= 0;

    return slot < g.bots.items.len and g.bots.items[slot].alive();
}

fn botTarget(g: *Game, side: u8, shot: Shot, miss: Miss) Vec3 {
    const other = 1 - side;
    const keen: f32 = switch (game_mod.difficulty) {
        .easy => 0.35,
        .normal => 0.6,
        .hard => 0.85,
    };
    const away: f32 = if (emptiest(g, other) > 0) -1 else 1;
    const flip: f32 = if (g.rand() < 0.22) -1 else 1;
    const x = away * flip * half_width * (0.25 + 0.6 * keen * g.rand() + 0.2 * g.rand());
    const deep = deepOf(shot) + (g.rand() - 0.5) * half_length * @as(f32, if (shot == .drop or shot == .net) 0.05 else if (shot == .clear or shot == .lift) 0.08 else 0.3);

    if (miss != .out) return within(x, deep, other);

    if (shot == .clear or shot == .lift) return state.court.spot(x * 0.6, (half_length + 0.35 + 0.4 * g.rand()) * sign(other));

    return state.court.spot((half_width + 0.3 + 0.35 * g.rand()) * std.math.sign(x), deep * sign(other));
}

fn botButton(g: *Game, height: f32, from_net: f32) Button {
    const roll = g.rand();

    if (height > 2.3) return if (roll < 0.58 or state.shot == .lift) .smash else if (roll < 0.78) .drop else if (roll < 0.94) .clear else .drive;
    if (height > 1.75) return if (roll < 0.36) .smash else if (roll < 0.58) .drop else if (roll < 0.8) .clear else .drive;
    if (height > 0.95) return if (roll < 0.62) .drive else if (roll < 0.8) .drop else .clear;

    return if (roll < (if (from_net < 2.8) @as(f32, 0.42) else 0.25)) .drop else if (roll < 0.85) .drive else .clear;
}

fn botGrade(g: *Game) Grade {
    const sharp: f32 = switch (game_mod.difficulty) {
        .easy => 0.05,
        .normal => 0.16,
        .hard => 0.34,
    };
    const roll = g.rand();

    return if (roll < sharp) .perfect else if (roll < 0.86) .good else if (roll < 0.93) .early else .late;
}

pub fn returnChance(hits: u16) f32 {
    const base: f32 = switch (game_mod.difficulty) {
        .easy => 0.88,
        .normal => 0.95,
        .hard => 0.985,
    };

    return @max(0.6, base - 0.008 * @as(f32, @floatFromInt(hits)));
}

fn plan(g: *Game) void {
    const side = 1 - state.hitter;
    const p = &state.plans[side];
    const react: f32 = switch (game_mod.difficulty) {
        .easy => 0.3,
        .normal => 0.22,
        .hard => 0.16,
    };
    var nearest: f32 = 1e9;

    p.* = .{ .ready = true, .slot = 255, .react = react + 0.06 * g.rand() };

    for (0..slots) |i| {
        if (sideOfSlot(i) != side or !playerIn(g, i)) continue;

        const body = bodyOf(g, i).pos;
        const found = shuttle.intercept(&state.flight, state.shot, body, ahead(side), state.court.at, p.react);
        const d = shuttle.receiveCost(found, body, state.landing, i == game_mod.you);

        if (d >= nearest) continue;

        nearest = d;
        p.slot = @intCast(i);
        p.contact = found;
    }

    const c = p.contact orelse return;
    const height = c.at.y - state.flight.floor;

    p.button = botButton(g, height, @abs(state.court.local(c.at)[1]));
    p.lead = @min(if (c.stroke == .jump) @as(f32, 0.23) else shuttle.swing_s, c.t - p.react);
    p.grade = botGrade(g);

    const hard = @as(f32, if (state.shot == .smash) 0.1 else 0) + 0.06 * state.force;

    if (g.rand() < returnChance(state.hits) - hard) return;

    const roll = g.rand();

    p.miss = if (roll < 0.26) .net else if (roll < 0.54) .out else .whiff;
}

fn struck(g: *Game, p: *Projectile, slot: usize) void {
    const s = &state.swings[slot];
    const own = slot == game_mod.you;
    const side = sideOfSlot(slot);
    const at = if (s.serve) heldAt(g, slot) else s.at;
    const floor_y = state.court.at.y;
    const deep = @abs(state.court.local(at)[1]);
    const height = at.y - floor_y;
    const serve = s.serve;
    const button = s.button;
    var grade = s.grade;
    var shot = shuttle.shotFor(button, height, deep);

    if (serve) {
        grade = .good;
        shot = shuttle.serveShot(button);
        state.hits = 1;
    } else state.hits += 1;

    const want = if (own) ownTarget(g, shot, grade, serve) else if (serve) within((g.rand() - 0.5) * half_width, half_length * (0.45 + 0.45 * g.rand()), 1 - side) else botTarget(g, side, shot, s.miss);
    const to = grounded(want);
    const way: Vec3 = .{ .x = to.x - at.x, .z = to.z - at.z };
    const far = way.flatLength();
    const net_far = far * deep / @max(0.1, deep + @abs(state.court.local(to)[1]));
    const fails = !serve and (if (own) shuttle.netted(shot, height, grade) else s.miss == .net);
    const flight = if (fails) shuttle.short(shot, at, to.y, to, net_far, state.hits) else shuttle.send(shot, at, to.y, to, net_far, state.hits, grade, floor_y - to.y);

    s.met = true;
    s.shot = shot;
    s.at = at;
    state.last = state.flight;
    state.last_t = state.t;
    state.last_shot = state.shot;
    state.flight = flight;
    state.tap_due = null;
    state.t = 0;

    if (fails) {
        const due = flight.timeAt(@max(0.05, net_far - 0.06)) orelse 0;

        state.tap_due = due;
        state.tap_push = std.math.clamp(flight.velocity(due * 0.9).flatLength() * 0.016, 0.1, 0.34) * -sign(side);
    }

    state.shot = shot;
    state.hitter = side;
    state.held = false;
    state.landing = flight.landing();
    state.phase = .rally;
    state.ideal = null;
    state.force = @min(1, @as(f32, if (shot == .smash) 0.65 else if (shot == .drive) 0.3 else 0.1) + @as(f32, if (grade == .perfect) 0.35 else 0));
    state.prism.strike(grade);
    state.hit_at = at;
    state.hit_age = 0;
    state.hit_by = @intCast(slot);
    state.held_for = if (fails) 0.045 else 0.055 + 0.04 * state.force;
    state.hit_way = flight.velocity(0).normalize();
    p.pos = at;
    p.vel = flight.velocity(0);
    p.owner = if (own) game_mod.local_owner else @intCast(slot);
    p.live = true;
    p.boom = null;
    p.leg = 0;
    p.rally = @intCast(@min(255, state.hits));
    plan(g);

    if (own) state.own_spot = seenSpot(g, at);

    effects.hit(slot, at, p.vel);
    parry.strings(g, at, own, @backingInt(shot), 0.8 + state.force);

    if (!own) return;

    state.grade = grade;
    state.said = if (fails) "INTO THE NET" else named(shot, grade, serve);
    state.call_t = 0;
    state.kmh = p.vel.length() * 3.6;
    state.nudge = 0.4 + 0.6 * state.force;
}

fn grounded(at: Vec3) Vec3 {
    const l = state.court.local(at);

    return .{ .x = at.x, .y = ground(l[0], l[1]).y, .z = at.z };
}

fn point(g: *Game, p: *Projectile, at: Vec3) void {
    const l = state.court.local(at);
    const over = state.court.sideOf(at) != state.hitter;
    const inside = @abs(l[0]) <= half_width + 0.08 and @abs(l[1]) <= half_length + 0.08;

    p.active = false;
    state.verdict = if (!over) .net else if (inside) .in else .out;
    state.winner = if (state.verdict == .in) state.hitter else 1 - state.hitter;
    state.server = state.winner;
    state.phase = .point;
    state.held = false;
    state.t = state.flight.lasts();
    state.wait = point_wait;
    state.fell = at;
    state.best = @max(state.best, state.hits);
    g.score[state.winner] += 1;
    pointEffects(g, at, l);
}

fn pointEffects(g: *Game, at: Vec3, l: [2]f32) void {
    if (style.legacy) {
        state.prism.land(grounded(at), g.time);
        g.feelBlast(at, 1.2);
    } else {
        effects.finish(at, state.flight.velocity(state.flight.lasts()));
    }
    state.tap = .{ .x = l[0], .y = 0.9, .push = 0.42 / (1 + @abs(l[1])) * @as(f32, if (l[1] < 0) 1 else -1), .time = g.time + @abs(l[1]) * 0.02 };
}

pub const Give = struct { strings: f32 = 0, frame: f32 = 0 };

pub fn giveOf(slot: usize) Give {
    if (!active() or slot != state.hit_by or state.hits == 0 or state.hit_age > 0.36) return .{};

    const deep = 0.042 + 0.036 * state.force;
    const back = 0.024 + 0.04 * state.force;

    if (state.hit_age < state.held_for) {
        const k = @sin(state.hit_age / state.held_for * std.math.pi);

        return .{ .strings = deep * k, .frame = back * k };
    }

    const gone = state.hit_age - state.held_for;
    const ring = -@sin(gone * 88) * @exp(-gone * 13);

    return .{ .strings = deep * 0.45 * ring, .frame = back * 0.16 * ring };
}

pub fn fly(g: *Game, p: *Projectile, dt: f32) void {
    if (hosted) return;
    if (state.phase == .serve) {
        const by = serverSlot();
        const s = &state.swings[by];

        p.pos = heldAt(g, by);
        p.vel = .{};
        p.lived = 0;

        if (s.serve and s.live and !s.met and s.t + dt >= s.lead) struck(g, p, by);

        return;
    }

    if (state.phase != .rally) {
        p.active = false;

        return;
    }

    if (state.hit_age < state.held_for) {
        const give = giveOf(state.hit_by);

        p.pos = state.hit_at.sub(state.hit_way.scale(give.strings + give.frame));
        p.vel = state.flight.velocity(0);

        if (state.hit_by == game_mod.you) state.own_spot = seenSpot(g, p.pos);

        return;
    }

    const was = p.pos;
    const next = state.t + dt;

    p.lived += dt;
    p.leg += dt;
    p.spin += dt * (5 + p.vel.length() * 0.5);

    for (&state.swings, 0..) |*s, i| {
        if (!s.live or s.met or s.serve or s.miss == .whiff or sideOfSlot(i) == state.hitter) continue;
        if (s.meet > next or !playerIn(g, i)) continue;

        struck(g, p, i);

        return;
    }

    state.t = next;
    p.pos = state.flight.at(next);
    p.vel = state.flight.velocity(next);

    if (state.tap_due) |due| if (next >= due) {
        const l = state.court.local(p.pos);

        state.tap = .{ .x = l[0], .y = p.pos.y - state.court.at.y, .push = state.tap_push, .time = g.time };
        state.burns = .{ .{ .x = state.tap.x, .y = std.math.clamp(state.tap.y, net_height - net_drop + 0.2, net_height - 0.28), .time = g.time }, state.burns[0], state.burns[1] };
        state.tap_due = null;
    };

    if (next >= state.flight.lasts()) return point(g, p, state.flight.landing());

    const step = p.pos.sub(was);
    const len = step.length();

    if (len < 1e-5) return;

    const hit = movement.raycast(world.pieces, was, step.scale(1 / len), len + 0.04) orelse return;

    point(g, p, was.add(step.scale(hit.t / len)));
}

pub fn arrival(g: *const Game) ?f32 {
    _ = g;
    return contactTime();
}

fn contactTime() ?f32 {
    const c = state.ideal orelse return null;
    return c.t - shuttle.swing_s - state.t;
}

pub fn returnLight() f32 {
    if (state.phase != .rally) return 0;
    const t = contactTime() orelse return 0;
    const amount = math.clamp01((shuttle.good_s + 0.065 - @abs(t)) / 0.065);
    return amount * amount * (3 - 2 * amount);
}

pub fn closing(g: *const Game) f32 {
    const t = arrival(g) orelse return 0;

    return 1 - math.clamp01((t - 0.05) / 0.45);
}

pub fn seenSpot(g: *const Game, p: Vec3) Vec3 {
    const front = math.lookDir(g.yaw, g.pitch);
    const right = front.cross(math.up).normalize();
    const d = p.sub(g.player.eye());
    const off = @max(d.dot(front), 0.75);

    return .{ .x = std.math.clamp(d.dot(right) / off, -0.6, 0.65), .y = std.math.clamp(d.dot(right.cross(front)) / off, -0.25, 0.32), .z = 1 };
}

fn foresee(g: *const Game) void {
    const own = &state.swings[game_mod.you];

    if (!incoming(sideOfSlot(game_mod.you)) or (own.live and own.winding())) {
        if (!incoming(sideOfSlot(game_mod.you))) state.ideal = null;

        return;
    }

    state.ideal = shuttle.contact(&state.flight, asking(g, game_mod.you, @max(0.05, state.t - 0.1)));
}

pub fn guide(slot: usize, body: *movement.Player) void {
    if (!active() or (hosted and serial == null)) return;

    const s = &state.swings[slot];

    if (slot == game_mod.you and body.vel.y > hop and s.climb == 0) body.vel.y = hop;

    if (s.live and !s.met and s.winding() and !s.serve) {
        const left = @max(movement.dt, s.lead - s.t);
        const to = s.stand.sub(body.pos);
        const flat: Vec3 = .{ .x = to.x, .z = to.z };
        const step = flat.scale(@min(1, movement.dt / left));

        body.pos.x += step.x;
        body.pos.z += step.z;
        body.vel.x = step.x / movement.dt;
        body.vel.z = step.z / movement.dt;

        if (s.climb > 0 and body.grounded) {
            const v = @sqrt(2 * movement.gravity * s.climb);

            if (left <= v / movement.gravity) {
                body.vel.y = v;
                body.grounded = false;
                body.pos.y += v * movement.dt;
            }
        }
    } else if (s.dash < dash_s) {
        const step = s.way.scale(dash_speed * movement.dt * (1 - 0.5 * s.dash / dash_s));

        body.pos.x += step.x;
        body.pos.z += step.z;
        body.vel.x = step.x / movement.dt;
        body.vel.z = step.z / movement.dt;
    }

    const court = state.court;
    const side = sign(sideOfSlot(slot));
    const at = court.local(body.pos);
    const over = near_side - at[1] * side;
    const wide = @max(0, @abs(at[0]) - half_width - 1.4) * std.math.sign(at[0]);
    const behind = @max(0, at[1] * side - half_length - 1.6);

    if (wide != 0 or behind > 0) body.pos = body.pos.sub(court.across.scale(wide)).sub(court.along.scale(behind * side));

    if (over <= 0 or @abs(at[0]) > half_width + 1.5) return;

    body.pos = body.pos.add(court.along.scale(over * side));

    const into = body.vel.dot(court.along) * side;

    if (into < 0) body.vel = body.vel.sub(court.along.scale(into * side));
}

pub fn steer(g: *Game, slot: usize, dt: f32) void {
    const b = &g.bots.items[slot];
    const side = sideOfSlot(slot);
    const p = &state.plans[side];
    const s = &state.swings[slot];
    const mine = incoming(side) and p.ready and p.slot == slot;
    const reacting = incoming(side) and state.t < p.react;
    const home_at = home(@intCast(slot));
    const recover = if (state.phase == .rally) shuttle.cover(state.court, home_at, state.landing, half_length, incoming(side)) else home_at;
    const goal_at = if (!mine) recover else if (p.contact) |c| c.stand else state.landing;
    const to = goal_at.sub(b.body.pos);
    const far = to.flatLength();
    const base = facing(side);
    const seen = if (ball(g)) |x| x.pos.sub(b.body.pos) else ahead(side);
    const off = @mod(std.math.atan2(seen.x, seen.z) - base + std.math.pi, std.math.tau) - std.math.pi;
    const retreat = mine and !reacting and !s.busy() and to.dot(ahead(side)) < -0.9;
    const turn_side: f32 = if (to.dot(ahead(side).cross(math.up)) >= 0) -1 else 1;
    const want = base + if (retreat) 1.18 * turn_side else std.math.clamp(off, -0.45, 0.45);
    const turn = @mod(want - b.yaw + std.math.pi, std.math.tau) - std.math.pi;

    b.yaw += std.math.clamp(turn, -7 * dt, 7 * dt);
    const track = std.math.atan2(seen.y - 1.55, @max(0.6, seen.flatLength()));
    b.pitch += (std.math.clamp(track, -0.35, 0.7) - b.pitch) * @min(1, 12 * dt);
    b.hp = b.max_hp;

    const front = math.flatDir(b.yaw);
    const pace: f32 = if (state.phase == .rally) 1 else 0.6;
    const way = if (far > 0.12 and !reacting and !s.busy() and !(state.phase == .point)) to.scale(@min(1, far * 3) * pace / @max(far, 0.01)) else Vec3{};

    b.input = .{ .yaw = b.yaw, .forward = way.dot(front), .right = way.dot(front.cross(math.up)) };

    if (serving(slot)) {
        if (state.held and state.wait <= 0 and !s.busy()) {
            const roll = g.rand();

            _ = press(g, slot, if (roll < 0.45) .drive else if (roll < 0.75) .clear else .drop);
        }

        return;
    }

    if (!mine or p.pressed) return;

    const c = p.contact;
    if (reacting or s.busy() or state.t < (if (c) |meet| meet.t - p.lead else state.flight.lasts() - 0.2)) return;
    if (meetingFor(g, slot, p.button, state.t + early_most) == null and state.due() > 0.09) return;
    if (!press(g, slot, p.button)) return;
    p.pressed = true;
    s.grade = p.grade;
    s.miss = p.miss;

    if (s.live and s.button == .smash and s.at.y - state.court.at.y < shuttle.smash_floor + 0.1) s.button = .drive;
}

pub fn tick(g: *Game, dt: f32) void {
    g.hp = game_mod.max_hp;
    state.call_t += dt;
    state.hit_age += dt;
    state.queue_t += dt;
    state.since += dt;
    state.nudge *= @exp(-dt * 14);

    for (&state.swings, 0..) |*s, i| {
        s.t += dt * @as(f32, if (i == state.hit_by and state.hit_age < state.held_for) 0.04 else 1);
        s.dash += dt;
    }

    foresee(g);
    follow(g, dt);
    if (hosted) return;

    switch (state.phase) {
        .serve => {
            state.wait -= dt;

            if (ballOf(g) == null) hold(g);

            if (serverSlot() == game_mod.you and state.wait < -idle_wait) _ = press(g, game_mod.you, .clear);
        },
        .rally => if (ball(g) == null) {
            state.phase = .serve;
            state.wait = serve_wait;
        },
        .point => {
            state.wait -= dt;

            if (state.wait > 0) return;

            state.phase = .serve;
            state.wait = serve_wait * 0.7;
        },
    }
}

// Keep local input and the follow camera responsive between server packets.
// Only a new stroke rebuilds the flight, including after a mid-rally join.
pub fn sync(g: *Game, latest: *const shared.net.Snapshot, dt: f32) void {
    if (!hosted) return;
    const u = latest.badminton orelse return;
    const first = serial == null;
    // Reject stale confirmations, including a delayed rally packet after a point.
    if (packet_at) |last| {
        if (latest.time -% last > std.math.maxInt(u32) / 2 and g.match_phase != .results) return;
    }
    const changed = serial != u.serial;
    const new_packet = packet_at != latest.time;
    const fell = state.phase != .point or changed;
    if (first) {
        effects.reset();
        state = .{ .court = u.layout.court };
        half_length = u.layout.length;
        half_width = u.layout.width;
        spread = u.layout.spread;
        measure(state.court);
        g.yaw = facing(sideOfSlot(game_mod.you));
        g.pitch = 0;
    }
    if (changed) {
        net_press = null;
        if (u.phase == .serve and g.match_phase == .results) {
            g.yaw = facing(sideOfSlot(game_mod.you));
            state.cam_z = 0;
            state.best = 0;
            state.prism = .{};
            effects.reset();
        }
    }
    serial = u.serial;
    packet_at = latest.time;
    net_server = u.server;
    state.server = team.of(u.server);
    state.phase = u.phase;
    g.score = .{ latest.score[0], latest.score[1] };
    g.match_phase = latest.clock.phase;
    if (u.phase != .point and ballOf(g) == null) hold(g);
    state.hits = u.hits;
    state.held = u.phase == .serve;
    state.hitter = team.of(if (state.held) u.server else u.by);
    if (changed and state.held) @import("silk.zig").reset();
    if (changed and !state.held) {
        const served = (g.score[0] + g.score[1]) -| @as(u16, @intFromBool(u.phase == .point));
        state.prism.strikes = u.serial -% served -% 1;
        state.prism.strike(u.grade);
        state.last = state.flight;
        state.last_t = state.t;
        state.last_shot = state.shot;
        state.flight = u.flight();
        state.shot = u.shot;
        state.landing = state.flight.landing();
        state.hit_by = displaySlot(u.by);
        state.hit_age = u.age;
        state.hit_at = u.from;
        state.hit_way = state.flight.velocity(0).normalize();
        state.force = if (u.shot == .smash) 0.9 else 0.45;
        state.held_for = 0.055 + 0.04 * state.force;
        state.ideal = null;
        const own = u.by == game_mod.my_slot;
        const swing = &state.swings[state.hit_by];
        swing.* = .{ .live = true, .met = true, .at = u.from, .shot = u.shot, .stroke = u.stroke, .grade = u.grade, .t = shuttle.swing_s + u.age, .lead = shuttle.swing_s, .serve = u.hits == 1, .dash = swing.dash, .way = swing.way };
        if (u.phase == .rally and u.age < 0.2) {
            effects.hit(state.hit_by, u.from, state.flight.velocity(0));
            parry.strings(g, u.from, own, @backingInt(u.shot), 0.8 + state.force);
            if (own) {
                state.grade = u.grade;
                state.said = if (u.verdict == .net) "INTO THE NET" else named(u.shot, u.grade, u.hits == 1);
                state.call_t = 0;
                state.kmh = state.flight.velocity(0).length() * 3.6;
                state.nudge = 0.4 + 0.6 * state.force;
                state.own_spot = seenSpot(g, u.from);
            }
        }
    }

    switch (u.phase) {
        .serve => {
            state.wait = serve_wait - u.age;
            state.t = 0;
            if (ballOf(g)) |p| {
                p.pos = heldAt(g, serverSlot());
                p.vel = .{};
                p.lived = 0;
            }
        },
        .rally => {
            state.t = @min(state.flight.lasts(), if (new_packet) u.age else @min(u.age + 0.1, state.t + dt));
            if (ballOf(g)) |p| {
                p.pos = state.flight.at(state.t);
                p.vel = state.flight.velocity(state.t);
                p.owner = if (u.by == game_mod.my_slot) game_mod.local_owner else u.by;
                p.leg = state.t;
                p.spin += dt * (5 + p.vel.length() * 0.5);
                p.rally = @intCast(@min(255, state.hits));
            }
        },
        .point => {
            if (ballOf(g)) |p| p.active = false;
            state.winner = state.server;
            state.verdict = u.verdict;
            state.wait = point_wait - u.age;
            state.t = state.flight.lasts();
            state.fell = state.landing;
            state.best = @max(state.best, state.hits);
            if (fell and !first) pointEffects(g, state.fell, state.court.local(state.fell));
        },
    }
    tick(g, dt);
}

pub fn finished(g: *const Game) bool {
    return state.phase == .point and state.wait < point_wait * 0.3 and @max(g.score[0], g.score[1]) >= goal;
}

fn autoplay(g: *Game, c: *game_mod.Controls) void {
    const side = sideOfSlot(game_mod.you);
    const p = &state.plans[side];
    const mine = incoming(side) and p.ready and p.slot == game_mod.you;
    const reacting = incoming(side) and state.t < p.react;
    const goal_at = if (!mine) home(game_mod.you) else if (p.contact) |x| x.stand else state.landing;
    const to = goal_at.sub(g.player.pos);
    const far = to.flatLength();
    const front = math.flatDir(g.yaw);
    const way = if (far > 0.12 and !reacting) to.scale(@min(1, far * 3) / far) else Vec3{};

    c.* = .{ .forward = way.dot(front), .right = way.dot(front.cross(math.up)) };

    if (serving(game_mod.you)) {
        c.shots[@intFromFloat(g.rand() * 3.99)] = state.held and state.wait <= 0;

        return;
    }

    if (!mine or p.pressed) return;

    const slip = (@as(f32, @floatFromInt((state.hits * 7 + g.score[0] * 5 + g.score[1] * 3) % 11)) / 10 - 0.5) * 0.24;
    const t = arrival(g) orelse return;

    if (t > slip) return;

    p.pressed = true;
    c.right = if (state.hits % 3 == 0) 0 else if (state.hits % 2 == 0) 1 else -1;
    c.shots[@backingInt(if (p.miss == .none and p.button == .smash and p.contact.?.at.y - state.court.at.y < 1.85) .drive else p.button)] = true;
}

pub fn drive(g: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    if (chase(g)) g.pitch = std.math.clamp(g.pitch, -1.18, 0.48);

    if (auto and !hosted and playing(g)) {
        var own = c.*;
        const pressed = state.plans[sideOfSlot(game_mod.you)].pressed;

        autoplay(g, &own);
        state.plans[sideOfSlot(game_mod.you)].pressed = pressed;
        c.forward = own.forward;
        c.right = own.right;
    }

    const s = state.swings[game_mod.you];
    const slow: f32 = if (serving(game_mod.you) or state.phase == .point) 0.45 else if (s.live and s.since() > 0 and s.since() < 0.14) 0.3 else 1;

    c.* = .{ .forward = c.forward * slow, .right = c.right * slow, .jump = c.jump and state.phase == .rally, .shots = c.shots, .dash = c.dash, .third = c.third };

    if (c.third) {
        settings.badminton_third = !settings.badminton_third;
        g.pitch -= state.head;
        state.head = 0;
    }

    c.third = false;
}

pub fn filter(g: *Game, c: *game_mod.Controls) void {
    if (!active()) return;

    if (auto and !hosted and playing(g)) autoplay(g, c);

    var pressed: ?Button = null;

    for (&state.pressing, c.shots, 0..) |*was, now, i| {
        if (now and !was.*) pressed = @fromBackingInt(@intCast(i));

        was.* = now;
    }

    state.steer = .{ std.math.clamp(c.right, -1, 1), std.math.clamp(c.forward, -1, 1) };
    if (chase(g) and !auto) {
        const front = math.flatDir(g.yaw);
        const stick = front.scale(c.forward).add(front.cross(math.up).scale(c.right));
        const net = courtWay();
        state.steer = .{ std.math.clamp(stick.dot(net.cross(math.up)), -1, 1), std.math.clamp(stick.dot(net), -1, 1) };
    }

    if (pressed) |b| {
        state.queued = b;
        state.queue_t = 0;
    }

    const swing = &state.swings[game_mod.you];

    if (c.dash and !state.dashing and swing.dash > dash_rest and !swing.busy() and state.phase == .rally) {
        const front = math.flatDir(g.yaw);
        const stick = front.scale(c.forward).add(front.cross(math.up).scale(c.right));
        const own = incoming(sideOfSlot(game_mod.you));
        const spot = if (state.ideal) |i| i.stand else state.landing;
        const to: Vec3 = if (stick.flatLength() > 0.3) stick else if (own) spot.sub(g.player.pos) else front;

        swing.dash = 0;
        swing.way = (Vec3{ .x = to.x, .z = to.z }).normalize();
        parry.whoosh(g);
    }

    state.dashing = c.dash;

    var parried = false;

    if (state.queued) |b| {
        if (state.queue_t > 0.15 or !playing(g)) {
            state.queued = null;
        } else if (press(g, game_mod.you, b)) {
            if (hosted) {
                const at = state.court.local(swing.at);
                const shot = if (swing.serve) shuttle.serveShot(b) else shuttle.shotFor(b, swing.at.y - state.court.at.y, @abs(at[1]));
                const target = ownTarget(g, shot, swing.grade, swing.serve);
                const x = state.court.local(target)[0] / half_width;
                sequence +%= 1;
                net_press = .{
                    .seq = sequence,
                    .serial = serial orelse 0,
                    .button = b,
                    .x = @intFromFloat(std.math.clamp(x, -1, 1) * 127),
                    .sight = !chase(g),
                    .z = @intFromFloat(state.steer[1] * 127),
                };
            }
            state.queued = null;
            parried = true;
        }
    }

    c.* = .{ .parry = parried and !hosted };

    if (parried) g.parry.swat = .{};
}

fn glance(to: Vec3, pitch: f32) f32 {
    if (state.phase != .rally) return 0;

    return std.math.clamp(std.math.atan2(to.y, @max(0.6, to.flatLength())) - pitch - 0.3, 0, 0.5);
}

fn follow(g: *Game, dt: f32) void {
    const spot = state.court.local(g.player.pos);
    const near = @max(1, spot[1] * sign(sideOfSlot(game_mod.you)));
    const k = 1 - @exp(-dt * 7);

    if (state.cam_z == 0) {
        state.cam_x = spot[0] * 0.9;
        state.cam_z = near;
    }

    state.cam_x += (spot[0] * 0.9 - state.cam_x) * k;
    state.cam_z += (@min(near, half_length + 0.6) - state.cam_z) * k;

    const phone = touch.active();
    const wanted = if (ball(g)) |p| lifted(p.pos.add(p.vel.scale(if (phone) 0.18 else 0.14)), phone) else 0;
    const me = g.player.pos.sub(cameraSpot(state.cam_x, state.cam_z));
    const room = std.math.atan2(me.y + 0.7, @max(1, me.flatLength())) - cam_pitch + cam_edge;
    const assist = math.clamp01(2 * courtWay().dot(math.flatDir(g.yaw)) - 1) * math.clamp01(1 - @abs(g.pitch) * 4);
    const rise = assist * @min(wanted, @max(0, room) + if (phone) phone_widen else 0);
    const rate: f32 = if (phone and rise > state.cam_up) 9 else 6;

    state.cam_up += (rise - state.cam_up) * (1 - @exp(-dt * rate));

    if (chase(g)) {
        const arm = cameraArm(g);
        const length = arm.length();
        const hit = movement.raycast(world.pieces, pivotAt(), arm.scale(1 / length), length + thirdcam.margin);
        const allowed = thirdcam.pulled(if (hit) |h| h.t else null, length);
        state.cam_room = thirdcam.recover(state.cam_room, allowed / length, dt);
        state.head = 0;

        return;
    }

    if (state.hit_by == game_mod.you and state.hit_age < state.held_for + 0.05) return;

    const eye = g.player.eye();
    const above = if (ball(g)) |p| glance(p.pos.add(p.vel.scale(0.1)).sub(eye), g.pitch - state.head) else 0;
    const was = state.head;

    const speed: f32 = if (above > was) 7 else 3.5;

    state.head += (above - was) * (1 - @exp(-dt * speed));
    g.pitch += state.head - was;
}

const cam_back: f32 = 3.7;
const cam_high: f32 = 2.35;
const cam_pitch: f32 = -0.1;
const cam_tall: f32 = 56;
const cam_side: f32 = 0.7;
const cam_edge: f32 = std.math.degreesToRadians(cam_tall * 0.5 - 5);
const phone_tall: f32 = 48;
const phone_pitch: f32 = cam_pitch - std.math.degreesToRadians((cam_tall - phone_tall) * 0.5);
const phone_edge: f32 = std.math.degreesToRadians(phone_tall * 0.5 - 8);
const phone_widen: f32 = std.math.degreesToRadians((62 - phone_tall) * 0.5);

fn lifted(p: Vec3, phone: bool) f32 {
    const to = p.sub(cameraSpot(state.cam_x, state.cam_z));
    const edge = if (phone) phone_pitch + phone_edge else cam_pitch + cam_edge;
    const over = std.math.atan2(to.y, @max(2.5, to.flatLength())) - edge;
    // The phone camera tilts and widens together so the lower edge stays on the court.
    const rise = if (phone) @max(over * 0.5, over - phone_widen) else over;

    return std.math.clamp(rise, 0, 0.42);
}

fn courtWay() Vec3 {
    return state.court.along.scale(-sign(sideOfSlot(game_mod.you)));
}

fn cameraSpot(x: f32, z: f32) Vec3 {
    return state.court.spot(x, (z + cam_back) * sign(sideOfSlot(game_mod.you))).add(courtWay().cross(math.up).normalize().scale(cam_side)).add(.{ .y = cam_high });
}

fn pivotAt() Vec3 {
    return state.court.spot(state.cam_x, state.cam_z * sign(sideOfSlot(game_mod.you))).add(.{ .y = 1.25 });
}

fn cameraArm(g: *const Game) Vec3 {
    const tilt = std.math.clamp(g.pitch, -1.18, 0.48);
    return orbitOffset(g.yaw, tilt, cam_back, cam_high - 1.25).add(state.hit_way.scale(0.1 * state.nudge));
}

fn orbitOffset(yaw: f32, pitch: f32, back: f32, height: f32) Vec3 {
    const flat = math.flatDir(yaw);
    const right = flat.cross(math.up);
    const forward = math.lookDir(yaw, pitch);
    return right.scale(cam_side).sub(forward.scale(back)).add(right.cross(forward).scale(height));
}

pub fn view(g: *const Game, eye: Vec3) ?game_mod.View {
    if (!active() or g.racing or !chase(g) or g.dead > 0 or (hosted and serial == null)) return null;

    const side = sign(sideOfSlot(game_mod.you));
    const tilt = std.math.clamp(g.pitch, -1.18, 0.48);
    const at = pivotAt().add(cameraArm(g).scale(state.cam_room));
    const focus = @max(1, state.cam_z + 0.6 * half_length + cam_back);
    const turn = std.math.atan2(0.3 * state.cam_x * side + cam_side * 0.5, focus);
    const flat = math.flatDir(g.yaw + turn);
    const phone = touch.active();
    const pitch = (if (phone) phone_pitch else cam_pitch) + state.cam_up + tilt;
    const tall = if (phone) phone_tall + 2 * std.math.radiansToDegrees(@min(state.cam_up, phone_widen)) else cam_tall;
    const forward = flat.scale(@cos(pitch)).add(.{ .y = @sin(pitch) });
    const right = forward.cross(math.up).normalize();
    const shoulder = at.sub(eye);

    return .{
        .eye = eye,
        .forward = forward,
        .right = right,
        .up = right.cross(forward),
        .muzzle = eye,
        .poise = eye,
        .steady = forward,
        .shoulder = shoulder,
        .shoulder_distance = shoulder.length(),
        .shoulder_frame = 1,
        .shoulder_width = thirdcam.widthFor(tall, @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight())))),
    };
}

pub fn title(g: *const Game) ?struct { text: [:0]const u8, mine: bool } {
    if (!playing(g)) return null;

    const us = sideOfSlot(game_mod.you);

    return switch (state.phase) {
        .serve => .{ .text = if (serving(game_mod.you)) "YOUR SERVE" else if (state.server == us) "TEAMMATE SERVES" else "THEIR SERVE", .mine = state.server == us },
        .point => .{ .text = if (state.winner == us) "POINT" else "POINT LOST", .mine = state.winner == us },
        .rally => null,
    };
}

pub fn help(g: *const Game) ?[:0]const u8 {
    if (!playing(g)) return null;

    return switch (state.phase) {
        .serve => if (serving(game_mod.you)) "ANY SHOT BUTTON SERVES   HOLD LEFT OR RIGHT TO AIM" else null,
        .point, .rally => null,
    };
}

pub fn verdict(g: *const Game) ?struct { text: [:0]const u8, at: Vec3, mine: bool, k: f32, alpha: f32 } {
    if (!playing(g) or state.phase != .point) return null;

    const t = sincePoint();

    return .{
        .text = switch (state.verdict) {
            .in => "IN",
            .out => "OUT",
            .net => "NET",
        },
        .at = state.fell.add(.{ .y = 0.9 }),
        .mine = state.winner == sideOfSlot(game_mod.you),
        .k = math.clamp01(t / 0.12),
        .alpha = math.clamp01((1.6 - t) * 4),
    };
}

fn named(shot: Shot, grade: Grade, first: bool) [:0]const u8 {
    if (first) return "SERVE";

    return switch (grade) {
        .perfect => switch (shot) {
            .smash => "PERFECT SMASH",
            .clear => "PERFECT CLEAR",
            .lift => "PERFECT LIFT",
            .drop => "PERFECT DROP",
            .net => "PERFECT NET SHOT",
            .drive => "PERFECT DRIVE",
        },
        .good => switch (shot) {
            .smash => "SMASH",
            .clear => "CLEAR",
            .lift => "LIFT",
            .drop => "DROP",
            .net => "NET SHOT",
            .drive => "DRIVE",
        },
        .early => "TOO EARLY",
        .late => "TOO LATE",
    };
}

pub fn call(g: *const Game) ?struct { text: [:0]const u8, grade: Grade, kmh: f32, alpha: f32 } {
    if (!playing(g) or state.call_t >= call_s) return null;

    return .{ .text = state.said, .grade = state.grade, .kmh = state.kmh, .alpha = math.clamp01((call_s - state.call_t) * 4) };
}

fn flown(shot: Shot, from: Vec3, to: Vec3, hits: u16, grade: Grade) shuttle.Flight {
    const a = state.court.local(from)[1];
    const b = state.court.local(to)[1];
    const far = to.sub(from).flatLength();

    return shuttle.send(shot, from, 0, to, far * @abs(a) / (@abs(a) + @abs(b)), hits, grade, 0);
}

fn sized(size: shuttle.Size) void {
    half_length = size.half_length;
    half_width = size.half_width;
}

test "rally lights advance on contact and preserve the last sixteen landings" {
    var lights = Prism{};
    lights.strike(.perfect);
    try std.testing.expect(lights.perfect);
    for (0..17) |i| {
        const f: f32 = @floatFromInt(i);
        lights.land(.{ .x = f }, f);
        lights.strike(.good);
    }
    try std.testing.expect(!lights.perfect);
    try std.testing.expectEqual(@as(usize, 16), lights.count);
    try std.testing.expectEqual(@as(f32, 16), lights.marks[0].at.x);
    try std.testing.expectEqual(style.rgb(.copper), lights.marks[1].tint);
    try std.testing.expectEqual(style.rgb(.copper), lights.marks[0].tint);
}

test "a lob lands where it is aimed and clears the net" {
    state = .{};
    sized(shuttle.squad);

    const from = state.court.spot(2, -5).add(.{ .y = 2.2 });

    for (0..20) |n| {
        const to = within(-3, 6.8, 1);
        const f = flown(.clear, from, to, @intCast(n), .perfect);

        try std.testing.expect(f.landing().distance(to) < 0.35);
    }
}

test "rallies get faster and bots miss more, inside their limits" {
    for (0..60) |i| {
        const n: u16 = @intCast(i);

        try std.testing.expect(shuttle.paceOf(.drive, n + 1, .good) >= shuttle.paceOf(.drive, n, .good));
        try std.testing.expect(shuttle.paceOf(.drive, n, .perfect) < 1.2);
        try std.testing.expect(returnChance(n + 1) <= returnChance(n));
        try std.testing.expect(returnChance(n) >= 0.6);
    }
}

test "the side a ball lands on loses the point and players stand on their own side" {
    state = .{};
    sized(shuttle.squad);

    try std.testing.expectEqual(@as(u8, 0), state.court.sideOf(state.court.spot(1, -4)));
    try std.testing.expectEqual(@as(u8, 1), state.court.sideOf(state.court.spot(1, 4)));

    for (0..6) |i| {
        const slot: u8 = @intCast(i);

        try std.testing.expectEqual(sideOfSlot(slot), state.court.sideOf(home(slot)));
        try std.testing.expect(state.court.holds(home(slot), .{ .half_length = half_length, .half_width = half_width }));
    }
}

test "every shot comes down inside the court where a player can hit it out of the air" {
    state = .{};
    defer sized(shuttle.squad);

    for ([_]shuttle.Size{ shuttle.single, shuttle.squad }) |size| {
        sized(size);

        for (std.enums.values(Shot)) |shot| {
            for (0..20) |n| {
                const from = state.court.spot((@as(f32, @floatFromInt(n % 4)) / 3 - 0.5) * half_width, -4).add(.{ .y = if (shot == .smash) 2.7 else if (shot == .lift or shot == .net) 0.8 else 2.2 });
                const to = within(if (n % 2 == 0) half_width else -half_width, deepOf(shot), 1);
                const f = flown(shot, from, to, @intCast(n), .perfect);
                const c = shuttle.contact(&f, .{ .body = to, .ahead = .{ .z = -1 }, .net = state.court.spot(to.x, 0), .from = 0.1, .now = 0 });

                try std.testing.expect(state.court.holds(f.landing(), .{ .half_length = half_length, .half_width = half_width }));
                try std.testing.expect(c != null);
                try std.testing.expect(c.?.at.z > 0);
            }
        }
    }
}

test "a serve from anywhere up to the net goes over it and lands inside" {
    state = .{};
    sized(shuttle.squad);

    for (0..14) |n| {
        const back = 1.2 + @as(f32, @floatFromInt(n)) * 0.45;
        const from = state.court.spot(1, -back).add(.{ .y = 0.98 });

        for ([_]Shot{ .drive, .lift, .net }) |shot| {
            const f = flown(shot, from, within(-2, if (shot == .lift) 6.6 else 4, 1), 0, .good);

            try std.testing.expect(f.landing().z > 0);
            try std.testing.expect(state.court.holds(f.landing(), .{ .half_length = half_length, .half_width = half_width }));
        }
    }
}

test "timing is graded early, perfect and late, and touch gets more room" {
    try std.testing.expectEqual(Grade.perfect, shuttle.gradeOf(0.02, 1));
    try std.testing.expectEqual(Grade.good, shuttle.gradeOf(-0.08, 1));
    try std.testing.expectEqual(Grade.early, shuttle.gradeOf(-0.15, 1));
    try std.testing.expectEqual(Grade.late, shuttle.gradeOf(0.15, 1));
    try std.testing.expectEqual(Grade.good, shuttle.gradeOf(0.15, touch_ease));
}

test "tennis camera keeps horizontal and vertical look through movement and view changes" {
    const saved = .{ on, settings.badminton_third, auto, game_mod.online, hosted };
    defer {
        on, settings.badminton_third, auto, game_mod.online, hosted = saved;
    }
    on = true;
    auto = false;
    hosted = false;
    game_mod.online = false;
    settings.badminton_third = true;
    const g = try std.testing.allocator.create(Game);
    defer std.testing.allocator.destroy(g);
    g.* = Game.init(17);
    g.yaw = 0.9;
    g.pitch = -0.23;
    g.turn(0.4, -0.12);
    const yaw = g.yaw;
    const pitch = g.pitch;
    for (0..24) |i| {
        var c: game_mod.Controls = .{ .forward = 1, .third = i == 10 or i == 12 };
        drive(g, &c);
        try std.testing.expectApproxEqAbs(yaw, g.yaw, 0.001);
        try std.testing.expectApproxEqAbs(pitch, g.pitch, 0.001);
    }
    try std.testing.expect(chase(g));
    const arm = orbitOffset(yaw, pitch, cam_back, 1.1);
    const other = orbitOffset(yaw + std.math.pi, pitch, cam_back, 1.1);
    try std.testing.expect(arm.y > 1.1);
    try std.testing.expect(arm.add(other).flatLength() < 0.001);
}
