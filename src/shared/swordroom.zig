const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const movement = @import("movement.zig");
const path = @import("swordpath.zig");
const place = @import("courtplace.zig");

const Vec3 = math.Vec3;

pub const max_fighters = 8;
pub const none: u8 = 255;
pub const tick = movement.dt;
pub const max_hp: f32 = 100;
pub const max_guard: f32 = 100;
pub const duel_goal: u8 = 3;
pub const brawl_goal: u8 = 10;
pub const intro_s: f32 = 1.8;
pub const over_s: f32 = 3.2;
pub const finale_s: f32 = 7.2;
pub const back_s: f32 = 2.6;
pub const round_s: f32 = 99;
pub const brawl_s: f32 = 300;
pub const perfect_s: f32 = 0.15;
const mash_perfect_s: f32 = 0.07;
const mash_s: f32 = 0.35;
const buffer_s: f32 = 0.26;
const hold_s: f32 = 0.16;
const late_chain_s: f32 = 0.35;
const counter_s: f32 = 0.7;
const guard_up_s: f32 = 0.05;
const turn_s: f32 = 0.12;
const body_radius: f32 = 0.42;
const body_low: f32 = 0.3;
const body_high: f32 = 1.55;
const clash_s: f32 = 0.09;
const lock_reach: f32 = 16;
const warp: f32 = 1.8;
pub const finisher_reach: f32 = 2.4;
const finisher_gap: f32 = 1.35;
pub const finisher_hits = [2]f32{ 0.66, 1.15 };
const first_cut: f32 = 20;
const last_cut: f32 = 34;
const walk_speed: f32 = 3.3;
const run_speed: f32 = 6.2;
const accel: f32 = 30;
const brake: f32 = 23;
const jump_speed: f32 = 7.4;
const apart: f32 = 0.78;
const slow_pace: f32 = 0.35;

pub const Mode = enum(u8) { duel, brawl };

pub const Kit = enum(u8) {
    shield,
    long,

    pub fn pace(k: Kit) f32 {
        return if (k == .long) 1.12 else 1;
    }

    pub fn blade(k: Kit) f32 {
        return if (k == .long) 1.35 else 0.95;
    }

    pub fn power(k: Kit) f32 {
        return if (k == .long) 1.2 else 1;
    }

    pub fn gap(k: Kit) f32 {
        return if (k == .long) 1.75 else 1.4;
    }

    fn cost(k: Kit) f32 {
        return if (k == .long) 1.25 else 1;
    }
};

pub const Arsenal = struct {
    pub const names = [_][:0]const u8{ "Sword + shield", "Long sword", "Tempest saber", "Talon axe + shield", "Sunfall mace + shield", "Breaker hammer", "Northstar glaive" };
    pub const kits = [_]Kit{ .shield, .long, .long, .shield, .shield, .long, .long };
    pub const files = [_][]const u8{ "blade_short", "blade_long", "tempest", "talon", "sunfall", "breaker", "northstar" };

    pub fn resolve(kit: Kit, id: u8) u8 {
        const steel = id & 15;

        return if (steel < kits.len and kits[steel] == kit) steel else @intFromBool(kit == .long);
    }

    pub const elements = [_][:0]const u8{ "Plasma", "Flame", "Water", "Void", "Venom", "Ice", "Flash", "Bloom", "Crimson", "Ink" };

    pub fn element(id: u8) ?u8 {
        const n = id >> 4;

        return if (n == 0 or n > elements.len) null else n - 1;
    }

    pub fn dressed(steel: u8, choice: u8) u8 {
        return (steel & 15) | (@as(u8, @min(choice, elements.len)) << 4);
    }

    // Grip to tip, in metres. The shared long-kit animation was authored
    // with the full polearm span. Keep that span for Breaker and Northstar.
    pub const sword_length: f32 = 1.13;

    pub fn reach(steel: u8) f32 {
        return switch (steel) {
            1, 2 => sword_length,
            else => kits[steel].blade(),
        };
    }

    pub fn bot(kit: Kit, slot: usize, others: []const u8, roll: u32) u8 {
        const ids = if (kit == .shield) [_]u8{ 3, 4, 0, 3 } else [_]u8{ 2, 5, 6, 1 };
        const steel = ids[(slot / 2 + (roll >> 10)) % ids.len];
        var taken: u16 = 0;

        for (others) |id| {
            if (element(id)) |n| taken |= @as(u16, 1) << @intCast(n);
        }

        const free: u32 = @intCast(elements.len - @popCount(taken));

        if (free == 0) return dressed(steel, @intCast(roll % elements.len + 1));

        var skip = roll % free;

        for (0..elements.len) |n| {
            if (taken >> @intCast(n) & 1 == 1) continue;
            if (skip == 0) return dressed(steel, @intCast(n + 1));

            skip -= 1;
        }

        unreachable;
    }
};

test "sword: a chosen element travels with the weapon and never changes its reach" {
    for (Arsenal.kits, 0..) |kit, i| {
        const steel: u8 = @intCast(i);

        try std.testing.expectEqual(@as(?u8, null), Arsenal.element(steel));

        for (0..Arsenal.elements.len) |n| {
            const id = Arsenal.dressed(steel, @intCast(n + 1));

            try std.testing.expectEqual(steel, Arsenal.resolve(kit, id));
            try std.testing.expectEqual(@as(?u8, @intCast(n)), Arsenal.element(id));
            try std.testing.expectEqual(id, Arsenal.dressed(Arsenal.resolve(kit, id), id >> 4));
        }
    }
}

test "sword: every bot carries an element nobody else in the match has" {
    for (0..Arsenal.elements.len) |own| {
        const you = Arsenal.dressed(0, @intCast(own + 1));

        for (0..200) |roll| {
            var held = [_]u8{ you, 0, 0, 0 };

            for (1..held.len) |i| {
                held[i] = Arsenal.bot(if (i % 2 == 0) .shield else .long, i, held[0..i], @intCast(roll * i));

                const mine = Arsenal.element(held[i]) orelse return error.TestUnexpectedResult;

                for (held[0..i]) |other| try std.testing.expect(Arsenal.element(other).? != mine);
            }
        }
    }
}

test "sword: invalid or incompatible weapon choices keep the kit's reach" {
    try std.testing.expectEqual(Arsenal.names.len, Arsenal.files.len);
    try std.testing.expectEqual(Arsenal.names.len, Arsenal.kits.len);
    for ([_]Kit{ .shield, .long }) |kit| {
        for (0..256) |i| {
            const id: u8 = @intCast(i);
            const actual = Arsenal.resolve(kit, id);
            try std.testing.expectEqual(kit, Arsenal.kits[actual]);
            if (i < Arsenal.kits.len and Arsenal.kits[i] == kit) try std.testing.expectEqual(id, actual);
        }
    }
}

pub const Act = enum(u8) {
    idle,
    light1,
    light2,
    light3,
    light4,
    charge,
    heavy,
    thrust,
    jumpcut,
    dodge,
    block,
    blocked,
    bash,
    counter,
    hurt,
    recoil,
    stagger,
    broken,
    finisher,
    finished,
    fall,
    win,
    dashcut,
    risecut,
    spincut,
    slam,
    aloft,

    pub fn cuts(a: Act) bool {
        return switch (a) {
            .light1, .light2, .light3, .light4, .heavy, .thrust, .jumpcut, .counter, .dashcut, .risecut, .spincut, .slam => true,
            else => false,
        };
    }

    pub fn strikes(a: Act) bool {
        return a.cuts() or a == .bash;
    }

    pub fn helpless(a: Act) bool {
        return switch (a) {
            .hurt, .recoil, .stagger, .broken, .finished, .fall, .aloft => true,
            else => false,
        };
    }

    pub fn guards(a: Act) bool {
        return a == .block or a == .blocked;
    }

    fn strong(a: Act) bool {
        return a == .heavy or a == .light4 or a == .jumpcut or a == .counter or a == .spincut or a == .slam;
    }

    pub fn special(a: Act) bool {
        return switch (a) {
            .dashcut, .risecut, .spincut, .slam => true,
            else => false,
        };
    }

    pub fn leaps(a: Act) bool {
        return a == .jumpcut or a == .slam;
    }

    pub fn toll(a: Act) f32 {
        return switch (a) {
            .dashcut => 16,
            .risecut => 22,
            .slam => 24,
            .spincut => 26,
            else => 0,
        };
    }

    fn chained(a: Act) Act {
        return switch (a) {
            .light1, .counter, .blocked, .spincut => .light2,
            .light2 => .light3,
            .light3 => .light4,
            else => .light1,
        };
    }
};

const never: f32 = 99;

pub const Spec = struct {
    open: f32 = never,
    close: f32 = never,
    aim: f32 = never,
    chain: f32 = never,
    cancel: f32 = never,
    end: f32,
    damage: f32 = 0,
    guard: f32 = 0,
};

