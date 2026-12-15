# Reference and surface techniques

Use the current model ID, files and camera names when following these examples. The test coupe, van and roadster
mentioned below aren't in this repository. Their numbers show what to expect.

## The loop that matters: skin_dev.py

`tools/skin_dev.py` runs the car's own `build()` up to its cutter's triangulation, with no details, bake or export,
and measures it (about 20 s for the Classic Saloon):

```sh
blender -b --factory-startup -t 0 --python-exit-code 1 --python tools/skin_dev.py -- --car classic-saloon --tag base \
    --checks normals,outlines 2>&1 | grep -E '^(CUT|NORMALS|OUTLINE|TRIM|ZEBRA|SUMMARY)'
```

- `normals`: per region (cut label), how far the mesh's interpolated shading normals stray from the skin's (mrad, p50,
  p95, max), split into triangles straddling a loft seam and those inside a patch, with edge length and the share of
  slivers. This is the number behind zigzag reflections. It is saved as `<tag>.npz`; `error_map.py` draws where it sits.
- `outlines`: each region's boundary on the skin: its tightest radius and where (build frame). A kink or jog in an
  outline shows here before a gasket is built on it. Intended corners show too (vents, param boxes, arches); compare
  with a baseline. Holes (the wheel openings) are left out unless `--labels hole` names them; their legs' feet
  under the sill are intended corners, so judge an arch by its curvature above them.
- `trim` (runs the full `build()` with real materials): every gasket tube matching `--trim`
  (default `rubber`): ring count, spacing and the largest bend at one ring, and where it is.
- `--set grid=.003 --set spacing=.035 …` overrides the car's `Cutter` arguments without editing the car. `--vs TAG`
  prints the change from an earlier run. `--labels a,b` limits the regions.
- `--zebra pillar,side` renders the cut skin as a mirror in a striped world; `--dense` adds the same views of a dense
  isoparametric mesh of the skin (the surface's own truth); `--box th0,th1,t0,t1` limits both to a domain box (its own
  edge comes out ragged). Cameras: `kit.CAMERAS` or `--camera name:px,py,pz:tx,ty,tz[:lens]`, build frame.

Output goes to `$TMPDIR/car-modelling/<car>/` (`--out` to change). Every line is tagged; `SUMMARY` gives the totals.

## Matching a reference: photo_match.py and trace.py

When the user hands over photographs ("make it look like this car"), shape comes before detail, and the photos are
measurements, not mood boards. Gather them first (a museum or auction gallery on a plain backdrop is ideal; Wikimedia
Commons for straight front and rear views: ask its API for `iiurlwidth` and use the `thumburl` it returns, since a
made-up width returns an error page). Then write a match file per photo (the top of `tools/photo_match.py` documents the
format), solve its camera and overlay the model:

```sh
blender -b --factory-startup -t 0 --python-exit-code 1 --python tools/photo_match.py -- --car my-car \
    --match models/references/my-car/side.json --tag v1 --source skin
python3 tools/trace.py OUT/side-camera.json --lines lines.json --auto top,ends,split
python3 tools/trace.py OUT/side-camera.json --pair OUT/front34-camera.json pairs.json
python3 tools/silhouette_rows.py OUT/side-camera.json OUT/v1-side-model.png --end left
```

- The match file names the photo and points whose 3D position the car module knows: hub centres, the tyres' fore and
  aft points at hub height, explicit `{"xyz", "px"}` points. A side view's points are coplanar, so give a `focal` (judge
  the distance by how much the far parts shrink); a three-quarter view with four wheels solves it. `free: ["cy"]` when a
  photo is a crop of a taller frame.
- `--source skin` (about 30 s) for shape work, `full` for details (build and dress, no bake), `blend` for a saved build.
  It prints `TOP` and `ENDS` (mm by which the model's silhouette stands above or past the photo's, plain backdrop
  only) and writes `-overlay.png` (magenta model outline, green photo outline) and `-model.png`.
- `trace.py` turns pixels into car coordinates: on a plane (`--lines`, a line per feature, the plane it lies on), or
  where two photos' rays meet (`--pair`; `mirror` when they show opposite sides, which a side view of the right and a
  three-quarter view of the left do). The rays' gap says whether both picks are the same feature: hard edges (door
  corners, lamp centres) meet within 1 cm, highlights and soft creases do not.
- Iterate the skin against all the overlays at once (three in parallel take about 40 s), then zebra it (the overlays
  cannot see ripples), then add details and compare `full` renders side by side with the photos.
