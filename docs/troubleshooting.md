# Troubleshooting

Error → cause → fix, ordered by where you will meet it. Codes are the `error.code` of the JSON envelope.

## Toolchain

| Symptom | Cause | Fix |
|---|---|---|
| `CLI_UNAVAILABLE: EDA executable not found` | `lceda-pro` / `easyeda-pro` not on `PATH` | install the desktop client, add its folder to `PATH`, or set `LCEDA_EXE` to the executable |
| `doctor` → `eda: warn, CLI needs ≥ 4.1.70` | old client without the CLI bridge | update the client |
| `UV_NOT_FOUND` | uv missing | install uv, or `pcb3d verify --python <interpreter>` with a Python 3.12 that has build123d + trimesh |
| `ENCLOSURE-DEPS` in the verify report | running `run_all.py` with a bare interpreter | `npx pcb3d verify` (uv) — the 8 fab gates still ran |
| OpenSCAD renders missing | OpenSCAD not installed | install it (`winget install openscad` / `brew install openscad`) or accept the matplotlib fallback |
| `PYTHONIOENCODING` warnings on Windows | console encoding | the tool already sets it for the EDA CLI; for your own scripts use `python -X utf8` |

## EDA sessions and projects

| Symptom | Cause | Fix |
|---|---|---|
| `尚未登录，请登录后再试` on `open` | **misleading** — workspace not initialised or target folder missing | create the folder, wait 3 s, retry once (`project create` does this) |
| `NO_PROJECT` / `NO_BOARD` right after `open` | project tree still loading | retried automatically (4 × 2.5 s); then `session` + `project info` |
| `SESSION_LOST` | editor closed | just rerun the command — the session reopens |
| `EXISTS: … already exists` | project folder present | `project create --force` reuses it |
| `RELOCATE_FAILED` | the client created the project somewhere unexpected | set `LCEDA_PROJECTS_DIR`, delete the half-created folder, retry |
| Project appears twice in the client's project list | deleted folders leave registry entries; names map to uuids | use a new name |
| Gerber has two outlines | `pcb outline` adds a polyline | `pcb delete --kind polyline --layer 11` then redraw |
| `MISSDEVICE` / `MISSFOOTPRINT` in `sch drc` | first-placement binding race | `sch drc --heal` |

## Design checks

| Symptom | Cause | Fix |
|---|---|---|
| `NET-PINS` mismatch in `netlist_check.py` | a wire does not end on the pin coordinate | take coordinates from `sch pins`; never snap by hand |
| `NET-EXTRA` | a net exists that `docs/spec-nets.json` does not declare | remove it, or declare it in the spec first |
| `pcb drc` → `placement.componentsOutsideOutline` not empty | imported parts land outside the board | `pcb place` each part |
| `JLC-COPPER-EDGE` warning for a connector | body within 0.2 mm of the edge by design | confirm pads are inside (`gerber.json → copper_to_edge`) and record the waiver |
| `GER-OUTLINE-OPEN` | outline not a closed loop | redraw the outline (`--rect` always closes) |
| `GER-DRILL-OUTSIDE` / `GER-DRILL-EDGE` | hole outside or < 0.3 mm from the edge | move the hole |
| `BOM-CLASS-UNKNOWN` | BOM has no class column and no netlist/map was given | pass `--netlist` (run_all does), or `part lookup` → `--part-classes` |
| `X-STALE-GERBER` / `X-STALE-BOM` / `X-STALE-BOARD` | exports from different design states | re-export Gerber/BOM/CPL, re-run `board-json`, re-verify |
| `EXPORT_INCOMPLETE` | one export failed | inspect `error.details[]`, fix, re-export that item |

## Enclosure

| Symptom | Cause | Fix |
|---|---|---|
| `validate_board.py` → `height_source` must be one of … | overlay used camelCase | use `height_source: "property"` |
| `build.py` → `KeyError` on `kind` | build123d version mismatch | `uv sync --project .pcb3d/kit` (pinned in `kit/uv.lock`) |
| `check_fit.py` reports interference at the standoffs | board z-shift wrong (STEP z-min ≠ board bottom) | pass `--z-shift`, or fix bottom-side part models in the EDA |
| lid does not fit / lip collides | `lip_clearance` too small or `clearance_top` too small | adjust `design.yaml`, rebuild, re-check |
| `mesh.json` → not watertight | a cutout produced a zero-thickness wall | increase wall/clearance; text depth < lid thickness |
| `euler_number 0 != 2` (info) | part has through-holes | expected — informational only |

## Workflow

| Symptom | Cause | Fix |
|---|---|---|
| `pcb3d gate` refuses: `earlier stage … not passed` | out-of-order gating | finish the earlier stage or `--skipped --reason` |
| `pcb3d gate` refuses: evidence missing | path typo or file not written | `pcb3d status` lists `missing_evidence` |
| `pcb3d verify` says `updated: false` | earlier stages not passed | the report is still valid; gate earlier stages first |
| Agent claims success but `state.json` unchanged | it skipped `pcb3d gate` | ask it to follow `hw-workflow` step 6 — evidence and gate, in that order |
