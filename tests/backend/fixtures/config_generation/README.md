# Config generation goldens

The expected files here were produced by the editor's TypeScript generators
(`frontend/src/features/scenario-export/model/exporters/`) at commit 0ec76c9,
run under Node with only their imports rewritten. They pin the backend port to
the editor's output byte for byte.

- `opencda/*.json` is the scenario in storage format 2; `opencda/*.yaml` is what
  `opencda.ts` printed for it.
- `golden/` holds the outputs of the other generators. Their inputs are listed in
  `golden/README.golden.ts.txt`.

The backend deliberately differs from the editor in a few places (CAV id
fallback, empty overrides, exponent numbers, escaping); those cases are tested
separately and are not covered by these files.
