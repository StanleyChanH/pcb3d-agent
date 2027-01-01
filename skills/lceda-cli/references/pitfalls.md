# Validated pitfalls — LCEDA Pro 4.1.148 (easyeda-pro CLI bridge 0.3)

Every item was reproduced on the real client while building this kit (January 2027). Each one is
already handled by `tools/lceda`; they matter when you write your own worker, upgrade the client, or
read a confusing result. Re-verify after a client upgrade: `doctor` prints the version.

## Project and session

| Symptom | Root cause | What the tool does / what you do |
|---|---|---|
| `open` fails with `尚未登录，请登录后再试` ("not logged in") although nobody needs to log in | the workspace was not initialised yet when the next command ran, or the target **parent folder did not exist** | `project create` mkdirs first; `ensureSession` waits 3 s after a fresh open; worker polls 20 × 1 s. If you call `open` yourself, wait 3 s before the first read |
| `NO_PROJECT` / `NO_BOARD` right after `open` | project tree loads asynchronously | retried 4 × 2.5 s by `runWorker` |
| `createProject` returns nothing usable | it creates no documents; the default `Board1` (Schematic1/P1 + PCB1) appears ~1–2 s later | poll `getAllBoardsInfo()` up to 30 s; **never** call `createBoard()` when a board exists |
| New project appears under `Documents/LCEDA-Pro/projects/<name>` instead of the repo | the client always creates in its projects dir | `project create` closes the bare session, copies the `.eprj3` folder into `hardware/eda/<name>/`, removes the original, reopens from the repo path. Project uuid is derived from the name — **do not reuse names of deleted projects** (stale registry entries) |
| Two `.eprj3` copies get out of sync | the project is a folder with a text log (`{type,id,ticket}‖{payload}|`) that the editor streams to disk | never edit, move or copy it while a session has it open; `close` first |
| `SESSION_LOST` | the editor process exited | the session file is cleared; the next command reopens automatically |

## Envelope semantics

* `ok:true` from `lceda-pro invoke` only means the JS ran. A worker that returns `{ ok:false }` from an
  API call without checking it would look successful → `__must()` turns API errors into `PCB3D:EDA_ERROR`.
* Errors thrown inside a worker come back as `error.code` = the code passed to `__fail(code, msg)`
  (message prefix `PCB3D:CODE:`), so classify on `code`, never on message text.
* PowerShell cannot capture the CLI's stdout reliably → the tool spawns with Node `child_process`
  (`shell:false`) and pipes the worker through stdin (`--code-file -`).

## Schematic

| Symptom | Root cause | Fix |
|---|---|---|
| `MISSDEVICE` / `MISSFOOTPRINT` after the first placement of a device | device→footprint binding race on first use of a library device in the project | `sch drc --heal` → `sch_SourcePrimitiveComponent.replace` with the same device |
| `sch pins` returns no pins for an LED / some symbols | `sch_SourcePin.getGeometry` returns `[]` | fallback `sch_SourcePrimitiveComponent.get({designator}).pins` (absolute coordinates) + derived side |
| `sch wire` rejected | endpoints must equal pin coordinates exactly and runs must be orthogonal | take coordinates from `sch pins`; never "snap" by hand |
| `SHOWDANDLING` warning | net with a single pin (stub) | expected on deliberately unconnected stubs; otherwise wire it |
| `CHECKFLOATPIN` warning | unconnected pin | expected on unused connector pins (e.g. USB-C D+/D−, SuperSpeed pairs); list them in the review |
| Netlist missing connections you "wired" | a wire touching a pin end but not ending on the pin coordinate does not join the net | verify with `netlist_check.py --expect docs/spec-nets.json`; this caught two missed VBUS pins in the golden example |

## PCB

