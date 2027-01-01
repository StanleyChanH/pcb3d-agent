# DRC Triage (DRC 分诊)

How to classify every finding from `sch drc` / `pcb drc` / `jlc_lint.py`.
Severity decides whether the design may proceed.

## Severity definitions

| Severity | Definition | Consequence |
|---|---|---|
| **P0** | Electrical correctness broken, over-stress possible, protection missing, or fabrication physically impossible. Also: any DRC **error** class finding, any `jlc_lint.py` error | MUST fix before stage gate; blocks every later stage |
| **P1** | Works today but risks reliability, cost, or assembly: margins near limits, missing stitching, stale evidence, unrecorded Extended parts, 0.15 mm drills | Fix before fab export; waiver possible with written justification in the report |
| **P2** | Cosmetic / documentation: naming style, silkscreen niceties, doc gaps | Fix or waive; record the decision |

## Schematic DRC finding mapping

| Finding | Severity | Notes |
|---|---|---|
| `SHOWDANDLING` on a declared stub (spec `stub_ok`, test point, later-joined net) | acceptable | explain in report; count them |
| `SHOWDANDLING` on anything else | **P0** | missing wire — the net never connects |
| `MISSDEVICE` / `MISSFOOTPRINT` | **P0** | binding broken; author must re-place and re-run DRC |
| duplicate designator | **P0** | corrupts netlist proof |
| unconnected pin | **P0** | unless it is a datasheet NC pin — verify against datasheet, then acceptable with note |
| short between nets | **P0** | |
| bus/port mismatch warnings | P1 | verify intent, fix or justify |

## PCB DRC / lint finding mapping

| Finding | Severity |
|---|---|
| clearance violation | **P0** (any) — must be resolved, not argued away |
| trace width below class / below calc requirement | **P0** on power paths; P1 on signals if ≥ JLC min and current < 0.3 A |
| out-of-outline component (only jlc_lint sees it) | **P0** |
| drill below profile minimum | **P0** if below 0.15 mm; P1 at 0.15–0.2 mm |
| copper-to-edge < 0.2 mm | **P0**; 0.2–0.3 mm P1 (margin); V-cut < 0.4 mm **P0** |
| courtyard overlap | **P0** if overlap could short; P1 if cosmetic-only |
| via without return via near a fast-signal layer change | P1 |
| silkscreen on pad / text < 1 mm | P2 (P1 if it impairs assembly of fine-pitch) |
| board size outside profile bounds (jlc_lint) | **P0** |
| stale board.json vs current layout | P1 |

## Acceptable findings (do NOT block the gate, but MUST be explained)

1. `SHOWDANDLING` on declared stubs — count and list them.
2. NC (no-connect) pins per datasheet.
3. Test-point stubs.
4. DRC infos (class `info` in verify tools' severity model: error fails,
   warning reported, info informational).

## Process

1. Triage EVERY finding; no mass-dismissing.
2. For each P0: name the fix (who does what), since P0 = author must act.
3. For each waiver (P1/P2 accepted): write justification + who accepted it in
   the report — an unrecorded waiver is a P1 finding against the reviewer.
4. Re-run DRC after fixes; a fix can introduce NEW findings (moved part breaks
   pour) — re-triage the whole report, not just the delta.
