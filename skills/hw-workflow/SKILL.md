---
name: hw-workflow
description: The stage-gated hardware design pipeline for coding agents - spec → schematic → independent review → PCB placement/routing/DRC → fabrication export + verification (JLCPCB) → board interface (board.json + PCB STEP) → parametric enclosure → fit/mesh verification → print package. Use this FIRST for any hardware task in a pcb3d project (design a board, add a peripheral, fix a DRC failure, design an enclosure, prepare files for production, "continue the project", "where are we"). It decides which stage is next from .pcb3d/state.json, hands each stage to its owning skill (schematic-design, pcb-layout-routing, design-review, fab-jlcpcb, board-interface, enclosure-design, 3d-print-dfm, lceda-cli), enforces that every gate passes only with evidence files on disk, and defines when the agent must stop and ask the human (spec ambiguity, destructive actions, ordering, payment).
license: Apache-2.0
compatibility: Node.js ≥ 20 (`npx pcb3d`, tools/lceda); LCEDA Pro / EasyEDA Pro desktop client; Python 3.12 via uv for verify/enclosure tools; OpenSCAD optional. Works in Claude Code, Codex, Antigravity, ZCode, Cursor, Gemini CLI, Copilot, OpenCode.
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# Stage-gated hardware workflow (硬件设计流水线)

One pipeline, twelve stages, one owner skill per stage. You are the orchestrator: you never design
the schematic, route the PCB or model the enclosure yourself — you **dispatch to the owning skill,
check its evidence, and move the gate**.

```
spec → schematic → schematic-review → pcb-placement → pcb-routing → pcb-drc →
fab-export → fab-verify → board-interface → enclosure-design → enclosure-verify → print-package
```

State lives in `.pcb3d/state.json`; `npx pcb3d status` prints it with evidence checks and the next
actionable stage.

## The loop (repeat until done)

1. **Locate.** `npx pcb3d status` → `next` stage. If it says the project is not initialised, run
   `npx pcb3d@latest init --here` first (plugin install: `node "$CLAUDE_PLUGIN_ROOT/cli/index.mjs" init --here`).
2. **Preflight once per session.** `npx pcb3d doctor` (Node, EDA client ≥ 4.1.70, uv, python,
   OpenSCAD). Fix `missing` items that the stage needs before starting.
3. **Mark in progress.** `npx pcb3d gate <stage> --in-progress`.
4. **Dispatch.** Load the owning skill (table below) and follow it. Commands are always the
   project-relative lines from `docs/CONTRACTS.md` — never invented paths.
5. **Verify evidence exists and is green.** Open the evidence files; check the pass criteria
   yourself. `ok:true` from the EDA CLI is not a pass — DRC gates, verify reports and review
   verdicts are.
6. **Gate.** `npx pcb3d gate <stage> --passed --evidence <path> [--evidence <path>…]`.
   The CLI refuses missing files and out-of-order stages — never work around it.
7. If the stage fails: `npx pcb3d gate <stage> --failed --reason "…"`, fix, re-run from step 4.
   If you cannot proceed: `--blocked --reason "…"`, report, and stop.

## Stage table

