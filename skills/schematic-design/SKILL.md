---
name: schematic-design
description: Turn a hardware spec into a correct, DRC-clean schematic (原理图) in 嘉立创EDA专业版 / EasyEDA Pro via the lceda-pro CLI - block decomposition, power tree, JLCPCB part selection with exact LCSC lookup (Basic vs Extended class, rejects pseudo C99… numbers), decoupling, interface basics (USB, I2C, UART, SWD, reset/boot), orthogonal Source-API wiring, net naming, schematic DRC triage and netlist-proven acceptance against docs/spec-nets.json. Use when the workflow stage is "schematic", or the task mentions schematic capture, 原理图, wiring nets, part selection / LCSC / BOM / JLCPCB parts, power tree, decoupling, netlist export or verification, schematic DRC / review, or instantiating kit recipes before PCB layout.
license: Apache-2.0
compatibility: Requires Node.js ≥ 20; lceda-pro/easyeda-pro desktop client ≥ 4.1.70 for editor operations; Python 3.12 via uv for verify/calc tools
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# Schematic Design (原理图设计)

Methodology for converting a written spec into a correct schematic using the
`tools/lceda` wrapper. Every command below runs from the project root; if
`.pcb3d/kit` is missing run `npx pcb3d@latest init --here` first. All tools
print one JSON object (`{ok:true, value:…}` / `{ok:false, error:…}`); check
`ok` before continuing. Never open/close the editor session yourself — use the
persisted session (`node .pcb3d/kit/tools/lceda/lceda.mjs session`).

## Read this first

| Task | Read | Notes |
|---|---|---|
| Decompose a spec into blocks, build the power tree | this file, Steps 1–2 | then `references/power-and-decoupling.md` |
| Pick parts (LCSC / JLC class / packages) | `references/part-selection.md` | exact lookup only; C99… = reject |
| Wire devices through the Source API | `references/wiring-source-api.md` | pin coords, `--net` on every wire |
| Name nets / draw power & ground | `references/net-naming.md` | UPPER_SNAKE, flag rotations |
| Wire a specific interface (USB/I2C/UART/SWD/reset) | `references/interfaces.md` | pull-ups, series R, ESD |
| Place decoupling / size power | `references/power-and-decoupling.md` | `tools/calc` for numbers |
| Finish: DRC triage + netlist proof | `references/acceptance.md` | the gate; do not skip |

## Workflow

State machine position: stage `schematic` in `.pcb3d/state.json` (must start
after `spec` is `passed`). Evidence you must produce:
`.pcb3d/evidence/sch-drc.json` and `hardware/exports/netlist.net`.

### Step 0 — Read the spec
`docs/spec.md` is the contract. Extract: functions, interfaces, power sources,
acceptance criteria. If the spec is missing or ambiguous, stop and ask.

### Step 1 — Decompose into blocks
Write the block list into `docs/spec.md` (§ blocks) before touching the EDA:
one line per block (power in, MCU, USB bridge, sensors, indicators, debug).
Each block gets: inputs, outputs, supply rail(s), and the recipe it maps to
(`ls .pcb3d/kit/recipes/*.json`). Instantiate recipe blocks verbatim — parts
AND nets — then adapt only what the spec forces you to change.

### Step 2 — Power tree
Draw the tree from source → rails → consumers, with currents:
`USB 5 V → [LDO 3.3 V @ ≤ 0.5 A] → MCU (350 mA peak) + sensors (20 mA)`.
Size with the calculators (stdlib, JSON out):

```
python .pcb3d/kit/tools/calc/current_limit_resistor.py --vin 5 --vout 3.3 --current 0.35   # LDO dissipation
python .pcb3d/kit/tools/calc/trace_width.py --current 0.5 --copper-oz 1 --temp-rise 10     # rail width preview
python .pcb3d/kit/tools/calc/voltage_divider.py --vin 5 --r1 10000 --r2 1000 --load 100000  # sense dividers
```

Record the tree and numbers in `docs/spec.md`. Full method:
`references/power-and-decoupling.md`.

### Step 3 — Select parts (hard rules)
| Rule | Command / check |
|---|---|
| Exact lookup only | `node .pcb3d/kit/tools/lceda/lceda.mjs part lookup --lcsc C21190` |
| Never trust fuzzy results | `part search --q "…"` hits starting with `C99` are community pseudo numbers — reject |
| Record `JLCPCB Part Class` per part | from `part lookup` output; write it into the BOM sheet / spec table |
| Prefer Basic | Extended parts allowed only with a spec reason; list them for review |
| In stock + hand-solderable | SOIC/SOT/TQFP > QFN/BGA unless told otherwise |

