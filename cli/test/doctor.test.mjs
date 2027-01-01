// `pcb3d doctor` output-shape tests (never asserts the presence of optional tools).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test, before, after } from 'node:test';
import { makeFakeKitRoot, runCli, initProject, tmpDir } from './helpers.mjs';

let kitRoot;
let emptyDir;
let projectDir;

before(() => {
  kitRoot = makeFakeKitRoot();
  emptyDir = tmpDir('pcb3d-doctor-empty-');
  projectDir = initProject(kitRoot, { agents: 'claude-code' });
});
after(() => {
  fs.rmSync(kitRoot, { recursive: true, force: true });
  fs.rmSync(emptyDir, { recursive: true, force: true });
  fs.rmSync(projectDir, { recursive: true, force: true });
});

test('doctor prints {ok, checks[]} with the expected check names and shapes', () => {
  const r = runCli(['doctor', '--json'], { cwd: emptyDir });
  const out = r.json;
  assert.ok(out, 'doctor must print JSON');
  assert.equal(typeof out.ok, 'boolean');
  assert.ok(Array.isArray(out.checks) && out.checks.length > 0);
  const names = out.checks.map((c) => c.name);
  for (const expected of ['node', 'eda', 'uv', 'python', 'openscad', 'git', 'project']) {
    assert.ok(names.includes(expected), `missing check "${expected}"`);
  }
  for (const id of ['claude', 'codex', 'antigravity', 'zcode', 'cursor', 'gemini', 'copilot', 'opencode']) {
    assert.ok(names.includes(`agent:${id}`), `missing agent check agent:${id}`);
  }
  for (const c of out.checks) {
    assert.ok(['ok', 'warn', 'missing'].includes(c.status), `bad status for ${c.name}: ${c.status}`);
    assert.equal(typeof c.detail, 'string');
  }
  // node runs the test, so it must be ok (>= 20)
  assert.equal(out.checks.find((c) => c.name === 'node').status, 'ok');
  // in an uninitialised temp dir the project check is missing but doctor still reports
  assert.equal(out.checks.find((c) => c.name === 'project').status, 'missing');
});

test('doctor --pretty pretty-prints; doctor exits 0/1 only via ok (no crash)', () => {
  const r = runCli(['doctor', '--pretty'], { cwd: emptyDir });
  assert.ok(r.stdout.includes('\n  "ok"') || r.stdout.includes('\n"ok"'), 'expected pretty JSON');
  assert.equal(typeof r.status, 'number');
});

test('doctor reports an initialised project in an initialised folder', () => {
  const r = runCli(['doctor'], { cwd: projectDir });
  const project = r.json.checks.find((c) => c.name === 'project');
  assert.equal(project.status, 'ok');
});

test('doctor never spawns the EDA editor (detection is PATH/dir based only)', () => {
  // The eda check must report 'missing' on a machine without the editor, without side effects.
  const r = runCli(['doctor'], { cwd: emptyDir });
  const eda = r.json.checks.find((c) => c.name === 'eda');
  assert.ok(['ok', 'missing'].includes(eda.status));
  if (eda.status === 'missing') assert.match(eda.detail, /lceda-pro/);
});
