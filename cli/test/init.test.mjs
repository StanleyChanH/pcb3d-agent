// `pcb3d init` tests: layout of CONTRACTS §2, manifest, state, --force semantics, agent selection.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test, before, after } from 'node:test';
import { makeFakeKitRoot, runCli, initProject, tmpDir } from './helpers.mjs';

let kitRoot;
let dir;

before(() => {
  kitRoot = makeFakeKitRoot();
  dir = initProject(kitRoot, { name: 'blink' });
});
after(() => {
  fs.rmSync(dir, { recursive: true, force: true });
  fs.rmSync(kitRoot, { recursive: true, force: true });
});

const p = (...segs) => path.join(dir, ...segs);
const exists = (...segs) => fs.existsSync(p(...segs));

test('init creates the CONTRACTS §2 layout', () => {
  for (const f of [
    'AGENTS.md',
    'CLAUDE.md',
    'README.md',
    'docs/spec.md',
    '.gitignore',
    'firmware/README.md',
    '.pcb3d/project.yaml',
    '.pcb3d/state.json',
    '.pcb3d/kit-manifest.json',
    '.pcb3d/kit/tools/dummy.txt',
    '.agents/skills/dummy/SKILL.md',
    '.claude/skills/dummy/SKILL.md',
    '.agents/commands/hw-status.md',
    '.claude/commands/hw-status.md',
    '.agents/mcp.json',
    '.mcp.json',
    '.codex/config.toml',
    '.agents/mcp_config.json',
    '.agents/rules/pcb3d-workflow.md',
    '.agents/rules/pcb3d-evidence.md',
    '.zcode/config.json',
    '.cursor/mcp.json',
    '.gemini/settings.json',
    '.vscode/mcp.json',
    'opencode.json',
  ]) {
    assert.ok(exists(...f.split('/')), `missing ${f}`);
  }
  for (const d of ['hardware/eda', 'hardware/exports', 'hardware/fab', 'enclosure', 'docs/review', '.pcb3d/evidence']) {
    assert.ok(exists(...d.split('/')), `missing dir ${d}`);
  }
});

