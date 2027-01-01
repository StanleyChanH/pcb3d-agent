# Stage checklists

Commands are project-relative (`docs/CONTRACTS.md`). `L` = `node .pcb3d/kit/tools/lceda/lceda.mjs`,
`PY` = `uv run --project .pcb3d/kit python`, `V` = `PY .pcb3d/kit/tools/verify`. Start every stage
with `npx pcb3d gate <stage> --in-progress`; end with `--passed --evidence …` or `--failed --reason …`.

## 1 `spec`

| Step | Do |
|---|---|
| Requirements | Fill `docs/spec.md` from the template: requirements → blocks → interfaces (connectors, voltages, currents, mounting) → acceptance criteria. Numbers, not adjectives. |
| Expected netlist | Write `docs/spec-nets.json` (`pcb3d/spec-nets.v1`): `{"schema":"pcb3d/spec-nets.v1","allow_extra_nets":false,"nets":{"GND":["J1-A1B12","R1-2"]}}` for every net the spec *requires*. Leave `allow_extra_nets:true` while the design is still being fleshed out; tighten before `schematic-review`. |
| Budget | Basic vs Extended parts, board size, layers, connectors. |
| Open questions | Ask the user; record answers in `docs/spec.md` under "Decisions". Never guess an interface. |

Evidence: `docs/spec.md`, `docs/spec-nets.json`.

## 2 `schematic` — `schematic-design`

```
L project create --name <n> --dir hardware/eda        # once; relocates the .eprj3 into the repo
L part lookup --lcsc C21190                            # exact; never place a C99… pseudo number
L sch place --lcsc C21190 --designator R1 --x 600 --y 400
L sch pins --designator U1  →  L sch wire --points x1,y1,x2,y2 --net GND  →  L sch netflag …
L sch drc --heal --out .pcb3d/evidence/sch-drc.json
L sch netlist --out hardware/exports/netlist.net
V netlist_check.py --netlist hardware/exports/netlist.net --expect docs/spec-nets.json
```

Pass: `after.errors === 0`; every `after.findings[]` warning justified in the report (expected:
`CHECKFLOATPIN` on unused connector pins, `SHOWDANDLING` on stubs); netlist check `ok:true`.
Common fixes: `MISSDEVICE`/`MISSFOOTPRINT` → `--heal`; `NET-PINS` mismatch → wire is not ending on
the pin coordinate (take it from `sch pins`).

## 3 `schematic-review` — `design-review`

Dispatch a **fresh** session with the skill; input: `docs/spec.md`, `docs/spec-nets.json`, the
netlist, `sch-drc.json`. Output `docs/review/schematic-review.md` with re-derived numbers and a
verdict. `fail` → author fixes → re-run stage 2 evidence → review again (same reviewer if possible).

## 4 `pcb-placement` — `pcb-layout-routing`

```
L pcb outline --rect 50.8,50.8,30,20 --unit mm         # adds a polyline on layer 11
L pcb import
L pcb components --geometry                            # everything landed outside the outline
L pcb place --designator U1 --x 66.04 --y 56.01 --unit mm [--rotation 90] [--bottom]
L pcb hole --x 53.3 --y 53.3 --d 3.2 --unit mm          # NPTH mounting holes from the spec
L pcb drc --out .pcb3d/evidence/pcb-drc.json  ·  L pcb screenshot --out hardware/exports/pcb.png
```

Pass: `placement.componentsOutsideOutline` empty; connectors within 0.5 mm of their edge with pads
inside the outline; decoupling next to its pin; the screenshot looks right.
Common fixes: connector shell pads outside → move in ≥ 0.5 mm; two outlines → `L pcb delete --kind polyline --layer 11`.

## 5 `pcb-routing` — `pcb-layout-routing`

```
L pcb track --net VBUS --points x0,y0,x1,y1 --width 20   # power / critical nets by hand
L pcb autoroute --nets GND,CC1,CC2,LED_A                  # the rest
L pcb pour --net GND --layers top,bottom  ·  L pcb rebuild-pours
L pcb save  ·  L pcb drc --out .pcb3d/evidence/pcb-drc.json
```

