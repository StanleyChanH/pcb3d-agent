---
name: enclosure-design
description: "Design a parametric, 3D-printable FDM enclosure (外壳/case/shell/box/lid/housing/bracket) around a real PCB with build123d: turn enclosure/board.json + enclosure/design.yaml into body and lid parts via build.py, then verify with check_fit.py, check_mesh.py and render.py until all gates pass. Use when the user asks for an enclosure, case, box, shell, housing, lid, cover, bracket or 3D打印外壳 for a PCB; when writing design.yaml; choosing a style (box_lid/clamshell/open_frame), board mounting (heat-set inserts, self-tapping screws, snap-in clips), a lid joint, connector cutouts, tolerances, wall thickness, or a custom --python enclosure script. Keywords: enclosure, case, box, lid, shell, housing, build123d, STL, STEP, design.yaml, 外壳, 3D打印."
license: Apache-2.0
compatibility: "Requires Python 3.12 managed by uv (`uv sync --project .pcb3d/kit`), build123d, trimesh; OpenSCAD optional for renders."
metadata:
  author: pcb3d-agent
  version: "0.1.0"
---

# enclosure-design

Parametric FDM enclosure in build123d from `enclosure/board.json` + `enclosure/design.yaml`.
Runs after the `board-interface` stage passes (needs a valid board.json and the PCB STEP).
Owns workflow stages `enclosure-design` and `enclosure-verify`.

## Read this first

| Task | Go to |
|---|---|
| The build-verify-iterate loop, commands, gates | [references/workflow.md](references/workflow.md) |
| Choose box_lid vs clamshell vs open_frame | [references/styles.md](references/styles.md) |
| Board mounting: heat-set / self-tap / snap clips / standoffs / slots | [references/mounting.md](references/mounting.md) |
| Lid joint: lip+screw, lip+snap, plain lip | [references/lid-joints.md](references/lid-joints.md) |
| Connector cutouts (auto + manual_cutouts) | [references/cutouts.md](references/cutouts.md) |
| Clearance numbers per fit type, PCB slots | [references/tolerances.md](references/tolerances.md) |
| build123d syntax primer (algebra mode) | [references/build123d-primer.md](references/build123d-primer.md) |
| Custom `--python enclosure/enclosure.py` scripts | [references/custom-scripts.md](references/custom-scripts.md) |
| Ready-made design.yaml | `examples/enclosure-recipes/*.yaml` |

Glossary: enclosure 外壳, shell 壳体, box 壳体/盒体, lid 盖, boss 支柱/螺母柱,
heat-set insert 热熔螺母/预埋铜螺母, standoff 支撑柱, lip 止口, snap-fit 卡扣,
clearance 间隙, cutout 开孔, wall 壁厚.

## Requirements checklist (ask, then decide)

1. **Style**: dust/light protection → `box_lid`; two-handed opening, no screws →
   `clamshell`; dev board / heat / frequent access → `open_frame` (styles.md).
2. **Mounting**: screws+inserts (serviceable, strong) / self-tap (cheap) / snap clips
   (no hardware) / none (friction or frame) (mounting.md).
3. **Lid joint**: lip + screws, lip + snaps, plain friction lip (lid-joints.md).
4. **Cutouts**: from board.json connectors automatically; add `manual_cutouts` for buttons,
   LEDs, windows, switches (cutouts.md).
5. **Print orientation**: open side down, flat on bed, no supports inside the PCB cavity —
   decide it now; it constrains boss and clip direction (3d-print-dfm skill).

## Workflow (exact commands, loop until gates pass)