fn base(act: Act) Spec {
    return switch (act) {
        .idle => .{ .chain = 0, .cancel = 0, .end = never },
        .light1 => .{ .open = 0.2, .close = 0.29, .aim = 0.24, .chain = 0.33, .cancel = 0.33, .end = 0.62, .damage = 9, .guard = 13 },
        .light2 => .{ .open = 0.17, .close = 0.26, .aim = 0.21, .chain = 0.31, .cancel = 0.31, .end = 0.6, .damage = 9, .guard = 13 },
        .light3 => .{ .open = 0.19, .close = 0.29, .aim = 0.235, .chain = 0.35, .cancel = 0.35, .end = 0.66, .damage = 10, .guard = 14 },
        .light4 => .{ .open = 0.3, .close = 0.41, .aim = 0.35, .cancel = 0.56, .end = 0.86, .damage = 15, .guard = 22 },
        .charge => .{ .cancel = 0, .end = never },
        .heavy => .{ .open = 0.13, .close = 0.24, .aim = 0.18, .cancel = 0.46, .end = 0.76, .damage = 20, .guard = 30 },
        .thrust => .{ .open = 0.21, .close = 0.33, .aim = 0.26, .chain = 0.45, .cancel = 0.48, .end = 0.72, .damage = 14, .guard = 18 },
        .jumpcut => .{ .open = 0.12, .close = land_at + 0.1, .aim = 0.2, .cancel = 0.26, .end = 0.38, .damage = 18, .guard = 26 },
        .dodge => .{ .chain = 0.26, .cancel = 0.3, .end = 0.42 },
        .block => .{ .chain = 0, .cancel = 0, .end = never },
        .blocked => .{ .chain = 0.2, .cancel = 0, .end = 0.28 },
        .bash => .{ .open = 0.17, .close = 0.26, .aim = 0.21, .chain = 0.38, .cancel = 0.42, .end = 0.62, .damage = 4, .guard = 34 },
        .counter => .{ .open = 0.11, .close = 0.2, .aim = 0.15, .chain = 0.33, .cancel = 0.33, .end = 0.64, .damage = 20, .guard = 20 },
        .hurt => .{ .cancel = 0.2, .end = 0.34 },
        .recoil => .{ .cancel = 0.48, .end = 0.52 },
        .stagger => .{ .end = 0.7 },
        .broken => .{ .end = 1.9 },
        .finisher, .finished => .{ .end = 1.7 },
        .fall, .win => .{ .end = 1.4 },
        .dashcut => .{ .open = 0.2, .close = 0.34, .aim = 0.26, .chain = 0.54, .cancel = 0.58, .end = 0.86, .damage = 16, .guard = 20 },
        .risecut => .{ .open = 0.16, .close = 0.28, .aim = 0.22, .chain = 0.38, .cancel = 0.52, .end = 0.82, .damage = 10, .guard = 16 },
        .spincut => .{ .open = 0.22, .close = 0.56, .aim = 0.3, .chain = 0.74, .cancel = 0.78, .end = 1, .damage = 14, .guard = 20 },
        .slam => .{ .open = 0.3, .close = 0.4, .aim = 0.3, .cancel = 0.72, .end = 0.96, .damage = 22, .guard = 36 },
        .aloft => .{ .cancel = 0.62, .end = 1 },
    };
}

pub fn spec(kit: Kit, act: Act) Spec {
    var s = base(act);

    if (kit == .shield or !act.strikes()) return s;

    const k = kit.pace();

    s.open *= k;
    s.close *= k;
    s.aim *= k;
    s.chain *= k;
    s.cancel *= k;
    s.end *= k;
    s.damage *= kit.power();
    s.guard *= kit.power();

    return s;
}

pub fn cutting(kit: Kit, act: Act, t: f32) bool {
    if (!act.cuts()) return false;

    const s = spec(kit, act);

    return t >= s.open - 0.03 and t <= s.close + 0.03;
}

pub const charge_min: f32 = 0.18;
pub const charge_red: f32 = 0.7;
pub const charge_max: f32 = 0.9;
pub const land_at: f32 = 0.2;
pub const slam_reach: f32 = 2.5;
pub const aloft_at: f32 = 0.3;
pub const juggles: u8 = 3;

pub const Button = struct {
    pub const attack: u8 = 1;
    pub const block: u8 = 2;
    pub const dodge: u8 = 4;
    pub const jump: u8 = 8;
    pub const bash: u8 = 16;
    pub const heavy: u8 = 32;
    pub const swap: u8 = 64;
    pub const special: u8 = 128;

    const spin: u8 = 3;
    const rise: u8 = 5;
};

pub const Input = struct {
    x: i8 = 0,
    z: i8 = 0,
    yaw: u16 = 0,
    held: u8 = 0,

    pub fn of(right: f32, forward: f32, yaw: f32, held: u8) Input {
        const turns = @mod(yaw / std.math.tau, 1);

        return .{
            .x = @trunc(std.math.clamp(@round(right * 100), -100, 100)),
            .z = @trunc(std.math.clamp(@round(forward * 100), -100, 100)),
            .yaw = @truncate(@as(u32, @trunc(@round(turns * 65536)))),
            .held = held,
        };
    }

    pub fn look(in: Input) f32 {
        return @as(f32, @floatFromInt(in.yaw)) / 65536 * std.math.tau;
    }

    pub fn way(in: Input) Vec3 {
        const forward = math.flatDir(in.look());
        const right = forward.cross(math.up);
        const out = forward.scale(@as(f32, @floatFromInt(in.z)) / 100).add(right.scale(@as(f32, @floatFromInt(in.x)) / 100));
        const long = out.length();

        return if (long > 1) out.scale(1 / long) else out;
    }

    pub fn has(in: Input, button: u8) bool {
        return in.held & button != 0;
    }
};

pub const Kind = enum(u8) { swing, warn, hit, block, perfect, clash, wall, slip, bash, broken, finisher, land, step, fall, round };

pub const Event = struct {
    kind: Kind = .swing,
    by: u8 = none,
    to: u8 = none,
    at: Vec3 = .{},
    dir: Vec3 = .{ .z = 1 },
    strength: f32 = 0,
    act: Act = .idle,
    red: bool = false,
    serial: u8 = 0,
    seq: u16 = 0,
};

pub const Fighter = struct {
    used: bool = false,
    bot: bool = false,
    kit: Kit = .shield,
    weapon: u8 = 0,
    act: Act = .idle,
    t: f32 = 0,
    was: f32 = 0,
    prev: Act = .idle,
    prev_t: f32 = 0,
    since: f32 = 0,
    serial: u8 = 0,
    body: movement.Player = .{ .pos = .{} },
    from: Vec3 = .{},
    flat: Vec3 = .{},
    push: Vec3 = .{},
    yaw: f32 = 0,
    dir: f32 = 0,
    way: Vec3 = .{},
    foe: u8 = none,
    hp: f32 = max_hp,
    guard: f32 = max_guard,
    guard_wait: f32 = 0,
    charge: f32 = 0,
    red: bool = false,
    run: bool = false,
    freeze: f32 = 0,
    slow: f32 = 0,
    open: f32 = 0,
    held: u8 = 0,
    want: u8 = 0,
    want_t: f32 = 0,
    attack_t: f32 = 0,
    block_t: f32 = 9,
    block_gap: f32 = 9,
    combo: Act = .idle,
    combo_t: f32 = 0,
    drive: f32 = 1,
    mark: u8 = 0,
    walled: bool = false,
    lands: u8 = 0,
    dead_t: f32 = 0,
    grace: f32 = 0,
    wins: u8 = 0,
    kills: u8 = 0,
    deaths: u8 = 0,

    const aimed = 0x80;
    const charged = 0x40;
    const sector = std.math.tau / 64.0;

    fn queue(f: *Fighter, button: u8, in: Input) void {
        f.want = button;
        f.want_t = buffer_s;
        if (f.bot or (button != Button.attack and button != Button.heavy)) return;
        const wish = in.way();
        if (wish.flatLength() < 0.25) return;
        const angle = @mod(std.math.atan2(wish.x, wish.z), std.math.tau);
        const heading: u8 = @intFromFloat(@round(angle / sector));
        f.want = aimed | (heading & 63);
        if (button == Button.heavy) f.want |= charged;
    }

    fn pending(f: *const Fighter) u8 {
        if (f.want & aimed == 0) return f.want;
        return if (f.want & charged == 0) Button.attack else Button.heavy;
    }

    pub fn affords(f: *const Fighter, act: Act) bool {
        return f.guard > act.toll() + 1;
    }

    fn spend(f: *Fighter, act: Act) bool {
        if (!f.affords(act)) return false;

        f.guard -= act.toll();
        f.guard_wait = @max(f.guard_wait, 0.7);

        return true;
    }

    pub fn alive(f: *const Fighter) bool {
        return f.used and f.hp > 0;
    }

    pub fn eye(f: *const Fighter) Vec3 {
        return f.body.pos.add(.{ .y = 1.25 });
    }

    pub fn pace(f: *const Fighter) f32 {
        return if (f.freeze > 0) 0 else if (f.slow > 0) slow_pace else 1;
    }

    pub fn sheltered(f: *const Fighter) bool {
        return f.grace > 0 or f.act == .finisher or f.act == .finished or f.act == .fall or f.act == .win;
    }

    pub fn place(f: *const Fighter, p: Vec3) Vec3 {
        const z = math.flatDir(f.yaw);
        const x = math.up.cross(z);

        return f.body.pos.add(x.scale(p.x)).add(z.scale(p.z)).add(.{ .y = p.y });
    }

    pub fn spacing(f: *const Fighter) f32 {
        return f.kit.gap() - (f.kit.blade() - Arsenal.reach(Arsenal.resolve(f.kit, f.weapon)));
    }

    pub fn blade(f: *const Fighter, t: f32) path.Frame {
        const local = path.forWeapon(Arsenal.resolve(f.kit, f.weapon), f.act, t);

        return .{ .hilt = f.place(local.hilt), .tip = f.place(local.tip) };
    }
};