| Symptom | Root cause | Fix |
|---|---|---|
| Components sit far outside the board after `pcb import` | import keeps schematic placement; native DRC does **not** check out-of-outline parts | `pcb place` each part; `pcb drc` reports `placement.componentsOutsideOutline`; `jlc_lint.py` checks board.json |
| `pcb_PrimitivePolyline.create` throws `reading 'getSource'` | wrong polygon format | `[x0,y0,'L',x1,y1,…]` via `pcb_MathPolygon.createPolygon`; the `'L'` code is mandatory |
| Outline rejected silently | fractional mil | integer mil only (`pcb outline --unit mm` rounds) |
| `create()` result lacks `getState_Polygon()` | the returned wrapper is not the primitive | read back with `getAll()` and match `getState_PrimitiveId()` |
| Polyline source format | `[x0, y0, 'L', x1, y1, x2, y2, …]` — **one** segment code after the first vertex applies to all following segments | `pcb outline`, `pcb track`, `pcb pour` build it; don't expect one code per segment |
| Second `pcb outline` gives two outlines | the command adds a polyline | `pcb delete --kind polyline --layer 11` first |
| Pour border never fills (`rebuildAllCopperRegions()` returns `[]`, Gerber header `Copper Areas: 0`) | the border was built with the rectangle shortcut `createPolygon(['R', x, y, w, h, 0, 0])` (the doc example) — the fill engine produces nothing for it | build the border as a closed vertex list `[x, y, 'L', x+w, y, x+w, y+h, x, y+h, x, y]` (`pcb pour` does); verify with `pouredRegions` > 0 and `Gerber.json → layers.top.copper_areas` |
| DRC "No Connection" on a `Copper Region(Filled)` after pouring | islands (silos) not connected to the pour net are kept | `pcb pour` removes islands (`preserveSilos=false`); keep them only with `--silos` and then connect them |
| Pour copper too close to the board edge | border drawn on the outline | `pcb pour` insets the border 16 mil → filled copper ≥ 0.28 mm from the edge (`gerber_check.py → GER-COPPER-EDGE`) |
| GND pour did not connect the net | a pour is not a route; the netlist still needs connectivity | autoroute the net (`pcb autoroute --nets GND`) then rebuild pours |
| Via annular ring below JLC minimum (0.153 mm < 0.18 mm) and no native DRC complaint | the rule set's via default is 24/12 mil (0.61/0.30 mm) | `pcb rules --path "Physics.Via Size.viaSize.form" --set viaOuterdiameterDefault=0.82,viaInnerdiameterDefault=0.3` before routing; `pcb via-resize --diameter 32 --hole 12` for existing vias; `gerber_check.py → GER-ANNULAR-RING` verifies it from the export |
| A via cannot grow to 0.8 mm (Safe Spacing to a track/pad) | crowded spot | re-route that net (`pcb delete --kind line --net N`, `--kind via --net N`, then `pcb autoroute --nets N`) or use `--id` for one via |
| `prune-stubs` deleted a live connection | stub detection ignored **copper polylines** — the autorouter draws multi-segment tracks as `pcb_PrimitivePolyline`, not lines | fixed: polylines count as connectors and their dangling end segments are trimmed; always `--dry-run` first and `pcb drc` after |
| USB-C shell through-hole pads outside the outline | connector placed too close to the edge | keep ≥ 0.5 mm from the edge to the pad edge; `board.json.connectors[].distanceToEdgeMm` |
| Manual track created a DRC violation | blind coordinates | `pcb delete --kind line --layer 1` (all top tracks) or `--kind line --net N` and re-autoroute, or route with coordinates from `pcb components --geometry` |
| Autorouter debris: dead-end vias, 0.2 mil slivers, a polyline spur | classic autorouter leaves stubs | `pcb prune-stubs --dry-run` then `pcb prune-stubs`; it removes slivers, segments with a free end, vias connected on fewer than two layers, and trims polyline spurs |
| "No Connection" after deleting tracks | you removed a real route | `pcb autoroute --nets <net>`, then `pcb drc` until the gate passes |
| `board-json` finds 0 holes | `pcb_PrimitivePad.getState_Hole()` returns `['ROUND', d]` / `['ELLIPSE', d, d]` arrays | parsed by the tool; holes named `H1…Hn` when the pad has no designator |

## Export

| Symptom | Root cause | Fix |
|---|---|---|
| Exported file has no extension | `File.name` from the EDA is extension-less | tool assigns `<name>.<ext>`; BOM/CPL "csv" is UTF-16LE tab-separated → `.tsv` copies are provided for diffing, `.xlsx` for JLCPCB |
| BOM has no "JLCPCB Part Class" column | the EDA BOM export omits it | the netlist carries `JLCPCB Part Class` per component; `bom_check.py --netlist` reads it (`part lookup` also returns `partClass`) |
| Drill files: `Drill_PTH_Through.DRL` and `Drill_PTH_Through_Via.DRL` list the same vias | EDA export convention | JLCPCB's Gerber viewer merges duplicate hits; `gerber_check.py` notes the count — confirm in the order preview |
| Gerber format | `%FSLAX45Y45*%`, mm, `G54D10*`, `G01X…Y…D01*` on one line; aperture params separated by `X` (`R,0.8X0.8`); sections marked by `G04 <Track|Pad|Via|Copper|PolygonModel> Start/End`; `G04 Copper Areas: N` counts pour regions | parsed by `gerber_check.py`; other writers' X2 subset is handled too |
| NPTH mounting holes carry copper flashes equal to the drill diameter | EDA draws a zero-width pad for NPTH holes | harmless (vanishes after drilling); `gerber_check.py` skips non-plated drills for the annular-ring check |
| STEP is 3 MB for a 30 × 20 mm board | 3D models of parts are embedded | expected; keep it (fit check uses the real PCB) |

## Timing

| Operation | Observed | Default timeout |
|---|---|---|
| fresh `open` → first successful read | 1–3 s | 3 s settle + 4 × 2.5 s retry |
| `sch place` | 0.2–1 s | 90 s |
| `pcb import` | 2–10 s | 120 s |
| `pcb autoroute` (5 nets, 2 layer) | 5–20 s | 960 s |
| `pcb pour` + rebuild | 2–8 s | 120 s |
| export gerber+bom+cpl+step+pdf | 10–40 s | 300 s |
| screenshot in a **visible** window | black frame | headless sessions are reliable; the tool waits 1.2 s and retries when < 6000 bytes |
