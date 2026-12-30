const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const jobs = @import("jobs.zig");
const c = std.c;

const math = shared.math;
const movement = shared.movement;
const nav = shared.nav;
const team = shared.team;
const terrain = shared.terrain;
const weapons = shared.weapons;
const world = shared.world;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

const gpa = std.heap.page_allocator;
const dt: f32 = 1.0 / 60.0;
const people = shared.net.max_slots;
const you: usize = game_mod.you;
const maps = [_]terrain.Map{ .desert, .islands, .alpine, .construction, .japan, .forest, .neon };

const Watch = struct {
    alive: bool = false,
    pos: Vec3 = .{},
    yaw: f32 = 0,
    turn: f32 = 0,
    born: f32 = 0,
    fresh: bool = false,
    wish: Vec3 = .{},
    anchor: Vec3 = .{},
    anchor_t: f32 = 0,
    anchor_push: f32 = 0,
    reported: bool = false,
    blocked: f32 = 0,
    idle: f32 = 0,
    gawk: f32 = 0,
    wet: f32 = 0,
    kills: u32 = 0,
    flight: ?usize = null,
    flight_t: f32 = 0,
    flipped: f32 = 10,
    tag: u16 = 0,
};

const Spot = struct { at: Vec3, n: u32, seconds: f32 };

const Heat = struct {
    spots: [512]Spot = undefined,
    n: usize = 0,

    fn add(h: *Heat, at: Vec3, seconds: f32) void {
        for (h.spots[0..h.n]) |*s| {
            if (s.at.distance(at) > 3) continue;

            s.n += 1;
            s.seconds += seconds;

            return;
        }

        if (h.n == h.spots.len) return;

        h.spots[h.n] = .{ .at = at, .n = 1, .seconds = seconds };
        h.n += 1;
    }

    fn show(h: *Heat, name: []const u8, top: usize) void {
        if (h.n == 0) return;

        std.mem.sort(Spot, h.spots[0..h.n], {}, struct {
            fn before(_: void, a: Spot, b: Spot) bool {
                return a.seconds > b.seconds;
            }
        }.before);

        std.debug.print("    {s}:", .{name});

        for (h.spots[0..@min(top, h.n)]) |s| std.debug.print(" ({d:.1},{d:.1},{d:.1})x{d}/{d:.0}s", .{ s.at.x, s.at.y, s.at.z, s.n, s.seconds });

        std.debug.print("\n", .{});
    }
};

pub const Report = struct {
    minutes: f32 = 0,
    life: f32 = 0,
    stuck: u32 = 0,
    stuck_s: f32 = 0,
    blocked_s: f32 = 0,
    idle_s: f32 = 0,
    gawk_s: f32 = 0,
    still_s: f32 = 0,
    outside_s: f32 = 0,
    warps: u32 = 0,
    drowned: u32 = 0,
    wet_s: f32 = 0,
    fell: u32 = 0,
    spawns: u32 = 0,
    spawn_in: u32 = 0,
    spawn_wall: u32 = 0,
    spawn_cut: u32 = 0,
    spawn_near: u32 = 0,
    spawn_seen: u32 = 0,
    spawn_kills: u32 = 0,
    deaths: u32 = 0,
    player_deaths: u32 = 0,
    player_kills: u32 = 0,
    player_spawn_kills: u32 = 0,
    pads: u32 = 0,
    pad_miss: u32 = 0,
    snaps: u32 = 0,
    shots: u32 = 0,
    facing_s: f32 = 0,
    hurt: f32 = 0,
    flips: u32 = 0,
    turn_max: f32 = 0,
    matches: u32 = 0,
    wins: [2]u32 = .{ 0, 0 },
    points: [2]u32 = .{ 0, 0 },
    high: u32 = 0,
    low: u32 = 0,
    cost: f64 = 0,
    worst: f64 = 0,
    frames: u64 = 0,
    cells: usize = 0,
    cut: usize = 0,
    trod: usize = 0,
};

const Heats = struct { stuck: Heat = .{}, blocked: Heat = .{}, warp: Heat = .{}, wet: Heat = .{}, fell: Heat = .{}, idle: Heat = .{}, gawk: Heat = .{}, outside: Heat = .{}, wall: Heat = .{}, cut: Heat = .{}, near: Heat = .{}, inside: Heat = .{}, miss: Heat = .{} };

fn clock() f64 {
    var ts: c.timespec = undefined;

    _ = c.clock_gettime(c.CLOCK.THREAD_CPUTIME_ID, &ts);

    return @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) * 1e-9;
}

fn load(map: terrain.Map) void {
    terrain.current = map;
    terrain.configure();
    world.reset(gpa);
    world.build(gpa);
    shared.grid.reset();

    nav.prepare(world.pieces, terrain.play - 4);

    while (!nav.ready()) nav.prepare(world.pieces, terrain.play - 4);
}

fn alive(g: *const Game, i: usize) bool {
    return if (i == you) g.dead <= 0 else g.bots.items[i].alive();
}

fn bodyOf(g: *const Game, i: usize) movement.Player {
    return if (i == you) g.player else g.bots.items[i].body;
}

fn openTo(from: Vec3, to: Vec3) bool {
    const line = to.sub(from);
    const d = @max(line.length(), 0.01);

    return movement.raycast(world.pieces, from, line.scale(1 / d), d - 0.4) == null;
}

