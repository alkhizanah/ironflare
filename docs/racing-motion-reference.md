# Racing motion reference

All times below are seconds from the start of the local video. The race clock pauses in menus and slows during some impacts. Speed, distance, stunt count and air time below are readings from the game's display. They describe what the player sees. Physical dimensions, actual tire slip, controller latency, steering sensitivity curves, gravity and camera focal length cannot be recovered from these recordings alone.

| ID | File under ~/Videos/Asphalt | Course | Duration |
| --- | --- | --- | --- |
| A | screen-20261201-190510-1796132001706.mp4 | San Francisco, race already underway | 108.834 s |
| B | screen-20261203-100153-1796272141431.mp4 | Shanghai, includes a controls menu and race results | 171.552 s |
| C | screen-20261203-100418-1796272332283.mp4 | San Francisco, includes the start | 126.588 s |

## Handling and steering

- A 20.00–22.00. The car straightens from a visible yaw offset on the broad road, crossing relative to the painted lane lines, then enters a shallow left. Speed reads 172, 177, 181, 186 and 188 km/h at half-second intervals. That is an average increase of 8 displayed km/h per second in this sample. The view continues to show several lanes during the correction. A 23.00–25.50 includes a rival alongside, yaw, a drop to the lower roadway and a HUD air time of 0.78 s. Treat this as a contact and elevation transition when comparing handling.
- B 32.00 shows Tap to Steer selected. B 44–48 shows a short drift after a broad-ramp landing. At 45.00 the rear has stepped left relative to the nose, tire marks trail the car, and the display reads 7 m and 179 km/h. At 46.00 the body is closer to parallel with the street, at 22 m and 186 km/h. The counter reaches 23 m by 47.00 and persists at 48.00 as traffic approaches. Its on-screen lifetime exceeds the visible slide. At 49.00 the traffic collision leaves the player at 134 km/h. A fixed speed loss per second of drift cannot be inferred from this sequence.
- C 12.00, 18.00 and 23.00 show 88, 171 and 245 km/h during the opening run, with the latter frame on a descent. Treat launch acceleration, downhill acceleration and boost separately. At 102.00 this car is alongside a rival at 130 km/h. At 108.00, through a street bend, it reads 169. A small body roll and a lateral offset from camera center make steering readable even when the road remains visible beyond the car.

## Ramps, rotation and landing

| Event | Direct frame and HUD observations | Interpretation for a playable implementation |
| --- | --- | --- |
| A 7.50–11.00, asymmetric right ramp | 270 km/h at approach. Underside visible at 8.00. HUD credits one roll by 8.50, two by 9.50, three by 10.50. Final air time 2.77 s. Speed reads 364 at 10.50 and 290 at 11.00, with the car upright on the lower street. | Bank starts at the ramp and the counter advances during flight. A fast descent can produce a much larger displayed speed than the grounded exit. |
| C 23.50–28.50, same street and ramp | 252 km/h before the ramp, 228 as the car banks on it, 200 at 24.50 and 189 at 25.50. First credit visible at 25.00 and second by 26.50. The body stays close to upright from 27.00 through the remainder of the descent. Speed rises to 364 at 28.00. Final air time is 4.02 s and the car reads 188 at 28.50. | Air time and credited turns vary independently across these two runs. Long remaining hang time can be spent upright. Ramp entry line, contact and boost differ, so a launch-speed-only rule would be underdetermined. |
| C 54.00–57.00, broad ramp on the waterfront | Approach 188 km/h. HUD air time advances to 0.74 s at 55.00 and 1.74 s at 56.00, then holds at 1.89 s. Body stays generally upright, with a clear view of the receiving lanes. Speed reads 255 at 56.50 and 247 at 57.00. | Ordinary jumps need their own takeoff and landing behavior. A landing can retain nearly all of the displayed speed. |
| B 40.00–44.00, broad ramp over water | 162 km/h on approach, 152 at 42.00 and 166 at 44.00. HUD air time holds at 2.43 s. The car banks slightly, pitches relative to the horizon, and descends onto a wide roadway. | Pitch and small lateral bank convey the arc without a stunt. The roadway becomes visible before touchdown. |
| B 85.50–88.00, narrow banked ramp | 179 km/h on the ramp and 176 with the underside in view at 86.00. Single roll, 1.01 s final air time and knockdown. At 87.00 and 87.50 the camera views the nose and the race clock advances from 60.109 to 60.158 s. At 88.00 the view is behind the car again. At 88.50 an overhead wreck shot follows a barrier hit, with speed down to 50. | Exclude cinematic slow motion from estimates of steering response and roll rate. A world-facing chase heading can survive a full body rotation. Reserve camera cuts for exceptional impacts. |

