# Building a vehicle generator

Start with `python3 car.py new my-car`. Each folder in `cars/` containing `car.json` and `model.py` becomes a model ID. Use lowercase letters, digits, hyphens and underscores. Start with a letter or digit. Copying with `--from classic-saloon` also copies any local support files.

## Source and geometry

Use `car.json` for at least a title. Optional keys are `paint` (sRGB #RRGGBB), `max_triangles` and `wheels` (list of required assembly names). The adjustable template also reads `dimensions`. Its cabin stations are fractions of body length measured from the midpoint, negative towards the nose. All other dimensions are in metres. The preset's validation applies to that template only. Replace it for unconventional proportions. Remove `dimensions` in a bespoke design or retain length, width, height and wheelbase as targets for automatic checks within 30 mm overall and 2 mm on wheelbase.

The build frame has **+Z up, −Y forward and +X on the left**. Place the road at z=0. The export rotates the car around Z then converts to glTF. The resulting **GLB has +Y up, −X forward and +Z on the left**. A build point (x,y,z) becomes (y,z,x). The saved Blender file uses −X forward, −Y left and +Z up.

| Hook in model.py | Contract |
| --- | --- |
| `materials()` | Return a dict of Blender materials. Begin with `finishes.materials((.1,.2,.3))` in linear RGB or provide your own. The optional paint override uses the paint key. |
| `loft()` | Return the uncut surface for rapid diagnostic tools. Use the same surface factory in build(). The tools call it without arguments, so don't use this name for a helper. |
| `build(M)` | Return the surface, parameter coordinates, labelled triangles and a dictionary mapping each part name to a list of mesh objects. |
| `dress(b, dom, groups, parts, M)` | Add details to those lists, then return a dict with a build-space pivot for each assembly. The body defaults to the origin. |
| `hinges()` | Optional dict of part names to glTF extras. For example `{'hatch': {'hinge_axis': [0,0,1], 'hinge_angle': 1.1}}`. Use a unit axis and a full-open angle in radians. A zero angle fixes the panel. |

The exporter requires a `body`. Use `wheel_FL`, `wheel_FR`, `wheel_RL`, `wheel_RR` for the standard layout. For vehicles with a different axle count, specify their wheel names in car.json. Add as many other parts as appropriate. For a `steering_wheel` assembly, set `WHEEL_TILT` in radians above horizontal. Front and rear doors named `front_left`, `front_right`, `rear_left`, `rear_right` plus `hood` and `trunk` have conventional default hinges. Override them for reverse-hinged or unusual panels. Use the empty parent as the pivot when importing a GLB. Quantization can reposition child geometry.

For a fully custom mesh generator, `build` can return `None, None, {}, parts` and `dress` can simply return pivots. Surface tools require a carkit surface, and cut diagnostics expect a Cutter. Saved-scene inspection and GLB export work independently of those helpers.

## Fitting and detailing

1. Save your measurements and camera JSON under `models/references/<id>/`. Supply `AXLE_F`, `AXLE_R`, `TRACK_F`, `TRACK_R`, `WHEEL_R` and `TYRE_W` for wheel-based camera fitting. Explicit 3D landmarks also work with `tools/photo_match.py`.
2. Build horizontal half-outlines with `shapes.level` and `carkit.Body`, or longitudinal sections using `carkit.SectionBody`. Interpolate station dimensions with `shapes.pchip`. The Classic Saloon uses horizontal sections with independent shoulder and deck heights. Verify side, plan and end views before spending triangles on fittings.
3. Assign windows and holes before surrounding door regions. The first matching Cutter region wins. Use `add_view` for projected outlines, `add_param` for parameter-space boundaries, then `triangulate`. Mark extra glazing regions with `GLASS_REGIONS` for the diagnostics. Derive gaskets and liners from the same boundary. Keep left and right panels separate.
4. Use `models/details.py` for wheels, seats, luminaires, seals and surface queries. Generate bespoke surfaces with `carkit.sweep`, `lathe`, `tube` and `skin_piece`. Name large panels to match `AO_WEIGHTS` in models/pipeline.py, then inspect their atlas density. For custom decals create UV layers in the order AO, Decal. Supply absolute paths derived from `Path(__file__)` to `details.image_material` for car-specific images or a filename for models/textures. Optional `PLATE_TEXTURE` selects the shared front and rear plate pair.
5. The pipeline merges by assembly, folds matte trim into vertex colours, unwraps the shared atlas, bakes AO and a contact mask, packs images and exports glTF. Set `AO_LIFT` to panel names whose closed geometry would permanently darken inspection wells. Set `AO_SKIP` to material names for thin printed inlays that should retain their contrast. Check transparent parts and turn each hinge in the viewer.
6. Read `asset.json` after export. Shadow width runs along glTF X and shadow length along Z. Position the plane at shadow_x and shadow_z, just above the road. Glass uses alpha blending, paint uses a clearcoat extension. Engine support for clearcoat, backface culling, alpha sorting and custom extras varies.

The [car-modelling skill](../.agents/skills/car-modelling/SKILL.md) contains the detailed photo and surface checks.
