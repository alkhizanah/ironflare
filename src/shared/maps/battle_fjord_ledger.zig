const std = @import("std");
const api = @import("api.zig");
const parts = @import("battle_parts.zig");
const t = @import("battle_fjord_timber.zig");

pub const timber = t;
pub const forms = @import("battle_fjord_forms.zig");
pub const Ship = @import("battle_fjord_works.zig").Shape;
pub const ice_steps = @import("battle_fjord_works.zig").ice_steps;
pub const land = @import("battle_fjord_land.zig");
const dam_ice: f32 = 190;
pub const girth = @import("battle_fjord_works.zig").girth;
pub const dam_crest = @import("battle_fjord_sites.zig").crest_y;

const Vec3 = api.Vec3;

pub const Work = union(enum) {
    cabin: struct { of: t.Cabin, f: parts.Frame },
    hall: struct { of: t.Hall, f: parts.Frame },
    deck: struct { x0: f32, x1: f32, z0: f32, z1: f32, top: f32 },
    pile: struct { foot: Vec3, top: f32, wet: bool },
    brace: struct { a: Vec3, b: Vec3 },
    rack: struct { f: parts.Frame, long: f32 },
    boat: struct { at: Vec3, yaw: f32, keel_up: bool, tone: [3]f32 },
    bank: struct { a: [2]f32, b: [2]f32, tall: f32, wide: f32 },
    fence: struct { a: Vec3, b: Vec3 },
    container: struct { f: parts.Frame, tone: [3]f32, top: bool },
    lumber: struct { f: parts.Frame, wide: f32, tall: f32, long: f32 },
    arch: struct { f: parts.Frame, wide: f32, long: f32, tone: [3]f32 },
    crane: struct { at: Vec3, tone: [3]f32 },
    pole: struct { at: Vec3 },
    wire: struct { a: Vec3, b: Vec3, sag: f32 },
    cradle: struct { at: Vec3, yaw: f32, keel_up: bool },
    tower: struct { f: parts.Frame },
    tank: struct { at: Vec3 },
    tyre: struct { at: Vec3 },
    bollard: struct { at: Vec3 },
    girder: struct { a: Vec3, b: Vec3, tall: Vec3, wide: f32, tone: [3]f32 },
    strut: struct { a: Vec3, b: Vec3, r: f32, tone: [3]f32 },
    strand: struct { a: Vec3, b: Vec3, r: f32 },
    clad: struct { f: parts.Frame, a: [3]f32, b: [3]f32, tone: [3]f32, snow: bool },
    gallery: struct { a: Vec3, b: Vec3, wide: f32, tall: f32, tone: [3]f32 },
    kerb: struct { a: [2]f32, b: [2]f32, na: [2]f32, nb: [2]f32, ta: f32, tb: f32 },
    cast: struct { f: parts.Frame, a: [3]f32, b: [3]f32, tone: [3]f32, snow: bool },
    flood: struct { at: Vec3, yaw: f32 },
    glim: struct { at: Vec3 },
    wreck: struct { at: Vec3, x: Vec3, y: Vec3, z: Vec3 },
    curtain: struct { z0: f32, z1: f32 },
    hut: struct { at: Vec3, yaw: f32, tone: [3]f32 },
    floe: struct { at: Vec3, size: f32, salt: usize },
    dish: struct { f: parts.Frame, wide: f32, tall: f32 },
    soffit: struct { a: Vec3, b: Vec3 },
    rail: struct { a: Vec3, b: Vec3 },
    stake: struct { at: Vec3 },
    bale: struct { at: Vec3, yaw: f32 },
    hay: struct { a: Vec3, b: Vec3 },
    logs: struct { f: parts.Frame, layers: usize, wide: usize, long: f32 },
    tent: struct { f: parts.Frame, tone: [3]f32 },
    beacon: struct { at: Vec3 },
    radome: struct { at: Vec3, r: f32 },
    dam: struct { x: f32, z0: f32, z1: f32, spill: bool },
    wheel: struct { at: Vec3, r: f32 },
    parapet: struct { a: Vec3, b: Vec3, side: f32 },
    edge: struct { z0: f32, z1: f32, top: f32 },
    drift: struct { gate: Vec3, reach: f32 },
    stack: struct { f: parts.Frame, x0: f32, x1: f32, z: f32, tall: f32, deep: f32 },

    pub fn spot(w: Work) [2]f32 {
        return switch (w) {
            .cabin => |c| .{ c.f.x, c.f.z },
            .hall => |c| .{ c.f.x, c.f.z },
            .deck => |c| .{ (c.x0 + c.x1) / 2, (c.z0 + c.z1) / 2 },
            .pile => |c| .{ c.foot.x, c.foot.z },
            .brace => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .rack => |c| .{ c.f.x, c.f.z },
            .boat => |c| .{ c.at.x, c.at.z },
            .bank => |c| .{ (c.a[0] + c.b[0]) / 2, (c.a[1] + c.b[1]) / 2 },
            .fence => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .container => |c| .{ c.f.x, c.f.z },
            .lumber => |c| .{ c.f.x, c.f.z },
            .arch => |c| .{ c.f.x, c.f.z },
            .crane => |c| .{ c.at.x, c.at.z },
            .pole => |c| .{ c.at.x, c.at.z },
            .wire => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .cradle => |c| .{ c.at.x, c.at.z },
            .tower => |c| .{ c.f.x, c.f.z },
            .tank => |c| .{ c.at.x, c.at.z },
            .tyre => |c| .{ c.at.x, c.at.z },
            .bollard => |c| .{ c.at.x, c.at.z },
            .girder => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .strut => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .strand => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .clad => |c| .{ c.f.at((c.a[0] + c.b[0]) / 2, 0, (c.a[2] + c.b[2]) / 2).x, c.f.at((c.a[0] + c.b[0]) / 2, 0, (c.a[2] + c.b[2]) / 2).z },
            .gallery => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .kerb => |c| .{ (c.a[0] + c.b[0]) / 2, (c.a[1] + c.b[1]) / 2 },
            .cast => |c| .{ c.f.at((c.a[0] + c.b[0]) / 2, 0, (c.a[2] + c.b[2]) / 2).x, c.f.at((c.a[0] + c.b[0]) / 2, 0, (c.a[2] + c.b[2]) / 2).z },
            .flood => |c| .{ c.at.x, c.at.z },
            .glim => |c| .{ c.at.x, c.at.z },
            .wreck => |c| .{ c.at.x, c.at.z },
            .curtain => |c| .{ dam_ice, (c.z0 + c.z1) / 2 },
            .hut => |c| .{ c.at.x, c.at.z },
            .floe => |c| .{ c.at.x, c.at.z },
            .dish => |c| .{ c.f.x, c.f.z },
            .soffit => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .rail => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .stake => |c| .{ c.at.x, c.at.z },
            .bale => |c| .{ c.at.x, c.at.z },
            .hay => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .logs => |c| .{ c.f.x, c.f.z },
            .tent => |c| .{ c.f.x, c.f.z },
            .beacon => |c| .{ c.at.x, c.at.z },
            .radome => |c| .{ c.at.x, c.at.z },
            .dam => |c| .{ c.x, (c.z0 + c.z1) / 2 },
            .wheel => |c| .{ c.at.x, c.at.z },
            .parapet => |c| .{ (c.a.x + c.b.x) / 2, (c.a.z + c.b.z) / 2 },
            .edge => |c| .{ 100, (c.z0 + c.z1) / 2 },
            .drift => |c| .{ c.gate.x - c.reach / 2, c.gate.z },
            .stack => |c| .{ c.f.x, c.f.z },
        };
    }
};

pub var works: std.ArrayList(Work) = .empty;

pub fn reset() void {
    works.clearRetainingCapacity();
}

pub fn note(w: Work) void {
    works.append(std.heap.page_allocator, w) catch {};
}