const Driver = struct {
    mind: shared.botmind.Mind,
    hubs: [4]Vec3 = undefined,
    count: usize = 0,
    fields: nav.Pool(4) = .{ .per_field = 1500, .per_tick = 1500 },
    was_dead: bool = false,
    seen: f32 = 0,
    wait: f32 = 0,

    fn init() Driver {
        var d: Driver = .{ .mind = shared.botmind.Mind.init(you) };

        d.count = shared.botmind.pickHubs(world.weapon_spots, &d.hubs);

        if (d.count == 0) d.count = shared.botmind.pickHubs(world.spawns, &d.hubs);

        return d;
    }

    fn play(d: *Driver, g: *Game, tick: u64, rng: std.Random) game_mod.Controls {
        if (g.dead > 0) {
            d.was_dead = true;

            return .{};
        }

        if (d.was_dead) {
            d.was_dead = false;
            d.mind.respawn();
        }

        var others: [people]shared.botmind.Other = undefined;
        var n: usize = 0;

        for (g.bots.items, 0..) |o, j| {
            if (!o.alive() or !game_mod.hostileSlot(you, j)) continue;

            others[n] = .{ .slot = @intCast(j), .center = o.body.center(), .look = math.flatDir(o.yaw), .hp = o.hp / o.max_hp, .loud = o.mind.isLoud() };
            n += 1;
        }

        const held = g.arsenal.current();
        const me: shared.botmind.Me = .{
            .slot = @intCast(you),
            .pos = g.player.pos,
            .eye = g.player.eye(),
            .yaw = g.yaw,
            .hp = g.hp / 100,
            .hurt = g.since_hurt,
            .attacker = g.hit_by,
            .spec = held.spec(),
            .mag = held.mag,
            .reloading = g.arsenal.reloading > 0,
            .hubs = d.hubs[0..d.count],
        };

        d.mind.update(me, others[0..n], world.pieces, rng, dt);

        var target: ?Vec3 = null;

        if (d.mind.foe < people and alive(g, d.mind.foe)) {
            const at = bodyOf(g, d.mind.foe).center();

            if (openTo(me.eye, at)) target = at;
        }

        const field = if (d.mind.hubAt()) |h| d.fields.get(h, nav.goalFor(d.hubs[h]), tick) else null;
        const route = if (field) |f| f.toward(g.player.pos, 2) else null;
        var input = d.mind.steer(me, &g.yaw, &g.pitch, target, route, dt, rng);

        input.yaw = g.yaw;

        if (shared.botmind.edgeAhead(world.pieces, g.player.pos, input)) {
            input.forward = 0;
            input.right = 0;
            d.mind.roam_t = 0;
        }

        d.seen = if (target != null) d.seen + dt else @max(0, d.seen - dt * 0.5);
        d.wait -= dt;

        const fire = target != null and d.mind.aim and d.seen > 0.45 and d.wait <= 0;

        if (fire) {
            d.mind.fired();
            d.wait = shared.botmind.cadence(held.spec(), rng.float(f32));
        }

        return .{ .forward = input.forward, .right = input.right, .jump = input.jump, .sprint = input.sprint, .fire_down = fire, .fire_pressed = fire, .reload = d.mind.want_reload };
    }
};

fn region(cut: *usize, total: *usize) ![]bool {
    const n = nav.sideCells();
    const seen = try gpa.alloc(bool, n * n);
    const queue = try gpa.alloc(u32, n * n);

    defer gpa.free(queue);
    @memset(seen, false);

    var tail: usize = 0;

    for (world.spawns) |s| {
        const at = nav.cellAt(s) orelse continue;

        if (seen[at]) continue;

        seen[at] = true;
        queue[tail] = @intCast(at);
        tail += 1;
    }

    var head: usize = 0;

    while (head < tail) : (head += 1) {
        var out: [12]usize = undefined;

        for (nav.exits(queue[head], &out)) |to| {
            if (seen[to]) continue;

            seen[to] = true;
            queue[tail] = @intCast(to);
            tail += 1;
        }
    }

    total.* = 0;
    cut.* = 0;

    for (0..n * n) |i| {
        if (!nav.standable(i)) continue;

        total.* += 1;

        if (!seen[i]) cut.* += 1;
    }

    return seen;
}

