# Racing mode design

Update: all race maps (Club Circuit, Sunline Speedway, Frostline Pass, Mesa Run, Canopy Loop) are removed. The road generators in tools/tracks stay for new tracks, and the sections below that name those maps are history.

Status: Stage 0 approved, including the requirement that Racing always offers every car independently of Combat map vehicle lists. Stages 1 and 2 are built (rules and bots on Highway and T6). Updated with the user's later request: bikes with melee combat, and car drivers who lean out and shoot.

## Scope

Racing is a local, offline mode with one player and 10 car bots. It uses the existing vehicle physics, car assets, input handling and menu theme. Combat remains the current game, with every existing map, including Highway, still listed only as Combat.

The first release has one new Racing map, working name Club Circuit (T6). The name contains no real place name or sponsor branding and can be changed before the map is approved.

Racing does not include:

- Walking, vehicle exit or seat switching
- Combat pickups or explosions (race combat has its own road weapons, see `bike-combat.md`)
- Aircraft
- Combat bots (walkers) or combat scoring
- Online play or network protocol changes
- Qualifying, upgrades, rubber-banding or a Low quality mode

## Race combat

Added after Stage 0 at the user's request. Owned by the combat agent; the race rules provide the hooks.

- **Bikes** race alongside cars and fight with melee (a swing at a rider or car beside them).
- **Car drivers shoot while leaning out.** While leaning out the car only accelerates and brakes; steering input is ignored until the driver sits back.
- **Health and crashes.** Hits and heavy impacts lower health. At zero the racer crashes: `race.State.crash(slot)` starts a `respawn_time` (2.5 s) knock-out, `canDrive(slot)` is false during it, and the racer respawns at its last valid gate pose with laps and the next gate kept. The race clock keeps running. `crashed(slot)` and `Racer.crashes` feed the HUD and results.
- Bots and the player use the same hooks; respawn never advances progress.

## Player flow

### Offline

```text
Play
  -> Choose a mode: Combat or Racing
  -> Combat: existing difficulty screen -> Combat map list -> current match
  -> Racing: Racing map list -> race setup -> countdown -> race -> results
```

Race setup follows map selection so the selected route can show its lap information. It contains:

- A vehicle picker populated from every `vehicle.specs` car (and, with race combat, every bike), independently of the selected map
- A paged or grid-based list of themed car-name cards, with the selected car's details below the grid
- Laps: 1, 3 or 5, defaulting to 3
- Bot difficulty: Easy, Normal or Hard, defaulting to Normal
- Start race and Back

Racing difficulty is separate from Combat difficulty. Choosing one never changes the other.

### Online

The existing Online flow remains Combat-only and unchanged. Racing is not advertised as online, and selecting Racing never calls `net.create`, `net.join` or the server room code.

### Map ownership

Add a local mode field to each map definition, defaulting to Combat. The map selector receives the chosen mode and filters before laying out its cards. This avoids placeholder cards and keeps keyboard and gamepad navigation inside the visible list.

Append `.t6` after `.scifi` in the shared map enum, preserving every existing numeric map ID. Its definition remains `.ready = false` until its stage passes. The final Racing list contains only this map.

## Menu presentation

Use the existing night backdrop, cream cards, heavy uppercase headings, muted notes, rounded corners, reveal motion and coral/teal selection treatment. The two mode cards use the existing two-card layout in `lobby.cards`, with Combat using the crosshair icon and Racing using the flag icon. They are a separate step before the map grid, not small tabs squeezed into it.

Small landscape layout, including 1600x720:

```text
CHOOSE A MODE

+-----------------------------+   +-----------------------------+
|                             |   |                             |
|          CROSSHAIR          |   |             FLAG            |
|                             |   |                             |
|           COMBAT            |   |            RACING           |
|     The current game        |   |      You against 10 bots    |
+-----------------------------+   +-----------------------------+

ARROWS Choose    ENTER Select    ESC Back
```

Only the active input family appears in the footer: keyboard keys, gamepad glyphs or touch labels. Touch targets retain the existing physical-size scaling and safe-area insets.

The car picker uses the same card language, not a second visual theme. Car choices filter out every `.bike` entry rather than relying on asset names. Every Racing race, including the Highway development route, offers every current car kind. Racing never reads a Combat map's vehicle list; Combat maps may now contain bikes only. The picker shows no speed or acceleration figures because every racer shares one handling profile, and does not load a second set of vehicle art merely for a menu preview.

## Race rules

### Shared handling

Every car and bike races on one profile, `vehicle.racing_handling` in `src/shared/vehicle.zig`; only collision size follows the model. A vehicle uses it while `Vehicle.racing` is set (race start and race resets). Combat maps keep the per-vehicle figures.

