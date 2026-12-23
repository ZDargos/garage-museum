# Project status

Updated 23 December 2026.

**Live:** https://zdargos.github.io/garage-museum/

**Working:** a Forza-style showroom with the first six of 41 vehicles, as an installable web app. Waiting for the owner's review before adding more.

## Checked, on a PC browser at iPhone size (852 × 393 and 393 × 852)

- Showroom, vehicle, reflections and shadow render without console errors
- Drag, pinch, double-tap, Inspect, tabs, settings and credits
- Portrait: the interface turns sideways and touch directions follow
- Switching through all six vehicles and back leaves memory use unchanged
- With the server switched off, the app opens from its own storage, vehicle included
- The published site in Microsoft Edge: saved itself, then opened after a restart with no internet

## Not checked

- **Vehicles 2 to 6 on the iPhone.** The owner confirmed the app runs well there with the Sequoia. The new ones are lighter, but use image textures, which the Sequoia does not.

## Size

About 13 MB in total. Vehicles are 0.6 to 3.1 MB each, so all 41 should stay under 100 MB on the phone. The heaviest, the Sequoia, is 273,000 triangles in 19 draw calls, and only the selected vehicle is in memory.

## Decisions

- **Web app, not native:** the only way to install permanently on an iPhone with no Mac, fee or renewals.
- **The vehicle turns, the camera does not:** room light stays put, so reflections slide over the paint.
- **Showroom light is baked in Blender:** realistic light at almost no cost to the phone.
- **Draws only while something moves:** a resting showroom uses next to no battery.
- **Most vehicles are edited versions of close relatives** (the Sequoia was a Tundra, the Ninja a Honda): see `docs/ASSETS.md`.

## Limits

- iPhone web apps cannot lock rotation, so the app turns itself when the phone is upright.
- iOS may clear a web app's storage if the phone runs very low on space. Opening it online saves it again.
- Free GitHub Pages needs a public repository, so everything in it can be seen by anyone.
