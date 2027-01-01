# pcb3d-agent — Internal Contracts

This document is the **single source of truth for the interfaces between the parts of the kit**
(skills ↔ tools ↔ CLI ↔ generated project layout). Skills must only call tools through the
command lines defined here; tools must only emit the JSON shapes defined here. When a contract
changes, change it here first, then the tool, then the skills.

Everything an agent prints or parses is JSON on stdout with a non-zero exit code on failure.

---

## 1. Repository layout (the kit itself)

```
pcb3d-agent/
├── skills/<skill>/            Agent-Skills-standard skill (SKILL.md + references/ + scripts/)
├── kit/                       Everything that gets copied into a user project as .pcb3d/kit/
│   ├── tools/lceda/           Node (zero-dep) wrapper around the `lceda-pro` / `easyeda-pro` CLI
│   ├── tools/enclosure/       Python (build123d) parametric enclosure library + checks + render
│   ├── tools/verify/          Python, EDA-independent verification of the fabrication package
│   ├── tools/calc/            Python, deterministic EE calculators (stdlib only)
│   ├── rules/                 Machine-readable rules (JLC capabilities, FDM defaults, DRC defaults)
│   ├── recipes/               Declarative circuit blocks (JSON) for reuse
│   ├── pyproject.toml         Python deps for tools/enclosure + tools/verify (uv-managed, py3.12)
│   └── .python-version        3.12
├── cli/                       `npx pcb3d` — doctor / init / sync / verify / status (Node ≥ 20, zero deps)
├── adapters/                  Per-agent config templates consumed by the CLI
├── templates/                 Project scaffold templates (AGENTS.md.tpl, docs, README, .gitignore)
├── examples/                  Golden projects produced with the kit + evidence
├── docs/                      Architecture, workflow, agent matrix, troubleshooting, contracts
├── .claude-plugin/            plugin.json + marketplace.json (Claude Code & ZCode marketplace)
└── .zcode-plugin/plugin.json  ZCode-native manifest
```

## 2. Generated project layout (created by `pcb3d init`)

```
<project>/
├── AGENTS.md                  Universal instructions (read by Claude Code, Codex, Antigravity, ZCode, …)
├── CLAUDE.md                  One line: "@AGENTS.md" (Claude Code entry)
├── README.md
├── .agents/skills/<kit skills>/        Codex, Antigravity, ZCode, Cursor, Gemini CLI, Copilot, OpenCode
├── .agents/commands/*.md                Slash commands (same set as .claude/commands)
├── .agents/mcp.json                      Generic `{"mcpServers": …}` (ZCode fallback)
├── .agents/mcp_config.json               Antigravity
├── .agents/rules/*.md                    Antigravity rules (trigger: always_on / model_decision)
├── .claude/skills/<kit skills>/          Claude Code
├── .claude/commands/*.md
├── .claude/agents/*.md                   Sub-agent definitions (reviewer, etc.)
├── .claude/settings.json
├── .mcp.json                             Claude Code project MCP
├── .cursor/mcp.json
├── .codex/config.toml                    Codex MCP
├── .gemini/settings.json                 Gemini CLI MCP
├── .zcode/config.json                    ZCode MCP
├── .pcb3d/
│   ├── project.yaml            name, eda edition, paths, kit version
│   ├── state.json              workflow stage state (see §7)
│   ├── kit-manifest.json        file hashes of the installed kit (for `pcb3d sync`)
│   ├── lceda-project.json       which .eprj3 belongs to this project (written by `project create`)
│   ├── lceda-session.json       live EDA session id (machine-local, never a contract input)
│   ├── evidence/                every gate writes its raw output here
│   └── kit/                     copy of the repo's kit/ (tools, rules, recipes)
├── docs/
│   ├── spec.md                 requirements → blocks → interfaces → acceptance criteria
│   ├── spec-nets.json          expected netlist, schema `pcb3d/spec-nets.v1` (see §4)
│   └── review/                 review reports (schematic-review.md, pcb-review.md, …)
├── hardware/
│   ├── eda/<name>.eprj3        LCEDA/EasyEDA folder project (+ sch/ pcb/ panel/)
│   ├── exports/                netlist.net, <name>.step, <name>.pdf, pcb.png
│   └── fab/                    <name>_Gerber.zip, <name>_BOM.xlsx (+ .tsv), <name>_CPL.xlsx (+ .tsv), FABRICATION.md
├── enclosure/
│   ├── board.json              PCB → enclosure interface (see §5)
│   ├── design.yaml             parametric design spec (see §5)
│   ├── build/                  STEP + STL + manifest.json + renders/
│   ├── checks/                 fit.json, mesh.json, printability.json
│   └── PRINT.md                print package notes (orientation, supports, material, screws)
└── firmware/                   placeholder (v2 domain)
```

