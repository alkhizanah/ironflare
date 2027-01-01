const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const game_mod = @import("game.zig");
const settings = @import("settings.zig");
const thirdcam = @import("thirdcam.zig");
const driving = @import("driving.zig");
const swordanim = @import("swordanim.zig");
const swordfx = @import("swordfx.zig");
const swordcloth = @import("swordcloth.zig");
const blades = @import("bladesweep.zig");
const swordaudio = @import("swordaudio.zig");
const finale = @import("finale.zig");

var trace_contacts = false;

const math = shared.math;
const movement = shared.movement;
const rules = shared.swordroom;
const swordbot = shared.swordbot;
const swordnet = shared.swordnet;
const world = shared.world;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const Button = rules.Button;

pub const slots = rules.max_fighters;
pub const none = rules.none;

pub const View = struct {
    slot: u8,
    kit: rules.Kit,
    act: rules.Act,
    t: f32,
    prev: rules.Act,
    prev_t: f32,
    since: f32,
    dir: f32,
    side: f32,
    speed: f32,
    run: bool,
    vel: Vec3,
    pos: Vec3,
    yaw: f32,
    pitch: f32,
    y_vel: f32,
    grounded: bool,
    charge: f32,
    red: bool,
    guard: f32,
    hp: f32,
    foe: u8,
    frozen: bool,
    hero: bool,
    alive: bool,
    drive: f32,
    serial: u8,
};

pub const Note = struct { text: [:0]const u8 = "", life: f32 = 0, good: bool = true };

pub var on = false;
pub var brawl = false;
pub var level: swordbot.Level = .normal;
pub var kit: rules.Kit = .shield;
var selected: u8 = 0;
var foe_element: ?u8 = null;

pub fn steelOf(slot: u8) u8 {
    const f = match.fighters[slot];
    return rules.Arsenal.resolve(f.kit, f.weapon);
}
pub fn toneOf(slot: u8) blades.Tone {
    if (rules.Arsenal.element(match.fighters[slot].weapon)) |n| return @fromBackingInt(@as(@typeInfo(blades.Tone).@"enum".tag_type, @intCast(n)));

    return blades.toneFor(steelOf(slot));
}
pub var auto = false;
pub var you: u8 = 0;
pub var hosted = false;
pub var net_keys: ?swordnet.Keys = null;
var staged = false;
pub var match: rules.Match = .{};
pub var note: Note = .{};
pub var hits: u16 = 0;
pub var perfects: u16 = 0;
pub var hits_left: f32 = 0;

var begun = false;
var brains: [slots]swordbot.Brain = @splat(.{});
var inputs: [slots]rules.Input = @splat(.{});
var yaws: [slots]f32 = @splat(0);
var held: u8 = 0;
var latched: u8 = 0;
pub var leaving: f32 = 0;
var pressed_cut: ?rules.Input = null;
var axes: [2]f32 = .{ 0, 0 };
var read_to: u16 = 0;
var left_yaw: f32 = 0;
var left_pitch: f32 = 0;
var guess: swordnet.Guess = .{};
var packet_at: ?u32 = null;
var slips: [slots]Vec3 = @splat(.{});
var turns: [slots]f32 = @splat(0);

const Cam = struct {
    ready: bool = false,
    way: f32 = 0,
    cut: f32 = 0,
    side: f32 = 1,
    lean: f32 = 1,
    wide: f32 = 0,
    hold: f32 = 0,
    room: f32 = 1,
    orbit: [2]f32 = .{ 0, 0 },
    pitch: f32 = -0.12,
    at: Vec3 = .{},
    look: Vec3 = .{},
    mid: Vec3 = .{},
};

var cam: Cam = .{};

pub fn active() bool {
    return on and (!game_mod.online or hosted);
}

pub fn enter(mode: ?rules.Mode) void {
    hosted = mode != null;
    on = hosted;
    brawl = mode == .brawl;
    net_keys = null;
    packet_at = null;
    guess = .{};
    choose();
}

pub fn leave() void {
    if (hosted) enter(null);
}

