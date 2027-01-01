# pcb3d-agent

**The one-stop, evidence-gated hardware design kit for coding agents.** Drop it into a project folder
and Claude Code, Codex, Antigravity, ZCode, Cursor, Gemini CLI, Copilot or OpenCode take a product
idea from spec → schematic → PCB → fabrication files → parametric 3D-printed enclosure — driving
**嘉立创EDA专业版 / LCEDA Pro** (EasyEDA Pro international edition) through its official CLI, with a
machine-checked gate between every stage and independent verification of every export.

[![CI](https://github.com/StanleyChanH/pcb3d-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/StanleyChanH/pcb3d-agent/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/StanleyChanH/pcb3d-agent?include_prereleases)](https://github.com/StanleyChanH/pcb3d-agent/releases)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/StanleyChanH/pcb3d-agent?style=social)](https://github.com/StanleyChanH/pcb3d-agent/stargazers)
[![Agent Skills](https://img.shields.io/badge/skills-Agent%20Skills%20standard-9%20%C3%97-8a2be2)](skills/)
[![Node](https://img.shields.io/badge/node-%E2%89%A520-brightgreen)](package.json)
[![Python](https://img.shields.io/badge/python-3.12%20(uv)-3776ab)](kit/pyproject.toml)

[中文说明](README.zh-CN.md) · [Contracts](docs/CONTRACTS.md) · [Architecture](docs/architecture.md) · [Troubleshooting](docs/troubleshooting.md) · [Golden example](examples/blink/)

<img src="docs/images/hero.png" alt="blink golden example: PCB with GND pour in LCEDA Pro (left), 3D-printed enclosure body (middle) and engraved lid (right), all produced through the kit" width="100%">

*Everything above was made by an agent with this kit on a real LCEDA Pro 4.1.148 client: schematic →
DRC-clean PCB with GND pour → Gerber/BOM/CPL verified independently → build123d enclosure that fits the
real PCB STEP with 0 mm³ interference. See [`examples/blink`](examples/blink/).*

## How it works

```mermaid
flowchart LR
    S[spec.md<br/>spec-nets.json] --> SC[schematic<br/>schematic-design]
    SC -->|sch DRC 0 errors<br/>netlist = spec| R1[review<br/>independent session]
    R1 -->|verdict pass| P[placement · routing<br/>pcb-layout-routing]
    P -->|pcb DRC strict pass| R2[review<br/>independent session]
    R2 -->|verdict pass| F[Gerber · BOM · CPL<br/>fab-jlcpcb]
    F -->|9 verify gates<br/>EDA-independent| B[board.json<br/>PCB STEP]
    B --> E[enclosure<br/>build123d]
    E -->|fit 0 mm³ · watertight| T[print package<br/>PRINT.md]
    T --> H[🧑 Human orders at JLCPCB<br/>kit never pays]
```

Every arrow is a gate: `pcb3d gate <stage> --passed --evidence …` refuses missing evidence files and
out-of-order stages, and `ok:true` from the EDA is never treated as proof of anything.

---

## Why

Agents can write code, but hardware has three things code does not: an **external toolchain** (an EDA
that must be driven programmatically), **physical consequences** (a wrong net or a 0.1 mm clearance
becomes a re-spin you pay for), and **no unit tests** (correctness must be proven with evidence, not
asserted). pcb3d-agent is built around exactly those three facts:

| Principle | How the kit implements it |
|---|---|
| **Scripted EDA, not screenshots** | `tools/lceda` wraps the LCEDA/EasyEDA Pro CLI (`open` / `invoke` / `doc api`) into 39 typed commands with JSON envelopes, persisted sessions, unit handling, wait barriers and retries — zero Node dependencies. Every behaviour was validated on the real client (4.1.148) and the pitfalls are written down. |
| **Stage gates with evidence** | Twelve stages in `.pcb3d/state.json`. `pcb3d gate <stage> --passed --evidence …` refuses missing files and out-of-order stages. `ok:true` from an EDA CLI is never treated as success. |
| **Independent verification** | `tools/verify` re-reads the Gerber/Excellon, BOM, CPL and netlist **without the EDA**: outline closed, min trace/drill, copper and holes vs board edge, LCSC numbers, Basic/Extended classes, netlist vs the spec's expected nets, stale-export detection, via/PTH annular rings. 9 gates, 31 tests (positive and negative). |
| **Independent review** | `design-review` is run by a *different* agent session than the author, re-derives numbers and writes a P0/P1/P2 report with a `pass|fail|blocked` verdict. |
| **PCB → enclosure without re-typing** | `board.json` (outline, holes, components, heights, connectors, stack-up) is generated from the PCB; `build123d` builds a parametric enclosure; the real PCB STEP is boolean-checked for interference; trimesh checks printability; OpenSCAD renders previews. |
| **Agent-native packaging** | Skills follow the [Agent Skills](https://agentskills.io) standard (6-field frontmatter, ≤ 500 lines) and install to `.agents/skills` + `.claude/skills`; MCP configs for 8 agents; Antigravity rules; slash commands; Claude Code / ZCode plugin manifests; one `AGENTS.md` that every agent reads. |

## What you get

```
pcb3d-agent/
├── skills/          9 Agent-Skills-standard skills (English, bilingual glossaries)
│   hw-workflow        the stage-gated pipeline, hand-offs, when to stop and ask a human
│   lceda-cli          driving LCEDA/EasyEDA Pro: sessions, units, commands, error codes, workers, pitfalls
│   schematic-design   blocks, JLCPCB part selection (exact LCSC lookup), wiring, DRC triage, netlist proof
│   pcb-layout-routing stack-up, placement, routing, pours, DRC strategy, mounting holes
│   design-review      independent adversarial review of schematic + PCB (P0/P1/P2, verdict)
│   fab-jlcpcb         Gerber/BOM/CPL export, JLC capability rules, DFM lint, FABRICATION.md (stops before payment)
│   board-interface    board.json + PCB STEP + overlays for heights the library does not know
│   enclosure-design   parametric box_lid / clamshell / open_frame in build123d, fit + mesh gates
│   3d-print-dfm       FDM rules, printability gates, slice check, PRINT.md
├── kit/             copied into your project as .pcb3d/kit/
│   tools/lceda/       Node ≥ 20, zero deps: 39 commands over the lceda-pro / easyeda-pro CLI
│   tools/verify/      Python stdlib: bom, cpl, gerber (incl. annular rings), netlist, jlc_lint, fab_package, cross_check, run_all (31 tests)
│   tools/enclosure/   build123d library + build / check_fit / check_mesh / render / validate_board / slice_check
│   tools/calc/        trace width, via count, dividers, RC, LED resistor, current limit (stdlib)
│   rules/             jlc-capabilities.yaml, fdm-defaults.yaml, design-rules-defaults.yaml
│   recipes/           10 declarative circuit blocks (decoupling, LDO, USB-C CC, I²C pull-ups, SWD, …)
├── cli/             `pcb3d` — doctor / init / sync / status / gate / verify (Node ≥ 20, zero deps)
├── adapters/        per-agent MCP configs, Antigravity rules, 8 slash commands
├── templates/       AGENTS.md, CLAUDE.md, README, docs/spec.md, .gitignore
├── examples/blink/  golden project produced end-to-end with the kit (see below)
└── docs/CONTRACTS.md the single source of truth for every command line and JSON shape
```

## Quick start

### Prerequisites

| Tool | Needed for | Install |
|---|---|---|
| Node.js ≥ 20 | CLI + EDA bridge | <https://nodejs.org> |
| **LCEDA Pro** (嘉立创EDA专业版, CN) or **EasyEDA Pro** (international) ≥ 4.1.70 | schematic, PCB, exports | <https://pro.lceda.cn> / <https://easyeda.com> — the desktop client ships the CLI (`lceda-pro` / `easyeda-pro`); set `LCEDA_EXE` if it is not on `PATH` |
| [uv](https://docs.astral.sh/uv/) | Python 3.12 + build123d/trimesh (installed automatically on first `verify`/`build`) | `curl -LsSf https://astral.sh/uv/install.sh \| sh` · `winget install astral-sh.uv` |
| OpenSCAD (optional) | PNG renders of the enclosure | `winget install openscad` · `brew install openscad` |
| a slicer CLI (optional) | `slice_check.py` printability gate | PrusaSlicer / OrcaSlicer / Bambu Studio |

Local `.eprj3` projects work **headless and without signing in**; online projects and some library
features need a login in the client.

### 1 — Initialise a project

```bash
git clone https://github.com/StanleyChanH/pcb3d-agent.git
cd pcb3d-agent
node cli/index.mjs init ../my-board --name my-board      # or: node cli/index.mjs init --here  (inside an existing folder)
```

This scaffolds `AGENTS.md`, `.agents/skills/*` + `.claude/skills/*` (all 9 skills), MCP configs for
every detected agent, `.pcb3d/` (state, evidence, kit copy, manifest), `docs/spec.md`,
`hardware/{eda,exports,fab}`, `enclosure/`. Run `node cli/index.mjs doctor` to check the toolchain.

> `npx pcb3d@latest init` is the planned distribution once the package is published on npm; until
> then run the CLI from the clone. Claude Code / ZCode users can also add the repository as a plugin
> marketplace (`.claude-plugin/marketplace.json`).

### 2 — Give your agent the task

Open the project folder in your agent and say, for example:

> Design a USB-C powered LED indicator, 30×20 mm, with a 3D-printed box. Follow the hw-workflow skill.

The agent loads `hw-workflow` (from `AGENTS.md`), works stage by stage, and stops only for the
decisions that are yours (ambiguous interfaces, Extended parts, destructive actions, ordering).

```bash
node cli/index.mjs status        # where we are, evidence health, next stage
```

### 3 — Walk the stages

| # | Stage | Owner skill | Evidence that must exist |
|---|---|---|---|
| 1 | `spec` | hw-workflow + you | `docs/spec.md`, `docs/spec-nets.json` (the nets the design **must** have) |
| 2 | `schematic` | schematic-design | `.pcb3d/evidence/sch-drc.json` (0 errors), `hardware/exports/netlist.net` (equals spec-nets) |
| 3 | `schematic-review` | design-review (other session) | `docs/review/schematic-review.md` verdict `pass` |
| 4 | `pcb-placement` | pcb-layout-routing | `pcb-drc.json` (nothing outside the outline), `pcb.png` |
| 5 | `pcb-routing` | pcb-layout-routing | `pcb-drc.json` (all nets routed, pours rebuilt) |
| 6 | `pcb-drc` | design-review | `gate.passed === true` + `docs/review/pcb-review.md` |
| 7 | `fab-export` | fab-jlcpcb | `<name>_Gerber.zip`, `_BOM.xlsx`, `_CPL.xlsx`, `FABRICATION.md` |
| 8 | `fab-verify` | fab-jlcpcb | `.pcb3d/evidence/verify-report.json` → `ok: true` (9 independent gates) |
| 9 | `board-interface` | board-interface | `enclosure/board.json`, PCB STEP |
| 10 | `enclosure-design` | enclosure-design | `enclosure/design.yaml`, `build/*.step`, `manifest.json` |
| 11 | `enclosure-verify` | enclosure-design | `checks/fit.json` (0 mm³ interference), `checks/mesh.json` (watertight) |
| 12 | `print-package` | 3d-print-dfm | `enclosure/PRINT.md` |

The commands the agent runs are all project-relative and documented in
[`docs/CONTRACTS.md`](docs/CONTRACTS.md) — nothing is invented at run time:

```bash
node .pcb3d/kit/tools/lceda/lceda.mjs project create --name my-board --dir hardware/eda
node .pcb3d/kit/tools/lceda/lceda.mjs part lookup --lcsc C21190
node .pcb3d/kit/tools/lceda/lceda.mjs sch place --lcsc C21190 --designator R1 --x 600 --y 400
node .pcb3d/kit/tools/lceda/lceda.mjs sch drc --heal --out .pcb3d/evidence/sch-drc.json
node .pcb3d/kit/tools/lceda/lceda.mjs pcb outline --rect 50.8,50.8,30,20 --unit mm
node .pcb3d/kit/tools/lceda/lceda.mjs pcb autoroute --nets GND,CC1,CC2,LED_A
node .pcb3d/kit/tools/lceda/lceda.mjs export --what gerber,bom,cpl,step,pdf --out hardware/fab
node .pcb3d/kit/tools/lceda/lceda.mjs board-json --out enclosure/board.json --step-rel hardware/exports/my-board.step
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build
node cli/index.mjs verify          # 9 gates, updates fab-verify
```

### 4 — Hand-off

You receive the EDA project, fabrication package and verified enclosure, plus a report of every
warning that was waived and the exact JLCPCB order parameters. **The kit never orders or pays.**

## Golden example — `examples/blink`

A USB-C powered LED indicator (5.1 kΩ CC sink, 1 kΩ + red 0603 LED, 30 × 20 mm, 2-layer) produced
entirely through the kit on a real LCEDA Pro 4.1.148 client:

| Artifact | Result |
|---|---|
| Schematic DRC | 0 errors; 6 `CHECKFLOATPIN` warnings on unused USB data pins (justified in the spec) |
| Netlist vs `docs/spec-nets.json` | exact match, 5 nets, `allow_extra_nets: false` |
| PCB DRC | strict pass, 0 violations, 0 components outside the outline; the independent review caught a 0.15 mm via annular ring (below JLC's 0.18 mm) that no native check reported → fixed to 0.25 mm and a gate was added for it |
| Gerber (independent parse) | 29.997 × 19.99 mm, outline closed, min trace 0.254 mm, annular rings ≥ 0.25 mm, drills 0.305 / 0.6 / 0.7 / 3.2 mm, GND pour on both layers, copper ≥ 0.406 mm from the edge |
| BOM / CPL | 4 lines (3 Basic, 1 Extended connector), every designator placed |
| Enclosure | box_lid, 35 × 25 × 14.5 mm body + lid; **0 mm³ interference** with the real PCB STEP; min clearance 0.675 mm; 4/4 holes aligned; both parts watertight |
| Verify report | `ok: true` — all 9 gates |

Open [`examples/blink/`](examples/blink/README.md) for every evidence file, the STEP/STL, renders and
the review reports.

## Agent support

| Agent | Skills | MCP | Extras |
|---|---|---|---|
| Claude Code | `.claude/skills` + `.agents/skills` | `.mcp.json` | `CLAUDE.md` → `@AGENTS.md`, plugin marketplace |
| Codex CLI | `.agents/skills` | `.codex/config.toml` | `AGENTS.md` |
| Antigravity | `.agents/skills` | `.agents/mcp_config.json` | `.agents/rules/*.md` (`trigger:` frontmatter) |
| ZCode | `.agents/skills` | `.zcode/config.json` | `.zcode-plugin/plugin.json` |
| Cursor | `.agents/skills` | `.cursor/mcp.json` | |
| Gemini CLI | `.agents/skills` | `.gemini/settings.json` | |
| GitHub Copilot / VS Code | `.agents/skills` | `.vscode/mcp.json` | |
| OpenCode | `.agents/skills` | `opencode.json` | |

`pcb3d init --agents claude-code,codex` limits the scaffolding; the shared `.agents/skills/` root
covers 50+ agents in one go. Skills are plain markdown and work with any agent that can read files
and run shell commands — MCP is optional (the LCEDA MCP server exposes three generic tools:
help / discover / call; the CLI is the reproducible path).

## Honest limits

* Validated on **LCEDA Pro 4.1.148 (Windows)**; EasyEDA Pro international and macOS/Linux use the same
  CLI bridge but have not been exercised end-to-end yet. API drift between client versions is the main
  risk — the kit discovers signatures at runtime and documents every validated behaviour in
  `skills/lceda-cli/references/pitfalls.md`.
* Component heights come from library properties when available, otherwise from heuristics; the
  `board-interface` overlay is where you correct them. The fit check uses the **real PCB STEP**, so
  the check is only as good as the 3D models bound in the EDA.
* Firmware, simulation and multi-board/panel workflows are out of scope for v0.1 (see roadmap).
* Not affiliated with JLCPCB / 嘉立创 or EasyEDA. Capability numbers in `kit/rules/*.yaml` carry
  source URLs and a verification date — re-check them before ordering.
* The kit prepares files and evidence; **ordering, paying and confirming Gerber previews are human steps** by design.

## Roadmap

- **v0.2** — semantic MCP server (typed tools instead of the generic 3-tool bridge), KiCad export path,
  more recipes (USB-PD, RS-485, CAN, battery charging), panelization assistant, LCSC stock/price cache.
- **v1.0** — firmware scaffolding (Zephyr/PlatformIO/ESP-IDF), CI fixtures that replay recorded EDA
  sessions, macOS/Linux validation, multi-board projects.
- Later — simulation (ngspice) hooks, cost estimation, alternative enclosures (CNC, sheet metal).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The test suites run in CI:

```bash
npm test && npm run lint:skills
python -m unittest kit.tools.verify.test_verify kit.tools.calc.test_calc kit.tools.enclosure.test_validate_board
uv sync --project kit && uv run --project kit python kit/tools/verify/run_all.py --project examples/blink
```

When you change a contract, change `docs/CONTRACTS.md` first, then the tool, then the skills.

## Author

**StanleyChanH** — [GitHub](https://github.com/StanleyChanH) · building Claude Code skills, MCP servers and
self-hosted AI. Contributions welcome under [CONTRIBUTING.md](CONTRIBUTING.md); every contract change starts
in [`docs/CONTRACTS.md`](docs/CONTRACTS.md). If the kit saved you a board spin, a ⭐ is the cheapest way to
help others find it.

## License

Apache-2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
