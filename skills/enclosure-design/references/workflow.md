# Workflow: design -> build -> verify -> iterate

Precondition: `board-interface` stage passed. You have `enclosure/board.json`
(zero-problem validation) and `hardware/exports/PCB.step` (the file named in
`board.json → source.step`). If `.pcb3d/kit` is missing: `npx pcb3d@latest init --here`.

## The loop

```
requirements -> design.yaml -> build.py -> check_fit.py -> check_mesh.py -> render.py
                    ^                                                       |
                    └──────────────────── fix and iterate <─────────────────┘
                                        (only when gates pass: stop)
```

| Step | Command | Pass condition |
|---|---|---|
| write/edit `enclosure/design.yaml` | (agent; copy `examples/enclosure-recipes/*.yaml`) | every decision recorded, numbers from tolerances.md |
| build | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build` | exit 0; `enclosure/build/` holds STEP+STL per part + `manifest.json` |
| fit gate | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/PCB.step --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json` | `{ok: true, interference_mm3: 0, ...}`; `interference_mm3` must be exactly 0; `min_clearance` >= 0.5 (fdm-defaults `min_component_clearance_mm`) |
| mesh gate | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_mesh.py enclosure/build/*.stl --out enclosure/checks/mesh.json` | every part watertight, positive volume, bbox matches spec |
| render | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/render.py enclosure/build/*.stl --out enclosure/build/renders --views iso,top,front,right` | PNGs; AGENT MUST LOOK AT THEM (a fit gate cannot see an ugly or unprintable shape) |
| gate | `npx pcb3d gate enclosure-design --evidence enclosure/design.yaml` then `npx pcb3d gate enclosure-verify --evidence enclosure/checks/fit.json --evidence enclosure/checks/mesh.json` | stage passes |

Each tool prints one JSON object, exit 0/1 (CONTRACTS section 5). Failures carry a
`problems` list — read it, fix the named thing, rerun. Do not batch multiple changes
between runs; one change per iteration keeps causes traceable.

## What to change per failure class

| Symptom | Change |
|---|---|
| part collides with a component (`check_fit` interference) | raise `clearance_top` / `clearance`; verify the component's board.json height is not a stale heuristic |
| lid does not close (fit) | raise `lid_joint.lip_clearance` toward 0.3; check `lip_height` vs wall |
| board does not drop in | raise `clearance` (XY); check slot widths (tolerances.md) |
| screw boss misaligned (`check_fit` boss/hole alignment) | that comes from board.json mounting holes — do not touch design.yaml for it |
| wall thinner than rules (`check_fit` wall thickness) | raise `wall`/`floor`/`lid` to >= 0.8, structural 1.6 |
| mesh not watertight (`check_mesh`) | boolean order bug in a custom script (build123d-primer.md); or a design.yaml edge case — reduce with `build.py` output in a viewer |
| renders look wrong (thin walls, missing cutout, floating lid) | read design.yaml back; one key at a time |

## Rules of engagement

- Change design.yaml (or your custom script), never generated files in `enclosure/build/`.
- Never edit `enclosure/board.json` for a fit problem: geometry facts about the PCB belong
  to the board-interface skill and its overlay workflow.
- Keep `design.yaml` the single place where geometry decisions live; add comments in the
  file for non-obvious numbers (which datasheet, which clearance rule).
- Iterate at least once after first success: look at renders from all four views before
  declaring done; the fit gate cannot judge looks or printability.
- Hand off to the 3d-print-dfm skill for orientation, slicing and PRINT.md once
  `enclosure-verify` passes.

## Output layout (generated)

```
enclosure/
├── design.yaml                 the parametric spec (hand-written, versioned)
├── build/                      build.py output
│   ├── body.step / body.stl    one pair per part
│   ├── lid.step / lid.stl
│   ├── manifest.json           part list + parameters used
│   └── renders/*.png           render.py output
└── checks/
    ├── fit.json                check_fit.py output
    └── mesh.json               check_mesh.py output
```

## Evidence receipts

`.pcb3d/evidence/` may hold gate receipts per `pcb3d gate`; the checks JSONs in
`enclosure/checks/` are the durable evidence for `enclosure-verify`.
