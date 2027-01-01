# Materials: PLA / PETG / ABS / ASA / TPU

Choose material BEFORE finalizing fits — shrinkage and creep change tolerances
(tolerances.md). Values below are typical handbook figures for FDM; always verify against
the specific filament datasheet and your own calibration prints.

## Comparison

| | PLA | PETG | ABS | ASA | TPU |
|---|---|---|---|---|---|
| Print difficulty (stock printer) | easiest | easy | hard (needs enclosure/draft shield) | hard | medium (slow, direct-drive) |
| Stiffness | high | medium-high | medium-high | medium-high | rubbery |
| Toughness (impact) | brittle-ish | tough | tough | tough | very tough |
| Max service temp | ~50–60 °C | ~70–80 °C | ~90–100 °C | ~95 °C | ~60–80 °C (grade-dependent) |
| Outdoor / UV | poor | fair | poor (fades) | excellent | grade-dependent |
| Shrinkage (typical) | 0.3–0.5% | 0.4–0.8% | 0.8–1.5% | 0.8–1.5% | low (flex absorbs) |
| Warp on large parts | low | low-medium | high | high | n/a |
| Fumes | low | low | styrene — ventilate | styrene — ventilate | low |
| Self-tap M3 pilot | 2.9 mm | 2.8 mm | 2.8 mm (range 2.8–3.0) | 2.8 mm | n/a (screws strip) |
| Best for | prototypes, stiff fixtures | enclosures, clips, anything handled | hot environments (cars), housings near electronics | outdoor enclosures, UV exposure | gaskets, bumpers, snap features, cable glands |

## Selection rules for enclosures (外壳)

1. Default **PETG**: tougher than PLA, forgiving to print, ok near warm electronics.
2. **PLA** for fast prototypes and the first gate loop; reprint the final in PETG if the
   device will live in a car, sun, or above 45 °C ambient (PLA sags — a PLA enclosure on a
   router deforms).
3. **ABS** (or ASA) when near heat sources (> 60 °C) or when the spec demands it; print
   enclosed, expect looser fits: bias design clearances to `loose` (0.4) and split parts
   over ~150 mm.
4. **ASA** replaces ABS whenever the part goes outdoors (UV stability), same shrink behavior.
5. **TPU** never for the shell (too compliant for mounting bosses) — use for gaskets under
   lids, bumper overmolds, and cable strain-relief glands.

## Shrinkage → tolerance consequences

| Largest dimension | PLA/PETG | ABS/ASA |
|---|---|---|
| <= 100 mm | ignore | add ~0.5–1 mm to outside dims or scale 100.5–101% |
| 100–150 mm | fits still ok with default clearances | split the part; loose fits everywhere |
| > 150 mm | consider splitting; measure a calibration print first | split required; anneal-in-mold thinking; expect visible warp without a heated, closed chamber |

Practical check: print a 20 mm calibration cube + a 3.4 mm hole before batch printing;
measure with calipers; adjust `clearance` in design.yaml rather than editing geometry.

## Other practical notes

- Heat-set inserts work in all rigid materials; in ABS use 5–10 °C lower iron temp than PLA.
- PETG creeps under constant screw load — heat-set inserts + not-overtorqued screws; check
  screw tension after a week for critical lids.
- Annealing (PLA/PETG) improves heat deflection but distorts fits — anneal BEFORE final fit
  checks, never after.
- Keep filament dry (PETG and TPU especially): wet filament = stringing into the PCB cavity.
