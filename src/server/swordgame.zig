const std = @import("std");
const shared = @import("shared");

const net = shared.net;
const rules = shared.swordroom;
const swordnet = shared.swordnet;
const swordbot = shared.swordbot;
const world = shared.world;

const most = rules.max_fighters;
const done_s: f32 = 2.6;

pub const Game = struct {
    match: rules.Match,
    lines: [most]swordnet.Line = @splat(.{}),
    kits: [most]rules.Kit = @splat(.shield),
    weapons: [most]u8 = @splat(0),
    brains: [most]swordbot.Brain = @splat(.{}),
    inputs: [most]rules.Input = @splat(.{}),
    lags: [most]f32 = @splat(0),
    random: std.Random.DefaultPrng,

    pub fn init(mode: rules.Mode, map: shared.terrain.Map, seed: u64) Game {
        return .{ .match = .init(mode, shared.swordarena.of(map, mode)), .random = .init(seed) };
    }

    pub fn capacity(g: *const Game) usize {
        return rules.Match.capacity(g.match.mode);
    }

    pub fn again(g: *Game) void {
        g.match.phase = .waiting;
        g.match.phase_t = 0;
    }

    pub fn hear(g: *Game, e: anytype, slot: usize, in: net.Input, now: f64, time: u32) void {
        if (slot >= g.capacity()) return;

        if (!e.spawned) {
            e.spawned = true;
            e.pos = g.match.home(slot).pos;
            g.lines[slot] = .{};
        }

        e.input_at = now;
        e.look = shared.characters.normalize(in.look);
        e.colors = in.colors;

        const lag = @as(f32, @floatFromInt(std.math.clamp(time -| in.seen, 0, 400))) / 1000;

        g.lags[slot] += (lag - g.lags[slot]) * 0.05;
        g.match.late[slot] = std.math.clamp((g.lags[slot] - 0.03) * 0.5, 0, 0.06);

        const keys = in.sword orelse return;

        g.kits[slot] = keys.kit;
        g.weapons[slot] = rules.Arsenal.dressed(rules.Arsenal.resolve(keys.kit, keys.weapon), keys.weapon >> 4);
        g.lines[slot].hear(keys);
    }

    pub fn step(g: *Game, ents: anytype, live: bool) bool {
        const m = &g.match;
        const n = g.capacity();
        var changed = false;
        var seated: usize = 0;

        movementReady();

        for (ents[0..n], 0..) |*e, i| {
            const f = &m.fighters[i];
            const here = e.used and e.spawned;

            if (here and (!f.used or f.bot != e.bot)) {
                if (e.bot) {
                    g.kits[i] = if (g.random.random().boolean()) .shield else .long;
                    g.weapons[i] = 0;
                    for (ents[0..n], 0..) |other, o| {
                        if (!other.used) g.weapons[o] = 0;
                    }
                    g.weapons[i] = rules.Arsenal.bot(g.kits[i], i, g.weapons[0..n], g.random.random().int(u32));
                    g.brains[i] = .init(.normal, g.random.random().int(u64));
                    m.late[i] = 0;
                }

                m.seat(i, g.kits[i], g.weapons[i], e.bot);
                changed = true;
            } else if (!here and f.used) {
                m.leave(i);
                changed = true;
            }

            if (here) seated += 1;
        }

        if (seated < 2) {
            m.phase = .waiting;
            m.phase_t = 0;
        } else if (live and (m.phase == .waiting or (changed and m.mode == .duel))) {
            for (&m.fighters, g.kits, g.weapons) |*f, k, w| {
                f.kit = k;
                f.weapon = w;
            }

            m.begin();
        }

        for (&m.fighters, 0..) |*f, i| {
            if (!f.used) continue;

            g.inputs[i] = if (f.bot) g.brains[i].think(m, i) else g.lines[i].next();
        }

        m.step(&g.inputs, world.pieces);

        for (ents[0..n], 0..) |*e, i| {
            const f = &m.fighters[i];

            if (!f.used) continue;

            e.pos = f.body.pos;
            e.vel = f.body.vel;
            e.yaw = f.yaw;
            e.pitch = 0;
            e.grounded = f.body.grounded;
            e.hp = f.hp;
            e.alive = f.hp > 0;
            e.weapon = shared.weapons.swords[0];
            e.kills = if (m.mode == .duel) f.wins else f.kills;
            e.deaths = f.deaths;
        }

        return live and m.phase == .done and m.phase_t > (if (m.felled()) rules.finale_s + 1.2 else done_s);
    }

    pub fn update(g: *const Game) swordnet.Update {
        return .{ .match = g.match, .inputs = g.inputs };
    }

    fn movementReady() void {
        shared.grid.prepare(world.pieces);
    }
};
