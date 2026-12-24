const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const audio = @import("audio.zig");
const driving = @import("driving.zig");
const fxlib = @import("fx.zig");
const game_mod = @import("game.zig");
const haptics = @import("haptics.zig");
const mesh = @import("mesh.zig");
const nitrofx = @import("nitrofx.zig");
const nitroview = @import("nitroview.zig");
const vehicleart = @import("vehicleart.zig");

const Game = game_mod.Game;
const View = game_mod.View;
const Vec3 = shared.math.Vec3;
const math = shared.math;
const vehicle = shared.vehicle;
const race = shared.race;
const terrain = shared.terrain;
const solids = race.solids;

const reach: f32 = 90;
const rub_reach: f32 = 45;
const slow_rate: f32 = 0.34;
const slow_until: f32 = 0.27;
const slow_out: f32 = 0.22;
const dent_cap = 5;
const skin_cap = 64;
const chunk = 6000;

const Dent = struct { at: Vec3 = .{}, into: Vec3 = .{}, radius: f32 = 1, depth: f32 = 0 };

const Skin = struct {
    model: ?rl.Model = null,
    raw: []f32 = &.{},
    normals: []i8 = &.{},
    colors: []u8 = &.{},
    owner: ?u8 = null,
    serial: u8 = 0,
    dents: [dent_cap]Dent = @splat(.{}),
    count: usize = 0,
    next: usize = 0,
    next_raw: usize = 0,
    dirty: bool = false,
};

const Seen = struct { serial: u8 = 0, knocks: u8 = 0, lost: ?u8 = null, smoke: f32 = 0, emit: f32 = 0, scrape: f32 = 0, thump: f32 = 0 };

var skins: [vehicle.count]Skin = @splat(.{});
var seen: [race.racer_count]Seen = @splat(.{});
var spots: []f32 = &.{};
var tones: []u8 = &.{};

const Shot = struct { serial: u8 = 0, live: bool = false, dir: Vec3 = .{}, focus: Vec3 = .{}, eye: Vec3 = .{}, from: View = undefined, time: f32 = 0, room: f32 = 1 };

var shot: Shot = .{};

pub fn reset() void {
    seen = @splat(.{});
    shot = .{};

    for (&skins) |*s| s.owner = null;

    vehicleart.dentable = &keep;
}

pub fn release() void {
    for (&skins) |*s| drop(s);

    std.heap.page_allocator.free(spots);
    std.heap.page_allocator.free(tones);
    spots = &.{};
    tones = &.{};
    vehicleart.dentable = null;
}

fn drop(s: *Skin) void {
    if (s.model) |m| {
        for (m.meshes[0..@intCast(m.meshCount)]) |part| {
            if (part.vaoId == 0) continue;

            for ([_]usize{ position_slot, normal_slot, color_slot }) |k| {
                if (part.vboId[k] != 0) rlgl.rlUnloadVertexBuffer(part.vboId[k]);
            }

            rlgl.rlUnloadVertexArray(part.vaoId);
            rl.MemFree(part.vboId);
        }

        rl.MemFree(m.meshes);
    }

    const gpa = std.heap.page_allocator;

    gpa.free(s.raw);
    gpa.free(s.normals);
    gpa.free(s.colors);
    s.* = .{};
}

const position_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_POSITION;
const uv_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_TEXCOORD;
const normal_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_NORMAL;
const color_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_COLOR;
const index_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES;
const buffer_slots = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_BONEWEIGHTS + 1;