pub fn play(map: terrain.Map, mode: team.Mode, sniper: bool, matches: u32, seconds: f32, seed: u64, out: *Report, heats: *Heats) !void {
    load(map);

    game_mod.team_mode = mode;
    game_mod.sniper_only = sniper;

    const linked = try region(&out.cut, &out.cells);

    defer gpa.free(linked);

    const trod = try gpa.alloc(bool, linked.len);

    defer gpa.free(trod);
    @memset(trod, false);

    const g = try gpa.create(Game);

    defer gpa.destroy(g);

    g.* = Game.init(seed);
    g.parkVehicles();

    var driver = Driver.init();
    var prng = std.Random.DefaultPrng.init(seed +% 99);
    var w: [people]Watch = @splat(.{});
    var tick: u64 = 0;
    var last: shared.net.Phase = .waiting;
    var done: u32 = 0;
    const limit: u64 = @intFromFloat(seconds * 60);

    while (done < matches and tick < limit * matches) : (tick += 1) {
        const con = driver.play(g, tick, prng.random());
        const view = g.view();

        g.simulate(dt, con);

        const health = g.hp;
        const start = clock();

        g.update(dt, con, view);

        const spent = clock() - start;

        if (g.dead <= 0 or g.hp <= 0) out.hurt += @max(0, health - @max(0, g.hp));

        out.cost += spent;
        out.worst = @max(out.worst, spent);

        if (spent > 250e-6 and c.getenv("DF_MATCHLOG") != null) std.debug.print("slow {d:.0} us, left {d:.2}\n", .{ spent * 1e6, g.match_left });
        out.frames += 1;

        if (g.match_phase == .live and last == .waiting or last == .results and g.match_phase == .live) w = @splat(.{});

        if (g.match_phase == .results and last == .live) {
            out.player_kills += g.kills;
            done += 1;
            out.matches += 1;

            if (mode.active()) {
                out.points[0] += g.score[0];
                out.points[1] += g.score[1];

                if (g.score[0] != g.score[1]) out.wins[if (g.score[0] > g.score[1]) 0 else 1] += 1;
            } else {
                var hi: u32 = 0;
                var lo: u32 = 999;

                for (g.bots.items[0..you]) |b| {
                    hi = @max(hi, b.kills);
                    lo = @min(lo, b.kills);
                }

                out.high += hi;
                out.low += lo;
            }
        }

        last = g.match_phase;

        if (g.match_phase != .live) continue;

        out.minutes += dt / 60;

        for (0..people) |i| watch(g, i, &w[i], out, heats, linked, trod);
    }

    for (trod, linked) |t, l| {
        if (t and l) out.trod += 1;
    }
}

var causes: [64][64]u32 = @splat(@splat(0));

fn tagOf(b: *const game_mod.Bot) u16 {
    return @as(u16, @backingInt(b.mind.mode)) | @as(u16, @backingInt(b.mind.tactic)) << 2 | @as(u16, @intFromBool(b.detour_t > 0)) << 5;
}

fn showCauses() void {
    for (0..10) |_| {
        var best: [2]usize = .{ 0, 0 };

        for (&causes, 0..) |*row, a| {
            for (row, 0..) |n, b| {
                if (n > causes[best[0]][best[1]]) best = .{ a, b };
            }
        }

        const n = causes[best[0]][best[1]];

        if (n == 0) return;

        std.debug.print("    flip x{d}: {s}/{s}/{d} to {s}/{s}/{d}\n", .{ n, tagName(best[0], 0), tagName(best[0], 1), best[0] >> 5, tagName(best[1], 0), tagName(best[1], 1), best[1] >> 5 });
        causes[best[0]][best[1]] = 0;
    }
}

fn tagName(tag: usize, part: u1) []const u8 {
    const modes = [_][]const u8{ "roam", "hunt", "fight", "fall_back" };
    const tactics = [_][]const u8{ "duel", "push", "hold", "peek", "rotate", "?", "?", "?" };

    return if (part == 0) modes[tag & 3] else tactics[tag >> 2 & 7];
}

