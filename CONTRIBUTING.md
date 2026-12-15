# Contributing to carKit

Bug reports, fixes, documentation and new cars are welcome. For anything larger than a small fix, open an issue first so we can agree on the approach before you spend time on it.

One person maintains carKit in their spare time. Replies can take a while, and some good ideas will be turned down to keep the project small.

## Set up

Install the versions listed in the [README](README.md), then run:

```sh
npm ci
python3 car.py doctor
npm test
```

## Make a change

1. Fork the repository and create a branch from `main`.
2. Keep each pull request to one topic.
3. Run the checks for the files you touched.
4. Open the pull request and fill in the template.

| You changed | Run |
| --- | --- |
| Anything | `npm test` |
| `cars/` or `models/` | `python3 car.py build <id> --draft` and `blender -b --factory-startup --python-exit-code 1 --python tests/models.py` |
| `viewer/` | `npx playwright install chromium` once, then `node tests/viewer.mjs` |

Use `classic-saloon` as the ID when you change shared code in `models/`. GitHub runs only `npm test`, so say in the pull request which Blender and browser checks you ran.

## What belongs in a pull request

- **Source files only.** Leave out everything under `build/`. The maintainer rebuilds the Classic Saloon exports from reviewed source. If you ran a final build of it, undo it with `git restore build/final`.
- **No reference photos, brochures or blueprints.** Put your measurements and links in `models/references/<id>/` as Markdown, JSON or CSV.
- **No real badges or logos.** Draw generic ones, as the Classic Saloon does.
- **Only material you may share.** Add every texture, font or HDRI you didn't make to [SOURCES.md](SOURCES.md) with its link and licence. It must allow modification and commercial use, such as CC0 or CC BY. Meshes taken from games, stores or other artists are not accepted.

AI tools are fine to use. You are responsible for the result, so run the checks and be ready to explain the change.

## Add a car

Open a "New car or feature" issue first. Then follow the [new vehicle guide](docs/new-vehicle.md) and the [model contract](docs/modelling.md). The pull request needs:

- `cars/<id>/` with `car.json`, `model.py` and any support files it reads.
- `models/references/<id>/README.md` naming your sources, the measurements you used and the details you guessed.
- The front and rear images from `python3 car.py build <id> --preview`, pasted into the description.

## Licence

carKit uses the [MIT licence](LICENSE). By opening a pull request you confirm that you have the right to submit the work and agree to release it under the same licence.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](SECURITY.md).