**Path contract inside skills.** Skills never hard-code absolute paths. They use paths relative to the
project root: `node .pcb3d/kit/tools/lceda/lceda.mjs …`, `uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py …`,
`python .pcb3d/kit/tools/calc/<tool>.py …` (any Python ≥ 3.10), `python .pcb3d/kit/tools/verify/<gate>.py …` (standard library only;
`npx pcb3d verify` runs the whole suite through uv because the `enclosure` gate needs build123d/trimesh).
If `.pcb3d/kit` is missing the first instruction is to run `npx pcb3d@latest init --here` (or, inside a
plugin install, `node "${CLAUDE_PLUGIN_ROOT}/cli/index.mjs" init --here`).

## 3. `tools/lceda` — command line (Node ≥ 20, zero dependencies)

```
node .pcb3d/kit/tools/lceda/lceda.mjs <command> [options]
```

Environment: `LCEDA_EXE` overrides the executable (`lceda-pro` default; `easyeda-pro` for the international edition),
`PCB3D_PROJECT` the project root. Global options: `--project-root <dir>` (default cwd), `--board <name>` (multi-board
projects), `--page <name>` (schematic pages), `--no-pretty` (single-line JSON; default output is indented).
All commands print one JSON object: `{ ok:true, value:{…} }` or `{ ok:false, error:{code,message,hint?} }`,
exit code 0 / 1. Session state is persisted in `.pcb3d/lceda-session.json` so consecutive commands reuse one session.
`help` prints the full usage with `ok:true`. Full option/reference tables: `skills/lceda-cli/references/commands.md`.

