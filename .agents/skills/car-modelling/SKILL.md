---
name: car-modelling
description: Build and refine original game car assets in carKit from a brief, photographs, a drawing or measurements. Use for new vehicles, procedural geometry, body proportions, pivots, doors, wheels, materials, glass, smooth highlights, AO baking, Blender and GLB export, or visual validation.
---

# Car modelling

Run from the carKit root. Use the local CLI and a fresh headless Blender process. Read README.md and the model contract in docs/modelling.md. The car is the deliverable. Leave character rigs, game scenes, driving logic and publishing out of the build.

## Start with the requested car

1. Read the brief and inspect the supplied images. Establish the exact year, body type, trim, wheel style, handedness, finish, opening panels, target engine and triangle limit when given. Record measured dimensions, assumptions, sources and conflicts in `models/references/<id>/README.md`. Keep photos in its ignored `photos/` directory. When additional research is authorized, prefer multiple angles of one vehicle. Keep attribution with the measurements.
2. Run `python3 car.py doctor` and `python3 car.py list`. Create a fresh source with `python3 car.py new <id> --style coupe` or a closer style. Change its dimensions and edit its own model.py. For an unusual chassis, choose a construction method and replace the template geometry. Reuse an existing model with `--from` only when its forms are useful. Never force a new car into a supplied example's layout. Remove inherited badges, markings, plates, dimensions, and other vehicle-specific details when changing identity.
3. Establish real wheel centres, loaded radius, tracks, overhangs, floor height and roofline in metres. Cross-check the scale of each view separately. Compare the body alone, then wheel arches and shoulders, then openings, then trim. Take care with ambiguous silhouettes such as the roof hiding the shoulders. Use withheld angles for a second check.
4. Choose `Body` for rings stacked from floor to roof, `SectionBody` for nose-to-tail sections, or a new surface with the same evaluation API. Wheel arches, doors, gaps and glazing share the surface. Keep hinges in the build frame and axes in the glTF frame. Separate wheels, steering, lids, doors and any moving parts. Test each side independently. Include a modelled cabin wherever an opening reveals it.
5. Give the subject its own lights, reflectors, glazing, trim, vents, badges, tyres, rims, fasteners, instruments, cabin materials and exposed mechanics. Compare close views with the references. Reserve triangles for the silhouette and visible highlights. Use a decal atlas for printed markings. Align reflection bands on both sides of shut lines.

## Measure before the final bake

Use `tools/pick_grid.py` and `wheel_fit.py` to mark landmarks. Save them in a match file. The top of `tools/photo_match.py` documents its format. Use the source photo's pixel dimensions. Supply the camera focal length for a side view. Hub and tyre points on one plane cannot constrain it. Solve many views and shared 3D points with `tools/bundle.py`, which shows a complete spec at the top. Read [photo and mesh techniques](references/techniques.md) for the full loop.

```sh
id=studio
mkdir -p "checks/$id"
blender -b --factory-startup --python-exit-code 1 --python tools/loft_dump.py -- --car "$id" "checks/$id/loft.npz"
blender -b --factory-startup --python-exit-code 1 --python tools/skin_dev.py -- --car "$id" --out "checks/$id" --tag base --checks normals,outlines
python3 car.py build "$id" --draft
python3 car.py check "$id" --draft
```

For body changes, compare a new tag with `--vs base`. Add `--zebra front3q,side --dense` to isolate the loft from the cut mesh. For lumpy trim, inspect `--checks trim`. Read [diagnostics](references/diagnostics.md) for prior measurements and remedies. The geometry probes expect a carkit.Cutter. Independent mesh generators can use the built file and camera tools instead.

## Deliver

Build with `python3 car.py build <id> --preview`. Inspect the two studio renders, then inspect the decoded GLB in `python3 car.py view`. Check orientation, wheel contacts, part labels, hinges, plausible panel travel, cockpit visibility, lamp depth, glass edges, shadows and silhouette. Use `tools/ao_density.py` and `tools/model_look.py` on the saved Blender file for shading issues. Investigate flags in context. Repeat photo matching with `--source blend` and compare against withheld views.

Run `python3 car.py check <id>` and the relevant tests. Read measured dimensions, primitives and part origins from asset.json. Report deviations, triangle counts, sizes and any unresolved limitations. Provide the source folder, Blender file, both GLBs, shadow mask and preview paths. Only claim validation actually performed. Further engine integration is separate work.
