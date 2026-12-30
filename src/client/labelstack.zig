const rl = @import("raylib");
const shared = @import("shared");
const Vec3 = shared.math.Vec3;

// Test the actual target, never the elevated label anchor.
pub fn visible(eye: Vec3, at: Vec3) bool {
    const way = at.sub(eye);
    const d = way.length();
    if (d < 0.08) return true;
    return shared.movement.raycast(shared.world.pieces, eye, way.scale(1 / d), d - 0.06) == null;
}

// Reserve the actual displayed box. Earlier entries have priority, and a
// fourth row is the limit so a label never floats far away from its player.
pub const Stack = struct {
    taken: [shared.net.max_slots]rl.Rectangle = undefined,
    used: usize = 0,

    pub fn place(self: *Stack, base: rl.Rectangle, gap: f32, rows: usize) ?rl.Rectangle {
        if (self.used == self.taken.len) return null;
        var box = base;
        const top = @max(0, base.y - @as(f32, @floatFromInt(rows)) * (base.height + gap));
        while (box.y >= top) {
            const hit = for (self.taken[0..self.used]) |other| {
                if (box.x + box.width + gap <= other.x or other.x + other.width + gap <= box.x) continue;
                if (box.y + box.height + gap <= other.y or other.y + other.height + gap <= box.y) continue;
                break other;
            } else {
                self.taken[self.used] = box;
                self.used += 1;
                return box;
            };
            const next = @floor(hit.y - box.height - gap);
            if (next >= box.y) return null;
            box.y = next;
        }
        return null;
    }
};

test "labels clear their neighbours without unbounded stacks or offscreen placement" {
    const check = @import("std").testing;
    var stack: Stack = .{};
    const r: rl.Rectangle = .{ .x = 100, .y = 200, .width = 90, .height = 20 };
    for (0..4) |i| {
        const placed = stack.place(r, 4, 3).?;
        try check.expectEqual(@as(f32, @floatFromInt(200 - i * 24)), placed.y);
    }
    try check.expect(stack.place(r, 4, 3) == null);
    var side = r;
    side.x += 94;
    try check.expectEqual(r.y, stack.place(side, 4, 3).?.y);
    side.y = 10;
    try check.expectEqual(side.y, stack.place(side, 4, 3).?.y);
    try check.expect(stack.place(side, 4, 3) == null);
}
