---
name: board-interface
description: "Generate, review, and validate enclosure/board.json - the PCB-to-enclosure contract (outline, thickness, mounting holes, component heights, connector edges and cutout sizes, keepouts) - and export the PCB STEP that fit checks consume. Use when PCB placement is final and DRC-clean and the project moves toward any enclosure, case, shell, box or lid (外壳 / 3D打印 preparation), when board.json fails validate_board.py, when component heights are heuristics or connectors lack an edge, or when sizing connector cutouts from datasheets. Keywords: board.json, board interface, PCB STEP, enclosure, shell, case, box, lid, 外壳, 3D打印."
license: Apache-2.0
compatibility: "Requires Node >= 20 (tools/lceda) and Python 3.12 managed by uv (`uv sync --project .pcb3d/kit`); validate_board.py is stdlib-only and also runs with plain `python`."
metadata:
  author: pcb3d-agent
  version: "0.1.0"
---

# board-interface

Produce and validate `enclosure/board.json` (schema `pcb3d/board.v1`) plus the PCB STEP.
This is the contract every downstream enclosure tool reads: `build.py`, `check_fit.py` and
`validate_board.py` all consume it. Runs after PCB placement/routing/DRC are final
(workflow stage `board-interface`, before `enclosure-design`).

## Read this first

| Task | Go to |
|---|---|
| Generate or regenerate board.json, overlay workflow | this file + [references/overlay.md](references/overlay.md) |
| Meaning of every field, enums, bbox/center conventions | [references/board-json-schema.md](references/board-json-schema.md) |
| Decide connector `edge`, set cutout `size`/`depth` from a datasheet | [references/connectors-and-edges.md](references/connectors-and-edges.md) |
| Export / sanity-check the PCB STEP | [references/step-export-notes.md](references/step-export-notes.md) |
| Example board + overlay pair | `examples/enclosure-recipes/board.example.json`, `board-overlay.example.json` |

Glossary: enclosure 外壳, shell 壳体, lid 盖, cutout 开孔/让位孔, keepout 禁布区,
mounting hole 安装孔, standoff 支撑柱, edge (of a port) 出线侧.

## Prerequisites

1. PCB placement is final and frozen; `pcb drc` passed
   (`node .pcb3d/kit/tools/lceda/lceda.mjs pcb drc --out .pcb3d/evidence/pcb-drc.json`).
2. `.pcb3d/kit` exists. If missing: `npx pcb3d@latest init --here`.
3. Never edit the PCB after board.json is generated without regenerating (rule below).

## Workflow (exact commands)

| Step | Command |
|---|---|
| 1. Export PCB STEP | `node .pcb3d/kit/tools/lceda/lceda.mjs export --what step --out hardware/exports` |
| 2. Generate board.json | `node .pcb3d/kit/tools/lceda/lceda.mjs board-json --out enclosure/board.json` |
| 3. Re-apply overlay (if it exists) | copy every overlay field into the regenerated board.json (see overlay rules) |
| 4. Review + fix via overlay | checklist below; edits go to `enclosure/board-overlay.json`, then re-apply |
| 5. Validate | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/validate_board.py enclosure/board.json --overlay enclosure/board-overlay.json` |
| 6. Gate | `npx pcb3d gate board-interface --evidence enclosure/board.json --evidence hardware/exports/PCB.step` |

Exit codes: every tool prints one JSON object and exits 0/1. Validation passes only with
zero `error` problems; a clean hand-off also has zero warnings (each warning means
unfinished review work, e.g. an "overlay not applied" field).

## board.json fields (summary)

| Field | Meaning | Must |
|---|---|---|
| `schema` | contract id | exactly `pcb3d/board.v1` |
| `units` | all numbers are mm | `mm` |
| `source` | eda/version/project/board/exported_at/step | `step` points at the exported PCB STEP |
| `outline.points` | board outline polygon, origin = PCB origin, Y up | closed polyline (`closed: true`; repeating the first point is optional), >= 3 points, no self-intersection |
| `thickness` | PCB substrate thickness | 0.4–3.2 mm (typ. 1.6) |
| `mounting_holes[]` | `designator, x, y, d, plated` | center inside the outline |
| `components[]` | `designator, lcsc, footprint, kind, side, center, rotation, bbox{min,max}, height, height_source` | bbox min < max; `center` is the EDA origin and need not equal the bbox center (edge-mounted parts overhang) |
| `connectors[]` | `designator, type, edge, center, size, depth` | `edge` ∈ left/right/top/bottom; references an existing component; `size` = wall opening [w,h]; `depth` = pocket depth |
| `keepouts[]` | `name, bbox{min,max}` | no tall/lossy parts above the box (antennas, buttons under lids) |

Full field-by-field reference with examples: [references/board-json-schema.md](references/board-json-schema.md).

## Review checklist (agent MUST do all of these)

| Check | Pass condition | Fix |
|---|---|---|
| Outline closed, mm, sane | `closed: true`, plausible board size, no self-intersection | regenerate; outline problems mean the PCB outline layer is wrong — fix in EDA, not in JSON |
| Mounting holes | every hole inside the outline, diameter matches drill | fix outline/placement in EDA; add missing holes in EDA |
| Every connector has an `edge` | one of left/right/top/bottom, facing outward | see [references/connectors-and-edges.md](references/connectors-and-edges.md); fix via overlay |
| Cutout sizes | `size`/`depth` from the part datasheet envelope | see connectors-and-edges.md; fix via overlay |
| `height_source` triage | see table below | fix via overlay |
| Keepouts | antennas / tall sensors / buttons have a keepout | add via overlay |

### height_source triage

| `height_source` | Meaning | Action |
|---|---|---|
| `property` | height came from a component property | trust |
| `3d-model` | measured from a bound 3D model | trust |
| `heuristic` | guessed from footprint dimensions (typical) | STOP: look the real height up in the LCSC/datasheet drawing, then set `height` + `height_source: "property"` in the overlay, with the datasheet value. Never build `clearance_top` on heuristic heights. |

## Overlay rules (regeneration safety)

- `enclosure/board.json` is **regenerated** by `board-json`. Never hand-edit it, **except**
  to absorb `connectors`, `keepouts` and height corrections from the overlay.
- The durable hand-maintained file is `enclosure/board-overlay.json`
  (schema `pcb3d/board-overlay.v1`): `components`/`connectors` keyed by designator (fields
  override), `keepouts` keyed by `name`. Schema and worked example:
  [references/overlay.md](references/overlay.md).
- After EVERY regeneration: re-apply the overlay into board.json, then validate with
  `--overlay`. The validator merges the overlay before checking and emits an
  "overlay not applied" warning for any field where board.json and the overlay disagree —
  zero warnings proves board.json is up to date.
- Restated: fixes to outline/thickness/holes are made **in the EDA** (then regenerate);
  fixes to heights/edges/cutout sizes/keepouts are made **in the overlay**.

## STEP export

See [references/step-export-notes.md](references/step-export-notes.md). Key points: keep
`autoGenerateModels=true` (default), do not move the board before export, units are mm,
origin is the PCB origin, and `source.step` must point at the exported file — `check_fit.py`
loads it to compute true 3D interference.

## Hand-off

When the gate passes, `enclosure-design` consumes `enclosure/board.json` +
`hardware/exports/PCB.step`. Any later PCB change restarts this skill's workflow from step 1.