fn watch(g: *Game, i: usize, s: *Watch, out: *Report, heats: *Heats, linked: []const bool, trod: []bool) void {
    const bot = i != you;

    if (bot and !g.bots.items[i].active) {
        s.alive = false;

        return;
    }

    const now = alive(g, i);
    const body = bodyOf(g, i);

    if (!now) {
        if (s.alive) {
            out.deaths += 1;

            if (!bot) out.player_deaths += 1;

            if (g.time - s.born < 3) {
                out.spawn_kills += 1;

                if (!bot) out.player_spawn_kills += 1;
            }

            if (body.pos.y < movement.kill_y) {
                out.fell += 1;
                heats.fell.add(s.anchor, 1);
            }
        }

        s.alive = false;

        return;
    }

    const yaw = if (bot) g.bots.items[i].yaw else g.yaw;

    if (!s.alive or (bot and s.pos.distance(body.pos) > 4)) {
        if (s.alive) {
            out.warps += 1;

            if (c.getenv("DF_MATCHLOG") != null) std.debug.print("warp bot {d} t {d:.1} from {d:.2},{d:.2},{d:.2} to {d:.2},{d:.2},{d:.2} mark {d:.1} vel {d:.1},{d:.1},{d:.1}\n", .{ i, g.time, s.pos.x, s.pos.y, s.pos.z, body.pos.x, body.pos.y, body.pos.z, if (bot) g.bots.items[i].mark_t else 0, body.vel.x, body.vel.y, body.vel.z });

            heats.warp.add(s.pos, 1);
        }

        s.* = .{ .alive = true, .pos = body.pos, .yaw = yaw, .born = g.time, .anchor = body.pos };
        out.spawns += 1;
        spawned(g, i, body, yaw, out, heats, linked);

        return;
    }

    out.life += dt;

    if (nav.cellAt(body.pos)) |cell| trod[cell] = true;

    if (body.launched) {
        for (shared.jumppads.list(), 0..) |p, k| {
            if (p.pos().distance(body.pos) > 4) continue;

            s.flight = k;
            s.flight_t = 0;
            out.pads += 1;
        }
    } else if (s.flight) |k| {
        s.flight_t += dt;

        if (body.grounded) {
            const land = shared.jumppads.list()[k].landing();

            if (body.pos.sub(land).flatLength() > 3.5 or @abs(body.pos.y - land.y) > 1.5) {
                out.pad_miss += 1;
                heats.miss.add(body.pos, 1);
            }

            s.flight = null;
        }
    }

    if (movement.adrift(world.pieces, body.pos)) {
        out.wet_s += dt;
        s.wet += dt;
        heats.wet.add(body.pos, dt);

        if (s.wet > 3 and s.wet - dt <= 3) out.drowned += 1;
    } else s.wet = 0;

    if (bot) {
        const b = &g.bots.items[i];
        const rate = @abs(@mod(yaw - s.yaw + std.math.pi, std.math.tau) - std.math.pi) / dt * std.math.sign(@mod(yaw - s.yaw + std.math.pi, std.math.tau) - std.math.pi);

        out.turn_max = @max(out.turn_max, @abs(rate));

        if (@abs(rate - s.turn) > 2.5) out.snaps += 1;

        s.turn = rate;

        const fwd = math.flatDir(b.input.yaw);
        const wish = fwd.scale(b.input.forward).add(fwd.cross(math.up).scale(b.input.right));
        const push = wish.flatLength();

        s.flipped += dt;

        if (push > 0.3 and s.wish.flatLength() > 0.3 and wish.dot(s.wish) < -0.5 * push * s.wish.flatLength()) {
            if (s.flipped < 0.35) {
                out.flips += 1;
                causes[s.tag % 64][tagOf(b) % 64] += 1;

                if (c.getenv("DF_MATCHTRACE") != null) std.debug.print("flip {d} t {d:.2} {s} at {d:.2},{d:.2},{d:.2} yaw {d:.2} goal {d:.1},{d:.1} hub {d} mate {d} foe {d} slot {d} wish {d:.2},{d:.2} from {d:.2},{d:.2} detour {d:.1} stuck {d:.1} mark {d:.1}\n", .{ i, g.time, @tagName(b.mind.mode), body.pos.x, body.pos.y, body.pos.z, yaw, b.mind.goal.x, b.mind.goal.z, b.mind.hub, b.mind.escort_slot, b.mind.foe, b.mind.roam_slot, wish.x, wish.z, s.wish.x, s.wish.z, b.detour_t, b.stuck, b.mark_t });
            }

            s.flipped = 0;
        }

        s.wish = wish;
        s.tag = tagOf(b);
        s.anchor_t += dt;

        if (push > 0.3) s.anchor_push += dt;

        if (body.pos.distance(s.anchor) > 1.2) {
            s.anchor = body.pos;
            s.anchor_t = 0;
            s.anchor_push = 0;
            s.reported = false;
        }

        if (s.anchor_t > 2.5 and s.anchor_push > s.anchor_t * 0.6 and b.swing < 0 and !(b.mind.mode == .fight)) {
            out.stuck_s += dt;
            heats.stuck.add(body.pos, dt);

            if (!s.reported) out.stuck += 1;

            s.reported = true;
        }

        const speed = body.pos.sub(s.pos).flatLength() / dt;

        if (push > 0.5 and speed < 1.2 and body.grounded) {
            s.blocked += dt;

            if (s.blocked > 0.35) {
                out.blocked_s += dt;
                heats.blocked.add(body.pos, dt);
            }
        } else s.blocked = 0;

        if (push < 0.1 and b.mind.foe == shared.botmind.none and !b.mind.holding()) {
            s.idle += dt;

            if (s.idle > 1.5) {
                out.idle_s += dt;
                heats.idle.add(body.pos, dt);
            }
        } else s.idle = 0;
    }

    if (bot) {
        const b = &g.bots.items[i];

        if (body.vel.flatLength() < 0.3) out.still_s += dt;

        if (b.mind.foe == you and b.shot > 0.119) out.shots += 1;
        if (b.mind.foe == you and b.seen > 0.1) out.facing_s += dt;

        if (b.input.forward == 0 and b.input.right == 0 and b.mind.visible != 0 and b.shot <= 0 and b.reload <= 0 and b.swing < 0) {
            s.gawk += dt;

            if (s.gawk > 1.2) {
                out.gawk_s += dt;
                heats.gawk.add(body.pos, dt);
            }
        } else s.gawk = 0;
    }

    if (@max(@abs(body.pos.x), @abs(body.pos.z)) > terrain.play) {
        out.outside_s += dt;
        heats.outside.add(body.pos, dt);
    }

    s.pos = body.pos;
    s.yaw = yaw;
}

fn spawned(g: *Game, i: usize, body: movement.Player, yaw: f32, out: *Report, heats: *Heats, linked: []const bool) void {
    const at = body.pos;

    if (movement.solidAt(world.pieces, at.add(.{ .y = 0.05 }))) {
        out.spawn_in += 1;
        heats.inside.add(at, 1);
    }

    if (movement.raycast(world.pieces, body.eye(), math.flatDir(yaw), 3) != null) {
        out.spawn_wall += 1;
        heats.wall.add(at, 1);
    }

    const cell = nav.cellAt(at);

    if (cell == null or !linked[cell.?]) {
        out.spawn_cut += 1;
        heats.cut.add(at, 1);
    }

    var close = false;
    var seen = false;

    for (0..people) |j| {
        if (j == i or !alive(g, j) or !game_mod.hostileSlot(i, j)) continue;
        if (j != you and !g.bots.items[j].active) continue;

        const o = bodyOf(g, j);
        const d = o.pos.distance(at);

        if (d < 12) close = true;
        if (d < 40 and openTo(o.eye(), body.center())) seen = true;
    }

    if (close) {
        out.spawn_near += 1;
        heats.near.add(at, 1);
    }

    if (seen) out.spawn_seen += 1;

    if (close and c.getenv("DF_MATCHLOG") != null) std.debug.print("near spawn {d} t {d:.1} left {d:.0} at {d:.1},{d:.1}\n", .{ i, g.time, g.match_left, at.x, at.z });
}

