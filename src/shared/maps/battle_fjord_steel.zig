const std = @import("std");
const api = @import("api.zig");
const parts = @import("battle_parts.zig");
const t = @import("battle_fjord_timber.zig");
const forms = @import("battle_fjord_forms.zig");
const ledger = @import("battle_fjord_ledger.zig");

const vec = api.vec;
const Vec3 = api.Vec3;
const Frame = parts.Frame;
const Tone = [3]f32;

fn turned(f: Frame, x: f32, y: f32, z: f32) Vec3 {
    return f.at(x, y, z).sub(f.at(0, 0, 0));
}

fn noteGirder(f: Frame, a: [3]f32, b: [3]f32, tone: Tone) void {
    const size = [3]f32{ b[0] - a[0], b[1] - a[1], b[2] - a[2] };
    const m = [3]f32{ (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 };
    const upright = size[1] >= size[0] and size[1] >= size[2];
    const along_x = !upright and size[0] >= size[2];
    const from = if (upright) f.at(m[0], a[1], m[2]) else if (along_x) f.at(a[0], m[1], m[2]) else f.at(m[0], m[1], a[2]);
    const to = if (upright) f.at(m[0], b[1], m[2]) else if (along_x) f.at(b[0], m[1], m[2]) else f.at(m[0], m[1], b[2]);
    const tall = if (upright) turned(f, 0, 0, size[2]) else turned(f, 0, size[1], 0);

    ledger.note(.{ .girder = .{ .a = from, .b = to, .tall = tall, .wide = if (along_x) size[2] else size[0], .tone = tone } });
}

pub fn girder(f: Frame, a: [3]f32, b: [3]f32, tone: Tone) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    noteGirder(f, a, b, tone);
    t.both(f, a, b, .metal, tone);
}

pub fn strip(f: Frame, a: [3]f32, b: [3]f32, tone: Tone, how: parts.How) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    noteGirder(f, a, b, tone);
    f.put(a, b, .metal, tone, how);
}

pub fn strut(a: Vec3, b: Vec3, r: f32, coat: forms.Coat, tone: Tone) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .strut = .{ .a = a, .b = b, .r = r, .tone = tone } });
    forms.rod(a, b, r, coat);
}

pub fn clad(f: Frame, a: [3]f32, b: [3]f32, tone: Tone, how: struct { snow: bool = true }) void {
    const before = t.swap(.swapped);

    defer parts.craft = before;
    ledger.note(.{ .clad = .{ .f = f, .a = a, .b = b, .tone = tone, .snow = how.snow } });
    t.both(f, a, b, .corrugated, tone);
}

pub fn cable(a: Vec3, b: Vec3, r: f32) void {
    ledger.note(.{ .strand = .{ .a = a, .b = b, .r = r } });
}

pub fn cast(f: parts.Frame, a: [3]f32, b: [3]f32, tone: Tone, snow: bool) void {
    ledger.note(.{ .cast = .{ .f = f, .a = a, .b = b, .tone = tone, .snow = snow } });

    const before = t.swap(.swapped);

    defer parts.craft = before;
    t.both(f, a, b, .concrete, tone);
}