- `--render` (on a built car, `--source blend`) renders it in Cycles through the solved camera, lit by the studio HDRI,
  over white, and writes `-pair.png`, the photo and the render side by side: the comparison to judge details by and to
  show the user. (Not `--cycles`: Blender's Cycles add-on parses that from the command line and stops.)
- Keep the match files, traced lines and pairs in `models/references/<car>/` with links to the photos (never the
  photos themselves, which are someone else's), so the solve can be rerun exactly.
- **Many photographs of one end of the car** (the roadster's front took five, plus the side view): `bundle.py`
  solves their cameras and the 3D places of the features seen in them together (lamp centres, the mouth's corners, a
  badge; symmetric ones seen on both sides), with the known wheel points, fixed heights or focal lengths where a photo
  cannot tell them, and horizons. A front view's points lie near one plane, so alone its distance and focal length trade
  off (the roadster's front solved anywhere from 6.4 to 15.7 m at 12 to 23 px); the side view and a measured horizon pin
  it (2 to 11 px). Measure the horizon on things of one height at different distances (lamp posts: each cuts the horizon
  at the same fraction of its height). Then `render_cameras.py` renders the model through every solved camera at the
  photo's size, so a 45 % blend with edges over the photo shows every disagreement in place (`overlay.py`); cast a photo's
  pixels onto the skin through its camera to trace outlines (`cast_skin.py`: the roadster's lamp rims, mouth, stop lamps
  and boot lid), or onto planes with `trace.py`. `bundle.py` also takes `"free": ["cx"]` (solve a cropped frame's
  principal point), an observation's own weight (`{"px": [u, v], "w": 3}`), `"loaded"` in `wheels` (the hubs' height over
  a loaded tyre's contact: heights then count from the hubs, as the model's are) and `--verbose` (residual vectors).
- **Reshaping a skin against many photographs** is a loop of seconds, not minutes: `loft_dump.py` samples the loft (no
  cut, about 2 s), `loft_view.py` draws its silhouette over every solved photograph at once (magenta, cropped; `--nowheels`
  for the body alone), and `loft_shade.py` matcap-shades it through the same cameras (about 5 s) to catch creases and
  waves a silhouette cannot show. `render_cameras.py --source skin` (about 50 s) only once it looks right.
- **Horizons:** `horizon.py top,base ...` from lamp posts (any uprights of one height on one level): each pair at
  different distances gives the row, and their spread says how far to trust it. **Picking:** `pick_grid.py` crops a
  photograph with a labelled grid in its own pixels, and circles picks to check them.

## Symptom → cause → measure → fix

| The user sees | Usual cause | Measure | Fix |
|---|---|---|---|
| Jagged or stepped trim round glass; a lump where a line turns over the roof | The outline's control points meet at corners; pieces drawn in different views jog where they join; gasket rings 18 mm apart bend up to 87° at one ring | `skin_dev --checks outlines,trim` | Fair the outline on the skin (`carkit.fair`), or for a one-view outline smooth it in that view (`carkit.smooth_closed`) and project it with `add_view(exact=True)`; end each piece where the next one's line, carried on, meets it; `details.gasket(turn=)` |
| Reflected lines zigzag ("lightning bolts") on glass or paint | Interpolated normals over scattered Steiner points: the error changes from one triangle to the next | `skin_dev --checks normals --zebra … --dense`, `error_map.py` | `Cutter(grid=eps)`: points on the patch's own parameter lines (`carkit.aligned_points`) |
| Reflections kink along a line across the car | The loft is only C1 at its sections (the surface, not the mesh) | the `--dense` zebra shows the kink too | Reshape the sections; no mesher setting helps |
| A dark smear or band along a panel's edge, often after a mesh change | The panel's piece name misses `AO_WEIGHTS`, so it bakes at .22: about 1/20 of the texels | `ao_density.py`; `model_look.py --look ao,matcap --near x,y,z` | Add the name to `pipeline.AO_WEIGHTS` |
| Glass or a gasket lands on the wrong piece; triangles go missing at a gap | An outline passes too close to the door's gap and region priority quietly hands its triangles over | `carkit.clearance` between the two outlines | Move or fair the outline; assert the clearance in the car's `cut()` |
| The car looks wrong against a reference photo (proportions, overhangs, roof, glasshouse) | Measured from a photo as if orthographic, or from published figures that disagree with the car | `photo_match.py` per photo; `trace.py` | Solve the cameras from the wheels; fit the levels to the overlays; triangulate features across the car's symmetry |
| Closed rings (bubbles) in the zebra of a level loft, or waves across the face | Level parameters (tips, widths, exponents, bulges) wander from level to level: the loft passes through each | `skin_dev --zebra` with `--dense` (both show it: the surface) | Generate the levels from smooth curves of each parameter against height (`shapes.pchip`), and space them evenly |
| Flipped normals (errors of 1–3 rad) just above a level where the glasshouse starts | Levels sampled at their own side stations: shorter sides shear the lines up the body and fold the skin | `skin_dev --checks normals`: the worst triangles' (theta, t) | Sample every level on the same vertical planes |
| Sawtooth along window bottoms and tops; the cut mesh zigzags where the dense surface is smooth; many slivers in the glass | Levels unevenly spaced (4 cm low down, 20 cm in the glasshouse): the Delaunay's one global scale squashes the sparse patches, and triangles bridge their seams | `error_map.py`: hot triangles straddle a level seam; glass p95 rises when only the lower levels changed | `Cutter(metric='local')` |
| A part sits at the car's origin in the export | An assembly whose first piece is a primitive (`rbox`: its place is in the object transform) | `--near` on the saved `.blend` | Fixed in `carkit.set_origin` (2026-10-10) |
| A faceted highlight that no mesh change moves | Unknown (open): perhaps the reflected object, perhaps the 256 px probe | viewer shots with both meshes | Compare lighting environments |

## Hard-won lessons

- **An outline drawn in a view that sees its surface edge on is ill-conditioned.** The roadster's headlamp rims were
  traced on the front photograph and projected from the front, but the rim runs back over the pod's outer side and top,
  which the front view sees edge on: a millimetre in the tracing was centimetres along the car, and the covers came out
  lumpy, low and round in every other view. Draw such an outline in the view that faces it (here a plane leaning back
  50°, the rim a Fourier curve in it, laid on the skin along its normal) and fit it to traces in several photographs at
  once by their reprojection error (nearest-point distances), keeping
  two photographs out to check it. Casting each photograph's trace onto the skin and fitting the 3D points mixed the
  cameras' 1 to 2 cm errors into the shape; a camera that disagrees everywhere is better left out. A curve laid
  on a skin inherits its tight ridges: the rim kinked where it crossed the nose's ridge, so the chrome ring follows the
  cut's edge faired in 3D (`carkit.smooth_closed` takes 3D points), within its tube's radius.
- **Clear covers bake as opaque.** Cycles' AO counts every surface, so the roadster's lamps and nacelles under their
  perspex covers baked black, and the AO map then occluded their reflections in the game: the lamp could not be seen
  at all. `pipeline.split_clear` bakes `Headlamp cover` as an object whose ray visibility is off. Check what is
  baked inside a closed part with `model_look.py --look ao` after deleting the cover's faces (a `--python` script run
  before it).
- **A crest has to be a local high point.** The roadster's rear wings matched every photograph's silhouette, yet read as
  one broad shoulder with the deck: across the deck the section's crest (`zc`) stood 4 to 7 cm under its middle (`zt`),
  so the top fell steadily outward, and a 1 cm valley could not separate them. Silhouettes cannot see this (the deck's
  middle made the side view's); the photographs' highlights and a studio rear view at deck height can. Print the
  sections' top points before and after (a few lines that import the car module with `mathutils` stubbed), and judge
  the change through the solved cameras (`tools/render_cameras.py`): Workbench renders barely show a 4 cm valley.
- **A traced outline handed to the cut as a polyline is a chain of corners.** The roadster's wheel openings went in as
  their 12 traced points: curvature peaked at 120 /m (an 8 mm radius) at every point, which read as a jagged arch in
  the game, and the wheel house (splined separately) missed the hole's edge. Spline and fair a traced outline before
  cutting (`carkit.wheel_opening`, `smooth_closed`), and build what follows the edge from that same faired outline.
- **Density doesn't cure zigzag; alignment does.** Cutting `curvature_angle` from .12 to .06 and .04 (32k → 43k and
  62k cut triangles, triangulation 90 → 166 s) left the skin at 31–33 mrad p95. The aligned grid at 3 mrad reached
  3.6–12 mrad on every panel and glass at 50k triangles, and triangulated in 6 s.
- **It is not slivers.** Flipping edges toward better angles and a 3D Delaunay both changed nothing; well-shaped
  triangles had 15–25 mrad on the glass. Measure before blaming triangle shape.
- **Fairing alone leaves jogs.** A Gaussian softens a jog where two views' pieces overlap, but the line still turns one
  way and back. Fix the data: each piece ends where the next one's line meets it.
- **Fairing moves lines.** The door glass's clearance to the door's gap fell from 9.8 to 5.7 mm when first faired; the
  junction fix brought it to 10.1. Region priority hides this silently, so assert it in the build.