pub fn keep(kind: usize, source: rl.Model) void {
    const s = &skins[kind];
    const gpa = std.heap.page_allocator;
    const parts = source.meshes[0..@intCast(source.meshCount)];
    var total: usize = 0;
    var widest: usize = 0;

    drop(s);

    if (parts.len == 0 or parts.len > skin_cap) return;

    for (parts) |m| {
        if (m.vertices == null or m.normals == null or m.texcoords == null or m.vaoId == 0) return;

        total += @intCast(m.vertexCount);
        widest = @max(widest, @as(usize, @intCast(m.vertexCount)));
    }

    if (widest * 3 > spots.len) {
        gpa.free(spots);
        gpa.free(tones);
        spots = &.{};
        tones = &.{};
        spots = gpa.alloc(f32, widest * 3) catch return;
        tones = gpa.alloc(u8, widest * 4) catch return;
    }

    s.raw = gpa.alloc(f32, total * 3) catch return;
    s.normals = gpa.alloc(i8, total * 3) catch return;
    s.colors = gpa.alloc(u8, total * 4) catch return;

    const list: [*]rl.Mesh = @ptrCast(@alignCast(rl.MemAlloc(@intCast(parts.len * @sizeOf(rl.Mesh))) orelse return));
    var first: usize = 0;

    for (parts, 0..) |m, i| {
        const n: usize = @intCast(m.vertexCount);

        @memcpy(s.raw[first * 3 ..][0 .. n * 3], m.vertices[0 .. n * 3]);

        for (s.normals[first * 3 ..][0 .. n * 3], m.normals[0 .. n * 3]) |*to, v| to.* = @intFromFloat(std.math.clamp(v, -1, 1) * 127);

        if (m.colors != null) @memcpy(s.colors[first * 4 ..][0 .. n * 4], m.colors[0 .. n * 4]) else @memset(s.colors[first * 4 ..][0 .. n * 4], 255);

        list[i] = copyOf(m, s.colors[first * 4 ..][0 .. n * 4]);
        first += n;
    }

    var model = source;

    model.meshes = list;
    s.model = model;

    for (list[0..parts.len]) |m| {
        if (m.vaoId == 0) return drop(s);
    }
}

fn copyOf(source: rl.Mesh, colors: []const u8) rl.Mesh {
    var out = source;
    const n: usize = @intCast(source.vertexCount);

    out.vertices = null;
    out.texcoords = null;
    out.texcoords2 = null;
    out.normals = null;
    out.tangents = null;
    out.colors = null;
    out.vaoId = 0;
    out.vboId = @ptrCast(@alignCast(rl.MemAlloc(buffer_slots * @sizeOf(c_uint)) orelse return out));
    @memset(out.vboId[0..buffer_slots], 0);
    out.vaoId = rlgl.rlLoadVertexArray();

    if (out.vaoId == 0) return out;

    _ = rlgl.rlEnableVertexArray(out.vaoId);

    out.vboId[position_slot] = rlgl.rlLoadVertexBuffer(source.vertices, @intCast(n * 12), true);
    rlgl.rlSetVertexAttribute(position_slot, 3, rlgl.RL_FLOAT, false, 0, 0);
    rlgl.rlEnableVertexAttribute(position_slot);
    out.vboId[normal_slot] = rlgl.rlLoadVertexBuffer(source.normals, @intCast(n * 12), true);
    rlgl.rlSetVertexAttribute(normal_slot, 3, rlgl.RL_FLOAT, false, 0, 0);
    rlgl.rlEnableVertexAttribute(normal_slot);
    out.vboId[color_slot] = rlgl.rlLoadVertexBuffer(colors.ptr, @intCast(colors.len), true);
    rlgl.rlSetVertexAttribute(color_slot, 4, rlgl.RL_UNSIGNED_BYTE, true, 0, 0);
    rlgl.rlEnableVertexAttribute(color_slot);
    rlgl.rlEnableVertexBuffer(source.vboId[uv_slot]);
    rlgl.rlSetVertexAttribute(uv_slot, 2, rlgl.RL_FLOAT, false, 0, 0);
    rlgl.rlEnableVertexAttribute(uv_slot);

    if (source.indices != null) rlgl.rlEnableVertexBufferElement(source.vboId[index_slot]);

    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();

    return out;
}