pub fn sync(g: *Game, latest: *const shared.net.Snapshot) void {
    if (!hosted) return;

    if (latest.sword) |*u| {
        if (packet_at != latest.time) {
            packet_at = latest.time;

            const was = guess.match;

            guess.you = @min(latest.you, slots - 1);
            const confirmed = if (guess.live) guess.read else u.match.total;
            guess.accept(u, world.pieces);
            // Prediction drives the same sounds and poses as before. Steel
            // bursts require an accepted server event, even after resimulation.
            if (guess.read != confirmed) {
                var cursor = guess.read -% @min(guess.read -% confirmed, u.received_events);
                while (cursor != guess.read) : (cursor +%= 1) {
                    var e = u.match.events[cursor % rules.event_ring];
                    if (!steelEvent(e.kind) or !swordfx.accept(e)) continue;
                    if (e.kind == .block or e.kind == .perfect) e.at = swordfx.guardPoint(e.by, e.at);
                    swordfx.event(g, e);
                }
            }

            for (&guess.match.fighters, &was.fighters, 0..) |*f, *o, i| {
                const jump = o.body.pos.sub(f.body.pos);

                if (!f.used or !o.used or jump.length() > 2.5) {
                    slips[i] = .{};
                    turns[i] = 0;
                    yaws[i] = f.yaw;

                    continue;
                }

                slips[i] = slips[i].add(jump);
                turns[i] = rules.wrap(turns[i] + rules.wrap(o.yaw - f.yaw));
                yaws[i] = rules.wrap(yaws[i] + rules.wrap(f.yaw - o.yaw));
                f.from = f.body.pos.sub(o.body.pos.sub(o.from));
            }

            match = guess.match;
            tell(g);

            if (match.fighters[you].used and !was.fighters[you].used) cam = .{};
        }
    }

    mirror(g);
    if (begun and !cam.ready) film(g, movement.dt);
}

fn tell(g: *Game) void {
    for (guess.fresh[0..guess.fresh_count]) |e| play(g, e);

    guess.fresh_count = 0;
}

fn steelEvent(kind: rules.Kind) bool {
    return kind == .clash or kind == .block or kind == .perfect;
}

fn play(g: *Game, recorded: rules.Event) void {
    var e = recorded;

    if (e.kind == .fall and match.mode == .duel and match.felled()) return;

    if (e.kind == .block or e.kind == .perfect) e.at = swordfx.guardPoint(e.by, e.at);

    heard(e);
    swordanim.event(e);
    if ((!hosted or !steelEvent(e.kind)) and swordfx.accept(e)) {
        swordfx.event(g, e);
        swordcloth.event(e);
    }
    swordaudio.event(e);
    if (trace_contacts) std.debug.print("duel {d:.4} {s} {d}->{d} {s} {d:.2} at {d:.2} {d:.2} {d:.2}\n", .{ g.time, @tagName(e.kind), e.by, e.to, @tagName(e.act), e.strength, e.at.x, e.at.y, e.at.z });
}

fn ready(g: *Game) void {
    begun = true;
    you = @min(game_mod.my_slot, slots - 1);

    if (!guess.live) {
        const mode: rules.Mode = if (brawl) .brawl else .duel;

        guess.match = .init(mode, shared.swordarena.of(shared.terrain.current, mode));
    }

    match = guess.match;
    cam = .{};
    note = .{};
    hits = 0;
    hits_left = 0;
    perfects = 0;
    held = 0;
    latched = 0;
    pressed_cut = null;
    slips = @splat(.{});
    turns = @splat(0);
    swordanim.reset();
    swordfx.reset();
    swordcloth.reset();
    swordaudio.reset();
    finale.reset();
    clear(g);
}

fn clear(g: *Game) void {
    g.bots = .{};
    g.hit_by = shared.net.none;
    g.projectiles = .{};
    g.drops = .{};
    g.dead = 0;
    g.accumulator = 0;
    driving.putAway(g);
}

pub fn weapon(slot: u8) u8 {
    return shared.weapons.swords[if (match.fighters[slot].kit == .long) 0 else 1];
}

pub fn lockedWeapon() u8 {
    return shared.weapons.swords[if (kit == .long) 0 else 1];
}

pub fn choose() void {
    if (!staged) {
        selected = if (settings.sword_kit < rules.Arsenal.kits.len) settings.sword_kit else 0;
        kit = rules.Arsenal.kits[selected];
        selected = rules.Arsenal.dressed(selected, settings.sword_elements[selected] + 1);

        if (!hosted) {
            brawl = settings.sword_brawl;
            level = switch (game_mod.difficulty) {
                .easy => .easy,
                .normal => .normal,
                .hard => .hard,
            };
        }
    }

    begun = false;
    cam = .{};
    note = .{};
}

pub fn over() bool {
    return on and begun and match.phase == .done and match.phase_t > (if (match.felled()) rules.finale_s - 0.9 else 2.2);
}

pub fn restart() void {
    begun = false;
}

pub fn bodyOf(slot: u8) usize {
    return if (slot == you) game_mod.you else slot;
}

pub fn slotAt(body: usize) ?u8 {
    if (!on) return null;
    if (body >= game_mod.you) return you;

    return if (body < slots and body != you and match.fighters[body].used) @intCast(body) else null;
}

