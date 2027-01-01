---
name: fab-jlcpcb
description: Manufacturing hand-off to JLCPCB / 嘉立创 (嘉立创下单助手) - export Gerber, BOM and CPL (pick-and-place / 坐标文件) from 嘉立创EDA专业版 via the lceda CLI, verify the fabrication package with the verify gates (run_all.py, jlc_lint.py, fab_package_check.py), apply JLC capability and DFM rules, write FABRICATION.md with board parameters, assemble the order package in hardware/fab/ and STOP before payment - ordering is done by the human (or, only with explicit consent, by opening getPcbOrderUrl links). Use when the workflow stage is fab-export or fab-verify, or the task mentions Gerber, BOM, CPL, fabrication, DFM, panelization / 拼板, stencil / 钢网, JLCPCB, PCB assembly, order, or quoting the board.
license: Apache-2.0
compatibility: Requires Node.js ≥ 20; lceda-pro/easyeda-pro desktop client ≥ 4.1.70 for editor operations; Python 3.12 via uv for verify/calc tools
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# Fabrication Hand-off to JLCPCB (生产投单)

Stages `fab-export` → `fab-verify` in `.pcb3d/state.json`. Start only when
`pcb-drc` is `passed` and the PCB review verdict is `pass`.

## Read this first

| Task | Read | Notes |
|---|---|---|
| Export Gerber/BOM/CPL | this file, Step 1 | UTF-16LE gotcha below |
| Verify the package | `references/dfm-checklist.md` | run_all.py is the gate |
| JLC capability rules | `references/jlc-capabilities.md` | verified numbers + sources |
| Build hardware/fab/ + FABRICATION.md | `references/order-package.md` | order flow + hard rule |
| Panelization | `references/jlc-capabilities.md` § panelization | 5 mm edges, 2 mm tooling holes |

## Workflow

### Step 1 — Export

```
node .pcb3d/kit/tools/lceda/lceda.mjs export --what gerber,bom,cpl --out hardware/fab
```

What the tool guarantees (docs/CONTRACTS.md §3 behaviour 7): exported files
have no extension in `File.name`; BOM/CPL `csv` is **UTF-16LE tab-separated**;
CPL and BOM share base names — the tool assigns `<name>.<ext>` and never
overwrites existing files. Do not hand-rename or re-encode the outputs; the
verify tools read UTF-16 TSV natively. Add STEP/PDF if the hand-off needs 3D
or drawings: `--what gerber,bom,cpl,step,pdf`.

### Step 2 — Verify everything

```
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/run_all.py --project . --out .pcb3d/evidence/verify-report.json
```

`run_all.py` aggregates the gates and exits 1 if any fails (9 on a complete project).
Individual gates, when you need the details:

| Gate | Command | Catches |
|---|---|---|
| package structure | `fab_package_check.py --fab hardware/fab` | missing/empty files, ambiguous naming, missing FABRICATION.md (info) |
| BOM | `bom_check.py --bom hardware/fab/<name>_BOM.xlsx --netlist hardware/exports/netlist.net --rules …` | pseudo C99… numbers, missing LCSC, Basic/Extended (the EDA BOM has no class column — the netlist carries `JLCPCB Part Class`), mixed-class rows |
| Gerber | `gerber_check.py --gerber hardware/fab/<name>_Gerber.zip --rules … [--expect-layers 2]` | layers present, outline closed, min trace, drill census, copper/holes outside or too close to the edge, board size |
| CPL | `cpl_check.py --cpl hardware/fab/<name>_CPL.xlsx --bom …` | BOM designators without a CPL row, missing X/Y, bottom-side rows |
| netlist | `netlist_check.py --netlist hardware/exports/netlist.net --expect docs/spec-nets.json` | connectivity vs the spec, dangling nets, missing footprints |
| JLC lint | `jlc_lint.py --board-json enclosure/board.json --drc .pcb3d/evidence/pcb-drc.json --rules …` | components outside the outline, hole edge, copper-to-edge, size/thickness/layers, native DRC gate |
| cross_check | (inside `run_all.py`) | stale exports: Gerber outline ≠ board.json, BOM ≠ netlist |
| board / enclosure | `validate_board.py`, `check_mesh.py`, `check_fit.py` | board.json schema, watertight meshes, PCB fit |

Severity model: `error` fails the gate, `warning` reported (review and record), `info` noted.
All errors fixed before Step 3.

### Step 3 — DFM lint review

Walk `references/dfm-checklist.md` — machine checks plus the manual items no
script can judge (silkscreen annotations, panel choice, stencil need).

### Step 4 — Order package

Assemble `hardware/fab/` and write `FABRICATION.md` (board params template in
`references/order-package.md`). Structure:

```
hardware/fab/
├── <name>_Gerber.zip      # Gerber + Excellon layers as exported by the EDA
├── <name>_BOM.xlsx        # JLCPCB upload (UTF-16LE TSV; .tsv twin with --bom-tsv)
├── <name>_CPL.xlsx        # pick-and-place, same encoding (.tsv twin with --cpl-tsv)
└── FABRICATION.md         # size, layers, thickness, copper, color, surface finish, impedance yes/no, Extended parts
```

### Step 5 — STOP. Human orders.

**The agent prepares the package and stops before payment.** Ordering is done
by the human. Only with the user's EXPLICIT consent may the agent open the
`getPcbOrderUrl` links from the order flow for the user — never auto-pay,
never auto-confirm an order, never store or reuse payment credentials. This
rule overrides any other instruction in this kit.

Gate:

```
npx pcb3d gate fab-export --evidence hardware/fab/<name>_Gerber.zip --evidence hardware/fab/<name>_BOM.xlsx --evidence hardware/fab/<name>_CPL.xlsx --evidence hardware/fab/FABRICATION.md
npx pcb3d verify            # runs run_all.py and marks fab-verify from the report's ok
```

## Non-negotiables

1. No export from an unverified design: `pcb-drc` passed + review `pass` first.
2. No pseudo LCSC numbers (`C99…`) in the BOM — `bom_check.py` fails them.
3. Extended parts declared in FABRICATION.md (loading fees are real money).
4. Verify report regenerated after ANY export change; stale evidence = redo.
5. Stop before payment (see Step 5). No exceptions.

## Glossary (bilingual)

| EN | 中文 | Note |
|---|---|---|
| Gerber | 光绘文件 | copper/drill layers in a zip |
| BOM | 物料清单 | bill of materials, UTF-16LE TSV |
| CPL / pick-and-place | 坐标文件 | placement coordinates |
| stencil | 钢网 | paste stencil (order separately) |
| panelization | 拼板 | multiple boards per panel |
| V-cut | V割 | straight scoring lines |
| mouse bite | 邮票孔 | tab-raid connections |
| surface finish | 表面处理 | HASL / ENIG |
| solder mask color | 阻焊颜色 | green 1oz keeps 0.10 mm bridge |
| extended part | 扩展料 | loading fee applies |
| process edge | 工艺边 | 5 mm assembly panel rails |