pub const Arena = struct {
    at: Vec3 = .{},
    radius: f32 = 12,
    yaw: f32 = 0,
};

pub const Phase = enum(u8) { waiting, intro, fight, over, done };

const Contact = struct { by: u8, to: u8, at: Vec3, dir: Vec3 };

pub const event_ring = 32;

pub const Match = struct {
    mode: Mode = .duel,
    arena: Arena = .{},
    phase: Phase = .waiting,
    phase_t: f32 = 0,
    round: u8 = 0,
    winner: u8 = none,
    frame: u32 = 0,
    fighters: [max_fighters]Fighter = @splat(.{}),
    late: [max_fighters]f32 = @splat(0),
    events: [event_ring]Event = @splat(.{}),
    total: u16 = 0,

    pub fn init(mode: Mode, arena: Arena) Match {
        return .{ .mode = mode, .arena = arena };
    }

    pub fn goal(m: *const Match) u8 {
        return if (m.mode == .duel) duel_goal else brawl_goal;
    }

    pub fn capacity(mode: Mode) usize {
        return if (mode == .duel) 2 else max_fighters;
    }

    pub fn seat(m: *Match, slot: usize, kit: Kit, weapon: u8, bot: bool) void {
        m.fighters[slot] = .{ .used = true, .bot = bot, .kit = kit, .weapon = weapon };
        m.stand(slot, slot);
    }

    pub fn leave(m: *Match, slot: usize) void {
        m.fighters[slot].used = false;
    }

    pub fn home(m: *const Match, seat_at: usize) struct { pos: Vec3, yaw: f32 } {
        const n: f32 = @floatFromInt(capacity(m.mode));
        const out: f32 = if (m.mode == .duel) 3.1 else @min(m.arena.radius - 2, 8.5);
        const angle = m.arena.yaw + @as(f32, @floatFromInt(seat_at)) / n * std.math.tau;
        const at = m.arena.at.add(math.flatDir(angle).scale(-out));

        const floor = place.floorAt(at.x, at.z, at.y) orelse at.y;

        return .{ .pos = .{ .x = at.x, .y = floor + 0.1, .z = at.z }, .yaw = wrap(angle) };
    }

    fn stand(m: *Match, slot: usize, seat_at: usize) void {
        const f = &m.fighters[slot];
        const at = m.home(seat_at);

        f.* = .{
            .used = true,
            .bot = f.bot,
            .kit = f.kit,
            .weapon = f.weapon,
            .wins = f.wins,
            .kills = f.kills,
            .deaths = f.deaths,
            .serial = f.serial +% 1,
            .held = f.held,
            .body = movement.Player.spawn(at.pos),
            .from = at.pos,
            .yaw = at.yaw,
        };
    }

    pub fn begin(m: *Match) void {
        for (&m.fighters) |*f| {
            f.wins = 0;
            f.kills = 0;
            f.deaths = 0;
        }

        m.round = 0;
        m.winner = none;
        m.opening();
    }

    fn opening(m: *Match) void {
        m.phase = .intro;
        m.phase_t = 0;
        m.round += 1;
        m.winner = none;

        for (&m.fighters, 0..) |*f, i| {
            if (f.used) m.stand(i, i);
        }

        m.emit(.{ .kind = .round, .at = m.arena.at, .strength = 0 });
    }

    pub fn felled(m: *const Match) bool {
        if (m.mode != .duel or (m.phase != .over and m.phase != .done) or m.winner > 1) return false;

        const loser = &m.fighters[1 - m.winner];

        return loser.used and loser.hp <= 0;
    }

    pub fn rest(m: *const Match) f32 {
        return if (m.felled()) finale_s else over_s;
    }

    pub fn left(m: *const Match) f32 {
        const all: f32 = if (m.mode == .duel) round_s else brawl_s;

        return if (m.phase == .fight) @max(0, all - m.phase_t) else if (m.phase == .intro) all else 0;
    }

    pub fn emit(m: *Match, e: Event) void {
        var out = e;

        out.seq = m.total;
        if (e.by < max_fighters) out.serial = m.fighters[e.by].serial;
        m.events[m.total % event_ring] = out;
        m.total +%= 1;
    }

    pub fn step(m: *Match, inputs: *const [max_fighters]Input, pieces: []const map.Piece) void {
        const pads = movement.pads;

        movement.pads = false;
        defer movement.pads = pads;

        m.frame +%= 1;
        m.phase_t += tick;

        for (&m.fighters, 0..) |*f, i| {
            if (!f.used) continue;

            m.aim(i, inputs[i]);
            m.press(i, inputs[i]);
        }

        for (&m.fighters, 0..) |*f, i| {
            if (!f.used) continue;

            m.clock(i);
            m.move(i, inputs[i], pieces);
        }

        m.part();
        m.contacts(pieces);
        m.finish();
        m.referee();
    }

    fn aim(m: *Match, i: usize, in: Input) void {
        const f = &m.fighters[i];
        const swapped = in.has(Button.swap) and f.held & Button.swap == 0;

        if (f.act == .finisher or f.act == .finished) return;

        if (f.foe != none) {
            const o = &m.fighters[f.foe];

            if (!o.alive() or o.body.pos.sub(f.body.pos).flatLength() > lock_reach) f.foe = none;
        }

        if (!f.bot and (f.act.cuts() or f.act == .charge)) return;
        if (f.foe != none and !swapped) {
            if (f.bot or f.act.strikes() or math.flatDir(in.look()).dot(flatTo(f, &m.fighters[f.foe])) > 0.45) return;
            f.foe = none;
        }

        m.targetIn(i, math.flatDir(in.look()), 0.55);
    }

    fn targetIn(m: *Match, i: usize, look: Vec3, spread: f32) void {
        const f = &m.fighters[i];
        const old = f.foe;
        var best: f32 = 1e9;

        for (&m.fighters, 0..) |*o, j| {
            if (j == i or !o.alive() or j == old) continue;

            const to = o.body.pos.sub(f.body.pos);
            const far = to.flatLength();

            if (far > lock_reach) continue;

            const turned = 1 - (Vec3{ .x = to.x, .z = to.z }).normalize().dot(look);
            if (!f.bot and turned > spread) continue;
            const cost = far * (1 + turned * 1.2);

            if (cost >= best) continue;

            best = cost;
            f.foe = @intCast(j);
        }
    }

    fn direct(m: *Match, i: usize, in: Input) void {
        const f = &m.fighters[i];
        if (f.bot) return;
        const aimed = f.want & Fighter.aimed != 0;
        const yaw = if (aimed) @as(f32, @floatFromInt(f.want & 63)) * Fighter.sector else in.look();
        f.way = math.flatDir(yaw);
        f.foe = none;
        m.targetIn(i, f.way, if (aimed) 0.035 else 0.55);
    }

    fn start(m: *Match, i: usize, act: Act) void {
        const f = &m.fighters[i];

        f.prev = f.act;
        f.prev_t = f.t;
        f.act = act;
        f.t = 0;
        f.was = 0;
        f.since = 0;
        f.serial +%= 1;
        f.mark = 0;
        f.walled = false;
        f.lands = 0;
        f.drive = 1;

        if (act.strikes()) m.launch(i);
    }

    fn launch(m: *Match, i: usize) void {
        const f = &m.fighters[i];
        const s = spec(f.kit, f.act);

        if (f.bot or f.act == .bash) f.way = math.flatDir(f.yaw);

        if (f.foe == none) return;

        const to = m.fighters[f.foe].body.pos.sub(f.body.pos);
        const own = path.drive(f.kit, f.act, s.aim);

        f.way = (Vec3{ .x = to.x, .z = to.z }).normalize();

        if (own < 0.01) return;

        const room = if (f.act == .bash) 0.95 else f.spacing();

        f.drive = std.math.clamp((to.flatLength() - room) / own, 0, if (f.act == .thrust) 1.25 else warp);
    }

    pub fn near(m: *const Match, i: usize) f32 {
        const f = &m.fighters[i];

        return if (f.foe == none) 99 else m.fighters[f.foe].body.pos.sub(f.body.pos).flatLength();
    }

    fn press(m: *Match, i: usize, in: Input) void {
        const f = &m.fighters[i];
        const fresh = in.held & ~f.held;

        f.held = in.held;
        f.block_t += tick;
        f.block_gap += tick;
        f.want_t = @max(0, f.want_t - tick * @max(f.pace(), slow_pace));
        f.attack_t = if (in.held & (Button.attack | Button.heavy) != 0) f.attack_t + tick else 0;
        f.open = @max(0, f.open - tick * f.pace());
        f.combo_t = @max(0, f.combo_t - tick);
        f.grace = @max(0, f.grace - tick);

        if (fresh & Button.block != 0) {
            f.block_gap = f.block_t;
            f.block_t = 0;
        }

        inline for (.{ Button.attack, Button.heavy, Button.bash, Button.dodge, Button.jump }) |b| {
            if (fresh & b != 0) {
                f.queue(b, in);
            }
        }

        if (fresh & Button.special != 0) {
            const ahead = if (f.foe == none) in.way().dot(math.flatDir(f.yaw)) else in.way().dot(flatTo(f, &m.fighters[f.foe]));

            f.queue(if (ahead > 0.4) Button.rise else Button.spin, in);
        }

        if (m.phase != .fight or !f.alive()) {
            f.want = 0;

            if ((m.phase == .over or m.phase == .done) and (f.act == .charge or f.act == .block)) {
                f.red = false;
                f.charge = 0;
                m.start(i, .idle);
            }

            return;
        }

        if (f.freeze > 0) return;

        if (f.act == .charge and (f.t >= charge_max or (f.t >= charge_min and in.held & (Button.attack | Button.heavy) == 0))) return m.start(i, .heavy);

        const s = spec(f.kit, f.act);
        const free = (!f.act.leaps() or f.lands > 0) and f.t >= s.cancel;

        if (f.want_t > 0 and f.want != 0 and m.answer(i, in, free, f.t >= s.chain)) {
            f.want = 0;

            return;
        }

        if ((f.act == .light1 or f.act == .light2 or f.act == .light3) and in.has(Button.attack) and f.attack_t >= hold_s and f.t < s.open - 0.02) {
            const t = f.t;

            m.start(i, .charge);
            f.red = false;
            f.charge = 0;
            f.t = @min(t, 0.1);
            f.was = f.t;

            return;
        }

        if (in.has(Button.block) and free and !f.act.guards() and f.body.grounded) return m.start(i, .block);

        if (f.act == .block and !in.has(Button.block) and f.t > 0.12) m.start(i, .idle);
    }

    fn answer(m: *Match, i: usize, in: Input, free: bool, chain: bool) bool {
        const f = &m.fighters[i];

        switch (f.pending()) {
            Button.attack => {
                if (!f.body.grounded) {
                    if (f.act != .idle) return false;

                    m.direct(i, in);
                    f.red = false;
                    m.start(i, .jumpcut);

                    return true;
                }

                if (f.act == .dodge and f.t >= 0.1 and @abs(f.dir) < 1.15 and f.spend(.dashcut)) {
                    m.direct(i, in);
                    m.start(i, .dashcut);

                    return true;
                }

                if (!chain) return false;
                m.direct(i, in);

                f.red = false;
                f.charge = 0;

                if (f.foe != none and m.fighters[f.foe].act == .broken and m.near(i) < finisher_reach) {
                    m.execute(i);
                } else if (f.open > 0) {
                    f.open = 0;
                    m.start(i, .counter);
                } else if (f.act == .idle and f.run and f.flat.length() > 4.4 and m.near(i) > 2.3) {
                    m.start(i, .thrust);
                } else m.start(i, (if (f.act == .idle and f.combo_t > 0) f.combo else f.act).chained());

                return true;
            },
            Button.rise, Button.spin => {
                if (!f.body.grounded) return m.leap(i, in);
                if (!chain and !free) return false;

                const act: Act = if (f.pending() == Button.rise) .risecut else .spincut;

                if (!f.spend(act)) return true;

                m.direct(i, in);
                f.red = false;
                f.charge = 0;
                m.start(i, act);

                return true;
            },
            Button.heavy => {
                if (!f.body.grounded) return m.leap(i, in);
                if (!(chain or (free and f.act != .charge))) return false;
                m.direct(i, in);

                f.red = false;
                f.charge = 0;
                m.start(i, .charge);

                return true;
            },
            Button.bash => {
                if (!free or !f.body.grounded) return false;

                f.red = false;
                m.start(i, .bash);

                return true;
            },
            Button.dodge => {
                if (!free or !f.body.grounded) return false;

                const wish = in.way();
                const way = if (wish.length() > 0.25) wish.normalize() else math.flatDir(f.yaw).scale(-1);

                f.red = false;
                m.start(i, .dodge);
                f.way = way;
                f.dir = wrap(std.math.atan2(way.x, way.z) - f.yaw);
                m.emit(.{ .kind = .step, .by = @intCast(i), .at = f.body.pos, .dir = way, .strength = 0.3, .act = .dodge });

                return true;
            },
            Button.jump => {
                if (f.act != .idle or !f.body.grounded) return false;

                f.body.vel.y = jump_speed;
                f.body.grounded = false;
                f.body.coyote = 0;

                return true;
            },
            else => return true,
        }
    }

    fn leap(m: *Match, i: usize, in: Input) bool {
        const f = &m.fighters[i];

        if (f.act != .idle) return false;
        if (!f.spend(.slam)) return true;

        m.direct(i, in);
        f.red = false;
        f.charge = 0;
        m.start(i, .slam);
        f.body.vel.y = std.math.clamp(f.body.vel.y, 4, jump_speed);
        f.flat = f.way.scale(if (f.foe == none) 4.5 else std.math.clamp((m.near(i) - 1.15) / 0.5, 0, 8.5));

        return true;
    }

    fn clock(m: *Match, i: usize) void {
        const f = &m.fighters[i];
        const k = f.pace();
        const dt = tick * k;
        const s = spec(f.kit, f.act);

        f.freeze = @max(0, f.freeze - tick);
        if (k > 0) f.slow = @max(0, f.slow - tick);
        f.since += tick;
        f.was = f.t;
        f.t += dt;

        if (!f.alive()) {
            f.dead_t += tick;

            return;
        }

        f.guard_wait = @max(0, f.guard_wait - dt);

        if (f.guard_wait <= 0 and f.act != .broken and f.act != .finished) f.guard = @min(max_guard, f.guard + dt * @as(f32, if (f.act.guards()) 7 else if (f.act == .idle) 24 else 12));

        if (f.act == .charge) {
            f.charge = math.clamp01(f.t / charge_max);

            if (!f.red and f.t >= charge_red) {
                f.red = true;
                m.emit(.{ .kind = .warn, .by = @intCast(i), .to = f.foe, .at = f.place(.{ .x = -0.4, .y = 1.5 }), .strength = 1, .act = .charge, .red = true });
            }

            return;
        }

        if (f.act == .jumpcut and f.lands == 0) f.t = @min(f.t, land_at);

        if (f.act == .aloft and f.lands == 0) f.t = @min(f.t, aloft_at);
        if (f.act == .slam and f.lands == 0) f.t = @min(f.t, if (f.body.vel.y > -2.5) s.open - 0.1 else s.open - 0.035);

        const sounds = if (f.act == .slam) s.open - 0.09 else s.open;

        if (f.act.cuts() and f.was < sounds and f.t >= sounds) {
            const b = f.blade(sounds);
            const c = f.blade(s.aim);

            m.emit(.{ .kind = .swing, .by = @intCast(i), .to = f.foe, .at = b.tip, .dir = c.tip.sub(b.tip).normalize(), .strength = switch (f.act) {
                .light4, .jumpcut, .spincut, .slam => 0.6,
                .heavy => 0.6 + 0.4 * f.charge,
                .counter, .thrust, .dashcut, .risecut => 0.5,
                else => 0.35,
            }, .act = f.act, .red = f.red });
        }

        if (f.act == .broken and f.t >= s.end) f.guard = @max(f.guard, 45);

        if (f.t < s.end or f.act == .fall or f.act == .win) return;

        if (f.act.cuts()) {
            f.combo = if (f.act == .light4) .idle else f.act;
            f.combo_t = late_chain_s;
        }

        const back: Act = if (f.act == .blocked and f.held & Button.block != 0) .block else .idle;

        m.start(i, back);
        f.red = false;
        f.charge = 0;

        if (back == .block) f.t = guard_up_s;
    }

    fn move(m: *Match, i: usize, in: Input, pieces: []const map.Piece) void {
        const f = &m.fighters[i];
        const k = f.pace();

        f.from = f.body.pos;

        if (k == 0) return;

        const dt = tick * k;
        const wish = if (m.phase == .fight and f.alive()) in.way() else Vec3{};
        const far = m.near(i);
        const ahead = if (f.foe == none) wish.length() else wish.dot(flatTo(f, &m.fighters[f.foe]));

        f.run = f.act == .idle and (if (f.run) ahead > 0.4 and far > 2.1 else ahead > 0.6 and far > 4);

        const pace: f32 = switch (f.act) {
            .idle => if (f.run) run_speed else walk_speed,
            .block => 1.7,
            .charge => 1.3,
            else => 0,
        };

        if (f.act == .finisher and f.foe != none and f.t < 0.25) {
            const o = &m.fighters[f.foe];
            const gap = o.body.pos.sub(f.way.scale(finisher_gap)).sub(f.body.pos);

            f.flat = (Vec3{ .x = gap.x, .z = gap.z }).scale(1 / @max(tick, 0.22 - f.t));
            if (f.flat.length() > 12) f.flat = f.flat.normalize().scale(12);
        } else if (f.act == .aloft) {
            f.flat = .{};
        } else if (f.act.leaps()) {
            if (f.act == .slam and f.lands == 0 and f.body.vel.y < 0) f.body.vel.y -= 24 * dt;
            if (f.lands > 0) f.flat = movement.approachFlat(f.flat, .{}, accel * dt);
        } else if (f.act == .idle or f.act == .block or f.act == .charge) {
            f.flat = movement.approachFlat(f.flat, wish.scale(pace), (if (!f.body.grounded) @as(f32, 9) else if (wish.length() < 0.1) brake else accel) * dt);
        } else {
            const executed = f.act == .fall and f.prev == .finished;
            const clip: Act = if (executed) .finished else f.act;
            const from: f32 = if (executed) f.prev_t else 0;

            f.flat = f.way.scale(f.drive * (path.drive(f.kit, clip, from + f.t) - path.drive(f.kit, clip, from + f.was)) / dt);

            if (f.act.strikes() and f.flat.dot(f.way) > 0 and far < f.spacing() - 0.35) f.flat = .{};
        }

        f.push = f.push.scale(@exp(-7 * dt));

        const total = f.flat.add(f.push).scale(k);
        const speed = total.flatLength();
        const y = f.body.vel.y;
        const was_air = !f.body.grounded;

        f.body.vel = .{ .x = total.x, .y = y, .z = total.z };
        movement.step(&f.body, .{ .forward = if (speed > 0.001) 1 else 0, .walk_pace = speed, .yaw = std.math.atan2(total.x, total.z) }, pieces);
        const edge = @import("terrain.zig").half - movement.radius;
        f.body.pos.x = std.math.clamp(f.body.pos.x, -edge, edge);
        f.body.pos.z = std.math.clamp(f.body.pos.z, -edge, edge);

        if (was_air and f.body.grounded and m.phase == .fight) {
            const hard = math.clamp01(-y / 12);

            if (hard > 0.15) m.emit(.{ .kind = .land, .by = @intCast(i), .at = f.body.pos, .dir = math.up, .strength = hard, .act = f.act });
        }

        if ((f.act.leaps() or f.act == .aloft) and f.lands == 0 and f.body.grounded and f.t >= @as(f32, if (f.act == .aloft) 0.06 else 0.12)) {
            f.lands = 1;
            if (f.act == .aloft) f.t = @max(f.t, aloft_at);
        }

        m.face(i, if (f.bot) wish else math.flatDir(in.look()), dt);
    }

    fn face(m: *Match, i: usize, wish: Vec3, dt: f32) void {
        const f = &m.fighters[i];
        if (!f.bot and (f.act.cuts() or f.act == .charge)) {
            const until = if (f.act == .charge) turn_s else @min(spec(f.kit, f.act).open - tick, 0.16);
            if (f.t > until + dt) return;
            const delta = wrap(std.math.atan2(f.way.x, f.way.z) - f.yaw);
            f.yaw = wrap(f.yaw + delta * @min(1, dt / @max(dt, until + dt - f.t)));
            return;
        }
        const rate: f32 = switch (f.act) {
            .idle, .block, .blocked => 11,
            .charge => 7,
            .dodge => 6,
            .hurt, .recoil => 3,
            .stagger, .broken, .finished, .fall, .win => return,
            .finisher => 14,
            else => if (f.t < turn_s) 16 else if (f.t < spec(f.kit, f.act).aim) 4 else return,
        };
        const to = if (f.act == .finisher) f.way else if (f.foe != none) m.fighters[f.foe].body.pos.sub(f.body.pos) else wish;

        if (to.flatLength() < 0.1) return;

        const gap = wrap(std.math.atan2(to.x, to.z) - f.yaw);

        f.yaw = wrap(f.yaw + std.math.clamp(gap * @min(1, rate * 1.6 * dt), -rate * dt, rate * dt));
    }

    fn part(m: *Match) void {
        for (0..max_fighters) |i| {
            const a = &m.fighters[i];

            if (!a.alive()) continue;

            for (i + 1..max_fighters) |j| {
                const b = &m.fighters[j];

                if (!b.alive() or a.act == .finisher or b.act == .finisher) continue;
                if (@abs(a.body.pos.y - b.body.pos.y) > 1.5) continue;

                const d = b.body.pos.sub(a.body.pos);
                const far = d.flatLength();

                if (far >= apart) continue;

                const way: Vec3 = if (far > 0.01) .{ .x = d.x / far, .z = d.z / far } else .{ .z = 1 };
                const shift = way.scale((apart - far) * 0.5);

                a.body.pos = a.body.pos.sub(shift);
                b.body.pos = b.body.pos.add(shift);
            }
        }
    }

    fn contacts(m: *Match, pieces: []const map.Piece) void {
        var found: [max_fighters * 2]Contact = undefined;
        var n: usize = 0;

        if (m.phase != .fight) return;

        for (&m.fighters, 0..) |*f, i| {
            if (!f.alive() or !f.act.strikes() or f.freeze > 0 or (f.t == f.was and !f.act.leaps())) continue;

            const s = spec(f.kit, f.act);

            if (f.t < s.open or f.was > s.close) continue;

            for (&m.fighters, 0..) |*o, j| {
                if (j == i or !o.alive() or n == found.len) continue;

                const bit = @as(u8, 1) << @intCast(j);

                if (f.mark & bit != 0 or o.sheltered()) continue;
                if (o.act == .aloft and (o.mark >= juggles or o.lands > 0) and o.t < 0.62) continue;
                if (o.body.pos.sub(f.body.pos).flatLength() > 3.6) continue;

                const hit = touch(f, o, s) orelse continue;

                f.mark |= bit;

                if (o.act == .dodge and o.t >= 0.03 and o.t <= 0.23) {
                    o.guard = @min(max_guard, o.guard + 8);
                    m.emit(.{ .kind = .slip, .by = @intCast(j), .to = @intCast(i), .at = hit.at, .dir = hit.dir, .strength = 0.5, .act = .dodge });

                    continue;
                }

                found[n] = .{ .by = @intCast(i), .to = @intCast(j), .at = hit.at, .dir = hit.dir };
                n += 1;
            }

            if (!f.walled and f.act.cuts() and !f.act.leaps() and f.t >= s.aim) {
                f.walled = true;

                const b = f.blade(f.t);
                const way = b.tip.sub(b.hilt);
                const long = way.length();

                if (movement.raycast(pieces, b.hilt, way.scale(1 / long), long)) |w| {
                    const c = f.blade(@max(0, f.t - 0.02));

                    m.emit(.{ .kind = .wall, .by = @intCast(i), .at = b.hilt.add(way.scale(w.t / long)), .dir = b.tip.sub(c.tip).normalize(), .strength = 0.3, .act = f.act });
                }
            }
        }

        var clashed: u8 = 0;

        for (found[0..n]) |c| {
            const pair = (@as(u8, 1) << @intCast(c.by)) | (@as(u8, 1) << @intCast(c.to));

            if (clashed & pair == pair) continue;

            if (m.meets(c)) {
                clashed |= pair;
                m.clash(c);
            } else m.resolve(c);
        }
    }

    fn meets(m: *const Match, c: Contact) bool {
        const a = &m.fighters[c.by];
        const b = &m.fighters[c.to];

        if (!a.act.cuts() or !b.act.cuts() or a.red or b.red) return false;
        if (a.act == .counter or b.act == .counter or a.act.leaps() or b.act.leaps()) return false;

        const s = spec(b.kit, b.act);

        return b.t >= s.aim - clash_s and b.t <= s.close and math.flatDir(b.yaw).dot(flatTo(b, a)) > 0.5;
    }

    fn clash(m: *Match, c: Contact) void {
        const a = &m.fighters[c.by];
        const b = &m.fighters[c.to];
        const mid = a.eye().lerp(b.eye(), 0.5);
        const acts = [2]Act{ a.act, b.act };
        const ways = [2]Vec3{ flatTo(a, b), flatTo(b, a) };

        m.emit(.{ .kind = .clash, .by = c.by, .to = c.to, .at = .{ .x = mid.x, .y = c.at.y, .z = mid.z }, .dir = c.dir, .strength = 0.8, .act = a.act });

        for ([2]u8{ c.by, c.to }, 0..) |slot, n| {
            const f = &m.fighters[slot];

            m.start(slot, .recoil);
            f.way = ways[n];
            f.t = if (!acts[n].strong() and acts[1 - n].strong()) 0 else 0.22;
            f.was = f.t;
            f.push = ways[n].scale(-2.4);
            f.freeze = 0.09;
            f.guard_wait = 0.5;
        }
    }

    fn resolve(m: *Match, c: Contact) void {
        const a = &m.fighters[c.by];
        const v = &m.fighters[c.to];
        const act = a.act;
        const s = spec(a.kit, act);
        const to = flatTo(a, v);
        const facing = math.flatDir(v.yaw).dot(to) < -0.15;
        const window = (if (v.block_gap < mash_s) mash_perfect_s else perfect_s) + m.late[c.to];
        const extra: f32 = if (act == .heavy) 1 + 0.9 * a.charge else 1;
        const front = v.place(.{ .x = 0.05, .y = std.math.clamp(c.at.y - v.body.pos.y, 0.8, 1.5), .z = 0.52 });

        if (v.act.guards() and facing and v.block_t <= window and act != .bash and act != .counter) {
            m.emit(.{ .kind = .perfect, .by = c.to, .to = c.by, .at = front, .dir = c.dir, .strength = 1, .act = act, .red = a.red });
            m.start(c.by, .recoil);
            a.way = to;
            a.guard -= 26;
            a.guard_wait = 1.2;
            a.red = false;
            v.guard = @min(max_guard, v.guard + 18);
            v.open = counter_s;
            v.block_t = 9;

            for ([2]*Fighter{ a, v }) |f| {
                f.freeze = 0.11;
                f.slow = 0.22;
            }

            if (a.guard <= 0) m.shatter(c.by, c.to, front, c.dir);

            return;
        }

        if (act == .bash) {
            m.emit(.{ .kind = .bash, .by = c.by, .to = c.to, .at = front, .dir = to, .strength = 0.7, .act = .bash });
            v.guard -= s.guard;
            v.guard_wait = 1.2;
            v.hp = @max(1, v.hp - s.damage);
            a.freeze = 0.06;
            v.freeze = 0.06;

            if (v.guard <= 0) return m.shatter(c.to, c.by, front, to);
            if (v.act == .broken) return;

            v.red = false;
            m.start(c.to, .stagger);
            v.way = to.scale(-1);
            v.drive = 1.3;

            return;
        }

        const guarded = v.act.guards() and facing and (v.act == .blocked or v.t >= guard_up_s - m.late[c.to]);

        if (guarded and !a.red and act != .counter) {
            const cost = s.guard * extra * v.kit.cost();

            v.guard -= cost;
            v.guard_wait = 0.9;
            a.freeze = if (act.strong()) 0.07 else 0.05;
            v.freeze = a.freeze;
            m.emit(.{ .kind = .block, .by = c.to, .to = c.by, .at = front, .dir = c.dir, .strength = math.clamp01(cost / 40), .act = act });

            if (v.guard <= 0) return m.shatter(c.to, c.by, front, c.dir);

            m.start(c.to, .blocked);
            v.way = to.scale(-1);
            v.drive = if (act.strong()) 2.4 else 1;

            return;
        }

        const tossed = v.act == .aloft and v.lands == 0;
        const damage = s.damage * extra * @as(f32, if (v.act == .broken) 1.3 else if (tossed) 0.75 else 1);

        v.hp -= damage;
        v.guard = @max(1, v.guard - s.guard * 0.3);
        v.guard_wait = 1;
        a.freeze = if (act == .heavy or act.leaps()) 0.1 else if (act.strong() or act == .thrust) 0.07 else 0.05;
        v.freeze = a.freeze;
        m.emit(.{ .kind = .hit, .by = c.by, .to = c.to, .at = c.at, .dir = c.dir, .strength = math.clamp01(damage / 40), .act = act, .red = a.red });

        if (v.hp <= 0) return m.fell(c.to, c.by, to);
        if (v.act == .broken or (v.act == .heavy and v.red and !act.strong())) return;

        v.red = false;

        if (act == .risecut or tossed) {
            const popped = if (tossed) v.mark + 1 else 0;

            m.start(c.to, .aloft);
            v.mark = popped;
            v.body.vel.y = if (popped == 0) 5.7 else 3.7 - 0.4 * @as(f32, @floatFromInt(@min(popped, juggles)));
            v.body.grounded = false;
            v.body.coyote = 0;
            v.push = to.scale(if (act.strong()) 3.2 else 1.1);
            v.way = to.scale(-1);
            v.dir = wrap(std.math.atan2(-to.x, -to.z) - v.yaw);

            return;
        }

        m.start(c.to, if (act.strong()) .stagger else .hurt);
        v.way = to.scale(-1);
        v.dir = wrap(std.math.atan2(-to.x, -to.z) - v.yaw);
        v.drive = if (act == .heavy) 1.4 else 1;
    }

    fn shatter(m: *Match, who: u8, by: u8, at: Vec3, dir: Vec3) void {
        const f = &m.fighters[who];

        f.guard = 0;
        f.guard_wait = 0;
        f.red = false;
        f.freeze = 0.12;
        m.fighters[by].freeze = 0.12;
        m.start(who, .broken);
        m.emit(.{ .kind = .broken, .by = by, .to = who, .at = at, .dir = dir, .strength = 1, .act = .broken });
    }

    fn fell(m: *Match, who: u8, by: u8, to: Vec3) void {
        const v = &m.fighters[who];

        v.hp = 0;
        v.dead_t = 0;
        v.deaths +|= 1;
        v.push = .{};
        v.red = false;
        m.start(who, .fall);
        v.way = to.scale(-1);
        v.yaw = std.math.atan2(-to.x, -to.z);
        v.dir = wrap(std.math.atan2(to.x, to.z) - v.yaw);

        if (by < max_fighters) m.fighters[by].kills +|= 1;

        m.emit(.{ .kind = .fall, .by = who, .to = by, .at = v.body.pos.add(.{ .y = 0.8 }), .dir = to, .strength = 0.6, .act = .fall });
    }

    fn execute(m: *Match, i: usize) void {
        const f = &m.fighters[i];
        const v = &m.fighters[f.foe];

        if (m.mode == .duel and v.hp <= (first_cut + last_cut) * f.kit.power()) {
            m.start(i, .counter);

            return m.fell(f.foe, @intCast(i), flatTo(f, v));
        }

        m.start(i, .finisher);
        m.start(f.foe, .finished);
        v.foe = @intCast(i);
        f.way = flatTo(f, v);
        v.way = f.way.scale(-1);
        v.yaw = std.math.atan2(-f.way.x, -f.way.z);
        v.push = .{};
        f.push = .{};
    }

    fn finish(m: *Match) void {
        for (&m.fighters, 0..) |*f, i| {
            if (f.act != .finisher or f.lands >= finisher_hits.len or f.t < finisher_hits[f.lands]) continue;

            const v = &m.fighters[f.foe];
            const last = f.lands == 1;
            const b = f.blade(f.t);
            const was = f.blade(@max(0, f.t - 0.03));
            const damage: f32 = if (last) last_cut else first_cut;

            f.lands += 1;
            v.hp = @max(@as(f32, if (last) 0 else 1), v.hp - damage * f.kit.power());
            f.freeze = 0.13;
            v.freeze = 0.13;
            m.emit(.{ .kind = .finisher, .by = @intCast(i), .to = f.foe, .at = b.hilt.lerp(b.tip, 0.7), .dir = b.tip.sub(was.tip).normalize(), .strength = if (last) 1 else 0.7, .act = .finisher });

            if (v.hp <= 0) {
                m.fell(f.foe, @intCast(i), f.way);
                v.freeze = 0.13;
            } else if (last) v.guard = 50;
        }
    }

    fn referee(m: *Match) void {
        switch (m.phase) {
            .waiting, .done => {},
            .intro => if (m.phase_t >= intro_s) {
                m.phase = .fight;
                m.phase_t = 0;
            },
            .fight => if (m.mode == .duel) m.duelling() else m.brawling(),
            .over => if (m.phase_t >= m.rest()) m.opening(),
        }
    }

    fn duelling(m: *Match) void {
        var standing: u8 = none;
        var count: usize = 0;
        var seats: usize = 0;

        for (&m.fighters, 0..) |*f, i| {
            if (!f.used) continue;

            seats += 1;

            if (f.hp <= 0) continue;

            count += 1;
            standing = @intCast(i);
        }

        if (seats < 2) return;

        if (count > 1) {
            if (m.phase_t < round_s) return;

            const a = m.fighters[0].hp;
            const b = m.fighters[1].hp;

            standing = if (a == b) none else if (a > b) 0 else 1;
        }

        m.winner = standing;

        if (standing != none) m.fighters[standing].wins += 1;

        const all = standing != none and m.fighters[standing].wins >= duel_goal;

        m.phase = if (all) .done else .over;
        m.phase_t = 0;
        m.emit(.{ .kind = .round, .by = standing, .at = if (standing != none) m.fighters[standing].body.pos else m.arena.at, .strength = if (all) 1 else 0.5 });
    }

    fn brawling(m: *Match) void {
        var best: u8 = none;

        for (&m.fighters, 0..) |*f, i| {
            if (!f.used) continue;

            if (best == none or f.kills > m.fighters[best].kills) best = @intCast(i);

            if (f.hp > 0 or f.dead_t < back_s) continue;

            m.stand(i, m.quiet());
            f.grace = 1.2;
        }

        if (best == none or (m.fighters[best].kills < brawl_goal and m.phase_t < brawl_s)) return;

        m.winner = best;
        m.phase = .done;
        m.phase_t = 0;
        m.emit(.{ .kind = .round, .by = best, .at = m.fighters[best].body.pos, .strength = 1 });
    }

    fn quiet(m: *const Match) usize {
        var best: usize = 0;
        var most: f32 = -1;

        for (0..max_fighters) |s| {
            const at = m.home(s).pos;
            var close: f32 = 99;

            for (&m.fighters) |*o| {
                if (o.alive()) close = @min(close, o.body.pos.distance(at));
            }

            if (close <= most) continue;

            most = close;
            best = s;
        }

        return best;
    }
};

