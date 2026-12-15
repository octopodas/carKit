# Security

## Report a problem

Please don't open a public issue. Use [private vulnerability reporting](https://github.com/octopodas/carKit/security/advisories/new) and include the steps to reproduce it. Only the latest version on `main` receives fixes.

## Cars are programs

Each `cars/<id>/model.py` is Python that runs inside Blender with your user account's permissions. Blender files can also contain scripts. Read a car's source before you build it, and only build cars from people you trust. This is how carKit works, so a `model.py` that can run code is not a vulnerability by itself.

## What counts

- The viewer accepting requests from another website or another computer.
- The viewer serving files outside its fixed list, or overwriting an existing car.
- `car.py` writing outside the project because of a crafted ID or `car.json`.
- A bundled dependency with a known vulnerability that carKit exposes.