Details and failure modes: `references/part-selection.md`.

### Step 4 — Place devices
One block at a time, grid 10 mil in schematic units (tool works in 10 mil):

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch place --lcsc C21190 --designator U1 --x 400 --y 300 --page P1
node .pcb3d/kit/tools/lceda/lceda.mjs sch pins --designator U1      # ALWAYS, before wiring
node .pcb3d/kit/tools/lceda/lceda.mjs sch save
```

`sch place` returns the placed pins and verifies symbol+footprint binding; if
DRC later reports `MISSDEVICE`/`MISSFOOTPRINT`, re-run `sch place` with the
same device — the tool heals the binding via `SourcePrimitiveComponent.replace`.
`sch pins` is mandatory: symbols have per-library pin layouts and some symbols
return `[]` from one geometry path and need the fallback chain the tool already
implements.

### Step 5 — Wire
Orthogonal wires only, endpoints exactly on pin coordinates from `sch pins`,
`--net` on every wire, T-junctions split into two wires, net flags at
rotation 0 (power) / 180 (ground):

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch wire --points x1,y1,x2,y2,x2,y3 --net USB_DP
node .pcb3d/kit/tools/lceda/lceda.mjs sch netflag --type power --net V3V3 --x 400 --y 280 --rotation 0
node .pcb3d/kit/tools/lceda/lceda.mjs sch netflag --type ground --net GND --x 400 --y 340 --rotation 180
node .pcb3d/kit/tools/lceda/lceda.mjs sch netlabel --net USB_DP --x 450 --y 300   # label on an existing wire
```

Complete conventions (including the coordinates rule and why crossings do not
connect): `references/wiring-source-api.md`. Net names:
`references/net-naming.md`.

### Step 6 — Check DRC, then save

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch drc --out .pcb3d/evidence/sch-drc.json
```

`SHOWDANDLING` = net with a single pin. Expected on intentional stubs
(pins you will join on another page or at PCB import); everything else is a
finding to fix. Classification table and acceptable findings:
`references/acceptance.md`.

### Step 7 — Prove connectivity (the gate)

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch netlist --out hardware/exports/netlist.net
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/netlist_check.py \
    --netlist hardware/exports/netlist.net --expect docs/spec-nets.json
```

`docs/spec-nets.json` is the expectation file derived from the spec/recipes
(format in `references/acceptance.md`). `netlist_check.py` reports
`missing_nets`, `unexpected_nets`, `pin_mismatches` — all must be empty.
Then export the BOM snapshot (`sch bom`) and gate the stage:

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch bom --out hardware/exports/bom.csv --csv
npx pcb3d gate schematic --evidence .pcb3d/evidence/sch-drc.json --evidence hardware/exports/netlist.net
```

## Non-negotiables

1. No fuzzy part numbers. No `C99…` numbers anywhere in the design.
2. Every wire carries a net name (wire or flag or label) — unnamed wires fail review.
3. Pin coordinates come from `sch pins`, never from memory or datasheets.
4. Decoupling exists on every rail, at every VDD pin pair (recipe `decoupling-mcu`).
5. The schematic stage is not "passed" until `netlist_check.py` exits 0 and
   `sch-drc.json` shows zero error-class findings.
6. All numbers you quote (currents, divider ratios, LED currents) come from
   `tools/calc` JSON output, not from memory.

## Glossary (bilingual)

| EN | 中文 | Note |
|---|---|---|
| schematic | 原理图 | the artifact this skill owns |
| designator | 位号 | U1, R1, C1 … |
| net / net label | 网络 / 网络标签 | named connection |
| net flag | 网络端口/电源端口 | power/ground symbol |
| wire | 导线 | orthogonal segments only |
| footprint | 封装 | PCB-side shape bound to the part |
| device | 器件 | symbol + footprint + part number |
| DRC | 设计规则检查 | `sch drc`, verbose + classified |
| netlist | 网表 | Protel2 export, the acceptance proof |
| BOM | 物料清单 | `sch bom --csv` |
| JLCPCB Part Class | 基础/扩展料 | Basic (基础) preferred |
| pseudo number | 伪料号 | `C99…` from fuzzy search — reject |
