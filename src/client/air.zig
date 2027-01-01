const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const ui = @import("ui.zig");
const hud_touch = @import("touch.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const game_mod = @import("game.zig");
const crews = @import("crews.zig");
const battle = @import("battle.zig");
const driving = @import("driving.zig");
const arms_mod = @import("arms.zig");
const jetarms = @import("jetarms.zig");
const models_mod = @import("models.zig");
const haptics = @import("haptics.zig");
const missilecam = @import("missilecam.zig");
const settings = @import("settings.zig");
const theme = @import("theme.zig");

const math = shared.math;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const geom = shared.geom;
const vehicle = shared.vehicle;
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const jetmode = @import("jetmode.zig");
const jetpaint = @import("jetpaint.zig");
const jetparts = @import("jetparts.zig");
const Game = game_mod.Game;
const Controls = game_mod.Controls;
const View = game_mod.View;

pub const Spec = struct {
    name: [:0]const u8,
    dir: [:0]const u8,
    hp: f32,
    top: f32,
    stall: f32,
    agility: f32,
    missiles: u8,
    radius: f32,
    height: f32,
    gun: f32 = 0.06,
    scale: f32 = 1,
};

pub const specs = [_]Spec{
    .{ .name = "Kestrel", .dir = "kestrel", .hp = shared.hangar.hull_hp[0], .top = 86, .stall = 26, .agility = 1.35, .missiles = shared.hangar.missiles[0], .radius = 7.61, .height = shared.hangar.heights[0] },
    .{ .name = "Lancer", .dir = "lancer", .hp = shared.hangar.hull_hp[1], .top = 92, .stall = 28, .agility = 1.2, .missiles = shared.hangar.missiles[1], .radius = 7.8, .height = shared.hangar.heights[1] },
    .{ .name = "Harrow", .dir = "harrow", .hp = shared.hangar.hull_hp[2], .top = 84, .stall = 24, .agility = 1.45, .missiles = shared.hangar.missiles[2], .radius = 7.3, .height = shared.hangar.heights[2] },
    .{ .name = "Monsoon", .dir = "monsoon", .hp = shared.hangar.hull_hp[3], .top = 85, .stall = 26, .agility = 1.3, .missiles = shared.hangar.missiles[3], .radius = 7.45, .height = shared.hangar.heights[3] },
    .{ .name = "Gale", .dir = "gale", .hp = shared.hangar.hull_hp[4], .top = 89, .stall = 25, .agility = 1.42, .missiles = shared.hangar.missiles[4], .radius = 8, .height = shared.hangar.heights[4] },
    .{ .name = "Cobra", .dir = "cobra", .hp = shared.hangar.hull_hp[5], .top = 87, .stall = 26, .agility = 1.4, .missiles = shared.hangar.missiles[5], .radius = 7.6, .height = shared.hangar.heights[5] },
    .{ .name = "Sickle", .dir = "sickle", .hp = shared.hangar.hull_hp[6], .top = 90, .stall = 27, .agility = 1.5, .missiles = shared.hangar.missiles[6], .radius = 10.5, .height = shared.hangar.heights[6] },
    .{ .name = "Marlin", .dir = "marlin", .hp = shared.hangar.hull_hp[7], .top = 84, .stall = 25, .agility = 1.25, .missiles = shared.hangar.missiles[7], .radius = 8.55, .height = shared.hangar.heights[7] },
    .{ .name = "Specter", .dir = "specter", .hp = shared.hangar.hull_hp[8], .top = 96, .stall = 30, .agility = 1.4, .missiles = shared.hangar.missiles[8], .radius = 9.25, .height = shared.hangar.heights[8] },
    .{ .name = "Nightfall", .dir = "nightfall", .hp = shared.hangar.hull_hp[9], .top = 70, .stall = 22, .agility = 0.7, .missiles = shared.hangar.missiles[9], .radius = 10.68, .height = shared.hangar.heights[9], .gun = 0.08, .scale = 0.7 },
};

pub const count = specs.len;

comptime {
    for (specs, shared.hangar.folders) |s, folder| std.debug.assert(std.mem.eql(u8, s.dir, folder));
}

const wreck_time: f32 = 12;
const airspace: f32 = 260;
const flight_edge: f32 = 230;

fn outside(p: Vec3) f32 {
    return @max(@abs(p.x), @abs(p.z)) - @max(terrain.play, flight_edge);
}

const swift: f32 = 2;
const burner: f32 = 1.45;
const crew_pace: f32 = 0.78;
const gain: f32 = 4;
const skim: f32 = 9;
const turn_room: f32 = 320;

pub fn topOf(a: Craft) f32 {
    return a.spec().top * (if (battle.active()) swift else 1);
}

fn turnMost(a: Craft) f32 {
    const quick = a.speed / topOf(a);

    return 0.62 * (0.35 + 0.65 * a.spec().agility) * std.math.clamp(1.28 - 0.28 * quick, 0.8, 1.2) * math.clamp01(a.speed / (a.spec().stall * 1.3));
}

fn blocked(a: Craft) bool {
    const from = a.pos.add(.{ .y = a.spec().height * 0.5 });
    const dir = a.vel.normalize();

    return hitsWorld(from, dir, @max(40, a.speed * 1.1)) or hitsWorld(from.sub(.{ .y = 6 }), dir, @max(40, a.speed * 1.1));
}

fn clearNose(a: Craft) f32 {
    const way = math.flatDir(a.yaw);
    var need: f32 = -1.4;

    for ([_]f32{ 0.35, 0.7, 1.1, 1.6, 2.2 }) |t| {
        const far = @max(a.speed, 30) * t;
        const p = a.pos.add(way.scale(far));
        const over = @max(terrain.height(p.x, p.z), if (terrain.sea()) |w| w.level else -1e9) + skim;

        if (t > 0.8 and over < a.pos.y) continue;

        need = @max(need, std.math.atan2(over - a.pos.y, far));
    }

    return need;
}

fn hitsWorld(from: Vec3, dir: Vec3, len: f32) bool {
    const hit = movement.raycast(world.pieces, from, dir, len) orelse return false;

    const p = from.add(dir.scale(hit.t));

    return @max(@abs(p.x), @abs(p.z)) < terrain.play - 2.5;
}

fn homing(p: Vec3) f32 {
    return if (battle.active()) math.clamp01((outside(p) + turn_room) / turn_room) else math.clamp01((outside(p) + 90) / 130);
}

fn homeward(p: Vec3, want: f32) f32 {
    const w = homing(p);

    if (w <= 0) return want;

    const back = std.math.atan2(-p.x, -p.z);
    const d = std.math.atan2(@sin(back - want), @cos(back - want));

    return want + d * w;
}

pub fn leaving() bool {
    const a = current() orelse return false;

    return outside(a.pos) > 0;
}
const respawn_time: f32 = 20;

pub const Lead = struct { yaw: f32 = 0, pitch: f32 = 0, throttle: f32 = 0, pace: ?f32 = null };

pub const Craft = struct {
    kind: u8,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
    yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    speed: f32 = 0,
    throttle: f32 = 0,
    hp: f32 = 0,
    wreck: f32 = 0,
    home: Vec3 = .{},
    home_yaw: f32 = 0,
    grounded: bool = true,
    lift: f32 = 0,
    gun_cd: f32 = 0,
    missile_cd: f32 = 0,
    missiles: u8 = 0,
    reload: f32 = 0,
    since_hurt: f32 = 99,
    respawn: f32 = 0,
    active: bool = false,
    remote: bool = false,
    turning: f32 = 0,
    nosing: f32 = 0,
    rolling: f32 = 0,
    burn: f32 = 0,
    strain: f32 = 0,

    pub fn spec(c: Craft) Spec {
        return specs[c.kind];
    }

    pub fn alive(c: Craft) bool {
        return c.active and c.hp > 0;
    }

    pub fn forward(c: Craft) Vec3 {
        return math.lookDir(c.yaw, c.pitch);
    }

    pub fn basis(c: Craft) Basis {
        return orient(c.yaw, c.pitch, c.roll);
    }

    pub fn shown(c: Craft, alpha: f32) Basis {
        const late = if (c.remote or c.grounded) 0 else (alpha - 1) * movement.dt;

        return orient(c.yaw + c.turning * late, c.pitch + c.nosing * late, c.roll + c.rolling * late);
    }

    pub fn center(c: Craft) Vec3 {
        return c.pos.add(.{ .y = c.spec().height * 0.45 });
    }
};

const Missile = struct {
    active: bool = false,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    target: ?Target = null,
};

const Target = union(enum) {
    vehicle: usize,
    craft: usize,
};

const Art = struct {
    body: rl.Model,
    mid: ?rl.Model = null,
    far: ?rl.Model = null,
    gear: ?rl.Model = null,
    span: f32 = 0,
    nose: f32 = 0,
    rear: f32 = 0,
    stance: [3]Vec3 = undefined,
    legs: usize = 0,
};

const gear_height: f32 = 18;

const Box = struct {
    lo: Vec3,
    hi: Vec3,
    open_lo: bool = true,
    open_hi: bool = true,
};

const max_slices = 12;

const Hull = struct {
    boxes: [max_slices * 3]Box = undefined,
    len: usize = 0,
    reach: f32 = 0,
};

const Slab = struct {
    x: f32 = 0,
    lo: f32 = 1e9,
    hi: f32 = -1e9,

    fn empty(b: Slab) bool {
        return b.hi < b.lo;
    }

    fn exposed(b: Slab, next: Slab) bool {
        return next.empty() or next.x < b.x * 0.8 or next.hi < b.hi - 0.4 or next.lo > b.lo + 0.4;
    }

    fn add(b: *Slab, x: f32, y: f32) void {
        b.x = @max(b.x, @abs(x));
        b.lo = @min(b.lo, y);
        b.hi = @max(b.hi, y);
    }
};

pub const Hit = struct {
    index: usize,
    t: f32,
    normal: Vec3,
};

var hulls: [count]Hull = @splat(.{});

pub var view_eye: Vec3 = .{};
pub var shown_alpha: f32 = 1;
pub var crafts: [24]Craft = @splat(.{ .kind = 0 });
pub var seat: ?usize = null;
pub var autofly = false;
pub var autofire = false;
var art: [count]?Art = @splat(null);
var missiles: [16]Missile = @splat(.{});
var lock: ?Target = null;
var lock_time: f32 = 0;
var cam_pos: Vec3 = .{};
var cam_focus: Vec3 = .{};
var cam_ready = false;
var last_aim = false;

pub fn flying() bool {
    return jetmode.active or seat != null;
}

pub fn current() ?Craft {
    const i = seat orelse return null;

    return crafts[i];
}

fn orient(yaw: f32, pitch: f32, roll: f32) Basis {
    const f = math.lookDir(yaw, pitch);
    var x0 = math.up.cross(f);

    if (x0.length() < 1e-4) x0 = .{ .x = 1 };

    x0 = x0.normalize();

    const up0 = f.cross(x0);
    const c = @cos(roll);
    const s = @sin(roll);

    return .{ .x = x0.scale(c).add(up0.scale(s)), .y = up0.scale(c).sub(x0.scale(s)), .z = f };
}

pub fn listed(kind: usize) bool {
    if (jetmode.booked()) return jetmode.wanted(kind);

    if (arms_mod.hosting()) return arms_mod.hangared(kind);

    const d = shared.maps.current() orelse return false;

    if (driving.stress_cars) return d.aircraft and kind < 4;

    return d.aircraft and std.mem.indexOfScalar(u8, d.planes, @intCast(kind)) != null;
}

fn albedo(model: rl.Model) *allowzero rl.Texture2D {
    return &model.materials[@intCast(model.meshMaterial[0])].maps[0].texture;
}

fn blank() rl.Texture2D {
    return .{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
}

fn loadLod(dir: []const u8, part: []const u8, body: rl.Model, torn: ?usize) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "air/{s}/{s}.glb", .{ dir, part }) catch return null);

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount == 0) return null;

    assets.pace();

    if (albedo(m).id > 0 and albedo(m).id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(albedo(m).*);

    albedo(m).* = albedo(body).*;
    mesh.smoothModel(m, 38);

    if (torn) |kind| jetparts.make(kind, m);

    mesh.dropCpu(m);
    assets.pace();

    return m;
}

