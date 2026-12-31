// The ball owns one live path and one detached, fading path at a reversal.
// Keep the remainder of each distance step, including across rendered frames.
const std = @import("std");
const rl = @import("raylib");
const gl = @import("rlgl");
const gfx = @import("gfx.zig");
const Vec3 = @import("shared").math.Vec3;
const View = @import("fx.zig").View;
const style = @import("courtstyle.zig");
const cfg = style.trail;
const R = @import("courtball.zig").radius;
const capacity = 24;
const interval = 0.34 * R;
const Sample = struct { p: Vec3, at: f32 };
const Path = struct {
    samples: [capacity]Sample = undefined,
    next: usize = 0,
    count: usize = 0,
    head: Sample = undefined,
    remainder: f32 = 0,
    id: style.Id = .glacier,
    speed: f32 = 0,
    side: Vec3 = .{},

    fn push(self: *Path, s: Sample) void {
        self.samples[self.next] = s;
        self.next = (self.next + 1) % capacity;
        self.count = @min(capacity, self.count + 1);
    }
    fn sample(self: *Path, p: Vec3, now: f32, speed: f32) void {
        const endpoint = Sample{ .p = p, .at = now };
        if (self.count != 0) {
            const first = self.head;
            const dt = now - first.at;
            const dist = p.distance(first.p);
            if (dt >= 0 and dt < 0.25 and dist <= @min(8, 0.34 + @max(speed, self.speed) * dt * 1.65)) {
                if (dist < 0.00001) {
                    if (now - first.at > 0.05) self.speed = 0;
                    return;
                }
                // Skip samples that could never fit the tail after a frame stall.
                var along = interval - self.remainder;
                if (dist > interval * capacity) along += interval * @floor((dist - along) / interval - capacity + 1);
                while (along <= dist) : (along += interval) {
                    const t = along / dist;
                    self.push(.{ .p = first.p.lerp(p, t), .at = first.at + dt * t });
                }
                self.remainder = @mod(self.remainder + dist, interval);
                self.head = endpoint;
                self.speed = speed;
                return;
            }
        }
        self.* = .{ .head = endpoint, .id = self.id, .speed = speed };
        self.push(endpoint);
    }
};
var live: Path = .{};
var detached: Path = .{};
var released: f32 = -1;
pub fn reset() void {
    live = .{};
    detached = .{};
    released = -1;
}
pub fn endFlight(now: f32) void {
    if (live.count > 1) {
        detached = live;
        released = now;
    }
    live = .{};
}
pub fn start(at: Vec3, id: style.Id, now: f32) void {
    endFlight(now);
    live.id = id;
    live.sample(at, now, 0);
}
pub fn track(at: Vec3, id: style.Id, now: f32, speed: f32) void {
    if (live.id != id) live = .{ .id = id };
    live.sample(at, now, speed);
}

const vert =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\uniform mat4 mvp;
    \\out vec2 st;
    \\void main(){st=vertexTexCoord;gl_Position=mvp*vec4(vertexPosition,1.0);}
;
const frag =
    \\#version 330
    \\uniform sampler2D texture0;
    \\uniform vec4 dye;
    \\uniform float frame;
    \\in vec2 st;
    \\out vec4 finalColor;
    \\vec2 cell(float n){
    \\    vec2 origin=vec2(mod(n,4.0),floor(n*0.25))*0.25;
    \\    return origin+(vec2(0.5)+st*vec2(255.0,127.0))/vec2(1024.0,512.0);
    \\}
    \\void main(){
    \\    if(frame<0.0){
    \\        float d=length(st)*5.0;
    \\        float u=clamp((d-1.0)*0.25,0.0,1.0);
    \\        float h=texture(texture0,vec2((0.5+255.0*u)/256.0,0.5)).r;
    \\        finalColor=vec4(dye.rgb,dye.a*h);
    \\    }else{
    \\        float n=floor(frame);
    \\        float intensity=mix(texture(texture0,cell(n)).r,texture(texture0,cell(mod(n+1.0,16.0))).r,fract(frame));
    \\        finalColor=vec4(mix(dye.rgb,vec3(1.0),0.24*intensity*intensity),intensity*dye.a);
    \\    }
    \\}
