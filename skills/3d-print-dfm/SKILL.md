---
name: 3d-print-dfm
description: "Apply FDM design-for-manufacturing rules to 3D-printable parts (enclosures 外壳, cases, brackets) and produce the print package. Runs the printability gates: check_mesh.py (watertight, positive volume, bbox vs spec), review of check_fit.py clearances, and optional slice_check.py headless slicing when a slicer CLI exists; then assembles enclosure/build STEP+STL, renders, and PRINT.md (orientation, supports, layer height, infill, material PLA/PETG/ABS/ASA/TPU, heat-set inserts, screws). Use whenever a part will be 3D printed (3D打印), before exporting STL/STEP, when prints fail (holes too small, overhangs collapse, stringing, warping), or when the user mentions FDM, print, STL, slicer, supports, layer height, or shrinkage."
license: Apache-2.0
compatibility: "Requires Python 3.12 managed by uv (`uv sync --project .pcb3d/kit`), trimesh; build123d needed only if running check_fit.py; OpenSCAD optional for renders; a slicer CLI (PrusaSlicer/OrcaSlicer/Bambu Studio) optional for slice_check.py."
metadata:
  author: pcb3d-agent
  version: "0.1.0"
---

# 3d-print-dfm

Design-for-FDM rules and the print package. Runs after `enclosure-verify` (parts built and
fit-checked); owns workflow stages `print-package` and the printability side of
`enclosure-verify`. All thresholds live in `kit/rules/fdm-defaults.yaml`.

## Read this first

| Task | Go to |
|---|---|
| The numbers: overhangs, bridges, holes, text, min wall | [references/fdm-rules.md](references/fdm-rules.md) |
| Print orientation per style | [references/print-orientation.md](references/print-orientation.md) |
| Gates: check_mesh / check_fit / slice_check, JSON, exit codes | [references/gates.md](references/gates.md) |
| The print package: build/, renders/, PRINT.md | [references/print-package.md](references/print-package.md) |
| Material choice + shrinkage | [references/materials.md](references/materials.md) |

Glossary: overhang 悬空/悬壁, bridge 桥接, supports 支撑, layer height 层高,
infill 填充, shrinkage 收缩率, warping 翘曲, heat-set insert 热熔螺母,
embossed text 凸起文字, watertight 水密/流形封闭.

## DFM rules (quick table; details and fixes in fdm-rules.md)

| Rule | Number (fdm-defaults.yaml) |
|---|---|
| max unsupported overhang | 45 deg from vertical |
| max bridge | 10 mm |
| min feature (wall/pin/gap) | 0.8 mm |
| hole oversize | +0.2–0.4 mm (0.3 default); polyholes for precision holes |
| horizontal hole > 10 mm | teardrop the ceiling |
| embossed text | stroke >= 0.8 mm, depth >= 0.4 mm |
| min wall | 0.8 mm; structural 1.6–2.4 mm, multiples of 0.4 |
| PCB slot (1.6 mm board) | 1.9–2.0 mm |

## Print orientation (decide BEFORE gating; details in print-orientation.md)

1. Open side down — cavity prints without supports (never supports inside the PCB cavity:
   they fuse to bosses and leave debris on the board seat).
2. Largest flat face on the bed.
3. Holes/cylinders vertical where possible (roundness); text on vertical faces or
   top-facing surfaces.
4. Clips/bosses loaded along Z, never peeled along layer lines.
5. No overhang > 45 deg anywhere without a chamfer, teardrop, or accepted support.

If the chosen orientation cannot satisfy these, go back to `enclosure-design` and change
the design (chamfer, teardrop, split part) — do not paper over it with supports.

## Gates (details + failure playbook in gates.md)

| Gate | Command | Pass |
|---|---|---|
| mesh | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_mesh.py enclosure/build/*.stl --out enclosure/checks/mesh.json` | `{ok: true}` — every part watertight, positive volume, bbox vs spec |
| fit (owned by enclosure-design, reviewed here) | `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/PCB.step --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json` | `interference_mm3 == 0`, `min_clearance >= 0.5` |
| slice (optional) | `python .pcb3d/kit/tools/enclosure/slice_check.py enclosure/build/*.stl --out enclosure/checks/printability.json` | `{ok: true}` or `{ok: true, skipped: true, reason: "no slicer"}` |
| gate | `npx pcb3d gate print-package --evidence enclosure/PRINT.md --evidence enclosure/build/manifest.json` | stage passes |

slice_check.py detects prusa-slicer-console/PrusaSlicer, orca-slicer/OrcaSlicer, or
bambu-studio/BambuStudio on PATH (or `--slicer <path>`), slices headless with a 600 s
timeout, and reports gcode size + estimated time/filament parsed from gcode comments. No
slicer found = skip, not fail. Any slicer failure = `ok: false` with the stderr tail.

## Material quick pick (details in materials.md)

| Need | Material |
|---|---|
| prototype, cheap, stiff | PLA |
| tougher parts, some heat | PETG |
| hot car / enclosure / > 70 C | ABS (draft: ASA) |
| outdoor / UV | ASA |
| gasket, bumper, snap living hinge | TPU |

Shrinkage: PLA 0.3–0.5%, PETG 0.4–0.8%, ABS/ASA 0.8–1.5% — enclosures over ~150 mm in
ABS/ASA need loose fits and split parts (materials.md).

## Print package (details + PRINT.md template in print-package.md)

```
enclosure/
├── build/          body.step/.stl, lid.step/.stl, manifest.json, renders/*.png
├── checks/         fit.json, mesh.json, printability.json
└── PRINT.md        per-part print sheet
```

`PRINT.md` must state per part: quantity, material, orientation (open side down etc.),
supports (none / where), layer height, wall count, infill %, brim, and hardware (M3 x 4
heat-set inserts x4, M3 x 8 screws x4, ...). See print-package.md for the template.

## Rules of engagement

- Never hand-edit STL/STEP — fix design.yaml (or the custom script) and rebuild; the gates
  re-run on fresh outputs.
- Never write PRINT.md from imagination: every field must come from design.yaml, the rules
  file, or a gate JSON you actually ran.
- If `check_mesh` flags euler number on a design with intentional through-holes (slots,
  screw holes), read gates.md before "fixing" geometry — through-holes legitimately change
  the euler characteristic.