| Step | Command |
|---|---|
| 1. Write `enclosure/design.yaml` (schema below; copy a recipe) | — |
| 2. Build parts | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build` |
| 3. Fit gate | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/PCB.step --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json` |
| 4. Mesh gate | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_mesh.py enclosure/build/*.stl --out enclosure/checks/mesh.json` |
| 5. Render | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/render.py enclosure/build/*.stl --out enclosure/build/renders --views iso,top,front,right` |
| 6. Iterate | fix design.yaml (or custom script), repeat 2–5 |
| 7. Gates | `npx pcb3d gate enclosure-design --evidence enclosure/design.yaml` then `npx pcb3d gate enclosure-verify --evidence enclosure/checks/fit.json --evidence enclosure/checks/mesh.json` |

Gates pass only with `ok: true` and zero `error` problems; look at the renders with your own
eyes before gating. Every tool prints one JSON object and exits 0/1.
Never edit `enclosure/board.json` to make a fit problem disappear — fix the design
(or the board-overlay.json, which belongs to the board-interface skill).

## design.yaml (contract keys)

```yaml
style: box_lid            # box_lid | clamshell | open_frame
wall: 2.0                 # mm, multiple of 0.4
floor: 1.6
lid: 1.6
clearance: 0.5            # XY gap between board outline and inner wall
clearance_top: 2.0        # above tallest component (or keepout height)
board_standoff: 3.0       # space under the board
mounting: { type: heat_set_m3, screw_clearance: 3.4 }   # heat_set_m3 | self_tap_m3 | snap_in | none
lid_joint: { type: lip_screw_m3, lip_height: 2.0, lip_clearance: 0.25 }  # lip_screw_m3 | lip_snap | none
cutouts: auto             # derive from board.json connectors; manual list adds more
manual_cutouts: []        # [{part: body|lid, face: top|bottom|left|right|front|back, shape: rect|circle, center:[x,y], size:[w,h]|d, depth: null}]
feet: { enabled: true, height: 1.0, diameter: 8.0 }
text: { content: "blink v1", size: 4.0, depth: 0.6, face: lid }
```

Key numbers: `wall` >= 0.8, structural 1.6–2.4, multiples of 0.4. `clearance` 0.3–0.5.
`clearance_top` = tallest component height (trust only non-heuristic `height_source`) + 1–2 mm.

## Built-in styles

| Style | Shape | Use when |
|---|---|---|
| `box_lid` | floor + 4 walls + separate lid | default; dust protection, serviceable screws |
| `clamshell` | two halves at one parting line, snaps | consumer look, tool-free, no hardware |
| `open_frame` | base plate + standoffs + rails, no lid | dev boards, heat, frequent access |

## Mounting cheat sheet (details in mounting.md)

| Type | Numbers |
|---|---|
| `heat_set_m3` | pilot hole 4.0–4.2 mm; boss OD >= 8 mm; blind depth = insert length + 0.5 mm (M3x4 -> 4.5); screw clearance 3.4 in mating part |
| `self_tap_m3` | printed pilot 2.8–3.0 mm (2.9 PLA, 2.8 PETG); >= 2 engagement turns x 2 depth |
| `snap_in` | cantilever clip: beam 1.2–1.6 mm thick, 4–8 mm long, catch 0.4–0.6 mm, lead-in 30–45 deg, root fillet >= 0.5 mm |
| board slots | 1.9–2.0 mm wide for a 1.6 mm board, 2–3 mm capture depth |

## Lid joints (details in lid-joints.md)

| Joint | Params | Numbers |
|---|---|---|
| `lip_screw_m3` | lip_height, lip_clearance | lip 1.5–2.5 mm; 0.2–0.3 mm per face; screws into body bosses |
| `lip_snap` | lip_height, lip_clearance | 2–4 hooks, catch 0.4–0.6 mm, 0.1–0.2 per face |
| `none` (plain lip) | lip_clearance | friction only, 0.2–0.3 mm per face |

## Custom scripts

Built-in styles cover most needs; only write `enclosure/enclosure.py` (`build.py --python
enclosure/enclosure.py`) when they cannot express the geometry. API: `from pcb3d_enclosure
import Board, Design, Part, box, cylinder, extrude_text` with `build(board, design) ->
list[Part]`, `Part = (name, solid)`. Keep it minimal and verify against
`.pcb3d/kit/tools/enclosure/pcb3d_enclosure/__init__.py` — see
[references/custom-scripts.md](references/custom-scripts.md).

## build123d primer

Prefer algebra mode: `Part + Part - Part`, `Pos(x,y,z) * shape`,
`extrude(Rectangle(w,h) - Circle(r), amount)`; units are mm; export with `export_step(solid,
path)` / `export_stl(solid, path)`. Full primer incl. fillet/chamfer selection pitfalls:
[references/build123d-primer.md](references/build123d-primer.md).

## Hand-off

After `enclosure-verify` passes, the 3d-print-dfm skill takes over: print orientation rules,
`slice_check.py`, and `PRINT.md` (the print package). Do not hand-write STLs or edit build
outputs; everything regenerates from design.yaml.