fn dropLod(m: ?rl.Model) void {
    const model = m orelse return;

    albedo(model).* = blank();
    rl.UnloadModel(model);
}

pub fn dropModel(model: rl.Model) void {
    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        for ([_]usize{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |slot| {
            const t = m.maps[slot].texture;

            if (t.id > 0 and t.id != rlgl.rlGetTextureIdDefault()) rl.UnloadTexture(t);
        }
    }

    rl.UnloadModel(model);
}

fn contacts(gear: rl.Model, scale: f32, out: *[3]Vec3) usize {
    const box = rl.GetModelBoundingBox(gear);
    const mid = (box.min.z + box.max.z) * 0.5;
    var sum: [3]Vec3 = @splat(.{});
    var seen: [3]f32 = @splat(0);

    for (gear.meshes[0..@intCast(gear.meshCount)]) |m| {
        for (0..@intCast(m.vertexCount)) |v| {
            const p = vec(m.vertices[v * 3], m.vertices[v * 3 + 1], m.vertices[v * 3 + 2]);

            if (p.y > box.min.y + 0.08) continue;

            const leg: usize = if (p.z > mid) 0 else if (p.x > 0) 1 else 2;

            sum[leg] = sum[leg].add(p);
            seen[leg] += 1;
        }
    }

    var n: usize = 0;

    for (sum, seen) |total, hits| {
        if (hits == 0) continue;

        out[n] = total.scale(scale / hits);
        n += 1;
    }

    return n;
}

pub fn load() void {
    warm_pending = true;

    for (0..specs.len) |i| {
        if (listed(i) or std.c.getenv("DF_JETSHOW") != null) loadKind(i);
    }
}

pub var bare = false;

pub fn ready(kind: usize) bool {
    return bare or art[kind] != null;
}

pub fn fetch(kind: usize) void {
    if (ready(kind)) return;

    dropUnused();
    loadKind(kind);
}

fn loadKind(i: usize) void {
    const s = specs[i];
    var buf: [512]u8 = undefined;
    const body_path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "air/{s}/body.glb", .{s.dir}) catch return);

    if (!assets.exists(body_path)) return;

    var a: Art = .{ .body = rl.LoadModel(body_path.ptr) };

    if (a.body.meshCount == 0) return;

    assets.pace();
    etc.apply(a.body, body_path);
    assets.pace();

    const box = rl.GetModelBoundingBox(a.body);

    a.span = @max(@abs(box.min.x), @abs(box.max.x)) * s.scale;
    a.nose = box.max.z * s.scale;
    a.rear = -box.min.z * s.scale;
    hulls[i] = measure(a.body, box, s.scale);

    jetpaint.learn(i, a.body, box);

    if (assets.mobile) mesh.smoothModel(a.body, 38);

    mesh.dropCpu(a.body);
    assets.pace();
    a.mid = loadLod(s.dir, "body.lod1", a.body, if (jetmode.booked() or arms_mod.live()) i else null);
    a.far = loadLod(s.dir, "body.lod2", a.body, null);

    const gear_path = assets.file(&buf, std.fmt.bufPrint(buf[256..], "air/{s}/gear.glb", .{s.dir}) catch return);

    if (assets.exists(gear_path)) {
        const gear = rl.LoadModel(gear_path.ptr);

        if (gear.meshCount > 0) {
            assets.pace();
            albedo(gear).* = albedo(a.body).*;
            mesh.smoothModel(gear, 38);
            a.legs = contacts(gear, s.scale, &a.stance);
            mesh.dropCpu(gear);
            a.gear = gear;
            assets.pace();
        }
    }

    art[i] = a;
}

pub fn unload() void {
    for (&crafts) |*c| c.active = false;

    jetparts.drop();

    jetpaint.dropShades();
    freeUnused(false);
    seat = null;
    missiles = @splat(.{});
    lock = null;
    lock_time = 0;
    cam_ready = false;
    last_aim = false;
}

pub fn dropUnused() void {
    if (!jetmode.booked()) freeUnused(true);
}

fn freeUnused(keep: bool) void {
    if (jetmode.booked()) return;

    var used: [count]bool = @splat(false);

    for (crafts) |c| {
        if (c.active) used[c.kind] = true;
    }

    for (&art, 0..) |*slot, i| {
        if (used[i] or (keep and arms_mod.hosting() and listed(i))) continue;

        const a = slot.* orelse continue;

        jetparts.forget(i);

        dropLod(a.mid);
        dropLod(a.far);
        dropModel(a.body);

        dropLod(a.gear);
        jetpaint.forget(i);

        slot.* = null;
        hulls[i] = .{};
    }
}

fn vertices(model: rl.Model, k: usize) []const f32 {
    const m = model.meshes[k];

    if (m.vertices == null) return &.{};

    return m.vertices[0..@intCast(m.vertexCount * 3)];
}

fn measure(model: rl.Model, box: rl.BoundingBox, scale: f32) Hull {
    const span = @max(@abs(box.min.x), @abs(box.max.x));
    const len = box.max.z - box.min.z;
    const end = len * 0.25;
    var front: f32 = 0;
    var back: f32 = 0;

    if (len < 0.5) return .{};

    for (0..@intCast(model.meshCount)) |k| {
        const v = vertices(model, k);
        var j: usize = 0;

        while (j + 2 < v.len) : (j += 3) {
            if (v[j + 2] > box.max.z - end) front = @max(front, @abs(v[j]));
            if (v[j + 2] < box.min.z + end) back = @max(back, @abs(v[j]));
        }
    }

    const cut = @max(@min(front, back) * 1.05, span * 0.08);
    const n: usize = @intFromFloat(std.math.clamp(@ceil(len / 1.6), 4, max_slices));
    const step = len / @as(f32, @floatFromInt(n));
    var core: [max_slices]Slab = @splat(.{});
    var mid: [max_slices]Slab = @splat(.{});
    var wide: [max_slices]Slab = @splat(.{});
    const outer = @max(cut, span * 0.45);

    for (0..@intCast(model.meshCount)) |k| {
        const v = vertices(model, k);
        var j: usize = 0;

        while (j + 2 < v.len) : (j += 3) {
            const slot: usize = @min(n - 1, @as(usize, @intFromFloat(@max(0, (v[j + 2] - box.min.z) / step))));

            const row = if (@abs(v[j]) <= cut) &core else if (@abs(v[j]) <= outer) &mid else &wide;

            row[slot].add(v[j], v[j + 1]);
        }
    }

    var h: Hull = .{ .reach = @sqrt(span * span + @max(box.max.z * box.max.z, box.min.z * box.min.z) + box.max.y * box.max.y) * scale };

    for ([_]*const [max_slices]Slab{ &core, &mid, &wide }) |row| {
        for (row[0..n], 0..) |b, k| {
            if (b.empty()) continue;

            const z0 = box.min.z + step * @as(f32, @floatFromInt(k));

            h.boxes[h.len] = .{
                .lo = vec(-b.x, b.lo, z0).scale(scale),
                .hi = vec(b.x, b.hi, z0 + step).scale(scale),
                .open_lo = k == 0 or b.exposed(row[k - 1]),
                .open_hi = k + 1 == n or b.exposed(row[k + 1]),
            };
            h.len += 1;
        }
    }

    return h;
}

