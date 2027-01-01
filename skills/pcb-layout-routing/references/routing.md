# Routing (布线)

## Order of work (ground first, always)

1. **Ground first**: pour GND on both layers (2L) or confirm the GND plane
   (4L). This fixes the return-path reality before signals exist.
2. **Power trunks**: from source to consumers, width from the calculator.
3. **Critical signals**: USB DP/DM pair, crystal, reset/EN, BOOT strap.
4. **Everything else**, short and orthogonal.

## Trace width — from the calculator, per net

```
python .pcb3d/kit/tools/calc/trace_width.py --current <A> --copper-oz 1 --temp-rise 10 --length <mm>
```

Reference points (1 oz external, 10 °C rise, IPC-2221): 0.30 mm @ 1 A,
0.13 mm @ 0.5 A (conservative fallback), 0.78 mm internal @ 1 A. Outputs
include resistance/voltage drop for the given length — quote them in review.
Never below the JLC minimum (0.10 mm 1–2 layer; 0.09 mm multilayer).

## Geometry rules

| Rule | Value |
|---|---|
| angles | horizontal / vertical / 45° only; no diagonals, no arcs on signal traces |
| min spacing | net class clearance (default 0.2 mm) everywhere |
| stubs | none — every trace starts and ends on a pad/via/pin |
| grid | route on the EDA grid so review diffs cleanly |

## Differential pairs (USB DP/DM)

- Same layer, side by side, same length ± small mismatch; no stubs, no test
  points on the pair.
- On 2-layer boards without impedance control: matched length is the goal, not
  a claimed 90 Ω — state that in FABRICATION.md (see stackup.md).
- No vias on the pair below ~50 MHz; if unavoidable, both traces change layers
  together with adjacent return vias.

## Length matching

For matched groups (USB pair, parallel buses): match to the longest member
with 45° jog serpentine; keep adjacent-serpentine spacing ≥ 3× trace width;
match within ~±0.5 mm for USB FS — precision beyond that is false comfort
without an impedance-controlled stack.

## Via strategy

- Defaults from `kit/rules/design-rules-defaults.yaml`: pad 0.6 / drill 0.3 mm;
  minimum drill 0.2 mm (JLC preferred floor 0.15 mm exists but do not design to
  it without reason).
- Power rail transitions: count vias with
  `python .pcb3d/kit/tools/calc/vias.py --current <A> --via-diameter 0.6 --drill 0.3`
  and place them in a tight cluster, not scattered.
- No via-in-pad unless unavoidable (cost trap — see jlc-capabilities.yaml);
  tent all non-test vias.
- Every layer change of a signal needs a nearby return via when it crosses the
  GND reference boundary (2L: via pairs near the transition).

## Return paths (the part everyone skips)

- High-frequency returns travel in the GND reference under the trace. Never
  route a signal across a slot/split in the ground pour.
- 2L: keep the bottom pour continuous; cross it only with short jumpers, and
  add a stitching via within ~3 mm of every layer transition of a fast signal.
- Crystal region: guard with local GND pour and two stitching vias; keep other
  signals ≥ 2 mm away.

## Pours and stitching

```
node .pcb3d/kit/tools/lceda/lceda.mjs pcb pour --net GND --layers top,bottom
node .pcb3d/kit/tools/lceda/lceda.mjs pcb save
```

- Pour after routing, re-pour after ANY move (pour does not auto-follow).
- Stitching vias every ~10 mm along pour edges; extra density around crystals
  and fast signals.
- Watch pour necks: any GND neck < 0.3 mm wide between regions is a slot —
  reroute around or bridge with vias.

## Autorouter — honest limits

`pcb autoroute` runs the classic engine (blocking; `--nets A,B` to select,
`--ignore X` to exclude):

| Use it | Do not use it |
|---|---|
| simple 2-layer boards, ≤ ~30 plain signal nets | ground or power nets (exclude with `--ignore`) |
| non-critical point-to-point nets | USB/crystal/reset — hand-route |
| first-pass connectivity check | matched-length groups, RF, analog precision |

Mandatory after autoroute: review EVERY segment (it violates the geometry
rules above happily), fix angles/spacing, delete+reroute anything near the
crystal or antenna, then hand-route what it refused. Autoroute completion is
NOT routing acceptance — `references/pcb-acceptance.md` is.