| Value | Setting |
| --- | --- |
| Top speed, acceleration, brake | 34 m/s, 15 m/s², 15 m/s²; boost comes from the nitro tiers |
| Steering | input is a share of the tightest turn the speed allows (`yawLimit`), up to 115% of lateral grip 1.05 g (gravity 22) |
| Stability | the nose is pulled toward the travel direction when sliding without the handbrake |
| Handbrake drift | holds 20° of slip, steer into it up to 32°, counter-steer down to 9°; 3 m/s² plus slide scrub 0.35 m/s² per m/s |
| Cornering past the grip limit | up to 6 m/s², from 95% to 115% of lateral grip |
| Off road | top speed x0.6, slowing at 12 m/s² |
| Walls | glancing hits keep the tangential speed, lose 1.2% per m/s of impact (max 35%) once and turn the car along the wall; bikes fall above 25 m/s into a wall; a pinned car is eased free after 0.5 s |
| Landing | a crooked landing (not a stunt) turns the nose 75% toward travel |
| Collision mass, curb climb | equal, 0.36 m |
| Bike lean | into the turn, up to 0.59 rad (34°), 0.2 rad at low speed, eased at 2.2 rad/s |

Player input is shaped per device in `src/shared/steering.zig`; bots feed the sim directly.

| Device | Curve | Rise at top speed | Return | Wall assist |
| --- | --- | --- | --- | --- |
| Keyboard | linear | 0.29 s | 0.13 s | 0.75 |
| Gamepad stick (deadzone and curve from the Sticks settings) | power 1.2 | 0.1 s | 0.07 s | 0.5 |
| Touch | power 1.35 | 0.17 s | 0.09 s | 0.9 |

Wall assist steers away from a barrier the vehicle is about to reach. The chase camera follows heading blended 60% toward travel, looks slightly into turns and recentres 0.7 s after the last look input. `DF_LAB=1 zig test src/shared/handlinglab.zig -lc` prints the handling measurements and casual-driver laps.

Hits scrub speed by the same rules for everyone and bikes still fall. `zig build test-net` checks that all vehicles lap T6 within 1.5% with the same driver, and that a casual keyboard driver laps it without spinning, falling or resetting.

### Grid and countdown

- Exactly 11 cars spawn in a fixed two-column, six-row staggered grid.
- Racer array slots are independent of `Vehicle.kind`, so duplicate car models are valid. Vehicle-art loading marks every active racer's `kind`, rather than assuming the array index is the model kind.
- The player starts in the rear slot so position changes and overtaking matter. Restart uses the same grid.
- Bots use existing cars and the same `vehicle.Input` and `vehicle.step` path as the player.
- All grid poses are checked against the smoothed ground and collision barriers during map building.
- Countdown is 3, 2, 1, GO. Camera switching and pausing work; steering, throttle, brake, handbrake, boost and reset cannot move a car before GO.
- The race clock starts at GO. There is no false-start penalty because inputs are locked.

### Race state

The session states are Grid, Countdown, Running, Finished and Results. Offline pause freezes vehicle simulation, bot planning, countdowns and all race clocks. This needs an explicit Racing simulation gate because the current main loop continues fixed steps while its ordinary pause overlay is open. Results get a separate UI branch rather than reusing the paused flag. Android focus loss enters the same race-pause path.

Each racer stores:

```text
vehicle and controller state
completed laps
next ordered checkpoint
last valid reset pose
current lap start, last lap and best lap
total finish time
validated race progress
wrong-way and recovery timers
finishing order
```

### Ordered checkpoints and laps

Each map supplies a closed centreline, ordered checkpoint gates and a start/finish gate. A gate has a position, forward direction and width covering the legal road.

- Crossing is tested against the segment from the previous physics position to the new position, not only distance to a point, so fast cars cannot skip a gate between ticks.
- A crossing counts only in the gate's forward direction, inside its width and only when it is the racer's next required gate.
- Start/finish increments a lap only after every other gate has been crossed in order during that lap.
- Reverse crossings, shortcuts, resets and repeated overlap with a gate cannot award progress.
- HUD lap is `completed laps + 1`, capped at the configured total.

### Live position

Validated race progress is the completed lap distance plus progress through the currently legal route section. Projection within that section is clamped at its next unchecked gate. Leaving the route therefore cannot move a racer ahead in the standings.

Position is sorted by finished order first, then validated progress. Ties use the fixed racer slot for deterministic results. Display position as `N / 11` and update it after physics, not from Euclidean distance to the next checkpoint.

### Timing

- Current lap, last lap, best lap and total race time use the fixed simulation clock.
- Pause and countdown do not count toward lap time.
- Reset and recovery do not stop the clock.
- Lap times are recorded only on valid laps.
- Finished racers keep their exact finish time and order.

### Wrong way

Wrong way requires both meaningful reverse motion along the route tangent and a speed above a small threshold for about 1.25 seconds. The warning clears shortly after forward motion resumes. Spins, standing still and a single reversed steering frame do not flash the warning.

### Reset to track

Reset restores the last valid reset pose, normally the most recently crossed checkpoint. Before the first checkpoint it uses the player's grid pose. A reset:

- Preserves completed laps and the next required checkpoint
- Cannot advance race progress
- Places the car on the smoothed road, aligned with the route
- Clears linear, lateral, vertical and angular velocity
- Leaves the race clock running
- Has a short cooldown and a brief control lock to prevent reset hopping

Reset poses are hand-checked for clearance from walls and other grid traffic. Bots follow the same progress rules when recovering.

### Finish, results and restart

The player's position and total time lock at valid completion of the final lap. Results open immediately. Bots that already finished show their times; bots still racing show `RACING` and may complete while the results remain open. The player's official result cannot change after finishing.

The results table has position, racer, best lap and total time or current status. The player row uses the existing selection accent. Actions are:

