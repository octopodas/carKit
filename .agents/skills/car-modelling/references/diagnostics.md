# Diagnosing a car's look: causes, measurements and the numbers so far

Most numbers come from four test cars that aren't in this repository: a mid-engined coupe, a small van, an open roadster
and a four-door concept. Use them to judge what a good or bad result looks like, not as targets for your car. Numbers without a name
are the coupe's, measured 2026-10-10 with the scripts in `tools/` (cut triangles are the cutter's, before details;
exported totals are the GLB's).

## 1. Zigzag reflections: shading normals, not the surface

The game shades with the analytic skin normal at each vertex (custom split normals), interpolated across the triangle.
Between vertices the interpolated normal strays from the true one by about `h² · |n''| / 8` (h the edge length, n'' the
normal's second derivative along it). That error is not the problem in itself; its *pattern* is. With scattered Steiner
points (Poisson-thinned by curvature), neighbouring triangles get different errors, so a reflected straight line steps
from triangle to triangle: a zigzag. With vertices on the loft's own parameter lines the error varies smoothly along each
row, and the reflection bends smoothly instead.

**Measuring it** (`skin_dev.py --checks normals`): seven barycentric samples per triangle; for each, the shaded point on
the flat triangle is pulled back to the nearest point on the skin (Gauss–Newton in (theta, t)) and the interpolated
normal compared with the skin's normal there (not at the interpolated parameter, which on a stretched patch is another
point of the skin). The worst sample is the triangle's error, in mrad. `seam` splits out triangles
straddling a loft seam (a feature line or a section): the loft is only C1, so its normal kinks there and those triangles
always score high.

**Telling surface from mesh**: `--zebra … --dense` renders the cut mesh and a dense isoparametric mesh (24 samples per
patch side) of the same skin with the same cameras. What both show is the surface (the section kinks); what only the cut
mesh shows is the triangulation.

