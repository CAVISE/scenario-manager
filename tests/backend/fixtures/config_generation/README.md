# Config generation goldens

The expected files here were produced by the editor's TypeScript generators
(`frontend/src/features/scenario-export/model/exporters/`) at commit 0ec76c9,
run under Node with only their imports rewritten. They pin the backend port to
the editor's output byte for byte.

- `opencda/*.json` is the scenario in storage format 2; `opencda/*.yaml` is what
  `opencda.ts` printed for it.
- `golden/` holds the outputs of the CARLA, Veins, Artery, CAPI, MPC and Sionna
  generators; `golden/sample.json` and `golden/custom.json` are their scenarios
  and `golden/README.golden.ts.txt` the Node script that printed them.
- `sumo/` holds a Town01 scenario and what `sumo.ts`/`sumoNetwork.ts` printed
  for it; `sumo/golden_sumo.ts.txt` regenerates them.

The backend deliberately differs from the editor in a few places (CAV id
fallback, empty overrides, exponent numbers, escaping); those cases are tested
separately and are not covered by these files.