- Restart: same map, car, laps and difficulty, with no asset reload
- Change car: race setup for the same map
- Map select: the Racing map list

Restart clears all vehicles, controllers, checkpoints, timers, wrong-way state, recovery state and deterministic random state. Pause also offers Restart without requiring the player to finish.

## Controls and cameras

Racing retains the current driving feel, including analog steering, brake-to-reverse, handbrake and nitro. Bots obey the same physics limits. Combat camera behaviour remains unchanged.

| Action | Keyboard and mouse | Gamepad | Touch |
|---|---|---|---|
| Steer | A / D | Left stick | Left stick horizontally |
| Accelerate | W | RT | Gas pedal |
| Brake / reverse | S | LT | Brake pedal |
| Handbrake | Space | A | Handbrake button |
| Nitro (tap; double tap) | Shift | B or L3 | Boost button |
| 360 spin (on the ground) | X | X (bikes: X when no rival is within 6.5 m, otherwise X stays the left strike) | 360 button |
| Chase / driver camera | C | D-pad up | Camera button |
| Reset to track | R | Hold Y | Always-visible reset button |
| Pause | Esc | Start | Pause button |
| Horn | H | D-pad down | Horn button |

Fire, aim, reload, enter/exit, seat switching, weapon slots and pickups have no Racing action. Their touch controls are not drawn. Gamepad Y is reset, never vehicle exit.

The existing last-used-input logic chooses hint glyphs. Connecting a pad switches to pad hints and hides touch controls; touching the screen restores touch hints and controls. No keyboard or pad glyphs appear in touch-only hints.

### Chase camera

Reuse the current speed-sensitive chase distance, smoothing, collision shortening and speed FOV. Camera obstruction tests must use spatial queries and coarse scan collision, never iterate all scan chunks or triangles.

### Driver camera

Racing's second camera is anchored at the existing driver seat position plus an eye offset, not on the roof. It follows the car's body basis, supports the existing look and recentring behaviour, and hides the local player's rider and first-person weapon art. Near clipping and car interior visibility are checked in driver-camera screenshots for every available car shape.

## Nitro, tricks, ramps and wrecks

Added after the stages above at the user's request, modelled on Asphalt 9 as a study reference only.
Art and sounds are the game's own. Rules live in `src/shared/rush.zig` and `src/shared/ramps.zig` and
run inside the fixed simulation step for every vehicle, player and bot alike. Effects live in
`src/client/nitrofx.zig` (world), `src/client/nitroview.zig` (HUD) and `src/client/nitro.zig` (events,
camera, sound and input).

### Nitro

Boost is a tap, not a hold. It runs until the bar is empty or the driver brakes. Two taps within
0.32 s are a double tap, also while yellow or blue is already burning. Every key press is queued, so
a tap shorter than a simulation step is not lost. The numbers are the
same for every car and bike.

| State | How | Top speed | Extra acceleration | A full bar lasts |
| --- | --- | --- | --- | --- |
| Yellow | one tap | x1.22 | x1.0 | 6.0 s |
| Blue (perfect) | tap again while the bar is inside the blue marker | x1.33 | x1.5 | 4.6 s |
| Orange | double tap (0.32 s) with at least 20% | x1.43 | x2.0 | 3.2 s |
| Shockwave | double tap with a full bar | x1.56 | x3.0 | 3.4 s |

The gauge flashes on every tap and blinks red when a tap does nothing (braking or empty). The marker sits 13% to 28% below the fill at the moment of the first tap, so it is reached about 0.8 s
later and stays open for 0.9 s. A shockwave cannot be braked off in its first 1.2 s.

The bar starts at 45%. It fills from drifting (+14% per second), air time (+12% per second), each
barrel turn (+10%), a flat spin (+6%), a near miss (+7%), a knockdown (+28%), a bottle (+30%) and,
after 1.5 s without nitro, slowly by itself (+2.2% per second). A respawn or reset keeps the fill the
racer had, and gives 2 s of protection.

Bottles stand in pairs about every 125 m, away from ramps, and return 7 s after being taken.

### Knockdowns

A hit counts when the bodies are within 0.3 m of each other.

| Attacker | Knocks down |
| --- | --- |
| Shockwave | any rival without a shockwave |
| 360 spin | any rival without a shockwave |
| Blue or orange nitro, closing at 3.5 m/s or more | rivals not spinning or in shockwave |
| Yellow or no nitro | nobody |

A shockwave, a knocked rival and the 2 s after a respawn are immune to knockdowns and race combat damage. A wrecked
racer goes through `race.State.crash`, so it respawns at its last gate after `respawn_time`. Cars and
bikes break apart; a bike rider is also thrown. Wrecked vehicles do not collide.

A shockwave never wrecks anyone. `rush.Field.knock` knocks the rival aside instead: it is stunned for
`knock_time` (1.1 s, no input, no nitro, no knockdown power), loses 38% of its speed, is pushed 7.5 m/s
sideways away from the attacker and makes one visual flat spin (a bike falls and its rider is thrown,
then both recover on their own). It never crashes, respawns, loses hull or counts as a kill; it gets
`knock_guard` (2.6 s) of protection. The attacker still gets the knockdown, +28% nitro and the
KNOCKDOWN callout; the victim sees KNOCKED. The event is `.knock`, drawn as a pink spark burst
without debris. The test "a shockwave knocks a rival aside and never wrecks it" in `rush.zig` covers it.

