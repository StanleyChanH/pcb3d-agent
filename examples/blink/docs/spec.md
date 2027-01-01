# Specification — blink

USB-C powered indicator: a 5.1 kΩ CC1/CC2 sink signature, a 1 kΩ series resistor and a red LED.
The smallest design that exercises every stage of the pcb3d workflow with real fabrication data.

## Requirements

1. R1 When plugged into any USB-C source (either orientation) the LED lights; no data lines are used.
2. R2 Present the USB Type-C sink signature: 5.1 kΩ ±10 % from CC1 to GND and from CC2 to GND.
3. R3 LED current ≤ 5 mA at VBUS = 5 V (indicator only; the LED is rated 20 mA).
4. R4 Board is 30 × 20 mm, 2-layer, 1.6 mm FR-4, with four Ø3.2 mm non-plated M3 mounting holes.
5. R5 The USB-C receptacle faces the bottom edge so the cable exits the enclosure through one opening.
6. R6 All parts are LCSC-stocked; passives are JLCPCB **Basic** parts (the connector is Extended by necessity).
7. R7 Fits a 3D-printed box (PLA, 0.4 mm nozzle) with the PCB on self-tapping M3 standoffs.

## Blocks & interfaces

| Block | Function | Interfaces (in/out) | Key parts (LCSC #) |
|---|---|---|---|
| USB-C sink | VBUS, GND, CC1, CC2 brought out; D±/SS pairs unconnected | J1 receptacle → board nets | J1 USB-C 16P SMD **C2765186** (Extended, SHOU HAN) |
| CC signature | 5.1 kΩ from each CC line to GND | CC1/CC2 → GND | R1, R2 5.1 kΩ 0603 **C23186** (Basic, UNI-ROYAL) |
| LED indicator | 1 kΩ in series with a red LED from VBUS to GND | VBUS → R3 → LED → GND | R3 1 kΩ 0603 **C21190** (Basic), D1 red 0603 **C2286** (Basic, KENTO KT-0603R) |

## Power budget

| Rail | Source | Estimated load | Margin |
|---|---|---|---|
| VBUS (5 V) | USB-C source, sink only | LED branch (5 − 1.95 V) / 1 kΩ ≈ 3.1 mA; CC signature 2 × (5 / 5.1 kΩ) ≈ 2.0 mA | total < 6 mA — far below any source; R3 at 1 kΩ keeps the LED ≤ 3.1 mA (R3 met) |

## Net expectations

Verified by `netlist_check.py --expect docs/spec-nets.json` (`pcb3d/spec-nets.v1`, pins as `DESIGNATOR-PIN`):

| Net | Pins |
|---|---|
| GND | J1-A1B12, J1-B1A12, J1-13 (shield), J1-14 (shield), R1-2, R2-2, D1-2 (cathode) |
| VBUS | J1-A4B9, J1-B4A9, R3-1 |
| CC1 | J1-A5, R1-1 |
| CC2 | J1-B5, R2-1 |
| LED_A | R3-2, D1-1 (anode) |

No other net may exist (`allow_extra_nets: false`). D±, SBU and SuperSpeed pins stay unconnected
(`CHECKFLOATPIN` on J1 A6/A7/B6/B7/A8/B8 is expected and accepted).

## Mechanical constraints

- Board: rectangle 30.0 × 20.0 mm, origin (50.8, 50.8) mm in the EDA frame, 1.6 mm, 2 layers.
- Mounting: 4 × Ø3.2 mm NPTH on a 25 mm grid, centres at (2.5, 2.5), (27.5, 2.5), (2.5, 17.5), (27.5, 17.5) mm from the board origin (as built: 2.489 / 27.508 mm on the EDA grid → hole edge 0.889 mm from the board edge; ≥ 0.8 mm required).
- Connector: J1 centre on the bottom edge (edge at y = 50.8 mm), body overhang ≤ 1 mm, all pads inside the outline, ≥ 0.5 mm pad-to-edge.
- Enclosure: box_lid, wall 2.0 mm, floor 1.6 mm, lid 1.6 mm with a 2 mm lip, 0.5 mm XY clearance, 3 mm standoffs with M3 self-tap pilots, 1 mm feet, USB-C cutout on the bottom face derived from `board.json`, text "blink" on the lid. FDM PLA, 0.4 mm nozzle, 0.2 mm layers.

## Acceptance criteria

| # | Criterion | Tool check |
|---|---|---|
| A1 | Schematic DRC: 0 errors | `.pcb3d/evidence/sch-drc.json` → `after.errors === 0` |
| A2 | Netlist equals the table above | `netlist_check.py` ok against `docs/spec-nets.json` |
| A3 | Independent review passes | `docs/review/schematic-review.md`, `docs/review/pcb-review.md` verdict `pass` |
| A4 | PCB DRC strict pass, no component outside the outline | `.pcb3d/evidence/pcb-drc.json` → `gate.passed === true` |
| A5 | Fabrication package complete and within JLC standard capability | `.pcb3d/evidence/verify-report.json` → `ok: true` (9 gates) |
| A6 | board.json valid, 4 holes, J1 on the bottom edge | `validate_board.py`, `jlc_lint.py` |
| A7 | Enclosure: 0 mm³ interference with the real PCB STEP, min clearance ≥ 0.5 mm, watertight | `enclosure/checks/fit.json`, `mesh.json` |
| A8 | Print package present | `enclosure/PRINT.md`, `enclosure/build/manifest.json` |

## Decisions

- D1 LED current: R3 = 1 kΩ gives ≈ 3 mA at 5 V; accepted for a 20 mA-rated indicator LED.
- D2 The USB-C connector C2765186 is an Extended part (no Basic 16P SMD receptacle was chosen); accepted — the loading fee is declared in `hardware/fab/FABRICATION.md`.
- D3 Unused high-speed pins are left floating (no ESD array) — acceptable for a demo; a product design would add TVS.

## Out of scope

- USB-PD negotiation, data lines, ESD protection, firmware, panelization.
