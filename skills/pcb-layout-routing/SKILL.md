---
name: pcb-layout-routing
description: Place and route the PCB (PCB布局/布线) in 嘉立创EDA专业版 / EasyEDA Pro via the lceda CLI - board outline and mechanical constraints, floorplan placement by block, decoupling at pins, interfaces at board edges, ground-first routing, power trunks sized with trace_width.py, differential pairs, copper pours, JLCPCB-aware design rules, autorouter honesty limits and DRC closure with evidence. Use when the workflow stage is pcb-placement, pcb-routing or pcb-drc, or the task mentions PCB layout, PCB routing, placement, floorplan, autoroute, stack-up, mounting holes, antenna keep-out, courtyard, copper pour, vias, trace width, DRC, or turning a passed schematic into a manufacturable board.
license: Apache-2.0
compatibility: Requires Node.js ≥ 20; lceda-pro/easyeda-pro desktop client ≥ 4.1.70 for editor operations; Python 3.12 via uv for verify/calc tools
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# PCB Layout and Routing (PCB布局与布线)

Stages `pcb-placement` → `pcb-routing` → `pcb-drc` in `.pcb3d/state.json`.
Start only after `schematic` (and `schematic-review` where required) are
`passed`. PCB coordinates are **mil**; commands accepting `--unit mm` convert
internally. All commands from the project root via
`node .pcb3d/kit/tools/lceda/lceda.mjs …`.

## Read this first

| Task | Read | Notes |
|---|---|---|
| Choose 2 vs 4 layers, layer order | `references/stackup.md` | default 2L signal/GND pour |
| Draw outline, mounting holes, keep-outs | this file, Step 1 | + `references/placement.md` |
| Floorplan and place components | `references/placement.md` | imported parts land OUTSIDE the outline |
| Route power/GND/signals, pours | `references/routing.md` | ground first, width from trace_width.py |
| Set design rules (JLC-aware) | `references/jlc-design-rules.md` | values from kit/rules YAML |
| Autorouter use and its limits | `references/routing.md` § autorouter | review EVERYTHING it produces |
| Close the stage: DRC + evidence | `references/pcb-acceptance.md` | pcb-drc.json + jlc_lint.py |

## Workflow

### Step 1 — Board outline and mechanics

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb outline --rect 0,0,1181,787 --unit mil
```

- Size from the enclosure intent: connectors on edges, antenna modules at a
  board corner/edge, ≥ 2 mm component-to-edge margin.
- Mounting holes: `H1…` designators, 3.2 mm for M3, ≥ 0.5 mm copper keep-out
  around them, ≥ 2.5 mm from the edge; positions must match
  `enclosure/board.json` later (`pcb place` / outline coordinates are the
  interface — record them in `docs/spec.md`).
- Antenna keep-out: no copper inside the module datasheet keep-out region
  (record the bbox for `board.json → keepouts`).

### Step 2 — Import schematic, then PLACE EVERYTHING INSIDE THE OUTLINE

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb import
node .pcb3d/kit/tools/lceda/lceda.mjs pcb components      # check layer/x/y of every part
node .pcb3d/kit/tools/lceda/lceda.mjs pcb place --designator R1 --x 2000 --y 1500 --rotation 90
node .pcb3d/kit/tools/lceda/lceda.mjs pcb place --designator J1 --x 2000 --y 60 --bottom
```

CRITICAL: components imported from the schematic land OUTSIDE the board
outline and the native DRC does NOT flag out-of-outline components. Moving
every component into the outline is your job; `tools/verify/jlc_lint.py`
checks it independently at acceptance. Method:
`references/placement.md`.

### Step 3 — Design rules before routing

Set net classes/vias from `kit/rules/design-rules-defaults.yaml`
(default 0.25 mm / 0.2 mm clearance, via 0.8/0.3 mm; power per
`trace_width.py`). Numbers and how they map to JLC minimums:
`references/jlc-design-rules.md`.

