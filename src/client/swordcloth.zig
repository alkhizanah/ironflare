// A short-lived change to the victim's fabric shader. The projection lives in
// joint space so it follows a recoil without drawing through the other fighter.
const shared = @import("shared");
const anim = @import("swordanim.zig");
const fx = @import("swordfx.zig");
const Basis = @import("mesh.zig").Basis;
const Vec3 = shared.math.Vec3;
const rules = shared.swordroom;
const lifetime = 0.30;

const Mark = struct {
    bone: u8 = 0,
    age: f32 = lifetime,
    center: Vec3 = .{},
    along: Vec3 = .{},
    out: Vec3 = .{},
    span: f32 = 0,
};
var marks: [rules.max_fighters]Mark = @splat(.{});

pub fn reset() void {
    marks = @splat(.{});
}

pub fn advance(dt: f32) void {
    for (&marks) |*mark| {
        if (mark.age < lifetime) mark.age += dt;
    }
}

fn local(frame: Basis, v: Vec3) Vec3 {
    return .{ .x = frame.x.dot(v), .y = frame.y.dot(v), .z = frame.z.dot(v) };
}
fn world(frame: Basis, v: Vec3) Vec3 {
    return frame.x.scale(v.x).add(frame.y.scale(v.y)).add(frame.z.scale(v.z));
}

pub fn event(e: rules.Event) void {
    if (e.kind == .round) return reset();
    if ((e.kind != .hit and e.kind != .finisher) or e.to >= marks.len or e.by >= marks.len) return;
    if (e.strength <= 0) return;
    const root = anim.anchor(e.to, 0) orelse return;
    const attacker = anim.stand(e.by).pos;
    const cut = @import("bladesweep.zig").velocity(e.by);
    const direction = if (cut.length() > 0.8) cut.normalize() else e.dir;
    const towards = attacker.sub(root.pos);
    var front = (Vec3{ .x = towards.x, .z = towards.z }).normalize();
    if (front.length() < 0.5) front = root.basis.z;
    // Find a clothed segment, rather than stamping the center of a collision
    // capsule. The shoulder and elbow segments remain separate on extended arms.
    const Segment = struct { start: u8, end: u8, radius: f32 };
    const segments = [_]Segment{
        .{ .start = 0, .end = 1, .radius = 0.14 },   .{ .start = 1, .end = 2, .radius = 0.15 },   .{ .start = 2, .end = 3, .radius = 0.16 },    .{ .start = 3, .end = 4, .radius = 0.14 },
        .{ .start = 7, .end = 8, .radius = 0.076 },  .{ .start = 8, .end = 9, .radius = 0.056 },  .{ .start = 15, .end = 16, .radius = 0.076 }, .{ .start = 16, .end = 17, .radius = 0.056 },
        .{ .start = 10, .end = 11, .radius = 0.09 }, .{ .start = 18, .end = 19, .radius = 0.09 }, .{ .start = 11, .end = 12, .radius = 0.067 }, .{ .start = 19, .end = 20, .radius = 0.067 },
    };
    var best: f32 = 0.66;
    var picked: ?Mark = null;
    var at = e.at;
    for (segments) |seg| {
        const a = anim.anchor(e.to, seg.start) orelse continue;
        const b = anim.anchor(e.to, seg.end) orelse continue;
        const d = b.pos.sub(a.pos);
        const q = a.pos.add(d.scale(shared.math.clamp01(e.at.sub(a.pos).dot(d) / @max(d.dot(d), 0.0001))));
        const delta = e.at.sub(q);
        const score = delta.length() - seg.radius;
        if (score >= best) continue;
        best = score;
        var normal = delta.normalize();
        if (delta.length() < 0.035 or normal.dot(front) < -0.25) normal = front;
        var axis = direction.sub(normal.scale(direction.dot(normal)));
        if (axis.length() < 0.15) axis = (Vec3{ .y = 1 }).cross(normal);
        if (axis.length() < 0.15) axis = (Vec3{ .x = 1 }).cross(normal);
        at = q.add(normal.scale(seg.radius));
        picked = .{ .age = 0, .bone = seg.start, .center = local(a.basis, at.sub(a.pos)), .along = local(a.basis, axis.normalize()), .out = local(a.basis, normal), .span = @min(0.195, seg.radius * 1.58) * (0.84 + 0.16 * e.strength) };
    }
    if (picked) |mark| {
        marks[e.to] = mark;
        fx.cloth(at, e.dir.add(front.scale(0.45)).normalize(), 0.5 + 0.5 * e.strength);
    }
}

pub const Projection = [3][4]f32;
pub const clear: Projection = @splat(@splat(0));
pub fn project(slot: u8) Projection {
    if (slot >= marks.len) return clear;
    const m = marks[slot];
    if (m.age >= lifetime) return clear;
    const a = anim.anchor(slot, m.bone) orelse return clear;
    const p = a.pos.add(world(a.basis, m.center));
    const x = world(a.basis, m.along);
    const n = world(a.basis, m.out);
    return .{ .{ p.x, p.y, p.z, lifetime - m.age }, .{ x.x, x.y, x.z, m.span }, .{ n.x, n.y, n.z, 0 } };
}
