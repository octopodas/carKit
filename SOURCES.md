# Sources and integrations

carKit contains the procedural vehicle generator, Blender export pipeline and standalone browser viewer.

| Origin | Standalone use |
| --- | --- |
| models/carkit.py, shapes.py, details.py | Spline lofts, cuts, analytic normals, smoothing, geometry and fittings. Occupant geometry removed. |
| models/pipeline.py and finishes.py | Materials, assembly, baked lighting, glTF exports and studio previews. |
| Classic Saloon | Modelled on a 1960s Italian family saloon using a specification card that stays local. The local markings script draws the unbranded atlas. |
| Car material and panel conventions | Clearcoat, transparency and axis defaults travel with each export. No game renderer or animation controller is needed. |
| Project car-modelling skill | Local modelling workflow in .agents/skills/car-modelling with diagnostics under tools/. |

## Local dependencies

- Blender supplies bpy, bmesh, mathutils, NumPy, Cycles, Workbench and the bundled glTF 2.0 exporter. Builds use the command line in a separate process. No Blender MCP server, paid model generator, online inference service or API key is required.
- The npm lockfile pins glTF Transform and Meshopt for packing. Three.js provides OrbitControls, GLTFLoader, HDRLoader and the Meshopt decoder. Playwright is a development dependency for browser QA. The viewer serves these files from disk.
- Optional photo analysis and decal tools use Python, Pillow, NumPy and Matplotlib. The build itself uses local files.
- Lighting uses the CC0 [Kloofendal 48d Partly Cloudy Pure Sky](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) HDRI from Poly Haven.

Reference links, image credits and camera measurements live in models/references. Local product sheets and third-party photographs serve as measurements. They are excluded from Git and stay out of exported assets.

## Licence

carKit's code, documentation and bundled Classic Saloon model use the [MIT licence](LICENSE). The HDRI stays under CC0. Packages installed by npm and pip keep their own licences.

The Classic Saloon carries no real badges or brand names. Its shape follows a historic production car, and the MIT licence grants no rights a vehicle maker may hold in that design. carKit is not affiliated with or endorsed by any vehicle maker.
