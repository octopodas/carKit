# Classic Saloon, mid-1960s four-door

The supplied `specification-card.jpeg` (2336 × 1752 pixels, kept local) is the visual source. It shows an Italian family saloon in medium blue, with a 1,197 cc OHV inline four, 4-speed manual and four disc brakes. No reference pixels are included in the exported meshes or their textures. The badges, rear lettering, instruments and radio use generic artwork with no brand names.

## Calibration

The printed values take priority over the grid. These are illustrated orthographic views with unequal horizontal and vertical scales. A single perspective camera fit would distort the proportions.

| Drawing | Pixel landmarks on the original sheet | Mapping |
| --- | --- | --- |
| Side | Axle centres (364,775) and (1021,775), road 853, roof 458, bumper tips 200 and 1291 | 657 px per 2,420 mm horizontally, 395 px per 1,420 mm vertically |
| Front | Centre 1808, body edges 1577 and 2040, lamp centres 1634 and 1982 at 678 | 463 px per 1,625 mm, 1,330 mm front track |
| Rear | Centre 1808, tail lamp centres 1652 and 1964 at 1254, road 1438 | 463 px per 1,625 mm, 1,300 mm rear track |
| Plan | Centreline 1250, edges 1042 and 1460, cowl 460, header 582, backlight 996–1093 | 418 px per 1,625 mm across the car, 1,091 px per 4,030 mm along it |

The wheel fit on the bright hubcap circles gave (363.9,774.0) and (1020.6,774.0), radius 31 pixels. The model uses a 290 mm rolling radius, 160 mm tyre width and roughly 114 mm cap radius. Axles are at −1.410 and +1.010 m, giving 605 mm front and 1,005 mm rear overhang. The drawing dimensions the wings separately from the protruding driver’s mirror. The workshop measures the bounding box of all fittings.

The B pillar, four windows, door contours and arches use local image coordinates in `cars/classic-saloon/model.py`. The two sides share this geometry. The mirror, rear reflector, exhaust and steering gear follow the asymmetry in the drawings. Plates are blank as illustrated. Sky reflections and lighting affect the medium blue finish.

## Interpretation

The card shows the steering position and part of the seat profiles. Dark marine vinyl, dashboard faces, radio, woodgrain colour, gear lever and individual controls are period interpretations. The engine bay, gearbox, rear axle, suspension, underside, spare wheel and tool case are visual reconstructions. The card supplies no internal drawings or component dimensions. The model uses a front-pivoting bonnet and a boot lid hinged below the rear window. Moving panels and wheels have separate pivots. There is no physical simulation or vehicle rig.

Rebuild with `python3 car.py build classic-saloon --preview`. Inspect both exports with `python3 car.py check classic-saloon`.
