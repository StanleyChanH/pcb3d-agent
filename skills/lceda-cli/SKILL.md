---
name: lceda-cli
description: Operating the 嘉立创EDA专业版 (LCEDA Pro) / EasyEDA Pro desktop editor through its CLI from an agent - session lifecycle (open/reuse/close, headless), units and coordinate systems, the validated command set of tools/lceda (project, part, sch, pcb, export, board-json, run), reading the JSON envelope and error codes, wait barriers and timing pitfalls, writing custom workers against the extension API, and discovering APIs at runtime (`api --class`, `api-format`) instead of trusting memory. Use whenever a task calls the lceda-pro / easyeda-pro CLI, opens or creates an .eprj3 project, places or wires parts, runs DRC, imports the schematic into the PCB, places/routes/pours, exports Gerber/BOM/CPL/STEP/PDF, generates board.json, or when a tools/lceda command returns ok:false and the result must be interpreted or fixed.
license: Apache-2.0
compatibility: Node.js ≥ 20; LCEDA Pro (`lceda-pro`) or EasyEDA Pro (`easyeda-pro`) desktop client ≥ 4.1.70 (validated on 4.1.148); Windows, macOS or Linux wherever the client runs; local projects work headless without signing in
metadata: {author: pcb3d-agent, version: "0.1.0"}
---

# Operating LCEDA Pro / EasyEDA Pro through the CLI

`tools/lceda` (copied into the project as `.pcb3d/kit/tools/lceda`) wraps the editor's CLI in a
zero-dependend Node script so that every editor action is one command with one JSON result.

```
node .pcb3d/kit/tools/lceda/lceda.mjs <command> [options] [--project-root .] [--no-pretty]
```

This skill is about *driving the editor*. What to design is in `schematic-design`,
`pcb-layout-routing`, `board-interface`, `fab-jlcpcb`; the pipeline order is in `hw-workflow`.

## Mental model

```
lceda.mjs  ──spawn──▶  lceda-pro open …            (starts/attaches the editor, prints a session id)
           ──spawn──▶  lceda-pro invoke --session S --code-file -   (runs a worker inside the editor)
           ◀── JSON ── { ok, value | error, logs, durationMs }
```

* The editor process stays alive between commands. The session id is persisted in
  `.pcb3d/lceda-session.json`; every command reuses it (`value._session.reused: true`) and re-opens
  automatically if the session is gone.
* A **worker** is a JS file (`tools/lceda/workers/*.js`) executed in the editor's extension runtime
  with a global `eda` object. `run --file my.js` executes your own worker the same way.
* The CLI is the only supported way to touch `.eprj3` projects. Never edit those files on disk.

## Golden rules

1. **`ok:true` means the code ran — not that the design is right.** Correctness comes from
   `sch drc`, `pcb drc` (`value.gate.passed`), the netlist check and `tools/verify`. Never infer
   success from an envelope.
2. **Discover, never assume.** Before calling an extension API that is not in
   `references/commands.md`, run `api --class <Namespace> --method <method>` and read the signature.
   API drift between client versions is the #1 source of silent failures. There is no JS linter for
   workers — validate a new worker by running it read-only first, then with the mutation.
3. **Units are fixed.** Schematic coordinates are `10 mil`, PCB coordinates `mil`, Y is up, origin at
   the canvas bottom-left. Commands that accept `--unit mm` convert internally (1 mm = 39.37 mil);
   the tool rounds to integer mil where the API demands it (outlines, tracks) and never rounds pin
   coordinates. Do not pre-convert by hand.
4. **One session per project root.** `open` is implicit; pass `--no-headless` only when the human
   wants to watch. `close` only ever closes a CLI-created session — never kill an editor window the
   user opened themselves.
5. **Barriers before reads.** DRC, netlist, export and board-json need a consistent document. The
   tool applies `waitForDocumentReady` → `waitForAllDocsConsistent` → `waitForPersistReady`; custom
   workers must use `__openPage()` / `__openPcb()` / `__persist()` (see `references/workers.md`).
6. **Save after you change.** `sch save` after schematic edits, `pcb save` after PCB edits. Evidence
   of every gate goes to `.pcb3d/evidence/` (`--out`).
7. **Mutations are additive unless you delete.** `pcb outline` adds a closed polyline on layer 11 —
   to change the outline, `pcb delete --kind polyline --layer 11` first. `pcb place` moves; `sch
   place` refuses duplicate designators (`DUPLICATE_DESIGNATOR`); `pcb import` is idempotent.
8. **Retry only transient codes.** `NO_PROJECT`, `NO_BOARD`, `NO_PAGE`, `BOARD_NOT_FOUND` right
   after `open` are retried by the tool (4 × 2.5 s). If one still comes back: wait 3 s, retry once,
   then stop and report — do not loop.

