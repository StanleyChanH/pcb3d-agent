# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2027-01-01

First public release. Everything below was validated end-to-end on a real LCEDA Pro 4.1.148 client
(Windows) against the golden example `examples/blink`.

### Added

**Agent skills (Agent Skills standard, 9)**
- `hw-workflow` — twelve-stage pipeline, evidence gates, hand-offs, stop-and-ask rules, per-stage checklists.
- `lceda-cli` — operating LCEDA/EasyEDA Pro through the CLI: sessions, units, 39 commands, error codes,
  validated pitfalls, writing custom workers.
- `schematic-design`, `pcb-layout-routing`, `design-review`, `fab-jlcpcb`, `board-interface`,
  `enclosure-design`, `3d-print-dfm` — with `references/` checklists and bilingual glossaries.
- Skill linter (`npm run lint:skills`) enforcing the frontmatter/line-count contract.

**Kit tools**
- `kit/tools/lceda` (Node ≥ 20, zero deps): `doctor`, `api`, `api-format`, `help`, `open`, `close`, `session`,
  `project create|info`, `part lookup|search`, `sch place|pins|wire|netflag|netlabel|drc --heal|netlist|bom|save`,
  `pcb outline|import|place|components|autoroute|pour|rebuild-pours|track|delete|hole|rules|via-resize|prune-stubs|drc|save|screenshot`,
  `export`, `board-json`, `run --prelude` — JSON envelopes, persisted sessions, wait barriers, transient
  retries, project relocation into the repo, 18 documented client behaviours.
- `kit/tools/verify` (Python stdlib): `bom_check`, `cpl_check`, `gerber_check` (Gerber/Excellon parser with
  outline-closure, copper/holes-vs-edge geometry, via/PTH annular rings, EasyEDA section tracking),
  `netlist_check` (`pcb3d/spec-nets.v1` expectations), `jlc_lint`, `fab_package_check`, `run_all` with a
  `cross_check` stale-export gate; 31 tests.
- `kit/tools/enclosure` (build123d + trimesh): parametric `box_lid` / `clamshell` / `open_frame`, custom
  script hook, `check_fit` (real PCB STEP boolean interference), `check_mesh`, `render` (OpenSCAD with
  matplotlib fallback), `validate_board`, `slice_check`.
- `kit/tools/calc`: `trace_width`, `vias`, `voltage_divider`, `rc_filter`, `led_resistor`,
  `current_limit_resistor` (stdlib, 24 tests).
- `kit/rules`: `jlc-capabilities.yaml` (sourced numbers), `fdm-defaults.yaml`, `design-rules-defaults.yaml`;
  `kit/recipes`: 10 declarative circuit blocks.

**CLI and scaffolding**
- `pcb3d` CLI: `doctor`, `init`, `sync`, `status`, `gate`, `verify` — JSON output, exit 0/1, no shell,
  ordering + evidence enforcement, verify honours stage order (`applyVerifyOutcome`), 48 tests.
- Project scaffolding: CONTRACTS §2 layout, skills to `.agents/skills` + `.claude/skills`, kit copy with
  SHA-256 manifest, AGENTS.md/CLAUDE.md/README/docs templates, per-agent MCP configs, `.pcb3d/state.json`.
- Adapters for Claude Code, Codex, Antigravity, ZCode, Cursor, Gemini CLI, Copilot, OpenCode; Antigravity
  rules; slash commands `/hw-spec /hw-schematic /hw-pcb /hw-review /hw-fab /hw-enclosure /hw-print /hw-status`.
- Plugin manifests for the Claude Code / ZCode marketplaces.
- Golden example `examples/blink` with every evidence file, fabrication package, STEP/STL, renders and
  independent review reports.
- CI: Node tests + skill lint + init smoke test; Python stdlib tool tests; uv job running all 9 verify
  gates on the golden example.

[0.1.0]: https://github.com/StanleyChanH/pcb3d-agent/releases/tag/v0.1.0