fn place(slot: usize, kind: u8, pos: Vec3, yaw: f32) void {
    const s = specs[kind];

    crafts[slot] = .{
        .kind = kind,
        .pos = pos,
        .prev = pos,
        .yaw = yaw,
        .hp = s.hp,
        .home = pos,
        .home_yaw = yaw,
        .missiles = s.missiles,
        .active = true,
    };
}

pub fn stand(slot: usize, kind: u8, x: f32, z: f32, yaw: f32) void {
    place(slot, kind, vec(x, rest(kind, x, z, yaw), z), yaw);
}

pub fn clearOf(pos: Vec3, r: f32) bool {
    for (crafts) |c| {
        if (!c.active) continue;

        const reach = @max(halfSpan(c.kind), @max(noseLen(c.kind), rearLen(c.kind))) + r;
        const dx = pos.x - c.pos.x;
        const dz = pos.z - c.pos.z;

        if (dx * dx + dz * dz < reach * reach) return false;
    }

    return true;
}

fn halfSpan(kind: u8) f32 {
    if (art[kind]) |a| return a.span;

    return specs[kind].radius * 0.9;
}

fn noseLen(kind: u8) f32 {
    if (art[kind]) |a| return a.nose;

    return specs[kind].radius;
}

fn rearLen(kind: u8) f32 {
    if (art[kind]) |a| return a.rear;

    return specs[kind].radius;
}

fn footprint(kind: u8, x: f32, z: f32, yaw: f32) [5]Vec3 {
    const f = math.flatDir(yaw);
    const side = vec(f.z, 0, -f.x);
    const c = vec(x, 0, z);
    const nose = noseLen(kind) * 0.7;
    const rear = rearLen(kind) * 0.5;
    const wing = halfSpan(kind) * 0.45;

    return .{ c, c.add(f.scale(nose)), c.sub(f.scale(rear)).add(side.scale(wing)), c.sub(f.scale(rear)).sub(side.scale(wing)), c.sub(f.scale(rear)) };
}

fn rest(kind: u8, x: f32, z: f32, yaw: f32) f32 {
    var top: f32 = -1e9;

    for (footprint(kind, x, z, yaw)) |p| top = @max(top, groundAt(p.x, p.z));

    const a = art[kind] orelse return top;

    if (a.legs == 0) return top;

    const f = math.flatDir(yaw);
    const side = vec(f.z, 0, -f.x);
    var sum: f32 = 0;

    for (a.stance[0..a.legs]) |leg| {
        const p = vec(x, 0, z).add(f.scale(leg.z)).add(side.scale(leg.x));

        sum += groundAt(p.x, p.z);
    }

    return @max(sum / @as(f32, @floatFromInt(a.legs)), top - 0.2);
}

fn spotFree(kind: u8, x: f32, z: f32, yaw: f32, level: f32) bool {
    const f = math.flatDir(yaw);
    const side = vec(f.z, 0, -f.x);
    const c = vec(x, 0, z);
    const reach = [_]Vec3{ f.scale(noseLen(kind)), f.scale(-rearLen(kind)), side.scale(halfSpan(kind)), side.scale(-halfSpan(kind)), .{} };
    const bound = terrain.play - 6;

    for (reach) |o| {
        const p = c.add(o);
        const h = groundAt(p.x, p.z);

        if (@abs(p.x) > bound or @abs(p.z) > bound) return false;

        if (h < level - 2 or h > level + 2) return false;

        if (movement.raycast(world.pieces, vec(p.x, h + 30, p.z), vec(0, -1, 0), 29.6)) |_| return false;
    }

    return true;
}

fn overlaps(slot: usize, kind: u8, x: f32, z: f32) bool {
    const reach = @max(halfSpan(kind), @max(noseLen(kind), rearLen(kind)));

    for (crafts[0..slot]) |o| {
        if (!o.active) continue;

        const other = @max(halfSpan(o.kind), @max(noseLen(o.kind), rearLen(o.kind)));

        if (vec(x, 0, z).distance(vec(o.pos.x, 0, o.pos.z)) < (reach + other) * 0.72 + 2) return true;
    }

    return false;
}

fn groundAt(x: f32, z: f32) f32 {
    const h = terrain.height(x, z);

    return @max(h, shared.floor.height(x, z, h + 1) orelse h);
}

pub fn showcase(g: *const Game, kind: usize, dist: f32, turn: f32) void {
    if (kind >= specs.len) return;

    for (&crafts) |*c| c.active = false;

    const k: u8 = @intCast(kind);
    const at = g.player.pos.add(math.flatDir(g.yaw).scale(dist));
    const yaw = g.yaw + turn;

    place(0, k, vec(at.x, rest(k, at.x, at.z, yaw), at.z), yaw);
}

pub fn park(g: *Game) void {
    _ = g;

    seat = null;

    for (&crafts) |*c| c.active = false;

    const flies = if (shared.maps.current()) |d| d.aircraft else false;

    if (!flies) return;

    const r = terrain.runway;
    const level = groundAt(r[0], r[1]);
    const inward: f32 = if (r[0] > 0) -1 else 1;
    const face = -inward * std.math.pi * 0.5;

    for (0..count) |i| {
        if (!listed(i)) continue;

        const k: u8 = @intCast(i);

        if (slotFor(k)) |s| {
            place(i, k, vec(s.x, rest(k, s.x, s.z, s.yaw), s.z), s.yaw);

            if (std.c.getenv("DF_PARKLOG") != null) std.debug.print("park {s} at {d:.1} {d:.1} {d:.1} yaw {d:.2} slot\n", .{ specs[k].name, s.x, crafts[i].pos.y, s.z, s.yaw });

            continue;
        }

        const end = r[0] + inward * (r[2] - 3) - inward * noseLen(k) * 0.2 - inward * rearLen(k);
        const across = halfSpan(k) > r[3] + 1.5;
        const yaw = if (across) face + std.math.pi * 0.5 else face;
        const along = if (across) halfSpan(k) else rearLen(k);
        const base = r[0] + inward * (r[2] - 3) - inward * along;
        var x = if (across) base else end;
        var step: usize = 0;

        while (step < 40 and (overlaps(i, k, x, r[1]) or !spotFree(k, x, r[1], yaw, level))) : (step += 1) x -= inward * 3;

        if (step == 40) x = if (across) base else end;

        place(i, k, vec(x, rest(k, x, r[1], yaw), r[1]), yaw);

        if (std.c.getenv("DF_PARKLOG") != null) std.debug.print("park {s} at {d:.1} {d:.1} {d:.1} yaw {d:.2} clear {}\n", .{ specs[k].name, x, crafts[i].pos.y, r[1], yaw, step < 40 });
    }
}

fn slotFor(kind: u8) ?shared.maps.PlaneSlot {
    const d = shared.maps.current() orelse return null;

    for (d.plane_slots) |s| {
        if (s.kind == kind) return s;
    }

    return null;
}

pub fn start(g: *Game, kind: usize) void {
    var index: usize = crafts.len;

    for (crafts, 0..) |c, i| {
        if (c.active and c.kind == kind) index = i;
    }

    if (index >= crafts.len) return;

    enter(g, index);

    const c = &crafts[index];

    if (std.c.getenv("DF_TAKEOFF") != null) {
        const r = terrain.runway;
        const west = r[0] > 0;
        const x = if (west) r[0] + r[2] - noseLen(c.kind) - 4 else r[0] - r[2] + noseLen(c.kind) + 4;

        c.yaw = if (west) -std.math.pi * 0.5 else std.math.pi * 0.5;
        c.pos = vec(x, rest(c.kind, x, r[1], c.yaw), r[1]);
        g.yaw = c.yaw;
    } else {
        c.pos = c.pos.add(.{ .y = 120 });
        c.speed = c.spec().top * 0.7;
        c.throttle = 0.7;
        c.grounded = false;
    }

    c.prev = c.pos;

    if (std.c.getenv("DF_AIRCAM") != null) {
        const r = terrain.runway;

        g.yaw = std.math.atan2(r[0] - c.pos.x, r[1] - c.pos.z);
        g.pitch = -0.32;
    }
}

pub fn enter(g: *Game, i: usize) void {
    seat = i;
    cam_ready = false;
    lock = null;
    lock_time = 0;
    g.yaw = crafts[i].yaw;
    g.pitch = crafts[i].pitch + level_nose;
    takeHand(crafts[i]);
}

pub fn exit(g: *Game) void {
    const i = seat orelse return;
    const c = &crafts[i];
    const side = c.basis().x.scale(c.spec().radius * 0.5 + 1.5);
    var spot = c.pos.add(side).add(.{ .y = 0.5 });

    if (c.grounded) spot.y = @max(spot.y, groundAt(spot.x, spot.z) + 0.2);

    seat = null;

    if (c.alive() and !c.grounded and battle.playing(g)) return battle.bail(g, game_mod.you, c.center().add(.{ .y = 2 }), c.vel);

    g.player.pos = spot;
    g.prev_pos = spot;
    g.player.vel = if (c.grounded) .{} else c.vel.scale(0.3);
    g.player.grounded = c.grounded;
}