### 360 spin and air roll

Cars and bikes. On a bike gamepad X is also the left strike: with a rival within 6.5 m it strikes,
otherwise it spins and the strike is dropped. The keyboard X key and the touch 360 button always spin.
Spins and barrel rolls block new combat moves until they end, and a rider who is holding or held
cannot start a spin. On the ground above 9 m/s, X turns the vehicle one full turn over
about 0.6 s while it keeps its line; it can be used again after 2.2 s. Steering picks the direction.
X does nothing in the air: barrel rolls are automatic and come only from the tilt at take-off (see
Ramps). The spin and roll are visual rotations about the body centre, so the car cannot land off its
wheels.

### Ramps

`ramps.zig` places them by distance along the route and lateral offset: three on T6 (290 m, 654 m,
774 m). Every spot passes `src/shared/rampsim.zig`,
which `zig build test-net` runs as an optimised build: a car and a bike hit each ramp at 14, 28, 44 and 54 m/s from
five approach angles and must take off, fly and land with no height snap, sideways jump, sinking,
landing off the road, wall hit, fall, reset, bounce or unfinished roll. A second sweep checks that
only barrel ramps roll, in whole, evenly paced turns that end before a level touchdown. The same file runs full nitro races
and fails if any vehicle drops below the ground. To add a ramp, add a spot and run that test.

- Every jump is plain ballistics. At the lip (`rush.launch`) the vehicle keeps the vertical speed
  it already has from driving up the deck, `vy = v * slope`, where `slope` is the height the deck
  gains over its last metre under the two wheel lines (`rush.climbRates`, about 0.29 on a straight
  ramp). The height in the launch step continues the climb exactly, so there is no pop. In the air
  gravity is the game's normal 22 m/s2, horizontal speed is not touched, and the nose follows the
  flight path (pitch eases to 0.8 x the path angle). Air time and distance grow with speed: on a
  straight ramp about 0.7 s and 12 m at 100 km/h, 0.9 s and 23 m at 150, 1.15 s and 44 m at 220,
  1.5 s and 77 m at 300 (speedometer km/h).
- A deck point is accepted as ground when the deck 2 m behind it is within the step-up height of
  the vehicle (`ramps.height`), so fast vehicles ride the deck instead of dropping their front
  contacts and lagging below it.
- Straight ramps (`kind = .jump`) never roll. A vehicle that leaves one tilted (one side on the
  deck) levels out at a constant rate before touchdown. Terrain hops (crests, kerbs, impacts) never
  start a roll either; their tilt eases out in the air.
- Only curved ramps (`kind = .barrel`) roll. The deck is twisted (`twist`, one side rises 1.8 times
  the centre, the other 0.2 times), so a vehicle driving up it banks (`rush.tip`). At the lip
  `rush.rollPlan` picks the number of whole turns from the predicted air time: the roll runs
  about the length axis at one constant rate from the lip and ends `roll_tail` (0.22 s) before
  touchdown, never faster than one turn in `roll_turn` (0.6 s), at most `roll_cap` (3) turns. Short
  flights give none (the bank levels out instead), a centred car gets one turn from about
  150 km/h and two near 300 km/h. The direction follows the tilt. If the landing comes earlier than
  predicted the rate rises just enough to finish; a touchdown that is still rolled completes the
  last part on the ground.
- Near the foot of a ramp a vehicle that is roughly lined up is steered onto it, unless the driver
  holds a clear steering angle.
- The sides are walls: touching the high part of a ramp from the side slides the vehicle along it.
- For the first 0.12 s the vehicle takes the ramp's heading, then it follows the road's curve ahead
  at its current offset (`rush.follow`), so it never flies straight over the outside barrier.
- In the air the chase camera moves in to 84% of its distance and follows the car's height with a
  lag, so the car rises in frame and the camera catches up, as in Asphalt. Boost widens the field
  of view and pulls the camera in so the car stays large in the lower centre.
- Barriers do not stop a vehicle more than 1.2 m up.
- Landing keeps the speed. The wheels take the ground pitch at once and the body dips on a nearly
  critically damped spring (dip scales with the sink speed, no rebound). For 0.9 s after it, an
  untouched wheel is steered back along the road.
- Bikes follow the same rules as cars: level jumps off straight ramps, the physical barrel roll off
  curved ones, the rider stays seated and rolls with the bike, and they do not fall on landing.
- Bots press the 360 only after the first 10 s of a race, and decide once per check rather than
  once per nearby rival, so a packed start grid does not knock itself over.
- A landing outside the road, behind a barrier or far below it resets the racer to the last gate.
- Ramps stand out from a distance with two light pillars and arrows above the deck.

### Bots

Bots use `rush.Field.botInput`. Easy only taps yellow. Normal also double taps, sometimes holds for
a shockwave and tries the blue marker. Hard does these more often and spins next to
rivals. All bots let go before corners using the route speed plan. Most steer for a ramp that is
close to their line.

### Controls

