# Architecture

How the pieces fit, and where the trust boundaries are. Command lines and JSON shapes are in
[CONTRACTS.md](CONTRACTS.md); this page explains the design.

## The three trust boundaries

```
┌─────────────── agent (Claude Code / Codex / …) ───────────────┐
│  AGENTS.md → skills/hw-workflow → owning skill per stage       │
│    reads JSON, writes evidence, never infers success from ok   │
└──────────────┬─────────────────────────────┬───────────────────┘
               │ typed CLI commands          │ python tools (uv)
┌──────────────▼──────────────┐   ┌──────────▼─────────────────────┐
│ kit/tools/lceda  (Node)     │   │ kit/tools/verify  (stdlib)      │
│  session, units, barriers,  │   │  re-reads Gerber/BOM/CPL/netlist│
│  retries, JSON envelope     │   │  board.json + DRC evidence     │
│  36 commands, workers       │   │ kit/tools/enclosure (build123d)│
└──────────────┬──────────────┘   │  board.json → parts → fit/mesh │
               │ lceda-pro CLI    └────────────────────────────────┘
┌──────────────▼──────────────┐
│ LCEDA Pro / EasyEDA Pro     │   extension runtime: `eda.*` API inside the editor
│ (desktop client, .eprj3)    │   ok:true = code ran, not design success
└─────────────────────────────┘
```

1. **Agent ↔ tools.** The agent may only call the commands in CONTRACTS §3–§6. Every tool prints one
   JSON object and a meaningful exit code; `docs/CONTRACTS.md` is the contract, `skills/*` are the
   instructions. Skills never invent paths or options.
2. **Tools ↔ EDA.** `tools/lceda` is the only thing that talks to the editor. It owns sessions,
   units (10 mil / mil / mm), wait barriers (`waitForDocumentReady` → `waitForAllDocsConsistent` →
   `waitForPersistReady`), transient retries and the mapping of thrown worker errors to typed codes.
   `.eprj3` folders are the editor's; the kit never edits them on disk.
3. **Evidence ↔ claims.** Nothing from the EDA is trusted as proof of correctness. `tools/verify`
   parses the exported files independently (Gerber geometry, Excellon drills, UTF-16 TSV BOM/CPL,
   Protel2 netlist) and compares them to each other (`cross_check`) and to the spec
   (`docs/spec-nets.json`). Reviews are produced by a different agent session.

## Stage state machine

`.pcb3d/state.json` (`pcb3d/state.v1`) holds twelve stages with `pending | in_progress | passed | failed |
blocked | skipped`. `cli/lib/state.mjs` is the single implementation of the rules:

* a stage may start only when every earlier stage is `passed` or `skipped` with a reason;
* `gate --passed` requires every `--evidence` path to exist;
* `pcb3d verify` always runs the suite, but moves `fab-verify` only when it may start;
* `pcb3d status` re-checks evidence existence on every call (`evidence_ok`), so deleted receipts show up.

## Skill graph

```
hw-workflow (orchestrator)
 ├─ lceda-cli            (how to drive the editor — used by every stage that touches the EDA)
 ├─ schematic-design ─┐
 │                    ├─ design-review (independent session) ── docs/review/*.md
 ├─ pcb-layout-routing┘
 ├─ fab-jlcpcb ──────── tools/verify (9 gates)
 ├─ board-interface ─── board.json + PCB STEP
 ├─ enclosure-design ─ tools/enclosure (build, fit, mesh, render)
 └─ 3d-print-dfm ────── slice check, PRINT.md
```

Each `SKILL.md` stays under 500 lines and delegates detail to `references/*.md`; the linter
(`npm run lint:skills`) enforces the Agent Skills frontmatter contract.

## Kit distribution

`kit/` is copied verbatim into a project as `.pcb3d/kit/` by `pcb3d init`; `.pcb3d/kit-manifest.json`
stores SHA-256 hashes so `pcb3d sync --check` detects drift and `pcb3d sync` updates tools/rules without
touching user content. Python dependencies live in `kit/pyproject.toml` (uv, Python 3.12); the fab
verification gates are standard-library only so they run anywhere, while the enclosure gate needs
build123d/trimesh and is reported as `ENCLOSURE-DEPS` when they are absent.

## Security posture

* Sub-processes are spawned with literal argv arrays and `shell:false` (also because PowerShell cannot
  capture the CLI's stdout).
* XML in xlsx files is parsed with DTD/entity declarations refused and a size cap (`safe_xml`).
* Network: the kit makes no outbound requests itself; the EDA client talks to LCSC/JLCPCB when the
  user is signed in. Agents are instructed never to order or pay.
* Destructive commands (`pcb delete` without ids, `--force`, `--prune`) are guarded and require
  explicit confirmation per the workflow rules.

## Known design trade-offs

* **LCEDA/EasyEDA Pro only** for v0.1 — the extension API is rich and scriptable, which is what makes
  agent-driven capture feasible. KiCad is planned behind the same `board.json`/export contracts.
* **Gerber geometry checks are conservative**: rect/oblong apertures are treated as circles of the
  smaller side, so a clearance warning may be a false positive (never a false negative for pads).
* **Component heights** are library property → 3D model → heuristic; the overlay in `board-interface`
  is the correction point. The fit check uses the real PCB STEP so the check is exact where the EDA has
  3D models and approximate where it does not.