**Raise the via rule before routing.** The EDA rule set's default via
(0.61/0.30 mm) leaves a 0.15 mm annular ring — below JLC's 0.18 mm minimum for
2-layer 1 oz — and the native DRC never compares it with a fab limit. Set the via
default so the ring is ≥ 0.25 mm (`(outer − drill)/2`):

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb rules --path "Physics.Via Size.viaSize.form" \
    --set viaOuterdiameterDefault=0.82,viaInnerdiameterDefault=0.3
```

Existing vias: `pcb via-resize --diameter 32 --hole 12` (or `--net` / `--id`). The
proof is in the export: `gerber_check.py` fails with `GER-ANNULAR-RING` otherwise.

### Step 4 — Route

Order: ground → power trunks → critical signals (USB pair, crystal, reset) →
everything else. Width from the calculator, not habit:

```
python .pcb3d/kit/tools/calc/trace_width.py --current 1.0 --copper-oz 1 --temp-rise 10 --length 50
python .pcb3d/kit/tools/calc/vias.py --current 2.0 --via-diameter 0.6 --drill 0.3
```

Method, via strategy, differential pairs, return paths:
`references/routing.md`.

### Step 5 — Autorouter (optional, limited)

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb autoroute --nets SIG1,SIG2 --ignore GND,3V3
```

The classic engine is acceptable for simple boards only (2-layer, no RF, no
matched-length groups, ≤ ~30 nets). It NEVER routes ground/power sensibly:
exclude those nets and route them by hand. Review every autorouted segment —
autoroute output is guilty until reviewed. The engine leaves debris (slivers,
dead-end vias, polyline spurs): `pcb prune-stubs --dry-run`, then
`pcb prune-stubs`, then `pcb drc` (a deleted route shows as "No Connection" —
re-route that net). Details: `references/routing.md` § Autorouter.

### Step 6 — Pours and stitching

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb pour --net GND --layers top,bottom
node .pcb3d/kit/tools/lceda/lceda.mjs pcb save
```

Pour after routing; add via stitching along the ground return paths; re-pour
after any move. `pouredRegions` must be > 0 (a border made from the `'R'`
rectangle shortcut never fills — `pcb pour` uses a vertex list); islands are
removed by default because the native DRC reports them as "No Connection".
Confirm in the export: `gerber_check.py → layers.top.copper_areas > 0`. Method:
`references/routing.md` § Pours.

### Step 7 — DRC and gate

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb drc --out .pcb3d/evidence/pcb-drc.json
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/jlc_lint.py \
    --board-json enclosure/board.json --drc .pcb3d/evidence/pcb-drc.json \
    --rules .pcb3d/kit/rules/jlc-capabilities.yaml
node .pcb3d/kit/tools/lceda/lceda.mjs pcb screenshot --out hardware/exports/pcb.png
npx pcb3d gate pcb-routing --evidence .pcb3d/evidence/pcb-drc.json
npx pcb3d gate pcb-drc --evidence .pcb3d/evidence/pcb-drc.json
```

Zero-error DRC + clean `jlc_lint.py` is the pass condition; triage rules and
the acceptance checklist live in `references/pcb-acceptance.md`.

## Non-negotiables

1. Nothing outside the outline. The native DRC will not tell you; check with
   `pcb components` and `jlc_lint.py`.
2. Trace widths come from `trace_width.py`; via counts from `vias.py`.
3. Ground is routed first (pour/plane), power second, signals last.
4. Decoupling caps sit at their pins — this was decided in the schematic, the
   PCB must honor it.
5. Every stage change is saved (`pcb save`) and evidenced
   (`.pcb3d/evidence/pcb-drc.json`).

## Glossary (bilingual)

| EN | 中文 | Note |
|---|---|---|
| placement / layout | 布局 | floorplan + positions |
| routing | 布线 | trace geometry |
| board outline | 板框 | layer 11 closed polyline |
| copper pour | 铺铜 | GND pour top+bottom |
| via | 过孔 | default pad 0.6 / drill 0.3 mm |
| courtyard | 器件封装边界 | overlap margin 0.25 mm |
| silkscreen | 丝印 | legend, min line 0.15 mm |
| ratsnest | 飞线 | unrouted connections |
| keep-out | 禁布区 | antenna, mounting holes |
| DRC | 设计规则检查 | `pcb drc` + evidence file |
| autorouter | 自动布线 | classic engine, limited |