fn per(n: anytype, life: f32) f32 {
    const v: f32 = if (@typeInfo(@TypeOf(n)) == .float) @floatCast(n) else @floatFromInt(n);

    return v / @max(life / 600, 0.001);
}

fn show(name: []const u8, mode: []const u8, r: Report) void {
    const life = r.life;

    std.debug.print("{s: <12} {s: <4} m{d} {d:.0}min | per 10 bot-min: stuck {d:.2} ({d:.1}s) blocked {d:.1}s idle {d:.1}s gawk {d:.1}s still {d:.0}s outside {d:.1}s warps {d:.2} wet {d:.1}s flips {d:.1} snaps {d:.0} turn {d:.0} |", .{ name, mode, r.matches, r.minutes, per(r.stuck, life), per(r.stuck_s, life), per(r.blocked_s, life), per(r.idle_s, life), per(r.gawk_s, life), per(r.still_s, life), per(r.outside_s, life), per(r.warps, life), per(r.wet_s, life), per(r.flips, life), per(r.snaps, life), r.turn_max });
    std.debug.print(" fell {d} drowned {d} | spawns {d} in {d} wall {d} cut {d} near {d} seen {d} spawnkill {d}/{d} (you {d}/{d}, kills {d}) |", .{ r.fell, r.drowned, r.spawns, r.spawn_in, r.spawn_wall, r.spawn_cut, r.spawn_near, r.spawn_seen, r.spawn_kills, r.deaths, r.player_spawn_kills, r.player_deaths, r.player_kills });
    std.debug.print(" at you: {d:.0}s in sight, {d} shots, {d:.1} hp a shot |", .{ r.facing_s, r.shots, r.hurt / @as(f32, @floatFromInt(@max(1, r.shots))) });
    std.debug.print(" pads {d} miss {d} | wins {d}-{d} pts {d}-{d} hi/lo {d}/{d} | cut {d}/{d} trod {d} | {d:.1} us avg {d:.0} worst\n", .{ r.pads, r.pad_miss, r.wins[0], r.wins[1], r.points[0], r.points[1], r.high, r.low, r.cut, r.cells, r.trod, r.cost * 1e6 / @as(f64, @floatFromInt(@max(1, r.frames))), r.worst * 1e6 });
}

fn number(name: [*:0]const u8, or_else: f32) f32 {
    const text = c.getenv(name) orelse return or_else;

    return std.fmt.parseFloat(f32, std.mem.span(text)) catch or_else;
}

test "offline bot matches" {
    _ = @import("survival.zig");

    const deep = c.getenv("DF_MATCHSIM") != null;
    const matches: u32 = @intFromFloat(number("DF_MATCHSIM", 1));
    const seconds = number("DF_MATCHSECS", if (deep) 700 else 45);
    const only = c.getenv("DF_MATCHMAP");
    const heats = try gpa.create(Heats);

    defer gpa.destroy(heats);

    jobs.enabled = false;

    const level = game_mod.difficulty;

    defer game_mod.difficulty = level;

    if (c.getenv("DF_MATCHLEVEL")) |name| game_mod.difficulty = std.meta.stringToEnum(@TypeOf(level), std.mem.span(name)) orelse level;

    for (maps) |map| {
        if (only) |name| {
            if (!std.mem.eql(u8, std.mem.span(name), @tagName(map))) continue;
        }

        heats.* = .{};

        const Kind = struct { mode: team.Mode, sniper: bool, name: []const u8 };

        for ([_]Kind{ .{ .mode = .ffa, .sniper = false, .name = "ffa" }, .{ .mode = .tdm3, .sniper = false, .name = "3v3" }, .{ .mode = .tdm5, .sniper = false, .name = "5v5" } }) |kind| {
            var r: Report = .{};

            try play(map, kind.mode, kind.sniper, matches, seconds, 7 + @as(u64, @intFromFloat(number("DF_MATCHSEED", 0))), &r, heats);

            show(@tagName(map), kind.name, r);

            if (!deep) {
                try std.testing.expectEqual(@as(u32, 0), r.spawn_in);
                try std.testing.expectEqual(@as(u32, 0), r.spawn_cut);
                try std.testing.expectEqual(@as(u32, 0), r.fell + r.drowned);
                try std.testing.expect(per(r.warps, r.life) < 1);
            }
        }

        if (!deep) continue;

        showCauses();

        inline for (@typeInfo(Heats).@"struct".field_names) |f| @field(heats, f).show(f, 10);
    }
}

test "tennis.zig: grenade badminton plays out on every map" {
    try tennisMatches(false);
}

test "tennis.zig: grenade badminton plays out one against one" {
    try tennisMatches(true);
}

test "tennis respawn keeps the active racket before the next simulation step" {
    const tennis = @import("tennis.zig");
    const old_team = game_mod.team_mode;
    const old_tennis = tennis.on;
    const old_jobs = jobs.enabled;
    defer {
        game_mod.team_mode = old_team;
        tennis.on = old_tennis;
        jobs.enabled = old_jobs;
    }
    jobs.enabled = false;
    tennis.on = true;
    game_mod.team_mode = .tdm3;
    load(maps[0]);
    const g = try gpa.create(Game);
    defer gpa.destroy(g);
    g.* = Game.init(11);
    tennis.start(g);
    const racket = game_mod.lockedWeapon().?;
    g.arsenal.lock(racket);
    g.respawn();
    try std.testing.expectEqual(game_mod.knife_slot, g.arsenal.active);
    try std.testing.expectEqual(racket, g.arsenal.current().weapon);
    try std.testing.expectEqual(0, g.arsenal.switching);
}

