# Stack-up (叠层)

## Choosing 2 vs 4 layers

| Criterion | 2 layers | 4 layers |
|---|---|---|
| Board has USB FS/HS, matched-length groups, or RF | rarely adequate | default |
| MCU with BGA or ≤ 0.5 mm pitch QFN | fan-out pain | fan-out via inner layers |
| Wi-Fi module with antenna keep-out | ok if module at edge | better return paths |
| Cost-sensitive simple boards (LED driver, sensor node) | default | overkill |
| > ~120 components or > 2 power rails | plan for pain | recommended |

Default for this kit's projects: **2 layers, 1.6 mm FR4, 1 oz copper**, unless
the spec names a requirement above.

## Layer order

| Layers | Use |
|---|---|
| 2L | top: signal + GND pour; bottom: signal + GND pour. Power as wide traces on the pour |
| 4L (JLC standard) | L1 signal · L2 GND (plane) · L3 PWR (rails as pour regions) · L4 signal |

Rules:
- Never put a signal layer directly against a power plane without a GND
  reference adjacent — return paths live in GND (`references/routing.md`).
- 4L GND plane is continuous: no routing on L2, no slots crossing busy return
  regions.
- On 2L, treat the GND pour as the plane: stitch top and bottom pours every
  ~10 mm, and never split the bottom pour with a long signal highway.

## JLC 4-layer stack notes

- JLC's standard 4-layer uses inner 0.5 oz / outer 1 oz copper (options and
  profile values in `kit/rules/jlc-capabilities.yaml`, profile
  `standard_4layer`).
- Impedance control (±10%) is only available at 4+ layers — do not claim
  90 Ω USB on a 2-layer board. Without an ordered impedance stack, route the
  USB pair as matched-length single-ended geometry and say so in FABRICATION.md.

## Thickness / copper options

| Parameter | Options (verified 2027-01-01, https://jlcpcb.com/capabilities) |
|---|---|
| thickness | 0.4 / 0.6 / 0.8 / 1.0 / 1.2 / 1.6 / 2.0 mm (≥ 2.5 mm = 12+ layers only) |
| outer copper | 1 / 2 oz (2L also 2.5 / 3.5 / 4.5 oz heavy copper) |
| inner copper | 0.5 / 1 / 2 oz |

Heavy copper (> 2 oz) raises minimum trace/space — re-check
`kit/rules/jlc-capabilities.yaml` before committing, and prefer a pour over
wide traces for current.

## Mechanical stack facts the enclosure skill depends on

- Board thickness is part of `enclosure/board.json` (`"thickness": 1.6`) — the
  enclosure floor/standoff geometry derives from it. If you change thickness
  after board.json was exported, re-run `board-json`.
- Component heights matter for the lid; connectors get `height` in board.json —
  verify the connector stands off the board edge cleanly (USB-C tabs overlap
  the edge cutout).
