// adapters/agents.yaml must agree with cli/lib/agents.mjs (the code is the implementation,
// the YAML is the documentation mirror).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { AGENT_IDS, agentAdapter } from '../lib/agents.mjs';

const AGENTS_YAML = fileURLToPath(new URL('../../adapters/agents.yaml', import.meta.url));

/** Minimal parser for the flat subset of YAML used by adapters/agents.yaml:
 *  `  - key: value` items with 4-space-indented `key: value` scalars / inline lists. */
function parseAgentsYaml(text) {
  const agents = [];
  let cur = null;
  for (const raw of text.split(/\r?\n/)) {
    if (/^#/.test(raw) || !raw.trim()) continue;
    const item = /^  - ([\w-]+):\s*(.+)$/.exec(raw);
    if (item) {
      // `- id: <value>` — the value is the agent id
      cur = { [item[1]]: item[2].trim() };
      agents.push(cur);
      continue;
    }
    const kv = /^    ([\w_]+):\s*(.*)$/.exec(raw);
    if (kv && cur) cur[kv[1]] = kv[2].trim();
  }
  return agents;
}

function unquote(v) {
  if (v === undefined || v === 'null' || v === '~') return null;
  const m = /^"(.*)"$/.exec(v) ?? /^'(.*)'$/.exec(v);
  return m ? m[1] : v;
}

function inlineList(v) {
  const u = unquote(v);
  const m = /^\[(.*)\]$/.exec(u);
  if (!m) return null;
  return m[1].split(',').map((s) => unquote(s.trim()));
}

test('adapters/agents.yaml exists and is parseable', () => {
  assert.ok(fs.existsSync(AGENTS_YAML), `missing ${AGENTS_YAML}`);
  const agents = parseAgentsYaml(fs.readFileSync(AGENTS_YAML, 'utf8'));
  assert.equal(agents.length, AGENT_IDS.length);
});

test('agents.yaml ids match the adapter table', () => {
  const yaml = parseAgentsYaml(fs.readFileSync(AGENTS_YAML, 'utf8'));
  assert.deepEqual(yaml.map((a) => a.id), [...AGENT_IDS]);
});

test('agents.yaml mcp_path / mcp_format / skills_dirs match agentAdapter()', () => {
  const yaml = parseAgentsYaml(fs.readFileSync(AGENTS_YAML, 'utf8'));
  for (const a of yaml) {
    const adapter = agentAdapter(a.id);
    assert.equal(unquote(a.mcp_path), adapter.mcp?.path ?? null, `${a.id} mcp_path`);
    assert.equal(unquote(a.mcp_format), adapter.mcp?.format ?? null, `${a.id} mcp_format`);
    assert.deepEqual(inlineList(a.skills_dirs), adapter.skillsDirs, `${a.id} skills_dirs`);
  }
});

test('every ZCode/Claude template in adapters/ is valid JSON with the <exe> placeholder', () => {
  const dir = path.dirname(AGENTS_YAML);
  for (const rel of ['mcp/mcp.json', 'zcode/config.json', 'gemini/settings.json', 'antigravity/mcp_config.json']) {
    const obj = JSON.parse(fs.readFileSync(path.join(dir, ...rel.split('/')), 'utf8'));
    const server =
      obj.mcpServers?.['lceda-pro'] ??
      obj.mcp?.servers?.['lceda-pro'];
    assert.ok(server, `${rel} must declare the lceda-pro server`);
    assert.equal(server.command, '<exe>');
    assert.deepEqual(server.args, ['--mcp', 'stdio']);
  }
});
