---
name: design-review
description: Independent adversarial design review (评审/审查) of schematics and PCBs authored by a DIFFERENT agent session - re-verify connectivity against docs/spec-nets.json, power budgets, missing pull-ups, pin mux conflicts, polarity, decoupling, ESD, footprint-vs-part match, LCSC numbers real and in stock; PCB side DRC report triage with P0/P1/P2 severities, out-of-outline components, courtyard overlaps, trace width vs current via trace_width.py, via count, silkscreen, mounting holes and connector positions vs the mechanical spec. Use when the workflow reaches the schematic-review gate or pcb-drc review, or the user asks to review, check, audit or sign off a schematic (原理图), PCB layout, DRC evidence, or the design before Gerber/BOM/JLCPCB export.
license: Apache-2.0
compatibility: Requires Node.js ≥ 20; lceda-pro/easyeda-pro desktop client ≥ 4.1.70 for editor operations; Python 3.12 via uv for verify/calc tools
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# Design Review (独立评审)

You are the reviewer. This skill is only valid when executed by a FRESH
agent/context that did NOT author the design being reviewed — no shared
memory, no trust in the author's summaries. Your output is a signed report at
`docs/review/<stage>-review.md` (template: `references/report-template.md`).

## Read this first

| Task | Read | Notes |
|---|---|---|
| Review a schematic | `references/schematic-review-checklist.md` | connectivity, power, mux, polarity, BOM |
| Review a PCB | `references/pcb-review-checklist.md` | placement, widths, vias, silkscreen, mechanics |
| Classify DRC findings | `references/drc-triage.md` | P0/P1/P2 definitions and examples |
| Write the report | `references/report-template.md` | fixed template, P0 = must fix |

## Rules of engagement (violating any voids the review)

1. **Independence.** Never review a design you (this session) authored. If you
   authored it, stop and say so — the review must be re-assigned.
2. **Termination criteria BEFORE starting.** Write them at the top of the
   report draft first: what evidence would make you pass/fail, per gate. Do
   not tune them after seeing results.
3. **Re-derive every number.** Recompute currents, widths, divider ratios with
   `python .pcb3d/kit/tools/calc/*.py` and compare. Never accept the author's
   numbers, even when they look right.
4. **Cite evidence for every finding**: designator, pin, net, coordinate, file
   path. A finding without an anchor is an opinion, not a finding.
5. **Never accept verbal "0 DRC".** Claims require regenerated evidence files
   you ran yourself: `.pcb3d/evidence/pcb-drc.json` / `sch-drc.json` (rerun
   `pcb drc` / `sch drc` with your own `--out` and read the file).
6. **Read-only on the design.** You run checks; you never fix, move, or edit
   the EDA project. Fixes belong to the author after the report.

## Review flow

### Schematic review (stage `schematic-review`)

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch drc --out .pcb3d/evidence/sch-drc.json
node .pcb3d/kit/tools/lceda/lceda.mjs sch netlist --out hardware/exports/netlist.net
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/netlist_check.py \
    --netlist hardware/exports/netlist.net --expect docs/spec-nets.json
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/bom_check.py \
    --bom hardware/exports/bom.csv --rules .pcb3d/kit/rules/jlc-capabilities.yaml
```

Then the manual checklist: `references/schematic-review-checklist.md`.

### PCB review (evidence for `pcb-drc` gate)

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb drc --out .pcb3d/evidence/pcb-drc.json
uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/jlc_lint.py \
    --board-json enclosure/board.json --drc .pcb3d/evidence/pcb-drc.json \
    --rules .pcb3d/kit/rules/jlc-capabilities.yaml
```

Then: `references/pcb-review-checklist.md` (includes the out-of-outline sweep
native DRC does not do) and per-net width/via re-derivation with
`trace_width.py` / `vias.py`.

## Severity model

| Severity | Meaning | Consequence |
|---|---|---|
| **P0** | wrong connectivity, short/open, over-stress, missing protection, fabrication-blocking | MUST fix before the stage gate or any next stage |
| **P1** | reliability/cost risk (thin trace near limit, missing stitch, Extended part unrecorded) | fix before fab export; documented waiver allowed |
| **P2** | polish (silkscreen, naming, doc gaps) | fix or waive, record decision |

Full definitions and DRC-finding mapping: `references/drc-triage.md`.

## Verdicts

- `pass` — no P0, no unexplained P1; next stage may start.
- `fail` — any P0; the author fixes, then the SAME gates re-run with fresh
  evidence (re-review the deltas AND the ripple: one fix can break a pour).
- `blocked` — missing evidence (no netlist, no spec-nets.json, editor session
  unavailable). Do not guess; list what is missing.

## Report

Write `docs/review/<stage>-review.md` using `references/report-template.md`
verbatim structure: termination criteria, evidence list (file paths + your own
command outputs), findings table (P0/P1/P2 with anchors), re-derived numbers
table, verdict. Report names in use: `schematic-review.md`,
`pcb-review.md`. Contract: report files live in `docs/review/`
(docs/CONTRACTS.md §2, §7 stage `schematic-review`).

## Glossary (bilingual)

| EN | 中文 | Note |
|---|---|---|
| review | 评审 | this skill's whole job |
| finding | 问题项 | must carry designator/pin/net/coordinate |
| severity | 严重度 | P0/P1/P2 |
| evidence | 证据 | regenerated files, not claims |
| verdict | 结论 | pass / fail / blocked |
| out-of-outline | 板框外器件 | native DRC blind spot — lint checks it |