## Session lifecycle

| Step | Command | Notes |
|---|---|---|
| 0 | `doctor` | executable, version ≥ 4.1.70, bridge, login state, `pcb3d` project detected |
| 1 | `project create --name blink --dir hardware/eda` | creates → waits for the default board → relocates `<name>.eprj3` into the repo → reopens → writes `.pcb3d/lceda-project.json`. `--force` reuses an existing folder |
| 1' | `open --project hardware/eda/blink/blink.eprj3` | attach to an existing project (or to the folder that contains `.pcb3d/lceda-project.json`) |
| 2 | `session` | persisted id + live `session list`; `project info` lists boards/pages/PCB uuids |
| … | any command | reuse; `_session.reused` tells you whether it re-opened |
| end | `close` | `--destroy` also removes the session from the editor's list. Safe to leave open between stages |

Wait ~3 s after a fresh `open` before the first read — the project tree loads asynchronously
(`ensureSession` already does this; a user-triggered `open` followed immediately by `project info`
may still return `NO_PROJECT` once).

## Command map by phase

Full options: `node .pcb3d/kit/tools/lceda/lceda.mjs help`, `references/commands.md`.

| Phase | Commands | Success looks like |
|---|---|---|
| Parts | `part lookup --lcsc C21190` (exact, trusted) · `part search --q "0603 5.1k"` (fuzzy, `pseudo:true` ⇒ never place) | `value.match.lcsc`, `partClass: "Basic Part"`, `footprint`, `symbol` non-empty |
| Schematic | `sch place --lcsc C… --designator R1 --x 600 --y 400` → `sch pins --designator U1` → `sch wire --points x1,y1,x2,y2 --net GND` → `sch netflag --type ground --net GND --x --y` → `sch netlabel` | `sch place`: `pins[]` with absolute coordinates; `sch drc --heal --out …`: `after.errors === 0` |
| Netlist / BOM | `sch netlist --out hardware/exports/netlist.net` · `sch bom --out …` | file exists; run `netlist_check.py` against `docs/spec-nets.json` |
| PCB setup | `pcb outline --rect 50.8,50.8,30,20 --unit mm` → `pcb import` | `outlineId`; `imported` not an error string; `pcb components` lists every designator |
| Placement | `pcb place --designator U1 --x --y --unit mm [--rotation 90] [--bottom] [--lock]` · `pcb components --geometry` | components inside the outline — **native DRC does not check this**, `jlc_lint.py` does |
| Routing | `pcb rules --path "Physics.Via Size.viaSize.form" --set viaOuterdiameterDefault=0.82,viaInnerdiameterDefault=0.3` (JLC ring ≥ 0.25 mm) · `pcb track --net VBUS --points x0,y0,x1,y1 --layer 1 --width 10` · `pcb autoroute --nets VBUS,CC1` · `pcb prune-stubs --dry-run` → `pcb prune-stubs` · `pcb pour --net GND --layers top,bottom` (`pouredRegions > 0`) · `pcb rebuild-pours` | `pcb drc --out .pcb3d/evidence/pcb-drc.json`: `gate.passed === true`; `gerber_check.py`: `GER-ANNULAR-RING` absent, `copper_areas` > 0 |
| Cleanup | `pcb delete --kind line --layer 1` (all tracks on top) · `--kind line --net VBUS` · `--kind polyline --layer 11` · `--kind pour --id ID` · `pcb via-resize --diameter 32 [--net GND \| --id ID]` | `deleted` count; refuses > 500 without explicit `--id` |
| Mechanics | `pcb hole --x 53.3 --y 53.3 --d 3.2 --unit mm` (NPTH) · `--hole x,y,x,y,… --d 3.2 --unit mm` | NPTH pads on layer 12; `board-json` names them `H1…Hn` |
| Visual check | `pcb screenshot --out hardware/exports/pcb.png` | `bytes > 6000`; the tool waits for the canvas and retries once |
| Outputs | `export --what gerber,bom,cpl,step,pdf --out hardware/fab --step-dir hardware/exports` · `board-json --out enclosure/board.json --step-rel hardware/exports/blink.step` | `files[].exists === true`; `EXPORT_INCOMPLETE` lists failures |
| Escape hatch | `run --file my.js --args '{"n":1}' --prelude project` | your worker's return value |

## Reading results

```json
{ "ok": true, "value": { "...": "...", "gate": { "passed": true }, "evidence": ".pcb3d/evidence/pcb-drc.json",
  "_session": { "id": "f507…", "reused": true } }, "logs": [], "durationMs": 199 }
```

