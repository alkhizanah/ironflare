# Nitro and chase-camera reference

The three local recordings in `~/Videos/Asphalt` use 2780 × 1264 frames with variable presentation intervals. Times below are seconds from the start of each recording, including menus. Whole-race contact sheets use a five-second interval. The detailed strips use quarter-second samples for phase lengths and consecutive decoded frames with their original presentation timestamps for transitions. Repeated pictures occur even when consecutive encoded frames have distinct timestamps.

| Recording | Scene | Events inspected |
| --- | --- | --- |
| `screen-20261201-190510-1796132001706.mp4` | San Francisco, daylight | Perfect nitro at 36–39 s and a shockwave at 100–104 s |
| `screen-20261203-100153-1796272141431.mp4` | Shanghai, night | Ramp and landing at 39–45 s, individual boost samples at 78, 98, 103 and 148 s |
| `screen-20261203-100418-1796272332283.mp4` | San Francisco, daylight | Post-landing shockwave at 30–34 s and warm boost at 118 s |

## Flame shape and color

In the first recording at 36.0–36.5 s, two short, bright yellow-white jets have an amber fringe. At about 36.75 s they change to cyan with a white core as the perfect-nitro label appears. The jets stay rooted at separate points under the rear bumper while the car pitches. The central space between the exhausts remains visible. They persist through touchdown, then vanish between approximately 38.25 and 38.50 s. The additional gold streaks at the right of the car at touchdown follow the pavement and disappear independently.

In Shanghai at 98 s the jets read almost white against the dark road, with small warm halos. At 78 and 148 s the bumper catches red-orange light, while two tapered white-to-orange jets extend behind it. At 103 s a broad blue patch occupies the road while the outlets still burn orange. Road lighting alone is an unreliable cue for the active boost state.

## Shockwave onset, sustain and release

At 100.690 s in the first recording both outlets are still warm. At 100.714 s their tips turn pink-white and fine magenta streaks appear farther from the vehicle. A translucent bright arc expands across the road ahead over the next roughly 0.2 s. The street remains visible through its center. In the third recording the last sampled warm frame is 30.763 s and the first violet-white frame is 30.771 s. The body silhouette, opposing traffic and road direction remain readable through both transitions.

The chase view briefly widens. In the 320-pixel-wide full-frame study of the first activation the car is approximately 60 pixels across before the effect and 30 pixels across near 101.0 s, or about 19% and 9% of the image width. In this example it regains much of its original projected size while the boost is still active. These apparent widths combine camera movement, perspective and vehicle motion. They do not uniquely identify a lens angle or camera distance.

During sustain the two jets have white cores with pink-violet envelopes. Narrow streaks diverge toward the lower frame corners. On the straight the colored streaks bracket the vehicle and the bright exhaust extends to the bottom edge. When the car yaws in the third recording around 32.5–33.25 s, the exhaust follows the outlets while the road streaks follow travel. The car stays yellow between the colored highlights. The white expansion arc has already cleared the center by this phase.

The first event begins at 100.714 s. The meter is visibly depleted by about 103.5 s, a short tinted tail remains at 103.75 s, and ordinary chase framing is visible at 104.0 s. In the third recording the onset is 30.771 s, strong magenta persists past 32.75 s, the jets taper around 33.25–33.50 s, and the road is clear behind the car at 33.75 s. These examples give roughly 2.5–3 s of strong boost with a shorter visual release. A collision or steering correction affects the third event.

## Airborne chase and landing

In Shanghai the ramp fills the lower view around 40.5 s. At 40.75–41.25 s the nose rises, the horizon drops and more skyline becomes visible. Near the apex the car is diagonally oriented against an almost level city waterfront. From about 42.5 s the camera looks progressively down onto the roof and the landing deck. At 43.303–43.445 s the vehicle is still tilted. Around 43.48–43.52 s a short white-gold contact streak begins below it. By 43.75 s the chase framing is nearly level, with a smaller rebound visible around 44.0 s. No sustained magenta exhaust accompanies this jump. The source distinguishes landing, acceleration and shockwave with different origins and lifetimes.

## Application to Ironflare

Keep the two native exhaust sockets readable through color changes. Use a brief expanding onset, a longer outlet-bound sustain and a short release for the strongest boost. Tie directional trails to vehicle motion and reduce camera pullback during sustain so approaching turns remain legible. Follow the airborne vehicle with damped pitch and roll, then settle toward the road at contact. The recordings establish timing and screen coverage, while Dronefire can supply its own geometry, palette and audio.

The full-frame sheets, timestamped native-frame crops and individual inspection frames are local study material under `~/ssd/dronefire-asphalt-study/vfx/`. Names beginning with `contact` cover each recording, `clip` names identify quarter-second sequences, and `native` names identify consecutive frames around each selected transition.

## Forest Race playback comparison