pub fn body(kind: usize, slot: usize) ?rl.Model {
    const s = &skins[kind];

    return if (s.owner != null and s.owner.? == slot) s.model else null;
}

pub fn lostWheel(slot: usize) ?u8 {
    return if (slot < seen.len) seen[slot].lost else null;
}

fn claim(v: vehicle.Vehicle, slot: usize) ?*Skin {
    const s = &skins[v.kind];

    if (s.model == null) return null;

    if (s.owner) |who| {
        if (who != slot and who == driving.seat) return null;
    }

    s.owner = @intCast(slot);
    s.serial = v.smash.serial;
    s.count = 0;

    return s;
}

fn inModel(v: vehicle.Vehicle, local: Vec3) Vec3 {
    const hero = vehicleart.heroes[v.kind];
    const box = vehicle.boxOf(v);

    return local.add(.{ .y = box.hy + box.ride + hero.ground }).scale(1 / hero.scale);
}

fn press(s: *Skin, d: Dent) void {
    if (s.count == dent_cap) return;

    s.dents[s.count] = d;
    s.count += 1;
    s.next = 0;
    s.next_raw = 0;
    s.dirty = true;
}

fn bend(s: *Skin, all: bool) void {
    if (!s.dirty) return;

    const model = s.model orelse return;
    var budget: isize = if (all) std.math.maxInt(i32) else chunk;

    while (s.next < @as(usize, @intCast(model.meshCount)) and budget > 0) : (s.next += 1) {
        const part = model.meshes[s.next];
        const n: usize = @intCast(part.vertexCount);

        shape(s, s.next_raw, n);
        rlgl.rlUpdateVertexBuffer(part.vboId[position_slot], spots.ptr, @intCast(n * 12), 0);
        turn(s, s.next_raw, n);
        rlgl.rlUpdateVertexBuffer(part.vboId[normal_slot], spots.ptr, @intCast(n * 12), 0);
        rlgl.rlUpdateVertexBuffer(part.vboId[color_slot], tones.ptr, @intCast(n * 4), 0);
        s.next_raw += n;
        budget -= @intCast(n);
    }

    if (s.next >= @as(usize, @intCast(model.meshCount))) s.dirty = false;
}

const Press = struct { weight: f32, deep: f32, fold: f32 };

fn pressAt(d: Dent, p: Vec3) ?Press {
    const q = p.sub(d.at);
    const along = q.dot(d.into);
    const across = q.sub(d.into.scale(along));
    const wide = across.dot(across) / (d.radius * d.radius);

    if (wide >= 1) return null;

    const span = d.depth * 3.4;
    const t = std.math.clamp((along + d.depth * 0.25) / span, 0, 1);

    if (t >= 1) return null;

    const rim = 1 - wide;

    return .{ .weight = rim * rim * (1 - t) * (1 - t), .deep = t, .fold = along };
}

fn rough(p: Vec3) f32 {
    return @sin(p.x * 13.1 + p.z * 5.3) * @sin(p.y * 17.7 - p.x * 4.1) * 0.6 + @sin(p.z * 23.0 + p.y * 9.0) * 0.4;
}

fn crease(p: Vec3) Vec3 {
    const a = 1 - 2 * @abs(@sin(p.x * 4.3 + p.z * 2.6 + 0.7));
    const b = 1 - 2 * @abs(@sin(p.z * 5.2 - p.x * 2.1 + p.y * 3.0));
    const c = 1 - 2 * @abs(@sin(p.y * 6.1 + p.x * 3.7 - p.z * 1.9));

    return .{ .x = b * 0.7 + c * 0.3, .y = a * 0.75 + b * 0.45, .z = c * 0.6 + a * 0.4 };
}

