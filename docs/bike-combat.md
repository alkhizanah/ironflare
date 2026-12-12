# Race combat

Racing mode only. Riders on two-wheelers fight with fists, kicks, headlocks, melee weapons and every
gun in `shared/weapons.zig`, in the style of Road Redemption and Road Rash. Car drivers lean out of
the side window and shoot the same guns.
Passengers keep their existing behaviour. Bikes and cars are both pickable in the race setup; bots
ride the same class as the player.

## Reference study

Clips of Road Redemption (PC, 2017), a Road Redemption gang leader fight and Road Rash (3DO) were
fetched with yt-dlp into `~/.cache/df-patches/race/refs/videos/` for study only. Frame sheets are in
`~/.cache/df-patches/race/refs/` (`sheet1.jpg`, `sheet2.jpg`, `swing1.jpg`). Nothing from them ships.

What the frames show:

- **Pack riding.** Fights happen with rivals 1 to 2 m to either side, nearly level with you.
  Bots steer in beside the player to start them; most hits land while both bikes run side by side
  at full speed.
- **Swing arcs.** The weapon rises over the outside shoulder (windup about a fifth of a second),
  sweeps flat and level to the side at rider chest height, then the arm returns to the bars.
  Heavy weapons (hammer, axe) wind up visibly longer. One hand stays on the bars throughout.
- **Side targeting is automatic.** A target name and health bar sit at the bottom centre for the
  nearest rival in reach; attacks go to that side. Steering towards a rival is how you choose.
- **Hit feedback.** Orange sparks and a short burst at the contact point, a floating damage
  number over the victim, the victim's bike wobbles and drifts sideways. No time freeze on normal
  hits; a short slow camera moment only on some knockouts.
- **Knock-off.** At zero health the rider is thrown off to the side of the hit and the bike
  slides away; the attacker gets a bonus banner. The victim respawns on the road a few seconds
  later.
- **HUD.** Player health top left, nitro under it, position large top right, weapon slots
  bottom right, rear-view mirror top centre, target bar bottom centre.
- **Weapons.** Bat, pipe, sword, axe, hammer, chain; you take a weapon from a rider you knock
  off. Guns exist but are rare and late; the car drive-by is our own extension.
- **Road Rash** has the same core: punch or club to the side you push, a kick that shoves the
  bike sideways, and a stolen club after a knock-off. Its timing is slower and arcade-stiff. Its HUD is only two bars at the bottom: your health on the
  left and the nearest rival's name and health on the right, which changes as riders come close.

## Move timing sheets

Read frame by frame from Road Redemption at 30 fps (clips in `~/.cache/df-patches/race/refs/videos/`
and `/home/siduck/ssd/battle/anim/ref/`, study only). Frames are at 30 fps.

| Move | Anticipation | Strike to contact | Follow-through | Recover | Body |
|---|---|---|---|---|---|
| One-hand swing | hand leaves bar, weapon overhead, 5 to 7 | 3 to 4 | weapon wraps across to low behind on the far side, 7 | back to the bars, 6 to 8 | twist away, then into the rider alongside; lean and bike roll toward it |
| Charged swing | same raise, held overhead while the button is down | 3 to 7 with a deeper cock | longer, lower behind, 8 | 10+ | bigger twist and roll |
| Kick | lean far away, knee chambers, 8 | 2 | leg held out, 3 | 5 to 8 | torso away from target, off hand out |
| Grab reach | open hand out, torso follows, 8 | contact at 8 | headlock | pull back to chest on a miss, 14 | |
| Hit taken | | | head snaps first, torso 2 to 3 frames later | 10 to 18 | bike wobbles |
| Knock-off | | | rider leaves sideways, arms and legs flail | | bike slides away |

Contact sheets showed no time freeze on normal hits, sparks at the contact point, a red screen
flash when the player is hit and a floating damage number.

## Animation

