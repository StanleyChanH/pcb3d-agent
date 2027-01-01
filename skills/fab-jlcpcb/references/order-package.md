# Order Package (下单包)

## hardware/fab/ structure

```
hardware/fab/
├── Gerber_<project>.zip   # Gerber zip as exported by `lceda.mjs export --what gerber`
├── BOM.<ext>              # exported BOM; csv is UTF-16LE tab-separated (tool fixed extension)
├── CPL.<ext>              # pick-and-place; same encoding; base name shared with BOM
└── FABRICATION.md         # board parameters for the order form (template below)
```

`fab_package_check.py --fab hardware/fab` validates this structure (missing /
empty / naming). STEP/PDF exports land in `hardware/exports/` (or fab/ when
exported with `--what …,step,pdf --out hardware/fab`), not part of the order
package unless the assembler asks.

## FABRICATION.md template (fill every bracket)

```markdown
# Fabrication parameters — <project>

| Parameter | Value |
|---|---|
| Board size | <W × H mm> (from gerber_check.py board) |
| Layers | <2 | 4 (+ stack order if 4L: signal/GND/PWR/signal)> |
| Thickness | <1.6 mm> |
| Copper weight | <1 oz outer; inner 0.5 oz if 4L> |
| Solder mask color | <green> |
| Silkscreen color | <white> |
| Surface finish | <HASL (leadfree) | ENIG — ENIG for fine pitch/BGA> |
| Impedance control | <no | yes: <target Ω per interface, layer pair>> |
| Min trace/space | <from gerber_check.py> |
| Min drill | <from gerber_check.py> |
| Via process | <tented | plugged for via-in-pad> |
| Panel | <single | panel by JLC | self-panelized: V-cut / mouse bite> |
| Gold fingers / castellated | <no | yes> |
| Extended parts in BOM | <list with loading-fee note, or "none"> |
| Special notes | <e.g. antenna keep-out must stay free of legend> |
```

Every number in this file must be traceable to a verify-tool output
(`gerber_check.py`, `bom_check.py`) — the reviewer re-derives them.

## Ordering flow (human does this)

1. Human opens the JLC order page and uploads `Gerber_*.zip`; the quote
   appears from the board parameters.
2. Order form gets the values from `FABRICATION.md` — the agent's job is to
   make that file complete enough that the human never guesses.
3. If assembly is ordered: upload BOM + CPL; check each Extended part's
   loading fee shown by JLC against the expectation in FABRICATION.md.
4. **The agent does not click "submit"/"pay".** With the user's explicit
   consent only, the agent may open `getPcbOrderUrl` links from the order
   flow for the user. Auto-payment or auto-confirmation is forbidden.

## Stencil

- Needed for hand/reflow soldering of SMD parts; not needed for JLC assembly
  (they stencil in-house).
- Order the stencil for the SAME Gerber zip so openings match.
- Note in FABRICATION.md if any pad was modified (via-in-pad fill) so the
  stencil vendor knows.

## After ordering (hand-off)

- Record the order number and date in `docs/` (no credentials in git).
- The next stage (`board-interface`) continues with enclosure work while
  boards ship; fab package stays in `hardware/fab/` untouched.