pub fn wrap(a: f32) f32 {
    return @mod(a + std.math.pi, std.math.tau) - std.math.pi;
}

fn flatTo(a: *const Fighter, b: *const Fighter) Vec3 {
    const d = b.body.pos.sub(a.body.pos);

    return (Vec3{ .x = d.x, .z = d.z }).normalize();
}

const Touch = struct { at: Vec3, dir: Vec3 };

fn touch(f: *const Fighter, o: *const Fighter, s: Spec) ?Touch {
    const from = @max(f.was, s.open);
    const to = @min(f.t, s.close);
    const low = o.body.pos.add(.{ .y = body_low });
    const high = o.body.pos.add(.{ .y = body_high });

    if (f.act == .bash) {
        if (o.body.pos.sub(f.body.pos).flatLength() > 1.5 or math.flatDir(f.yaw).dot(flatTo(f, o)) < 0.5) return null;

        return .{ .at = f.eye().lerp(o.eye(), 0.6), .dir = flatTo(f, o) };
    }

    if (f.act == .slam) {
        const gap = o.body.pos.sub(f.body.pos);

        if (f.lands == 0 or gap.flatLength() > slam_reach or @abs(gap.y) > 1.1) return null;

        return .{ .at = o.body.pos.add(.{ .y = 0.75 }).sub(flatTo(f, o).scale(body_radius * 0.6)), .dir = flatTo(f, o).add(.{ .y = 0.6 }).normalize() };
    }

    var before = f.blade(@max(0, from - 0.016));

    for (0..4) |i| {
        const b = f.blade(from + (to - from) * @as(f32, @floatFromInt(i)) / 3);
        const gap = closest(b.hilt, b.tip, low, high);

        if (gap.far <= body_radius) {
            const moved = b.tip.sub(before.tip);
            const out = gap.a.sub(gap.b);
            const side = if (out.length() > 0.02) out.normalize() else flatTo(o, f);

            return .{ .at = gap.b.add(side.scale(@min(gap.far, body_radius * 0.6))), .dir = if (moved.length() > 0.005) moved.normalize() else flatTo(f, o) };
        }

        before = b;
    }

    return null;
}