fn begin(g: *Game) void {
    const arena = shared.swordarena.of(shared.terrain.current, if (brawl) .brawl else .duel);

    begun = true;
    you = 0;
    hits_left = 0;
    slips = @splat(.{});
    turns = @splat(0);
    match = rules.Match.init(if (brawl) .brawl else .duel, arena);
    cam = .{};
    note = .{};
    hits = 0;
    perfects = 0;
    held = 0;
    latched = 0;
    pressed_cut = null;
    read_to = 0;

    const n = rules.Match.capacity(match.mode);
    var carried: [slots]u8 = @splat(0);

    for (0..n) |i| {
        const own = i == you;
        const k: rules.Kit = if (own) kit else if (n == 2) (if (g.rand() < 0.5) .shield else .long) else if (i % 2 == 0) .shield else .long;

        const seed: u64 = @trunc(g.rand() * 1e9 + @as(f32, @floatFromInt(i)) * 7919);

        carried[i] = if (own) selected else rules.Arsenal.bot(k, i, carried[0..i], @truncate(seed >> 7));
        if (!own) if (foe_element) |tone| {
            carried[i] = rules.Arsenal.dressed(carried[i], tone + 1);
        };
        match.seat(i, k, carried[i], !own);
        brains[i] = .init(level, seed);
    }

    match.begin();
    swordanim.reset();
    swordfx.reset();
    swordcloth.reset();
    swordaudio.reset();

    clear(g);

    for (&match.fighters, 0..) |f, i| yaws[i] = f.yaw;

    mirror(g);
}

pub fn read(g: *Game, c: Controls, captured: bool, pad: ?c_int, dt: f32) void {
    if (!on) return;

    if (c.third) {
        settings.sword_first = !settings.sword_first;
        swordfx.clearSweep(you);
    }
    var now: u8 = 0;

    axes = .{ std.math.clamp(c.right, -1, 1), std.math.clamp(c.forward, -1, 1) };

    const map = [_]struct { binds.Action, u8 }{
        .{ .sword_cut, Button.attack },
        .{ .sword_heavy, Button.heavy },
        .{ .sword_block, Button.block },
        .{ .sword_bash, Button.bash },
        .{ .sword_spin, Button.special },
        .{ .sword_dodge, Button.dodge },
        .{ .sword_jump, Button.jump },
        .{ .sword_target, Button.swap },
    };

    if (pad != null) {
        for (map) |m| {
            if (binds.down(.pad, m[0]) or binds.pressed(.pad, m[0])) now |= m[1];
        }
    } else {
        if (c.fire_down or c.fire_pressed) now |= Button.attack;
        if (c.aim) now |= Button.block;
        if (c.sprint or c.boost) now |= Button.dodge;
        if (c.jump) now |= Button.jump;
        if (c.turret or c.block) now |= Button.bash;
        if (c.trick) now |= Button.heavy;
        if (c.next_target) now |= Button.swap;
        if (c.special) now |= Button.special;

        if (captured) {
            for (map) |m| {
                if (binds.down(.keys, m[0]) or binds.pressed(.keys, m[0])) now |= m[1];
            }
        }
    }

    const swing = now & ~held & (Button.attack | Button.heavy | Button.special) != 0;
    held = now;
    latched |= now;

    const turn = rules.wrap(g.yaw - left_yaw);
    const tilt = g.pitch - left_pitch;

    if (cam.ready) {
        if (locked()) {
            cam.orbit[0] = std.math.clamp(cam.orbit[0] + turn, -0.9, 0.9);
            cam.orbit[1] = std.math.clamp(cam.orbit[1] + tilt, -0.35, 0.2);
        } else {
            cam.way = rules.wrap(cam.way + turn);
            cam.pitch = std.math.clamp(cam.pitch + tilt, -1.35, 1.35);
        }
    }

    leaving = if (!hosted and now & Button.jump != 0 and finale.skippable()) leaving + dt else 0;

    if (leaving > 0.45 and finale.skip()) match.phase_t = finale.ends;

    if (swing) pressed_cut = .of(axes[0], axes[1], cam.way, now);
}

fn locked() bool {
    const f = &match.fighters[you];
    return f.foe != none and (auto or f.act == .finisher or f.act == .finished);
}

fn steer() rules.Input {
    var command = pressed_cut orelse rules.Input.of(axes[0], axes[1], cam.way, held);
    command.held = held | latched;
    return command;
}