pub fn update(g: *Game, dt: f32, c: Controls) bool {
    var used = false;

    for (&crafts, 0..) |*a, i| {
        if (!a.active) continue;

        if (a.hp <= 0) {
            a.wreck = @max(0, a.wreck - dt);
            a.respawn -= dt;

            arms_mod.wreckage(g, i, dt);

            if (a.respawn <= 0) if (battle.active() and i >= battle.parked()) {
                a.active = false;
            } else place(i, a.kind, a.home, a.home_yaw);

            continue;
        }

        a.since_hurt += dt;
        a.gun_cd = @max(0, a.gun_cd - dt);
        a.missile_cd = @max(0, a.missile_cd - dt);

        if (a.since_hurt > 6) a.hp = @min(a.spec().hp, a.hp + a.spec().hp * 0.04 * dt);
    }

    if (c.enter and g.dead <= 0) {
        if (seat != null) {
            exit(g);
            used = true;
        } else if (nearest(g)) |i| {
            enter(g, i);
            used = true;
        }
    }

    if (seat) |i| {
        var wc = c;

        if (autofire) {
            wc.fire_down = true;
            wc.aim = @mod(g.time, 1.0) < 0.5;
        }

        weapons(g, i, wc, dt);
        updateLock(g, i, dt);
    }

    updateMissiles(g, dt);

    return used;
}

pub fn nearest(g: *Game) ?usize {
    const at = g.player.center();
    var best: ?usize = null;
    var best_d: f32 = 1e9;

    for (crafts, 0..) |a, i| {
        if (!a.alive() or a.remote or crews.pilotOf(.jet, i) != null) continue;

        const d = at.distance(a.center());

        if (d < a.spec().radius * 0.7 + 3 and d < best_d) {
            best = i;
            best_d = d;
        }
    }

    return best;
}

pub fn tick(g: *Game, c: Controls) void {
    if (jetmode.active) return jetmode.tick(g);

    const dt = movement.dt;

    for (&crafts, 0..) |*a, i| {
        if (!a.alive() or a.remote) continue;

        a.prev = a.pos;

        const mine = seat == i;
        const speed = a.speed;

        jetStep(g, a, if (mine) c else .{}, mine, if (mine) null else crews.lead(i), dt);

        if (a.alive()) collideWorld(g, a, i);
        if (mine) {
            const gained = if (a.alive() and !a.grounded) math.clamp01((a.speed - speed) / (topOf(a.*) * dt)) else 0;
            surge += (gained - surge) * ease(if (gained > surge) 6 else 3.6, dt);
        }
    }

    if (seat) |i| {
        const a = crafts[i];

        g.player.pos = a.center().sub(.{ .y = 0.9 });
        g.player.vel = a.vel;
        g.player.grounded = true;
    }
}

const level_nose: f32 = -0.1;
const look_rest: f32 = 1;

const Hand = struct {
    keys: bool = true,
    turn: f32 = 0,
    nose: f32 = 0,
    turn_for: f32 = 0,
    nose_for: f32 = 0,
    recover: bool = false,
    aim: [2]f32 = .{ 0, 0 },
    held: [2]bool = .{ false, false },
    free: [2]f32 = .{ 0, 0 },
    last: [2]f32 = .{ 0, 0 },
    idle: f32 = 9,
    riding: bool = false,
};

var hand: Hand = .{};

pub fn wrapped(x: f32) f32 {
    return std.math.atan2(@sin(x), @cos(x));
}

pub fn ease(rate: f32, dt: f32) f32 {
    return 1 - @exp(-rate * dt);
}

pub fn keysFly() bool {
    return !settings.mouse_jet and !hud_touch.active() and !theme.pad_live;
}

fn takeHand(a: Craft) void {
    hand = .{ .aim = .{ a.yaw, a.pitch + level_nose }, .last = .{ a.yaw, a.pitch + level_nose } };
}

fn lookRound(g: *Game, looking: bool, fired: bool, dt: f32) [2]f32 {
    const riding = missilecam.riding();
    var d = [2]f32{ wrapped(g.yaw - hand.last[0]), g.pitch - hand.last[1] };

    if (riding or hand.riding) d = .{ 0, 0 };

    hand.riding = riding;

    if (!looking) {
        hand.idle = 9;
    } else {
        hand.idle = if (fired) 9 else if (d[0] != 0 or d[1] != 0) 0 else hand.idle + dt;
        hand.free[0] = wrapped(hand.free[0] + d[0]);
        hand.free[1] = std.math.clamp(hand.free[1] + d[1], -1.2, 1.2);
    }

    const back = ease(4.2 * math.clamp01((hand.idle - look_rest) * 2.5), dt);

    hand.free[0] -= hand.free[0] * back;
    hand.free[1] -= hand.free[1] * back;

    return if (looking) .{ 0, 0 } else d;
}

fn steer(g: *Game, a: Craft, c: Controls, dt: f32) void {
    const side = std.math.clamp(c.right, -1, 1);
    const climb = @as(f32, if (c.jump) 1 else 0) - @as(f32, if (c.jet_descend) 1 else 0);
    const most = turnMost(a);
    const reach = most / gain;

    hand.keys = keysFly();
    const d = lookRound(g, hand.keys or @import("binds.zig").down(.keys, .plane_look), c.fire_down or c.aim, dt);

    if (hand.keys) {
        hand.turn = -shared.jetflight.keyAxis(&hand.turn_for, side, dt) * most;
        hand.nose = shared.jetflight.keyAxis(&hand.nose_for, climb, dt) * most * 1.25;

        // Level off a climb requested by takeoff or terrain protection.
        // A deliberate pitch command takes ownership immediately.
        if (climb != 0) hand.recover = false;
        if (climb == 0 and !hand.recover and !a.grounded) hand.nose += std.math.clamp(-a.pitch * 0.55, -0.12, 0.12);
        if (hand.recover) {
            hand.nose = std.math.clamp(-a.pitch * 1.8, -0.45, 0.45);
            if (@abs(a.pitch) < 0.003 and @abs(a.nosing) < 0.01) hand.recover = false;
        }

        hand.aim = .{ a.yaw + a.turning * 0.095, a.pitch + a.nosing * 0.08 + level_nose };
        hand.held = .{ false, false };
    } else {
        hand.turn_for = 0;
        hand.nose_for = 0;
        for (0..2) |k| {
            if (@abs(d[k]) > 0.0005) hand.held[k] = false;
        }

        var off = std.math.clamp(wrapped(hand.aim[0] + d[0] - a.yaw), -1.15, 1.15);

        hand.aim[1] = std.math.clamp(hand.aim[1] + d[1], -1.35, 1.35);

        if (side != 0 and (!a.grounded or a.speed > a.spec().stall)) hand.held[0] = true;

        if (hand.held[0]) {
            off += (-side * reach * 1.12 - off) * ease(16, dt);

            if (side == 0 and @abs(off) < 0.004) hand.held[0] = false;
        }

        hand.aim[0] = a.yaw + off;

        if (climb != 0) {
            const limit: f32 = if (climb > 0) 1.05 else 0.85;
            const want = std.math.clamp(a.pitch + climb * reach * 1.5, -limit, limit) + level_nose;

            hand.aim[1] += (want - hand.aim[1]) * ease(16, dt);
            hand.held[1] = true;
        } else if (hand.held[1]) {
            hand.aim[1] += std.math.clamp((level_nose - hand.aim[1]) * 3.2, -0.95, 0.95) * dt;

            if (@abs(hand.aim[1] - level_nose) < 0.002) hand.held[1] = false;
        }
    }

    settleLook(g);
}

fn settleLook(g: *Game) void {
    g.yaw = wrapped(hand.aim[0] + hand.free[0]);
    g.pitch = std.math.clamp(hand.aim[1] + hand.free[1], -1.4, 1.4);
    hand.last = .{ g.yaw, g.pitch };
}

