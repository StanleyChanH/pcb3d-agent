# PCB Review Checklist (PCB评审清单)

Evidence first (SKILL.md flow): your own `pcb drc --out .pcb3d/evidence/pcb-drc.json`
and `jlc_lint.py` run. Then this list.

## A. DRC evidence triage

- [ ] read the FULL findings list from your regenerated `pcb-drc.json` (not the author's copy) — classify each per `drc-triage.md`
- [ ] `jlc_lint.py` violations: all error-severity items are P0 by definition
- [ ] **out-of-outline components**: run the check yourself (`pcb components` + jlc_lint). Native DRC does NOT flag these — silence is not evidence

## B. Placement mechanics

- [ ] every component inside the outline; nothing straddling it
- [ ] courtyard overlaps: 0.25 mm minimum margin between different parts
- [ ] mounting holes: correct diameter (3.2 mm M3), ≥ 2.5 mm from edges, copper keep-out visible, positions match the mechanical spec (board.json `mounting_holes`)
- [ ] connectors: on the correct board edges per mechanical spec (board.json `connectors[].edge`); cable exits unobstructed
- [ ] buttons/LEDs positioned for enclosure access/cutouts (board.json kinds)
- [ ] antenna keep-out: no copper inside; bbox matches board.json `keepouts`
- [ ] decoupling caps within ~2 mm of their VDD pins

## C. Trace width vs current (re-derive, per power branch)

For each rail branch listed in `docs/spec.md`:

```
python .pcb3d/kit/tools/calc/trace_width.py --current <A> --copper-oz 1 --temp-rise 10 --length <mm>
```

- [ ] routed width ≥ calculator width (quote both numbers in the report)
- [ ] voltage drop over the calculated resistance is acceptable at the farthest consumer
- [ ] USB VBUS path sized for the connector's rating (≥ 3 A if 3 A claimed)
- [ ] internal-layer branches use the internal-layer width from the same output

## D. Via audit

```
python .pcb3d/kit/tools/calc/vias.py --current <A> --via-diameter 0.6 --drill 0.3
```

- [ ] power rail layer transitions have ≥ the computed via count, clustered
- [ ] drill ≥ 0.2 mm everywhere (0.15 mm only with written justification)
- [ ] no via-in-pad unless previously declared; test vias untented, others tented
- [ ] fast-signal layer changes have adjacent return vias

## E. Grounding and pours

- [ ] GND pour re-poured after the last move (check pour date vs last save in evidence)
- [ ] no slots/split necks < 0.3 mm in the return path under fast signals
- [ ] stitching vias along pour edges and around crystal/antenna regions
- [ ] thermal relief spokes sane on power pads (or solid connect for high current)

## F. Silkscreen and assembly

- [ ] no silkscreen on pads; text height ≥ 1.0 mm; line ≥ 0.15 mm
- [ ] designators readable and not duplicated/hidden under parts
- [ ] polarity marks present and correct for polarized caps, LEDs, diodes, IC pin-1
- [ ] connector labels on the silkscreen match board.json connector names

## G. Mechanical vs spec (board.json conformance)

- [ ] `board-json` outline matches the drawn outline (size within tolerance)
- [ ] connector `edge` + `center` values match actual positions
- [ ] board thickness matches the stack-up decision (default 1.6 mm)
- [ ] `enclosure/board.json` regenerated AFTER the last placement change — stale board.json is a P1

## H. Rules conformance

- [ ] design rules in the EDA project match `kit/rules/design-rules-defaults.yaml` (diff what you can read from the project)
- [ ] no value below the JLC profile minimums (`kit/rules/jlc-capabilities.yaml`)

## Verdict inputs

- P0 candidates: out-of-outline parts, courtyard overlap causing shorts,
  under-width power traces, missing return path under a fast signal, missing
  mounting holes vs mechanical spec, DRC errors of any kind.
- P1 candidates: thin GND necks, missing stitching, stale board.json,
  silkscreen on pads near fine-pitch, 0.15 mm drills.