fn shape(s: *const Skin, first: usize, n: usize) void {
    for (0..n) |i| {
        const at = (first + i) * 3;
        const p = Vec3{ .x = s.raw[at], .y = s.raw[at + 1], .z = s.raw[at + 2] };
        const tone = s.colors[(first + i) * 4 ..][0..4];
        var moved = p;
        var scuff: f32 = 0;

        for (s.dents[0..s.count]) |d| {
            const k = pressAt(d, p) orelse continue;
            const crumple = rough(p);

            const spread = @sqrt(k.weight);

            moved = moved.add(d.into.scale(d.depth * k.weight * (1.15 + 0.3 * crumple)));
            moved = moved.add(crease(p).scale(d.depth * 0.34 * spread));
            moved.y += d.depth * 0.4 * spread * @sin(k.deep * std.math.pi) * @max(0, 1 - @abs(d.into.y) * 1.5);
            scuff = @max(scuff, spread * (0.72 + 0.55 * crumple));
        }

        spots[i * 3] = moved.x;
        spots[i * 3 + 1] = moved.y;
        spots[i * 3 + 2] = moved.z;

        const left = 1 - 0.86 * std.math.clamp(scuff * 1.35 - 0.12, 0, 1);

        for (0..3) |c| tones[i * 4 + c] = @intFromFloat(@as(f32, @floatFromInt(tone[c])) * left);

        tones[i * 4 + 3] = tone[3];
    }
}

fn turn(s: *const Skin, first: usize, n: usize) void {
    for (0..n) |i| {
        const at = (first + i) * 3;
        const p = Vec3{ .x = s.raw[at], .y = s.raw[at + 1], .z = s.raw[at + 2] };
        const flat = Vec3{ .x = @floatFromInt(s.normals[at]), .y = @floatFromInt(s.normals[at + 1]), .z = @floatFromInt(s.normals[at + 2]) };
        var out = flat.scale(1.0 / 127.0);

        for (s.dents[0..s.count]) |d| {
            const k = pressAt(d, p) orelse continue;
            const kink = std.math.clamp(@sqrt(k.weight) * 1.3, 0, 1);

            out = out.add(crease(p.scale(1.6)).scale(kink * 1.1));
        }

        const unit = out.normalize();

        spots[i * 3] = unit.x;
        spots[i * 3 + 1] = unit.y;
        spots[i * 3 + 2] = unit.z;
    }
}

fn hitDent(v: vehicle.Vehicle) Dent {
    const s = v.smash;
    const landing = s.cause == .landing;
    const nose = @abs(s.push.z) > 0.7;

    return .{
        .at = inModel(v, s.dent),
        .into = s.push.normalize(),
        .radius = if (landing) 1.5 else if (nose) 1.35 else 1.2,
        .depth = std.math.clamp((if (landing) @as(f32, 0.08) else 0.16) + s.into * 0.0085, 0.12, 0.52),
    };
}

fn knockDent(v: vehicle.Vehicle) Dent {
    const s = v.smash;
    const arm = s.knock.at.sub(s.at);
    const local = Vec3{ .x = arm.dot(s.pose.x), .y = arm.dot(s.pose.y), .z = arm.dot(s.pose.z) };
    const n = s.knock.n;

    return .{
        .at = inModel(v, local),
        .into = (Vec3{ .x = n.dot(s.pose.x), .y = n.dot(s.pose.y), .z = n.dot(s.pose.z) }).normalize(),
        .radius = 0.95,
        .depth = std.math.clamp(0.05 + s.knock.force * 0.012, 0.08, 0.24),
    };
}

fn corner(v: vehicle.Vehicle) u8 {
    const front: u8 = if (v.smash.dent.z >= 0) 0 else 2;

    return front + @as(u8, if (v.smash.dent.x >= 0) 0 else 1);
}