**The fix**: `Cutter(grid=eps)` → `carkit.aligned_points(b, eps, hmin, hmax, cons)`. Per patch (one feature line to the
next, one section to the next) it computes the need along each direction from the normal's second derivative inside the
patch (zeroed on the seams, where the kink is not the patch's), spaces rows and columns so `h = sqrt(8·eps/|n''|)`
clipped to `[min_spacing, spacing]`, runs them onto the seam lines (which take the finer neighbour's samples), drops
points within half their spacing of a cut (or `hmin/2`), and thins points crowded at the poles. Cuts are sampled every
2 mm for that clearance. Labels are found by `classify_all` (vectorised, bit-identical to `classify`).

### The sweep (test coupe, cut triangles, p95 mrad)

| Mesher | Cut tris | Skin | Windscreen | Door glass | Door | Bonnet | Engine cover | Triangulate |
|---|---|---|---|---|---|---|---|---|
| scattered, `curvature_angle` .12 (before) | 32.4k | 33 | 24 | 27 | 27 | 42 | 33 | 90 s |
| scattered, .06 | 42.8k | 33 | 13 | 15 | 26 | 25 | 30 | 113 s |
| scattered, .04 | 62.5k | 31 | 9 | 13 | 28 | 14 | — | 166 s |
| grid 5 mrad, 45 mm max edge (`spacing`) | 37.8k | 11 | 5.8 | 13 | 17 | 7.6 | — | 9 s |
| grid 4 mrad, 45 mm | 40.6k | 11 | 5.1 | 11 | 14 | 6.8 | — | 9 s |
| **grid 3 mrad, 35 mm (shipped)** | **49.7k** | **8.8** | **3.6** | **7.9** | **12** | **5.3** | **6.3** | **6 s** |

The wider-edged variants (45–50 mm) were visibly worse in the zebra than 35 mm. Exported, the coupe went 154.8k → 188.7k triangles
(GLB 2522 → 2752 KB); uncapped fps stayed within round-to-round noise. Its build fell from about 190 s to 95 s
(vectorised labelling).

The Classic Saloon (`Body`, creases as close level pairs) showed the same gain. An early version with scattered points
had bonnet p95 247, door 231, skin 77, rear door glass 88 mrad (32k cut triangles); with `--set grid=.003` 26, 14, 13,
12.5 (59k). Most of the error was on seam-straddling triangles (bonnet seam p95 602 against 152 inside). The version in
this repository uses `grid=.005`, `spacing=.048` and `metric='local'`. Measured 2026-12-15: 42.6k cut triangles, skin
21.5, doors 17, bonnet 13.4, lid 12.4 and glass up to 16.4 mrad p95, with 269k triangles in the GLB. Compare your changes
to it with these.

Things that did not help, so don't retry them blind: flipping edges toward better angles; a 3D Delaunay of the same
points; denser scattered points (above). Triangle shape was not the cause: well-shaped triangles had 15–25 mrad on the
glass.

## 2. Jagged trim: outlines and gasket rings

Outlines that pass from the sides onto the roof (the coupe's windscreen, door and door glass) are lists of pieces, each
drawn in the view that sees it and joined on the skin by `carkit.outline()`. Three things made their trim jagged:

1. **Corners between control points.** `carkit.fair()` resamples the domain outline every 2 mm along the skin and
   smooths it with a Gaussian `sigma` (2 cm by default) wide: corners become arcs of about 1.35σ (27 mm), straight runs stay put
   (median deviation 1–2 mm; the most, 11–14 mm, at the corners). A `half` outline (the windscreen, centre line to
   centre line) is closed with its mirror image first, so it meets the centre line square.
2. **Jogs where pieces meet.** If a piece runs past the point where the next one's line, carried on, crosses it, the
   joined line turns one way and back. Fairing only softens that. Fix the data: end each piece there. At the coupe's
   pillar top the windscreen's edge had come within 0.2 mm of the door's shut line; fixed, the windscreen, shut line and
   glass run parallel, 11–12 mm apart, round every corner.
3. **Coarse gasket rings.** `details.gasket()` resampled every 18 mm, so a corner turned up to 87° at one ring.
   `details.gasket(turn=...)` (`resample_turns`) keeps 18 mm on the straights and adds rings in bends so no ring turns more
   than 5°: max bend 81°/87° → 6.2°/9.0° (windscreen/door glass), +4.2k triangles. Without
   `turn` the old even spacing is used.

`skin_dev.py --checks outlines` reports each region's tightest radius (2 mm resampling, tangents over 1 cm either
side; radii under about 1 cm saturate, read them as "a corner"). `--checks trim` reports each gasket's largest bend
per ring. After fairing, check clearances: `carkit.clearance(b, inner, outer)` is the least 3D distance between two
domain outlines. The coupe's `cut()` asserts that the door glass and windscreen clear the door's gap by their gasket
radius plus half the gap; add the same check when you fair outlines. Fairing first took the door glass from 9.8 to 5.7 mm of the gap; the junction fix restored 10.1.

## 3. Smears and bands: the AO atlas

`pipeline.bake_ao` smart-projects every assembly into one 2048² atlas, shrinks each face's islands by its
`ao_weight` (from `AO_WEIGHTS`, matched on the piece's name: panels 1.0, cabin and wheels .55, glass .3, the rest .22),
packs, and bakes with Cycles. Paint at weight 1 gets about 0.10 texels/mm². A panel whose name misses the table gets
.22: about 0.005 texels/mm², twenty times coarser, and the bilinear lookup bleeds the dark gap beside it along its edge.
The coupe's `Engine cover` had always been baked that way (the table said `Engine lid`); the denser mesh made the smear
visible. `ao_density.py` flags it (checked against the model before the fix), and `model_look.py --look ao,matcap`
separates a bake smear (in `ao`, not in `matcap`) from a shading one (in both).

**A second cause, fixed 2026-12-22.** Panels at full density still showed dark dashes beside their shut lines. Cycles bakes
one assembly at a time and pads each by 8 texels, but the islands lie about 3 apart, so later assemblies painted over the
edges of earlier ones. On the four-door concept's bumper the edge texels read .18 to .33 where rays gave .98 to 1.0.
`pipeline.pad_islands` now pads once, after all assemblies are baked, into free texels only; the same texels read .95 to
.98. Cars built before that keep the dashes until their next final build.

## 4. Worked example: the van, from photographs to a skin (2026-10-10)

The reference: two studio photographs on a white backdrop, a side view (1920 × 1080) and a front three-quarter view
(1920 × 1440).

**Cameras** (`photo_match.py`). Side: hubs, tyre extremes and feet, focal fixed at 6680 px (125 mm on 36 mm, the camera
15 m off: chosen so the published length and height come out of the same photo), 1.3 px rms, camera 0.35 m up and
pitched up 2.9°. Front three-quarter: two hubs and four feet, focal solved (4011 px, 7.8 m), 3.4 px rms. Rear
three-quarter: 7.6–9.6 px whatever was tried (free focal ran away to an orthographic 235 m; free principal point did not
help): treat it as qualitative.

**Silhouette error** (model through the side camera; mm at the car's middle): the old model top mean 283, ends mean 265;
the first traced levels 31 and 53; after four rounds against the side and front views 13 and 33 (the rest is the
bumpers, overriders and wipers the skin has not got).

**Skin** (`skin_dev.py`, detailed version, cut triangles; p95 mrad of the worst panel / glass):

| Skin | Cut tris | Panels | Glass | Worst triangle |
|---|---|---|---|---|
| old (hand-set levels, scattered points) | 20.4k | 41 | 12 | — |
| traced levels, scattered points | 20.1k | 810 (folds) | 53 | 3 rad |
| traced levels, `grid=.003` | 46.4k | 89 | 7.7 | 3 rad (folds at the belt) |
| levels sampled on meridian planes | 45.2k | 13.5 | 9.7 | 0.13 rad |
| lower levels from PCHIP curves, 4 cm apart (ripples gone) | 46.3k | 37 | 47.5 | 0.59 rad |
| the same, `metric='local'` (with the swage and chin) | 47.0k | 11.2 | 9.3 | 0.048 rad |
| stronger haunch (a crisp crest), door-foot crease, C2 onset, 27 planes (shipped) | 49.7k | 10.9 | 9.3 | — |

The low-detail version: `grid=.013`, 75 mm, local, panels about 40 mrad p95 (its old skin was 40–160).

## 5. The van's profile: the tail's ledge and the wheel openings (2026-10-10)

**The ledge.** `silhouette_rows.py` on the side photograph, model minus photo at the tail (mm, + proud), built car:

| z (m) | .89–.95 | .96–1.00 | 1.05–1.17 | 1.20–1.30 |
|---|---|---|---|---|
| before | +20…+45 | +18…+41 | −16…−29 | −11…−23 |
| after  | +5…+11  | +5…+7   | −2…−18  | −9…−23 (glass inset 8 mm; unchanged) |

Cause: the belt (z .975 at the tail) and the window sill (1.005) stepped the tail's y 1.235 → 1.165, a slope of 2.3 between
slopes of .7 and 1.0. Fixed: .930 row 1.238, belt 1.199, sill 1.172 (centre line's slope −.75 … −1.06, monotone).
Skin-only (`photo_match --source skin`): within ±1 cm from z .68 to 1.43. Lid normals p95 8.3 → 4.6 mrad, rear glass
4.1 → 2.8. The lid handle stands +23…+34 mm at z .87 (was +34…+43); the photo's is flatter.

**The openings.** Traced outlines against the old circles: front shoulders 1.5 cm higher, rear 4–5 cm. The liners'
drums (x to .73) stood out of a sill at .60–.69. Cabin pieces in the wheel houses: the front cushions' outer front
corners (x .36–.58, y −.98…−.845), the rear bench's ends, the floor mat. Liner on the cut's edge: z-fought the 14 mm return flange (sawtooth); 3 mm inside: clean.

## 6. The van's haunch and sill crease (2026-10-10)

**Shape.** Doors upright to a crease at 0.51 m, turning under about 12° (2 cm at the sill; 18° put the front tyres 4 cm
proud of the sill). Haunch 3 cm proud of the doors (was 2.5–3 cm, with a 20 cm ramp that read as a soft swell), its
12 cm ramp on the traced S, crest at 0.725 m, a shelf in to the flank over 6 cm; below the crease it rolls under.

**The rings at the edge.** The ramp met each level at a different phase between meridians (dumped width grid: the
ramp's second difference hopping 135° → 141° over 0.52 → 0.745 m). 2400 side samples per level instead of 240 and
half-degree meridians changed nothing; turning the planes with the edge put the ramp on 135–137° at
every level and the column of rings down the edge went. Loops remain where the edge meets the crest's shelf (y .55,
z .73), the same place as the triangles over 100 mrad: the C1 loft's bend, not the mesh.

## 7. The four-door concept: a body fitted to reflections (2026-12-22)

The complaint was that the doors looked flat beside the photographs, where they are convex and flow into flared rear
arches. The old body was stacked analytic patches with local bumps. The new one is two cubic B-spline sheets, body and
glass, with the panels cut from them. Nine cameras were solved together. Three views were kept
out of the reflection fit and compared by eye afterwards.

**What reflections added.** The skyline mirrored in the doors should sit near 5°, whichever point is taken:

| Flank correction | Traced lines | Mirrored skyline on the doors | On the haunch |
|---|---|---|---|
| fitted to lines and shading | within about 2 mm, 4–5.5 at the tops of the shut lines | 5 to 11° | −3 to 6° |
| fitted to reflections and outlines as well | within about 2 mm | 4 to 7° | −1 to 6° |

In a second photograph the edge of the tarmac should reflect at −3.2°. The final doors give −3.2 to −4.3°. That view is
slanted, so 1° of tilt moves the reflection only 0.5 to 0.6° and the worst point is about 2° of surface angle out.

**Net spacing.** The body net's 0.32 m spacing was too coarse for the haunch. A correction grid at 70 mm followed picking
noise and rippled. At 140 × 110 mm, with smoothness asked of the finished surface, it was clean.

**Result.** Shut lines and lips within about 2 mm. Outlines within about 4 mm, up to 7 mm near the top of the rear view. The
photographs implied a car 63 mm longer than published, so the shape was fitted in their frame and mapped to size.

**After the surface was right.** The new shut lines met the old hinges in 44 places, so the bonnet and
hatch pivots, the hatch angle and several panel edges had to change. The last visible fault was the bumper corner beside the wheel. It took one shared edge for both parts, and the
wheel opening's own turn-in carried down into the bumper, to close a 3 mm gap and a 2–3 mm tooth.
