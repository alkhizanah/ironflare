# Game feel: viewmodel motion, reloads and gun size

Everything that makes the first-person gun move lives in three small files:

| File | What it does |
| --- | --- |
| `src/client/feel.zig` | Walk bob, look sway, strafe tilt, sprint pose, jump and landing, breathing, camera dip and head bob. One `Tuning` struct holds every number. |
| `src/client/reload.zig` | Reload and bolt-cycle animations as small keyframe tables, one per weapon kind. |
| `src/client/gunmag.zig` | Finds the magazine inside a gun model at load time so the first-person reload can move it. |

`render.zig` applies the results (`gunPose`, `moved`, `drawViewGun`, `reloadItems`), and `game.zig` calls `g.feel.update(...)` once per frame from `Game.update`.

## Rules

- **Visual only.** Nothing here touches `Game.view()`, so shots, tracers and aim assist use the same eye and direction as before. The camera dip and head bob are applied in `render.camera`, after the aim has been taken.
- **Frame-rate independent.** Smoothing uses `1 - exp(-dt * rate)`, and springs (`feel.Spring`) are stepped in fixed 1/240 s slices, so 30, 60 and 120 FPS look the same.
- **Aiming stays steady.** Every offset is multiplied by `calm = 1 - (1 - ads_keep) * ads`. At full ADS only 4% of the motion is left, and sprinting is off.
- **Cheap.** A few springs and sin/cos per frame, no allocations. Reload parts reuse meshes already on the GPU.

## How the motion is built

`feel.gun(state, g.bob)` returns an `Offset`:

| Field | Space | Meaning |
| --- | --- | --- |
| `x`, `y`, `z` | view | slide right, up and forward (metres) |
| `pitch`, `yaw`, `roll` | around the eye | turn the whole viewmodel like a second, lagging camera |
| `cant`, `tip`, `rise` | around the gun's grip | roll, yaw and pitch of the gun itself |

`render.moved` applies them in that order: the gun turns around its grip, then around the eye, then slides.

- **Walk bob:** a figure 8. `x = cos(phase)` and `y = -cos(2 * phase)`, so the gun dips at each footstep and swings side to side once per two steps. `phase` is `g.bob`, which also drives footsteps in `audio.zig` (one step every pi), so sound and bob stay in sync. Sprinting multiplies the bob by `sprint_bob`.
- **Look sway:** the turn speed (rad/s) times `sway_gain`, clamped to `sway_max`, is the target for an under-damped spring (`sway_hz`, `sway_damping`). The gun lags behind fast turns and settles with barely any overshoot. This is the main weight cue.
- **Strafe tilt:** sideways speed rolls the gun toward the move (`strafe_roll`) and slides it the other way (`strafe_shift`).
- **Sprint pose:** blended in by speed above walk speed, only when moving forward on the ground and not aiming. The gun drops, moves toward the centre and cants (`sprint_*`). Firing blends it out (`sprint_out_rate`, about 190 ms) into the aimed hip pose and holds it off for the recoil hold plus `sprint_fire_hold`; it comes back at `sprint_rate` after the last shot.
- **Jump and landing:** in the air the gun lags vertical speed (`air_lag`). On landing the `lift` spring gets a downward kick sized by fall speed (`land_dip` per m/s, capped at `land_max`), and the camera gets a smaller dip (`camera_land`, capped at `camera_land_max`).
- **Breathing:** a slow sine on height and pitch while standing still.
- **Head bob:** off by default (Settings, Gameplay, "Head bob"). When on, the camera moves up and down by `head_bob_up` with a tiny roll. The landing dip is always on.

## Tuning

All values are in `feel.Tuning`. Distances are metres, angles radians, frequencies Hz.

| Name | Value | Effect |
| --- | --- | --- |
| `bob_side` / `bob_up` | 0.009 / 0.005 | walk bob size |
| `bob_roll` / `bob_yaw` | 0.015 / 0.006 | walk bob rotation |
| `sprint_bob` | 4 | bob multiplier at full sprint |
| `sway_gain` / `sway_max` | 0.03 / 0.07 | lag per rad/s of turning, and its limit |
| `sway_hz` / `sway_damping` | 3.2 / 0.72 | sway spring: lower damping, more overshoot |
| `strafe_roll` / `strafe_shift` | 0.075 / 0.014 | strafe tilt |
| `sprint_drop` / `sprint_in` | 0.045 / 0.03 | sprint pose slide |
| `sprint_pitch` / `sprint_tip` / `sprint_cant` | -0.05 / 0.6 / 0.4 | sprint pose turn |
| `sprint_rate` / `sprint_out_rate` / `sprint_fire_hold` | 13 / 16 / 0.15 | blend in, blend out on fire, extra seconds held after the last shot |
| `air_lag` / `air_max` | 0.0045 / 0.03 | gun lag in the air |
| `land_dip` / `land_max` | 0.006 / 0.06 | gun dip per m/s of fall |
| `camera_land` / `camera_land_max` | 0.003 / 0.035 | camera dip per m/s of fall |
| `head_bob_up` / `head_bob_roll` | 0.012 / 0.0035 | head bob when the setting is on |
| `breath_up` / `breath_pitch` / `breath_rate` | 0.0022 / 0.004 / 1.7 | idle breathing |
| `ads_keep` | 0.04 | share of motion left while aiming |

