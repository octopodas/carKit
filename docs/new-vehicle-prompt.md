# New vehicle generation prompt

Copy the block below and replace the bracketed fields. Use “unknown” for missing specifications and “none” for optional limits.

```text
Build a detailed, editable 3D model of [year, make, model, generation,
body style, trim and market] in this carKit checkout.

Model ID: [my-car]
Reference folder: models/references/[my-car]/
Primary reference: [filename or description]
Exterior and interior finishes: [paint, trim and upholstery]
Steering side: [left or right]
Opening panels: [doors, bonnet, boot and other moving parts]
Intended use and viewing distance: [e.g. close-up desktop viewer]
Target engine and performance limits: [engine, triangle and size budgets]
External research: [use supplied files only / allow additional research]
Review mode: [complete autonomously / pause after the silhouette draft]

Follow AGENTS.md, the project’s car-modelling skill and docs/modelling.md.
Run the project preflight and list existing models. Create a dedicated
generator in cars/[my-car]/. Preserve existing models. Use the subject’s
own proportions and details. Remove any inherited badges or markings.
Run Blender in a separate background process through car.py.

1. Establish the reference measurements

Inspect all supplied images and notes. Confirm the exact variant. Record
dimensions, sources, conflicts and assumptions in the reference folder’s
README.md. If research is allowed, prefer factory specifications and
photographs of the exact variant. Keep raw reference images local.

Establish wheelbase, track widths, wheel centres, loaded tyre radius,
ground clearance, overhangs and overall dimensions. Distinguish body width
from width including mirrors. Calibrate drawings independently and account
for camera perspective in photographs. Reserve a three-quarter view for
validation when possible.

2. Fit the body before detailing

Build a draft. Match the silhouette, stance, arches, roofline, shoulders,
pillars, windscreen and glazing. Compare matching camera views and use
silhouette overlays where practical. Where a photograph shows the horizon
mirrored in the paint, match the reflection too, since outlines cannot show
how a panel curves. Correct discrepancies and rebuild.
Check smooth reflections, consistent panel gaps and realistic edge thickness.

If I requested a checkpoint, show the draft from the side, front and
three-quarter angles with the largest remaining discrepancies. Wait for
my feedback before detailing. Otherwise continue through final validation.

3. Model the details

Reproduce the grille, lights and reflectors, bumpers, vents, seals,
mouldings, handles, mirrors, wipers, badges and lettering. Match the
wheel design, fasteners, tyre profile, tread and visible brakes.

Build the cockpit with instruments, controls, steering wheel, pedals,
gear selector, seats, upholstery, door cards and floor trim. Model the
applicable engine or drivetrain, cooling, wiring, hoses, suspension,
exhaust, underbody and luggage compartment. Use the references to decide
what belongs on this vehicle. Document inferred details.

Give each wheel, steering wheel and opening panel an independent pivot.
Model the surfaces revealed when panels open. Check travel on each side.

Use physically plausible paint, glass, chrome, rubber, metal and interior
materials. Create instrument and badge textures as needed. Spend geometry
on visible forms and highlights while respecting the stated budget.

4. Inspect, refine and deliver

Run draft and final builds and checks. Bake ambient occlusion and contact
shadows. Inspect both GLBs, the packed Blender file and studio previews.
Compare the exported model with the references, including the reserved
view. Inspect the cockpit, engine bay, wheels, underside and open panels.
Correct visible defects and repeat the affected checks.

Run npm test and node tests/viewer.mjs. Start the local viewer and verify
the finished model loads. Share the viewer URL and links to the editable
source, Blender file, portable and compressed GLBs, shadow mask, asset
report and studio renders. Provide a four-view sheet plus close-ups of
the cockpit, wheels, mechanical details and open panels.

Report measured versus target dimensions, triangle and material counts,
file sizes, remaining discrepancies, assumptions and untested engine
behaviour. Keep reference photos private. Do not commit, push or publish.
```