test "tennis.zig: a click swings the racket at once, even with nothing to hit" {
    const tennis = @import("tennis.zig");

    jobs.enabled = false;
    tennis.on = true;
    game_mod.team_mode = .tdm3;

    defer {
        tennis.on = false;
        game_mod.team_mode = .ffa;
    }

    load(maps[0]);

    const g = try gpa.create(Game);

    defer gpa.destroy(g);

    g.* = Game.init(11);
    g.parkVehicles();
    tennis.start(g);
    tennis.state.server = 1 - @import("shared").team.of(game_mod.you);
    tennis.state.wait = 60;
    g.match_phase = .live;

    const click: game_mod.Controls = .{ .shots = .{ true, false, false, false } };

    for (0..30) |_| stepOnce(g, .{});

    for (0..3) |_| {
        stepOnce(g, click);
        try std.testing.expect(tennis.state.swings[game_mod.you].shown());
        try std.testing.expect(tennis.state.swings[game_mod.you].t < 0.02);

        for (0..20) |_| stepOnce(g, click);

        try std.testing.expect(tennis.state.swings[game_mod.you].t > 0.3);

        for (0..8) |_| stepOnce(g, .{});
    }
}

fn stepOnce(g: *Game, con: game_mod.Controls) void {
    const view = g.view();

    g.simulate(dt, con);
    g.update(dt, con, view);
}

fn tennisMatches(duel: bool) !void {
    const racket = @import("racket.zig");
    const tennis = @import("tennis.zig");
    const deep = c.getenv("DF_TENNISSIM") != null;
    const trace = c.getenv("DF_TENNISLOG") != null;
    const level = game_mod.difficulty;

    jobs.enabled = false;
    tennis.on = true;
    tennis.duel = duel;
    tennis.auto = true;
    game_mod.team_mode = .tdm3;

    defer {
        tennis.on = false;
        tennis.duel = false;
        tennis.auto = false;
        game_mod.team_mode = .ffa;
        game_mod.difficulty = level;
    }

    for (maps) |map| {
        load(map);

        const g = try gpa.create(Game);

        defer gpa.destroy(g);

        g.* = Game.init(11);
        g.parkVehicles();

        const looking = clock();

        tennis.start(g);

        const search_ms = (clock() - looking) * 1000;
        const con: game_mod.Controls = .{};
        var tick: u32 = 0;
        var points: u32 = 0;
        var hits: u32 = 0;
        var mine: u32 = 0;
        var stray: f32 = 0;
        var was: tennis.Phase = .serve;
        var last: Vec3 = .{};
        const start = clock();

        var face: math.Vec3 = .{};
        var jump: f32 = 0;

        while (tick < 60 * 600 and g.match_phase != .results) : (tick += 1) {
            const before = tennis.state.hits;
            const view = g.view();

            g.simulate(dt, con);
            g.update(dt, con, view);

            const now = racket.head(racket.grip(g, .{ .kx = 0.65, .ky = 1.43 }, .{ .kx = 0.9, .ky = 1.96, .sx = 0.1, .sy = -0.05 }));

            if (tick > 0) {
                const moved = now.distance(face);

                if (deep and moved > @max(0.15, jump)) std.debug.print("  racket moved {d:.3} m, live {}, {s} lead {d:.3}, swing {d:.3}\n", .{ moved, tennis.state.swings[you].live, @tagName(tennis.state.swings[you].stroke), tennis.state.swings[you].lead, tennis.state.swings[you].t });

                jump = @max(jump, moved);
            }

            face = now;

            if (tennis.state.phase == .point and tennis.sincePoint() >= 0.8) {
                const swing = @import("swing.zig");
                const winner = tennis.state.winner;
                const slot = if (winner == team.of(you)) you else winner;
                const body = if (slot == you) &g.player else &g.bots.items[slot].body;
                const pose = swing.actOf(g, slot, body, body.pos, .world, 1);

                try std.testing.expectEqual(@as(f32, 0), pose.lift);
                if (!tennis.state.swings[slot].shown()) try std.testing.expectApproxEqAbs(swing.guard_key.hand.y, pose.hand.y, 0.013);
            }

            if (tennis.state.hits > before) {
                hits += 1;

                if (tennis.state.hitter == team.of(you)) mine += 1;
            }

            if (was != .point and tennis.state.phase == .point) {
                points += 1;

                if (trace) {
                    const at = tennis.state.court.local(last);
                    const to = tennis.state.court.local(tennis.state.landing);

                    std.debug.print("  {s} {d:.1} s: {d} hits, by side {d}, ball at {d:.1},{d:.1} up {d:.1}, meant {d:.1},{d:.1}, due {d:.2}\n", .{ @tagName(map), @as(f32, @floatFromInt(tick)) / 60, tennis.state.hits, tennis.state.hitter, at[0], at[1], last.y - tennis.state.court.at.y, to[0], to[1], tennis.state.due() });
                }
            }

            if (tennis.ball(g)) |p| last = p.pos;

            was = tennis.state.phase;

            for (g.bots.items, 0..) |b, i| {
                if (!b.alive() or i >= you) continue;

                const side = tennis.state.court.local(b.body.pos)[1] * (if (team.of(@intCast(i)) == 0) @as(f32, -1) else 1);

                stray = @max(stray, -side);
            }
        }

        if (deep) std.debug.print("{s}: court ({d:.1},{d:.1},{d:.1}) limit {d:.2}, {d:.0} s, {d} points, {d:.1} hits a point, best rally {d}, score {d}-{d}, furthest over the net {d:.1} m, {d:.1} ms cpu a second, court found in {d:.0} ms\n", .{ @tagName(map), tennis.state.court.at.x, tennis.state.court.at.y, tennis.state.court.at.z, tennis.spread, @as(f32, @floatFromInt(tick)) / 60, points, @as(f32, @floatFromInt(hits)) / @as(f32, @floatFromInt(@max(1, points))), tennis.state.best, g.score[0], g.score[1], stray, (clock() - start) * 1000 / (@as(f64, @floatFromInt(tick)) / 60), search_ms });

        try std.testing.expect(g.match_phase == .results);
        try std.testing.expectEqual(tennis.goal, @max(g.score[0], g.score[1]));
        try std.testing.expect(hits > points);
        try std.testing.expect(stray < 1.5);
        try std.testing.expect(jump < 0.34);
    }
}