* Exit code 0/1 mirrors `ok`. `--no-pretty` gives one line for piping; default output is indented.
* `value.evidence` appears when `--out` was given to a gate command — that path is the proof to attach
  to the stage (`pcb3d gate <stage> --evidence <path>`).
* Schematic DRC: `strictPassed` counts warnings; gate on `after.errors === 0` and review every
  `after.findings[]` rule explicitly (`CHECKFLOATPIN` on unused connector pins and `SHOWDANDLING` on
  stubs are expected and must be justified in the review, not ignored).

## Error codes → action

| Code | Meaning | Action |
|---|---|---|
| `CLI_UNAVAILABLE` | `lceda-pro`/`easyeda-pro` not on PATH | install the client or set `LCEDA_EXE` to its executable |
| `OPEN_FAILED` + message `尚未登录，请登录后再试` | **misleading**: the workspace was not initialised, or the target parent folder does not exist | create the folder, wait 3 s, retry once |
| `NO_PROJECT` `NO_BOARD` `NO_PAGE` `BOARD_NOT_FOUND` | project tree not loaded yet / wrong `--board` | tool retries 4×; then `session`, `project info` |
| `SESSION_LOST` | editor closed; session file cleared | just rerun — the tool reopens |
| `BAD_ARGS` `BAD_POINTS` `BAD_COORD` `NOT_ORTHOGONAL` | argument problem | read `hint`; `sch wire` needs pin-exact endpoints |
| `DUPLICATE_DESIGNATOR` `EXISTS` | designator / project folder already there | pick a new designator; `project create --force` reuses |
| `NOT_FOUND` `BAD_DESIGNATOR` `BAD_NET` | nothing by that name on the current page | `pcb components`, check `--page`/`--board` |
| `EDA_ERROR` `…_FAILED` | the extension API returned an error object (`error.message` has the editor text) | usually a state problem (page not active, primitive locked); fix state, retry once |
| `PERSIST_FAILED` `NOT_READY` `TREE_NOT_READY` | barrier timed out | `sch save`, wait, retry once; then restart the session (`close --destroy` + `open`) |
| `TIMEOUT` | worker exceeded `--timeout` (autoroute default 16 min) | check `pcb components` for partial work before retrying |
| `EXPORT_INCOMPLETE` | some `files[]` not written | inspect `error.details[]`, fix, re-export only that item |
| `MISSDEVICE` `MISSFOOTPRINT` (in `sch drc` findings) | first-placement binding race | `sch drc --heal` (replaces with the same device) |

## Validated pitfalls (LCEDA Pro 4.1.148)

The full list with evidence is in `references/pitfalls.md`. The ones that bite hardest:

* `createProject` has no documents; the default `Board1` appears ~1–2 s later — poll, never `createBoard()`.
* Components imported into the PCB land **outside** the outline and native DRC does not care.
* `pcb_PrimitivePolyline.create` needs `[x0,y0,'L',x1,y1,…]` with **integer mil**; fractional mil is rejected.
* `sch_SourcePin.getGeometry` returns `[]` for some symbols (LEDs) — fall back to `get().pins`.
* Pour borders must be closed **vertex lists** — `createPolygon(['R', …])` never fills; the fill enum is lowercase
  (`solid`); islands are removed by default because the native DRC reports them as "No Connection".
* The rule set's default via (24/12 mil) gives a 0.15 mm annular ring, below JLC's 0.18 mm minimum, and the
  native DRC does not notice — raise the via rule before routing and let `gerber_check.py` prove it.
* The autorouter draws multi-segment tracks as **polylines** and leaves slivers/dead-end vias — `pcb prune-stubs`
  knows about both; dry-run it, then `pcb drc`.
* Exported `File.name` has no extension; BOM/CPL "csv" is UTF-16LE tab-separated — the tool names files `<name>.<ext>`.
* PowerShell cannot capture the CLI's stdout — the tool spawns through Node directly, never a shell.
* Headless screenshots work; a visible window can produce black frames — use headless for evidence.

## CLI or MCP?

`lceda-pro --mcp stdio` exposes three generic tools (help / discover / call). Use MCP only when the
agent host has it configured and the task is exploratory. For everything that must be reproducible
and leave evidence use the CLI: typed error codes, exit codes, `--out` evidence files, and
`docs/CONTRACTS.md` as the contract.

## References

| File | Read when |
|---|---|
| `references/commands.md` | you need an option, an output key or the extension API a command wraps |
| `references/pitfalls.md` | a command fails, behaves unexpectedly, or the client was upgraded |
| `references/workers.md` | no command exists for what you need — write a worker, validate it, run it |