fn jetStep(g: *Game, a: *Craft, c: Controls, mine: bool, led: ?Lead, dt: f32) void {
    const s = a.spec();
    const top = topOf(a.*);
    const auto: f32 = if (mine and autofly) 1 else 0;
    const push = if (led) |l| std.math.clamp((l.throttle - a.throttle) * 8, -1, 1) else std.math.clamp(c.forward + c.gas - c.brake_pedal + auto * 0.6, -1, 1);

    a.throttle = std.math.clamp(a.throttle + push * dt * (if (mine) @as(f32, 1.8) else 0.6), 0, 1);

    const lit = mine and c.boost and jetarms.fuel[seat orelse 0] > 0;

    a.burn = math.approach(a.burn, if (lit) 1 else 0, dt * (if (lit) @as(f32, 6) else 2.5));

    const boost: f32 = if (lit) (if (battle.active()) burner else 1.25) else 1;
    const pace = if (led) |l| (if (a.grounded) l.pace else null) else null;
    const share: f32 = if (led != null and !a.grounded and battle.active()) crew_pace else 1;
    const target = @min(top * share * (0.25 + 0.75 * a.throttle) * boost * (if (mine) 1 else 1 - 0.13 * a.strain), pace orelse 1e9);

    if (a.grounded) {
        a.speed = math.approach(a.speed, if (a.throttle > 0.05) target else 0, dt * (if (a.throttle > 0.05) @as(f32, if (mine) 44 else 14) else 16));
    } else if (mine) {
        a.speed = @max(4, a.speed + shared.jetaid.gain(a.speed, target, top, a.strain, a.pitch, lit, a.throttle) * dt);
    } else {
        a.speed = math.approach(a.speed, target, dt * top * 0.2);
        a.speed -= @sin(a.pitch) * 12 * dt;
    }

    if (mine) steer(g, a.*, c, dt);

    if (mine or led != null) {
        const by_keys = mine and hand.keys and !autofly;
        const nose = if (led) |l| l.pitch else hand.aim[1];
        var want_yaw = if (led) |l| l.yaw else hand.aim[0];
        var want_pitch = if (led != null) nose else std.math.clamp(nose - level_nose, -1.3, 1.3);

        var floor: f32 = -1.35;

        if (a.grounded and a.speed > s.stall * 1.05 and a.throttle > 0.4) {
            floor = 0.16;
            want_pitch = @max(want_pitch, floor);
        }

        if (autofly) {
            want_yaw = std.math.atan2(-a.pos.x, -a.pos.z) + 0.5;
            want_pitch = if (a.pos.y - groundAt(a.pos.x, a.pos.z) < 90) 0.25 else 0.0;
        }

        if (!a.grounded) {
            want_yaw = homeward(a.pos, want_yaw);

            const pull = homing(a.pos);

            if (mine and !by_keys and pull > 0) {
                hand.aim[0] += wrapped(a.yaw - hand.aim[0]) * @min(1, dt * 2.5 * pull);
                settleLook(g);
            }

            if (a.throttle > 0.3) {
                floor = @min(0.95, clearNose(a.*));

                if (blocked(a.*)) floor = @max(floor, 0.6);

                want_pitch = @max(want_pitch, floor);
            }
        }

        const dyaw = wrapped(want_yaw - a.yaw);
        const most = turnMost(a.*);

        if (!a.grounded or a.speed > s.stall) {
            const lift = most * 1.25;

            var turn = std.math.clamp(dyaw * gain, -most, most);
            var tip = std.math.clamp((want_pitch - a.pitch) * gain, -lift, lift);

            if (by_keys) {
                const home = if (a.grounded) 0 else homing(a.pos);
                const back = std.math.clamp(wrapped(std.math.atan2(-a.pos.x, -a.pos.z) - a.yaw) * gain, -most, most);

                turn = hand.turn + (back - hand.turn) * home;
                tip = std.math.clamp(hand.nose, (-0.95 - a.pitch) * gain, (1.1 - a.pitch) * gain);
                const avoidance = (floor - a.pitch) * gain;
                if (avoidance > @max(0, tip) and !c.jump and !c.jet_descend) hand.recover = true;
                tip = std.math.clamp(@max(tip, avoidance), -lift, lift);
            }

            a.turning += (turn - a.turning) * ease(13, dt);
            a.nosing += (tip - a.nosing) * ease(13, dt);
            a.yaw += a.turning * dt;
            a.pitch = std.math.clamp(a.pitch + a.nosing * dt, -1.35, 1.35);
        } else {
            a.turning = 0;
            a.nosing = 0;
            a.yaw += std.math.clamp(dyaw, -0.5 * dt, 0.5 * dt);
        }

        const hard = std.math.clamp(a.turning / @max(0.05, most), -1, 1);
        const lean = -std.math.sign(hard) * std.math.pow(f32, @abs(hard), 0.8) * 1.28;

        a.strain = if (a.grounded) 0 else @min(1, @sqrt(hard * hard + a.nosing * a.nosing / (most * most * 1.6)));
        a.rolling += ((lean - a.roll) * 169 - a.rolling * 23) * dt;
        a.roll += a.rolling * dt;
    } else if (!a.grounded) {
        a.pitch = math.approach(a.pitch, -0.6, dt * 0.4);
        a.roll += dt * 0.8;
    }

    if (a.grounded) {
        if (a.speed > s.stall and a.pitch > 0.05) {
            a.grounded = false;
            a.pos.y += 0.35;
        }

        if (a.grounded) {
            a.pitch = @max(a.pitch, 0);
            a.roll = math.approach(a.roll, 0, dt * 3);
            a.rolling = 0;
        }
    }

    const fwd = a.forward();
    var vel = fwd.scale(a.speed);

    if (!a.grounded and a.speed < s.stall) {
        a.lift = math.approach(a.lift, -18 * (1 - a.speed / s.stall), dt * 10);
        a.pitch = math.approach(a.pitch, -0.5, dt * 0.6);
    } else {
        a.lift = math.approach(a.lift, 0, dt * 10);
    }

    vel.y += a.lift;
    a.vel = vel;
    a.pos = a.pos.add(vel.scale(dt));

    if (a.grounded) a.pos.y = rest(a.kind, a.pos.x, a.pos.z, a.yaw);
}

fn collideWorld(g: *Game, a: *Craft, i: usize) void {
    const s = a.spec();
    const floor = groundAt(a.pos.x, a.pos.z);

    if (!a.grounded and a.vel.y <= 0.5 and a.pos.y <= floor + 0.2) {
        const gentle = a.pitch > -0.3 and @abs(a.roll) < 0.5 and a.vel.y > -10;

        if (gentle) {
            a.grounded = true;
            a.pos.y = floor;
            a.pitch = 0;
            a.roll = 0;
        } else {
            destroy(g, i);

            return;
        }
    }

    if (!a.grounded and a.pos.y < floor - 0.6) {
        destroy(g, i);

        return;
    }

    const step = a.pos.sub(a.prev);
    const len = step.length();

    if (len > 0.01) {
        if (hitsWorld(a.prev.add(.{ .y = @max(s.height * 0.5, 1) }), step.scale(1 / len), len + s.radius * 0.3)) {
            if (a.speed > 12) {
                destroy(g, i);

                return;
            }

            a.pos = a.prev;
            a.vel = .{};
            a.speed = 0;
        }
    }

    const bound = terrain.play + airspace;

    if (@abs(a.pos.x) > bound or @abs(a.pos.z) > bound) {
        a.pos.x = std.math.clamp(a.pos.x, -bound, bound);
        a.pos.z = std.math.clamp(a.pos.z, -bound, bound);
        a.yaw = std.math.atan2(-a.pos.x, -a.pos.z);
    }

    if (a.pos.y > floor + 600) a.pos.y = floor + 600;
}

pub fn damage(g: *Game, i: usize, amount: f32) void {
    const a = &crafts[i];

    if (!a.alive()) return;
    if (@import("battleonline.zig").strike(.{ .jet = @intCast(i) }, amount) or a.remote) return;
    if (amount < 1e5 and @import("battle.zig").warded(.{ .jet = @intCast(i) })) return;

    a.since_hurt = 0;
    crews.hit(.jet, i);

    if (seat == i) haptics.play(.hurt, 0.3 + amount / 70);

    if (a.hp > amount) a.hp -= amount else destroy(g, i);
}

fn destroy(g: *Game, i: usize) void {
    const a = &crafts[i];

    if (!a.alive()) return;

    a.hp = 0;
    a.wreck = wreck_time;
    a.respawn = respawn_time;

    const at = a.center();

    g.explode(at, 7, 0, 18);
    arms_mod.shrink(g, at);
    arms_mod.crash(g, i, at);

    if (seat == i) {
        @import("downcam.zig").mark(g, .{ .jet = @intCast(i) });
        haptics.play(.wreck, 1);
        exit(g);
        battle.wrecked(g, at);
    } else crews.downed(g, .jet, i);

    a.pos.y = groundAt(a.pos.x, a.pos.z);
    a.vel = .{};
    a.speed = 0;
    a.lift = 0;
}

pub fn wreckRemote(g: *Game, i: usize) void {
    const a = &crafts[i];

    if (!a.alive()) return;

    a.remote = false;
    a.hp = 0;
    a.wreck = wreck_time;
    a.respawn = respawn_time;
    g.explosions.spawn(.{ .pos = a.center(), .radius = a.spec().radius * 0.8, .life = 2.2, .total = 2.2, .fire = true });
    arms_mod.shrink(g, a.center());
    arms_mod.crash(g, i, a.center());
    a.pos.y = groundAt(a.pos.x, a.pos.z);
    a.vel = .{};
    a.speed = 0;
    a.lift = 0;
}

pub fn splash(g: *Game, at: Vec3, radius: f32, amount: f32) void {
    for (crafts, 0..) |a, i| {
        if (!a.alive()) continue;

        const d = a.center().distance(at);
        const reach = radius + a.spec().radius * 0.5;

        if (d > reach) continue;

        damage(g, i, amount * 1.6 * (1 - d / reach) + 20);
    }
}

fn local(a: Craft, b: Basis, p: Vec3) Vec3 {
    const rel = p.sub(a.pos);

    return vec(rel.dot(b.x), rel.dot(b.y), rel.dot(b.z));
}

const plain_hulls: [count]Hull = made: {
    var out: [count]Hull = @splat(.{});

    for (&out, specs) |*h, s| {
        const r = s.radius;

        h.boxes[0] = .{ .lo = .{ .x = -1, .z = -r * 0.9 }, .hi = .{ .x = 1, .y = s.height * 0.55, .z = r * 0.9 } };
        h.boxes[1] = .{ .lo = .{ .x = -r * 0.8, .y = s.height * 0.25, .z = -r * 0.5 }, .hi = .{ .x = r * 0.8, .y = s.height * 0.33, .z = r * 0.1 } };
        h.len = 2;
        h.reach = r * 1.2;
    }

    break :made out;
};

fn solidCraft(a: Craft) ?*const Hull {
    if (!a.alive()) return null;

    const h = &hulls[a.kind];

    if (h.len == 0) return if (bare) &plain_hulls[a.kind] else null;

    return h;
}

const Push = struct {
    dir: Vec3,
    depth: f32,
};

fn flat(v: Vec3) Vec3 {
    const d = vec(v.x, 0, v.z);
    const len = d.length();

    return if (len > 1e-4) d.scale(1 / len) else d;
}

fn pushOut(b: Basis, box: Box, p: Vec3, r: f32, from: Vec3) Push {
    const open = std.math.floatMax(f32);
    var sides = [_]Push{
        .{ .dir = flat(b.x.neg()), .depth = p.x - (box.lo.x - r) },
        .{ .dir = flat(b.x), .depth = box.hi.x + r - p.x },
        .{ .dir = flat(b.z.neg()), .depth = if (box.open_lo) p.z - (box.lo.z - r) else open },
        .{ .dir = flat(b.z), .depth = if (box.open_hi) box.hi.z + r - p.z else open },
    };

    std.mem.sort(Push, &sides, {}, deeper);

    const knee = from.add(.{ .y = 0.3 });

    for (sides) |o| {
        if (o.depth == open) break;

        if (movement.raycast(world.pieces, knee, o.dir, o.depth + r) == null) return o;
    }

    return sides[0];
}

