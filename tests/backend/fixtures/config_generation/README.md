# Config generation fixtures

The expected files are the generators' output for the inputs next to them:

- `opencda/*.yaml`: the matching `opencda/*.json` scenario.
- `golden/`: default settings and `golden/custom.json`.
- `sumo/town01.*`: `sumo/town01.json` with `sumo/Town01.net.xml`.

When a generator change is intended, check the new output and write it over
the file.

`sumo/Town01.net.xml` is netconvert 1.27.0 on CARLA's Town01.xodr with the
options in `app/config_generation/generators/sumo/netconvert.py`.
`sumo/straight.xodr` is a one-road map for tests that run netconvert.