pub fn simulate(g: *Game, dt: f32) void {
    if (!begun) if (hosted) ready(g) else begin(g);

    movement.pads = false;
    shared.grid.prepare(world.pieces);
    g.accumulator += @min(dt, 0.1);

    while (g.accumulator >= movement.dt) {
        g.accumulator -= movement.dt;

        if (hosted) {
            for (&match.fighters, 0..) |f, i| yaws[i] = f.yaw;

            if (guess.live) guess.step(if (auto) brains[you].think(&match, you) else steer(), world.pieces);

            match = guess.match;
            net_keys = guess.keys(kit, selected);
            latched = 0;
            pressed_cut = null;

            continue;
        }

        if (weak) |slot| match.fighters[slot].hp = @min(match.fighters[slot].hp, 1);

        for (&match.fighters, 0..) |f, i| {
            yaws[i] = f.yaw;

            if (!f.used) continue;

            inputs[i] = if (i != you and still) .{} else if (i != you or auto) brains[i].think(&match, i) else steer();
        }

        match.step(&inputs, world.pieces);
        latched = 0;
        pressed_cut = null;
    }

    if (hosted) {
        const rest = @exp(-13 * dt);

        for (&slips, &turns) |*s, *t| {
            s.* = s.scale(rest);
            t.* *= rest;
        }

        tell(g);
    } else while (read_to != match.total) : (read_to +%= 1) play(g, match.events[read_to % rules.event_ring]);

    mirror(g);
    film(g, dt);
}

fn heard(e: rules.Event) void {
    switch (e.kind) {
        .hit => if (e.by == you) {
            hits +|= 1;
            hits_left = 1.4;
        } else if (e.to == you) {
            hits = 0;
        },
        .perfect => if (e.by == you) {
            perfects +|= 1;
        },
        .broken => if (e.to == you) say("Guard broken", false),
        .round => if (e.strength == 0) {
            cam = .{};
            note = .{};
            hits = 0;
        },
        else => {},
    }
}

fn say(text: [:0]const u8, good: bool) void {
    note = .{ .text = text, .life = 0.9, .good = good };
}

fn alphaOf(g: *const Game) f32 {
    return math.clamp01(g.accumulator / movement.dt);
}

fn turned(slot: usize, k: f32) f32 {
    return rules.wrap(yaws[slot] + rules.wrap(match.fighters[slot].yaw - yaws[slot]) * k + turns[slot]);
}

fn mirror(g: *Game) void {
    const k = alphaOf(g);

    for (&match.fighters, 0..) |*f, i| {
        const slot: u8 = @intCast(i);

        if (slot == you) {
            if (hosted and !f.used) {
                match.seat(you, kit, selected, false);
                f.body.grounded = true;
                yaws[you] = f.yaw;
            }

            g.player = f.body;
            g.prev_pos = f.from.add(slips[i]);
            g.player.pos = f.body.pos.add(slips[i]);
            g.yaw = turned(i, k);
            g.pitch = 0;
            g.hp = @max(1, f.hp);
            g.dead = 0;
            left_yaw = g.yaw;
            left_pitch = 0;

            continue;
        }

        const b = &g.bots.items[bodyOf(slot)];

        b.active = f.used;

        if (!f.used) continue;

        b.body = f.body;
        b.prev = f.from.add(slips[i]);
        b.body.pos = f.body.pos.add(slips[i]);
        b.yaw = turned(i, k);
        b.pitch = 0;
        b.hp = f.hp;
        b.dead = fallen(slot);
        b.weapon = weapon(slot);
        b.human = false;
        b.life = 0;
        b.swing = -1;
        b.guard = -1;
    }
}

pub fn fallen(slot: u8) f32 {
    const f = &match.fighters[slot];

    if (finale.now != null) return -1;

    return if (f.used and f.hp <= 0) f.dead_t else -1;
}

var now_alpha: f32 = 0;

pub fn view(slot: u8) ?View {
    const f = &match.fighters[slot];

    if (!on or !f.used) return null;

    const k = now_alpha;
    const vel = f.body.pos.sub(f.from).scale(1 / movement.dt);
    const ahead = math.flatDir(f.yaw);
    const yaw = turned(slot, k);

    return finale.pose(.{
        .slot = slot,
        .kit = f.kit,
        .act = f.act,
        .t = std.math.lerp(@min(f.was, f.t), f.t, k),
        .prev = f.prev,
        .prev_t = f.prev_t,
        .since = f.since,
        .dir = f.dir,
        .side = vel.dot(ahead.cross(math.up)),
        .speed = vel.flatLength(),
        .run = f.run,
        .vel = vel,
        .pos = f.from.lerp(f.body.pos, k).add(slips[slot]),
        .yaw = yaw,
        .pitch = 0,
        .y_vel = f.body.vel.y,
        .grounded = f.body.grounded,
        .charge = f.charge,
        .red = f.red,
        .guard = f.guard,
        .hp = f.hp,
        .foe = f.foe,
        .frozen = f.freeze > 0,
        .hero = slot == you,
        .alive = f.hp > 0,
        .drive = f.drive,
        .serial = f.serial,
    });
}