fn deeper(_: void, a: Push, b: Push) bool {
    return a.depth < b.depth;
}

fn shove(walker: *movement.Player, a: Craft, h: *const Hull) void {
    if (walker.pos.distance(a.pos) > h.reach + 2) return;

    const b = a.basis();
    const r = movement.radius;

    for (h.boxes[0..h.len]) |box| {
        const p = local(a, b, walker.pos);

        if (p.x <= box.lo.x - r or p.x >= box.hi.x + r or p.z <= box.lo.z - r or p.z >= box.hi.z + r) continue;

        if (p.y >= box.hi.y or p.y + movement.height <= box.lo.y) continue;

        if (p.y > box.hi.y - movement.step_height) {
            if (walker.vel.y <= 0) {
                walker.pos = walker.pos.add(b.y.scale(box.hi.y - p.y));
                walker.vel.y = 0;
                walker.grounded = true;
            }

            continue;
        }

        const push = pushOut(b, box, p, r, walker.pos);
        const into = walker.vel.dot(push.dir);

        walker.pos = walker.pos.add(push.dir.scale(push.depth));

        if (into < 0) walker.vel = walker.vel.sub(push.dir.scale(into));
    }
}

fn ram(g: *Game, vi: usize, ai: usize, h: *const Hull) void {
    const v = &g.vehicles[vi];
    const a = crafts[ai];
    const s = v.spec();

    if (v.pos.distance(a.pos) > h.reach + s.length * 0.5 + 1) return;

    const b = a.basis();
    const r = s.width * 0.5;
    const offsets = [_]f32{ 0, s.length * 0.5 - r, -(s.length * 0.5 - r) };

    for (offsets) |o| {
        for (h.boxes[0..h.len]) |box| {
            const sample = v.pos.add(v.forward().scale(o)).add(.{ .y = 0.3 });
            const p = local(a, b, sample);

            if (p.x <= box.lo.x - r or p.x >= box.hi.x + r or p.z <= box.lo.z - r or p.z >= box.hi.z + r) continue;

            if (p.y >= box.hi.y or p.y + s.height * 0.6 <= box.lo.y) continue;

            const push = pushOut(b, box, p, r, v.pos);
            const fwd = v.forward();
            const right = v.right();
            const vel = fwd.scale(v.speed).add(right.scale(v.side));
            const into = vel.dot(push.dir);

            v.pos = v.pos.add(push.dir.scale(push.depth));

            if (into >= 0) continue;

            const kept = vel.sub(push.dir.scale(into * 1.3));

            v.speed = kept.dot(fwd);
            v.side = kept.dot(right);

            if (-into > 2.5) vehicle.hit(v, -into * 2 * std.math.sign(v.speed + 1e-3), push.dir.dot(right) * -into);

            if (-into > 6) {
                driving.damage(g, vi, -into * 12, sample);
                damage(g, ai, -into * 8);
            }
        }
    }
}

pub fn solid(g: *Game) void {
    for (crafts, 0..) |a, i| {
        const h = solidCraft(a) orelse continue;

        if (seat == null and g.dead <= 0 and !driving.driving()) shove(&g.player, a, h);

        for (&g.bots.items) |*bot| {
            if (bot.alive() and !bot.riding) shove(&bot.body, a, h);
        }

        for (g.vehicles, 0..) |v, vi| {
            if (v.alive() and !v.remote) ram(g, vi, i, h);
        }
    }
}

pub fn hitCraft(origin: Vec3, dir: Vec3, limit: f32, skip: ?usize) ?Hit {
    var best: ?Hit = null;
    var reach = limit;

    for (crafts, 0..) |a, i| {
        if (skip == i) continue;

        const h = solidCraft(a) orelse continue;

        if (geom.raySphere(origin, dir, reach, a.pos, h.reach) == null) continue;

        const b = a.basis();
        const o = local(a, b, origin);
        const o3 = [3]f32{ o.x, o.y, o.z };
        const d3 = [3]f32{ dir.dot(b.x), dir.dot(b.y), dir.dot(b.z) };
        const axes = [3]Vec3{ b.x, b.y, b.z };

        for (h.boxes[0..h.len]) |box| {
            const lo = [3]f32{ box.lo.x, box.lo.y, box.lo.z };
            const hi = [3]f32{ box.hi.x, box.hi.y, box.hi.z };
            var t0: f32 = 0;
            var t1: f32 = reach;
            var normal: Vec3 = dir.neg();
            var miss = false;

            for (0..3) |k| {
                if (@abs(d3[k]) < 1e-6) {
                    if (o3[k] < lo[k] or o3[k] > hi[k]) miss = true;

                    continue;
                }

                const near = (if (d3[k] > 0) lo[k] else hi[k]) - o3[k];
                const far = (if (d3[k] > 0) hi[k] else lo[k]) - o3[k];
                const a0 = near / d3[k];
                const a1 = far / d3[k];

                if (a0 > t0) {
                    t0 = a0;
                    normal = if (d3[k] > 0) axes[k].neg() else axes[k];
                }

                t1 = @min(t1, a1);
            }

            if (miss or t0 > t1) continue;

            reach = t0;
            best = .{ .index = i, .t = t0, .normal = normal };
        }
    }

    return best;
}

pub fn block(origin: Vec3, dir: Vec3, len: f32, wall: ?geom.Hit) ?geom.Hit {
    const limit = if (wall) |w| w.t else len;
    const h = hitCraft(origin, dir, limit, seat) orelse return wall;

    return .{ .t = h.t, .normal = h.normal };
}

var probe_frame: u32 = 0;

fn probeVec(name: [*:0]const u8) ?[3]f32 {
    const raw = std.c.getenv(name) orelse return null;
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(raw, 0), ',');
    var v: [3]f32 = @splat(0);

    for (&v) |*x| x.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

    return v;
}

pub fn probe(g: *Game, c: *Controls) void {
    const mode = std.mem.sliceTo(std.c.getenv("DF_JETPROBE") orelse return, 0);

    probe_frame += 1;

    if (probe_frame == 1) {
        for (crafts, 0..) |a, i| {
            if (!a.active) continue;

            std.debug.print("JP craft {d} {s} pos {d:.2},{d:.2},{d:.2} yaw {d:.2} boxes {d}\n", .{ i, a.spec().name, a.pos.x, a.pos.y, a.pos.z, a.yaw, hulls[a.kind].len });

            if (std.mem.eql(u8, mode, "hull")) {
                for (hulls[a.kind].boxes[0..hulls[a.kind].len]) |b| std.debug.print("JP box x {d:.2} y {d:.2}..{d:.2} z {d:.2}..{d:.2} open {} {}\n", .{ b.hi.x, b.lo.y, b.hi.y, b.lo.z, b.hi.z, b.open_lo, b.open_hi });
            }
        }

        if (std.mem.eql(u8, mode, "drive") and driving.seat == null) {
            for (g.vehicles, 0..) |v, vi| {
                if (v.alive() and !v.twoWheeled()) {
                    driving.start(g, vi);
                    break;
                }
            }
        }

        if (driving.seat) |vi| {
            if (probeVec("DF_JETCAR")) |at| {
                const v = &g.vehicles[vi];

                v.pos = vec(at[0], terrain.height(at[0], at[1]), at[1]);
                v.yaw = at[2];
                v.speed = 0;
                vehicle.settle(v, world.pieces);
                g.yaw = at[2];
            }
        }
    }

    if (probe_frame < 30) return;

    if (std.mem.eql(u8, mode, "walk") or std.mem.eql(u8, mode, "jump") or std.mem.eql(u8, mode, "drive")) c.forward = 1;

    if (std.mem.eql(u8, mode, "jump")) c.jump = probe_frame % 40 < 4;

    if (std.mem.eql(u8, mode, "shoot")) {
        c.fire_down = true;
        c.fire_pressed = probe_frame % 6 == 0;
    }

    const every: u32 = if (probeVec("DF_JPEVERY")) |e| @intFromFloat(@max(1, e[0])) else 15;

    if (probe_frame % every != 0) return;

    const p = g.player.pos;

    std.debug.print("JP f {d} player {d:.2},{d:.2},{d:.2} grounded {} prompt {s}", .{ probe_frame, p.x, p.y, p.z, g.player.grounded, prompt(g) orelse "-" });

    if (current()) |a| std.debug.print(" fly {s} {d:.1},{d:.1},{d:.1} speed {d:.1} grounded {}", .{ a.spec().name, a.pos.x, a.pos.y, a.pos.z, a.speed, a.grounded });

    if (driving.current(g)) |v| std.debug.print(" car {d:.2},{d:.2} speed {d:.2} hp {d:.0}", .{ v.pos.x, v.pos.z, v.speed, v.hp });

    for (crafts) |a| {
        if (a.active) std.debug.print(" {s} hp {d:.0}", .{ a.spec().name, a.hp });
    }

    std.debug.print("\n", .{});
}

fn muzzle(a: Craft) Vec3 {
    const b = a.basis();

    return a.center().add(b.z.scale(a.spec().radius * 0.7));
}

fn weapons(g: *Game, i: usize, c: Controls, dt: f32) void {
    if (arms_mod.live()) {
        jetarms.weapons(g, i, c, c.aim and !last_aim, dt);
        last_aim = c.aim;

        return;
    }

    const a = &crafts[i];
    const s = a.spec();

    if (c.fire_down and a.gun_cd <= 0) {
        a.gun_cd = s.gun;
        haptics.play(.aircraft_gun, 1);
        cannon(g, i);
    }

    if (c.aim and !last_aim and a.missiles > 0 and locked() and a.missile_cd <= 0) {
        haptics.play(.rocket, 0.8);
        launchMissile(g, a.*, lock.?);
        a.missiles -= 1;
        a.missile_cd = 0.6;
    }

    last_aim = c.aim;

    if (a.missiles < s.missiles) {
        a.reload += movement.dt;

        if (a.reload > 8) {
            a.reload = 0;
            a.missiles = s.missiles;
        }
    }
}