const Closest = struct { far: f32, a: Vec3, b: Vec3 };

fn closest(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3) Closest {
    const d1 = q1.sub(p1);
    const d2 = q2.sub(p2);
    const r = p1.sub(p2);
    const a = d1.dot(d1);
    const e = d2.dot(d2);
    const f = d2.dot(r);
    const c = d1.dot(r);
    const b = d1.dot(d2);
    const den = a * e - b * b;
    var s = if (den > 1e-6) math.clamp01((b * f - c * e) / den) else 0;
    var t = (b * s + f) / e;

    if (t < 0) {
        t = 0;
        s = math.clamp01(-c / a);
    } else if (t > 1) {
        t = 1;
        s = math.clamp01((b - c) / a);
    }

    const at = p1.add(d1.scale(s));
    const on = p2.add(d2.scale(t));

    return .{ .far = at.distance(on), .a = at, .b = on };
}

const Lab = struct {
    m: Match,
    in: [max_fighters]Input = @splat(.{}),
    seen: [kinds]u16 = @splat(0),
    read: u16 = 0,

    const kinds = @typeInfo(Kind).@"enum".field_names.len;

    fn duel(gap: f32) Lab {
        const ground = @import("terrain.zig").height(0, 0);
        var l: Lab = .{ .m = Match.init(.duel, .{ .at = .{ .y = ground } }) };

        l.m.seat(0, .shield, 0, false);
        l.m.seat(1, .shield, 0, false);
        l.m.begin();

        while (l.m.phase != .fight) l.run(1);

        l.stand(gap);

        return l;
    }

    fn stand(l: *Lab, gap: f32) void {
        for ([2]f32{ -0.5, 0.5 }, [2]f32{ 0, std.math.pi }, 0..) |side, yaw, i| {
            const f = &l.m.fighters[i];

            f.body.pos.x = 0;
            f.body.pos.z = side * gap;
            f.yaw = yaw;
            l.in[i] = .of(0, 0, yaw, 0);
        }
    }

    fn run(l: *Lab, n: usize) void {
        for (0..n) |_| {
            l.m.step(&l.in, &.{});

            while (l.read != l.m.total) : (l.read +%= 1) l.seen[@backingInt(l.m.events[l.read % event_ring].kind)] += 1;
        }
    }

    fn tap(l: *Lab, slot: usize, button: u8, frames: usize) void {
        l.in[slot].held |= button;
        l.run(frames);
        l.in[slot].held &= ~button;
    }

    fn count(l: *const Lab, k: Kind) u16 {
        return l.seen[@backingInt(k)];
    }
};

