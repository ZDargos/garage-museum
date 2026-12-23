# Asset records

Everything here cost $0.

## 2001 Toyota Sequoia

| | |
| --- | --- |
| Based on | "Toyota_tundra" by Jean Wally's™ (@JeanWallace10) |
| Source | https://sketchfab.com/3d-models/toyota-tundra-fd042a7c50cc4efb8a83f44a09f08ca6 |
| Licence | Creative Commons Attribution 4.0, https://creativecommons.org/licenses/by/4.0/ |
| Downloaded | 23 December 2026, 335,600 triangles |
| Local original | `assets/original/toyota-tundra-sketchfab/` (not committed) |
| Attribution shown | In the app under Settings, Model credits |

**This is a converted model, not a scan or factory data.** The first-generation Tundra Double Cab shared the Sequoia's front end and doors, so those come from the original. Changes, all in `blender/vehicles/toyota_sequoia_2001.py`:

- removed the bed, cab back wall, bull bar and aerial
- shortened the wheelbase from 140.5 to 118.1 in and matched the overall length (203.9 in)
- modelled the rear: roof, quarter panels and windows, tailgate, bumper, lights, wiper, roof rack, third-row seats
- new tyres, badges, wheel housings and materials; rebuilt shading; none of the original's textures are used
- baked ambient occlusion and floor shadow; reduced to about 273,000 triangles

Known differences from a real 2001 Sequoia: the wheels are the Tundra model's five-spoke design, the tail lights are the Tundra's shape, and details such as the tailgate trim are approximations. The silver is chosen by eye, not matched to a Toyota paint code.

A possible concern: a similar mesh was uploaded to Sketchfab by another account in 2021, so the uploader may not be the first author. The licence above is the one stated on the page used.

## Showroom

Made from scratch for this project by `blender/showroom.py`, including its textures and lighting. No outside assets.

## Looked at but not used

- "2002 Toyota Sequoia (Limited)", 3DModels by Vehi3d Project, 3D Warehouse. Downloaded for comparison; too simple, and its licence does not allow sharing the file by itself. Nothing from it is in the app.
- Several Sketchfab Sequoias: wrong generation, or carrying another company's watermark.

## Fonts and code

Sofia Sans Condensed and Extra Condensed (SIL Open Font License 1.1). React, Three.js, Vite and Workbox (MIT).

Toyota and Sequoia are trademarks of Toyota Motor Corporation. This project is not affiliated with any manufacturer.
