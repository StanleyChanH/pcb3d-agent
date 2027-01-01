# Part Selection (选型)

Rules for choosing parts and getting real LCSC numbers into the design.

## The only trusted lookup path

```
node .pcb3d/kit/tools/lceda/lceda.mjs part lookup --lcsc C21190          # exact, never fuzzy
node .pcb3d/kit/tools/lceda/lceda.mjs part lookup --lcsc C21190 --multi  # multi-part detail
node .pcb3d/kit/tools/lceda/lceda.mjs part search --q "ME6211C33" --limit 10   # discovery ONLY
```

- `part lookup` is authoritative: it verifies the number exists and returns the
  device you can place with `sch place --lcsc …`.
- `part search` is for discovering candidates. Its results may include pseudo
  numbers starting with `C99` — community placeholders that do NOT exist as real
  LCSC stock. Never place them, never write them into a BOM or spec. If you got
  a `C99…` number from search or from a recipe/llm memory, resolve it to a real
  number with `part lookup` or a fresh search, or pick another part.

## JLCPCB Part Class — record it for every part

| Class | 中文 | Cost impact | Policy |
|---|---|---|---|
| Basic | 基础料 | no loading fee | default choice for passives, common ICs, connectors |
| Extended | 扩展料 | per-part engineering fee + per-piece loading fee | allowed with a spec reason; list every Extended part in the review report |
| unknown | 未分类 | bom_check fails until resolved | treat as an error, not a warning |

Record the class per part in `docs/spec.md` (part table) so `bom_check.py`
and the design reviewer can re-verify. `tools/verify/bom_check.py --rules
.pcb3d/kit/rules/jlc-capabilities.yaml` enforces this at fab time.

## Selection order (stop at the first passing candidate)

1. **Meets the spec exactly** (voltage, current, interface, temperature).
2. **JLC Basic class** — same function in Basic wins over Extended.
3. **In stock** (lookup reports availability; a basic-class part out of stock is
   a bad part for this flow).
4. **Hand-solderable package** unless told otherwise:
   - good: 0402/0603/0805 passives, SOT-23/SOT-223/SOT-89, SOIC, TSSOP, MSOP,
     SOP modules, DPAK, TO-252, through-hole headers
   - avoid without reason: QFN/DFN ≤ 0.5 mm pitch (needs paste skill), BGA,
     0201, LGA with bottom pads, PoP
5. **Decent datasheet + defined footprint** — a part whose EasyEDA footprint
   has no courtyard/pad model is a PCB-stage landmine.

## Value conventions

- Resistors: 1% E96 values (the `led_resistor.py` / `current_limit_resistor.py`
  calculators already snap to E96). Standardize on one package per design
  (e.g. all 0402) unless current forces 0805/1206.
- Capacitors: X7R/X5R dielectric only; voltage rating ≥ 2× rail for ceramics
  at 3.3/5 V, and account for DC-bias derating (a "10 µF" X5R at 3.3 V may
  deliver ~5 µF).
- LCSC numbers you cannot verify 100%: keep `"lcsc_confidence": "verify"` in
  the recipe and confirm with `part lookup` before placement.

## First-placement failure mode

The first placement of a device in a project can leave the device→footprint
binding incomplete — DRC reports `MISSDEVICE` / `MISSFOOTPRINT` even though the
part looks fine. Fix: re-run `sch place` with the same device; the tool heals
the binding via `SourcePrimitiveComponent.replace`. Then re-run `sch drc`.

## BOM hygiene

- One LCSC number per designator; no "or equivalent" in the BOM.
- Same value + same package → same LCSC number wherever possible (fewer
  Extended parts, cheaper placement).
- Reference ranges: use designator prefixes consistently (U, R, C, D, Q, J, SW,
  H for mechanical holes).