fn stage(g: *Game, dt: f32) void {
    finale.advance(&match, dt, cam.at, cam.look);

    const s = finale.now orelse return;

    swordaudio.finale(&s);

    for (0..2) |i| {
        const slot: u8 = @intCast(i);
        const v = view(slot) orelse continue;

        if (slot == you) {
            g.player.pos = v.pos;
            g.prev_pos = v.pos;
            g.yaw = v.yaw;

            continue;
        }

        const b = &g.bots.items[bodyOf(slot)];

        b.body.pos = v.pos;
        b.prev = v.pos;
        b.yaw = v.yaw;
    }
}

fn act(g: *Game, e: rules.Event) void {
    swordanim.event(e);
    swordfx.event(g, e);
    swordcloth.event(e);
    swordaudio.event(e);
}

fn blows(g: *Game) void {
    const s = if (finale.now) |*n| n else return;

    const hero = view(s.hero) orelse return;
    const foe = view(s.foe) orelse return;

    for (finale.blows()) |b| {
        if (b.kind != .swing and s.crossed(b.t)) act(g, finale.strike(b, hero.pos, foe.pos));
    }

    for ([_]bool{ true, false }) |side| {
        if (finale.beat(side)) |e| act(g, e);
    }
}

pub fn update(g: *Game, dt: f32) void {
    stage(g, dt);
    blows(g);

    const flow = dt * finale.pace();

    swordanim.update(g, flow);
    swordaudio.update();
    swordcloth.advance(flow);
    swordfx.update(g, flow);

    note.life = @max(0, note.life - dt);
    hits_left = @max(0, hits_left - dt);

    if (hits_left == 0) hits = 0;

    const f = &match.fighters[you];
    const speed = f.body.pos.sub(f.from).flatLength() / movement.dt;

    if (f.body.grounded and speed > 0.5) g.bob += dt * speed * 2.4;
}

fn ease(rate: f32, dt: f32) f32 {
    return 1 - @exp(-rate * dt);
}

fn soft(k: f32) f32 {
    const c = math.clamp01(k);

    return c * c * (3 - 2 * c);
}

fn openTo(from: Vec3, way: Vec3, far: f32) f32 {
    if (far <= 0.3) return far;

    const hit = movement.raycast(world.pieces, from, way, far + 0.35) orelse return far;

    return std.math.clamp(hit.t - 0.35, 0.3, far);
}

const Stand = struct { way: Vec3, far: f32, look: Vec3, pivot: Vec3 };

fn stand(me: Vec3, him: ?Vec3, lean: f32) Stand {
    const pivot = me.add(.{ .y = 1.35 });

    const foe = him orelse {
        const ahead = math.lookDir(cam.way, cam.pitch);
        const right = ahead.cross(math.up).normalize();
        const opening: f32 = if (match.mode == .brawl) switch (match.phase) {
            .waiting, .intro => 1,
            .fight => 1 - soft(match.phase_t / 1.7),
            else => 0,
        } else 0;
        const back = ahead.scale(-3.6 + 1.45 * opening).add(right.scale(0.55)).add(.{ .y = 0.35 });

        return .{ .way = back.normalize(), .far = back.length(), .look = pivot.add(back).add(ahead.scale(7.6)), .pivot = pivot };
    };

    const gap = foe.sub(me).flatLength();
    const close = 1 - soft((gap - 1.2) / 3.6);
    const angle = (0.46 + 0.83 * close) * lean + cam.orbit[0];
    const back = math.flatDir(cam.way + std.math.pi + angle);
    const far = 2.55 + 0.27 * @min(gap, 7) + 0.12 * close + 0.75 * cam.wide;
    const lift = 0.06 - cam.orbit[1] * 1.6 + 0.08 * @min(gap, 6) + 0.2 * close;
    const offset = back.scale(far).add(.{ .y = lift });

    return .{ .way = offset.normalize(), .far = offset.length(), .look = me.lerp(foe, 0.5).add(.{ .y = 1.06 - 0.34 * cam.wide }), .pivot = pivot };
}

