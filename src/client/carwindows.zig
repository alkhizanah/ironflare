const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const gfx = @import("gfx.zig");

const Range = struct { u16, u16 };
const Shape = struct { sill: f32, center_z: f32, faces: []const Range };
const Glass = struct { faces: usize, seats: []const Shape };
const glazing = [_]?Glass{
    .{
        .faces = 556,
        .seats = &.{ // trevita
            .{ .sill = 0.7921, .center_z = 0.015, .faces = &.{.{ 0, 17 }} },
            .{ .sill = 0.7921, .center_z = 0.015, .faces = &.{.{ 77, 94 }} },
        },
    },
    .{
        .faces = 704,
        .seats = &.{ // vayanne
            .{ .sill = 0.7929, .center_z = 0.100, .faces = &.{.{ 126, 171 }} },
            .{ .sill = 0.7929, .center_z = 0.100, .faces = &.{.{ 241, 286 }} },
        },
    },
    .{
        .faces = 927,
        .seats = &.{ // supercargt
            .{ .sill = 0.7783, .center_z = -0.084, .faces = &.{ .{ 302, 337 }, .{ 465, 474 }, .{ 895, 905 } } },
            .{ .sill = 0.7783, .center_z = -0.084, .faces = &.{ .{ 121, 157 }, .{ 208, 218 }, .{ 797, 807 } } },
        },
    },
    .{
        .faces = 714,
        .seats = &.{ // one77
            .{ .sill = 0.8665, .center_z = -0.400, .faces = &.{.{ 674, 694 }} },
            .{ .sill = 0.8665, .center_z = -0.400, .faces = &.{.{ 694, 714 }} },
        },
    },
    .{
        .faces = 434,
        .seats = &.{ // zerouno
            .{ .sill = 0.8372, .center_z = 0.181, .faces = &.{.{ 343, 425 }} },
            .{ .sill = 0.8372, .center_z = 0.181, .faces = &.{.{ 252, 334 }} },
        },
    },
    .{
        .faces = 834,
        .seats = &.{ // f488
            .{ .sill = 0.7695, .center_z = 0.091, .faces = &.{.{ 602, 630 }} },
            .{ .sill = 0.7695, .center_z = 0.091, .faces = &.{.{ 632, 660 }} },
        },
    },
    .{
        .faces = 692,
        .seats = &.{ // veneno
            .{ .sill = 0.6898, .center_z = 0.197, .faces = &.{.{ 199, 256 }} },
            .{ .sill = 0.6898, .center_z = 0.196, .faces = &.{.{ 305, 362 }} },
        },
    },
    .{
        .faces = 381,
        .seats = &.{ // zonda
            .{ .sill = 0.7589, .center_z = 0.254, .faces = &.{.{ 240, 300 }} },
            .{ .sill = 0.7589, .center_z = 0.254, .faces = &.{.{ 180, 240 }} },
        },
    },
    .{
        .faces = 862,
        .seats = &.{ // p918
            .{ .sill = 0.7443, .center_z = 0.033, .faces = &.{.{ 282, 324 }} },
            .{ .sill = 0.7443, .center_z = 0.033, .faces = &.{.{ 24, 66 }} },
        },
    },
    .{
        .faces = 4436,
        .seats = &.{ // chiron
            .{ .sill = 0.8830, .center_z = 0.187, .faces = &.{.{ 82, 140 }} },
            .{ .sill = 0.8830, .center_z = 0.192, .faces = &.{.{ 24, 82 }} },
        },
    },
    .{
        .faces = 573,
        .seats = &.{ // huayra
            .{ .sill = 0.8105, .center_z = 0.204, .faces = &.{.{ 359, 393 }} },
            .{ .sill = 0.8105, .center_z = 0.204, .faces = &.{.{ 466, 500 }} },
        },
    },
    .{
        .faces = 1404,
        .seats = &.{ // veyron
            .{ .sill = 0.8058, .center_z = 0.054, .faces = &.{.{ 1357, 1378 }} },
            .{ .sill = 0.8058, .center_z = 0.054, .faces = &.{.{ 1383, 1404 }} },
        },
    },
    .{
        .faces = 1492,
        .seats = &.{ // Nevera
            .{ .sill = 0.8000, .center_z = -0.083, .faces = &.{.{ 1470, 1481 }} },
            .{ .sill = 0.8000, .center_z = -0.083, .faces = &.{.{ 1481, 1492 }} },
        },
    },
    .{
        .faces = 489,
        .seats = &.{ // cslhommage
            .{ .sill = 0.8246, .center_z = -0.221, .faces = &.{ .{ 299, 330 }, .{ 361, 400 } } },
            .{ .sill = 0.8246, .center_z = -0.221, .faces = &.{ .{ 260, 299 }, .{ 330, 361 } } },
        },
    },
    .{
        .faces = 432,
        .seats = &.{ // evox
            .{ .sill = 0.8579, .center_z = 0.065, .faces = &.{.{ 128, 145 }} },
            .{ .sill = 0.8579, .center_z = 0.066, .faces = &.{.{ 94, 111 }} },
            .{ .sill = 0.9211, .center_z = -0.965, .faces = &.{.{ 111, 128 }} },
            .{ .sill = 0.9211, .center_z = -0.965, .faces = &.{.{ 145, 162 }} },
        },
    },
    .{
        .faces = 216,
        .seats = &.{ // w1
            .{ .sill = 0.7652, .center_z = 0.242, .faces = &.{ .{ 78, 104 }, .{ 130, 147 } } },
            .{ .sill = 0.7630, .center_z = 0.241, .faces = &.{ .{ 147, 173 }, .{ 199, 216 } } },
        },
    },
    null, // The Venom F5 mesh already has both door windows rolled down.
    .{
        .faces = 104,
        .seats = &.{ // Carry
            .{ .sill = 1.0994, .center_z = 0.983, .faces = &.{.{ 24, 64 }} },
            .{ .sill = 1.0994, .center_z = 0.983, .faces = &.{.{ 64, 104 }} },
        },
    },
};

