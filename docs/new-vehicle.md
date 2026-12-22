# How to build a new vehicle from references

Use this guide to prepare a brief for Codex, review the first draft and inspect the finished model. The [sample prompt](new-vehicle-prompt.md) is ready to copy once you have chosen a vehicle and gathered references.

## 1. Choose a vehicle and a model ID

Identify the year, generation, body style, trim, market and steering side. Specify any modifications you want to keep. A different trim can change the grille, ride height, wheel design and dashboard.

Open the carKit root in Codex. Follow the [workshop setup](../README.md#open-the-workshop), then run these commands from the project root. Replace `my-car` throughout with an unused lowercase ID.

```sh
python3 car.py doctor
python3 car.py list
mkdir -p models/references/my-car/photos
```

Leave `cars/my-car/` for the agent to create. An existing ID belongs to an existing model.

## 2. Gather references

Start with a verified wheelbase and a clear side view showing both hubs and the ground. Add straight front and rear views and both three-quarter angles. For detailed work, aim for 20–40 high-resolution photographs of the same vehicle when available. A smaller set is usable. Tell the agent which views are missing.

| Priority | Suggested files under `photos/` | What to look for |
| --- | --- | --- |
| Essential | `side-left.jpg`, `side-right.jpg`, `front.jpg`, `rear.jpg` | Level camera, complete silhouette, straight wheels, minimal wide-angle distortion |
| Essential | `front-three-quarter.jpg`, `rear-three-quarter.jpg` | Shoulder curvature, corner radii, glass depth and overhangs |
| Very high | `reflections-side.jpg`, `reflections-rear.jpg` | Clean paint in an open place, with the horizon or skyline mirrored along the doors and wings. These show how far each panel curves, which outlines cannot |
| Very high | `blueprint.png`, `top.jpg`, `brochure.pdf` | Dimensioned elevations, plan shape and factory equipment |
| Very high | `dashboard.jpg`, `steering-wheel.jpg`, `seats.jpg`, `door-cards.jpg` | Instruments, controls, upholstery seams and interior colours |
| Very high | `wheel.jpg`, `lights.jpg`, `badges.jpg` | Tyre markings, spoke or slot count, lens patterns and lettering |
| High | `engine-bay.jpg`, `boot.jpg`, `underbody.jpg`, `doors-open.jpg` | Components, hinges, panel thickness and what becomes visible when opened |

Keep the original image resolution. Reserve one three-quarter photo for checking the result after fitting the other views. If you have only a specification card, identify which measurements are printed and which details the agent may infer.

## 3. Record measurements and priorities

Put your notes in `models/references/my-car/specifications.md`. Include units and sources. Leave uncertain values marked unknown. See the [Classic Saloon drawing notes](../models/references/classic-saloon/README.md) for a worked example.

- Record length, body width, width including mirrors, height, wheelbase, front and rear tracks, overhangs, ground clearance, tyre size and rim diameter.
- Name the primary reference when photos disagree. Check the scale of each drawing independently. Printed dimensions can differ from proportions measured in pixels.
- Specify paint, upholstery, opening panels, intended viewing distance, target engine and any triangle or file-size budget.
- State whether external research is allowed. For a private custom vehicle, identify the supplied images that take precedence over factory specifications.

Raw material in `photos/` stays local. Markdown, JSON and CSV notes outside that folder can enter Git. Omit private links, credentials and personal information from those notes.

## 4. Start generation

Copy the [sample prompt](new-vehicle-prompt.md) into a new Codex session at the project root. Replace the bracketed fields. Choose whether to review the silhouette before detailing or let the agent complete the full build autonomously.

If you request a checkpoint, compare the draft with the reference at the same camera angle. Give corrections using landmarks, for example “The rear arch should peak just below the door crease.” Fix wheel positions, stance, roofline and glazing before spending time on trim.

## 5. Verify the result

The agent should run these checks. You can repeat them after editing the [model source](modelling.md).

```sh
python3 car.py build my-car --draft
python3 car.py check my-car --draft
python3 car.py build my-car --preview
python3 car.py check my-car
npm test
node tests/viewer.mjs
python3 car.py view
```

Open [the viewer](http://127.0.0.1:8844) and select the baked model. Drag to orbit, right-drag to pan and scroll to zoom.

- Compare the side, front, rear and top views with the drawings. Check the reserved three-quarter view for shape errors that straight views hide.
- Open each panel separately. Look for intersections, floating handles, missing inner surfaces and light leaking through wheel wells.
- Inspect wheel contact, paint reflections, glass edges, instrument readability and shadows. Compare measured dimensions in `asset.json` with the brief. Overall width includes projecting fittings.
- Check both GLBs and the packed Blender file in `build/final/my-car/`. The model-specific CLI check covers your new export. The bundled automated GLB regression targets the Classic Saloon.

Keep edits in `cars/my-car/`. Rebuilding replaces generated files. New vehicle builds and review images are ignored by Git by default. The Classic Saloon has an explicit exception.
