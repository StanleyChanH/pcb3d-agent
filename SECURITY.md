# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | yes (until the first stable release) |

## Reporting a vulnerability

Please do **not** open a public GitHub issue for security problems.

1. Use GitHub's **private vulnerability reporting** on this repository
   (Security tab → Report a vulnerability), or
2. open a **private** issue marked `security` if you cannot use private reporting.

Include: affected file/command, reproduction steps, and impact. You will get an
initial response within 7 days; we aim to release fixes for confirmed issues within
30 days.

## Scope

- `cli/` — the `pcb3d` CLI runs `git init` via `spawnSync(…, {shell:false})` and spawns `uv` /
  Python for `pcb3d verify`. Anything that turns those invocations into shell injection, path
  traversal outside the target project, or arbitrary file deletion beyond documented `--prune`
  behavior is in scope.
- `adapters/` — generated MCP configs point agents at local executables; template injection
  that changes the executed command is in scope.
- Manifest / state files (`.pcb3d/*.json`) are parsed as JSON — crafted files must not cause
  code execution.

## Out of scope

- Vulnerabilities in the EDA editor itself (report to LCEDA/EasyEDA upstream).
- Social engineering of the model by project content (agent-side prompt injection) — mitigate
  by reviewing what you feed your agent; still, feel free to report clever escalations.
- The kit's Python/Node tools' logic bugs that are not security-relevant (normal issues).

## Design commitments

- The CLI has zero runtime dependencies (Node built-ins only) — smaller supply-chain surface.
- It never runs a shell: file operations use `fs.cp`-style APIs, processes use
  `spawnSync(..., {shell:false})`.
- It never starts the EDA editor from `pcb3d doctor`.
- It never orders or pays for fabrication; order submission is always a human decision.