fn seatShape(kind: u8, seat: u8) ?Shape {
    if (kind >= glazing.len) return null;
    const spec = glazing[kind] orelse return null;
    if (seat >= spec.seats.len) return null;

    return spec.seats[seat];
}

pub fn centerZ(kind: u8, seat: u8) ?f32 {
    return (seatShape(kind, seat) orelse return null).center_z;
}

pub fn sillHeight(kind: u8, seat: u8) ?f32 {
    return (seatShape(kind, seat) orelse return null).sill;
}

pub const Opening = struct { seat: u8 = 0, amount: f32 = 0 };
const Indices = struct {
    id: c_uint = 0,
    faces: c_int = 0,

    fn upload(indices: []const u16) Indices {
        return .{ .id = rlgl.rlLoadVertexBufferElement(indices.ptr, @intCast(indices.len * 2), false), .faces = @intCast(indices.len / 3) };
    }
};
const Pane = struct { fixed: Indices = .{}, moving: Indices = .{}, sill: f32 = 0, edge: f32 = 0 };

pub const Windows = struct {
    panes: [4]Pane = @splat(.{}),

    pub fn init(kind: usize, model: rl.Model) Windows {
        var windows = Windows{};
        if (kind >= glazing.len or model.meshCount != 1) return windows;
        const spec = glazing[kind] orelse return windows;
        const m = model.meshes[0];
        if (m.indices == null or m.vaoId == 0 or m.triangleCount != spec.faces) return windows;

        const scratch = std.heap.page_allocator.alloc(u16, spec.faces * 3) catch return windows;
        defer std.heap.page_allocator.free(scratch);
        _ = rlgl.rlEnableVertexArray(m.vaoId);
        defer {
            rlgl.rlEnableVertexBufferElement(m.vboId[rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES]);
            rlgl.rlDisableVertexArray();
        }

        for (spec.seats, 0..) |shape, seat| {
            var fixed: usize = 0;
            var moving: usize = scratch.len;
            for (0..spec.faces) |face| {
                const pane = for (shape.faces) |range| {
                    if (face >= range[0] and face < range[1]) break true;
                } else false;
                const offset = if (pane) at: {
                    moving -= 3;
                    break :at moving;
                } else at: {
                    fixed += 3;
                    break :at fixed - 3;
                };
                @memcpy(scratch[offset..][0..3], m.indices[face * 3 ..][0..3]);
            }
            var edge: f32 = 0;
            if (m.vertices != null) {
                for (scratch[moving..]) |i| {
                    const vertex = m.vertices[@as(usize, i) * 3 ..][0..3];
                    if (@abs(vertex[1] - shape.sill) < 0.09) edge = @max(edge, @abs(vertex[0]));
                }
            }
            windows.panes[seat] = .{ .fixed = Indices.upload(scratch[0..fixed]), .moving = Indices.upload(scratch[moving..]), .sill = shape.sill, .edge = edge };
        }
        return windows;
    }

    pub fn deinit(w: Windows) void {
        for (w.panes) |pane| {
            if (pane.fixed.id != 0) rlgl.rlUnloadVertexBuffer(pane.fixed.id);
            if (pane.moving.id != 0) rlgl.rlUnloadVertexBuffer(pane.moving.id);
        }
    }

    pub fn sillEdge(w: Windows, seat: u8) ?f32 {
        if (seat >= w.panes.len or w.panes[seat].edge <= 0) return null;

        return w.panes[seat].edge;
    }

    pub fn draw(w: *const Windows, r: *gfx.Renderer, glass: rl.Model, transform: rl.Matrix, opening: Opening) void {
        const seat = opening.seat % 4;
        const pane = if (w.panes[seat].moving.id != 0) w.panes[seat] else w.panes[seat % 2];
        if (opening.amount <= 0.001 or pane.moving.id == 0 or pane.fixed.id == 0) return r.drawCarGlass(glass, transform);

        var model = glass;
        var m = model.meshes[0];
        model.meshes = @ptrCast(&m);
        const original = m.vboId[rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES];
        defer bind(m.vaoId, original);

        bind(m.vaoId, pane.fixed.id);
        m.triangleCount = pane.fixed.faces;
        r.drawCarGlass(model, transform);

        const t = @min(opening.amount * 2.0, 1);
        const down = t * t * (3 - 2 * t);
        if (down >= 0.9999) return;
        var lowered = transform;
        lowered.m12 += transform.m4 * pane.sill * down;
        lowered.m13 += transform.m5 * pane.sill * down;
        lowered.m14 += transform.m6 * pane.sill * down;
        lowered.m4 *= 1 - down;
        lowered.m5 *= 1 - down;
        lowered.m6 *= 1 - down;

        bind(m.vaoId, pane.moving.id);
        m.triangleCount = pane.moving.faces;
        r.drawCarGlass(model, lowered);
    }

    fn bind(vao: c_uint, buffer: c_uint) void {
        _ = rlgl.rlEnableVertexArray(vao);
        rlgl.rlEnableVertexBufferElement(buffer);
        rlgl.rlDisableVertexArray();
    }
};
