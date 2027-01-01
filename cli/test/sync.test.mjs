// `pcb3d sync` tests: manifest drift detection, --check exit codes, apply/restore,
// added/removed kit files, --prune semantics, and skill additions.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test, before, after } from 'node:test';
import { makeFakeKitRoot, runCli, initProject } from './helpers.mjs';

let kitRoot;
let dir;

before(() => {
  kitRoot = makeFakeKitRoot();
  dir = initProject(kitRoot, { agents: 'claude-code' });
});
after(() => {
  fs.rmSync(dir, { recursive: true, force: true });
  fs.rmSync(kitRoot, { recursive: true, force: true });
});

const p = (...segs) => path.join(dir, ...segs);
const kitP = (...segs) => path.join(kitRoot, ...segs);

test('sync is a no-op on a fresh project (up_to_date, exit 0)', () => {
  const r = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.equal(r.json.up_to_date, true);
  assert.deepEqual(r.json.added, []);
  assert.deepEqual(r.json.updated, []);
  assert.deepEqual(r.json.local_changes, []);
  assert.deepEqual(r.json.removed_from_kit, []);
});

test('sync --check reports local drift (exit 1) after an installed file is edited', () => {
  fs.writeFileSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt'), 'locally edited!\n');
  const r = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 1, '--check must exit 1 on drift');
  assert.equal(r.json.ok, false);
  assert.deepEqual(r.json.local_changes, ['.pcb3d/kit/tools/dummy.txt']);

  // --check must not modify anything
  assert.equal(fs.readFileSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt'), 'utf8'), 'locally edited!\n');
});

test('sync restores locally modified kit files', () => {
  const r = runCli(['sync', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.ok(r.json.copied.includes('.pcb3d/kit/tools/dummy.txt'));
  assert.deepEqual(r.json.restored, ['.pcb3d/kit/tools/dummy.txt']);
  assert.equal(fs.readFileSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt'), 'utf8'), 'dummy kit file v1\n');

  const r2 = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r2.status, 0);
  assert.equal(r2.json.up_to_date, true);
});

test('sync picks up files added to the kit root', () => {
  fs.mkdirSync(kitP('kit', 'rules'), { recursive: true });
  fs.writeFileSync(kitP('kit', 'rules', 'new-rule.yaml'), 'key: value\n');
  const r = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 1);
  assert.deepEqual(r.json.added, ['.pcb3d/kit/rules/new-rule.yaml']);

  const r2 = runCli(['sync', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r2.status, 0);
  assert.equal(fs.readFileSync(p('.pcb3d', 'kit', 'rules', 'new-rule.yaml'), 'utf8'), 'key: value\n');

  // updated (content changed in kit)
  fs.writeFileSync(kitP('kit', 'tools', 'dummy.txt'), 'dummy kit file v2\n');
  const r3 = runCli(['sync', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r3.status, 0);
  assert.deepEqual(r3.json.updated, ['.pcb3d/kit/tools/dummy.txt']);
  assert.equal(fs.readFileSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt'), 'utf8'), 'dummy kit file v2\n');
});

test('sync picks up new skills into both .agents and .claude', () => {
  fs.mkdirSync(kitP('skills', 'extra'), { recursive: true });
  fs.writeFileSync(kitP('skills', 'extra', 'SKILL.md'), '---\nname: extra\ndescription: Extra test skill added mid-run.\n---\n\nbody\n');
  const r = runCli(['sync', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.ok(fs.existsSync(p('.agents', 'skills', 'extra', 'SKILL.md')));
  assert.ok(fs.existsSync(p('.claude', 'skills', 'extra', 'SKILL.md')));
});

test('files removed from the kit root are listed, not deleted, unless --prune', () => {
  fs.rmSync(kitP('kit', 'tools', 'dummy.txt'));
  const check = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(check.status, 1);
  assert.deepEqual(check.json.removed_from_kit, ['.pcb3d/kit/tools/dummy.txt']);

  // apply without --prune: project file stays, manifest keeps the entry
  const r = runCli(['sync', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(r.status, 0);
  assert.ok(fs.existsSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt')), 'must NOT delete without --prune');
  const check2 = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(check2.status, 1, 'drift persists until pruned');

  // --prune deletes it
  const r2 = runCli(['sync', '--kit-root', kitRoot, '--prune'], { cwd: dir });
  assert.equal(r2.status, 0);
  assert.deepEqual(r2.json.pruned, ['.pcb3d/kit/tools/dummy.txt']);
  assert.ok(!fs.existsSync(p('.pcb3d', 'kit', 'tools', 'dummy.txt')));

  const check3 = runCli(['sync', '--check', '--kit-root', kitRoot], { cwd: dir });
  assert.equal(check3.status, 0);
  assert.equal(check3.json.up_to_date, true);
});

test('pruning an entire skill removes it from both install dirs and cleans empty dirs', () => {
  fs.rmSync(kitP('skills', 'extra'), { recursive: true, force: true });
  const r = runCli(['sync', '--kit-root', kitRoot, '--prune'], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.ok(!fs.existsSync(p('.agents', 'skills', 'extra')));
  assert.ok(!fs.existsSync(p('.claude', 'skills', 'extra')));
});

test('sync refuses to run outside an initialised project', () => {
  const empty = fs.mkdtempSync(path.join(path.dirname(dir), 'pcb3d-empty-'));
  try {
    const r = runCli(['sync', '--kit-root', kitRoot], { cwd: empty });
    assert.equal(r.status, 1);
    assert.equal(r.json.error.code, 'NOT_INITIALISED');
  } finally {
    fs.rmSync(empty, { recursive: true, force: true });
  }
});