fn strike(g: *const Game, v: vehicle.Vehicle, slot: usize, near: f32) void {
    const s = v.smash;
    const me = slot == race.player_slot;
    const at = s.first.at;
    const out = s.first.n;
    const vel = s.vel;
    const share: usize = if (me) 1 else 2;

    _ = g;
    seen[slot].lost = if (!v.twoWheeled() and s.cause == .wall and s.into > 24) corner(v) else null;

    if (near < reach) {
        nitrofx.shower(at, vel.scale(0.6).add(out.scale(4)), 48 / share, .{ 255, 186, 96 }, 11, 0.7);
        nitrofx.shower(at, vel.scale(0.5).add(out.scale(3)), 12 / share, .{ 255, 240, 214 }, 15, 0.4);
        glass(v, 26 / share);
        nitrofx.shed(v, seen[slot].lost, 6 / share, s.into);

        for (0..14 / share) |_| dust(at.add(out.scale(0.5)), vel.scale(0.35).add(out.scale(3.5)), 1.5);

        audio.cue(.crash, if (me) null else at, 1, 0.92);
        audio.cue(.crash_metal, if (me) null else at, 1, 0.8);
        audio.cue(.low_thump, if (me) null else at, 0.9, 0.8);
    }

    if (me) {
        nitroview.callout(.wrecked, 0);
        haptics.play(.wreck, 1);
    }
}

fn glass(v: vehicle.Vehicle, count: usize) void {
    if (v.twoWheeled()) return;

    const s = v.smash;
    const box = vehicle.boxOf(v);

    for (0..count) |_| {
        const local = Vec3{ .x = nitrofx.spread(box.hx * 0.8), .y = box.hy * (0.25 + 0.5 * nitrofx.rand()), .z = nitrofx.spread(box.hz * 0.45) };
        const at = s.at.add(s.pose.x.scale(local.x)).add(s.pose.y.scale(local.y)).add(s.pose.z.scale(local.z));
        const out = at.sub(s.at).normalize();
        const life = 0.45 + nitrofx.rand() * 0.6;

        nitrofx.spark(.{ .pos = at, .vel = s.vel.scale(0.7).add(out.scale(2 + nitrofx.rand() * 5)).add(.{ .y = nitrofx.rand() * 3 }), .life = life, .total = 1, .size = 0.03 + nitrofx.rand() * 0.045, .color = .{ 196, 226, 236 }, .fall = 15, .tail = 0.012 });
    }
}

fn dust(at: Vec3, vel: Vec3, size: f32) void {
    const life = 0.8 + nitrofx.rand() * 0.6;

    nitrofx.puffAt(.{ .pos = at.add(.{ .x = nitrofx.spread(0.7), .y = nitrofx.rand() * 0.4, .z = nitrofx.spread(0.7) }), .vel = vel.add(.{ .x = nitrofx.spread(2.4), .y = 0.6 + nitrofx.rand() * 1.8, .z = nitrofx.spread(2.4) }), .life = life, .total = life, .size = 0.7 * size, .grow = 2.7 * size, .shade = fxlib.dustColor(), .alpha = 0.78, .soft = true, .kind = nitrofx.soft_kind, .angle = nitrofx.rand() * 6.28, .turn = nitrofx.spread(0.7), .low = true });
}

fn hard(p: Vec3) bool {
    return terrain.roadDistance(p.x, p.z) < 7.6 or terrain.rail(p.x, p.z) < 0.6;
}

pub fn update(g: *const Game, dt: f32) void {
    const me = g.vehicles[race.player_slot].pos;

    for (g.vehicles[0..race.racer_count], 0..) |v, slot| {
        const s = v.smash;
        const last = &seen[slot];

        if (!s.on()) {
            if (last.lost != null) last.lost = null;

            rub(v, slot, last, me, dt);

            continue;
        }

        const gap = s.at.sub(me).length();

        if (last.serial != s.serial) {
            last.* = .{ .serial = s.serial, .knocks = s.knocks };
            strike(g, v, slot, gap);

            if (gap < reach) if (claim(v, slot)) |skin| {
                press(skin, hitDent(v));
                bend(skin, slot == race.player_slot);
            };

            continue;
        }

        const skin: ?*Skin = if (skins[v.kind].owner == @as(u8, @intCast(slot))) &skins[v.kind] else null;

        if (gap > reach) continue;

        last.thump = @max(0, last.thump - dt);

        if (last.knocks != s.knocks) {
            last.knocks = s.knocks;
            knocked(v, slot, last, skin);
        }

        if (skin) |k| bend(k, false);

        trail(v, slot, last, dt);
    }
}

