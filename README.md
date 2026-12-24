# The Garage

A personal, noncommercial automotive museum. It is a web app that installs on an iPhone from Safari and works offline.

React + TypeScript for the interface, Three.js (WebGL 2) for the garages, Blender for models and baked lighting, GitHub Pages for hosting.

## Install on an iPhone

1. Open the site in **Safari**.
2. Tap Share, then **Add to Home Screen**, then Add.
3. Open it once from the Home Screen while online and wait for "Saved on this phone" at the bottom left. After that it works offline.

No Mac, Xcode, developer account or renewals are involved. New versions arrive on their own the next time the app is opened online.

## Controls

Drag to turn the vehicle, pinch to zoom, double-tap to reset. **Inspect** hides the panels. If the phone's rotation is locked, the app turns itself sideways.

## Garages

Settings, Garage chooses between three:

- **Night garage** and **Warehouse**: every vehicle is parked in one long row, and the camera travels to the one you select. Only the vehicles around the selected one are loaded; the others are pictures until you get near them.
- **Single showroom**: the original, with one vehicle at a time.

## Photos and videos

The Media tab keeps each vehicle's photos and videos on the device they were added on, in the browser's own storage (IndexedDB). Nothing is uploaded, and they work offline. They are not part of the site or this repository, so other devices do not see them, and deleting the app from the Home Screen deletes them. Keep the originals.

On an iPhone, add them from the Home Screen app: Safari has separate storage and clears it after a while.

## Bring back an older version

The models and app from before the garages are kept under the git tag `before-garages`. To restore one vehicle, for example the IS 250, then publish:

```
git checkout before-garages -- app/src/vehicles/lexus-is250-2006
```

## Garages

Settings, Garage chooses between three:

- **Night garage** and **Warehouse**: every vehicle is parked in one long row, and the camera travels to the one you select. Only the vehicles around the selected one are loaded; the others are pictures until you get near them.
- **Single showroom**: the original, with one vehicle at a time.

## Bring back an older version

The models and app from before the garages are kept under the git tag `before-garages`. To restore one vehicle, for example the IS 250, then publish:

```
git checkout before-garages -- app/src/vehicles/lexus-is250-2006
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

Create `app/src/vehicles/<id>/` with four files. Nothing needs registering, and no app code changes.

| File | What it is |
| --- | --- |
| `vehicle.json` | Name, year, category, specs, ownership, notes, credit. Copy the Sequoia's. |
| `model.glb` | The model: metres, ground at 0, centred, front facing +Z (glTF) |
| `shadow.webp` | The baked floor shadow, 8 × 8 m |
| `thumb.webp` | The picture in the strip |

The last three come from the Blender pipeline:

1. Put the downloaded original in `assets/original/` (it is not committed) and record it in `docs/ASSETS.md`.
2. Write `blender/vehicles/<name>.py` with `build(root, materials)` that returns the objects: metres, Z up, front towards -Y. `toyota_sequoia_2003.py` is a full example; a model that is already good only needs scaling, centring and materials from the palette in `blender/vehicle.py`.
   Helpers for scaling, repainting textures and adding tyres are in `blender/convert.py`. Set `PAINT` in the script for the vehicle's own colour.
3. Run `blender\build-vehicle.ps1 <name> <id>`, adding `-Simplify` for models over about 150,000 triangles.
4. With `npm run dev` running, run `node scripts/cards.mjs` in `app`. It takes the pictures the garages show in passing (needs Microsoft Edge). Until then a new vehicle's bay is empty while the camera passes.
4. With `npm run dev` running, run `node scripts/cards.mjs` in `app`. It takes the pictures the garages show in passing (needs Microsoft Edge). Until then a new vehicle's bay is empty while the camera passes.

Motorcycles work the same way; use `"drive": "Chain"`, `"Belt"` or `"Shaft"`, and copy `dist` and `aim` from the Ninja so the camera moves closer. Aim for under 300,000 triangles and 3 MB per vehicle.

Ownership details and notes are plain text in `vehicle.json`. The site is public, so leave out anything private.

## Folders

| Path | Contents |
| --- | --- |
| `app/` | The web app |
| `app/src/scene.ts` | Showroom rendering: camera, floor reflections, materials, quality levels |
| `app/src/garage.ts` | The two walk-through garages: gliding, loading and unloading vehicles |
| `app/src/gallery.ts`, `app/src/Media.tsx` | Photos and videos: keeping them on the device, and the Media tab |
| `app/src/garage.ts` | The two walk-through garages: gliding, loading and unloading vehicles |
| `app/src/vehicles/` | One folder per vehicle |
| `app/public/showroom/` | Baked single showroom, made by `blender/showroom.py` |
| `app/public/night/`, `app/public/warehouse/` | Baked garages, made by `blender\build-garage.ps1 night` (or `warehouse`) |
| `blender/` | Model and lighting scripts |
| `docs/` | Asset records and setup report |
| `screenshots/` | Pictures of the app |

See `PROJECT_STATUS.md` for where things stand and `TASKS.md` for what is next.