test "sword: movement steers the cut and lunge through eight directions" {
    for (0..8) |i| {
        const a = @as(f32, @floatFromInt(i)) * std.math.pi / 4;
        const input = Input.of(-@sin(a), @cos(a), 0.59, Button.attack);
        const way = input.way().normalize();
        var l = Lab.duel(2.2);
        l.m.fighters[1].body.pos = l.m.fighters[0].body.pos.add(way.scale(2.2));
        l.in[0] = input;
        l.run(1);
        l.in[0] = .of(0, 0, 0.59, 0);
        l.run(12);
        const f = l.m.fighters[0];
        try std.testing.expect(f.way.dot(way) > 0.99);
        try std.testing.expect(math.flatDir(f.yaw).dot(way) > 0.99);
        l.run(30);
        try std.testing.expectEqual(1, l.count(.hit));
    }
}

test "sword: a reverse swing ignores a forward lock and a buffered cut keeps its heading" {
    var l = Lab.duel(2.2);
    l.run(1);
    try std.testing.expectEqual(1, l.m.fighters[0].foe);
    l.in[0] = .of(0, -1, 0, Button.attack);
    l.run(1);
    l.in[0] = .{};
    l.run(14);
    try std.testing.expect(l.m.fighters[0].way.z < -0.99);
    l.in[0] = .of(1, 0, 0, Button.attack);
    l.run(1);
    l.in[0] = .{};
    l.run(18);
    try std.testing.expectEqual(0, l.count(.hit));
    try std.testing.expectEqual(Act.light2, l.m.fighters[0].act);
    try std.testing.expect(l.m.fighters[0].way.x < -0.99);
}

