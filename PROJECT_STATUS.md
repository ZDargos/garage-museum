# Project status

Updated 23 December 2026.

**Live:** https://zdargos.github.io/garage-museum/

**Working:** all 41 vehicles as an installable web app, in three Forza-style garages chosen in Settings: a night garage and a warehouse, where the camera travels along one long row, and the original single showroom.

## Checked, on a PC browser at iPhone size (852 × 393 and 393 × 852)

- Showroom, vehicle, reflections and shadow render without console errors
- Drag, pinch, double-tap, Inspect, tabs, settings and credits
- Portrait: the interface turns sideways and touch directions follow
- Walking past all 41 vehicles twice leaves memory use unchanged; so does switching through them in the single showroom
- Changing course midway, the short way round from 1 to 41, a vehicle that is not saved yet, and switching garages
- With the server switched off, the app opens from its own storage, vehicle included
- The published site in Microsoft Edge: saved itself, then opened after a restart with no internet

## Not checked

- **The two walk-through garages on the iPhone.** They draw up to three vehicles at once, about 750,000 triangles, where the single showroom draws one. If gliding is not smooth, Settings has Battery saver and the single showroom.

## Size

About 90 MB in total, all of it saved on the phone. Vehicles are 0.5 to 4.3 MB each. The walk-through garages keep about four vehicles in memory (three on Battery saver), the single showroom one.

## Decisions

- **Web app, not native:** the only way to install permanently on an iPhone with no Mac, fee or renewals.
- **The vehicle turns, the camera does not:** room light stays put, so reflections slide over the paint.
- **Walk-through garages are one three-bay section, repeated:** 41 bays cost no more than three. Vehicles the camera flies past are small pictures; real models load only around the selected one.
- **Showroom light is baked in Blender:** realistic light at almost no cost to the phone.
- **Draws only while something moves:** a resting showroom uses next to no battery.
- **Most vehicles are edited versions of close relatives** (the Sequoia was a Tundra, the Cobalt a Pontiac G5, several motorcycles are other makes; the Ninja H2 is only a stand-in): see `docs/ASSETS.md`.

## Limits

- iPhone web apps cannot lock rotation, so the app turns itself when the phone is upright.
- iOS may clear a web app's storage if the phone runs very low on space. Opening it online saves it again.
- Free GitHub Pages needs a public repository, so everything in it can be seen by anyone.