fn rub(v: vehicle.Vehicle, slot: usize, last: *Seen, me: Vec3, dt: f32) void {
    const was = last.scrape;

    last.scrape = v.scrape;

    if (v.scrape <= 0 or @abs(v.speed) < 6 or v.pos.sub(me).length() > rub_reach) return;

    const own = slot == race.player_slot;
    const fresh = was <= 0;

    last.emit += dt;

    if (!fresh and last.emit < (if (own) @as(f32, 1.0 / 45.0) else 1.0 / 20.0)) return;

    last.emit = 0;

    const box = vehicle.boxOf(v);
    const flat = v.nose().scale(box.hz * 0.9);
    const side = v.flank().scale(box.hx + 0.04);
    var at = v.pos;
    var best: f32 = 0.7;
    var found = false;

    for ([_][2]f32{ .{ 1, 1 }, .{ 1, -1 }, .{ -1, 1 }, .{ -1, -1 } }) |o| {
        const p = v.pos.add(flat.scale(o[0])).add(side.scale(o[1]));
        const rail = terrain.rail(p.x, p.z);
        const room = if (rail < 50) rail else if (solids.overlap(p, 0.45, 1) > 0) 0.3 else continue;

        if (room >= best) continue;

        best = room;
        at = p;
        found = true;
    }

    if (!found) return;

    at.y += 0.35 + nitrofx.rand() * 0.35;

    const inward = v.pos.sub(at);
    const n = (Vec3{ .x = inward.x, .z = inward.z }).normalize();
    const vel = v.forward().scale(v.speed);
    const count: usize = if (fresh) (if (own) 26 else 10) else if (own) 5 else 2;
    const force = if (fresh) 1 + v.impact * 0.8 else 1;

    for (0..count) |_| {
        const life = 0.22 + nitrofx.rand() * 0.38;

        nitrofx.spark(.{ .pos = at.add(vel.scale(-nitrofx.rand() * 0.012)), .vel = vel.scale(0.3 + nitrofx.rand() * 0.5).add(n.scale((1 + nitrofx.rand() * 4) * force)).add(.{ .x = nitrofx.spread(1.6), .y = (0.6 + nitrofx.rand() * 3.4) * force, .z = nitrofx.spread(1.6) }), .life = life, .total = 0.6, .size = 0.03 + nitrofx.rand() * 0.035, .color = .{ 255, 188, 98 } });
    }

    if (!hard(at)) dust(v.pos.add(at.sub(v.pos).scale(0.9)), vel.scale(0.2), 0.7);
}

fn knocked(v: vehicle.Vehicle, slot: usize, last: *Seen, skin: ?*Skin) void {
    const s = v.smash;
    const force = s.knock.force;
    const me = slot == race.player_slot;

    if (skin) |k| if (force > 4.5) press(k, knockDent(v));

    if (last.thump > 0) return;

    last.thump = 0.12;

    const loud = std.math.clamp(force / 13, 0.18, 0.9);

    audio.cue(.crash_metal, if (me) null else s.knock.at, loud, 0.95);

    if (force > 6) audio.cue(.low_thump, if (me) null else s.knock.at, loud * 0.8, 0.9);

    if (hard(s.knock.at)) nitrofx.shower(s.knock.at, s.vel.scale(0.5), if (me) 12 else 5, .{ 255, 186, 96 }, 5 + force * 0.4, 0.5);

    const count: usize = @intFromFloat(std.math.clamp(force * 0.5, 1, 5));

    for (0..if (me) count else 1) |_| dust(s.knock.at, s.vel.scale(0.25), 0.9);

    if (me) haptics.play(.crash, loud);
}