test "sword: a press starts a cut on the same tick and lands once" {
    var l = Lab.duel(2.2);

    l.tap(0, Button.attack, 1);
    try std.testing.expectEqual(Act.light1, l.m.fighters[0].act);
    l.run(40);
    try std.testing.expectEqual(1, l.count(.hit));
    try std.testing.expect(l.m.fighters[1].hp < max_hp and l.m.fighters[1].hp > 80);
}

test "sword: early and late presses both chain through four cuts" {
    for ([_]usize{ 20, 26, 40 }) |gap| {
        var l = Lab.duel(1.8);
        var most: u8 = 0;

        for (0..4) |_| {
            l.tap(0, Button.attack, 2);

            for (0..gap) |_| {
                l.run(1);

                const a = @backingInt(l.m.fighters[0].act);

                if (a <= @backingInt(Act.light4)) most = @max(most, a);
            }
        }

        try std.testing.expectEqual(@backingInt(Act.light4), most);
    }
}

test "sword: holding attack charges, turns red and beats a block" {
    var l = Lab.duel(2);

    l.in[1].held = Button.block;
    l.run(30);
    l.tap(0, Button.attack, 60);
    l.run(20);
    try std.testing.expectEqual(1, l.count(.warn));
    try std.testing.expectEqual(1, l.count(.hit));
    try std.testing.expectEqual(0, l.count(.block));
}

test "sword: a held block spends guard, a fresh one is perfect and opens a counter" {
    var l = Lab.duel(1.9);

    l.in[1].held = Button.block;
    l.run(30);
    l.tap(0, Button.attack, 1);
    l.run(30);
    try std.testing.expectEqual(1, l.count(.block));
    try std.testing.expect(l.m.fighters[1].guard < max_guard and l.m.fighters[1].hp == max_hp);

    l.in[1].held = 0;
    l.run(60);
    l.tap(0, Button.attack, 1);
    l.run(7);
    l.in[1].held = Button.block;
    l.run(12);
    try std.testing.expectEqual(1, l.count(.perfect));
    try std.testing.expectEqual(Act.recoil, l.m.fighters[0].act);
    l.in[1].held = 0;
    l.tap(1, Button.attack, 1);
    l.run(40);
    try std.testing.expectEqual(1, l.count(.hit));
    try std.testing.expect(l.m.fighters[0].hp <= max_hp - 20);
}