;
var material: ?rl.Shader = null;
var sheet: [style.profiles.len]rl.Texture2D = undefined;
var strip: rl.Texture2D = undefined;
var dye_loc: c_int = -1;
var frame_loc: c_int = -1;
fn upload(bytes: []const u8) rl.Texture2D {
    const img = rl.LoadImageFromMemory(".png", bytes.ptr, @intCast(bytes.len));
    defer rl.UnloadImage(img);
    const tex = rl.LoadTextureFromImage(img);
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);
    return tex;
}
pub fn init() void {
    if (material != null) return;
    material = gfx.shader(vert, frag);
    dye_loc = rl.GetShaderLocation(material.?, "dye");
    frame_loc = rl.GetShaderLocation(material.?, "frame");
    for (style.profiles, &sheet) |p, *tex| tex.* = upload(p.silk);
    strip = upload(@embedFile("courtdata/halo.png"));
}
pub fn deinit() void {
    if (material) |shader| {
        rl.UnloadShader(shader);
        for (sheet) |tex| rl.UnloadTexture(tex);
        rl.UnloadTexture(strip);
    }
    material = null;
    reset();
}
fn begin(tex: rl.Texture2D, id: style.Id, alpha: f32, frame: f32) void {
    const rgb = style.rgb(id);
    const dye = [4]f32{ rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, alpha };
    rl.BeginShaderMode(material.?);
    rl.SetShaderValue(material.?, dye_loc, &dye, rl.SHADER_UNIFORM_VEC4);
    rl.SetShaderValue(material.?, frame_loc, &frame, rl.SHADER_UNIFORM_FLOAT);
    gl.rlSetTexture(tex.id);
    gl.rlBegin(gl.RL_QUADS);
    gl.rlColor4ub(255, 255, 255, 255);
}
fn end() void {
    gl.rlEnd();
    gl.rlSetTexture(0);
    rl.EndShaderMode();
}
fn vertex(p: Vec3, u: f32, v: f32) void {
    gl.rlTexCoord2f(u, v);
    gl.rlVertex3f(p.x, p.y, p.z);
}
pub fn halo(view: View, pos: Vec3, id: style.Id, scale: f32, power: f32) void {
    const radius = 5 * R * scale;
    if (material == null or !gfx.sphereVisible(pos, radius) or view.eye.distance(pos) < R) return;
    const x = view.right.scale(radius);
    const y = view.up.scale(radius);
    begin(strip, id, power * style.profile(id).glow, -1);
    vertex(pos.sub(x).sub(y), -1, -1);
    vertex(pos.add(x).sub(y), 1, -1);
    vertex(pos.add(x).add(y), 1, 1);
    vertex(pos.sub(x).add(y), -1, 1);
    end();
}

fn draw(p: *Path, v: View, now: f32, opacity: f32) void {
    if (p.count < 2 or p.speed < 0.6 or opacity <= 0 or !gfx.sphereVisible(p.head.p, R * 9)) return;
    const gap = cfg.gap * R;
    const length = cfg.length * R * @min(1, p.speed / 6);
    if (p.remainder + @as(f32, @floatFromInt(p.count - 1)) * interval <= gap) return;
    var prev = p.head.p;
    var side = p.side;
    var dist: f32 = 0;
    var last: Vec3 = undefined;
    var off: Vec3 = undefined;
    var u: f32 = 0;
    var started = false;
    for (0..p.count) |i| {
        const s = p.samples[(p.next + capacity - 1 - i) % capacity];
        if (p.head.at - s.at > 0.20) break;
        const diff = s.p.sub(prev);
        const len = diff.length();
        if (len < 0.00001) continue;
        const far = dist + len;
        if (far > gap) {
            const axis = diff.scale(1 / len);
            var right = axis.cross(v.eye.sub(prev).normalize());
            if (right.dot(right) < 0.001) right = if (side.dot(side) > 0.5) side else v.right;
            right = right.normalize();
            if (right.dot(side) < 0) right = right.scale(-1);
            if (!started) {
                side = if (side.dot(side) > 0.5) side.lerp(right, 0.72).normalize() else right;
                p.side = side;
                off = side.scale(cfg.half_width * R);
                last = prev.add(axis.scale(@max(0, gap - dist)));
                begin(sheet[@backingInt(p.id)], p.id, opacity * @min(1, p.speed / 5) * (0.94 + @min(0.32, p.speed * 0.011)), @mod(now, cfg.loop) * (16.0 / cfg.loop));
                started = true;
            }
            side = side.lerp(right, 0.55).normalize();
            const next = side.scale(cfg.half_width * R);
            const pt = prev.add(axis.scale(@min(len, gap + length - dist)));
            const end_u = @min(1, (far - gap) / length);
            vertex(last.sub(off), u, 0);
            vertex(last.add(off), u, 1);
            vertex(pt.add(next), end_u, 1);
            vertex(pt.sub(next), end_u, 0);
            last = pt;
            off = next;
            u = end_u;
            if (far >= gap + length) break;
        }
        dist = far;
        prev = s.p;
    }
    if (started) end();
}
pub fn trails(v: View, now: f32, power: f32) void {
    if (material == null) return;
    const fade = 1 - (now - released) / cfg.fade;
    if (fade > 0 and fade <= 1) draw(&detached, v, now, power * fade * fade);
    draw(&live, v, now, power);
}
test "distance sampling spans dropped frames and cuts corrections" {
    var p = Path{};
    p.sample(.{}, 0, 24);
    p.sample(.{ .x = 1.2 }, 0.05, 24);
    try std.testing.expectEqual(capacity, p.count);
    try std.testing.expectApproxEqAbs(@as(f32, 1.2 - interval), p.samples[(p.next + capacity - 2) % capacity].p.x + p.remainder, 0.00001);
    p.sample(.{ .x = 18 }, 0.06, 24);
    try std.testing.expectEqual(@as(usize, 1), p.count);
}