B 149.00–151.00 isolates a steering correction before the final ramp. The car moves left of center in the view while its nose points into a rightward arc, then re-centers ahead of the ramp. Speed reads 207, 187, 164, 153 and 155 km/h at half-second intervals. Ground markings sweep diagonally throughout the maneuver. At 151.50–154.00 the car enters a banked ramp, briefly presents its underside, and settles upright after 1.65 s of displayed air time. No roll credit is visible in those samples. Simply entering a banked ramp does not guarantee a credited revolution.

A roll is rotation around the car's longitudinal axis. A flat spin is yaw around the vertical axis. An additional pass over the stunt-credit region of every decoded keyframe found barrel rolls at A 57.67 (2.30 s, two turns), C 74.23 (0.98 s, one turn), and C 117.35 (1.94 s, one turn). B 24.68 shows the camera setting labeled Close. None of the inspected keyframes showed a 360 credit. The front-facing contact shot at B 87.00–87.50 includes a moving camera. The sampled sequences do not establish a clean full flat spin, its duration, its input or its repeat window. The three-roll A sample averages 1.08 credited turns per second of total air time. The two-roll C sample averages 0.50. Those are event averages including upright flight, not instantaneous angular velocities.

## Camera and speed cues

The centered rear view normally keeps the whole car low in the image. At A 20.50, the car occupies approximately 21% of the frame width. At A 11.00, immediately after the high-speed descent, it occupies roughly 14%. These estimates are visible body widths measured against the 410-pixel study crops and rounded to whole percentages. Camera position, pitch, yaw and field of view all influence projected size. The clips support a difference in framing, without identifying the contribution of each camera parameter.

At C 24.50 the car shows its underside against nearly vertical building edges. At C 27.50–28.00, the camera looks down steeply enough to show the receiving street and traffic. At C 28.50 it returns to a low, forward-looking view and contact sparks are visible. Keep the horizon readable through rolls and let the view pitch on descent. C 54–57 provides a second check for ordinary jumps, where reduced pitch and a wider landing area give the player a continuous view of the route. Use lane markings, roadside parallax and exhaust brightness to judge the impression of speed separately from HUD numbers.

## Reproducing the readings

The sources are 2780 × 1264. Seek by presentation time because packet cadence varies. For overview sheets, sample A and C every six seconds from zero and B every eight seconds. For the detail sheets, sample A 6–16 and 20–26, B 84–90 and 148–155, and C 23–29 and 54–58 at 0.5 s intervals. Sample B 40–49 at 1 s intervals. For the stunt-credit sweep, decode keyframes with FFmpeg’s `-skip_frame nokey` and crop `650:350:2070:470` before tiling. The retained contact sheets and generating script are in ~/ssd/dronefire-asphalt-study/motion. Columns run left to right, with media time printed below each frame. An exact input seek for a full-size frame is reproducible with:

```sh
ffmpeg -v error -ss 28.50 -i ~/Videos/Asphalt/screen-20261203-100418-1796272332283.mp4 -frames:v 1 /tmp/dronefire-motion-C-28.50.png
```

Timing estimates from the detail sheets have a bracket of up to one sample interval. HUD values retain their on-screen precision. For tuning Ironflare, use measured air time, count, orientation at touchdown, exit-to-entry speed and projected car width as separate comparisons. Its existing shared stunt state tracks air time, turn count and roll goal independently. Calibrate existing paths using original Dronefire geometry and an instrumented replay with recorded inputs.

## Forest Camp replay comparison

The frozen desktop baseline was ~/ssd/forest-density/baseline/bin/dronefire (SHA-256 ce78cdeb033abb5e48b0a16dba83256609c93478340a56cc431c982ffd6a3489). Runs used car 0, the existing 60 Hz physics simulation and an unfocused hidden window. Tests compare vehicle behavior at requested render steps. These desktop runs do not measure Android performance. The racing dial uses a 1.6 multiplier on physical km/h. The source video’s HUD scale is unknown.