test "sword: a timed guard deflects a red heavy and names the defender" {
    var l = Lab.duel(1.9);

    l.m.start(0, .heavy);
    l.m.fighters[0].red = true;
    l.m.fighters[1].kit = .long;
    l.m.start(1, .block);
    l.m.fighters[1].block_t = perfect_s;
    l.m.resolve(.{ .by = 0, .to = 1, .at = .{ .y = 1 }, .dir = .{ .z = 1 } });

    const e = l.m.events[(l.m.total -% 1) % event_ring];

    try std.testing.expectEqual(Kind.perfect, e.kind);
    try std.testing.expect(e.by == 1 and e.to == 0 and e.red);
    try std.testing.expectEqual(Act.recoil, l.m.fighters[0].act);
    try std.testing.expectEqual(max_hp, l.m.fighters[1].hp);
}

test "sword: a round ending during a charge or block releases both fighters" {
    var l = Lab.duel(2);

    l.m.phase = .over;
    l.m.start(0, .charge);
    l.m.fighters[0].red = true;
    l.m.start(1, .block);
    l.run(1);
    try std.testing.expectEqual(Act.idle, l.m.fighters[0].act);
    try std.testing.expectEqual(Act.idle, l.m.fighters[1].act);
    try std.testing.expect(!l.m.fighters[0].red);
}

test "sword: a dodge inside its safe time slips the blade" {
    var l = Lab.duel(1.9);

    l.tap(0, Button.attack, 1);
    l.run(7);
    l.tap(1, Button.dodge, 1);
    l.run(30);
    try std.testing.expectEqual(0, l.count(.hit));
}

test "sword: an empty guard breaks and opens the finisher" {
    var l = Lab.duel(1.8);

    l.in[1].held = Button.block;
    l.run(20);
    l.m.fighters[1].guard = 5;
    l.tap(0, Button.attack, 1);
    l.run(24);
    try std.testing.expectEqual(1, l.count(.broken));
    l.tap(0, Button.attack, 1);
    l.run(24);
    try std.testing.expectEqual(Act.finisher, l.m.fighters[0].act);
    l.run(100);
    try std.testing.expectEqual(2, l.count(.finisher));
    try std.testing.expect(l.m.fighters[1].hp < 60);
}

test "sword: two cuts at once clash and nobody is hurt" {
    var l = Lab.duel(1.9);

    l.in[0].held = Button.attack;
    l.in[1].held = Button.attack;
    l.run(2);
    l.in = @splat(.{});
    l.run(40);
    try std.testing.expectEqual(1, l.count(.clash));
    try std.testing.expectEqual(0, l.count(.hit));
}

test "sword: a duel ends at three rounds" {
    var l = Lab.duel(1.8);

    for (0..3) |_| {
        l.m.fighters[1].hp = 1;
        l.stand(1.7);
        l.tap(0, Button.attack, 1);
        l.run(40);

        while (l.m.phase == .over or l.m.phase == .intro) l.run(1);
    }

    try std.testing.expectEqual(Phase.done, l.m.phase);
    try std.testing.expectEqual(0, l.m.winner);
}

test "sword: movement crosses the original duel edge with camera-relative strafing" {
    var l = Lab.duel(6);
    l.m.arena.radius = 6;
    const f = &l.m.fighters[0];
    f.body.pos.x = -6;
    l.in[0] = .of(1, 0, 0, 0);
    l.run(40);
    try std.testing.expect(f.body.pos.x < -6.5);
    try std.testing.expectApproxEqAbs(@as(f32, -3), f.body.pos.z, 0.1);
    l.in[0] = .of(0, 1, std.math.pi, 0);
    l.run(40);
    try std.testing.expect(f.body.pos.z < -3.5);
    try std.testing.expectEqual(none, f.foe);
}

test "sword: a forward dodge flows into a dash cut and a back dodge does not" {
    var l = Lab.duel(4.6);

    l.in[0] = .of(0, 1, 0, Button.dodge);
    l.run(2);
    l.in[0] = .of(0, 1, 0, 0);
    l.run(4);
    l.tap(0, Button.attack, 2);
    l.run(4);
    try std.testing.expectEqual(Act.dashcut, l.m.fighters[0].act);
    try std.testing.expect(l.m.fighters[0].guard < max_guard - 10);
    l.run(40);
    try std.testing.expectEqual(1, l.count(.hit));

    l = Lab.duel(2.4);
    l.in[0] = .of(0, -1, 0, Button.dodge);
    l.run(2);
    l.in[0] = .of(0, 0, 0, 0);
    l.run(4);
    l.tap(0, Button.attack, 2);
    l.run(12);
    try std.testing.expectEqual(Act.light1, l.m.fighters[0].act);
}

test "sword: the rising cut launches and the juggle is short" {
    var l = Lab.duel(1.8);

    l.in[0] = .of(0, 1, 0, Button.special);
    l.run(1);
    l.in[0] = .of(0, 0, 0, 0);
    try std.testing.expectEqual(Act.risecut, l.m.fighters[0].act);

    var high: f32 = 0;
    var seen = false;
    const ground = l.m.fighters[1].body.pos.y;

    for (0..240) |i| {
        if (i % 6 == 0) l.in[0].held ^= Button.attack;
        l.run(1);
        const v = &l.m.fighters[1];
        high = @max(high, v.body.pos.y - ground);
        if (v.act == .aloft) seen = true;
        if (seen and v.act != .aloft) break;
    }

    try std.testing.expect(seen and high > 0.6 and high < 1.6);
    try std.testing.expect(l.count(.hit) >= 2 and l.count(.hit) <= 1 + juggles);
    try std.testing.expect(l.m.fighters[1].act != .aloft);
}

test "sword: the spinning cut reaches a fighter on every side once" {
    for (0..8) |i| {
        const a = @as(f32, @floatFromInt(i)) * std.math.pi / 4;
        var l = Lab.duel(6);

        l.m.fighters[1].body.pos = l.m.fighters[0].body.pos.add(math.flatDir(a).scale(1.35));
        l.in[0] = .of(0, 0, 0, Button.special);
        l.run(1);
        l.in[0].held = 0;
        try std.testing.expectEqual(Act.spincut, l.m.fighters[0].act);
        l.run(60);
        try std.testing.expectEqual(1, l.count(.hit));
    }
}

test "sword: a leaping slam strikes around the landing and is open when it misses" {
    var l = Lab.duel(3.4);

    l.tap(0, Button.jump, 1);
    l.run(8);
    l.tap(0, Button.special, 1);
    try std.testing.expectEqual(Act.slam, l.m.fighters[0].act);
    l.run(60);
    try std.testing.expectEqual(1, l.count(.hit));
    try std.testing.expect(l.count(.land) >= 1);

    l = Lab.duel(12);
    l.tap(0, Button.jump, 1);
    l.run(8);
    l.tap(0, Button.special, 1);
    while (l.m.fighters[0].lands == 0) l.run(1);
    l.run(18);
    l.tap(0, Button.block, 1);
    try std.testing.expectEqual(Act.slam, l.m.fighters[0].act);
    try std.testing.expectEqual(0, l.count(.hit));
}

test "sword: specials need stamina" {
    var l = Lab.duel(2);

    l.m.fighters[0].guard = 5;
    l.tap(0, Button.special, 1);
    try std.testing.expectEqual(Act.idle, l.m.fighters[0].act);
}

test "sword: a thrust cannot hit past the new long sword or saber tip" {
    const t = 17.0 / 60.0;
    const spec_at = spec(.long, .thrust);
    var f: Fighter = .{ .kit = .long, .act = .thrust, .t = t, .was = t };
    const baked = f.blade(t);
    var target: Fighter = .{};
    // Place the target capsule in the 22 cm removed from the original path.
    target.body.pos = .{ .z = 2.40 };
    for ([_]u8{ 1, 2, 255 }) |id| {
        f.weapon = id;
        const b = f.blade(t);
        try std.testing.expectApproxEqAbs(@as(f32, 1.13), b.tip.distance(b.hilt), 0.0001);
        try std.testing.expectEqual(baked.hilt, b.hilt);
        try std.testing.expect(touch(&f, &target, spec_at) == null);
        target.body.pos.z -= 0.22;
        try std.testing.expect(touch(&f, &target, spec_at) != null);
        target.body.pos.z += 0.22;
    }
    for ([_]u8{ 5, 6 }) |id| {
        f.weapon = id;
        try std.testing.expectApproxEqAbs(@as(f32, 1.35), f.blade(t).tip.distance(baked.hilt), 0.001);
        try std.testing.expect(touch(&f, &target, spec_at) != null);
    }
}