Clips are keyed in Blender (`tools/blender/anims/brawl_clips.py`) from the sheets above and exported
to `src/shared/brawlclips.zig`: per frame torso, head, striking hand and elbow, weapon direction,
other hand, kicking foot and knee, hip shift and bike roll, authored for a target on the left and
mirrored for the right. Rebuild with:

```
blender -b --factory-startup -P tools/blender/anims/brawl_clips.py
```

`client/brawlpose.zig` samples the clips, blends between moves, applies hit reactions, hit-stop,
trails, sparks and muzzle flashes; `client/ride.zig` solves them on the rider skeleton over the
seated pose, so a free hand stays on the bar and feet stay on the pegs. The rules read the contact
frame from the same table, so a hit lands on the frame that shows it.

Strikes, guns and the headlock steer the arm to the real rival every frame. In a headlock the
rival's torso is bent so the neck sits in the crook of the attacker's elbow.

## Mechanics

All rules run in `src/shared/brawl.zig` at the fixed simulation tick. They read only the 11
racer vehicles, the race state and one `Intent` per racer, use a seeded hash for spread, and write
only fighter state, vehicle motion during hits and holds, and a ring of events. The client reads
events for effects. No network protocol change; a server can run the same step later.

### Melee (bikes)

Contact is the frame the clip hits; the hit window stays open 0.067 s.

| Move | Contact (light / charged) | Length (light / charged) | Reach | Damage | Shove |
|---|---|---|---|---|---|
| Fists | 0.20 / 0.37 s | 0.53 / 0.83 s | 1.55 m | 9 | 1.2 m/s |
| Bat | 0.37 / 0.47 s | 0.87 / 1.13 s | 2.0 m | 17 | 2.0 |
| Chain | 0.43 / 0.57 s | 0.97 / 1.27 s | 2.45 m | 14 | 1.4 |
| Sword | 0.33 / 0.43 s | 0.83 / 1.20 s | 2.25 m | 21 | 1.6 |
| Axe | 0.47 / 0.60 s | 1.03 / 1.33 s | 1.95 m | 25 | 2.2 |
| Hammer | 0.50 / 0.67 s | 1.13 / 1.47 s | 1.85 m | 29 | 3.0 |
| Kick | 0.33 s | 0.73 s | 1.45 m | 6 | 5.5 |

- Holding attack stops the swing at the raised frame. After 0.25 s held it becomes a charged swing
  (damage x1.5, shove x1.35, wobble x1.4); it releases by itself after 1.5 s.
- The side is the rider's choice when a rival is on it, otherwise the side where a rival is.
- **Deflect** raises the arm toward the attacker for 0.6 s. A hit from that side between 0.05 and
  0.45 s is stopped, sparks, and the attacker recoils.
- A racer in a nitro shockwave or under its respawn guard takes no damage.
- Rider health is 100 and only melee takes it. Guns damage the vehicle instead (below). A hit
  wobbles the bike, flinches the rider and cancels a swing that is early in its windup. Heavy hits and kicks add a short hit-stop on screen only; the simulation never stops.

### Headlock

- The arm is solved from the rival's neck every frame: forearm across the front of the collar, elbow
  past the far side, hands of the held rider on the forearm from outside. `DF_BRAWL_CLEAR` logs the
  capsule clearance between the arm and the rival's head, collar and chest per frame.
- Grab reaches out; contact at 0.27 s within 1.5 m starts a hold of up to 2.2 s at 16 damage/s.
- Both bikes are drawn together to 0.76 m, speeds matched and held upright.
- Attack during the hold slams the rival's head down (18 damage). Grab or kick throws him away
  (14 damage, 7 m/s shove). At full time it ends in a throw.
- The held rider breaks free by pressing attack, deflect, kick or grab; each press adds 0.2, it
  fades at 0.22/s, and at 1 the attacker recoils.
- Any other hit on either rider, a hard wall or vehicle impact, or 2.3 m of separation ends it.
- The camera pushes in, a meter rises over the pair and strain sounds repeat.

### Inventory and switching

- Racers keep everything picked up. Bikes start with fists, one random melee and the Nine with 12
  spare. Cars start with the Nine, which never runs out.