| Action | Keyboard | Gamepad | Touch |
| --- | --- | --- | --- |
| Nitro | tap Shift (bikes also double tap W) | tap B or L3 (bikes L3 or double tap RT) | boost button |
| Shockwave / orange | tap twice | tap twice | tap twice |
| Perfect nitro | tap again in the blue marker | same | same |
| 360 spin (on the ground) | X | X (bikes: X when no rival is within 6.5 m, otherwise X stays the left strike) | 360 button |
| Cancel nitro | brake | brake | brake pedal |

### Test hooks

Desktop environment variables, all off by default:

| Variable | Effect |
| --- | --- |
| `DF_NITRO` | scripts the player: `b<t>` tap, `d<t>` double tap, `x<t>` spin or roll, `f<t>` full bar, `h<t>` 60% bar, `p<t>@distance@lateral@speed` places the player (`q`, `r` place bots 10 and 9), `n<t>@fill` sets the bar, t in race seconds |
| `DF_RUSHLOG` | prints every event and a line per racer once a second |
| `DF_NITRO_REC` | directory for raw frames between race seconds `DF_NITRO_FROM` and `DF_NITRO_TO`, then exits |
| `DF_SHOCKS` (Android `debug.df.shocks 1`) | the player and three bots fire a shockwave every 6 s |
| `DF_NONITROFX` (Android `debug.df.nitrofx 0`) | no ramps, bottles or nitro effects, for same-build comparisons |
| `DF_NITROSKIP` (Android `debug.df.nitroskip`) | bitmask that turns parts off for bisecting: 1 body wrap, 2 flames and arcs, 4 shockwave light streaks, 8 road trails, 16 sparks, smoke and bursts, 32 ramps, 64 gauge and screen streaks, 128 bottles, 256 wreck pieces, 512 blasts, 1024 smoke puffs, 2048 embers, 4096 bursts, 8192 screen pass, 16384 screen smear, 32768 sun flare, 65536 map grade, 131072 shockwave grade, white wash and colour split, 262144 shockwave dome, 524288 halftone dots, 1048576 shockwave wake lines, 2097152 shockwave sky rays, 4194304 smoke at rivals, 8388608 (unused since round 5, the plumes are always the thin version), 16777216 shockwave dome refraction, 33554432 (unused, dome-base smoke removed), 67108864 (unused since round 5, the broad rear glow is gone), 134217728 third blur tap on the shockwave screen cells (all of them since round 4; the blur direction, strength and tint are now computed per fragment from uniforms, with per-pixel jitter, no vertex grid), 268435456 shockwave radial streak blur, 536870912 (unused, separate startup mist removed), 1073741824 smoke wake behind nearby rivals during the shockwave |

Shockwave round 5 (exhaust and camera):

- The shockwave exhaust is drawn only by `beams()` in `nitrofx.zig`: per outlet one soft violet tail and one white core, both as small glow sprites along a short line, plus two thin streak ribbons. Sizes are fractions of the car width: tail 0.44 to 0.32, core 0.22 to 0.13, length 0.7 to 1.15 car widths growing with speed and shrinking as the bar empties. Colour runs white, lilac, violet. `flames()` draws nothing for the shockwave tier, and the ground wash, the 5 m pool and the tail halo are removed, so the two plumes stay separate and the bumper and road stay visible.
- The shockwave exhaust is pink, not white: body (255,104,208) fading to violet (226,84,255) at the tip, a small pale-pink hot core (255,176,232) in the first 30 percent only, a faint wider pink edge; every layer's alpha is capped so the stacked sprites stay under 2 percent fully clipped pixels. The wake lines around the car are shorter (8 to 13 m), softer (alpha falls to 0 at the end, no white inner line) and the car shell line wobble is a smooth sine instead of a noise texture tap. The screen pass computes its streak coordinates (t0, t1, pv) in the vertex shader again (round 4 computed them per fragment, which cost about 1.5 FPS on the A21s through dependent texture reads); the edge cast is weaker (0.09, 0.06, 0.12) and the road gets a lilac lift.
- Shockwave round 8: `bumper()` in `nitrofx.zig` draws a soft pink glow band across the whole rear bumper (slightly above the pipes, brighter at both tail ends) with a glow between the plume roots. Plume and band colours keep green low so the additive stack stays pale pink and never clips to white, also over the yellow paint. The screen pass grade turns the top of the frame violet-blue and the edges (by the edge weight) pink-lilac from luminance, holding until about 2.6 s. The car outline is a 0.034 m pink core with a 0.11 m shoulder.
- The shockwave camera keeps follow distance 0.86 and FOV -8, with `nitro.raise` at 0.3 m (was 0.6), measured against Asphalt on the Sunline straight (spec `p0.1@700@0@36,f1.5,d2.0`).


## Bot drivers

### Baked route data