| Scenario | Frozen baseline | Updated replay |
| --- | --- | --- |
| Grounded acceleration, grid standing start, normal throttle | At 2/6/8 s, computed ground dial 74/141/172 km/h. The reference reads 88 at race time 1.987 s and 171 at 7.975 s. Grid traffic affects the launch. | Acceleration curve retained. |
| 0.75 s handbrake, 65% steering, initialized at 32 m/s | Photographed HUD 143 km/h at race time 1.767 s just after release, with 24.18 m/s forward velocity. | At the same time and forward velocity, 169 km/h on the HUD. Lateral velocity now contributes to the dial while sliding. |
| Broad ramp, initial lane −3.6 m, approach initialized at 34 m/s | 1.28 s air, exit 37 m/s at station 92 m. The mid-air flat spin completes 0.78 s after input. | 1.88 s air, exit 37 m/s at station 114 m, 3.4 m left of road center. Same spin completion time. |
| Barrel ramp, initial lane +3.6 m, approach initialized at 36 m/s | 1.42 s air, one turn, exit 38 m/s at station 218 m. | 1.80 s air, one turn, exit 38 m/s at station 234 m, 4.1 m right of center. |
| Chase camera at race time 0.933 s, 199 displayed km/h, 1280 × 582 | Car spans about 201 px, or 15.7% of the frame width. | About 247 px, or 19.3%, on approach. At 1.949 s the airborne car spans about 179 px, or 14.0%. Maximum camera roll through the ordinary jump is 0°, and through the barrel it is 2.85°, compared with 2.82° in the baseline. |

An additional five approach tests varied lane and speed. Both broad-ramp landings stayed inside the road. Barrel landings ranged from 1.62 s / one turn at 34 m/s launch speed to 2.02 s / two turns at 42 m/s on the outer line. The two-turn landing was 5.18 m right of center on a 7.8 m half-width road. The held-input regular approach and the faster outer approach use the same roll planner.

The accepted landing room is 85% of the authored 84 m broad-ramp and 100 m barrel-ramp corridors. The remaining distance allows for lateral position, speed changes and steering while airborne. The original route samples place the broad ramp’s center-line approach trajectory 4.2 m from road center 71.4 m beyond its lip. The barrel ramp’s trajectory points back toward the middle of the road. The clips’ longest urban drops are outside the tested clearance on this course.

To replay, set DF_HIDDEN=1, DF_TEST=1, DF_MUTE=1, DF_MAP=forest_race, DF_NOBRAWL=1, DF_RACE_CAR=0, DF_DRIVEKEYS=999,0 and DF_RUSHLOG=1. Set DF_STEP to the reciprocal of the desired render rate and DF_DRIVELOG to 0 followed by a comma and the number of frames. Launch through tools/gamelock.sh. The stunt and drift input script is:

```sh
DF_NITRO='p0.5@21@-3.6@34,x1.4,p4@132@3.6@36,p8@220@0@32,k8.5@0.75@0.65'
```

Here p sets route station, lane offset and speed, x requests a spin, and k holds a handbrake and steer input. Player slot 10 emits each launch, spin and landing event. The landing event includes completed turns and flight duration. For the short photographed drift comparison alone, use DF_NITRO='p0.5@220@0@32,k1@0.75@0.65'. The logs and full-size frame captures for this study are under ~/ssd/dronefire-asphalt-study/motion. Use the repository replay tool with a built desktop executable and an output directory:

```sh
zig build -Drelease -p ~/ssd/dronefire-motion-build
tools/race-motion.sh ~/ssd/dronefire-motion-build/bin/dronefire ~/ssd/dronefire-motion-replays
```

The tool creates a new run directory containing full drive and camera logs, per-rate stunt events and handling samples in TSV format. It compares player launch, spin and landing times, station, exit speed and credited turns across 30, 45, 60, 90, 120 and 144 Hz render steps. All six rates produced the same events for both the frozen and updated builds. Each updated replay launched at 1.22 s and 4.90 s, completed its flat spin at 2.18 s, and landed at 3.12 s and 6.72 s. At 9 s in the held-input drift, the 30 Hz rendered sample read 26.56 m/s forward and 0.380 rad yaw. The other five read 26.79 m/s and 0.406 rad. Each rendered sample reports the latest fixed simulation tick, and a 30 Hz frame spans two ticks. These are playback and telemetry checks. Device frame pacing is measured independently.
