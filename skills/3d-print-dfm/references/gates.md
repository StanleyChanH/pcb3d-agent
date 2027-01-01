# Gates: check_mesh.py, check_fit.py, slice_check.py

Three printability gates run on generated parts (never on hand-edited exports). Commands
and JSON shapes below; rules come from `kit/rules/fdm-defaults.yaml`. Exit codes: 0 pass /
1 fail (or skip for slice_check).

## check_mesh.py — geometry sanity per STL

```
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_mesh.py \
  enclosure/build/*.stl --out enclosure/checks/mesh.json
```

Output (per part): `{ok, parts:[{name, watertight, volume_mm3, bbox, problems}]}`.

| Check | Threshold (fdm-defaults `mesh:`) | Failure meaning |
|---|---|---|
| watertight | `require_watertight: true` | holes in the surface, non-manifold edges, or two solids merged wrongly — usually a boolean-order bug (build123d-primer) |
| positive volume | `require_positive_volume: true` | inverted faces (flipped normals) or a degenerate solid |
| euler number | `euler_number: 2` | stray shells, duplicated faces, or INTENTIONAL through-holes (see below) |
| bbox vs spec | part size matches the build spec | the exported mesh is stale or scaled |

### The euler-number caveat (read before "fixing" geometry)

`euler_number: 2` = a closed orientable genus-0 mesh (topological sphere). It is a cheap
integrity check for stray shells and doubled faces. BUT every intentional through-hole adds
a handle: euler = 2 - 2 x holes. A lid with four M3 clearance holes has euler -6; a body
with a through-slot has euler 0. Those parts are CORRECT and can still fail this check
depending on how check_mesh applies the rule. If a flagged part is otherwise watertight,
single-shell, positive-volume: verify the mesh visually (render) and treat the euler flag
as a topological consequence of through-holes — confirm with the check_mesh author how the
kit wants through-holes counted before redesigning. Avoid the issue upstream where possible
(prefer blind pockets over through-holes: heat-set pilots are blind by design).

## check_fit.py — PCB vs parts, in 3D

```
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py \
  --board enclosure/board.json --pcb-step hardware/exports/PCB.step \
  --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml \
  --out enclosure/checks/fit.json
```

Output: `{ok, interference_mm3, min_clearance, problems}`.

| Check | Threshold | Notes |
|---|---|---|
| PCB-vs-parts interference | `min_interference_mm3: 0.0` — MUST be exactly 0 | any nonzero volume = the PCB STEP penetrates a part; fit failed, no rounding |
| min component clearance | `min_component_clearance_mm: 0.5` | uses board.json heights — heuristic heights poison this gate (board-interface triage) |
| boss/hole alignment | positions match board.json `mounting_holes` | misalignment here is never a design.yaml fix |
| wall thickness | `min_wall_mm` 0.8 / structural 1.6 | reported per thin region |

## slice_check.py — optional, headless slice

```
python .pcb3d/kit/tools/enclosure/slice_check.py \
  enclosure/build/*.stl --out enclosure/checks/printability.json
# explicit slicer:  --slicer "C:\Path\prusa-slicer-console.exe"   (600 s timeout default)
```

Behavior (stdlib-only script):

1. Detects a slicer CLI: `--slicer <path>`, else PATH lookup for prusa-slicer-console /
   PrusaSlicer / orca-slicer / OrcaSlicer / bambu-studio / BambuStudio.
2. No slicer found -> exactly `{"ok": true, "skipped": true, "reason": "no slicer"}`,
   exit 0. A slicer is optional; absence is a skip, not a failure.
3. Slicer found -> slices each STL headless (`--export-gcode --output` for PrusaSlicer;
   `--slice 0 --export-gcode` for Orca/Bambu-style CLIs; both shapes are tried until a
   gcode appears), `subprocess` with a 600 s timeout per file.
4. Reports `{ok, slicer, gcode_bytes, estimated_filament_mm3?, estimated_time_s?, parts,
   problems}` — time/filament parsed from gcode comments (`; estimated printing time`,
   `; total estimated time (s)`, `; filament used [mm3]/[cm3]`) when the slicer writes them.
5. Defensive: any failure (non-zero exit, no gcode produced, timeout, slicer not found at
   the given path) becomes `ok: false` with the stderr tail in `problems`.

Slicer CLI verbs differ between builds and versions — if a run fails, retry with an
explicit `--slicer` and check your slicer's CLI docs; report the mismatch, do not widen the
design tolerances because of a slicing-tool problem.

## Gate order and what to do on failure

```
check_mesh -> check_fit -> slice_check -> render review -> PRINT.md
```

- mesh fails: geometry bug; fix build (boolean order / coplanar faces) or design.
- fit fails: real collision — fix design.yaml clearances or the board-overlay heights.
- slice fails: slicer tooling issue first, then true unprintable geometry (e.g. zero-area
  walls the slicer rejects).
- renders reviewed by the agent every time; gates cannot judge looks, supports, or
  orientation — print-orientation.md does.
- Then `npx pcb3d gate print-package --evidence enclosure/PRINT.md --evidence
  enclosure/build/manifest.json`.