The frozen and updated desktop builds used identical scripted Forest Race inputs and a 1/30 s render step. The game captured full 1280 × 720 frames and logged race time, active tier, camera position, FOV and vehicle speed. The frozen build also predates the terrain and chase-camera changes, so absolute car size differs between builds before activation.

| Race clock | Frozen | Updated |
| --- | --- | --- |
| 2.100 s, yellow | 67.9° FOV, two amber jets | 67.9° FOV, two amber jets |
| 2.233 s, shock onset | 68.5°, bright hoop around the bumper, smoke across the road | 76.6°, two white-pink outlets and an expanding arc ahead |
| 2.400 s, shock peak | 70.4° | 94.4° in chase view |
| 3.433 s, shock sustain | 71.0°, continuous pink silhouette | 71.0°, highlights concentrated near the lower rear body |
| 6.100 s, meter empty | 70.9°, boost off | 70.9°, boost off |
| 4.333 s, separate perfect-nitro replay | Bright blue-white spots beneath the bumper | Two longer cyan jets with a visible gap between them |

The full-meter shockwave still burns for about four seconds in Ironflare. The camera widening recovers during the first second, and the exhaust fades over the final 0.35 s of charge. The effect reuses the existing atlas, sockets and vehicle overlay. The two-outlet shock columns now use six segments each per layer, down from ten, and the activation emits eight initial puffs for the player, down from forty.

## Body flames and road glow

The additional 60 Hz clip `~/Downloads/243-shockwave-normal-speed.mp4` shows a broad violet onset, followed by a smaller pink cast around the car. The road cast recedes with the jets at about 2.25–2.40 s in the clip. The revised effect uses the existing car wrap for flowing magenta along the roof and shoulders. A soft, grounded tint under the sides and exhaust builds over the first fraction of a second and follows the depletion fade. The road tint uses the existing glow quad and batch.

## Stable-release timing check

The local stable tag `v2026.12.03-63` kept the screen effect active through depletion. The later implementation passed an inactive screen tier after 2.3 s and stopped updating the road marks after 2.5 s. The current effect follows the actual boost charge through the fade. The onset uses stable’s short traveling haze and portal timing in the existing screen stage, and the portal interpolates between physics ticks.

The shockwave-only side-by-side aligns the first recorded transition frame in each game and plays both sources at normal speed. It is stored at `~/ssd/dronefire-asphalt-study/live-shockwave/shockwave-comparison.mp4`. Ironflare’s shockwave enters at race clock 2.150 s and turns off at 6.100 s in the recorded sequence. In separate live playthroughs without screenshot readback or a fixed render step, the desktop 95th-percentile frame time during shockwave was 16.74 ms before the timing fix and 16.73 ms after. These runs do not establish Android frame timing.

## Transition frame pacing at 1440p

The Ryzen 7600 integrated GPU reproduced a sustained slowdown during an 11-car Forest Camp race. With only the screen effect disabled, the same shockwave replay held a 16.73 ms 95th-percentile frame time under VSync. The production change replaces the shock filter’s variable-length sample loop with four fixed weighted samples, keeps the expanding lens on that same filter, and skips the separate player render at native resolution. The filter masks the center of the car while the color grade preserves the brightest flame cores. The reduced-resolution path retains the existing separate player composite.

Uncapped 2560 × 1440 playthroughs used the same route, camera settings and scripted boost inputs, with no screenshot readback. The first 450 ms of activation went from 20.45 ms to 14.12 ms at the 95th percentile. The full shockwave window went from 21.59 ms to 15.47 ms. These are desktop frame times, including simulation and rendering.

The comparison against Asphalt is `asphalt-vs-dronefire-shockwave.mp4`. The comparison against the downloaded Ironflare clip is `downloaded-vs-current-shockwave.mp4`. Both are in `~/ssd/dronefire-asphalt-study/live-shockwave/`. The downloaded clip was already about two frames into its boost at the start, so that comparison starts the current footage at the same phase. Android testing is paused.

## Visible-window follow-up

The 2500 × 1300 Forest Camp replay ran in a visible window on the 60 Hz desktop display with VSync and the installed graphics settings. In separate runs without capture or a fixed time step, shockwave frame time held at 16.74 ms before and 16.73 ms after at the 95th percentile. The largest change in chase-camera field of view between adjacent frames fell from 4.09° to 2.07°. Peak field of view stayed near 94°. The shockwave now uses one continuous outward camera transition and keeps the camera state active through actual charge depletion. Local haze and tint rise smoothly at the edges of the screen filter.

The real-time visible-window recording pairs the same scripted race at 1280 × 720 before and after the camera and haze adjustments. It uses the game's frame capture and plays against the recorded race clock. It is saved at `~/ssd/dronefire-asphalt-study/visible-shockwave/shockwave-real-display-before-after.mp4`.
