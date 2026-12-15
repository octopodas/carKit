# carKit

A local workshop for building procedural game cars. Start from editable dimensions, work from a drawing, or write a new body generator. Each design owns its source files and can be rebuilt with one command.

![Blue classic four-door saloon built with carKit, seen from the front right](build/final/classic-saloon/classic-saloon-front.png)

## Open the workshop

Use Python 3.10+, Blender 5.x with Cycles and the bundled glTF exporter, and Node.js 22+ with npm. Tested on Linux with Python 3.12, Blender 5.2.2 LTS and Node.js 24.4. Set `BLENDER` to an executable path if Blender is outside your PATH.

```sh
npm ci
python3 car.py doctor
python3 car.py view
```

Open [127.0.0.1:8844](http://127.0.0.1:8844). Use **New model** to name a vehicle, choose initial proportions, set dimensions in metres and select a paint colour. **Build model** creates a source folder, runs Blender on the CPU and opens the result. Keep the server running during the bake. Each build started in the browser writes a log in `build/<id>.log`. The server binds to loopback and accepts new designs only. It never replaces an existing source.

Orbit with the left mouse button, pan with the right, and scroll to zoom. Use the grid, wireframe and camera presets to inspect the silhouette. Move individual panels and download a GLB, contact shadow or Blender file. The inspector reports actual mesh bounds including trim, which can differ slightly from the target body dimensions. The checkout includes the finished Classic Saloon. Rebuild only after editing its source.

## Build the Classic Saloon

```sh
python3 car.py list
python3 car.py build classic-saloon --draft
python3 car.py build classic-saloon --preview
python3 car.py check classic-saloon
```

The [Classic Saloon](cars/classic-saloon/) is the only supplied model. Its [drawing notes](models/references/classic-saloon/README.md) describe the four elevations, dimensions and inferred details. The local specification card is optional for rebuilding. The instrument and badge atlas ships with the model. Regenerate it with `python3 cars/classic-saloon/markings.py` using Pillow and DejaVu Sans.

## Create and refine a car

Building from photos or drawings with Codex? Follow the [new vehicle guide](docs/new-vehicle.md) and copy the [sample prompt](docs/new-vehicle-prompt.md).

Create an independent design with `python3 car.py new my-car --style saloon`. Choose `coupe`, `saloon`, `hatch` or `wagon` for starting proportions. They share a simple two-door body. Edit `cars/my-car/car.json` for dimensions, roof stations, paint and budget. Edit `cars/my-car/model.py` for the actual surfaces, windows, cabin, accessories, number of doors and mechanics. Rerun the build and refresh the viewer. A draft skips baking and compression and stays separate from the finished car. Use `--threads 8` to limit CPU usage. A build-time `--paint '#903122'` changes only that export.

For a specialized shape, start from any existing design with `python3 car.py new sprint --from classic-saloon`, or implement the [model interface](docs/modelling.md). Every folder is discovered automatically. The CLI and exporter have no vehicle registry to edit. Model modules run as Python inside Blender, so use trusted source.

For a faithful replica, supply photos and measurements to the project-local [car-modelling skill](.agents/skills/car-modelling/SKILL.md). The [model contract](docs/modelling.md) describes the source hooks. The tools in `tools/` solve cameras, trace outlines and compare silhouettes.

## Use the output

Files under `build/final/<id>/` are generated. Keep manual Blender changes in a separate file so a later build preserves them.

| File | Use |
| --- | --- |
| `<id>-portable.glb` | Portable glTF 2.0 with embedded textures. Good starting point for engine import. |
| `<id>.glb` | Meshopt-compressed version for runtimes supporting EXT_meshopt_compression and KHR_mesh_quantization. |
| `<id>.blend` | Blender scene with joined assemblies at their pivots and packed textures. |
| `asset.json` | Dimensions, counts, materials, pivots, hinge directions, steering axis and shadow placement. |
| `<id>-shadow.png` | Ground contact mask. White is strongest. Read it as sRGB and use the linear green channel for opacity. |
| `<id>-ao.png` | Baked ambient occlusion atlas. The GLBs already carry occlusion data. |
| `<id>-front.png`, `<id>-rear.png` | Optional studio renders from `--preview`. |

Drafts go to `build/drafts/<id>/`. Their GLB is uncompressed. The workshop validates the actual decoded mesh before replacing previous exports. Assets contain no driver, skeleton, animation clips or game code. A host engine can rotate each named pivot using node extras or asset.json.

## Tools and tests

- Optional system Python packages for tracing, plots and decal generation are listed in `requirements.txt`. Blender has its own NumPy.
- Run `blender -b --factory-startup --python-exit-code 1 --python tests/models.py` to smoke-test the registered sources and palettes. Run `npm test` for source creation and export tests. Build `classic-saloon` first to include the GLB regressions. For browser tests install the matching Chromium with `npx playwright install chromium` and run `node tests/viewer.mjs` with at least one full build. The optional `CREATE_TEST_MODEL` variable gives the test a new model name and triggers a real bake.
- See [sources and integrations](SOURCES.md) for what is bundled, local and optional.

## Contribute

Bug reports, fixes and new cars are welcome. Start with the [contributing guide](CONTRIBUTING.md). Cars run as Python on your computer, so read the [security notes](SECURITY.md) before building one from someone else.

## Licence

carKit and the bundled Classic Saloon model are available under the [MIT licence](LICENSE). The car is modelled on a 1960s Italian family saloon and carries no real brand. carKit is not affiliated with any vehicle maker. See [sources](SOURCES.md) for third-party material.
