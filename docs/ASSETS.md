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

## Vehicles 2 to 6

All five sources are from Sketchfab, downloaded 23 December 2026, under Creative Commons Attribution 4.0 (https://creativecommons.org/licenses/by/4.0/). Credits are shown in the app under Settings, Model credits. Originals are in `assets/original/` (not committed). **All are edited models, not scans or factory data.** Each also got baked ambient occlusion, a floor shadow and compression.

| Vehicle | Based on | Original size |
| --- | --- | --- |
| 2000 Toyota Celica GTS | "2002 Toyota Celica" by iammoney45, https://sketchfab.com/3d-models/2002-toyota-celica-9cb69481170c498b8c97d40e6d54ce13 | 39,784 triangles |
| 1995 Mitsubishi 3000GT SL | "1999 Mitsubishi 3000gt" by Randomness (@throwbackthursdaymodels), https://sketchfab.com/3d-models/1999-mitsubishi-3000gt-51bd360e553741caa77b8f85eaf184b1 | 57,155 triangles |
| 1991 Mitsubishi 3000GT VR-4 | "Mitsubish GTO" by jeevanpattar, https://sketchfab.com/3d-models/mitsubish-gto-d6e7bdf4f3234fba8c1f131ac276557a | 94,784 triangles |
| 2003 Mitsubishi Eclipse GT | "2003 mitsubishi eclipse" by zairiq-zairiq-123-pixar-cars-bfdi (@zairiqzairiqpixarcarsbfdi), https://sketchfab.com/3d-models/2003-mitsubishi-eclipse-6b06480bdc7144a8b03a572041408138 | 7,970 triangles |
| 2009 Kawasaki Ninja 500 | "Honda CBR 600 F2 - 1991" by S.York-Designs (@sebastianyorkdesigns), https://sketchfab.com/3d-models/honda-cbr-600-f2-1991-155034cdf4064951ae67e95e67719ea9 | 1,498,144 triangles |

What changed, and what is not exact:

- **Celica** (`toyota_celica_2000.py`): new paint, materials, tyres, brakes and wheel wells. Windows are dark because the source has no cabin. The seven-spoke wheels are the source's.
- **3000GT SL** (`mitsubishi_3000gt_1995.py`): repainted; one wheel was missing and the rest were aftermarket, so all four come from the GTO model below. The source is a 1999 car, so the bumper, headlights and rear wing may be later than a 1995 car's.
- **3000GT VR-4** (`mitsubishi_3000gt_1991.py`): repainted from purple, GTO lettering removed, cabin mirrored to left-hand drive, door mirrors taken from the 1999 model above.
- **Eclipse GT** (`mitsubishi_eclipse_2003.py`): body rounded off, repainted from red, GTS badge changed to GT, sample plate blanked, new tyres, brakes and wheel wells. Windows are dark because the source has no cabin.
- **Ninja 500** (`kawasaki_ninja_500_2009.py`): **a Honda underneath.** Thinned to about 197,000 triangles, repainted, Honda markings removed, Kawasaki lettering and a second silencer added. The fairing, headlight, frame, wheels and centre stand are the Honda's shapes. The source page says it was made with AI.

Colours: only the VR-4's red is known. The rest are guesses, chosen by eye, and are left as "Not recorded" in the app.

A possible concern: the pages for the 3000GT and GTO models say nothing about how they were made, so the uploaders may not be the first authors. The licences above are the ones stated on the pages used.

## Showroom

Made from scratch for this project by `blender/showroom.py`, including its textures and lighting. No outside assets.

## Looked at but not used

- "2002 Toyota Sequoia (Limited)", 3DModels by Vehi3d Project, 3D Warehouse. Downloaded for comparison; too simple, and its licence does not allow sharing the file by itself. Nothing from it is in the app.
- Several Sketchfab Sequoias: wrong generation, or carrying another company's watermark.

## Fonts and code

Sofia Sans Condensed and Extra Condensed (SIL Open Font License 1.1). React, Three.js, Vite and Workbox (MIT).

Vehicle and maker names are trademarks of their owners. This project is not affiliated with any manufacturer.
