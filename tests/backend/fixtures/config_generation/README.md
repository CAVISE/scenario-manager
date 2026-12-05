# Config generation goldens

The expected files were printed by the editor's TypeScript generators
(`frontend/src/features/scenario-export/model/exporters/`) at commit 0ec76c9,
run under Node with only their imports rewritten:

- `opencda/*.yaml`: `opencda.ts` on the matching `*.json`.
- `golden/`: `golden/README.golden.ts.txt`.
- `sumo/`: `sumo/golden_sumo.ts.txt`; its header has the command line.

To regenerate, copy the script next to the generators and run it with Node.

`sumo/Town01.net.xml` is netconvert 1.27.0 on CARLA's Town01.xodr with the
options in `app/config_generation/generators/sumo/netconvert.py`.
`sumo/straight.xodr` is a one-road map for tests that run netconvert.
