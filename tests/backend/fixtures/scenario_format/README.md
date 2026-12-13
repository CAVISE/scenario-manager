`editor_default_settings.json` is `JSON.stringify(defaultSimConfig)` from the
editor (`frontend/src/features/scenario-export/model/constants/defaultSimConfig.ts`)
at commit 0ec76c9, run under Node. The backend defaults must stay equal to it
because a new scenario in the editor starts from its own copy.
