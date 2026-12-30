const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const frame = @import("frame.zig");
const kit = @import("kit.zig");
const settings = @import("settings.zig");
const pads = @import("pads.zig");

pub const Picker = struct {
    choice: shared.environment.Id,

    pub var borrowed: ?shared.environment.Id = null;

    pub fn current() shared.environment.Id {
        return borrowed orelse shared.environment.Id.fromByte(settings.environment);
    }

    pub fn lend(p: Picker) void {
        borrowed = p.choice;
    }

    pub fn init() Picker {
        return .{ .choice = shared.environment.Id.fromByte(settings.environment) };
    }

    // Keep the edit local until the map is accepted. Back cancels it.
    pub fn accept(p: Picker) void {
        borrowed = null;

        if (settings.environment == @backingInt(p.choice)) return;
        settings.environment = @backingInt(p.choice);
        settings.save();
    }

    pub fn draw(p: *Picker, c: frame.Chrome) void {
        p.drawFor(c, null);
    }

    pub fn drawFor(p: *Picker, c: frame.Chrome, map: ?shared.terrain.Map) void {
        const v = theme.view();
        const s = c.s;
        const reveal = theme.reveal(0);
        const cy = c.middle() + reveal.dy;
        const h = @min(76 * s, @max(54 * s, if (v.touch) 9.2 * v.mm else 0));
        const width = 210 * s;
        const x = c.right() + (h - 46 * s) / 2 - 2 * h - width;
        const a = reveal.a;
        frame.text(theme.bold, "Environment", x - 178 * s, cy, 18 * s, 160 * s, theme.fade(kit.muted, a));

        var prev = rl.IsKeyPressed(rl.KEY_V);
        var next = rl.IsKeyPressed(rl.KEY_B);
        if (pads.find()) |id| {
            prev = prev or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_THUMB);
            next = next or rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_THUMB);
        }

        for (0..2) |i| {
            const left = x + if (i == 0) @as(f32, 0) else h + width;
            const r = rl.Rectangle{ .x = left, .y = cy - h / 2, .width = h, .height = h };
            const feel = theme.touched(theme.tag("environment", i), r, kit.hovering(r));
            if (feel.click or (if (i == 0) prev else next)) p.choice = p.choice.step(i == 1);
            frame.arrow(left + h / 2, cy, s * 1.22, i == 1, feel.lit > 0.15, a);
        }

        const label = rl.Rectangle{ .x = x + h, .y = cy - h / 2, .width = width, .height = h };
        const feel = theme.touched(theme.tag("environment", 2), label, kit.hovering(label));
        if (feel.click) p.choice = p.choice.step(true);
        const preset = if (map) |m| @import("gfx.zig").mapEnvironment(m, p.choice) else p.choice.definition();
        frame.centred(theme.bold, preset.label, label.x + width / 2, cy, 20 * s, width - 12 * s, theme.fade(if (feel.lit > 0.15) kit.cream else kit.mint, a));
    }
};
