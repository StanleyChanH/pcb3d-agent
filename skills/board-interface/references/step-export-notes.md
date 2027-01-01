# STEP export notes (tools/lceda export --what step)

`check_fit.py` loads the PCB STEP and computes true 3D interference against the enclosure
parts, so the STEP is the ground truth for "does the PCB actually fit". A stale or empty
STEP makes every fit result meaningless.

## The command

```
node .pcb3d/kit/tools/lceda/lceda.mjs export --what step --out hardware/exports
```

Export STEP **before** generating board.json, and record the real file path in
`board.json → source.step` (the contract example uses `hardware/exports/PCB.step`). If you
also export the fabrication package later, `--out` points at `hardware/fab` there — keep the
two outputs distinct and keep `source.step` pointing at the enclosure-facing copy.

## Behaviour that matters

1. **Only STEP-bound or auto-generated models appear in the STEP.** Components without a
   bound 3D model are simply absent. Keep the editor's `autoGenerateModels=true` default so
   every part with an LCSC model lands in the export.
2. **Units are mm, origin is the PCB origin** — the same frame as board.json. Do not move,
   mirror or rotate the board between the `board-json` run and the export; the two must stay
   in one frame or `check_fit.py` will "fit" garbage.
3. **Bottom-side components** export with correct orientation; board.json records them with
   `side: "bottom"`. Fit checks must clear them too (symmetric parts on the bottom collide
   with standoffs — that is what `board_standoff` is for).
4. Exported `File.name` has no extension; the tool assigns the final `<name>.step` and never
   overwrites silently — check the printed `ok:true` value for the actual path.

## After exporting (30-second sanity gate)

| Check | How | Fail action |
|---|---|---|
| File exists, non-trivial | `ls -la hardware/exports/*.step` (expect > ~10 kB for a real board) | re-run export; confirm the project was saved (`pcb save`) first |
| Key parts present | import the STEP in any viewer (or let `check_fit.py` load it); confirm connectors/tall parts are there | bind 3D models in the editor, keep `autoGenerateModels=true`, re-export |
| Frame matches board.json | outline extent ≈ board.json `outline.points` extents | board was moved between runs; re-export both in one session |

## Relation to board.json fields

- Components missing from the STEP get their fit clearance from board.json `bbox` + `height`
  only — one more reason heuristic heights must be datasheet-corrected (overlay).
- `check_fit.py` takes `--pcb-step hardware/exports/PCB.step`; if `source.step` names a
  different path, pass that path and fix `source.step` (via regeneration) so the record is
  true.

## Never

- Never hand-edit the STEP.
- Never export STEP from a rotated/moved canvas "just this once".
- Never continue to `enclosure-design` with a known-stale STEP: every design iteration after
  it inherits the error and `check_fit.py` cannot see it.
