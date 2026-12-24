# The Garage

A personal, noncommercial automotive museum. It is a web app that installs on an iPhone from Safari and works offline.

React + TypeScript for the interface, Three.js (WebGL 2) for the garages, Blender for models and baked lighting, GitHub Pages for hosting.

## Install on an iPhone

1. Open the site in **Safari**.
2. Tap Share, then **Add to Home Screen**, then Add.
3. Open it once from the Home Screen while online and wait for "Saved on this phone" at the bottom left. After that it works offline.

No Mac, Xcode, developer account or renewals are involved. New versions arrive on their own the next time the app is opened online.

## Controls

Drag to turn the vehicle, pinch to zoom, double-tap to reset. On every car, tap a door, trunk, tailgate or hood to open or close it, and tap the front of the MR2, the Corvette C5 or either 1991 3000GT to raise or lower the headlights. Everything closes when you go to another vehicle. **Inspect** hides the panels. **Drive** opens the game menu: the race track and three stunt games. If the phone's rotation is locked, the app turns itself sideways.

## Garages

Settings, Garage chooses between three:

- **Night garage** and **Warehouse**: every vehicle is parked in one long row, and the camera travels to the one you select. The vehicles around the selected one are loaded in full; all others are there as lighter 3D versions.
- **Single showroom**: the original, with one vehicle at a time.

## Race track

Starting a drive closes whatever is open, switches the lights on and drives the vehicle out of the garage. On the circuit it laps by itself. Slide the left thumb to steer and use the pedals on the right, and you are driving; **Autodrive** hands it back. On a PC: arrow keys or WASD, and Esc to leave. Power and weight come from each vehicle's specs, so they differ. There is no sound.

The lap clock starts anew each time you cross the finish line. Only laps you drive yourself from line to line count; each one begun is an attempt.

## Stunt games

- **Bus jump** (night): down a runway, off a ramp, over a row of school buses. The next row is always one bus longer than your best flight. In the air, let go, then press gas to flip back or brake to flip forward. A point for every foot, 100 for every flip you land; land on your wheels or it does not count.
- **Skybridge** (day): each gap is wider than the last, and the road falls away behind you. Blue pads push; landing straight fills the nitro.
- **Loop rush** (dusk): loops, a corkscrew, a banked wall, a dive and a leap against the clock. Falling off sends you back to the last ring.

All three start at the light, which goes red, yellow, green, with the camera standing back until then: press gas just as it turns green for a perfect start; hold it too early and the wheels spin. Nitro has its own button (Shift on a PC).

Every game has a leaderboard of all 41 vehicles with best result and attempts. It is kept in the browser's storage on the device, like the photos, so each phone has its own.

## Photos and videos

The Media tab keeps each vehicle's photos and videos on the device they were added on, in the browser's own storage (IndexedDB). Nothing is uploaded, and they work offline. They are not part of the site or this repository, so other devices do not see them, and deleting the app from the Home Screen deletes them. Keep the originals.

On an iPhone, add them from the Home Screen app: Safari has separate storage and clears it after a while.

## Bring back an older version

The models and app from before the garages are kept under the git tag `before-garages`. To restore one vehicle, for example the IS 250, then publish:

```
git checkout before-garages -- app/src/vehicles/lexus-is250-2006
```

The version from before the speed work is under `before-speed`. Its models and code belong together, so restore all of it:

```
git checkout before-speed -- app
```

The app from before the race track is under `before-track`:

```
git checkout before-track -- app
```

The vehicles from before they were corrected against photographs are under `before-accuracy`. To restore one, then publish:

```
git checkout before-accuracy -- app/src/vehicles/kawasaki-zx10r-2007
```

## Run it on a PC

Needs Node 22 or newer.

```
cd app
npm install
npm run dev
```

`npm run build` type-checks and writes the finished site to `app/dist`. `npm run preview` serves that build; offline mode only exists there and on the published site.

## Publish

```
powershell -ExecutionPolicy Bypass -File publish.ps1
```

This builds the app and pushes `app/dist` to the `gh-pages` branch, which GitHub Pages serves.

## Add a vehicle