fn cannon(g: *Game, i: usize) void {
    const a = crafts[i];
    const dir = a.forward().add(.{ .x = (g.rand() - 0.5) * 0.012, .y = (g.rand() - 0.5) * 0.012, .z = (g.rand() - 0.5) * 0.012 }).normalize();
    const from = muzzle(a);
    const range: f32 = 600;
    var t = range;

    if (movement.raycast(world.pieces, from, dir, range)) |h| t = h.t;

    var bot: ?usize = null;

    for (g.bots.items, 0..) |b, k| {
        if (!b.alive()) continue;

        const hit = geom.raySphere(from, dir, t, b.body.pos.add(.{ .y = 1 }), 0.9) orelse continue;

        t = hit;
        bot = k;
    }

    var car: ?usize = null;

    if (driving.hitVehicle(g, from, dir, t)) |h| {
        t = h.t;
        car = h.index;
        bot = null;
    }

    var other: ?usize = null;

    if (hitCraft(from, dir, t, i)) |h| {
        t = h.t;
        other = h.index;
        bot = null;
        car = null;
    }

    const end = from.add(dir.scale(t));

    g.tracers.spawn(.{ .from = from, .to = end, .life = 0.09 });

    if (bot) |k| {
        g.damageBot(k, 34, end, false);
    } else if (car) |k| {
        driving.damage(g, k, 40, end);
    } else if (other) |k| {
        damage(g, k, 30);
        g.hit_marker = 0.12;
    } else if (t < range) {
        g.impacts.spawn(.{ .pos = end, .life = 1.6, .seed = g.rand() });
    }
}

fn targetPos(g: *Game, t: Target) ?Vec3 {
    return switch (t) {
        .vehicle => |k| if (k < g.vehicles.len and g.vehicles[k].alive()) g.vehicles[k].center() else null,
        .craft => |k| if (crafts[k].alive()) crafts[k].center() else null,
    };
}

fn updateLock(g: *Game, i: usize, dt: f32) void {
    if (arms_mod.live()) return jetarms.aim(g, i, dt);

    const a = crafts[i];

    const fwd = a.forward();
    const from = a.center();
    var best: ?Target = null;
    var best_score: f32 = 0;

    for (g.vehicles, 0..) |v, k| {
        if (!v.alive()) continue;

        const to = v.center().sub(from);
        const d = to.length();

        if (d > 700 or d < 8) continue;

        const cosv = to.scale(1 / d).dot(fwd);

        if (cosv > 0.92 and cosv > best_score) {
            best_score = cosv;
            best = .{ .vehicle = k };
        }
    }

    for (crafts, 0..) |o, k| {
        if (k == i or !o.alive()) continue;

        const to = o.center().sub(from);
        const d = to.length();

        if (d > 900 or d < 8) continue;

        const cosv = to.scale(1 / d).dot(fwd);

        if (cosv > 0.92 and cosv > best_score) {
            best_score = cosv;
            best = .{ .craft = k };
        }
    }

    if (best) |b| {
        const same = if (lock) |l| std.meta.eql(l, b) else false;

        if (same) lock_time += dt else {
            lock = b;
            lock_time = 0;
        }
    } else {
        lock = null;
        lock_time = 0;
    }
}

pub fn locked() bool {
    if (arms_mod.live()) return jetarms.locked();

    return lock != null and lock_time > 0.8;
}

fn launchMissile(g: *Game, a: Craft, t: Target) void {
    if (lock_time < 0.8) return;

    for (&missiles) |*m| {
        if (m.active) continue;

        const b = a.basis();

        m.* = .{ .active = true, .pos = a.center().sub(b.y.scale(0.8)), .vel = a.vel.add(b.z.scale(40)), .life = 8, .target = t };

        _ = g;

        return;
    }
}

fn updateMissiles(g: *Game, dt: f32) void {
    for (&missiles) |*m| {
        if (!m.active) continue;

        m.life -= dt;

        var dir = m.vel.normalize();

        if (m.target) |t| {
            if (targetPos(g, t)) |p| {
                const want = p.sub(m.pos).normalize();

                dir = dir.add(want.sub(dir).scale(@min(1, dt * 4))).normalize();

                if (p.distance(m.pos) < 4) {
                    hitTarget(g, m, t);

                    continue;
                }
            }
        }

        const speed = @min(m.vel.length() + 160 * dt, 260);

        m.vel = dir.scale(speed);
        m.pos = m.pos.add(m.vel.scale(dt));

        if (g.rand() < 0.7) g.explosions.spawn(.{ .pos = m.pos.sub(dir.scale(1.2)), .radius = 0.35, .life = 0.35, .total = 0.35 });

        if (m.life <= 0 or m.pos.y <= groundAt(m.pos.x, m.pos.z)) {
            g.explode(m.pos, 6, 200, 12);
            m.active = false;
        }
    }
}

fn hitTarget(g: *Game, m: *Missile, t: Target) void {
    switch (t) {
        .vehicle => |k| driving.damage(g, k, 700, m.pos),
        .craft => |k| damage(g, k, 650),
    }

    g.explode(m.pos, 6, 200, 12);
    m.active = false;
}

pub fn view(g: *const Game) ?View {
    if (jetmode.active) return jetmode.view(g);

    const i = seat orelse return null;
    const a = crafts[i];
    const s = a.spec();
    const alpha = g.accumulator / movement.dt;
    const pos = a.prev.lerp(a.pos, alpha).add(.{ .y = s.height * 0.5 });
    const back = if (hand.keys) alpha - 1 else 0;
    const battle_follow = battle.active();
    const yaw = if (battle_follow)
        a.yaw + std.math.clamp(wrapped(g.yaw - hand.free[0] - a.yaw), -0.26, 0.26) + hand.free[0]
    else
        g.yaw;
    const pitch = if (battle_follow)
        a.pitch + std.math.clamp(g.pitch - hand.free[1] - a.pitch, -0.19, 0.19) + hand.free[1]
    else
        g.pitch;
    const dir = math.lookDir(yaw + a.turning * movement.dt * back, std.math.clamp(pitch + a.nosing * movement.dt * back, -1.4, 1.4));
    const flat_right = dir.cross(math.up).normalize();
    const flat_up = flat_right.cross(dir);
    const bank_weight: f32 = if (battle_follow) (if (hand.keys) 0.34 else 0.23) else if (hand.keys) 0.53 else 0.3;
    const tilt = -(a.roll + a.rolling * movement.dt * back) * bank_weight;
    const right = flat_right.scale(@cos(tilt)).add(flat_up.scale(@sin(tilt)));

    const up = right.cross(dir);
    const dist = s.radius * 1.48 + 6.5 + trail;
    var eye = pos.sub(dir.scale(dist)).add(up.scale(s.height * 0.34 + 1));

    eye.y = @max(eye.y, terrain.height(eye.x, eye.z) + 1);
    cam_focus = pos;

    return .{
        .eye = eye,
        .forward = dir,
        .right = right,
        .up = up,
        .muzzle = muzzle(a),
        .shoulder_fov = lens - @import("render.zig").base_fov,
    };
}

const rest_lens: f32 = 68;
const rush_lens: f32 = 13;
const surge_lens: f32 = 8;

var lens: f32 = rest_lens;
var trail: f32 = 0;
var surge: f32 = 0;

fn openUp(dt: f32) void {
    const a = current() orelse return;
    const quick = math.clamp01((a.speed / topOf(a) - 0.25) / 0.75);
    const want = rest_lens + rush_lens * quick + surge_lens * surge;

    lens += (want - lens) * ease(if (want > lens) 4.5 else 2.4, dt);
    trail += (4.5 * surge - trail) * ease(5.5, dt);
}

pub fn smooth(raw: View, dt: f32) View {
    if (jetmode.active) return jetmode.smooth(raw, dt);

    const offset = raw.eye.sub(cam_focus);

    if (!cam_ready) {
        cam_pos = offset;
        cam_ready = true;
        lens = rest_lens;
        trail = 0;
        surge = 0;
    }

    openUp(dt);
    cam_pos = cam_pos.lerp(offset, ease(if (battle.active()) 19 else 14, dt));

    var out = raw;

    out.eye = cam_focus.add(cam_pos);
    out.eye.y = @max(out.eye.y, terrain.height(out.eye.x, out.eye.z) + 1);

    return out;
}

fn gearDown(a: Craft) bool {
    return a.grounded or (a.pos.y - groundAt(a.pos.x, a.pos.z) < gear_height and a.speed < a.spec().stall * (if (battle.active()) @as(f32, 2.2) else 1.6));
}

var warm_pending = true;

pub fn casterOf(kind: usize) ?rl.Model {
    const a = art[kind] orelse return null;

    return a.mid orelse a.body;
}

pub fn shade(r: *gfx.Renderer, eye: Vec3) void {
    var near: [jetpaint.shade_count]jetpaint.Body = undefined;
    var n: usize = 0;

    for (crafts, 0..) |a, i| {
        if (!a.active or !a.alive()) continue;

        const d = if (seat == i) 0 else a.pos.distance(eye);

        if (d > 90) continue;

        const model = casterOf(a.kind) orelse continue;

        jetpaint.keep(&near, &n, .{ .who = i, .kind = a.kind, .basis = a.shown(shown_alpha), .model = model, .far = d });
    }

    jetpaint.cast(r, near[0..n]);
}

