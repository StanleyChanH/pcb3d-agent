# Contributing to pcb3d-agent

Thanks for contributing! This kit is a scaffolding layer plus Agent-Skills-standard skills and
tools that let coding agents design PCBs and 3D-printed enclosures. A few rules keep the parts
working together.

## The source of truth

[`docs/CONTRACTS.md`](docs/CONTRACTS.md) is the **single source of truth** for every interface:
repo layout, generated project layout, tool command lines, JSON shapes, and the workflow state
schema. When a contract changes: change the contracts doc first, then the tool, then the skills.

## Development setup

- Node ≥ 20 (no runtime dependencies — Node built-ins only).
- Python 3.12 is managed by `uv` inside `kit/` (tools written by others).
- Run from the repo root:

```
npm test            # CLI tests (node --test cli/test/*.test.mjs)
npm run lint:skills # validate every skills/*/SKILL.md frontmatter + size limits
```

## Adding a skill

1. Create `skills/<name>/SKILL.md` plus optional `references/` and `scripts/`.
2. Frontmatter must have **exactly** these 6 fields: `name`, `description`, `license`,
   `compatibility`, `metadata` (see the Agent Skills spec). `name` must equal the directory
   name; `description` ≤ 1024 chars; body ≤ 500 lines. `npm run lint:skills` enforces all of it.
3. Skills must only call tools through the command lines defined in `docs/CONTRACTS.md` §3–§6
   and must never hard-code absolute paths (use the project-relative commands).
4. Register the skill in the inventory table in `docs/CONTRACTS.md` §8.

## Adding a tool

1. Add the tool under `kit/tools/<domain>/` and document its command line + JSON output shape in
   `docs/CONTRACTS.md` **before** implementing it.
2. Output contract: one JSON object on stdout, `{ok:true, value:…}` / `{ok:false, error:{code,
   message, hint?}}`, exit 0/1. Never spawn through a shell (`child_process` + `shell:false`).
3. Python tools live under the `kit/pyproject.toml` uv project; deterministic calculators must
   stay stdlib-only.

## Adding an agent adapter

1. Extend `cli/lib/agents.mjs` (`AGENT_IDS`, `agentAdapter`, `renderMcpObject` if the MCP shape
   is new).
2. Mirror the entry in `adapters/agents.yaml` — `cli/test/adapters.test.mjs` asserts the two
   agree.
3. If the agent needs an MCP template, add it under `adapters/<agent>/` with a literal `<exe>`
   placeholder; if it needs rules, add them under `adapters/<agent>/rules/`.
4. Cite the config-format reference you verified against (file path or upstream docs) in the
   `notes` field.

## Changing the CLI or templates

- The CLI is `cli/` (`npx pcb3d`): zero dependencies, works on Windows/macOS/Linux, never
  requires a shell, all commands print JSON with exit 0/1.
- `templates/*.tpl` are rendered with simple `{{name}}` / `{{kit_version}}` / `{{date}}`
  placeholders. `docs/spec.md` is user content once written — init never overwrites it.
- Note on publishing `pcb3d` to npm: `cli/package.json` ships only `index.mjs`, `lib/` and
  `commands/`; `init` additionally needs `adapters/`, `templates/`, `skills/` and `kit/` from a
  kit root. Until a bundling step exists, run the CLI from a repo/plugin checkout (the kit-root
  resolution handles `--kit-root`, `$PCB3D_KIT_ROOT`, and the cli-parent layout).

## Pull requests

1. Fork + branch from `main`.
2. `npm test` and `npm run lint:skills` must pass; add tests for CLI behavior changes.
3. Update `docs/CONTRACTS.md` first if interfaces change; add a `CHANGELOG.md` entry.
4. CI runs Node 22 tests + skill lint, and Python 3.12 `unittest` discovery over `kit/tools`.

## PR checklist

- [ ] Contracts documented in `docs/CONTRACTS.md` (before the implementation)
- [ ] `npm test` green locally
- [ ] `npm run lint:skills` green
- [ ] No new runtime dependencies in `cli/` (Node built-ins only)
- [ ] No shell-outs (`spawnSync`/`execSync` with `shell:false` only)
- [ ] JSON outputs match the contract shapes; exit codes 0/1
- [ ] `CHANGELOG.md` updated
