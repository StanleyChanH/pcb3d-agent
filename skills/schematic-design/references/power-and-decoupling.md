# Power and Decoupling (电源与去耦)

## Power tree method

Draw the tree before placing anything, and record it in `docs/spec.md`:

```
source (USB-C VBUS 5 V, ≤ 500 mA negotiated default)
└── LDO ME6211C33 (500 mA, dropout ~100 mV @ 100 mA)
    ├── rail 3V3  (budget: MCU 350 mA peak Wi-Fi TX)
    │   ├── MCU module          350 mA peak
    │   ├── I2C pull-ups         ~3 mA
    │   └── LED indicator        3 mA
    └── headroom check: 350 + 3 + 3 = 356 mA ≤ 500 mA ✓
```

Per-rail checks (all numbers from `tools/calc` JSON, never from memory):

| Check | Command |
|---|---|
| Dropper/LDO dissipation (Vin−Vout)·I | `python .pcb3d/kit/tools/calc/current_limit_resistor.py --vin 5 --vout 3.3 --current 0.35` |
| Trace width preview per consumer | `python .pcb3d/kit/tools/calc/trace_width.py --current <A> --copper-oz 1 --temp-rise 10` |
| Sense divider accuracy | `python .pcb3d/kit/tools/calc/voltage_divider.py --vin 5 --r1 10000 --r2 1000 --load 100000` |

Rules:
- Sum worst-case per rail (peak, not average, for RF TX bursts).
- LDO: dissipation (Vin−Vout)·I must fit the package thermal budget
  (SOT-23-5 ≈ 250 °C/W on 1 oz pads → ~0.3 W comfortable). Above that, use a
  buck or a bigger package.
- Every rail gets a name from `references/net-naming.md` (3V3, 5V0, VBUS_IN)
  and a flag on every page where it is used.

## Decoupling network (use recipe `decoupling-mcu`)

| Cap | Value | Placement intent |
|---|---|---|
| HF | 100 nF X7R 0402, one per VDD/VSS pair | within ~2 mm of the pin, via to ground plane at the pad |
| Mid | 1 µF X5R 0402 per rail region | near the block |
| Bulk | 10 µF X5R 0805 | at rail entry / near the regulator output |
| EN delay | 1 µF on reset/EN nodes | with the 10 k pull-up |

Wiring in the schematic is trivial (caps between rail and GND); the *intent*
— which cap serves which pin — must be visible: place each decoupling cap next
to its VDD pin's symbol and name the local net `V3V3` via flag, so the netlist
and the PCB reviewer can map cap↔pin.

## Bulk / inrush

- Wi-Fi/BLE modules: budget the TX burst (~350 mA on ESP32-C3) into the bulk
  cap and regulator; 10 µF minimum at the module, 22 µF preferred.
- Motors/relays: separate rail or a dedicated regulator; never share the MCU
  rail with inrush loads.

## Sensing and scaling

- Dividers: keep divider current ≥ 100× the load current (usually an ADC
  input); check loading error with `voltage_divider.py --load <input_R>`.
  Above ~1 % error, buffer the node or raise R values.
- Current shunts and droppers: `current_limit_resistor.py`; note the
  recommended_rating_w (2× margin) and pick the package from its table
  (0402 = 1/16 W, 0603 = 1/10 W, 0805 = 1/8 W, 1206 = 1/4 W).

## LEDs

- One resistor per LED, low-side preferred; `led_resistor.py` gives the E96
  value and actual current. Indicators at 1–5 mA with modern high-efficiency
  parts.

## What NOT to do

- Do not parallel 100 nF caps "for more capacitance" instead of adding the
  missing bulk cap — HF caps at distance from the pin do nothing for HF.
- Do not decouple a rail that does not exist; first define the rail name.
- Do not place Y5V/Z5U dielectrics anywhere, ever.
- Do not leave a regulator's EN floating — tie to its rail (always-on) or to a
  GPIO with a pull-down/up defined.
