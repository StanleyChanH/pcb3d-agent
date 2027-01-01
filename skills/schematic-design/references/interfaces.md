# Interfaces (接口)

Minimum-correct wiring per common interface. Recipes referenced live in
`.pcb3d/kit/recipes/`. All pin numbers/coordinates come from `sch pins` after
placing the device — the tables below are logical, not symbol pin numbers.

## USB (2.0 data + Type-C power)

| Element | Rule |
|---|---|
| CC pins | 5.1 k pull-down on CC1 AND CC2 (recipe `usb-c-power-cc-5k1`) for sink-only; 56 k pull-UP would declare source — never mix |
| D+/D− | route as a pair at PCB stage; schematic: connect D+↔D+, D−↔D− straight, no pull-ups, no series parts below 1 m cables |
| VBUS | ≥ 10 µF bulk at entry; TVS (5–6 V working) for user-pluggable boards |
| ESD | TVS array on D+/D− (e.g. USBLC6-class) if the connector is user-reachable; place at the connector at PCB stage |
| Shield | shell to GND directly, or 1 M ‖ 100 nF to break loops |

## I2C

| Element | Rule |
|---|---|
| Pull-ups | ONE pair per bus (recipe `i2c-pullups`), 4.7 k @ 3.3 V for ≤ 400 kHz typical; 2.2 k for heavy buses |
| Addressing | list all device addresses in the spec; check for conflicts |
| Levels | never mix 1.8 V and 3.3 V devices on one bus without a level shifter |
| Speed sanity | `rc_filter.py --r 4700 --c <bus_pF as F> --freq 400e3` for rise time |

## UART

| Element | Rule |
|---|---|
| Crossover | MCU_TX → bridge RX, MCU_RX ← bridge TX; name nets `MCU_UART1_TX` / `MCU_UART1_RX` so the crossover is visible |
| Bridge | CH340C recipe `usb-uart-bridge-ch340c`; V3 pin cap rule (100 nF at 5 V, tie-to-VCC at 3.3 V) |
| Series R | optional 100 Ω–1 k in series at MCU TX/RX for hot-plug protection; omit for internal headers |
| Levels | CH340 at 5 V VCC outputs ~5 V logic — run it at 3.3 V VCC or ensure the MCU is 5 V tolerant |

## SWD / JTAG debug

| Element | Rule |
|---|---|
| Header | recipe `swd-header` (VCC, SWDIO, SWCLK, GND; +NRST for Cortex-M) |
| Pull-ups | none required on SWDIO/SWCLK below ~10 cm traces; 10 k on NRST |
| ESP32-C3 | no SWD — JTAG on GPIO4–7/GPIO10 or the native USB-Serial/JTAG; do NOT wire SWD nets to it |

## Reset / boot

| Element | Rule |
|---|---|
| EN/NRST | 10 k pull-up to rail + 1 µF to GND (delay), button to GND (recipe `reset-boot-buttons`) |
| BOOT strap | 10 k pull-up (run mode), button to GND for download mode; check the MCU's strap table (ESP32-C3: GPIO2/8/9) |
| Polarity | verify the reset pin is active-low (NRST/EN) or active-high before wiring the button |

## MOSFET loads

Recipe `mosfet-low-side-switch`: 100 Ω gate series, 100 k gate pull-down,
load between +rail and drain; flyback diode across inductive loads; check
Rds(on) at Vgs = 3.3 V (not 4.5 V) and dissipation I²·Rds(on).

## ESD basics (applies to anything a human can touch)

- Anything on a connector gets either a TVS diode or a series resistor between
  the outside world and the silicon.
- TVS working voltage ≥ rail voltage; low capacitance (< 3 pF) for USB/I2C
  data lines.
- ESD parts land at the connector at PCB stage (first line of defense), not at
  the MCU.

## Per-interface acceptance additions

- USB: CC nets exist with exactly one 5.1 k each to GND.
- I2C: exactly one pull-up pair; every SDA/SCL net contains all devices listed in the spec.
- UART: TX/RX crossed; net names show direction.
- Reset: RC present; button shorts to GND, never to the rail.