pub fn draw(r: *gfx.Renderer, models: *const models_mod.Models, alpha: f32) void {
    shown_alpha = alpha;

    if (warm_pending and r.phase == .main) {
        warm_pending = false;

        const t = mesh.transform(view_eye.add(.{ .y = -500 }), Basis.yawed(0), 0.001);

        for (art) |slot| {
            const ar = slot orelse continue;

            for ([_]?rl.Model{ ar.body, ar.mid, ar.far, ar.gear }) |m| {
                if (m) |model| r.drawModelLit(model, t);
            }
        }
    }

    var begun = false;

    for (crafts, 0..) |a, index| {
        if (!a.active) continue;

        if (a.wreck <= 0 and a.hp <= 0) continue;

        const ar = art[a.kind] orelse continue;
        const pos = a.prev.lerp(a.pos, alpha);
        var b = a.shown(alpha);

        if (a.wreck > 0) b = orient(a.yaw, -0.15, 0.6);

        if (arms_mod.falling(index)) |f| b = orient(f.yaw, f.pitch, f.roll);

        if (a.wreck > 0 and arms_mod.drawTorn(r, index, pos, b)) continue;

        const at = mesh.transform(pos, b, a.spec().scale);
        const d2 = pos.sub(view_eye).dot(pos.sub(view_eye));
        const reach = a.spec().radius * 1.2;
        const shadow = r.phase == .shadow;

        if (shadow and d2 > 60 * 60) continue;

        if (!shadow and a.grounded and seat != index and d2 > 100 * 100) continue;

        if (!shadow and d2 > reach * reach * 4 and !gfx.sphereVisible(pos, reach)) continue;

        const parked = a.grounded and seat != index;
        const body = if (shadow or d2 > reach * reach * 196 or (parked and d2 > reach * reach * 36)) ar.far orelse ar.mid orelse ar.body else if (d2 > reach * reach * 36) ar.mid orelse ar.body else ar.body;

        if (shadow) {
            r.drawModelLit(body, at);
            continue;
        }

        if (!begun) jetpaint.begin(r, view_eye, 2.9, 0.6);

        begun = true;
        jetpaint.set(index, a.kind, pos, b);
        jetpaint.draw(r, body, at);

        if (ar.gear) |gear| {
            if (d2 < 120 * 120 and gearDown(a)) jetpaint.draw(r, gear, at);
        }
    }

    for (missiles) |m| {
        if (!m.active) continue;

        r.draw(models.rocket, mesh.transform(m.pos, Basis.facing(m.vel.normalize()), 1.4), false);
    }
}

pub fn middleOf(kind: usize) f32 {
    return specs[kind].height * 0.4;
}

pub fn drawBody(r: *gfx.Renderer, who: ?usize, kind: usize, center: Vec3, basis: Basis, eye: Vec3) void {
    const ar = art[kind] orelse return;
    const s = specs[kind];
    const reach = s.radius * 1.25;
    const d2 = center.sub(eye).dot(center.sub(eye));

    if (r.phase != .shadow and !gfx.sphereVisible(center, reach)) return;

    const body = if (d2 > reach * reach * 400) ar.far orelse ar.mid orelse ar.body else if (d2 > reach * reach * 64) ar.mid orelse ar.body else ar.body;

    const origin = center.sub(basis.y.scale(middleOf(kind)));
    const at = mesh.transform(origin, basis, s.scale);

    if (r.phase != .main) return r.drawModelLit(body, at);

    jetpaint.set(who, kind, origin, basis);
    jetpaint.draw(r, body, at);
}

pub fn painted(model: rl.Model, on: bool) void {
    for (model.materials[0..@intCast(model.materialCount)]) |m| {
        const rough: f32 = if (m.maps[0].color.a < 250) 0.14 else 0.72;

        m.maps[rl.MATERIAL_MAP_ROUGHNESS].value = if (on) rough else 0;
    }
}

pub fn engineLevel() f32 {
    if (jetmode.active) {
        const p = jetmode.me();
        return if (p.alive) math.clamp01(p.fly.speed / p.jet().flight.burn) else 0;
    }

    const a = current() orelse return 0;

    return math.clamp01(a.speed / topOf(a) * 0.85 + 0.15 * a.burn);
}

pub fn thrust() f32 {
    if (jetmode.active) return jetmode.level();

    const a = current() orelse return 0;

    return a.throttle;
}

pub fn prompt(g: *const Game) ?[:0]const u8 {
    if (seat != null) return null;

    const at = g.player.center();

    for (crafts, 0..) |a, i| {
        if (!a.alive() or crews.pilotOf(.jet, i) != null) continue;

        if (at.distance(a.center()) < a.spec().radius * 0.7 + 3) return a.spec().name;
    }

    return null;
}

pub fn hud(g: *const Game, font: rl.Font, cam: rl.Camera3D) void {
    if (jetmode.active or @import("missilecam.zig").riding()) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    var buf: [96]u8 = undefined;

    if (prompt(g)) |name| {
        const key: [:0]const u8 = if (hud_touch.shown) "" else @import("binds.zig").key(.foot_enter, @import("theme.zig").pad_live);
        const msg = std.fmt.bufPrintSentinel(&buf, "{s}{s}Fly {s}", .{ key, if (key.len > 0) "  " else "", name }, 0) catch return;
        const size = 22 * u;
        const wide = ui.width(font, msg, size);

        ui.card((w - wide) / 2 - 14 * u, h * 0.62 - 9 * u, wide + 28 * u, 40 * u, 1);
        ui.text(font, msg, (w - wide) / 2, h * 0.62, size, ui.white);
    }

    const a = current() orelse return;
    const s = a.spec();
    const armed = arms_mod.live();
    const wide_card = hud_touch.shown and !armed;
    const x = if (!hud_touch.shown) 36 * u else w / 2 - @as(f32, if (armed) 136 else 195) * u;
    const base = @import("hud.zig").speedBox(w, h, u).y + 60 * u;
    const kmh = std.fmt.bufPrintSentinel(&buf, "{d}", .{@as(u32, @intFromFloat(a.speed * 3.6))}, 0) catch return;
    const size = 40 * u;

    ui.flat(.{ .x = x - 14 * u, .y = base - 60 * u, .width = @as(f32, if (wide_card) 418 else 300) * u, .height = 114 * u }, 10 * u);

    ui.text(font, kmh, x, base - size, size, ui.white);
    ui.text(font, "KM/H", x, base + 2 * u, 13 * u, ui.fade(ui.white, 0.6));

    var abuf: [32]u8 = undefined;
    const alt = std.fmt.bufPrintSentinel(&abuf, "ALT {d} M", .{@as(i32, @intFromFloat(a.pos.y - terrain.height(a.pos.x, a.pos.z)))}, 0) catch return;

    ui.text(font, alt, x + 150 * u, base - 28 * u, 22 * u, ui.white);
    ui.text(font, s.name, x + 150 * u, base - 52 * u, 15 * u, ui.fade(ui.white, 0.6));

    const bar_w = @as(f32, if (armed) 272 else 220) * u;

    ui.bar(x, base + 22 * u, bar_w, 8 * u, math01(a.hp / s.hp), if (a.hp / s.hp < 0.3) ui.red else ui.rgba(255, 196, 90, 255));

    ui.text(font, "THROTTLE", x, base + 36 * u, 12 * u, ui.fade(ui.white, 0.6));
    ui.bar(x + 80 * u, base + 38 * u, bar_w - 80 * u, 6 * u, a.throttle, ui.blue);

    if (!a.grounded and a.speed < s.stall * 1.1) {
        const warn: [:0]const u8 = "STALL";
        const ws = 30 * u;

        ui.text(font, warn, (w - ui.width(font, warn, ws)) / 2, h * 0.3, ws, ui.red);
    }

    if (outside(a.pos) > 0) {
        const warn: [:0]const u8 = "Turning back to the map";
        const ws = 24 * u;

        ui.text(font, warn, (w - ui.width(font, warn, ws)) / 2, h * 0.24, ws, ui.rgba(255, 196, 90, 255));
    }

    if (armed) return jetarms.hud(g, font, cam, x, base, u);

    var wbuf: [64]u8 = undefined;
    const arms = std.fmt.bufPrintSentinel(&wbuf, "GUN   MSL {d}", .{a.missiles}, 0) catch return;

    const arms_x = if (hud_touch.shown) x + 240 * u else w - 36 * u - ui.width(font, arms, 20 * u);
    const arms_y = if (hud_touch.shown) base + 16 * u else h - 52 * u;

    if (!hud_touch.shown) ui.card(arms_x - 14 * u, arms_y - 9 * u, ui.width(font, arms, 20 * u) + 28 * u, 39 * u, 1);

    ui.text(font, arms, arms_x, arms_y, 20 * u, ui.white);

    const fwd = a.forward();
    const aim = rl.GetWorldToScreen(.{ .x = a.center().x + fwd.x * 300, .y = a.center().y + fwd.y * 300, .z = a.center().z + fwd.z * 300 }, cam);

    rl.DrawCircleLinesV(aim, 14 * u, ui.fade(ui.white, 0.85));
    rl.DrawCircleV(aim, 2.5 * u, ui.white);

    if (lock) |t| {
        const p = targetPos(@constCast(g), t) orelse return;
        const sp = rl.GetWorldToScreen(.{ .x = p.x, .y = p.y, .z = p.z }, cam);
        const full = lock_time > 0.8;
        const box = (if (full) @as(f32, 26) else 40 - lock_time * 17) * u;
        const col = if (full) ui.red else ui.rgba(255, 196, 90, 255);

        rl.DrawRectangleLinesEx(.{ .x = sp.x - box, .y = sp.y - box, .width = box * 2, .height = box * 2 }, 2.5 * u, col);

        if (full) ui.text(font, "LOCK", sp.x - box, sp.y + box + 4 * u, 16 * u, col);
    }
}

fn math01(v: f32) f32 {
    return std.math.clamp(v, 0, 1);
}