fn trail(v: vehicle.Vehicle, slot: usize, last: *Seen, dt: f32) void {
    const s = v.smash;
    const me = slot == race.player_slot;

    last.emit += dt;
    last.smoke += dt;

    if (last.emit > 1.0 / 45.0) {
        last.emit = 0;

        if (s.scrape.force > 3) {
            const at = s.scrape.at.add(.{ .y = 0.05 });

            if (hard(at)) {
                for (0..if (me) 4 else 2) |_| {
                    const life = 0.25 + nitrofx.rand() * 0.3;

                    nitrofx.spark(.{ .pos = at.add(.{ .x = nitrofx.spread(0.2), .z = nitrofx.spread(0.2) }), .vel = s.scrape.n.scale(0.45 + nitrofx.rand() * 0.4).add(.{ .x = nitrofx.spread(2), .y = 0.8 + nitrofx.rand() * 2.4, .z = nitrofx.spread(2) }), .life = life, .total = 0.55, .size = 0.03 + nitrofx.rand() * 0.03, .color = .{ 255, 182, 92 } });
                }
            } else if (nitrofx.rand() < 0.5) dust(at, s.scrape.n.scale(0.25), 0.8);
        }
    }

    if (last.smoke < (if (me) @as(f32, 0.085) else 0.17)) return;

    last.smoke = 0;

    const box = vehicle.boxOf(v);
    const end: f32 = if (v.smash.dent.z >= 0) 0.62 else -0.62;
    const at = s.at.add(s.pose.z.scale(box.hz * end)).add(s.pose.y.scale(box.hy * 0.4));
    const life: f32 = 0.9 + nitrofx.rand() * 0.5;

    nitrofx.puffAt(.{ .pos = at, .vel = s.vel.scale(0.2).add(.{ .x = nitrofx.spread(0.5), .y = 1.5 + nitrofx.rand(), .z = nitrofx.spread(0.5) }), .life = life, .total = life, .size = 0.4, .grow = 1.7, .shade = .{ 92, 88, 84 }, .alpha = 0.55, .soft = true, .kind = nitrofx.soft_kind, .angle = nitrofx.rand() * 6.28, .turn = nitrofx.spread(0.6) });
}

pub fn timeScale(g: *const Game) f32 {
    const s = &g.vehicles[race.player_slot].smash;

    if (!s.on() or s.age <= 0) return 1;

    return slow_rate + (1 - slow_rate) * math.clamp01((s.age - slow_until) / slow_out);
}

fn clear(from: Vec3, to: Vec3) f32 {
    const way = to.sub(from);
    const far = way.length();
    const steps = 9;

    for (1..steps + 1) |k| {
        const t = @as(f32, @floatFromInt(k)) / steps;
        const p = from.add(way.scale(t));
        const last = @as(f32, @floatFromInt(k - 1)) / steps;
        const rail = terrain.rail(p.x, p.z);

        if (t > 0.3 and p.y < terrain.height(p.x, p.z) + 0.35) return last;

        if (rail < 0.35 and rail > -90 and t > 0.3 and p.y < terrain.height(p.x, p.z) + 2.6) return last;

        if (solids.overlap(.{ .x = p.x, .y = p.y - 0.4, .z = p.z }, 0.5, 0.8) > 0) return last;
    }

    if (shared.movement.raycast(shared.world.pieces, from, way.scale(1 / far), far)) |hit| return math.clamp01((hit.t - 0.4) / far);

    return 1;
}

fn frame(focus: Vec3, dir: Vec3, back: f32, tall: f32) Vec3 {
    var eye = focus.add(dir.scale(back)).add(.{ .y = tall });

    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 0.7);

    return eye;
}

