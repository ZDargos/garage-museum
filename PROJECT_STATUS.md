# Project status

Updated 23 December 2026.

**Live:** https://zdargos.github.io/garage-museum/

**Working:** a Forza-style showroom with all 41 vehicles, as an installable web app.

## Checked, on a PC browser at iPhone size (852 × 393 and 393 × 852)

- Showroom, vehicle, reflections and shadow render without console errors
- Drag, pinch, double-tap, Inspect, tabs, settings and credits
- Portrait: the interface turns sideways and touch directions follow
- Switching through all 41 vehicles twice leaves memory use unchanged
- With the server switched off, the app opens from its own storage, vehicle included
- The published site in Microsoft Edge: saved itself, then opened after a restart with no internet

## Not checked

- **Vehicles 7 to 41, and the Sequoia since it became a 2003, on the iPhone.** The owner confirmed the app runs well there with the first Sequoia (273,000 triangles; the 2003 has 266,000). Three are heavier: the Camaro (381,000), the Ram (336,000) and the Heritage Softail (325,000); the Elantra N is slightly heavier (295,000).

## Size

About 75 MB in total, all of it saved on the phone. Vehicles are 0.4 to 4.1 MB each. Only the selected vehicle is in memory.

## Decisions

- **Web app, not native:** the only way to install permanently on an iPhone with no Mac, fee or renewals.
- **The vehicle turns, the camera does not:** room light stays put, so reflections slide over the paint.
- **Showroom light is baked in Blender:** realistic light at almost no cost to the phone.
- **Draws only while something moves:** a resting showroom uses next to no battery.
- **Most vehicles are edited versions of close relatives** (the Sequoia was a Tundra, the Cobalt a Pontiac G5, several motorcycles are other makes; the Ninja H2 is only a stand-in): see `docs/ASSETS.md`.

## Limits

- iPhone web apps cannot lock rotation, so the app turns itself when the phone is upright.
- iOS may clear a web app's storage if the phone runs very low on space. Opening it online saves it again.
- Free GitHub Pages needs a public repository, so everything in it can be seen by anyone.