To try values quickly, edit the defaults and rebuild; nothing else needs to change.

## Reloads

`reload.zig` holds one keyframe table per kind. Each `Key` has a time `t` (0 to 1 across the reload), a gun `Offset`, an `item` position (gun space: x right, y up, -z toward the muzzle) and `hand` (0 = off-hand away, 1 = on the item). `reload.play` blends neighbouring keys with smoothstep.

| Kind | Used for | What happens |
| --- | --- | --- |
| `mag` | rifles, SMGs, DMRs, LMGs, snipers, box-mag shotguns | gun tilts toward the camera, the off-hand pulls the mag down and away, brings it back, slaps it in. From empty, a charging pull follows (`charge`). |
| `pistol` | pistols | the same mag swap, then a slide release kick from empty (`slide`). |
| `shells` | tube shotguns | the gun rolls the loading port up, the hand pushes one shell per missing round (up to 4), then a pump. |
| `rocket` | Boomer | the tube swings its muzzle up and in, the left hand comes up from below the screen and brings the gun's own `Warhead` part up from below, lines it up in front of the muzzle, slides it in (`rocket_in` at 0.5) and seats it with a jolt (`rocket_seat` at 0.73), then drops out of view before the tube swings back down. Played with `reload.flow`, a Hermite spline through the keys, so it never stops dead between keys. |
| `bolt` | snipers with `interval >= 0.8` | after each shot the hand works the bolt while `cooldown` runs. |
| `simple` | anything else | a plain dip. |

Timing comes from the real reload: `feel.State` records `reloading` when a reload starts, so rarity speed-ups stay in sync.

Reload sounds follow the same phase. `audio.reloadCues` lists, per kind, the point in the reload (0 to 1) where each sound plays: mag out, mag in and slap for `mag`; mag out, mag in and slide release from empty for `pistol`; one shell per missing round, then the pump, for `shells`; slide in and seat for `rocket`; bolt open and close for `bolt`. If you move a key in a table here, move its cue in `audio.zig` too.

To add a kind, write a table, add it to `Kind`, `kind()` and `sample()`, and give it an anchor in `render.reloadAnchor` (where the item sits on the gun).

## Launcher (Boomer)

- **Hold:** `render.restPose` holds launchers on the shoulder like Call of Duty's RPG-7 with their own `launcher_*` values: the tube is large at the lower right, muzzle tipped down so the warhead sits low, and no hands or arms show at idle, fire, aim, sprint or switch. `DF_LLIFT`, `DF_LSIDE`, `DF_LYAW`, `DF_LPITCH` and `DF_LREACH` override them for tests.
- **Hands:** only the reload shows a hand. `vmArms` draws one left hand that comes up from the bottom left with the rocket (`rocketGrab`), holds it behind the warhead while it slides in, and leaves before the tube swings back.
- **Fire:** `feel.State.fire` kicks two springs (`kick_back`, `kick_rise`, `kick_hz`, `kick_damping`), so the tube jumps back and up and settles with one small overshoot, and dips the camera (`camera_kick`). The linear `a.kick` used by other guns is off for launchers. The muzzle flash sits at the tube mouth and is 1.6 times a rifle's.
- **Rocket:** leaves at `rocket_exit` (35%) of `spec.speed` (125 m/s), the motor lights after `rocket_ignite` (0.06 s) and accelerates at `rocket_thrust` up to full speed, with `rocket_drop` (1.6 m/s²) of gravity. Remote rockets use the same `rocketMotor`, so everyone sees the same flight. The projectile is drawn as the gun's `Warhead` part plus a small motor and fins, spinning, and starts at the viewmodel muzzle (`Projectile.lag`, blended out over `rocket_settle`) while the hit test still starts at the eye.
- **Smoke:** `Game.backblast` spawns pooled puffs behind the shooter, to the sides and a few at the muzzle; it runs for local, remote and bot rockets. Each rocket drops a trail segment every 1/40 s into `Game.trails` (256 slots, 1.9 s life) that widens, rises and fades; `fx.trail` draws each as a camera-facing ribbon plus one soft sprite. Explosions add falling debris (`fx.debris`).
- **Cost:** two fixed pools (`puffs` 128, `trails` 256), no allocation, everything drawn as quads in the existing fx batch with the soft texture.

