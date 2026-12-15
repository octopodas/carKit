# carKit

Use the repository's `.agents/skills/car-modelling/SKILL.md` for requests to create or refine vehicles from a prompt, images, drawings or dimensions. Work in the model's own folder and follow docs/modelling.md. Preserve existing models when creating new ones. Never infer that a new design must resemble a supplied example.

Run Blender in an independent background process using car.py. Keep raw reference photographs local. Exclude characters, animation rigs, driving logic and publishing from carKit. Verify source edits with a draft and final build, inspect the GLBs and previews, and report any untested engine-specific behavior. Build outputs are regenerated. Keep edits in the source files.

Run `npm test` for the CLI and GLB regressions. Use `node tests/viewer.mjs` after UI changes.