- Four category slots, as in Road Redemption: blunt (bat, hammer), blade and chain (sword, axe,
  chain), guns, fists. A slot key selects it directly; the same key again steps to the next weapon
  owned in it. The wheel steps through everything on a bike and through the guns in a car.
- The guns slot shows the held gun's picture, its place among the carried guns, name and ammo.
- A switch takes at most 0.14 s (draw 0.13, holster 0.1) and never touches driving. Attacking with a
  gun out swings the last melee weapon at once. The carried melee weapon stays across the back.
- An empty gun with no spare drops to the next loaded gun (never the Boomer by itself).

### Guns

Numbers live in `gun_table` in `shared/brawl.zig`. Damage is vehicle damage per bullet or pellet; a
bike takes 100, a car 180. "Hits" assumes every round lands.

| Gun | Damage | Interval | Mag / spare | Reload | Range | Hits: bike / car |
|---|---|---|---|---|---|---|
| Nine | 7 | 0.22 s | 12 / 36 | 1.4 s | 40 m | 15 / 26 |
| Hand Cannon | 17 | 0.55 | 7 / 21 | 1.8 | 45 | 6 / 11 |
| Wheelgun | 13 | 0.42 | 7 / 21 | 2.1 | 45 | 8 / 14 |
| Buzz | 4.2 | 0.09 | 36 / 72 | 1.6 | 32 | 24 / 43 |
| Hornet | 3.6 | 0.075 | 40 / 80 | 1.6 | 28 | 28 / 50 |
| Whip | 4 | 0.085 | 33 / 66 | 1.5 | 32 | 25 / 45 |
| Liner | 5.8 | 0.12 | 30 / 60 | 1.9 | 45 | 18 / 32 |
| Brick | 7.2 | 0.15 | 30 / 60 | 2.0 | 45 | 14 / 25 |
| Tri-Shot (3 round burst) | 6 | 0.45 | 30 / 60 | 1.9 | 48 | 17 / 30 |
| Scout Carbine | 5.2 | 0.11 | 30 / 60 | 1.8 | 45 | 20 / 35 |
| Bruiser | 8.6 | 0.18 | 20 / 40 | 2.0 | 50 | 12 / 21 |
| Relic | 6.6 | 0.14 | 30 / 60 | 2.0 | 45 | 16 / 28 |
| Marksman | 19 | 0.55 | 10 / 20 | 2.3 | 60 | 6 / 10 |
| Tapper | 15 | 0.42 | 20 / 20 | 2.2 | 55 | 7 / 12 |
| Hush | 14 | 0.4 | 20 / 20 | 2.2 | 55 | 8 / 13 |
| Hunter | 27 | 0.85 | 5 / 15 | 2.4 | 60 | 4 / 7 |
| Longshot | 44 | 1.4 | 5 / 10 | 2.8 | 70 | 3 / 5 |
| Ranger | 38 | 1.15 | 6 / 12 | 2.6 | 70 | 3 / 5 |
| Farsight | 60 | reload only | 1 / 6 | 2.0 | 70 | 2 / 3 |
| Scatter (9 pellets) | 4.4 | 0.85 | 6 / 18 | 2.4 | 20 | 3 / 5 volleys |
| Breacher (8 pellets) | 3.8 | 0.55 | 7 / 21 | 2.6 | 20 | 4 / 6 volleys |
| Barrel Roll (6 pellets) | 3 | 0.32 | 20 / 20 | 3.0 | 18 | 6 / 10 volleys |
| Chatter | 4.4 | 0.095 | 100 / 100 | 3.5 | 45 | 23 / 41 |
| Anchor | 6.4 | 0.14 | 60 / 60 | 3.2 | 50 | 16 / 29 |
| Spinner (0.7 s spin-up) | 3 | 0.06 | 150 / 150 | 3.5 | 40 | 34 / 60 |
| Boomer (rocket) | contact destroys | 0.9 | 1 / 3 | 2.4 | 60 | 1 / 1 |

