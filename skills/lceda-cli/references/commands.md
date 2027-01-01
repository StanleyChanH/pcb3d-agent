# `tools/lceda` command reference (LCEDA Pro 4.1.148)

`node .pcb3d/kit/tools/lceda/lceda.mjs <command> [options]`. Global options: `--project-root <dir>`
(default cwd), `--no-pretty`, `--board <name>` (multi-board projects; default first board), `--page <name>`
(schematic pages; default first page). `help` prints the same table with `ok:true`.

Envelope: `{ ok:true, value, logs, durationMs }` or `{ ok:false, error:{ code, message, hint?, details? } }`,
exit code 0 / 1.

## Environment

| Variable | Purpose |
|---|---|
| `LCEDA_EXE` | path or name of the executable; default `lceda-pro` (CN), `easyeda-pro` (international) |
| `PCB3D_PROJECT` | project root override (same as `--project-root`) |
| `LCEDA_PROJECTS_DIR` | where a half-offline client creates new projects; only needed when `project create` cannot find the freshly created folder for relocation (otherwise read from the client's `config.json`) |

Executable resolution: `LCEDA_EXE` → `PATH` → common install dirs. `doctor` shows which one was used.

## Session and project

| Command | Options | `value` | Extension API wrapped |
|---|---|---|---|
| `doctor` | | `checks[]: {name: eda\|bridge\|auth\|node\|project, status: ok\|warn\|missing, detail, hint?}`, `version` | `lceda-pro doctor`, `auth status` |
| `api` | `--search Q` · `--class C [--method M]` | `results[]` from the offline eda API reference | `doc api` |
| `api-format` | `--class C` · `--search Q` | type definitions of the `.eprj3` text format (for reading; the kit never writes those files) | `doc format` |
| `open` | `--project <dir\|.eprj3>` `--no-headless` `--mode half_offline` | `{sessionId, projectPath, reused}` | `open --session …` |
| `close` | `--destroy` | `{closed:true}` | `session close` |
| `session` | | persisted session + live `session list` | `session list` |
| `project create` | `--name N` `--dir hardware/eda` `--force` `--description` | `{name, path, boards, sessionId, relocatedFrom}` | `dmt_Project.createProject` → poll `dmt_Board.getAllBoardsInfo` (30 s) |
| `project info` | | `project{uuid,name}`, `boards[{name, schematic{uuid,name,pages[]}, pcb{uuid,name}}]`, `meta` (from `.pcb3d/lceda-project.json`) | `dmt_Project.getCurrentProjectInfo`, `dmt_Board.getAllBoardsInfo` |
| `run` | `--file f.js` `--args '{json}'` `--prelude project\|bare\|none` `--timeout 60000` | your worker's return value (helpers + project context prepended, see `references/workers.md`) | `invoke --code-file -` |

## Parts (`lib_Device`)

| Command | Options | `value` |
|---|---|---|
| `part lookup` | `--lcsc C21190` `--multi` | `match{lcsc,name,uuid,libraryUuid,partClass,manufacturer,manufacturerPart,footprint,symbol,model3d,datasheet,designator,supplierFootprint,addIntoBom,pseudo:false}` — exact only; `NOT_FOUND`/`LOOKUP_FAILED` otherwise |
| `part search` | `--q "query"` `--limit 10` | `results[]` with `pseudo` flag (`C99…` = community number, never place) |

`part lookup` is the only trusted source of a part number. Record `partClass` in the review report
(Extended parts cost a loading fee).

## Schematic (`sch_*`)

| Command | Options | `value` | API wrapped |
|---|---|---|---|
| `sch place` | `--lcsc C…` `--designator R1` `--x --y` (10 mil) `--rotation 0` `--mirror` `--page P1` | `designator, primitiveId, lcsc, device, x, y, rotation, mirror, partClass, footprint, pinSource, pins[]` | `lib_Device.getByLcscIds` → `lib_Symbol.getGeometry` → `sch_SourcePrimitiveComponent.create` |
| `sch pins` | `--designator U1` | `pins[{pinId,pinNumber,pinName,x,y,side,length?,direction?}]`, `pinSource: getGeometry\|get().pins`, properties (`lcsc`, `partClass`, `footprint`, `model3d`) | `sch_SourcePin.getGeometry` → `sch_SourcePrimitiveComponent.get().pins` |
| `sch wire` | `--points x1,y1,x2,y2,…` `--net NET` | `primitiveId, net, segments, page`; rejects non-orthogonal runs (`NOT_ORTHOGONAL`) | `sch_SourcePrimitiveWire.create` |
| `sch netflag` | `--type power\|ground` `--net VCC` `--x --y` `--rotation 0\|180` | `primitiveId` | `sch_SourcePrimitiveNetFlag.create` |
| `sch netlabel` | `--net NET` `--x --y` (must lie on a wire) `--rotation 0` | `primitiveId` | `sch_SourcePrimitiveNetLabel.create` |
| `sch drc` | `--heal` `--out f` | `page, schematic, strictPassed, before{errors,warnings,fatal,rules,findings[]}, after{…, notes}, healed[]` | `sch_Drc.check` (+ `replace` for MISSDEVICE/MISSFOOTPRINT when `--heal`) |
| `sch netlist` | `--out hardware/exports/netlist.net` | `{path, bytes, format:"Protel2"}` | `sch_ManufactureData.getNetlistFile('Protel2')` |
| `sch bom` | `--out …` `--csv` | `{path, bytes}` | `sch_ManufactureData.getBomFile` |
| `sch save` | | `{saved:true}` | `sch_Document.save` + `sch_SourceDocument.waitForPersistReady` |

Rule notes returned by `sch drc`: `MISSDEVICE`/`MISSFOOTPRINT` → `--heal`; `SHOWDANDLING` = single-pin
net (expected on stubs); `CHECKFLOATPIN` = unconnected pin (expected on unused connector pins — justify).

## PCB (`pcb_*`)

| Command | Options | `value` | API wrapped |
|---|---|---|---|
| `pcb outline` | `--rect x,y,w,h` or `--points x1,y1,…`, `--unit mil\|mm` | `outlineId, vertices, layer:11, imported, saved` — **adds** a polyline; delete the old one first | `pcb_MathPolygon.createPolygon` → `pcb_PrimitivePolyline.create('', 11, poly, 10, false)` |
| `pcb import` | | `imported:true, components[]` (land outside the outline) | `pcb_Document.importChanges` |
| `pcb place` | `--designator D` `--x --y` `--unit mil\|mm` `--rotation 90` `--bottom` `--lock` | `designator, primitiveId, x, y, rotation, layer, side` | `pcb_PrimitiveComponent.setState_X/Y/Rotation/Layer` |
| `pcb components` | `--geometry` | `count, components[{designator,x,y,layer,rotation,locked,bbox?}]` | `pcb_PrimitiveComponent.getAll` |
| `pcb track` | `--net NET` `--points x0,y0,…` `--layer 1` `--width 10` (mil) `--unit mm` | `trackId, net, layer, width, points` | `pcb_PrimitiveLine.create` |
| `pcb autoroute` | `--nets A,B` `--ignore X` (timeout 16 min) | `success, routedNets, totalNets, failedNets[], durationMs, trackSegments` | `pcb_Document.autoRouting` |
| `pcb pour` | `--net GND` `--layers top,bottom` `--rect x,y,w,h --unit mm` (default: outline bbox inset 16 mil) `--fill solid\|45grid\|90grid` `[--silos]` `[--inset N]` | `pours[{layer, id}], pouredRegions` (> 0 = fill present). Border = closed vertex list (the `'R'` shortcut never fills); islands removed unless `--silos` | `pcb_MathPolygon.createPolygon` → `pcb_PrimitivePour.create` + `rebuildAllCopperRegions` |
| `pcb rebuild-pours` | | `rebuilt:true` | `pcb_PrimitivePour.rebuildAllCopperRegions` |
| `pcb delete` | `--kind polyline\|pour\|line\|via\|component\|pad` `[--id ID \| --layer N] [--net NET]` | `{kind, deleted, ids[], filter}` (refuses > 500 without `--id`) | `<Primitive>.getAllPrimitiveId/get/delete` |
| `pcb rules` | `[--path "Physics.Via Size.viaSize.form"]` `[--set key=value,…]` (values in the node's unit, usually mm) | `{name, path, value, before, set}` — read or edit the current design-rule configuration; applies to new primitives and DRC | `pcb_Drc.getCurrentRuleConfiguration` / `overwriteCurrentRuleConfiguration` |
| `pcb via-resize` | `--diameter 32 [--hole 12] [--net NET | --id ID] [--unit mm]` | `count, vias[{net, diameter, hole}], annularRingMm` | `pcb_PrimitiveVia.modify(id, { diameter, holeDiameter })` |
| `pcb prune-stubs` | `[--dry-run]` `[--max-delete 200]` `[--tolerance 1]` | `deletedLines, deletedVias, trimmedPolylines, rounds[]` — removes slivers, segments with a free end, vias connected on fewer than two layers, polyline spurs | `pcb_PrimitiveLine/Via/Polyline` + `pcb_MathPolygon` |
| `pcb hole` | `--x --y --d D --unit mm [--plated]` or `--hole x,y,x,y,… --d D --unit mm` | `holes[]`, `saved` | NPTH pads on layer 12 (`['ELLIPSE',d,d]`) |
| `pcb drc` | `--out .pcb3d/evidence/pcb-drc.json` | `state, strictPassed, violationCount, violations[], placement{outlineBBox_mil, outlineFound, outlineCurved, componentsOutsideOutline[]}, gate{passed}, evidence` | `pcb_Drc.checkDetailed()` + outline/placement analysis |
| `pcb save` | | `{saved:true}` | `pcb_Document.save` |
| `pcb screenshot` | `--out f.png` `--zoom board\|all` | `out, bytes` | `pcb_Document.getScreenshot` |

`pcb drc` gate semantics: `strictPassed === true AND placement.componentsOutsideOutline.length === 0 AND
placement.outlineFound === true`. Units in the evidence file are mil. Native DRC does **not** check via
annular rings against a fab minimum — `gerber_check.py` does (`GER-ANNULAR-RING`).

## Outputs

| Command | Options | `value` |
|---|---|---|
| `export` | `--what gerber,bom,cpl,step,pdf` `--out hardware/fab` `--step-dir hardware/exports` `--name board` `--bom-tsv` `--cpl-tsv` | `files[{kind, path, name, ok}]` + `exists` per file; `EXPORT_INCOMPLETE` on any failure. Fab files: `<name>_Gerber.zip`, `<name>_BOM.xlsx` (`.tsv` with `--bom-tsv`), `<name>_CPL.xlsx`; exports: `<name>.step`, `<name>.pdf` |
| `board-json` | `--out enclosure/board.json` `--overlay f.json` `--step-rel hardware/exports/blink.step` | `out, components, connectors, mountingHoles, outlinePoints, thickness, problems[]` |

`board-json` is produced by `pcb_ManufactureData.get3DFile`, `pcb_PrimitivePolyline.getAll` (layer 11),
`pcb_PrimitiveComponent.getAll`, `pcb_PrimitivePad.getAll` (holes), `pcb_Layer.getStackup`. Coordinates are
converted mil → mm and kept in the EDA frame (the enclosure tools subtract the outline origin). The
`--overlay` JSON merges user overrides by designator — `kind`, `height`, `height_source: property`,
`keepouts` — because the library has no reliable component height; `height_source` is recorded per
component (`property` > `3d-model` > `heuristic`).

## Units and coordinates

| Where | Unit | Notes |
|---|---|---|
| Schematic canvas | 10 mil | `sch place --x 600 --y 400` = 6000 mil; pin coordinates from `sch pins` are in the same unit |
| PCB canvas | mil | `pcb place --x 2600 --y 2205` or `--x 66.04 --y 56.01 --unit mm` |
| mm → mil | ×39.3701 | outline/track points are rounded to integer mil (API constraint); component positions keep 0.01 mil |
| Gerber/drill | mm (4.5 format) | `tools/verify/gerber_check.py` parses both |
| board.json | mm | EDA frame, Y up |

## Worker helpers available to `run --file`

Every worker runs as an async function body with: `__A` (args), `__fail(code, msg, extra)`,
`__must(res, what)`, `__sleep(ms)`, `__b64(file)`, `__toJson(v)`; with project context also
`projectId, board, schematicUuid, pageUuid, pcbUuid, pageName, __ctx`, `__openPage()`, `__openPcb()`,
`__persist()`. See `references/workers.md`.