### Magazine split

`gunmag.split` runs once per gun at load, before CPU vertex data is dropped. It reads the GLB's JSON and marks every mesh whose material, node or mesh name contains `clip`, `magazine`, `magbox` or `cartridge`. The marked meshes become `Art.mag.part`, the rest `Art.mag.frame`; both share the original GPU meshes, so no memory is added. Only the first-person view uses them. Third-person guns still draw the merged `Art.bare`.

Guns made of one mesh (Nine, Longshot and others) have no `mag`; their reload moves the gun and the hand without a separate magazine. Naming the magazine part `Clip` or `Magazine` in Blender is enough to make a new gun's mag move.

## Gun size

All guns are scaled at load in `gunart.targetLength` by class, so every weapon of a class has the same overall length (the model's long axis is fitted to `targetLength * 0.85`). The soldier is 1.80 m tall (`soldier.glb` is 1.90 m at scale 0.95).

| Class | Before | After | Real-world reference |
| --- | --- | --- | --- |
| pistol | 0.20 m | 0.20 m | 0.19 to 0.20 m |
| SMG | 0.39 m | 0.58 m | 0.55 to 0.70 m |
| rifle | 0.61 m | 0.88 m | 0.85 to 1.00 m |
| DMR | 0.68 m | 0.95 m | 1.0 m |
| sniper | 0.83 m | 1.11 m | 1.1 to 1.2 m |
| shotgun | 0.66 m | 0.94 m | 0.95 to 1.05 m |
| LMG / special / launcher | 0.70 m | 0.98 m | 0.95 to 1.05 m |

Dropped and thrown guns are drawn at 0.7 of their scale (pistols and blades at 1), so they look as large on the ground as before.

Third-person guns are held by the grip: `soldier.zig` places the gun so that the grip point (`render.gripDepth`, 30% of the length from the stock, 25% for pistols) sits in the hand. Before, the stock end sat 12 cm in front of the hand, so the whole gun floated ahead of the soldier.

### First-person framing

The viewmodel has its own 54 degree projection (`gfx.viewmodelProjection`), widened on screens narrower than 16:9 so phones and monitors frame the gun the same. Placement is in `render.zig`:

| Variable | Value | Meaning |
| --- | --- | --- |
| `vm_reach` | -0.12 | long guns sit 12 cm closer, so the stock leaves the frame |
| `vm_down` | -0.015 | long guns sit 1.5 cm higher, so the hand on the grip shows |
| `yaw_side` | 0.26 | the gun points in toward the centre |
| `pistol_reach` | 0.1 | pistols sit a little further out |

The target is a rifle entering from the lower-right corner, the barrel reaching toward the centre (about 40 to 45% of the screen width), the sight just below and right of the crosshair. The `DF_VMREACH`, `DF_VMDOWN`, `DF_VMYAW` and `DF_PREACH` environment variables override these for quick tests.

### Hands

Hands are pose-baked models, `characters/vmhand_<pose>.glb`, one per grip shape. `tools/blender/characters/vmhandposes.py` places each palm against a proxy of the held part and closes every finger until it touches.

| Pose | Used for |
| --- | --- |
| `grip_r`, `grip_low_r` | right hand on a rifle or launcher grip |
| `pistol_r`, `cup_l` | two-hand pistol hold |
| `guard_l`, `guard_liner` | support hand, thumb forward, on a wide or slim handguard (`Hold.slim`) |
| `vgrip_l` | support hand on a vertical grip or magwell |
| `mag_l` | off-hand on a magazine |
| `fist_r` | blades |

`vmhands.binds` holds each pose's wrist, forearm and seam direction from the same recipe, so re-exporting a pose means updating its row. The author's forearm direction should match the one the arm solver reaches in game, or the cuff stretches. Shoulders and elbows are `neutral`, `brace` and `tucked` in `render.viewHandWithStance`.

## Controls

Input mode is one of touch, keyboard and mouse, or pad. The last used input wins, and a pad connecting forces pad mode (checked every frame over pads 0 to 3). Only the active mode's hints are drawn: in pad mode no key caps, in keyboard mode no pad glyphs, in touch mode neither. The touch controls are hidden in pad mode, including the vehicle and passenger layouts, and return when the pad disconnects or the screen is touched. `DF_FAKEPAD=on[,off]` (Android: `setprop debug.df.fakepad on[,off]`, or `off`) simulates a pad connecting at `on` seconds and leaving at `off`. Detection lives in `src/client/pads.zig`. On Android it asks `InputDevice` four times a second, because raylib only reports a pad after its first input and never reports it leaving.

| Action | Keyboard and mouse | Pad |
| --- | --- | --- |
| Move, look | WASD, mouse | LS, RS |
| Jump, wall jump | Space | A |
| Hold a wall | keep holding Space against it | keep holding A |
| Crouch, slide out of a sprint | Ctrl (hold) | B (press again to stand) |
| Fire | LMB | RT |
| Aim | RMB | LT |
| Reload | R | X (tap) |
| Pick up, use | E | X (hold) |
| Grenade | G | RB |
| Weapon next, previous | wheel, 1-4 | D-pad right, left |
| Last weapon | Q | LB |
| Knife | 5 | D-pad up |
| Throw gun | T | D-pad down |
| Sprint, steady | Shift | L3 |
| Enter, exit vehicle or jet | F | Y |
| Seat switch | Ctrl 1-4 | R3 |
| Gas, brake (car) | W, S | RT, LT |
| Handbrake | Space | A |
| Boost | Shift | B, L3 |
| Horn | H | D-pad down |
| Camera | C | D-pad up |
| Reset vehicle | R | Hold Y |
| Scoreboard | Tab | Back |
| Pause, menu | Esc | Start |
| Settings (pause screen) | Tab | Y |
| Loadout (L also works in play) | L | LB on the pause or title screen |
| Main menu, exit game (pause screen) | M, F10 | RB, X |
| Fire, aim in a driven vehicle or jet | LMB, RMB | RB, LB |
| Menus: choose, select, back, tabs | arrows, Enter, Esc, Q and E | D-pad or LS, A, B, LB and RB |

There is no chat or emote in the game. On touch, the button below Jump crouches and slides; while flying it is Descend.

## On-foot movement

All of it runs in `movement.step` (`src/shared/movement.zig`) at 60 steps a second, and only when `Input.agile` is set. The client sets it for the local player outside badminton. Bots leave it off, so they walk and jump as before. The client owns its position. `InFlag.low` and `InFlag.slide` tell the server the pose, which sets the eye, the aim point for bots and the hit spheres other players see (protocol 33).

| Move | Rule |
| --- | --- |
| Crouch | 3 m/s, body 1.25 m, eye 1.08 m, stays down until there is headroom for 1.7 m |
| Slide | Crouch at 6.6 m/s or more (or land crouched at that speed). Adds 3 m/s up to 11, loses 6.5 m/s each second, ends under 3.8. Downhill pulls it up to 13. The boost rests for 2 s, a slide inside that time gets none |
| Slide jump | Keeps the slide speed, which fades by about a third each second in the air |
| Tired jumps | Launch speed 100, 88, 78, then 70 percent, back to full after 0.35 s on the ground |
| Jump buffer | A press up to 0.1 s before landing counts. Late jumps off a ledge keep their 0.1 s |
| Wall jump | A fresh press within 0.3 m of a wall: 7.2 m/s up, 5.2 m/s off it. Two per airtime, never from a wall facing the same way as the last one |
| Air strafe | Turning while strafing above running speed gains speed up to 10.5 m/s |
| Wall hold | Holding Jump while falling and pushing into a wall slips at 0.5 m/s for up to 0.9 s, once per airtime |

### Ziplines (design only, not built)

- Data: each map lists `Zipline{ from, to, sag }`, both ends at least 2.4 m above the ground with a clear standing spot under them. Keep the list outside the files in `tools/lighting.py` keys if possible, and have a map test sweep the player body along each line against the solids.
- State: `Player.zip: ?struct { line: u8, t: f32, dir: i8 }`. `movement.step` handles it before jetpack and air movement. The position comes from the line and `t` alone, so it is the same on every machine.
- Getting on: Use within 1.6 m of the line. The direction is the end nearest the view. Speed eases from the entry speed to 12 m/s over 0.4 s.
- Getting off: Jump leaves with the line speed plus a normal jump, Crouch drops, the end stops the ride 0.8 m short. The same line cannot be caught again for 0.6 s.
- Fighting: weapons work with hip spread, aiming is allowed for pistols and SMGs, reloading works. The standing hit spheres hang 2 m under the line.
- Network: one more pose bit plus the line number in the input. The server checks that the sent position lies within 1 m of that line.
- Bots: add both ends as one-way links in `nav.zig` with their travel time, after human testing.
- Look: one cable and two posts per line, a loop sound from a real recording, no camera shake.