- Holding fire repeats every gun at its interval; scopes are ignored. Reload starts by itself on an
  empty magazine.
- Pellets lose up to 60% damage between 45% of the range and its end.
- Shots from bots against the player count 55 / 75 / 100% on easy, normal and hard.

Pose families, drawn from the same draw, fire and holster clips: pistols and SMGs one handed
at arm's length; rifles, DMRs, snipers, shotguns, LMGs and the Spinner held lower with the elbow out
and the stock under the arm; the Boomer on the shoulder. Recoil grows with the gun's wobble. Leaning
car drivers hold any gun in the two handed aim pose.

### Reloads

Riders and window shooters use the on foot reloads (`docs/game-feel.md`), with the same keyframe
tables, sounds and timing stretched to the race reload time in the gun table.

- `brawlpose.reloadJob` picks the kind and the pose for a fighter. Bolt action snipers also cycle
  the bolt after each shot.
- Bike: the gun comes in front of the chest, muzzle up and across, and the other hand leaves the
  bar for the magazine, shell, bolt or warhead. The Boomer stays on the shoulder, muzzle up and in,
  while the left hand brings the warhead to the mouth of the tube, slides it in and seats it. The
  bike keeps its speed and line and steering still works.
- Car window: the same motions from outside. The bonnet camera plays the first person reload.
- The player and riders at least 70 pixels per metre on screen show the moving gun part and the
  loose shell or round. Farther riders move the whole gun and their hands only.
- A hit with wobble over 0.1 cancels the reload. It starts again once the flinch ends.

### Vehicle damage and wrecks

- At zero the vehicle explodes into the nitro wreck debris (`rush.blow`), the rider is thrown, and
  after 3 s it is back, undamaged, with the usual 2 s respawn guard. The HUD counts down.
- Below half it trails smoke, below a quarter dark smoke and flame.
- The HUD shows vehicle damage under the rider's health and on the target bar.
- A nitro shockwave or respawn guard ignores bullets, rockets and tyre hits.

### Boomer rockets

- The rocket flies at 55 m/s plus the shooter's speed, turns gently toward the locked rival, lives
  1.6 s and bursts on vehicles, ground or walls.
- Contact destroys the vehicle. Within 6 m of the burst a near miss does 60 to 15 damage and shoves.
  The shooter only wobbles.

### Tyres

- A shot through a wheel flattens it for 3 s (half vehicle damage for that round), then it
  reinflates with a pop. Each wheel counts on its own; bikes have two.
- A flat front pulls and shakes the steering, a flat rear costs more grip. Top speed is untouched
  and a flat never crashes anyone by itself.
- Look down below the locked rival to aim at its nearest wheel; the marker drops onto it. Bots on
  normal and hard sometimes do the same, and a bot that loses a tyre swerves and shoots back.
- The tyre squashes, the body sags toward it, the rim throws sparks and rubber, and the HUD shows a
  3 s repair ring on the flat wheel.

### Auto-aim

The footage shows no gun lock indicator; its red crosshairs mark takedown targets. The developer
states that all its guns have heavy aim assist that weakens with distance. Ours is visible:

- A gun locks the best rival within its range and 137 degrees of straight ahead on either side, so
  the front, both sides and over the shoulder. Closer and nearer to the look direction wins; the
  current target is kept unless another is clearly better. Next-target steps clockwise.
- Spread grows with range and speed, and by 0.03 rad for the first 0.15 s of a new lock.
- A red crosshair marks the target; the gun arm, torso and head follow it.
- Cars leaning out get a gentler assist: a rival within 8 degrees of the aim is marked and shots bend
  65% toward it.

### Road weapons

All races. Pickups float over a rarity coloured ring about every 140 m, between 100 m after the start
line and 100 m before it, within 3.5 m of the centre line. Positions come from the race route and the
race seed. Races with bikes mix melee (2 in 5) and guns; car races give guns only. Gun chances
follow the rarity weights: pistols and SMGs common, the Boomer rarest.