| Command | Purpose | Key options |
|---|---|---|
| `doctor` | Detect executable, edition, version, bridge state, login state | `--json` |
| `api` | Offline API reference (wraps `doc api`) | `--search Q` or `--class C [--method M]` |
| `api-format` | `.eprj3` file-format types (wraps `doc format`; reading only — the kit never writes those files) | `--class C` `--search Q` |
| `open` | Open/create a session for a project | `--project <dir or .eprj3>` `--no-headless` `--mode half_offline` |
| `close` | Close the CLI-created session | `--destroy` |
| `session` | Print the persisted session + live `session list` | |
| `project create` | Create project, wait for default board, relocate `.eprj3` into `hardware/eda/<name>/` | `--name N` `--dir hardware/eda` `--force` `--description` |
| `project info` | Boards, schematics, pages, PCB uuids, path on disk | |
| `part lookup` | Exact LCSC lookup (never fuzzy); returns `partClass` | `--lcsc C21190 [--multi]` |
| `part search` | Fuzzy search; pseudo `C99…` numbers flagged | `--q "query" [--limit 10]` |
| `sch place` | Place a device via Source API; returns pins; verifies symbol+footprint binding and auto-heals with `replace` | `--lcsc C..` `--designator R1` `--x --y [--rotation 0] [--mirror] [--page P1]` |
| `sch pins` | Pin geometry with fallback chain (getGeometry → get().pins → lib_Symbol.getGeometry) | `--designator U1` |
| `sch wire` | Orthogonal wire segments; endpoints must equal pin coordinates | `--points x1,y1,x2,y2,…` `--net NET` |
| `sch netflag` | Power/ground flag | `--type power\|ground` `--net VCC` `--x --y [--rotation 0\|180]` |
| `sch netlabel` | Net label on an existing wire | `--net NET` `--x --y` |
| `sch drc` | Schematic DRC with classified findings; `--heal` replaces MISSDEVICE/MISSFOOTPRINT components with the same device | `--heal` `--out .pcb3d/evidence/sch-drc.json` |
| `sch netlist` | Export netlist (Protel2; carries `JLCPCB Part Class` per component) | `--out hardware/exports/netlist.net` |
| `sch bom` | Export BOM | `--out … [--csv]` |
| `sch save` | `sch_Document.save()` + persist barrier | |
| `pcb outline` | Board outline as a **new** closed polyline on layer 11 (integer mil) | `--rect x,y,w,h` or `--points x1,y1,…` `--unit mil\|mm` |
| `pcb import` | Import schematic changes into the PCB (components land outside the outline) | |
| `pcb place` | Move a component | `--designator R1` `--x --y [--unit mm] [--bottom] [--rotation 90] [--lock]` |
| `pcb components` | List components with x/y/layer/rotation (+ bbox with `--geometry`) | `--geometry` |
| `pcb autoroute` | Classic autorouter (blocking, 16 min timeout) | `--nets A,B` `--ignore X` |
| `pcb pour` | Copper pour on a net; border = closed vertex list inset 16 mil from the outline bbox unless `--rect`; islands removed unless `--silos` | `--net GND --layers top,bottom [--rect x,y,w,h --unit mm] [--fill solid\|45grid\|90grid] [--silos] [--inset N]` → `pouredRegions > 0` |
| `pcb rebuild-pours` | `pcb_PrimitivePour.rebuildAllCopperRegions` after routing changes | |
| `pcb rules` | Read / edit the current design-rule configuration (values in the node's unit, usually mm) | `[--path "Physics.Via Size.viaSize.form"] [--set viaOuterdiameterDefault=0.82,viaInnerdiameterDefault=0.3]` |
| `pcb via-resize` | Resize existing vias (all, one net, or one id); returns the resulting annular ring in mm | `--diameter 32 [--hole 12] [--net NET \| --id ID] [--unit mm]` |
| `pcb prune-stubs` | Autorouter debris removal: slivers, segments with a free end, vias connected on fewer than two layers, polyline spurs; iterative | `[--dry-run] [--max-delete 200] [--tolerance 1]` |
| `pcb track` | Manual track segment | `--net NET --points x0,y0,x1,y1,… [--layer 1] [--width 10] [--unit mm]` |
| `pcb delete` | Remove primitives by kind + id, all of a kind, or all of a kind on a layer / on a net (refuses > 500 without `--id`) | `--kind polyline\|pour\|line\|via\|component\|pad [--id ID \| --layer N] [--net NET]` |
| `pcb hole` | Non-plated (default) or plated holes as pads on layer 12 | `--x --y --d D --unit mm [--plated]` or `--hole x,y,x,y,… --d D --unit mm` |
| `pcb drc` | PCB DRC via `checkDetailed()` + placement analysis + boolean gate | `--out .pcb3d/evidence/pcb-drc.json` |
| `pcb save` | `pcb_Document.save()` | |
| `pcb screenshot` | PNG of the current canvas (waits, retries when < 6000 bytes) | `--out hardware/exports/pcb.png` |
| `export` | Gerber / BOM / CPL / STEP / PDF with guaranteed file extensions `<name>_<Kind>.<ext>`; never overwrites | `--what gerber,bom,cpl,step,pdf` `--out hardware/fab` `--step-dir hardware/exports` `--name board` `--bom-tsv` `--cpl-tsv` |
| `board-json` | Generate `enclosure/board.json` from the PCB (see §5) | `--out enclosure/board.json` `--overlay f.json` `--step-rel hardware/exports/<name>.step` |
| `run` | Escape hatch: run a JS worker in the session with the kit prelude (helpers + project context) | `--file f.js [--args '{…}'] [--prelude project\|bare\|none] [--timeout 60000]` |

**Units.** Schematic coordinates are `10 mil`; PCB coordinates are `mil`. Commands that accept `--unit mm`
convert to mil internally. The tool never rounds pin coordinates (half-grid values exist); outlines and tracks
are rounded to integer mil because the API rejects fractions.

**Validated behaviours the tool encodes (LCEDA Pro 4.1.148):**

1. `createProject` creates no documents; the client adds a default `Board1` (Schematic1/P1 + PCB1)
   asynchronously ~1–2 s later → poll `getAllBoardsInfo()` up to 30 s; never call `createBoard()` if a board exists.
2. `ok:true` only means the code ran → every action throws on business failure and the tool maps it to `ok:false`.
3. First placement of a device in a project can leave the device→footprint binding incomplete
   (`MISSDEVICE`/`MISSFOOTPRINT` in DRC). Calling `sch_SourcePrimitiveComponent.replace` with the same device heals it.
4. `sch_SourcePin.getGeometry` returns `[]` for some symbols (e.g. LEDs) → fall back to
   `sch_SourcePrimitiveComponent.get({designator}).pins` for absolute coordinates and `lib_Symbol.getGeometry` for sides.
5. `SHOWDANDLING` (schematic) = a net with a single pin; expected on stubs, classified as warning.
6. Components imported into the PCB land **outside** the outline; the native DRC does **not** flag
   out-of-outline components → `tools/verify` checks it independently.
7. Exported `File.name` has no extension; BOM/CPL `csv` is UTF-16LE tab-separated; CPL and BOM share
   base names → the tool assigns `<name>.<ext>` and never overwrites.
8. PowerShell cannot capture the CLI's stdout → the tool always spawns through Node `child_process`, never through a shell.
9. Barriers: `sch_SourceDocument.waitForPersistReady` before reading disk; open → `activateDocument` →
   `waitForDocumentReady` → `sch_Document.waitForAllDocsConsistent` before DRC/netlist/export.
10. API signatures drift between client versions → the tool never trusts memory for anything not listed here;
    use `api --class C --method M` and re-verify on upgrades.
11. `pcb outline` **adds** a polyline on layer 11 — changing the outline means `pcb delete --kind polyline --layer 11`
    first, otherwise the Gerber carries two contours.
12. `format validate` (surfaced by the CLI) validates `.eprj3` **source files**, not JavaScript; there is no JS
    linter for workers — dry-run a new worker read-only before letting it mutate.
13. The BOM export has **no** `JLCPCB Part Class` column; the Protel2 netlist and `part lookup` do →
    `bom_check.py --netlist` resolves Basic/Extended from the netlist.
14. The Gerber export contains three Excellon files; `Drill_PTH_Through_Via.DRL` repeats the via hits already in
    `Drill_PTH_Through.DRL` (JLCPCB's viewer merges them) — `gerber_check.py` reports the duplication as a note.
15. `pcb3d verify` runs the Python suite regardless of stage order but only moves the `fab-verify` gate when every
    earlier stage is `passed`/`skipped` (CONTRACTS §7).
16. Pour borders created from the `'R'` rectangle shortcut never fill (`rebuildAllCopperRegions()` returns `[]`,
    Gerber header `Copper Areas: 0`); only closed vertex lists fill. Kept islands are reported by the native DRC as
    "No Connection" on `Copper Region(Filled)` → the tool removes islands by default.
17. The rule set's default via (24/12 mil = 0.61/0.30 mm) yields a 0.15 mm annular ring — below the JLC 2-layer
    minimum (0.18 mm) — and the native DRC does not check it against a fab minimum. `pcb rules` raises the default
    before routing, `pcb via-resize` fixes existing vias, `gerber_check.py` (`GER-ANNULAR-RING`) proves it from the export.
18. The autorouter draws multi-segment tracks as `pcb_PrimitivePolyline` (one `'L'` code applies to all segments) and
    leaves slivers, dead-end vias and polyline spurs; anything that reasons about track ends must include polylines
    (`pcb prune-stubs` does). After any deletion run `pcb drc`: a removed route shows up as "No Connection".

## 4. `tools/verify` — EDA-independent gates (Python 3.10+, standard library only for the fab gates)

```
python .pcb3d/kit/tools/verify/<script> …            # bom/cpl/gerber/netlist/jlc_lint/fab_package: stdlib only
npx pcb3d verify                                      # run_all.py through uv (build123d/trimesh for the enclosure gate)
```

Every gate prints one JSON object with `ok` (no `error`-severity problem) and `problems: [{severity: error|warning|info, rule, msg, data?}]`,
exit code 0 / 1. `--out f` also writes that JSON. `run_all.py` writes each gate to `.pcb3d/evidence/<gate>.json` and the
aggregate to `.pcb3d/evidence/verify-report.json` (`pcb3d/verify-report.v1`: `{ ok, profile, failed_gates, gates, summary }`).

| Script | Input | Checks / key output |
|---|---|---|
| `bom_check.py --bom <name>_BOM.xlsx [--netlist exports/netlist.net] [--part-classes f.json] --rules rules/jlc-capabilities.yaml` | BOM (xlsx or UTF-16 TSV) | every row has a real `C…` LCSC number (pseudo `C99…` rejected), Basic/Extended classification (BOM column → netlist `JLCPCB Part Class` → JSON map; unknown is an error per `part_class.unknown.policy`), mixed-class rows → `{ok, rows, missing_lcsc, pseudo_lcsc, basic, extended, unknown_class, class_source, items[]}` |
| `cpl_check.py --cpl <name>_CPL.xlsx --bom <name>_BOM.xlsx` | CPL + BOM | every BOM designator has a CPL row with X/Y; bottom-side rows → `{ok, rows, designators, missing_designators, bottom_side}` |
| `gerber_check.py --gerber <name>_Gerber.zip --rules … [--profile standard_2layer] [--expect-layers 2]` | Gerber zip (Gerber + Excellon, parsed directly; EasyEDA `G04` sections are used to separate tracks from pour borders) | copper/mask layers present and matching `--expect-layers`, outline closed (contour chaining), board size vs profile, min track width, drill census + min/preferred drill, **annular ring** of every plated hole that coincides with a copper flash (vias and PTH pads; `(smallest pad − drill)/2` vs `min_annular_ring_mm`, warning below `recommended_annular_ring_mm`), copper flashes/draws outside or < ½ limit from the edge, holes outside or < 0.3 mm from the edge, pour regions counted (`copper_areas`), via-file duplication note → `{ok, files, layers{}, outline{closed, contours}, board{w_mm,h_mm}, min_trace_mm, copper_to_edge, annular_rings, drills[], problems}` |
| `netlist_check.py --netlist exports/netlist.net [--expect docs/spec-nets.json]` | Protel2 netlist | components with footprint/LCSC, single-pin nets, and exact equality with the expectation → `{ok, components, nets, dangling_nets, missing_nets, unexpected_nets, pin_mismatches, net_pins}` |
| `jlc_lint.py --board-json enclosure/board.json [--drc evidence/pcb-drc.json] [--gerber-report evidence/gerber.json] --rules … --profile …` | board.json (+ DRC + Gerber evidence) | components outside the outline (connectors overhanging = warning), component body < copper-to-edge limit from the edge, hole edge < 0.3 mm, board size / thickness option / copper layers vs profile, native DRC gate, Gerber errors → `{ok, profile, board, violations[{rule, severity, msg, data}]}` |
| `fab_package_check.py --fab hardware/fab` | the folder | `<name>_Gerber.zip`, `<name>_BOM.xlsx`, `<name>_CPL.xlsx` present and non-empty, unambiguous names, `FABRICATION.md` (info) → `{ok, missing, empty, naming, found}` |
| `run_all.py --project . --out .pcb3d/evidence/verify-report.json [--profile P] [--skip a,b]` | everything | gates `bom, cpl, gerber, netlist, jlc_lint, fab_package, cross_check, board, enclosure`; `cross_check` detects stale exports (Gerber outline ≠ board.json outline, BOM designators ∉ netlist, board.json components ∉ netlist); `board` = `validate_board.py`; `enclosure` = `check_mesh.py` + `check_fit.py` on `enclosure/build/manifest.json` (reported as `ENCLOSURE-DEPS` when build123d/trimesh are missing, `NO_BUILD` when `design.yaml` exists without a build) |

**Expectation file** `docs/spec-nets.json` (schema `pcb3d/spec-nets.v1`):

```json
{ "schema": "pcb3d/spec-nets.v1", "allow_extra_nets": false,
  "nets": { "GND": ["J1-A1B12", "R1-2"], "VBUS": ["J1-A4B9", "R3-1"] } }
```

Pins are `DESIGNATOR-PIN` exactly as in the netlist (`nets` is the canonical key; the checker also normalises the legacy
`expect` key and `DESIGNATOR.PIN` tokens; `stub_ok` lists pins that may form a single-pin net). With `allow_extra_nets: false`
every net in the netlist must be declared.

**Rules** `kit/rules/jlc-capabilities.yaml` (schema `pcb3d/jlc-capabilities.v1`): `default_profile`, `profiles.<name>.{min_trace_mm, min_drill_mm,
preferred_drill_mm, copper_to_edge.routed_mm, thickness_mm_options, board.{min_w_mm,…}}`, `board.*`, `pseudo_lcsc`, `part_class`.
`profile_limits()` in `_common.py` is the only reader of these keys.

Severity model: `error` fails the gate, `warning` must be reviewed and recorded (e.g. an edge connector body within the
copper-to-edge limit), `info` is informational.

## 5. PCB → enclosure interface

### `enclosure/board.json` (schema `pcb3d/board.v1`, units mm, origin = PCB origin, Y up)

```json
{
  "schema": "pcb3d/board.v1",
  "units": "mm",
  "source": { "eda": "lceda-pro", "version": "4.1.148", "project": "blink", "board": "Board1",
              "exported_at": "2027-01-01T12:00:00Z", "step": "hardware/exports/PCB.step" },
  "outline": { "closed": true, "points": [[0,0],[30,0],[30,20],[0,20]], "cutouts": [] },
  "thickness": 1.6,
  "mounting_holes": [ { "designator": "H1", "x": 2.0, "y": 2.0, "d": 3.2, "plated": false } ],
  "components": [
    { "designator": "J1", "lcsc": "C2765186", "footprint": "USB-C-SMD", "kind": "connector",
      "side": "top", "center": [15.0, 1.5], "rotation": 0,
      "bbox": { "min": [10.5, -0.5], "max": [19.5, 7.0] },
      "height": 3.2, "height_source": "property|3d-model|heuristic" }
  ],
  "connectors": [
    { "designator": "J1", "type": "usb-c", "edge": "bottom", "center": [15.0, 0.0], "size": [9.0, 3.2], "depth": 7.0 }
  ],
  "keepouts": [ { "name": "antenna", "bbox": { "min": [0,0], "max": [8,5] } } ]
}
```

`kind` ∈ `connector|mcu|module|passive|power|crystal|antenna|button|display|sensor|mechanical|other`.
`connectors[].edge` ∈ `left|right|top|bottom` (board edge the port faces).

### `enclosure/design.yaml`

```yaml
style: box_lid            # box_lid | clamshell | open_frame
wall: 2.0                 # mm, multiple of 0.4
floor: 1.6
lid: 1.6
clearance: 0.5            # XY gap between board outline and inner wall
clearance_top: 2.0        # above tallest component (or keepout height)
board_standoff: 3.0       # space under the board
mounting: { type: heat_set_m3, screw_clearance: 3.4 }   # heat_set_m3 | self_tap_m3 | snap_in | none
lid_joint: { type: lip_screw_m3, lip_height: 2.0, lip_clearance: 0.25 }  # lip_screw_m3 | lip_snap | none
cutouts: auto             # derive from board.json connectors; manual list adds more
manual_cutouts: []        # [{part: body|lid, face: top|bottom|left|right|front|back, shape: rect|circle, center:[x,y], size:[w,h]|d, depth: null}]
feet: { enabled: true, height: 1.0, diameter: 8.0 }
text: { content: "blink v1", size: 4.0, depth: 0.6, face: lid }
```

### Enclosure tools (run with `uv run --project .pcb3d/kit python`; paths relative to the project root, rules under `.pcb3d/kit/rules/`)

| Script | Purpose | Output |
|---|---|---|
| `tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build [--python enclosure/enclosure.py] [--formats step,stl] [--style box_lid\|clamshell\|open_frame]` | Build parts with build123d; export STEP + STL per part; write `manifest.json` (`pcb3d/enclosure-manifest.v1`: parts with `file_paths` relative to the project root, bbox, volume, holes, notes). A custom script must expose `build(board, design) -> list[Part]` | `build/{body,lid}.step/.stl`, `build/manifest.json` |
| `tools/enclosure/check_fit.py --board enclosure/board.json --pcb-step hardware/exports/<name>.step --parts enclosure/build/*.step --manifest enclosure/build/manifest.json --design enclosure/design.yaml --rules .pcb3d/kit/rules/fdm-defaults.yaml --out enclosure/checks/fit.json` | Boolean interference PCB-vs-parts (real PCB STEP, or a board.json proxy without `--pcb-step`), min clearance per component, boss/hole alignment with board.json, wall thickness | `{ok, interference_mm3, min_clearance, hole_alignment[], problems[]}` |
| `tools/enclosure/check_mesh.py enclosure/build/*.stl --manifest enclosure/build/manifest.json --rules … --out enclosure/checks/mesh.json` | trimesh watertight / winding / volume / bbox vs manifest / Euler number (informational: ≠ 2 is normal for parts with holes) | `{ok, parts:[{name, watertight, volume_mm3, bbox, euler_number, problems}]}` |
| `tools/enclosure/render.py enclosure/build/*.stl --out enclosure/build/renders --views iso,top,front,right --size 1600x1200` | PNG previews via OpenSCAD headless (fallback: trimesh + matplotlib) | PNG per part and view |
| `tools/enclosure/slice_check.py enclosure/build/*.stl [--slicer <exe>] --out enclosure/checks/printability.json` | Optional headless slice (PrusaSlicer / OrcaSlicer / Bambu Studio); no slicer = `ok:true, skipped:true` | `{ok, parts[], skipped?}` |
| `tools/enclosure/validate_board.py enclosure/board.json [--overlay f]` | Schema + geometry sanity (closed outline, holes inside outline, units, connectors on an edge) | `{ok, problems[]}` |

## 6. `tools/calc` — deterministic calculators (Python 3.10+, stdlib only)

```
python .pcb3d/kit/tools/calc/trace_width.py --current 1.0 --copper-oz 1 --temp-rise 10 [--length 50]python .pcb3d/kit/tools/calc/vias.py --current 2.0 --via-diameter 0.6 --drill 0.3
python .pcb3d/kit/tools/calc/voltage_divider.py --vin 5 --r1 10000 --r2 1000
python .pcb3d/kit/tools/calc/rc_filter.py --r 1000 --c 100e-9
python .pcb3d/kit/tools/calc/led_resistor.py --vsupply 5 --vf 2.0 --current 0.02
python .pcb3d/kit/tools/calc/current_limit_resistor.py --vin 5 --vout 3.3 --current 0.5
```

Every calculator prints `{ok:true, inputs:{…}, results:{…}, notes:[…]} `; numbers carry units in the key
(`width_mm`, `power_w`, `count`).

## 7. Workflow state — `.pcb3d/state.json`

```json
{
  "schema": "pcb3d/state.v1",
  "project": "blink",
  "stages": {
    "spec":              { "status": "passed", "evidence": ["docs/spec.md"], "at": "…" },
    "schematic":         { "status": "passed", "evidence": [".pcb3d/evidence/sch-drc.json", "hardware/exports/netlist.net"] },
    "schematic-review":  { "status": "pending" },
    "pcb-placement":     { "status": "pending" },
    "pcb-routing":       { "status": "pending" },
    "pcb-drc":           { "status": "pending" },
    "fab-export":        { "status": "pending" },
    "fab-verify":        { "status": "pending" },
    "board-interface":   { "status": "pending" },
    "enclosure-design":  { "status": "pending" },
    "enclosure-verify":  { "status": "pending" },
    "print-package":     { "status": "pending" }
  }
}
```

`status` ∈ `pending | in_progress | passed | failed | blocked | skipped`. Managed through
`npx pcb3d status` and `npx pcb3d gate <stage> [--passed|--failed|--in-progress|--skipped] [--evidence path]… [--reason TEXT]`
(the CLI refuses to mark a stage `passed` if its evidence files do not exist). `npx pcb3d verify` runs the Python
suite at any time but moves the `fab-verify` gate only when the stage may start (`applyVerifyOutcome` in `cli/lib/state.mjs`).

Stage order is fixed; `hw-workflow` enforces that a stage only starts when the previous one is `passed`
(or `skipped` with a recorded reason in `.pcb3d/state.json → stages.<name>.reason`). Reviews (`schematic-review`,
`pcb-drc`) are written by a different agent session than the author (`design-review`), verdict `pass|fail|blocked`
in `docs/review/<stage>-review.md`.

## 8. Skill inventory (names are directory names and `name:` fields)

| Skill | Owns | Calls |
|---|---|---|
| `hw-workflow` | The stage-gated pipeline, receipts, hand-offs | `pcb3d status/gate`, all tools |
| `lceda-cli` | Operating the editor through `tools/lceda` | `tools/lceda/*` |
| `schematic-design` | Blocks, part selection, wiring conventions, schematic acceptance | `tools/calc/*`, `tools/lceda sch *` |
| `pcb-layout-routing` | Stack-up, placement, routing, pours, DRC strategy | `tools/lceda pcb *`, `tools/verify/*` |
| `design-review` | Independent adversarial review of schematic and PCB with P0/P1/P2 findings | `tools/lceda sch drc/pcb drc`, `tools/verify/*` |
| `fab-jlcpcb` | Gerber/BOM/CPL, JLC capability rules, DFM lint, order package (stops before payment) | `tools/lceda export`, `tools/verify/*` |
| `board-interface` | Producing and validating `board.json`, exporting PCB STEP | `tools/lceda board-json/export`, `validate_board.py` |
| `enclosure-design` | Parametric enclosure in build123d from board.json + design.yaml | `tools/enclosure/*` |
| `3d-print-dfm` | FDM design rules, mesh/printability gates, print package | `check_mesh.py`, `render.py`, `slice_check.py` |

Skills are written in English (bilingual glossary for key terms), SKILL.md ≤ 500 lines, frontmatter limited to
`name`, `description`, `license`, `compatibility`, `metadata` (`npm run lint:skills`). Long reference material lives in
`skills/<skill>/references/*.md` and is read on demand (`lceda-cli/references/commands.md`, `…/pitfalls.md`, `…/workers.md`,
`hw-workflow/references/stages.md`).