fn endShot(start: Stand, k: f32, t: f32) Stand {
    if (t <= 0 or match.winner >= slots) return start;

    const winner = &match.fighters[match.winner];

    if (!winner.alive()) return start;

    const pos = winner.from.lerp(winner.body.pos, k).add(slips[match.winner]);
    const from = std.math.atan2(start.way.x, start.way.z);
    const face = turned(match.winner, k);
    const side: f32 = if (rules.wrap(from - face) < 0) -1 else 1;
    const bearing = from + rules.wrap(face + 0.54 * side - from) * t;
    const dir = math.flatDir(bearing).add(.{ .y = std.math.lerp(start.way.y / @max(0.2, start.way.flatLength()), 0.045, t) });

    return .{
        .pivot = start.pivot.lerp(pos.add(.{ .y = 1.25 }), t),
        .look = start.look.lerp(pos.add(.{ .y = 1.14 }), t),
        .far = std.math.lerp(start.far, 3.45, t),
        .way = dir.normalize(),
    };
}

fn film(g: *const Game, dt: f32) void {
    const k = alphaOf(g);
    const f = &match.fighters[you];
    const me = f.from.lerp(f.body.pos, k).add(slips[you]);

    now_alpha = k;

    var him: ?Vec3 = null;
    const finished = match.phase == .over or match.phase == .done;
    const target = if (finished and match.mode == .duel) 1 - @min(you, 1) else if (locked()) f.foe else none;

    if (target != none) {
        const o = &match.fighters[target];

        him = o.from.lerp(o.body.pos, k).add(slips[target]);
    }

    if (!cam.ready) {
        cam.way = f.yaw;
        cam.lean = -1;
        cam.side = -1;
    }

    if (him) |foe| {
        const to = foe.sub(me);

        if (to.flatLength() > 0.5) cam.way = rules.wrap(cam.way + rules.wrap(std.math.atan2(to.x, to.z) - cam.way) * ease(if (cam.ready) 7 else 1e3, dt));

        const rest = ease(1.6, dt);

        cam.orbit[0] -= cam.orbit[0] * rest;
        cam.orbit[1] -= cam.orbit[1] * rest;
    } else {
        cam.orbit = .{ 0, 0 };
    }

    if (settings.sword_first and (f.act.cuts() or f.act == .charge)) {
        cam.cut = rules.wrap(turned(you, k) - cam.way);
    } else cam.cut *= 1 - ease(14, dt);

    const show = if (finished) soft((match.phase_t - 0.42) / 1.36) else 0;
    cam.hold -= dt;

    if (him != null and cam.hold <= 0 and show == 0) {
        const mine = stand(me, him, cam.side);
        const other = stand(me, him, -cam.side);
        const room = openTo(mine.pivot, mine.way, mine.far);

        if (room < 2.1 and openTo(other.pivot, other.way, other.far) > room + 0.7) {
            cam.side = -cam.side;
            cam.hold = 1.5;
        }
    }

    cam.lean += (cam.side - cam.lean) * ease(4.5, dt);

    const wide: f32 = if (f.act == .slam) 1 else if (f.act.special()) 0.5 else 0;

    cam.wide += (wide - cam.wide) * ease(if (wide > cam.wide) 6 else 2.2, dt);

    const s = endShot(stand(me, him, cam.lean), k, show);
    const open = openTo(s.pivot, s.way, s.far) / s.far;

    if (open < cam.room or !cam.ready) cam.room = open else cam.room += (open - cam.room) * ease(3, dt);

    const at = s.pivot.add(s.way.scale(s.far * cam.room)).add(.{ .y = 0.55 * (1 - cam.room) });

    if (!cam.ready or cam.at.distance(at) > 9) {
        cam.at = at;
        cam.look = s.look;
    } else {
        cam.at = cam.at.lerp(at, ease(14, dt));
        cam.look = cam.look.lerp(s.look, ease(11, dt));
    }

    const near = openTo(s.pivot, cam.at.sub(s.pivot).normalize(), cam.at.distance(s.pivot));

    if (near < cam.at.distance(s.pivot) - 0.02) cam.at = s.pivot.add(cam.at.sub(s.pivot).normalize().scale(near));

    cam.ready = true;
}

// Cinematic round endings and knockdowns retain the outside camera.
pub fn firstPerson() bool {
    if (!active() or !cam.ready or !settings.sword_first or match.phase == .over or match.phase == .done) return false;
    const f = &match.fighters[you];
    return f.used and f.hp > 0 and f.act != .finished and f.act != .finisher;
}

const tall: f32 = 44;

var side_view: ?[2]f32 = null;
var still = false;
var weak: ?u8 = null;

