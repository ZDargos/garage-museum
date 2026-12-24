# Project status

Updated 24 December 2026.

**Live:** https://zdargos.github.io/garage-museum/

**Working:** all 41 vehicles as an installable web app, in three Forza-style garages chosen in Settings: a night garage and a warehouse, where the camera travels along one long row, and the original single showroom. **Drive** opens a game menu: a race track with lap times, and three stunt games (Bus jump, Skybridge, Loop rush), each with a leaderboard for all vehicles.

## Checked, on a PC browser at iPhone size (852 × 393 and 393 × 852)

- Showroom, vehicle, reflections and shadow render without console errors
- Drag, pinch, double-tap, tapping doors, lids and pop-up headlights open and shut on all 24 cars, Inspect, tabs, settings and credits
- Drive, in all three garages, in landscape and portrait: doors close, the vehicle lights up and leaves, autopilot, steering, gas and brake by touch and by keyboard, back to the same spot, a second trip without extra memory, and recovery when the graphics memory is lost on the track
- All 41 vehicles drive a full lap on autopilot without leaving the road or touching a barrier (`node scripts/laps.mjs`, 59 to 82 seconds); lamps and turning wheels looked at on all 41
- All 41 vehicles through the three stunt games, both as a calculation (`node scripts/stunts.mjs`: from start to result) and in the app (up to a jump, a gap and a loop)
- The games by touch and keyboard, in landscape and portrait: lights, gas, brake, steering, nitro, restart, result, leaderboard, menu, back to the garage; lap clock, attempts and best laps on the track
- Portrait: the interface turns sideways and touch directions follow
- Walking past all 41 vehicles twice leaves memory use unchanged; so does switching through them in the single showroom
- Changing course midway, the short way round from 1 to 41, a vehicle that is not saved yet, and switching garages
- With the server switched off, the app opens from its own storage, vehicle included
- The published site in Microsoft Edge: saved itself, then opened after a restart with no internet
- All 41 full models compared with photographs of the real vehicles; what was changed, and which ones still have another model's shape, is in `docs/ASSETS.md`

## Not checked

- **Frame rate on the iPhone itself.** The figures below come from a PC. If gliding or driving is not smooth, Settings has Battery saver and the single showroom.

## Speed

Measured on a PC with the graphics card switched off, so that all work shows; night garage, Mustang GT 2024.

| | Before | Now | An empty picture |
|---|---|---|---|
| One frame while a vehicle turns | 199 ms | 60 ms | 2 ms |
| One frame while the camera glides | 225 ms | 138 ms | 2 ms |
| Triangles, turning (average of 41) | 980,752 | 165,276 | |
| Triangles, gliding (average of 41) | 1,132,510 | 491,602 | |

- While a vehicle turns, only that vehicle and the floor are drawn; drawing just those two and nothing else takes 59 ms, so nothing is left to skip.
- Up close the original surface is drawn. From further away a coarser one is used, at most about 0.4 pixel off, stricter still in how it reflects.

Late frames (over 17.5 ms) while switching, on the same PC with its processor slowed six times, night garage:

| | Before | Now |
|---|---|---|
| 6 steady taps on Next | 27, worst 108 ms | 10, worst 46 ms |
| 8 rapid taps | 31, worst 87 ms | 11, worst 33 ms |
| 6 long jumps, three to the heaviest vehicles | 102, worst 213 ms | 12, worst 33 ms |

Slowed four times there is one late frame (21 ms), at full speed none (worst 9 ms, warehouse).

- Vehicles are fetched and unpacked in a worker, then sent to the graphics chip about 4 MB per frame (at 60 frames a second), so a jump shows the full vehicle after 0.1 to 0.9 seconds, before the camera gets there.
- Until then, and in passing, a light 3D version stands there. All 41 stay in memory, about 97 MB, loaded in the first 3 seconds or so after opening.
- Neither pixels nor shapes are kept in ordinary memory afterwards. When iOS clears the graphics memory, the vehicles are loaded again and the reflections rebuilt (tested by forcing it on a PC, in all three garages).

- Driving, finished build at full speed: no late frame on the track, one of 50 ms just after the tap on Drive. With the processor slowed four times: still none on the track, about ten in the first 0.7 seconds after the tap, before the vehicle moves.

## Size

About 157 MB in total, all of it saved on the phone. Vehicles are 0.6 to 4.7 MB each, their light versions 0.8 MB on average. The walk-through garages keep about four full vehicles in memory (three on Battery saver), the single showroom one.

## Decisions

- **Web app, not native:** the only way to install permanently on an iPhone with no Mac, fee or renewals.
- **The vehicle turns, the camera does not:** room light stays put, so reflections slide over the paint.
- **Walk-through garages are one three-bay section, repeated:** 41 bays cost no more than three. Vehicles the camera flies past are light versions; full models load only around the selected one.
- **Showroom light is baked in Blender:** realistic light at almost no cost to the phone.
- **The race track's light is baked too,** and nothing on it moves but the vehicle, whose wheels, steering and lean are worked out on the graphics chip.
- **Records stay on the device,** in the browser's storage: no account, no server. Clearing the app's data clears them.
- **Draws only while something moves:** a resting showroom uses next to no battery.
- **Most vehicles are edited versions of close relatives** (the Sequoia was a Tundra, the Cobalt a Pontiac G5, several motorcycles are other makes; the Ninja H2 is only a stand-in): see `docs/ASSETS.md`.

## Limits

- iPhone web apps cannot lock rotation, so the app turns itself when the phone is upright.
- iOS may clear a web app's storage if the phone runs very low on space. Opening it online saves it again.
- Free GitHub Pages needs a public repository, so everything in it can be seen by anyone.