Maps supply `api.Route` (`src/shared/maps/api.zig`): a closed centreline of samples `{x, z, left, right}` evenly spaced by `spacing`, sample 0 on the start line, optional gate sample indices and 11 grid slots `{x, z, yaw}`. `src/shared/race_route.zig` bakes it at race start (Highway's development route is generated from its rectangle). Each baked sample contains:

```text
position and tangent
left and right legal road limits
cumulative distance and nearest checkpoint
curvature and grade
base target speed
recommended lateral offset
```

A separate spatial index finds nearby route samples during initial projection and recovery. During normal driving, projection searches only a small window around the bot's previous sample. No bot searches the full route or all map geometry each frame.

Corner speeds come from curvature, actual map and surface grip, and surface grade. A backwards braking pass limits each target so the car can slow before the next corner. Steering limits come from the shared racing profile used by `vehicle.step`. No physics boost is granted to bots.

### Driving controller

At every fixed vehicle tick, each bot:

1. Updates its local route projection.
2. Reads a speed-dependent pure-pursuit target ahead.
3. Converts target heading and cross-track error into steering.
4. Compares current speed with corner and traffic limits to produce throttle or brake.
5. Uses handbrake only for tight, low-speed corners and boost only on sufficiently clear straights.
6. Calls the same `vehicle.step` used by the player.

Steering and pedal smoothing use fixed-timestep response rates. Bots do not set positions, yaw, speed or route progress directly except during the same controlled reset available for recovery.

### Traffic, overtaking and pile-ups

Nearby cars come from the shared spatial grid, with race progress used to distinguish a car ahead from one on another lap or route section.

- A time-to-collision check brakes for a rapidly closing car even when no overtake is planned.
- At a staggered planning rate, the bot scores centre, left and right lateral offsets within the measured road limits.
- Candidate offsets reject static barriers, insufficient road width, oncoming route space and occupied nearby space.
- A chosen overtake is held with hysteresis for a short period so the bot does not weave between lanes.
- A stationary or slow cluster triggers early braking, then a measured offset only if a clear path exists.
- Emergency collision avoidance always overrides the preferred racing line.

The existing car-car collision solver remains active, but Racing disables combat damage, wreck and explosion effects.

### Stuck recovery

Recovery escalates only when route progress and speed show that a bot is genuinely stuck:

1. Briefly brake, then reverse with opposite steering while the nearby path is clear.
2. Try a small route-aligned lateral offset and rejoin the racing line.
3. If still stuck after a longer timeout, reset to the last valid checkpoint pose with zero speed and a short control lock.

Recovery never crosses an unchecked gate, advances a lap or teleports a bot forward. Off-route projection uses the route spatial index rather than scanning every sample.

### Difficulty

| Level | Driving behaviour |
|---|---|
| Easy | Lower corner-speed scale, earlier braking, larger traffic margins, slower planning reactions and no boost |
| Normal | Full basic racing line with a conservative grip margin, normal overtaking and limited boost on clear straights |
| Hard | Tighter grip margin, later but still safe braking, faster traffic decisions and full legal boost use |

Small per-bot pace and offset differences are seeded at race start so the field does not form an identical train. Difficulty never adds horsepower, grip, hidden teleport progress or player-dependent rubber-banding. All three levels complete the same route and checkpoint validation as the player.

### CPU budget and scheduling

The hard budget is under 1.0 ms per frame on the Samsung A21s for all 10 bots together. The `race bots` timer wraps route following, traffic planning, recovery and each bot's `vehicle.step`, so work cannot be hidden by moving it into physics.

- Fixed arrays hold 11 racers and 10 controllers; there are no frame-loop allocations.
- Simple steering and pedal control runs at the fixed vehicle tick.
- More expensive overtake and recovery planning is staggered across bots and frames.
- Neighbor and obstacle queries use the shared grid with bounded query areas.
- Route projection is incremental and bounded.
- No text formatting, rendering, asset lookup or shader work occurs in bot updates.
- Frame stats report mean, p95 and maximum aggregate bot time, alongside total frame CPU.
- Instrument both one fixed tick and the whole rendered frame, including multiple catch-up ticks, so a slow frame cannot multiply the budget invisibly.

If the budget fails, profiling identifies the largest cost before changes. Physics and AI numbers are both reported, and reduced visual quality is not an acceptable fix. Existing vehicle hot spots such as placement scans are included in that profile rather than attributed to the new controller by assumption.

## Implementation boundaries

Proposed ownership:

- `src/shared/race.zig`: fixed-capacity race data, gate crossing, validated progress, timing and pure rule tests
- `src/client/race.zig`: local session lifecycle, spawning, input gating, reset, finish and restart
- `src/shared/race_route.zig`: baked route, projection and gates
- `src/shared/racebot.zig`: route controllers and traffic planning (shared so headless soak tests run in `zig build test-net`)
- `src/client/lobby.zig`: mode cards and race setup, returning an explicit local selection instead of only a map
- `src/client/mapselect.zig`: mode-filtered map collection and the existing preview layout
- `src/client/driving.zig`: reusable controlled-car stepping and Racing guards around exit, damage and Combat-only systems
- `src/client/touch.zig`: car-only Racing layout with reset and camera, without weapon or exit controls
- `src/client/hud.zig` and the render entry point: race HUD and results without Combat HUD work
- `src/shared/maps/api.zig` and `registry.zig`: mode and generated route metadata
- `src/shared/terrain.zig`: appended map tags and sampled smoothed height support

The existing server room bots are Combat walkers and are not reused. Racing bots live in the offline client. `src/server/room.zig`, packet layouts, snapshots and network messages are unchanged.

Racing suppresses the offline Combat wave lifecycle, walker movement, targeting, shooting, pickups and run-over logic. Its ten seated visual riders may use the existing bot pool and seated-rider renderer, but are not marked network-remote as a shortcut. Aircraft parking and aircraft art loading are skipped even on Highway.

Combat should see no new per-entity loops. Shared driving and rendering branches check the session mode and otherwise retain their current path. Highway's development route is test data only; its map definition remains Combat and it never appears in the Racing map list.

## Race HUD and results

### HUD

The HUD keeps the centre and driving sightline clear. Position and lap are the strongest persistent elements. Timing uses fixed-width columns so digits do not shift adjacent content.

```text
LAP 2 / 3       CURRENT 00:34.120       TOTAL 01:12.483       POS 4 / 11

                         Next checkpoint world marker

                    WRONG WAY, only when active

LAST 00:38.363  BEST 00:37.982                         142 km/h
C Camera   R Reset to track
```

On touch, the lower corners carry the existing steering, pedals, boost, handbrake, horn, camera and reset controls. The HUD avoids their measured rectangles and safe insets. Countdown replaces the centre marker with large 3, 2, 1, GO text. A finish banner is brief and does not delay results.

### Results

```text
RACE FINISHED                                      4 / 11

POS  RACER              BEST LAP        TOTAL / STATUS
 1   Bot 3              00:36.812       01:51.204
 2   Bot 8              00:37.104       01:52.118
 3   Bot 1              00:37.440       01:53.026
 4   YOU                00:37.982       01:54.407
 ... seven more compact rows ...
11   Bot 6              00:39.121       RACING

RESTART             CHANGE CAR             MAP SELECT
```

Eleven compact rows fit within the existing body area at 1600x720 without scrolling. Row height and font scale still follow `theme.view`; results actions keep touch-sized targets.

## Scanned map plan

The supplied measurements are estimates until verified in the map stages. No lap length is claimed as final here.

| Working map | Source | Starting facts to verify | Route plan |
|---|---|---|---|

Each map credits its author, source URL, CC-BY license URL and a summary of modifications in packaged map credits and the project credits. Real place names and sponsor logos are not retained in game.

### Shared preparation pipeline

1. Normalize the scene transform, coordinate system and metre scale. Verify scale against road widths and measured bounds, then compute centreline lap length and report it.
2. Inspect the whole scan, not only the racing line. Remove every baked vehicle and person, and remove or cover sponsor marks. Verify with top, roadside and driver-height views.
3. Split retained geometry into fixed spatial chunks with explicit bounds. Empty source regions and discarded scan edges do not consume runtime geometry or textures.
4. Sample the cleaned scan into a smoothed height field along the road corridor. Physics and visual terrain use the same sampled field triangulation; raw photogrammetry bumps never drive the car.
5. Generate a road-distance field for paved grip and route queries. These generated shared data are available without client-only GLB assets, so a future server could load identical rules.
6. Where the scan road is blurry at driver height, add the game's painted asphalt and kerb materials to the smoothed road surface rather than adding shader detail.
7. Add collision barriers wherever a car could leave the legal scan, plus a cheap backdrop and terrain skirts that hide cut edges.
8. Generate the 11-car grid, ordered gates, reset poses, route samples, checkpoint visuals and a 480x240 map preview.
9. Rebuild PVS after final collision and scan occluders are in place. Include scan content in visibility invalidation so stale tables cannot silently cull new chunks incorrectly.

T6 is completed and passes the A21s target.

### Chunk rendering and LOD

The existing terrain and prop code provides culling patterns, but the scans need a scan-specific importer and renderer rather than one giant prop.

- Produce roughly 100%, 35% and 12% LODs per chunk before build-time glTF quantization.
- Use meshoptimizer attribute-aware simplification with UV weight 10 to 100, normals and shared chunk-border locks. Never use `-sa` or Blender Decimate on the textured scans.
- Record geometric error and bounds in a manifest. Select LOD by on-screen size with hysteresis and preload every level during map load.
- Apply distance reach, `gfx.sphereVisible` and useful PVS rejection.
- Merge compatible geometry and materials offline into a few opaque draws. Draw opaque chunks roughly front-to-back with the no-discard `lit_open` path, then cutout and sky.
- Upload static mesh data once during map load and drop CPU copies after bounds are computed. No lazy GPU upload or mesh simplification occurs during a race, and there is no `rl.DrawMeshInstanced` path for scan chunks.
- The current `gfx.uploadStatic` only uploads instance transforms, so it is not treated as a mesh uploader. Add or reuse a real static mesh upload path; use `Renderer.drawStaticRange` only where its existing range contract fits.
- Fit static shadow bounds to the active track rather than the current origin-centred 170 m span.

### Texture and memory plan

Do not keep the source 8192 images as four full resident textures. Crop unused source areas, retile by spatial chunk and choose per-chunk resolution from measured driver-seat readability. Share or deduplicate textures between LODs.

Android textures use ETC2 with full mip chains through the existing `etc` runtime. Generate LODs before quantization and ETC packaging, add track assets explicitly to `build.zig`, and keep desktop source textures out of Android. Far chunks use smaller image data or appropriate preloaded mips without first-use uploads.

The memory report includes texture GL memory, meshes, shared height/route data and existing car assets. The whole game must remain below 300 MB PSS, not only the new map allocation.

## Performance checklist

This is the required pre-implementation checklist for Racing and the scanned maps.

1. **Scaling:** Bot work is fixed at 10 controllers with bounded route windows and grid queries. Vehicle work is 11 cars, not all parked world vehicles. No car loops over world pieces, placements, route nodes or scan chunks. HUD work is constant per visible racer row.
2. **Visibility:** Every scan chunk has distance and frustum rejection, conservative PVS where useful, and screen-size LOD with hysteresis. Cars retain distance LOD, with LOD0 only for the nearest four.
3. **GPU residency:** Chunks, LODs, textures and route visuals upload during map load. Static CPU mesh copies are released after bounds are computed. Nothing is re-uploaded per frame.
4. **Draw calls:** Offline material merging produces a small number of draws per visible chunk group. Compatible visible ranges merge without per-frame instanced VBO creation. Draw counts are reported before and after each optimization.
5. **Shader cost:** Scan opaques use existing no-discard lighting. No extra texture taps, procedural noise, reflections, alpha LOD fades or post effects are added. Alpha cutout and sky remain after opaque geometry.
6. **CPU animation:** No skinned scan geometry or CPU skinning is introduced. Cars use the existing rigid vehicle rendering and LOD path.
7. **Allocation and lookups:** Race updates use fixed arrays and stack buffers. No frame-loop allocations, uncached shader-location lookups, lazy path formatting or asset searches are allowed.
8. **Memory:** Chunk textures are cropped, tiled, mipmapped and ETC2 on Android. Geometry and texture residency are deduplicated across LODs where possible. Total Android PSS stays below 300 MB.
9. **Android:** All additions build for GLES 3 and are included in APK packaging. Touch layout respects physical sizing and safe insets. No per-frame cursor toggles are introduced. Benchmarks use the native 1600x720 A21s display.
10. **Measurement:** Highway and Suburb are measured before shared-engine changes and after them. Every performance change has a same-session before/after table on the A21s. Linux, Windows, Android and `test-net` pass before each stage report.

## Acceptance and measurement

### Required A21s race result

Test with the player and all 10 bots actively racing at 1600x720, with `debug.df` properties empty before benchmarking.

| Metric | Required result |
|---|---|
| Average frame rate | 60 FPS |
| 1% low | 50 FPS or higher |
| Aggregate bot update time | Under 1.0 ms per frame |
| Visible scan triangles | About 150k or fewer |
| Total Android PSS | Under 300 MB |
| Load time | Close to Highway, with both numbers reported |
| Combat regression | Highway and Suburb do not get slower |

Use `tools/phonelock.sh` for every phone command. Compare first and sustained runs to expose thermal throttling. Do not use desktop FPS as evidence.

Report every performance change in this form:

| Change | Map | Before FPS / 1% low | After FPS / 1% low | Bot ms before / after | Triangles before / after | Draws before / after | PSS before / after | Load before / after |
|---|---|---|---|---|---|---|---|---|

No Low mode, hardcoded resolution cap, real-time reflections, new post effects, dithered LOD transition or visual downgrade is permitted.

### Functional tests

- Mode filtering lists all current maps only in Combat and only T6 in Racing when ready.
- Highway never appears in Racing, including development runs.
- Car setup excludes every bike and aircraft, offers all car kinds on every Racing route, and never reads a Combat map's vehicle list.
- Exactly 11 cars occupy valid grid poses and remain locked until GO.
- High-speed gate crossings count once; skipped, reverse and repeated gates do not count.
- A lap requires every ordered gate; final crossing locks time and position.
- Shortcut attempts cannot improve validated position.
- Wrong-way hysteresis handles spins and genuine reverse driving correctly.
- Reset preserves legal progress and cannot become a faster route.
- Pause freezes all simulation and race clocks.
- Restart reproduces a clean grid and clears every timer and controller.
- Keyboard, gamepad and touch produce equivalent driving controls and matching hints.
- Racing never spawns walkers, weapons, pickups, bikes or jets, and never exits the car.
- Bots complete repeated races at all difficulties without route shortcuts or unrecoverable pile-ups.
- Combat controls, damage, camera and online behavior remain unchanged.

Desktop screenshot runs use `tools/gamelock.sh`, the requested `DF_TEST` environment and `nice -n 19`. Save shots in `~/.cache/df-patches/race/shots/`, inspect the actual images and report their paths. Before every stage report, run `zig build test-net` and build Linux, Windows and Android with isolated output prefixes.

## Delivery gates

1. **Stage 1:** Development-flagged mode cards, car-only setup and complete race rules on Highway. The direct Highway race test requires `DF_RACE_DEV=1`; Highway remains a Combat map and is not added to the Racing list. Capture mode, grid/countdown, HUD, wrong-way/reset and results shots.
2. **Stage 2:** Ten route-following bots, three difficulties, traffic behaviour and recovery. Add soak tests and the aggregate A21s bot timing, then capture race traffic shots.
3. **Stage 3:** T6 cleaned scan, smoothed driving field, route, barriers, preview and credits. Measure and optimize until the A21s target passes.
5. **Stage 5:** Final screenshots, before/after tables, cross-platform results, A21s metrics and an honest list of details that still look poor up close.

Stop after each gate for approval. Approval of this document authorizes Stage 1 only, not online racing or protocol changes.