Create `app/src/vehicles/<id>/` with these files. Nothing needs registering, and no app code changes.

| File | What it is |
| --- | --- |
| `vehicle.json` | Name, year, category, specs, ownership, notes, credit. Copy the Sequoia's. `opens` says in words what opens at a tap; which parts move, and how, comes from `MOVES` in the recipe (`blender/moving.py`). |
| `model.glb` | The model: metres, ground at 0, centred, front facing +Z (glTF) |
| `shadow.webp` | The baked floor shadow, 8 × 8 m |
| `light.glb` | A lighter version for the garages, made by `app/scripts/slim.mjs` |
| `thumb.webp` | The picture in the strip |
| `drive.json` | Where the wheels and lamps are, for driving. Run `node scripts/spots.mjs <id>` in `app/` after every change to the model; for motorcycles it also writes `public/track/<id>.bin`. Corrections go in `scripts/spots.json`. |

The shadow, light version and picture come from the Blender pipeline:

1. Put the downloaded original in `assets/original/` (it is not committed) and record it in `docs/ASSETS.md`.
2. Write `blender/vehicles/<name>.py` with `build(root, materials)` that returns the objects: metres, Z up, front towards -Y. `toyota_sequoia_2003.py` is a full example; a model that is already good only needs scaling, centring and materials from the palette in `blender/vehicle.py`.
   Helpers for scaling, repainting textures and adding tyres are in `blender/convert.py`. Set `PAINT` in the script for the vehicle's own colour.
3. Run `blender\build-vehicle.ps1 <name> <id>`, adding `-Simplify` for models over about 150,000 triangles. Its last step, `app/scripts/slim.mjs`, drops what can never be seen, adds the levels of detail and makes `light.glb` (needs Microsoft Edge).

Motorcycles work the same way; use `"drive": "Chain"`, `"Belt"` or `"Shaft"`, and copy `dist` and `aim` from the Ninja so the camera moves closer. Aim for under 300,000 triangles and 3 MB per vehicle.

Ownership details and notes are plain text in `vehicle.json`. The site is public, so leave out anything private.

## Folders

| Path | Contents |
| --- | --- |
| `app/` | The web app |
| `app/src/scene.ts` | Showroom rendering: camera, floor reflections, materials, quality levels |
| `app/src/garage.ts` | The two walk-through garages: gliding, loading and unloading vehicles |
| `app/src/unpack.ts` | Worker that fetches and unpacks vehicles, so that loading never holds up the picture |
| `app/src/gallery.ts`, `app/src/Media.tsx` | Photos and videos: keeping them on the device, and the Media tab |
| `app/src/vehicles/` | One folder per vehicle |
| `app/src/trip.ts`, `app/src/track.ts`, `app/src/driver.ts`, `app/src/Controls.tsx` | Driving: the trip out of the garage and back, the circuit, how vehicles move and the autopilot, the buttons |
| `app/public/track/` | The circuit: drawn and lit by `blender/track.py` (jobs `layout`, `light`, `export`; trees by `blender/trees.py`), packed by `app/scripts/track.mjs`, its boards drawn by `app/scripts/signs.mjs`. `node scripts/laps.mjs` lets every vehicle drive a lap. |
| `app/src/stunt.ts`, `app/src/sky.ts` | The stunt games: courses and rules; how they look. `node scripts/stunts.mjs` sends every vehicle through all three. |
| `app/src/Menu.tsx`, `app/src/Score.tsx`, `app/src/records.ts` | Game menu and leaderboard; score, messages and result; what is kept of them |
| `app/public/sky/`, `app/public/games/` | Skies painted by `app/scripts/skies.mjs`, the bus made by `blender/bus.py`; pictures for the menu, taken in the games |
| `app/public/showroom/` | Baked single showroom, made by `blender/showroom.py` |
| `app/public/night/`, `app/public/warehouse/` | Baked garages, made by `blender\build-garage.ps1 night` (or `warehouse`) |
| `blender/` | Model and lighting scripts |
| `docs/` | Asset records and setup report |
| `screenshots/` | Pictures of the app |

See `PROJECT_STATUS.md` for where things stand and `TASKS.md` for what is next.