pub fn camera(g: *const Game) ?game_mod.View {
    if (!on or !cam.ready) return null;

    const eye = g.player.pos.add(.{ .y = movement.eye_height });

    if (side_view) |spec| if (view(you)) |me| {
        const at = me.pos.add(.{ .y = 0.95 });
        const forward = math.lookDir(spec[0], -0.12);
        const right = forward.cross(math.up).normalize();
        return .{ .eye = eye, .forward = forward, .right = right, .up = right.cross(forward), .muzzle = eye, .poise = eye, .steady = forward, .shoulder = at.sub(forward.scale(spec[1])).sub(eye), .shoulder_distance = spec[1], .shoulder_frame = 1 };
    };

    const kick = swordfx.kick(g);
    if (finale.lens()) |l| {
        const open = openTo(l.look, l.at.sub(l.look).normalize(), l.at.distance(l.look));
        const at = l.look.add(l.at.sub(l.look).normalize().scale(open));
        const ahead = l.look.sub(at).normalize();
        const forward = math.lookDir(std.math.atan2(ahead.x, ahead.z) + kick.yaw * 0.6, std.math.asin(std.math.clamp(ahead.y, -1, 1)) + kick.pitch * 0.6);
        const flat = forward.cross(math.up).normalize();
        const right = flat.add(flat.cross(forward).scale(kick.roll)).normalize();
        const shoulder = at.sub(eye);

        return .{ .eye = eye, .forward = forward, .right = right, .up = right.cross(forward), .muzzle = eye, .poise = eye, .steady = forward, .shoulder = shoulder, .shoulder_distance = @max(1.5, shoulder.length()), .shoulder_frame = 1, .shoulder_width = thirdcam.widthFor(l.tall, @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight())))) };
    }

    if (firstPerson()) {
        const me = view(you) orelse return null;
        const at = me.pos.add(.{ .y = movement.eye_height });
        const foe = if (locked()) view(me.foe) else null;
        const dip = if (foe) |enemy| std.math.atan2(enemy.pos.y + 1.34 - at.y, @max(1.05, enemy.pos.sub(at).flatLength())) else cam.pitch;
        const forward = math.lookDir(cam.way + cam.cut + cam.orbit[0] * 0.42 + kick.yaw * 0.44, std.math.clamp(dip + cam.orbit[1] + kick.pitch * 0.45, -1.4, 1.4));
        const right = forward.cross(math.up).normalize();
        return .{ .eye = at, .forward = forward, .right = right, .up = right.cross(forward), .muzzle = at, .poise = at, .steady = forward };
    }
    const ahead = cam.look.sub(cam.at).normalize();
    const yaw = std.math.atan2(ahead.x, ahead.z) + kick.yaw;
    const pitch = std.math.asin(std.math.clamp(ahead.y, -1, 1)) + kick.pitch;
    const forward = math.lookDir(yaw, pitch);
    const flat = forward.cross(math.up).normalize();
    const right = flat.add(flat.cross(forward).scale(kick.roll)).normalize();
    const up = right.cross(forward);
    const shoulder = cam.at.sub(forward.scale(kick.back)).sub(eye);

    return .{
        .eye = eye,
        .forward = forward,
        .right = right,
        .up = up,
        .muzzle = eye,
        .poise = eye,
        .steady = forward,
        .shoulder = shoulder,
        .shoulder_distance = @max(1.5, shoulder.length()),
        .shoulder_frame = 1,
        .shoulder_width = thirdcam.widthFor(tall, @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(@max(1, rl.GetScreenHeight())))),
    };
}

pub fn env() void {
    const raw = std.c.getenv("DF_SWORD") orelse return;

    staged = true;
    swordfx.disabled = std.c.getenv("DF_TEST") != null and std.c.getenv("DF_SWORD_NOFX") != null;
    trace_contacts = std.c.getenv("DF_SWORDTRACE") != null;
    brawl = std.mem.eql(u8, std.mem.sliceTo(raw, 0), "brawl");
    auto = std.c.getenv("DF_SWORDAUTO") != null;
    if (std.c.getenv("DF_SWORD_FIRST") != null) settings.sword_first = true;
    still = std.c.getenv("DF_SWORDSTILL") != null;
    if (std.c.getenv("DF_SWORDWEAK")) |l| weak = @min(std.fmt.parseInt(u8, std.mem.sliceTo(l, 0), 10) catch 1, 1);
    if (std.c.getenv("DF_SWORDSIDE")) |l| {
        var part = std.mem.tokenizeScalar(u8, std.mem.sliceTo(l, 0), ':');
        side_view = .{ std.fmt.parseFloat(f32, part.next() orelse "0") catch 0, std.fmt.parseFloat(f32, part.next() orelse "4") catch 4 };
    }

    if (std.c.getenv("DF_SWORDLEVEL")) |l| level = std.meta.stringToEnum(swordbot.Level, std.mem.sliceTo(l, 0)) orelse level;
    if (std.c.getenv("DF_SWORDKIT")) |l| kit = std.meta.stringToEnum(rules.Kit, std.mem.sliceTo(l, 0)) orelse kit;
    const id = if (std.c.getenv("DF_STEEL")) |l| std.fmt.parseInt(u8, std.mem.sliceTo(l, 0), 10) catch 0 else settings.sword_kit;
    selected = rules.Arsenal.resolve(kit, id);
    const element = if (std.c.getenv("DF_ELEMENT")) |l| std.fmt.parseInt(u8, std.mem.sliceTo(l, 0), 10) catch 0 else settings.sword_elements[selected];
    selected = rules.Arsenal.dressed(selected, element + 1);
    if (std.c.getenv("DF_FOE_ELEMENT")) |l| foe_element = std.fmt.parseInt(u8, std.mem.sliceTo(l, 0), 10) catch null;
}

