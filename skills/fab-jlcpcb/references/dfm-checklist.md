# DFM Checklist (可制造性检查)

Run the machine gates first (SKILL.md Step 2), then this list. Anything on
this list that a gate already checks is marked [gate] — read the gate output,
do not re-derive by eye.

## Machine gates

- [gate] `run_all.py` exit 0 → `.pcb3d/evidence/verify-report.json`
- [gate] `fab_package_check.py` — package complete and named
- [gate] `bom_check.py` — no pseudo C99… LCSC, no missing LCSC, class counts recorded
- [gate] `gerber_check.py` — outline closed, board size in profile bounds, min trace/space/drill vs profile
- [gate] `cpl_check.py` — every BOM designator placed; bottom-side rows expected
- [gate] `jlc_lint.py` — out-of-outline, copper-to-edge, size, drill

## Manual DFM (scripts cannot judge)

### Copper and geometry

- [ ] copper-to-edge ≥ 0.3 mm everywhere except the deliberate connector
      overhang; V-cut edges ≥ 0.4 mm
- [ ] no copper slivers: parallel traces/pours necking under 0.1 mm
- [ ] no acid traps: acute (< 90°) inside corners on traced copper — re-break
      to 45°/135°
- [ ] pours updated after the final move (re-pour date ≥ last save)
- [ ] thermal reliefs on power pads; solid connects where current demands

### Holes and vias

- [ ] all drills ≥ 0.15 mm finished (0.2 preferred); annular ring per profile
- [ ] NPTH (mounting) holes not plated; copper keep-out 0.5 mm around them
- [ ] via-in-pad only where declared, with plugging noted in FABRICATION.md

### Silkscreen and legend

- [ ] line ≥ 0.15 mm; text height ≥ 1.0 mm; nothing on pads
- [ ] polarity marks for every polarized part; connector pin-1 labels
- [ ] board name + revision + date silkscreened (helps debugging for years)

### BOM / assembly

- [ ] every Extended part listed in FABRICATION.md with a fee note
- [ ] parts assembly-eligible (JLC parts library coverage — check the flagged
      ones on the order page)
- [ ] passives package consistency (0402-only policy honored)
- [ ] bottom-side parts minimized on 2-layer boards (rework cost)

### Panelization (if applicable)

- [ ] self-panelized: 5 mm process edges, 2 mm tooling holes, 1 mm fiducials
      3.85 mm from panel edge; ≥ 2 mm between boards (V-cut: 0 mm, straight
      lines across the whole panel, min panel 70×70)
- [ ] mouse bites symmetric (≥ 2 sets), tabs clear of components by ~1.5 mm
- [ ] assembly panels ≤ 250 × 250 mm
- [ ] or: "Panel by JLC" selected and the board is a rectangle/round single

### Hand-off hygiene

- [ ] FABRICATION.md filled completely, numbers traced to gate outputs
- [ ] verify report regenerated after the last design change
- [ ] git state clean/committed as the project policy requires (agent never
      commits on its own)
- [ ] STOP before payment — ordering is the human's step
