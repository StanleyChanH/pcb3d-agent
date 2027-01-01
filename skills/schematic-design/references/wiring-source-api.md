# Wiring via the Source API (走线 API)

How to connect devices with `tools/lceda` so that the result is reviewable and
the netlist proves it. Units: schematic coordinates are **10 mil**; the tool
takes your integers as-is and never rounds pin coordinates.

## Commands

```
node .pcb3d/kit/tools/lceda/lceda.mjs sch place --lcsc C21190 --designator U1 --x 400 --y 300 --rotation 0 --page P1
node .pcb3d/kit/tools/lceda/lceda.mjs sch pins --designator U1
node .pcb3d/kit/tools/lceda/lceda.mjs sch wire --points x1,y1,x2,y2,x2,y3 --net USB_DP
node .pcb3d/kit/tools/lceda/lceda.mjs sch netflag --type power --net V3V3 --x 400 --y 280 --rotation 0
node .pcb3d/kit/tools/lceda/lceda.mjs sch netflag --type ground --net GND --x 400 --y 340 --rotation 180
node .pcb3d/kit/tools/lceda/lceda.mjs sch netlabel --net USB_DP --x 450 --y 300
node .pcb3d/kit/tools/lceda/lceda.mjs sch save
```

## Hard rules

1. **Get real pin coordinates first.** Always run `sch pins --designator X`
   before wiring that device. Some symbols return `[]` from the primary
   geometry API (LEDs are a known case) — the tool's fallback chain
   (getGeometry → `get().pins` → `lib_Symbol.getGeometry`) handles it; trust
   its output, never a remembered layout.
2. **Wire endpoints must EQUAL pin coordinates exactly.** A wire that ends 1
   grid unit off the pin does not connect. Multi-segment wires are one command:
   `--points x1,y1,x2,y2,x2,y3` creates the L-shaped path.
3. **`--net` on every wire.** Unnamed wires fail review even when they visually
   connect.
4. **Orthogonal only.** Horizontal/vertical segments; 45° jog for a crossing is
   acceptable but never needed. Diagonal wires are forbidden — they hide
   endpoints and break the readable grid.
5. **T-junction = split wires.** To branch net `3V3` off a wire, run two
   separate `sch wire` commands that share the junction coordinate, each with
   `--net` set. Do not draw one polyline with a branch.
6. **Crossings do not connect.** Two wires crossing at right angles without a
   shared endpoint are different nets. If they must join, split a wire so an
   endpoint lands exactly on the other wire's endpoint or use a junction point
   (split-wire T per rule 5).
7. **Flags**: `--type power` at rotation 0, `--type ground` at rotation 180,
   each placed so its connection point lands exactly on a pin or wire endpoint.
   One flag per rail per page region is enough; the flag's `--net` must match
   the net name convention (`references/net-naming.md`).
8. **Labels** (`sch netlabel`) attach to an EXISTING wire at a coordinate on
   that wire. A label on empty canvas does nothing.
9. **Save at block boundaries** (`sch save`), and re-read state after saving
   (`sch pins` for the next block) rather than caching coordinates from memory.

## Placing pattern (per block)

```
place parts (grid 400/300-style coordinates, blocks 300–500 units apart)
sch pins for every placed designator
wire pin→pin, pin→flag, pin→label per the recipes' nets
sch netflag for each rail used by the block
sch save
```

## Failure modes the tool already handles (do not re-invent)

| Symptom | Cause | Tool behaviour |
|---|---|---|
| `MISSDEVICE` / `MISSFOOTPRINT` after first placement | device→footprint binding incomplete | `sch place` auto-heals via `SourcePrimitiveComponent.replace` |
| `sch pins` returns `[]` | symbol geometry API gap (e.g. LEDs) | tool falls back to component pins then `lib_Symbol.getGeometry` |
| `ok:true` but nothing happened | raw API returns without business check | tool throws on business failure and maps to `ok:false` — still verify by re-reading (`sch pins`) |

## Before DRC

- Every recipe net has ≥ 2 pins OR is an intentional stub recorded in the spec.
- Every rail appears as a flag on each page it is used on.
- No two different nets share an endpoint coordinate (accidental shorts are
  visible in the netlist proof step as `pin_mismatches` / merged nets).