| # | Stage | Owner skill | Minimum evidence | Pass criteria |
|---|---|---|---|---|
| 1 | `spec` | this skill + the user | `docs/spec.md`, `docs/spec-nets.json` | every block has interfaces + acceptance criteria; every open question answered by the user (not guessed) |
| 2 | `schematic` | `schematic-design` | `.pcb3d/evidence/sch-drc.json`, `hardware/exports/netlist.net` | `after.errors === 0`; every warning justified; `netlist_check.py --expect docs/spec-nets.json` ok |
| 3 | `schematic-review` | `design-review` (different session than the author) | `docs/review/schematic-review.md` | verdict `pass`: no P0, no unexplained P1 |
| 4 | `pcb-placement` | `pcb-layout-routing` | `.pcb3d/evidence/pcb-drc.json`, `hardware/exports/pcb.png` | `placement.componentsOutsideOutline` empty; connectors at the specified edges; review the screenshot |
| 5 | `pcb-routing` | `pcb-layout-routing` | `.pcb3d/evidence/pcb-drc.json` | all nets routed (`failedNets` empty), pours rebuilt, stack-up recorded |
| 6 | `pcb-drc` | `design-review` | `.pcb3d/evidence/pcb-drc.json`, `docs/review/pcb-review.md` | `gate.passed === true` **and** review verdict `pass` |
| 7 | `fab-export` | `fab-jlcpcb` | `hardware/fab/<name>_Gerber.zip`, `_BOM.xlsx`, `_CPL.xlsx`, `FABRICATION.md` | `export` ok, every file non-empty, FABRICATION.md lists board parameters and Extended parts |
| 8 | `fab-verify` | `fab-jlcpcb` | `.pcb3d/evidence/verify-report.json` | `npx pcb3d verify` → `ok:true` (bom, cpl, gerber, netlist, jlc_lint, fab_package, board, cross_check, enclosure gates) |
| 9 | `board-interface` | `board-interface` | `enclosure/board.json`, `hardware/exports/<name>.step` | `validate_board.py` ok; overlay applied where heights are `heuristic`; holes/connectors match the spec |
| 10 | `enclosure-design` | `enclosure-design` | `enclosure/design.yaml`, `enclosure/build/manifest.json`, `build/*.step` | build ok; manifest notes (cutouts, bosses) match the spec |
| 11 | `enclosure-verify` | `enclosure-design` (+ `3d-print-dfm` gates) | `enclosure/checks/fit.json`, `enclosure/checks/mesh.json` | interference 0 mm³, min clearance ≥ limit, watertight, hole alignment ok |
| 12 | `print-package` | `3d-print-dfm` | `enclosure/PRINT.md`, `enclosure/build/manifest.json` (+ `checks/printability.json` when a slicer exists) | mesh gates ok; PRINT.md states orientation, supports, layer height, material, inserts |

Per-stage checklists, commands and common failure → fix pairs: `references/stages.md`.

## Hard rules

1. **One stage at a time, in order.** A stage starts only when every earlier stage is `passed`
   (or `skipped` with a recorded reason). "Just quickly route it" while the schematic review is
   open is how re-spins happen.
2. **No evidence, no pass.** Every gate needs files on disk. A claim without a file is an opinion.
3. **Reviews are independent.** `design-review` runs in a different session/context than the author
   and re-derives numbers; it never "trusts" the author's summary.
4. **EDA sessions.** Only close sessions the agent opened (`lceda.mjs close`). Leave the user's
   editor alone. Never edit `.eprj3` on disk.
5. **Never order or pay.** The pipeline ends with a verified package; placing the JLCPCB order,
   confirming the Gerber preview and paying are the human's steps.
6. **Ask before destructive actions**: deleting files, `pcb delete` of more than a handful of
   primitives, rewriting the schematic, overwriting evidence, `--force`, `--prune`.
7. **Report honestly.** `--failed` and `--blocked` with a reason are normal outcomes; a stage
   marked `passed` with a red gate is the one failure that is not acceptable.

## Stop and ask the human when

| Situation | Why |
|---|---|
| The spec is ambiguous about an interface, voltage, connector or mechanical constraint | guessing propagates through every later stage |
| A part is Extended (loading fee) and the spec asked for Basic, or stock is 0 | cost / availability decision |
| The review finds a P0 that contradicts the spec | the spec may be wrong — never "fix" it silently |
| A DRC violation cannot be fixed without changing placement/stack-up | may affect the mechanical spec |
| Enclosure style or material is unspecified and the choice matters (outdoor, ESD, heat-set inserts) | cost and usability trade-off |
| Anything outward-facing: ordering, uploading Gerbers to a service, publishing | irreversible |

Carry on without asking for everything else (routine placement, routing, re-running gates, writing
reports).

## Definition of done

`npx pcb3d status` shows all twelve stages `passed`/`skipped`, and the project contains: the EDA
project, netlist, DRC evidence, review reports, the fabrication package (`hardware/fab/`), a green
`verify-report.json`, `enclosure/board.json`, `design.yaml`, STEP + STL per part, `fit.json`,
`mesh.json`, renders and `PRINT.md`. Then hand over: list the files, the Extended parts, the
warnings that were waived, and the exact JLCPCB order parameters from `FABRICATION.md`.

## References

| File | Read when |
|---|---|
| `references/stages.md` | running a specific stage (checklist, commands, evidence, failure → fix) |
| `docs/CONTRACTS.md` (kit repo) | any doubt about a command line or JSON shape |