- Riding or driving over one adds it. It comes back 14 s later as a new random weapon. A gun pickup
  adds one magazine of spare ammo.
- A bike draws it only when the rider had nothing but fists; a car switches from the Nine to a new gun.
- Bots take melee weapons that hit harder than their own and a first extra gun.
- A rider who knocks off a rival takes the rival's melee weapon.

### Drive-by (cars)

- Hold **Lean**: the driver leans out of the driver window over 0.22 s, sitting on the sill with the
  legs inside, the chase camera rises over the roof (driver camera: gun and hands in first
  person), and steering is locked straight. Release to sit back (0.17 s) and steer again.
- Aim with the normal look input from 30 degrees across the bonnet to 150 degrees back.
- **Fire** shoots the held gun with the same numbers as on a bike.

### Bots

`racebot.Field.attackWant` picks melee targets on a difficulty timer (0.6 / 0.35 / 0.2 s, 35 / 60 /
85% will). They charge 30% of swings, grab, slam and throw, deflect incoming swings
(8 / 22 / 42%), otherwise dodge, and struggle out of holds (1.6 / 2.4 / 3.4 presses per second).
No bot draws a gun in the first 9 s. With no one close and a rival 5 to 40 m ahead a rider may draw
one (25 / 45 / 65%), picked to suit the distance (shotguns close, DMRs and snipers far, the Boomer
seldom and never on easy), wait out a reaction time on the lock (0.9 / 0.55 / 0.3 s), fire bursts and
holster after 7 s. A driver leans out at rivals within 30 m inside the window's aim arc with the same
odds.

## Controls

Road Redemption's scheme where it does not collide with our driving keys.

| Action | Road Redemption | Ours: keyboard and mouse | Ours: gamepad | Ours: touch |
|---|---|---|---|---|
| Attack left / right | X / Y on pad | LMB / RMB (hold to charge) | X / Y | HIT L / HIT R |
| Shoot | RB; mouse on PC | LMB with a gun out | RB with a gun out | FIRE |
| Grab | RB; Q on PC | Q | RB with no gun out | GRAB |
| Slam / throw while holding | attack | attack / Q or E | X or Y / RB or B | HIT / GRAB or KICK |
| Kick | B; E on PC | E | B | KICK |
| Deflect | A; Shift on PC | F | LB | BLOCK |
| Weapon select | D-pad direction per category; 1 to 4 on PC | 1 blunt, 2 blade, 3 guns, 4 fists; wheel | D-pad up / left / right / down; car D-pad left / right | tap one of four slots; car: tap the gun slot |
| Next target | none | Tab | R3 | TARGET |
| Handbrake | LT; Space on PC | Space | A | existing |
| Boost | double tap throttle | Shift, double tap W | L3, double tap RT | existing |
| Reset | menu | R | hold Back | existing |
| Camera | R3 recentres | C | tap Back | existing |
| Reload | automatic | automatic, T | automatic | automatic |
| Lean out (car) | | RMB | LB | AIM |

Sources: the in-game controller screen (pause menu, in `yXEgDMBQjyk`), on-screen prompts "Press
Shift to deflect", "Hold Space to turn sharply" and "Double tap W for nitro" (`7_zLUGNYdAA` and
`rr2.mp4`), the developer's replies that E kicks and Q grabs
(steamcommunity.com/app/300380/discussions/0/613939294269402026/) and that pads fire with RB with
strong aim assist (.../620700960859160668/), and the numbered weapon slots in its HUD. Road Rash II
and 3 on Genesis use one attack button with up for a backhand and down for a kick.

Touch on bikes: five equal icon buttons above the steering pad (hit left, kick, hit right, block,
grab or fire) and a small next-target button with a gun; throttle, brake, handbrake and boost stay on
the right; the weapon row sits at the right edge above them with camera and reset small beside it.
The horn is hidden on bikes.

Deviations: Shift stays boost, so deflect is F; A stays handbrake, so pad deflect is LB; mouse
attack buttons are our choice, its PC mouse bindings could not be confirmed.