test "points matches with equal squads end fairly on every combat map" {
    try pointsMatches();
}

const Tally = struct {
    games: u32 = 0,
    first: u32 = 0,
    seconds: f32 = 0,
    taken: u32 = 0,
    reached: [4]u32 = @splat(0),
    opened: f32 = 0,
    opens: u32 = 0,
    overtime: u32 = 0,
    fought: f32 = 0,
    empty: f32 = 0,
    kills: [2]u32 = .{ 0, 0 },
    hold: [2]f32 = .{ 0, 0 },
    stuck: f32 = 0,
    lives: f32 = 0,
    strays: u32 = 0,
    undecided: u32 = 0,
};

fn pointsMatches() !void {
    const points = @import("points.zig");
    const deep = c.getenv("DF_POINTSSIM") != null;
    const matches: u32 = if (deep) @intFromFloat(number("DF_POINTSSIM", 20)) else 1;
    const only = c.getenv("DF_POINTSMAP");
    const trace = c.getenv("DF_POINTSLOG") != null;
    const was_mode = game_mod.team_mode;

    jobs.enabled = false;

    points.on = true;
    points.ghost = true;
    game_mod.team_mode = .tdm5;

    defer {
        points.on = false;
        points.ghost = false;
        points.first = null;
        game_mod.team_mode = was_mode;
    }

    for ([_]shared.points.Mode{ .hill, .push }) |mode| {
        if (c.getenv("DF_POINTS")) |want| if (!std.mem.eql(u8, std.mem.sliceTo(want, 0), @tagName(mode))) continue;

        points.mode = mode;

        for (maps) |map| {
            if (only) |want| if (!std.mem.eql(u8, std.mem.sliceTo(want, 0), @tagName(map))) continue;

            load(map);

            var t: Tally = .{};
            const began = clock();
            var ticks: u64 = 0;

            for (0..matches) |m| ticks += try pointsMatch(@intCast(m), &t, trace);

            const cost = (clock() - began) * 1000 / @as(f64, @floatFromInt(@max(1, ticks)));
            const n: f32 = @floatFromInt(@max(1, t.games));

            std.debug.print("{s:12} {s} {d} games: {s} won {d:.0}%, {d:.0} s, captures {d:.1}, first after {d:.0} s, reached {d}/{d}/{d}, overtime {d}, contested {d:.0}%, empty {d:.0}%, kills {d:.0}/{d:.0}, hold {d:.0}/{d:.0}, stuck {d:.1}%, strays {d}, undecided {d}, {d:.3} ms a tick\n", .{ @tagName(map), @tagName(mode), t.games, if (mode == .push) "attackers" else "first corner", 100 * @as(f32, @floatFromInt(t.first)) / n, t.seconds / n, @as(f32, @floatFromInt(t.taken)) / n, t.opened / @as(f32, @floatFromInt(@max(1, t.opens))), t.reached[1], t.reached[2], t.reached[3], t.overtime, 100 * t.fought / t.seconds, 100 * t.empty / t.seconds, @as(f32, @floatFromInt(t.kills[0])) / n, @as(f32, @floatFromInt(t.kills[1])) / n, t.hold[0] / n, t.hold[1] / n, 100 * t.stuck / @max(1, t.lives), t.strays, t.undecided, cost });

            try std.testing.expectEqual(@as(u32, 0), t.undecided);
            try std.testing.expectEqual(@as(u32, 0), t.strays);
        }
    }
}