Pass: `failedNets` empty, pours rebuilt after the last track, widths sized with
`tools/calc/trace_width.py`. Review autorouter output (widths, return paths).

## 6 `pcb-drc` — `design-review`

Review `pcb-drc.json`, `pcb.png`, placement vs the mechanical spec; write `docs/review/pcb-review.md`.
Pass: `gate.passed === true` **and** verdict `pass`.

## 7 `fab-export` — `fab-jlcpcb`

```
L export --what gerber,bom,cpl,step,pdf --out hardware/fab --step-dir hardware/exports
```

Write `hardware/fab/FABRICATION.md`: dimensions, layers, thickness, colour, surface finish, copper
weight, min trace/drill (from the Gerber report), Extended parts, assembly options.
Pass: `files[].exists` all true, non-empty, FABRICATION.md complete.

## 8 `fab-verify` — `fab-jlcpcb`

```
npx pcb3d verify            # uv run … run_all.py → .pcb3d/evidence/verify-report.json
```

Gates: `bom` (LCSC numbers, Basic/Extended via the netlist), `cpl` (every BOM designator placed),
`gerber` (layers, closed outline, min trace, drills, copper/holes vs edge, size), `netlist`
(`docs/spec-nets.json`), `jlc_lint` (board.json out-of-outline, hole edge, size/thickness/layers,
native DRC gate), `fab_package` (files present), `board` (board.json schema), `cross_check`
(Gerber outline = board.json outline, BOM ⊆ netlist, board.json ⊆ netlist — stale-export detection),
`enclosure` (mesh + fit when built). `npx pcb3d verify` updates the stage automatically.
Fix, re-export, re-verify. Warnings (e.g. `J1 body 0.11 mm from the board edge` for an edge
connector) are reviewed and recorded, not ignored.

## 9 `board-interface` — `board-interface`

```
L board-json --out enclosure/board.json --step-rel hardware/exports/<n>.step [--overlay enclosure/board-overlay.json]
PY .pcb3d/kit/tools/enclosure/validate_board.py enclosure/board.json
```

Overlay: `kind`, `height` + `height_source:"property"`, `keepouts` for components whose height the
library does not know. Pass: validator ok; `connectors[]` matches the spec; `mounting_holes[]` = the
spec's holes.

## 10 `enclosure-design` — `enclosure-design`

Write `enclosure/design.yaml` (style, wall, clearance, mounting, lid joint, cutouts, text), then

```
PY .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build
```

Pass: build ok; `manifest.json` notes list every cutout/boss you intended.

## 11 `enclosure-verify` — `enclosure-design` + `3d-print-dfm`

```
PY .pcb3d/kit/tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/<n>.step \
   --parts enclosure/build/*.step --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json
PY .pcb3d/kit/tools/enclosure/check_mesh.py enclosure/build/*.stl --manifest enclosure/build/manifest.json --out enclosure/checks/mesh.json
PY .pcb3d/kit/tools/enclosure/render.py enclosure/build/*.stl --out enclosure/build/renders
```

Pass: `interference_mm3 === 0`, `min_clearance ≥ clearance`, holes aligned, watertight; look at the
renders. Fix in `design.yaml`, rebuild, re-check.

## 12 `print-package` — `3d-print-dfm`

```
PY .pcb3d/kit/tools/enclosure/slice_check.py enclosure/build/*.stl --out enclosure/checks/printability.json   # optional
```

Write `enclosure/PRINT.md` (orientation, supports, layer height, infill, material, inserts, screws).
Pass: mesh gates ok (slice ok or skipped-with-reason).

## Resuming a project

`npx pcb3d status` → `next`. If the EDA session is gone, the next `L …` command reopens it
automatically. If `.pcb3d/kit` is outdated (`npx pcb3d sync --check`), run `npx pcb3d sync` and
re-run the gates of the stages whose evidence changed.