## Feedback

- Sparks, weapon trails, damage numbers, camera kick toward the blow, shake, and hit-stop on heavy
  hits. The simulation stays deterministic.
- HUD: weapon name, ammo, rider and vehicle bars and reload progress top left, tyre repair rings
  beside it; the four weapon slots as a cross bottom right (a row above the right cluster on touch,
  one gun slot in cars) with the held gun's name and ammo above; rival name, weapon, rider and vehicle
  bars bottom centre; lock crosshair; headlock meter, break-free prompt and respawn countdown.
- Vibration for hits, deflects, slams, chokes, shots, pickups and knockouts, each with its own pattern (`haptics.md`).

### Sounds

`audio.fight` maps each rules event to a clip at the event position.

| Event | Clips |
|---|---|
| Strike starts (`whoosh`) | swing1 to swing4, pitched by weapon weight |
| Fists / bat | punch / thwack |
| Chain | clash + punch |
| Sword / axe | slash + punch / slash + thwack |
| Hammer | kick + parry |
| Kick | kick + crash_metal |
| Grab, choke | grab |
| Throw | kick + swing |
| Headlock strain | grab + bot_hit (hurt when it is the player), repeated every 0.45 s |
| Slam | kick + crash_metal |
| Deflect | parry + clash |
| Escape | thwack |
| Gun shots and reloads | each class's own shot and far clips; the on foot reload cues |
| Rocket, burst | rocket; boom_big + fire_blast |
| Wreck | crash_metal with the nitro wreck sounds |
| Flat tyre, reinflate | tyre_hiss + land; tyre_pop |
| Hit taken by the player | hurt |
| Knock-off | crash_metal, kick, bot_down; headshot for the attacker; land when the body hits the road |
| Pickup | pickup |

punch, kick, thwack and grab are CC0, credited in `sounds/CREDITS.txt`.

### Knock-off

The rider leaves the saddle with part of the bike's speed and a push away from the attacker,
somersaults once, slides and rolls, and lies on the road until respawn. Track limits stop the
slide. The chase camera follows the thrown rider. This is client-only motion in `client/brawl.zig`.

## Weapons

Bat, chain, sword, axe and hammer are own recipes in `tools/blender/assets/brawl/`, painted and
under 600 triangles each, held by the rider's right hand.

## Test hooks (desktop)

`DF_BRAWL_TEST` scripts the player and logs events. With it: `DF_BRAWL_STRIP=dir`, `DF_BRAWL_FROM`,
`DF_BRAWL_TO`, `DF_BRAWL_EVERY` save frames, `DF_BRAWL_STEP` fixes the frame time, `DF_BRAWL_HOLD`
keeps bot 10 beside the player at `DF_BRAWL_GAP` metres (negative for the right side),
`DF_BRAWL_TOOL` picks the weapon (melee or gun name), `DF_BRAWL_FIRE=gun` holds the bot ahead and
fires (`DF_BRAWL_SHOOT` start time, `DF_BRAWL_LOW` aims at tyres, `DF_BRAWL_HULL` pre-damages it,
`DF_BRAWL_ORBIT` turns the bike camera), `DF_RACE_ARSENAL` (no test mode needed) gives the player
every gun with 999 spare, `DF_BRAWL_WEAK` nearly knocks the bot out, `DF_BRAWL_PASSIVE`
stops it fighting, `DF_BRAWL_DEFLECT` makes it deflect, `DF_BRAWL_SWITCH` steps through the four weapon slots, `DF_BRAWL_CHOKE=hold|slam|throw` scripts a
headlock (`DF_BRAWL_STRUGGLE` lets the bot escape), `DF_BRAWL_GUN` scripts drawing, firing,
reloading and switching with the bot `DF_BRAWL_AHEAD` metres ahead, `DF_BRAWL_SELF` lets the bot
knock the player off and `DF_BRAWL_PICKUP=metres` brings a weapon to the player.