pub const Drill = struct {
    pub fn start(own: rules.Kit, tone: ?u8, foe_tone: ?u8) void {
        on = true;
        hosted = false;
        begun = true;
        you = 0;
        slips = @splat(.{});
        turns = @splat(0);
        now_alpha = 1;
        match = .init(.duel, .{ .at = .{ .y = shared.terrain.height(0, 0) } });
        finale.reset();

        for ([2]?u8{ tone, foe_tone }, 0..) |element, i| {
            const steel = rules.Arsenal.resolve(own, if (own == .long) 0 else 1);

            match.seat(i, own, if (element) |e| rules.Arsenal.dressed(steel, e + 1) else steel, false);
        }

        match.begin();
        read_to = 0;
        swordanim.reset();
        for (&match.fighters, &yaws) |f, *yaw| yaw.* = f.yaw;
    }

    pub fn stop() void {
        on = false;
        begun = false;
        match = .{};
        finale.reset();
        swordanim.reset();
    }

    pub fn step(in: *const [slots]rules.Input) void {
        for (&match.fighters, &yaws) |f, *yaw| yaw.* = f.yaw;
        match.step(in, world.pieces);

        while (read_to != match.total) : (read_to +%= 1) {
            const e = match.events[read_to % rules.event_ring];

            if (e.kind != .fall or !match.felled()) swordanim.event(e);
        }

        finale.advance(&match, movement.dt, .{ .x = 4, .y = 2 }, .{ .y = 1 });

        if (finale.now) |*s| {
            const hero = view(s.hero).?;
            const foe = view(s.foe).?;

            for (finale.blows()) |b| {
                if (b.kind != .swing and s.crossed(b.t)) swordanim.event(finale.strike(b, hero.pos, foe.pos));
            }

            for ([_]bool{ true, false }) |side| {
                if (finale.beat(side)) |e| swordanim.event(e);
            }
        }

        swordanim.update(undefined, movement.dt * finale.pace());
    }
};

test "sword controls keep short taps and move with the camera across view changes" {
    const g = try std.testing.allocator.create(Game);
    defer std.testing.allocator.destroy(g);
    const saved = .{ on, cam, match, held, latched, pressed_cut, axes, settings.sword_first };
    defer on, cam, match, held, latched, pressed_cut, axes, settings.sword_first = saved;

    on = true;
    settings.sword_first = false;
    cam = .{ .ready = true, .way = 0, .pitch = 0 };
    match = .{ .phase = .fight };
    match.fighters[you] = .{ .used = true, .foe = 1, .hp = 100 };
    held = 0;
    latched = 0;
    pressed_cut = null;
    g.player = .{ .pos = .{} };
    g.yaw = left_yaw + std.math.pi / 2.0;
    g.pitch = left_pitch + 0.2;
    read(g, .{ .forward = 1, .third = true, .fire_pressed = true }, false, null, movement.dt);
    try std.testing.expect(firstPerson());
    const pov = camera(g).?;
    try std.testing.expect(pov.forward.distance(math.lookDir(std.math.pi / 2.0, 0.2)) < 0.0001);
    try std.testing.expect(steer().way().x > 0.999);
    cam.cut = std.math.pi;
    try std.testing.expect(camera(g).?.forward.x < -0.97);
    try std.testing.expect(steer().way().x > 0.999);
    cam.cut = 0;
    g.yaw = left_yaw;
    g.pitch = left_pitch;
    read(g, .{ .right = 1, .third = true }, false, null, movement.dt);
    try std.testing.expect(!firstPerson());
    try std.testing.expect(steer().has(Button.attack));
    try std.testing.expect(steer().way().x > 0.999);
    latched = 0;
    pressed_cut = null;
    try std.testing.expect(steer().way().z > 0.999);
    read(g, .{ .forward = -1, .fire_pressed = true }, false, null, movement.dt / 3);
    read(g, .{}, false, null, movement.dt / 3);
    try std.testing.expect(steer().way().x < -0.999 and steer().has(Button.attack));
}
