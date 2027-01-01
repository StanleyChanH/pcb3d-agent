// Shared test helpers: self-contained fake kit root + CLI subprocess runner.
// The fake kit root embeds minimal adapters/ + templates/ so the tests do not depend
// on the state of the real repo's skills/kit (written by others in parallel).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const CLI_INDEX = fileURLToPath(new URL('../index.mjs', import.meta.url));
export const REPO_ROOT = fileURLToPath(new URL('../..', import.meta.url));

export function tmpDir(prefix = 'pcb3d-test-') {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

export function writeAll(root, files) {
  for (const [rel, content] of Object.entries(files)) {
    const p = path.join(root, ...rel.split('/'));
    fs.mkdirSync(path.dirname(p), { recursive: true });
    fs.writeFileSync(p, content);
  }
}

const DUMMY_SKILL = `---
name: dummy
description: Dummy skill used by the pcb3d CLI tests; validates the kit-copy pipeline end to end.
license: Apache-2.0
compatibility: Requires Node >= 20 and a filesystem.
metadata:
  category: test
  source: cli/test/helpers.mjs
---

# dummy

Minimal skill body for tests. One short paragraph.
`;

const HW_STATUS_CMD = `---
description: Test double for the /hw-status slash command.
argument-hint: [optional stage]
---

Run \`npx pcb3d status\` and show the stage table.
`;

const MCP_JSON = {
  mcpServers: {
    'lceda-pro': { command: '<exe>', args: ['--mcp', 'stdio'] },
  },
};

/** Create a complete fake kit root (skills + kit + adapters + templates) in a temp dir. */
export function makeFakeKitRoot() {
  const root = tmpDir('pcb3d-kit-');
  writeAll(root, {
    'skills/dummy/SKILL.md': DUMMY_SKILL,
    'kit/tools/dummy.txt': 'dummy kit file v1\n',
    'adapters/mcp/mcp.json': JSON.stringify(MCP_JSON, null, 2) + '\n',
    'adapters/codex/config.toml': [
      '# pcb3d-agent Codex adapter snippet (<exe> is substituted by the pcb3d CLI)',
      '[mcp_servers.lceda-pro]',
      'command = "<exe>"',
      'args = ["--mcp", "stdio"]',
      '',
    ].join('\n'),
    'adapters/antigravity/mcp_config.json': JSON.stringify(MCP_JSON, null, 2) + '\n',
    'adapters/antigravity/rules/pcb3d-workflow.md': '---\ntrigger: always_on\n---\n\nFollow the hw-workflow skill.\n',
    'adapters/antigravity/rules/pcb3d-evidence.md': '---\ntrigger: model_decision\n---\n\nEvidence rule.\n',
    'adapters/zcode/config.json': JSON.stringify(
      { mcp: { servers: { 'lceda-pro': { type: 'stdio', command: '<exe>', args: ['--mcp', 'stdio'] } } } },
      null,
      2,
    ) + '\n',
    'adapters/gemini/settings.json': JSON.stringify(MCP_JSON, null, 2) + '\n',
    'adapters/commands/hw-status.md': HW_STATUS_CMD,
    'templates/AGENTS.md.tpl': '# {{name}}\n\nkit {{kit_version}} on {{date}}\n',
    'templates/CLAUDE.md.tpl': '@AGENTS.md\n\nkit {{kit_version}}.\n',
    'templates/README.md.tpl': '# {{name}}\n\nCreated {{date}} with kit {{kit_version}}.\n',
    'templates/docs/spec.md.tpl': '# Specification — {{name}}\n',
    'templates/gitignore.tpl': '.pcb3d/kit/.venv/\n__pycache__/\n',
    'templates/firmware/README.md': '# firmware\n',
  });
  return root;
}

/** Run the CLI as a subprocess. Returns {status, stdout, stderr, json}. */
export function runCli(args, { cwd, env } = {}) {
  const r = spawnSync(process.execPath, [CLI_INDEX, ...args], {
    cwd,
    encoding: 'utf8',
    env: env ? { ...process.env, ...env } : process.env,
    timeout: 120000,
  });
  let json = null;
  try {
    json = JSON.parse(r.stdout);
  } catch {
    // not JSON (e.g. usage text)
  }
  return { status: r.status, stdout: r.stdout, stderr: r.stderr, json };
}

/** Initialize a project in a fresh temp dir using the given kit root (git disabled). */
export function initProject(kitRoot, { agents, name, extraArgs = [] } = {}) {
  const dir = tmpDir('pcb3d-proj-');
  const args = ['init', '--here', '--no-git', '--kit-root', kitRoot, ...extraArgs];
  if (agents) args.push('--agents', agents);
  if (name) args.push('--name', name);
  const r = runCli(args, { cwd: dir });
  if (r.status !== 0) {
    throw new Error(`init failed (${r.status}): ${r.stdout}\n${r.stderr}`);
  }
  return dir;
}
