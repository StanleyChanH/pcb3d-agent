# {{name}} — pcb3d-agent hardware project

This project is designed with the **pcb3d-agent kit**: a stage-gated workflow in which a coding
agent designs a PCB in LCEDA/EasyEDA Pro (scripted through its CLI/MCP bridge) and a matching
3D-printable enclosure, with machine-checkable evidence at every step.

- Workflow state: `.pcb3d/state.json` — inspect with `npx pcb3d status` (Node ≥ 20).
- Contracts: `docs/CONTRACTS.md` in the kit repo is the single source of truth for every command
  line and JSON shape below.
- This file is read by Claude Code, Codex, Antigravity, ZCode, Cursor, Gemini CLI, Copilot and
  OpenCode. It is the binding instruction set for all agents in this repository.

## Folder map

```
docs/spec.md            Requirements → blocks → interfaces → acceptance criteria (fill it first)
docs/spec-nets.json     Expected-netlist declaration consumed by netlist_check.py
docs/review/            Independent review reports (schematic-review.md, pcb-review.md, …)
hardware/eda/           The EDA project (<name>.eprj3 — NEVER hand-edit while the editor is open)
hardware/exports/       Netlist, BOM, STEP, PNG previews, PDF (generated)
hardware/fab/           Gerber zip, BOM, CPL — the fabrication package (keep tracked)
enclosure/board.json    PCB → enclosure interface (schema pcb3d/board.v1, mm, Y up)
enclosure/design.yaml   Parametric enclosure spec
enclosure/build/        STEP/STL + manifest.json + renders/ (generated)
enclosure/checks/       fit.json, mesh.json, printability.json (evidence)
firmware/               Placeholder (v2 domain)
.pcb3d/evidence/        Every gate writes its raw output here — the receipts
.pcb3d/kit/             Installed kit copy (tools, rules, recipes) — managed by `pcb3d sync`
```

## THE RULES

1. Follow the `hw-workflow` skill for every hardware or enclosure task. Work one stage at a time,
   in the fixed order (see below).
2. Never skip a gate. Advance a stage only with
   `npx pcb3d gate <stage> --passed --evidence <files>`; skips need `--skipped --reason "why"`.
3. Every claim needs an evidence file under `.pcb3d/evidence/` (or a generated artifact on disk).
   A statement without a file behind it is an opinion, not a result.
4. `ok:true` from the EDA CLI only means "the code ran". It is NOT design success. Validate with
   DRC, netlist, BOM, the `tools/verify` scripts and `npx pcb3d verify` before claiming anything.
5. Never close EDA sessions the user opened. Only close sessions the agent created itself
   (`lceda.mjs close`), and only when the workflow step is fully finished.
6. Never order, pay for, or submit a fabrication/assembly order. Prepare the package, run the
   checks, then stop and hand the decision to the user.
7. Never edit `.eprj3` files (or anything under `hardware/eda/`) by hand while the editor has the
   project open — go through the tool commands instead.
8. Ask before destructive actions (deleting files, rewriting the schematic, overwriting evidence,
   `--force`, `--prune`).
9. Use only the project-relative command lines below to reach the kit tools — never invent paths.
10. Do not put secrets or order-account data in the repository.

## Tool invocation (project-relative, per docs/CONTRACTS.md §3–§6)

```
# LCEDA/EasyEDA Pro bridge (Node ≥ 20, zero deps) — lceda-pro = CN edition, easyeda-pro = intl
node .pcb3d/kit/tools/lceda/lceda.mjs <command> [options]
#   env: LCEDA_EXE overrides the executable; the session persists in .pcb3d/lceda-session.json

# EDA-independent verification (Python 3.12, uv-managed)
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/<script> …
#   bom_check.py / gerber_check.py / netlist_check.py / cpl_check.py /
#   jlc_lint.py / fab_package_check.py / run_all.py   (aggregated by `npx pcb3d verify`)

# Parametric enclosure (Python, build123d)
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py \
  --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/check_fit.py \
  --board enclosure/board.json --pcb-step hardware/exports/PCB.step \
  --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml \
  --out enclosure/checks/fit.json
#   also: check_mesh.py (STL gates), render.py (PNG previews), validate_board.py (board.json)

# Deterministic calculators (Python, stdlib only)
python .pcb3d/kit/tools/calc/trace_width.py --current 1.0 --copper-oz 1 --temp-rise 10 [--length 50]
python .pcb3d/kit/tools/calc/vias.py --current 2.0 --via-diameter 0.6 --drill 0.3
python .pcb3d/kit/tools/calc/voltage_divider.py --vin 5 --r1 10000 --r2 1000
python .pcb3d/kit/tools/calc/rc_filter.py --r 1000 --c 100e-9
python .pcb3d/kit/tools/calc/led_resistor.py --vsupply 5 --vf 2.0 --current 0.02
python .pcb3d/kit/tools/calc/current_limit_resistor.py --vin 5 --vout 3.3 --current 0.5
```

## Stages (fixed order — `.pcb3d/state.json`)

spec → schematic → schematic-review → pcb-placement → pcb-routing → pcb-drc →
fab-export → fab-verify → board-interface → enclosure-design → enclosure-verify →
print-package

Check where you are and what is next:

```
npx pcb3d status
```

Mark a gate (only after the evidence files exist on disk):

```
npx pcb3d gate <stage> --passed --evidence .pcb3d/evidence/<file> [--evidence <more>]
```

A stage may only start when every earlier stage is `passed` (or `skipped` with a recorded reason).
`pcb3d gate` refuses out-of-order moves and missing evidence; do not work around it.

## If `.pcb3d/kit` is missing

Run `npx pcb3d@latest init --here` (or, inside a plugin install,
`node "${CLAUDE_PLUGIN_ROOT}/cli/index.mjs" init --here`), then continue. Do not invent tool
paths or download tools manually — the command lines above are the only supported interface.