test('templates rendered with name/kit_version/date; CLAUDE.md imports AGENTS.md', () => {
  const agents = fs.readFileSync(p('AGENTS.md'), 'utf8');
  assert.match(agents, /# blink/);
  assert.match(agents, /kit 0\.1\.0/);
  assert.match(fs.readFileSync(p('CLAUDE.md'), 'utf8'), /@AGENTS\.md/);
  assert.match(fs.readFileSync(p('README.md'), 'utf8'), /blink/);
  assert.equal(fs.readFileSync(p('docs/spec.md'), 'utf8'), '# Specification — blink\n');
});

test('.pcb3d/state.json has all 12 stages pending + state schema', async () => {
  const state = JSON.parse(fs.readFileSync(p('.pcb3d/state.json'), 'utf8'));
  assert.equal(state.schema, 'pcb3d/state.v1');
  assert.equal(state.project, 'blink');
  const expected = [
    'spec', 'schematic', 'schematic-review', 'pcb-placement', 'pcb-routing', 'pcb-drc',
    'fab-export', 'fab-verify', 'board-interface', 'enclosure-design', 'enclosure-verify', 'print-package',
  ];
  assert.deepEqual(Object.keys(state.stages), expected);
  for (const st of Object.values(state.stages)) assert.equal(st.status, 'pending');
});

test('project.yaml carries name, kit_version, agents, eda block', () => {
  const y = fs.readFileSync(p('.pcb3d/project.yaml'), 'utf8');
  assert.match(y, /^name: blink$/m);
  assert.match(y, /^kit_version: 0\.1\.0$/m);
  assert.match(y, /^  - claude-code$/m);
  assert.match(y, /^eda:\n  edition: auto\n  exe: null$/m);
  assert.match(y, /^created_at: \d{4}-\d{2}-\d{2}T/m);
});

test('manifest written with hashed kit + skill entries', () => {
  const m = JSON.parse(fs.readFileSync(p('.pcb3d/kit-manifest.json'), 'utf8'));
  assert.equal(m.schema, 'pcb3d/kit-manifest.v1');
  assert.equal(m.kit_version, '0.1.0');
  for (const key of ['.pcb3d/kit/tools/dummy.txt', '.agents/skills/dummy/SKILL.md', '.claude/skills/dummy/SKILL.md']) {
    assert.ok(m.files[key], `manifest missing ${key}`);
    assert.match(m.files[key].sha256, /^[0-9a-f]{64}$/);
  }
  assert.equal(m.files['.pcb3d/kit/tools/dummy.txt'].source, 'kit');
  assert.equal(m.files['.agents/skills/dummy/SKILL.md'].source, 'skills');
});

test('MCP configs: Claude/Cursor/Gemini/Antigravity use mcpServers; ZCode uses mcp.servers with type stdio; Codex gets TOML', () => {
  const claude = JSON.parse(fs.readFileSync(p('.mcp.json'), 'utf8'));
  assert.equal(claude.mcpServers['lceda-pro'].args.join(' '), '--mcp stdio');
  assert.equal(typeof claude.mcpServers['lceda-pro'].command, 'string');

  const zcode = JSON.parse(fs.readFileSync(p('.zcode/config.json'), 'utf8'));
  const z = zcode.mcp.servers['lceda-pro'];
  assert.equal(z.type, 'stdio');
  assert.equal(typeof z.command, 'string');
  assert.deepEqual(z.args, ['--mcp', 'stdio']);

  const toml = fs.readFileSync(p('.codex/config.toml'), 'utf8');
  assert.match(toml, /\[mcp_servers\.lceda-pro\]/);
  assert.match(toml, /args = \["--mcp", "stdio"\]/);

  const vscode = JSON.parse(fs.readFileSync(p('.vscode/mcp.json'), 'utf8'));
  assert.ok(vscode.servers['lceda-pro']);

  const oc = JSON.parse(fs.readFileSync(p('opencode.json'), 'utf8'));
  assert.equal(oc.mcp['lceda-pro'].type, 'local');
  assert.deepEqual(oc.mcp['lceda-pro'].command.slice(1), ['--mcp', 'stdio']);

  // generic fallback
  const generic = JSON.parse(fs.readFileSync(p('.agents/mcp.json'), 'utf8'));
  assert.ok(generic.mcpServers['lceda-pro']);
});

test('init refuses a second run without --force, and --force preserves user content + progress', async () => {
  const again = runCli(['init', '--here', '--no-git', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(again.status, 1);
  assert.equal(again.json.error.code, 'ALREADY_INITIALISED');

  // user edits + workflow progress
  fs.writeFileSync(p('docs/spec.md'), '# my precious spec');
  fs.writeFileSync(p('hardware/eda/keepme.txt'), 'user file');
  const g = runCli(['gate', 'spec', '--passed', '--evidence', 'docs/spec.md'], { cwd: dir });
  assert.equal(g.status, 0);

  const forced = runCli(['init', '--here', '--no-git', '--force', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(forced.status, 0, forced.stdout + forced.stderr);

  assert.equal(fs.readFileSync(p('docs/spec.md'), 'utf8'), '# my precious spec', 'docs/spec.md must never be overwritten');
  assert.equal(fs.readFileSync(p('hardware/eda/keepme.txt'), 'utf8'), 'user file', 'hardware/ must not be touched');
  const state = JSON.parse(fs.readFileSync(p('.pcb3d/state.json'), 'utf8'));
  assert.equal(state.stages.spec.status, 'passed', 'workflow progress must survive --force');
  assert.match(fs.readFileSync(p('README.md'), 'utf8'), /blink/, 'templates with --force do overwrite');
});

test('init --agents claude-code writes only that agent config (plus generic fallback + commands)', () => {
  const dir2 = initProject(kitRoot, { agents: 'claude-code' });
  try {
    assert.ok(fs.existsSync(path.join(dir2, '.mcp.json')));
    assert.ok(fs.existsSync(path.join(dir2, '.agents/mcp.json')));
    assert.ok(fs.existsSync(path.join(dir2, '.claude/commands/hw-status.md')));
    assert.ok(!fs.existsSync(path.join(dir2, '.zcode/config.json')));
    assert.ok(!fs.existsSync(path.join(dir2, '.cursor/mcp.json')));
    assert.ok(!fs.existsSync(path.join(dir2, '.codex/config.toml')));
    assert.ok(!fs.existsSync(path.join(dir2, '.agents/rules/pcb3d-workflow.md')));
  } finally {
    fs.rmSync(dir2, { recursive: true, force: true });
  }
});

test('init --agents with an unknown id fails with a typed error', () => {
  const d = tmpDir();
  try {
    const r = runCli(['init', '--here', '--no-git', '--kit-root', kitRoot, '--agents', 'not-an-agent'], { cwd: d });
    assert.equal(r.status, 1);
    assert.equal(r.json.error.code, 'UNKNOWN_AGENT');
  } finally {
    fs.rmSync(d, { recursive: true, force: true });
  }
});

test('init into a non-existent directory creates it', () => {
  const outer = tmpDir();
  const nested = path.join(outer, 'new-project');
  const r = runCli(['init', 'new-project', '--no-git', '--kit-root', kitRoot, '--name', 'nested'], { cwd: outer });
  try {
    assert.equal(r.status, 0, r.stdout + r.stderr);
    assert.ok(fs.existsSync(path.join(nested, '.pcb3d/project.yaml')));
    assert.match(fs.readFileSync(path.join(nested, '.pcb3d/project.yaml'), 'utf8'), /^name: nested$/m);
  } finally {
    fs.rmSync(outer, { recursive: true, force: true });
  }
});

test('git init runs when the target is not a repo and --no-git is not given (best effort)', () => {
  const outer = tmpDir();
  try {
    const r = runCli(['init', '--here', '--kit-root', kitRoot], { cwd: outer });
    assert.equal(r.status, 0);
    assert.equal(r.json.git_initialised, fs.existsSync(path.join(outer, '.git')));
  } finally {
    fs.rmSync(outer, { recursive: true, force: true });
  }
});
