# Schematic Review Checklist (原理图评审清单)

Run the gates from SKILL.md first (sch drc, netlist_check, bom_check), then
work this list top to bottom. Every checked item gets a line in the report
evidence table.

## A. Connectivity vs spec

- [ ] `netlist_check.py` exit 0 — no `missing_nets`, no `unexpected_nets`, no `pin_mismatches` (paste the JSON into the report)
- [ ] `docs/spec-nets.json` derived from spec + recipes (spot-check 3 nets against `docs/spec.md` blocks)
- [ ] every `SHOWDANDLING` warning maps to a declared stub (`stub_ok` list or spec note)
- [ ] rails: every IC's VDD pins on the correct rail net (re-read `sch pins`, follow the netlist, not the drawing)
- [ ] no net named twice with different intent (search netlist for case variants)

## B. Power budget (re-derive)

- [ ] recompute per-rail worst-case current from datasheet numbers you looked up; compare against the tree in `docs/spec.md`
- [ ] regulator: Vin/Vout/Iout within datasheet SOA; dissipation via `current_limit_resistor.py` math; thermal plausible for the package
- [ ] each rail has: bulk cap value justified, decoupling per VDD pin pair (`decoupling-mcu` pattern), correct dielectric (X7R/X5R only)
- [ ] input protection: TVS/fuse on user-accessible power; polarity protection where reverse insertion is possible

## C. Missing pull-ups / straps / resets

- [ ] reset/EN: pull-up present, delay cap present, button-to-GND only (never to rail)
- [ ] boot/strap pins: level at reset matches the intended boot mode (check the MCU strap table yourself)
- [ ] I2C: exactly ONE pull-up pair per bus; value plausible for bus capacitance
- [ ] unused inputs: tied or driven per datasheet (floating CMOS inputs are P1)
- [ ] MOSFET gates: pull-down present so loads stay off during boot

## D. Pin mux and function conflicts

- [ ] every MCU pin's alternate function matches the net connected (open the mux table; a JTAG-default pin wired as GPIO is a classic P0)
- [ ] peripheral instances distinct (no two functions on UART1's TX simultaneously)
- [ ] 5 V tolerance respected where 5 V signals meet 3.3 V silicon
- [ ] USB DP/DM wired to the USB peripheral pins (e.g. ESP32-C3: GPIO19 = D+, GPIO18 = D−), not to arbitrary GPIOs

## E. Polarity and protection

- [ ] every electrolytic/polarized cap: + to the higher potential (check symbol pin 1 vs footprint)
- [ ] every LED: anode toward the driver, cathode toward GND (via resistor)
- [ ] every TVS: working voltage ≥ rail, direction correct (bidirectional vs unidirectional)
- [ ] MOSFETs: G/S/D correct; body diode direction sane for the topology
- [ ] connectors: pin 1 orientation matches mating side; shell/shield handling defined

## F. Decoupling and ESD

- [ ] 100 nF per VDD/VSS pair; 10 µF bulk per rail; 1 µF mid where blocks cluster
- [ ] ESD parts on every human-touchable interface (USB D+/D−, buttons on cables, connectors)
- [ ] crystal: load caps per datasheet CL, no other nets near it

## G. Footprint vs part match, LCSC hygiene

- [ ] `bom_check.py` ok:true — no `missing_lcsc`, no `pseudo_lcsc` (C99…), class counts sane
- [ ] each symbol's footprint matches the ordered package (SOIC-8 symbol on an SOP-8 footprint is fine; SOT-23 on SOT-89 is not)
- [ ] Extended parts justified in spec; Basic alternatives considered and recorded
- [ ] resistors 1% E96; capacitor voltage ≥ 2× rail; dielectric X7R/X5R

## H. Spec conformance spot checks

Pick the 3 spec claims with the highest failure cost and verify each against
the netlist/geometry (e.g. "USB powered" → does the 3V3 rail budget fit 500 mA
default VBUS?). Record verdicts individually.

## Verdict inputs

- P0 candidates: connectivity mismatch, wrong pin mux, reversed polarity on
  power, missing reset pull-up on an MCU that needs it, pseudo LCSC numbers,
  rail over-budget.
- Anything ambiguous → P1 with the open question written as a question.
