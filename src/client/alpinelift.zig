// A span's authored uniform scale expresses the distance between pylons.
// Apply it longitudinally. The chairs, the sheaves and the cable gauge stay
// full size. This is done once per placement, before measuring visual bounds.
const rl = @import("raylib");
const std = @import("std");

const Span = struct { z: f32, lo: f32, hi: f32, chair: f32 };

const half_gauge = 1.82 * 1.3;

pub fn fit(file: []const u8, m: *rl.Matrix, painted: bool) void {
    // Painted chairs have a centered grip at local (-0.004, 3.746).
    // The original mesh already has a 0.466 m bend in the hanger.
    if (painted and std.mem.eql(u8, file, "alpine/chair.glb")) {
        const side = m.m12 + 18;
        if (@abs(@abs(side) - 1.9) > 0.01) return;
        m.m12 = -18 + std.math.copysign(@as(f32, half_gauge), side) + 0.004 * m.m0;
        m.m13 += 3.84 - 3.746;
        return;
    }

    if (!std.mem.eql(u8, file, "alpine/rope.glb") or @abs(m.m12 + 18) > 0.01) return;
    // World elevations drawn from Alpine's physical supports. End stations
    // have a pilot sheave at the bottom and a return fairlead at the top.
    const roller = 1.3 * 9.115;
    const base = 0.344585 + 10.08;
    const a = 0.163422 + roller;
    const b = 1.449454 + roller;
    const c = 3.106811 + roller;
    const d = 4.492760 + roller;
    const top = 5.387988 + 10.81;
    const spans = [_]Span{
        .{ .z = -3.5, .lo = base, .hi = a, .chair = 7.021407 },
        .{ .z = 10, .lo = a, .hi = b, .chair = 8.656439 },
        .{ .z = 26, .lo = b, .hi = c, .chair = 10.128132 },
        .{ .z = 42, .lo = c, .hi = d, .chair = 11.649786 },
        .{ .z = 54, .lo = d, .hi = top, .chair = 12.172598 },
    };
    for (spans) |span| {
        if (@abs(m.m14 - span.z) > 0.01) continue;
        const sign: f32 = if (m.m10 < 0) -1 else 1;
        const mean = (span.hi + span.lo) * 0.5;
        // winterfit.py exports a level parabolic span. The crown at each
        // endpoint is zero and the midpoint hangs 0.4 m below that datum.
        m.m0 = sign * (half_gauge / 1.799);
        m.m5 = (mean - (span.chair + 3.84)) / 0.4;
        m.m9 = sign * (span.hi - span.lo) / 12;
        m.m13 = mean;
        return;
    }
}