fn pick(v: vehicle.Vehicle, seen_from: View) Vec3 {
    const s = v.smash;
    const back: f32 = if (v.twoWheeled()) 5.2 else 7;
    const way = (Vec3{ .x = -s.pose.z.z, .z = s.pose.z.x }).normalize();
    const wall = Vec3{ .x = s.n.x, .z = s.n.z };
    const to_eye = seen_from.eye.sub(s.at);
    const lean = if (wall.length() > 0.3) wall.normalize() else (Vec3{ .x = to_eye.x, .z = to_eye.z }).normalize();
    const side = if (way.dot(lean) >= 0) way else way.neg();
    var best = side;
    var score: f32 = -1;

    for ([_]f32{ 0, 0.4, -0.4, 0.8, -0.8, 1.3, -1.3, 1.9, -1.9, 2.6, -2.6 }) |swing| {
        const base = side.add(lean.scale(0.45)).normalize();
        const c = @cos(swing);
        const n = @sin(swing);
        const dir = Vec3{ .x = base.x * c + base.z * n, .z = base.z * c - base.x * n };
        const drift = s.at.add((Vec3{ .x = s.vel.x, .z = s.vel.z }).scale(0.4));
        const room = @min(clear(s.at, frame(s.at, dir, back, 1.5)), clear(drift, frame(drift, dir, back, 1.5)));
        const value = room - @abs(swing) * 0.12 - (if (solids.crowded(s.at, frame(s.at, dir, back, 1.5), 2)) @as(f32, 0.5) else 0);

        if (value > score) {
            score = value;
            best = dir;
        }
    }

    return best;
}

pub fn camera(g: *const Game, now: View, dt: f32) View {
    const v = g.vehicles[race.player_slot];
    const s = &v.smash;

    if (!g.racing or driving.seat != race.player_slot or driving.place != 0 or !s.on()) {
        shot.live = false;

        return now;
    }

    const at = s.eased(math.clamp01(g.accumulator / shared.movement.dt)).at;

    if (!shot.live or shot.serial != s.serial) shot = .{ .serial = s.serial, .live = true, .dir = pick(v, now), .focus = at, .from = now };

    shot.time += dt;
    shot.focus = shot.focus.lerp(at, 1 - @exp(-dt * 9));

    const back: f32 = (if (v.twoWheeled()) @as(f32, 5.2) else 7) - 0.8 * math.clamp01(shot.time / 1.6);
    const whole = frame(shot.focus, shot.dir, back, 1.5);
    const room = clear(shot.focus.add(.{ .y = 0.3 }), whole);

    shot.room = if (room < shot.room) room else shot.room + (room - shot.room) * (1 - @exp(-dt * 3));

    var eye = shot.focus.lerp(whole, @max(0.3, shot.room));

    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 0.6);

    const t = math.clamp01(shot.time / 0.32);
    const k = t * t * (3 - 2 * t);
    const start = shot.from.eye.sub(shot.focus);
    const goal = eye.sub(shot.focus);
    const u = math.clamp01(shot.time / 0.12);
    const out_k = @max(k, u * (2 - u));
    const span = start.length() + (goal.length() - start.length()) * out_k;
    const bow = start.normalize().lerp(goal.normalize(), k);

    if (k < 1) eye = shot.focus.add((if (bow.length() > 0.1) bow.normalize() else goal.normalize()).scale(span));

    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 0.6);

    const jolt = @exp(-shot.time * 9) * 0.05;

    eye.y += @sin(shot.time * 70) * jolt;

    const want = shot.focus.add(.{ .y = 0.25 }).sub(eye).normalize();
    const forward = shot.from.forward.lerp(want, k).normalize();
    const right = forward.cross(math.up).normalize();

    var out = now;

    out.eye = eye;
    out.forward = forward;
    out.right = right;
    out.up = right.cross(forward);

    return out;
}
