<!-- Thank you for contributing! Keep the checklist at the bottom. -->

## What does this PR change?

<!-- One or two paragraphs: what and why. If it changes any interface, say so explicitly. -->

## Contract impact

- [ ] No interface change (skip the rest of this section)
- [ ] `docs/CONTRACTS.md` updated (contract changed FIRST, then tool/CLI, then skills)
- [ ] `adapters/agents.yaml` and `cli/lib/agents.mjs` kept in sync (agent adapter changes)
- [ ] Generated-project layout (`pcb3d init` output) affected — described below

## How was it tested?

- `npm test` (CLI suite: init / sync / gate / status / doctor / lint) — paste the tail:
  ```
  # paste `node --test cli/test/*.test.mjs` summary here
  ```
- `npm run lint:skills`
- Manual check (init into a temp dir, `pcb3d status`, …):

## PR checklist

- [ ] Contracts documented in `docs/CONTRACTS.md` before the implementation
- [ ] `npm test` green
- [ ] `npm run lint:skills` green
- [ ] No new runtime dependencies in `cli/` (Node built-ins only, Node ≥ 20)
- [ ] No shell-outs (`spawnSync`/`execSync` with `shell:false` only)
- [ ] JSON outputs match the contract shapes; exit codes 0/1
- [ ] Templates/manifests updated if project layout changed
- [ ] `CHANGELOG.md` entry added under `[0.1.0] - Unreleased`
