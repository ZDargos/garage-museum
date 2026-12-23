# Project status

Updated 23 December 2026.

**Live:** https://zdargos.github.io/garage-museum/

**Working:** a Forza-style showroom with a 2001 Toyota Sequoia, as an installable web app.

## Checked, on a PC browser at iPhone size (852 × 393 and 393 × 852)

- Showroom, vehicle, reflections and shadow render without console errors
- Drag, pinch, double-tap, Inspect, tabs, settings and credits
- Portrait: the interface turns sideways and touch directions follow
- Switching vehicles six times leaves memory use unchanged (tested with a temporary copy)
- With the server switched off, the app opens from its own storage, vehicle included
- The published site in Microsoft Edge: saved itself, then opened after a restart with no internet

## Not checked

- **A real iPhone.** Frame rate, heat, Safari's own behaviour and Add to Home Screen are untested. PC speed says nothing reliable about the phone.

## Size

About 7 MB in total. Each vehicle adds roughly 3 MB, so 30 would be near 90 MB on the phone. The Sequoia is 273,000 triangles in 19 draw calls, and only the selected vehicle is in memory.

## Decisions

- **Web app, not native:** the only way to install permanently on an iPhone with no Mac, fee or renewals.
- **The vehicle turns, the camera does not:** room light stays put, so reflections slide over the paint.
- **Showroom light is baked in Blender:** realistic light at almost no cost to the phone.
- **Draws only while something moves:** a resting showroom uses next to no battery.
- **The Sequoia is a converted Tundra:** see `docs/ASSETS.md`.

## Limits

- iPhone web apps cannot lock rotation, so the app turns itself when the phone is upright.
- iOS may clear a web app's storage if the phone runs very low on space. Opening it online saves it again.
- Free GitHub Pages needs a public repository, so everything in it can be seen by anyone.
