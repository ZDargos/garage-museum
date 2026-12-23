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

## Vehicles 7 to 16

Same terms as above: all from Sketchfab, downloaded 23 December 2026, Creative Commons Attribution 4.0, credited in the app, originals not committed. **All are edited models, not scans or factory data.**

| Vehicle | Based on | Original size |
| --- | --- | --- |
| 1992 Toyota MR2 | "Toyota MR2 SW20 Rev 2 (1993)" by Nominous (@nominous), https://sketchfab.com/3d-models/toyota-mr2-sw20-rev-2-1993-2f371671ca984abea31e0f851e62918b | very heavy, thinned to about 261,000 used |
| 1999 Kawasaki ZX-7R | "Honda VFR 400" by ROY (@roy.3dartist), https://sketchfab.com/3d-models/honda-vfr-400-2c5b7dfb22e94b3cbdd6abcba9aea222 | about 110,000 |
| 2006 Chevrolet Cobalt SS | "Pontiac G5" by David_Holiday, https://sketchfab.com/3d-models/pontiac-g5-14c7c5d33a264a9c8de921aa77487941 | low-polygon |
| 1991 Mitsubishi 3000GT (beige) | Same as the 1991 VR-4 above | 94,784 |
| 2006 Lexus IS 250 | "Lexus IS250 MK2 2005-2013" by Merc_TV (@szymonpasterczyk), https://sketchfab.com/3d-models/lexus-is250-mk2-2005-2013-faf4d531105b4a6d961214646344cb0f | about 150,000 used |
| 2001 Kawasaki ZX-9R | "Honda VFR 800F" by clidey71, https://sketchfab.com/3d-models/honda-vfr-800f-3ee36c80f8454e68ae8a9377da45d235 | thinned to 136,000 |
| 2005 Pontiac GTO | "Pontiac GTO 2004-2006" by Merc_TV (@szymonpasterczyk), https://sketchfab.com/3d-models/pontiac-gto-2004-2006-18d92a999e6343bc8204c279cccd5d7d | about 165,000 used |
| 2001 Dodge Ram 1500 | "Dodge Ram 1500" by David_Holiday, https://sketchfab.com/3d-models/dodge-ram-1500-5b3898052ca64641ab1857a638551039 | about 277,000 used |
| 1998 Suzuki Intruder 1400 | "Yamaha XV1000" by RusikMDLR (@RusikBBK), https://sketchfab.com/3d-models/yamaha-xv1000-add986d4e12240d197482ebba4068160 | about 150,000 |
| 2003 Ford Mustang Cobra | "Ford Mustang SVT Cobra R" by David_Holiday, https://sketchfab.com/3d-models/ford-mustang-svt-cobra-r-1968b428dddc4f8ab460f62cc99f8e5e | 13,500 |

What changed, and what is not exact:

- **MR2** (`toyota_mr2_1992.py`): thinned out, add-on front lip removed, new materials and tyres. The tail lamps are the later Japanese shape, and the wheels are the source's.
- **ZX-7R** (`kawasaki_zx7r_1999.py`): **a Honda VFR400R underneath**, scaled to the ZX-7R's wheelbase. Repainted, lettered, black wheels, new chain, silencer moved to the right. Fairing, frame and single-sided rear arm are the Honda's.
- **Cobalt SS** (`chevrolet_cobalt_ss_2006.py`): **a Pontiac G5 underneath**, the Cobalt's twin. New grille, bowties and the tall supercharged wing, all by eye. Bumpers and wheels are the G5's. Windows are dark because the source's cabin is crude.
- **3000GT, beige** (`mitsubishi_3000gt_1991_beige.py`): the red VR-4 repainted, so it has the VR-4's bodywork. The list does not give its trim.
- **IS 250** (`lexus_is250_2006.py`): new materials, tyres and brakes.
- **ZX-9R** (`kawasaki_zx9r_2001.py`): **a 2014 Honda VFR800F underneath**, so the shape is newer than a 2001 ZX-9R. Repainted, Honda markings removed, lettering added. The source page is tagged as made with AI.
- **GTO** (`pontiac_gto_2005.py`): new materials and tyres. The wheels are borrowed from the MR2 model above and are not Pontiac's design.
- **Ram** (`dodge_ram_1500_2001.py`): bed and wheelbase stretched 16 in to 154.7 in, rear door seams and handles added, bull bar, roll bar and side steps left out. Overall it is still about 1.5 ft shorter than the real truck, and the wheels are the source's.
- **Intruder 1400** (`suzuki_intruder_1400_1998.py`): **a Yamaha XV1000 underneath**, scaled to the Intruder's wheelbase, painted, backrest left out. Engine, tank and wheels are the Yamaha's.
- **Mustang Cobra** (`ford_mustang_cobra_2003.py`): from the 2000 Cobra R. Body rounded off, race wing and side pipes removed, plain spoiler, lamps and tyres added. The front bumper and hood are the Cobra R's.

Thinning (gltf-transform CLI, `weld` then `simplify`): MR2 `--ratio 0.02 --error 0.00015` for paint and lamps and `--ratio 0.01 --error 0.002` for the rest; VFR800F `--ratio 0.35 --error 0.0006`.

Colours: only the 3000GT's beige is known. The other nine are guesses and are left as "Not recorded" in the app.

Specifications are for the usual US version. Where the list does not say which engine a vehicle had, that is a guess: base MR2, supercharged Cobalt SS, base 3000GT, 5.2 L Ram, and two-wheel drive for the Ram and IS 250. Sources: Edmunds, Kelley Blue Book, cars.com, carspecs.us, bikez.com, ultimatespecs.com, mustangspecs.com.

**Doubts about where the models came from:**

- **IS 250 and GTO:** part and material names in both files match those used by the game BeamNG.drive, so they were probably made as mods for it. Parts that looked like the game's own (a tyre in the Lexus) are left out, but the uploader may not be the author of the rest. The owner decided to use them. If the maker objects, remove those two folders.
- **Pontiac G5, Ram and Mustang:** their pages do not say how the models were made. The Ram file also hides a small Audi, which is not used.
## Showroom

Made from scratch for this project by `blender/showroom.py`, including its textures and lighting. No outside assets.

## Looked at but not used

- "2002 Toyota Sequoia (Limited)", 3DModels by Vehi3d Project, 3D Warehouse. Downloaded for comparison; too simple, and its licence does not allow sharing the file by itself. Nothing from it is in the app.
- Several Sketchfab Sequoias: wrong generation, or carrying another company's watermark.

## Fonts and code

Sofia Sans Condensed and Extra Condensed (SIL Open Font License 1.1). React, Three.js, Vite and Workbox (MIT).

Vehicle and maker names are trademarks of their owners. This project is not affiliated with any manufacturer.