fn pointsMatch(m: u32, t: *Tally, trace: bool) !u64 {
    const points = @import("points.zig");
    const g = try gpa.create(Game);

    defer gpa.destroy(g);

    points.first = @intCast(m & 1);
    points.resetRounds();
    g.* = Game.init(1000 + m);
    g.parkVehicles();
    g.dead = 1e9;

    const con: game_mod.Controls = .{};
    const s = &points.m.state;
    var still: [people]f32 = @splat(0);
    var tick: u64 = 0;
    var first_at: ?f32 = null;
    var taken: u32 = 0;
    var owner: ?u8 = null;
    var stage: u8 = 0;
    var overtime = false;

    while (tick < 60 * 900 and g.match_phase != .results) : (tick += 1) {
        g.dead = 1e9;

        const view = g.view();

        g.simulate(dt, con);
        g.update(dt, con, view);

        if (g.match_phase == .waiting) continue;

        const changed = if (points.mode == .hill) s.point().owner != owner else s.captured() != stage;

        if (changed) {
            taken += 1;
            owner = s.point().owner;
            stage = s.captured();

            if (first_at == null) first_at = points.m.clock;
            if (trace) std.debug.print("  match {d} {d:.0} s: owner {any} stage {d} hold {d:.0}/{d:.0} clock {d:.0}\n", .{ m, points.m.clock, owner, stage, s.hold[0], s.hold[1], s.clock });
        }

        overtime = overtime or s.overtime;

        if (trace and tick % 120 == 0) {
            std.debug.print("  {d:5.0} s {s} on {d}/{d} p {d:.2} |", .{ points.m.clock, @tagName(s.phase), s.on[0], s.on[1], s.point().progress });

            for (0..2) |side| {
                std.debug.print(" {s}:", .{if (side == s.attackers) "att" else "def"});

                for (0..5) |k| {
                    const b = g.bots.items[k * 2 + side];

                    if (b.alive()) std.debug.print(" {d:.0}{s}", .{ b.body.pos.sub(points.m.zone.at).flatLength(), @tagName(b.mind.mode)[0..2] }) else std.debug.print(" x", .{});
                }
            }

            std.debug.print("\n", .{});
        }

        if (s.phase != .live) {
            for (g.bots.items, 0..) |b, i| {
                if (i >= you or !b.alive()) continue;

                if (s.held(team.of(@intCast(i))) and b.body.pos.sub(shared.pointplaces.home(points.mode, 0, if (team.of(@intCast(i)) == s.attackers) .attack else .defend)).flatLength() > shared.pointplaces.pen + 1) t.strays += 1;
            }

            continue;
        }

        if (s.on[0] > 0 and s.on[1] > 0) t.fought += dt;
        if (s.on[0] + s.on[1] == 0) t.empty += dt;

        for (g.bots.items, &still, 0..) |b, *wait, i| {
            if (i >= you or !b.alive()) continue;

            t.lives += dt;
            wait.* = if (b.body.vel.flatLength() < 0.4 and b.input.forward * b.input.forward + b.input.right * b.input.right > 0.2) wait.* + dt else 0;

            if (wait.* > 1) t.stuck += dt;
        }
    }

    t.games += 1;
    t.seconds += points.m.clock;
    t.taken += taken;
    t.overtime += @intFromBool(overtime);
    t.undecided += @intFromBool(s.winner == null);

    if (s.winner == s.attackers) t.first += 1;

    if (first_at) |at| {
        t.opened += at;
        t.opens += 1;
    }

    for (1..4) |i| {
        if (s.captured() >= i) t.reached[i] += 1;
    }

    for (g.bots.items, 0..) |b, i| {
        if (i < you) t.kills[@intFromBool(team.of(@intCast(i)) != s.attackers)] += b.kills;
    }

    t.hold[0] += s.hold[s.attackers];
    t.hold[1] += s.hold[1 - s.attackers];

    return tick;
}

test "tennis bot retreats from the net for a high serve and recovers after the return" {
    const tennis = @import("tennis.zig");
    const level = game_mod.difficulty;
    const old_team = game_mod.team_mode;
    const old_jobs = jobs.enabled;
    const active = tennis.on;
    const duel = tennis.duel;
    const auto = tennis.auto;
    defer {
        game_mod.difficulty = level;
        game_mod.team_mode = old_team;
        jobs.enabled = old_jobs;
        tennis.on = active;
        tennis.duel = duel;
        tennis.auto = auto;
    }
    jobs.enabled = false;
    tennis.on = true;
    tennis.duel = true;
    tennis.auto = false;
    game_mod.difficulty = .hard;
    game_mod.team_mode = .tdm3;
    load(.forest);
    const g = try gpa.create(Game);
    defer gpa.destroy(g);
    g.* = Game.init(11);
    g.parkVehicles();
    stepOnce(g, .{});
    tennis.state.server = team.of(game_mod.you);
    tennis.state.wait = 0;
    stepOnce(g, .{});
    const b = &g.bots.items[0];
    const court = tennis.state.court;
    var serve: game_mod.Controls = .{};
    serve.shots[@backingInt(shared.badminton.Button.clear)] = true;
    stepOnce(g, serve);
    for (0..24) |_| {
        stepOnce(g, .{});
        if (tennis.state.phase == .rally) break;
        b.body = movement.Player.spawn(tennis.ground(0, -1.1));
    }
    try std.testing.expect(tennis.state.phase == .rally);
    try std.testing.expect(@abs(court.local(b.body.pos)[1]) < 1.5);
    for (0..180) |_| {
        stepOnce(g, .{});
        if (tennis.state.hits == 2 or tennis.state.phase == .point) break;
    }
    try std.testing.expectEqual(@as(u16, 2), tennis.state.hits);
    const depth = -court.local(b.body.pos)[1];
    try std.testing.expect(depth > tennis.half_length * 0.72);
    try std.testing.expect(tennis.state.hit_at.y - court.at.y > 1.8);
    for (0..26) |_| stepOnce(g, .{});
    try std.testing.expect(-court.local(b.body.pos)[1] < depth - 0.15);
}
